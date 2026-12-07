"""Native vodozemac host endpoints through the loopback TLS reference relay. Synthetic only.
No secrets on argv, no pickle output in logs, no reuse of prior account databases.
"""
import json, os, socket, ssl, subprocess, sys, tempfile, time
from pathlib import Path
import httpx
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_olm_reference import Peer
from backend.identity_api.devices import encode,decode
from backend.identity_api.olm_relay import binding,prekey_binding,envelope_binding
from security.messaging_lab.wire import verify
from create_olm_test_tls import create

def main():
    exe=Path(sys.argv[1]).resolve(strict=True)
    def native(op, state=None, **kw):
        req={'op':op,**kw}
        if state is not None:req['state']=state['state']
        p=subprocess.run([str(exe)],input=json.dumps(req).encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
        if p.returncode:raise RuntimeError('native operation failed: '+op)
        return json.loads(p.stdout)
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);tls=d/'tls';create(tls)
        with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
        p=subprocess.Popen([sys.executable,'-m','backend.identity_api','--db',str(d/'db'),'--cert',str(tls/'server.pem'),'--key',str(tls/'server-key.pem'),'--port',str(port),'--olm-reference'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            with httpx.Client(base_url=f'https://localhost:{port}',verify=ssl.create_default_context(cafile=str(tls/'test-ca.pem')),timeout=5,trust_env=False) as h:
                for _ in range(100):
                    try:
                        if h.get('/openapi.json').status_code==200:break
                    except httpx.TransportError:time.sleep(.1)
                else:raise RuntimeError('server unavailable')
                astate=native('init');bstate=native('prepare',native('init'))
                assert astate['curve']!=bstate['curve'];clock=lambda:int(time.time())
                a=Peer(h,'alice',clock,encode(bytes(astate['curve'])));b=Peer(h,'bob',clock,encode(bytes(bstate['curve'])))
                pre=encode(bytes(bstate['prekey']));b.prekey(pre)[1].raise_for_status();bstate=native('mark',bstate)
                claimed=a.claim(b);claimed.raise_for_status();c=claimed.json();assert c['public_key']==pre
                verify(b.spki,c['bundle']['proof'],binding(b.dev,b.curve));verify(b.spki,c['proof'],prekey_binding(b.dev,b.curve,pre))
                text='اختبار حوار بين جهازين'.encode();out=native('send',astate,peer=list(decode(b.curve)),prekey=list(decode(pre)),text=list(text))
                def transfer(sender,recipient,sent,receiver_state,expected):
                    body=sender.envelope(recipient,kind=sent['kind'],ciphertext=encode(bytes(sent['ciphertext'])))
                    receipt=sender.call('send',body);receipt.raise_for_status();retry=sender.call('send',body);retry.raise_for_status();assert retry.json()==receipt.json()
                    msg=recipient.call('sync',{}).json()['messages'][0];assert msg['ciphertext']==body['ciphertext']
                    verify(sender.spki,msg['envelope_signature'],envelope_binding(sender.dev,{k:v for k,v in body.items() if k!='envelope_signature'}))
                    received=native('receive',receiver_state,peer=list(decode(sender.curve)),kind=msg['kind'],ciphertext=list(decode(msg['ciphertext'])))
                    assert bytes(received['text'])==expected
                    # Restore serialized state in a fresh native process, then reject a replay.
                    try:native('receive',received,peer=list(decode(sender.curve)),kind=msg['kind'],ciphertext=list(decode(msg['ciphertext'])))
                    except RuntimeError:pass
                    else:raise AssertionError('native replay accepted')
                    ack=recipient.call('ack',{'delivery_id':msg['delivery_id']});ack.raise_for_status();assert ack.json()['status']=='acked'
                    return received
                bstate=transfer(a,b,out,bstate,text)
                reply=native('send',bstate,peer=list(decode(a.curve)),prekey=None,text=list(b'hello reply'))
                transfer(b,a,reply,out,b'hello reply')
                print('PASS native Olm v2 bidirectional HTTPS delivery, serialized state restore, idempotent relay retry and replay rejection')
        finally:p.terminate();p.wait(timeout=10)
if __name__=='__main__':main()
