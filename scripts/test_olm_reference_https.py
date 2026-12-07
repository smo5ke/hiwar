#!/usr/bin/env python3
"""Live TLS transport, with synthetic opaque bytes, not an Olm encryption test."""
import socket, ssl, subprocess, sys, tempfile, time
from pathlib import Path
import httpx
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_olm_reference import Peer
from backend.identity_api.olm_relay import envelope_binding
from security.messaging_lab.wire import verify

def main():
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);cert=d/'cert.pem';key=d/'key.pem'
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost,IP:127.0.0.1','-keyout',str(key),'-out',str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
        base=f'https://127.0.0.1:{port}';p=subprocess.Popen([sys.executable,'-m','backend.identity_api','--db',str(d/'db'),'--cert',str(cert),'--key',str(key),'--port',str(port),'--olm-reference'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            with httpx.Client(base_url=base,verify=ssl.create_default_context(cafile=str(cert)),timeout=5,trust_env=False) as h:
                for _ in range(100):
                    try:
                        if h.get('/openapi.json').status_code==200:break
                    except httpx.TransportError:time.sleep(.1)
                else:raise RuntimeError('server unavailable')
                with httpx.Client(base_url=base,timeout=5,trust_env=False) as untrusted:
                    try:untrusted.get('/openapi.json')
                    except httpx.ConnectError:print('PASS untrusted TLS certificate rejected')
                    else:raise AssertionError('untrusted TLS accepted')
                clock=lambda:int(time.time());a=Peer(h,'alice',clock);b=Peer(h,'bob',clock)
                print('PASS two independent account and device registrations over HTTPS')
                k,r=b.prekey();r.raise_for_status();r=a.claim(b);r.raise_for_status();assert r.json()['public_key']==k
                print('PASS signed one-time key publication and claim')
                for sender,recipient in ((a,b),(b,a)):
                    body=sender.envelope(recipient);r=sender.call('send',body);r.raise_for_status();r=recipient.call('sync',{});r.raise_for_status();m=r.json()['messages'][0]
                    assert m['ciphertext']==body['ciphertext'];verify(sender.spki,m['envelope_signature'],envelope_binding(sender.dev,{k:v for k,v in body.items() if k!='envelope_signature'}));r=recipient.call('ack',{'delivery_id':m['delivery_id']});r.raise_for_status();assert r.json()['status']=='acked'
                print('PASS bidirectional opaque signed envelope delivery and acknowledgement')
        finally:
            p.terminate();p.wait(timeout=10)
if __name__=='__main__':main()
