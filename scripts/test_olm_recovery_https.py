#!/usr/bin/env python3
"""Disposable HTTPS recovery test; optional real Olm binary. No public listeners or real accounts."""
import argparse
import json
import socket
import sqlite3
import ssl
import subprocess
import sys
import tempfile
import time
from contextlib import closing, contextmanager
from pathlib import Path
import httpx
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
from test_olm_reference import Peer, uid
from backend.identity_api.devices import encode, decode
from backend.identity_api.olm_relay import binding, prekey_binding, envelope_binding
from security.messaging_lab.wire import verify
from create_olm_test_tls import create

@contextmanager
def relay(directory, port, client):
    tls = directory / 'tls'
    process = subprocess.Popen([sys.executable, '-m', 'backend.identity_api', '--db', str(directory/'db'), '--cert', str(tls/'server.pem'), '--key', str(tls/'server-key.pem'), '--port', str(port), '--olm-reference'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        last_error = None
        for _ in range(100):
            if process.poll() is not None: raise RuntimeError('relay failed to start')
            try:
                if client.get('/openapi.json').status_code == 200: break
            except httpx.TransportError as exc: last_error = exc
            time.sleep(.1)
        else: raise RuntimeError('relay readiness timeout') from last_error
        yield
    finally:
        if process.poll() is None:
            process.terminate()
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: process.kill(); process.wait()


def main(binary=None):
    def native(op, state=None, **kwargs):
        request = dict(op=op, **kwargs)
        if state is not None: request['state'] = state['state']
        result = subprocess.run([str(binary)], input=json.dumps(request).encode(), capture_output=True, timeout=15)
        if result.returncode: raise RuntimeError('native operation rejected: '+op)
        return json.loads(result.stdout)
    def ok(response):
        response.raise_for_status(); return response.json()
    with tempfile.TemporaryDirectory(prefix='hiwar-recovery-') as tmp:
        d = Path(tmp); create(d/'tls')
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]
        with httpx.Client(base_url=f'https://localhost:{port}', verify=ssl.create_default_context(cafile=str(d/'tls/test-ca.pem')), timeout=5, trust_env=False, limits=httpx.Limits(max_keepalive_connections=0)) as h:
            clock=lambda:int(time.time())
            with relay(d, port, h):
                astate = native('init') if binary else None
                bstate = native('prepare', native('init')) if binary else None
                a = Peer(h,'alice_recovery',clock,encode(bytes(astate['curve'])) if binary else None)
                b = Peer(h,'bob_recovery',clock,encode(bytes(bstate['curve'])) if binary else None)
                k, response = b.prekey(encode(bytes(bstate['prekey'])) if binary else None); ok(response)
                if binary: bstate = native('mark', bstate)
                claim_id = uid(); claim = ok(a.claim(b,claim_id))
                verify(b.spki,claim['bundle']['proof'],binding(b.dev,b.curve))
                verify(b.spki,claim['proof'],prekey_binding(b.dev,b.curve,k))
                assert claim['public_key']==k
                print('PASS 1: signed prekey and durable claim')
            with relay(d, port, h):
                assert ok(a.claim(b,claim_id)) == claim
                assert a.claim(b).status_code == 409
                print('PASS 2: lost claim response recovered after restart')
                text='اختبار حوار بعد إعادة التشغيل'.encode()
                if binary:
                    astate=native('send',astate,peer=list(decode(b.curve)),prekey=list(decode(k)),text=list(text))
                    envelope=a.envelope(b,kind=astate['kind'],ciphertext=encode(bytes(astate['ciphertext'])))
                else: envelope=a.envelope(b)
                receipt=ok(a.call('send',envelope))
                assert receipt['status']=='queued'
                assert ok(a.call('sync',{}))=={'messages':[]}
                print('PASS 3: queued for offline recipient, sender inbox isolated')
            with relay(d, port, h):
                assert ok(a.call('send',envelope))==receipt
                messages=ok(b.call('sync',{}))['messages']; assert len(messages)==1
                msg=messages[0]; assert msg['ciphertext']==envelope['ciphertext']
                verify(a.spki,msg['envelope_signature'],envelope_binding(a.dev,{k:v for k,v in envelope.items() if k!='envelope_signature'}))
                print('PASS 4: lost send response recovered with one queue entry')
                if binary:
                    bstate=native('receive',bstate,peer=list(decode(a.curve)),kind=msg['kind'],ciphertext=list(decode(msg['ciphertext'])))
                    assert bytes(bstate['text'])==text
                assert ok(b.call('sync',{}))['messages']==messages
                print('PASS 5: unacknowledged message redelivered unchanged')
                assert a.call('ack',{'delivery_id':msg['delivery_id']}).status_code==404
                ack=ok(b.call('ack',{'delivery_id':msg['delivery_id']})); assert ack['status']=='acked'
            with relay(d, port, h):
                assert ok(b.call('ack',{'delivery_id':msg['delivery_id']}))==ack
                assert ok(b.call('sync',{}))=={'messages':[]}
                assert ok(a.call('status',{'message_id':envelope['message_id']}))['status']=='acked'
                assert ok(a.call('send',envelope))['status']=='acked'
                print('PASS 6: lost ACK recovered after restart without requeue')
                # New login sessions must still authenticate the same device signatures.
                a.login(); b.login()
                if binary:
                    bstate=native('send',bstate,peer=list(decode(a.curve)),prekey=None,text=list(b'recovery reply'))
                    reply=b.envelope(a,kind=bstate['kind'],ciphertext=encode(bytes(bstate['ciphertext'])))
                else: reply=b.envelope(a)
                ok(b.call('send',reply)); rm=ok(a.call('sync',{}))['messages']; assert len(rm)==1
                assert rm[0]['message_id']==reply['message_id']
                if binary:
                    opened=native('receive',astate,peer=list(decode(b.curve)),kind=rm[0]['kind'],ciphertext=list(decode(rm[0]['ciphertext'])))
                    assert bytes(opened['text'])==b'recovery reply'
                ok(a.call('ack',{'delivery_id':rm[0]['delivery_id']}))
                print('PASS 7: fresh login and bidirectional delivery after restart')
                with closing(sqlite3.connect(d/'db')) as con:
                    assert con.execute('SELECT count(*) FROM olm_queue WHERE envelope IS NOT NULL').fetchone()[0]==0
                print('PASS 8: acknowledged envelopes removed from active database rows')
    print('MODE: '+('native Olm via HTTPS; serialized process state' if binary else 'opaque synthetic transport only; NO Olm encryption tested'))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--native',type=Path)
    arg=parser.parse_args();main(arg.native.resolve(strict=True) if arg.native else None)
