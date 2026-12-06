#!/usr/bin/env python3
"""Live loopback HTTPS integration; temporary cert, separate server process, synthetic endpoints."""
import os, socket, ssl, subprocess, sys, tempfile, time
from pathlib import Path
import httpx
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_messaging_lab import register, trust, send, inbox, Hpke

def main():
 with tempfile.TemporaryDirectory() as tmp:
  d=Path(tmp); cert=d/'cert.pem';key=d/'key.pem';so=d/'hpke.so'
  subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost,IP:127.0.0.1','-keyout',str(key),'-out',str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  subprocess.run([str(ROOT/'scripts/build_messaging_lab.sh'),str(so)],check=True)
  with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
  base=f'https://127.0.0.1:{port}';p=subprocess.Popen([sys.executable,'-m','backend.identity_api','--db',str(d/'server.db'),'--cert',str(cert),'--key',str(key),'--port',str(port),'--messaging-lab'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  try:
   with httpx.Client(base_url=base,verify=ssl.create_default_context(cafile=str(cert)),timeout=5,trust_env=False) as h:
    for _ in range(100):
     try:
      if h.get('/openapi.json').status_code==200:break
     except httpx.TransportError:time.sleep(.1)
    else:raise RuntimeError('server not ready')
    with httpx.Client(base_url=base,timeout=5,trust_env=False) as untrusted:
     try:untrusted.get('/openapi.json')
     except httpx.ConnectError:print('PASS untrusted TLS rejected')
     else:raise AssertionError('untrusted TLS accepted')
    a=register(h,'alice',Hpke(so),d/'a',time.time);b=register(h,'bob',Hpke(so),d/'b',time.time);trust(a,b);trust(b,a)
    print('PASS two accounts, device enrollment, signed encryption-key publication, out-of-band fingerprint verification')
    text='اختبار حوار عبر HTTPS'.encode();_,r=send(a,b,text);assert b.receive(inbox(b)[0])==text;assert b.call('ack',{'delivery_id':r['delivery_id']}).json()['status']=='acked';assert not inbox(b)
    print('PASS Arabic message delivered and acknowledged over live HTTPS')
    send(b,a,b'reply');assert a.receive(inbox(a)[0])==b'reply';print('PASS reverse direction')
    assert text not in (d/'server.db').read_bytes();assert a.sk not in (d/'server.db').read_bytes();assert b.sk not in (d/'server.db').read_bytes();print('PASS inspected relay database contains neither fixture plaintext nor raw private keys')
  finally:
   p.terminate();p.wait(timeout=10)
if __name__=='__main__':main()
