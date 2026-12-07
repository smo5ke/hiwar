"""Cross-backend contract suite. Rust mode uses real HTTP + PostgreSQL on loopback.
Reference mode validates only the test harness against the existing Python API.
All credentials and messages are synthetic. No native Olm encryption is tested here.
"""
import argparse, json, os, subprocess, sys, tempfile, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import httpx
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_olm_reference import Peer, PW, PATH, public
from backend.identity_api.devices import encode, decode
from backend.identity_api.olm_relay import binding, prekey_binding, envelope_binding
from security.messaging_lab.wire import sign, verify

def expect(response, status):
    assert response.status_code==status, (response.request.method,response.request.url.path,response.status_code,status)
    return response

def suite(h,restart=None,db_check=None):
    clock=lambda:int(time.time()); suffix=uuid4().hex[:8]
    a=Peer(h,'alice'+suffix,clock);b=Peer(h,'bob'+suffix,clock);z=Peer(h,'charlie'+suffix,clock)
    print('PASS 01 registration, signed enrollment and public identity publication')
    expect(h.post('/v1/auth/login',json={'username':a.name,'password':'wrong password example'}),401)
    expect(h.get('/v1/auth/me',headers=a.headers),200)
    expect(h.get('/v1/auth/me'),401)
    print('PASS 02 authentication and unauthorized access')
    expect(h.post('/v1/auth/register',json={'username':a.name,'password':PW}),409)
    expect(h.delete('/v1/auth/sessions/'+b.a['session_id'],headers=a.headers),404)
    print('PASS 03 username uniqueness and session isolation')
    r=expect(a.call('lookup',{'username':b.name}),200).json()['devices'][0]
    assert r['device_id']==b.dev;verify(b.spki,r['proof'],binding(b.dev,b.curve))
    print('PASS 04 directory and signed public bundle')
    k,r=b.prekey();expect(r,200);cid=uuid4().__str__()
    claim=expect(a.claim(b,cid),200).json();assert claim['public_key']==k
    assert expect(a.claim(b,cid),200).json()==claim
    expect(z.claim(b),409)
    print('PASS 05 one-time prekey and idempotent claim')
    b.prekey()[1].raise_for_status()
    with ThreadPoolExecutor(max_workers=2) as ex:
        results=list(ex.map(lambda peer:peer.claim(b).status_code,[a,z]))
    assert sorted(results)==[200,409],results
    print('PASS 06 simultaneous claim exclusivity')
    bad=a.command('sync',{});bad['signature']=sign(z.key,b'invalid')
    expect(h.post(PATH,headers=a.headers,json=bad),403)
    c=a.command('sync',{});expect(h.post(PATH,headers=b.headers,json=c),403);expect(h.post(PATH,headers=a.headers,json=c),200);expect(h.post(PATH,headers=a.headers,json=c),409)
    print('PASS 07 signature, wrong account and replay rejection')
    body=a.envelope(b);rec=expect(a.call('send',body),200).json()
    assert expect(a.call('send',body),200).json()==rec
    expect(a.call('send',a.envelope(b,message_id=body['message_id'])),409)
    expect(a.call('ack',{'delivery_id':rec['delivery_id']}),404)
    assert z.call('sync',{}).json()=={'messages':[]}
    print('PASS 08 idempotent send, message conflict and inbox isolation')
    if restart:restart();print('PASS runtime restart')
    msg=expect(b.call('sync',{}),200).json()['messages'][0];assert msg['ciphertext']==body['ciphertext']
    ack=expect(b.call('ack',{'delivery_id':rec['delivery_id']}),200).json();assert ack['status']=='acked'
    assert expect(b.call('ack',{'delivery_id':rec['delivery_id']}),200).json()==ack
    assert expect(a.call('status',{'message_id':body['message_id']}),200).json()['status']=='acked'
    assert b.call('sync',{}).json()=={'messages':[]}
    print('PASS 09 delivery, persistent queue, idempotent ACK and status')
    new=ec.generate_private_key(ec.SECP256R1());spki=new.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
    expect(h.post('/v1/crypto-devices/enroll-challenge',headers=a.headers,json={'public_key':encode(spki)}),403)
    challenge=expect(h.post('/v1/crypto-devices/enroll-challenge',headers=a.headers,json={'public_key':encode(spki),'approver_id':a.dev}),200).json();data=decode(challenge['transcript']);payload={'challenge_id':challenge['id'],'candidate_signature':sign(new,data)}
    expect(h.post('/v1/crypto-devices/complete',headers=a.headers,json=payload),403)
    payload['approval_signature']=sign(a.key,data);newdev=expect(h.post('/v1/crypto-devices/complete',headers=a.headers,json=payload),200).json()['id']
    expect(h.post('/v1/crypto-devices/complete',headers=a.headers,json=payload),404)
    print('PASS 10 additional device approval and challenge consumption')
    ch=expect(h.post('/v1/crypto-devices/revoke-challenge',headers=a.headers,json={'target_id':newdev,'approver_id':a.dev}),200).json()
    expect(h.post('/v1/crypto-devices/complete',headers=a.headers,json={'challenge_id':ch['id'],'approval_signature':sign(a.key,decode(ch['transcript']))}),200)
    old=a.dev;a.dev=newdev;a.key=new;expect(a.call('sync',{}),403);a.dev=old
    print('PASS 11 signed revocation and revoked device rejection')
    if db_check:db_check(a,b,rec,body);print('PASS PostgreSQL storage invariants')
    expect(h.post('/v1/auth/logout-all',headers=b.headers),204);expect(h.get('/v1/auth/me',headers=b.headers),401)
    print('PASS 12 session revocation')

def native_suite(h, exe):
    def native(op, state=None, **kw):
        req={'op':op, **kw}
        if state is not None:req['state']=state['state']
        p=subprocess.run([exe],input=json.dumps(req).encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
        if p.returncode:raise RuntimeError('native operation failed: '+op)
        return json.loads(p.stdout)
    ast=native('init');bst=native('prepare',native('init'));suffix=uuid4().hex[:8];clock=lambda:int(time.time())
    a=Peer(h,'nativea'+suffix,clock,encode(bytes(ast['curve'])));b=Peer(h,'nativeb'+suffix,clock,encode(bytes(bst['curve'])))
    pre=encode(bytes(bst['prekey']));expect(b.prekey(pre)[1],200);bst=native('mark',bst)
    claim=expect(a.claim(b),200).json();assert claim['public_key']==pre
    verify(b.spki,claim['bundle']['proof'],binding(b.dev,b.curve));verify(b.spki,claim['proof'],prekey_binding(b.dev,b.curve,pre))
    def transfer(sender,recipient,sent,receiver,expected):
        body=sender.envelope(recipient,kind=sent['kind'],ciphertext=encode(bytes(sent['ciphertext'])))
        receipt=expect(sender.call('send',body),200).json();assert expect(sender.call('send',body),200).json()==receipt
        msg=expect(recipient.call('sync',{}),200).json()['messages'][0]
        verify(sender.spki,msg['envelope_signature'],envelope_binding(sender.dev,{k:v for k,v in body.items() if k!='envelope_signature'}))
        args=dict(peer=list(decode(sender.curve)),kind=msg['kind'],ciphertext=list(decode(msg['ciphertext'])))
        received=native('receive',receiver,**args);assert bytes(received['text'])==expected
        try:native('receive',received,**args)
        except RuntimeError:pass
        else:raise AssertionError('native replay accepted')
        assert expect(recipient.call('ack',{'delivery_id':msg['delivery_id']}),200).json()['status']=='acked'
        return received
    text='اختبار حوار باستخدام Rust'.encode();ast=native('send',ast,peer=list(decode(b.curve)),prekey=list(decode(pre)),text=list(text))
    bst=transfer(a,b,ast,bst,text);reply=b'reply from second device';bst=native('send',bst,peer=list(decode(a.curve)),prekey=None,text=list(reply));transfer(b,a,bst,ast,reply)
    print('PASS native Olm bidirectional exchange via Rust/PostgreSQL (loopback HTTP only)')

def rust_mode(exe,native_exe=None):
    assert os.environ.get('DATABASE_URL'), 'Disposable DATABASE_URL required'
    env=dict(os.environ,HIWAR_MODE='local',HIWAR_BIND='127.0.0.1:18717',HIWAR_LOCAL_BACKEND='1')
    proc=None
    with httpx.Client(base_url='http://127.0.0.1:18717',timeout=15,trust_env=False) as h:
        def start():
            nonlocal proc
            proc=subprocess.Popen([exe],env=env)
            for _ in range(100):
                if proc.poll() is not None:raise RuntimeError('Rust process exited')
                try:
                    if h.get('/ready').status_code==200:return
                except httpx.TransportError:pass
                time.sleep(.2)
            raise RuntimeError('Rust readiness timeout')
        def stop():
            if proc and proc.poll() is None:proc.terminate();proc.wait(timeout=20)
        def restart():stop();start()
        def db_check(a,b,rec,body):
            # No secrets in SQL arguments or output. Only checks aggregate invariants in disposable DB.
            query="SELECT (SELECT count(*) FROM identities WHERE password_hash NOT LIKE '$argon2id$%')=0 AND (SELECT count(*) FROM account_sessions WHERE length(token_hash)<>64)=0 AND (SELECT count(*) FROM olm_queue WHERE status='acked' AND envelope IS NOT NULL)=0;"
            out=subprocess.check_output(['psql','-X','-At','-v','ON_ERROR_STOP=1','-c',query],env=dict(os.environ,PGDATABASE=os.environ['DATABASE_URL']),text=True).strip();assert out=='t'
        try:
            start();suite(h,restart,db_check)
            if native_exe:native_suite(h,native_exe)
        finally:stop()

def main():
    p=argparse.ArgumentParser();p.add_argument('--rust');p.add_argument('--native');args=p.parse_args()
    if args.rust:rust_mode(str(Path(args.rust).resolve(strict=True)),str(Path(args.native).resolve(strict=True)) if args.native else None)
    else:
        from fastapi.testclient import TestClient
        from backend.identity_api.app import create_app
        with tempfile.TemporaryDirectory() as d, TestClient(create_app(Path(d)/'db',olm_reference=True)) as h:suite(h)
        print('REFERENCE ONLY: Rust and PostgreSQL not exercised')
if __name__=='__main__':main()
