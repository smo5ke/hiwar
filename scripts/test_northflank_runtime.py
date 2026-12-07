#!/usr/bin/env python3
"""Disposable CI runner only. Real Rust+TLS PostgreSQL, local HTTP proxy boundary.
Never point at a deployed database or a real user's account.
"""
import hashlib, os, secrets, subprocess, time, argparse
from pathlib import Path
import httpx
from test_rust_backend_contract import suite, native_suite

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--disposable-ci',action='store_true',required=True)
    p.add_argument('--rust',required=True);p.add_argument('--native',required=True)
    p.add_argument("--render",action="store_true")
    args=p.parse_args()
    if os.environ.get('GITHUB_ACTIONS')!='true':raise SystemExit('Disposable GitHub runner only')
    exe=str(Path(args.rust).resolve(strict=True)); native=str(Path(args.native).resolve(strict=True))
    key=secrets.token_hex(32);digest=hashlib.sha256(key.encode('ascii')).hexdigest()
    env=dict(os.environ,HIWAR_MODE='northflank-pilot',HIWAR_BIND='0.0.0.0:8080',HIWAR_PILOT_KEY_SHA256=digest)
    env.pop('HIWAR_LOCAL_BACKEND',None)
    if args.render:
        env['HIWAR_MODE']='render-pilot'
        env.pop('DATABASE_URL',None)
        env.pop('HIWAR_PILOT_KEY_SHA256',None)
        root=Path('/etc/secrets')
        db=root/'hiwar-db-url'; dg=root/'hiwar-pilot-digest'; ca=root/'aiven-ca.pem'
        dg.write_text(digest)
        original=db.read_text(); cert=ca.read_bytes()
    def must_fail(overrides):
        bad=dict(env,**overrides)
        result=subprocess.run([exe],env=bad,timeout=25,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        assert result.returncode!=0
    if args.render:
        try:
            dg.write_text(''); must_fail({})
            dg.write_text(digest)
            db.write_text(original.replace('@localhost:', '@127.0.0.1:')); must_fail({})
            db.write_text(original)
            ca.write_bytes(b'invalid certificate'); must_fail({})
        finally:
            dg.write_text(digest); db.write_text(original); ca.write_bytes(cert)
    else:
        must_fail({'HIWAR_PILOT_KEY_SHA256':''})
        # Same trusted cert, wrong host: must fail hostname verification.
        must_fail({'DATABASE_URL':env['DATABASE_URL'].replace('@localhost:', '@127.0.0.1:')})
    proc=None
    with httpx.Client(base_url='http://127.0.0.1:8080',timeout=30,trust_env=False) as h:
        def start():
            nonlocal proc
            proc=subprocess.Popen([exe],env=env)
            for _ in range(150):
                if proc.poll() is not None:raise RuntimeError('Northflank mode exited')
                try:
                    if h.get('/ready').status_code==200:return
                except httpx.TransportError:pass
                time.sleep(.2)
            raise RuntimeError('Northflank mode not ready')
        def stop():
            if proc and proc.poll() is None:proc.terminate();proc.wait(timeout=20)
        def restart():stop();start()
        try:
            start()
            assert h.get('/health').json()['mode']==('rust-render-pilot' if args.render else 'rust-northflank-pilot')
            for path in ('/v1/auth/register','/v1/auth/login','/v1/olm-reference/command'):
                assert h.post(path,json={}).status_code==403
                assert h.post(path,headers={'X-Hiwar-Pilot-Key':'0'*64},json={}).status_code==403
            assert h.get('/v1/auth/me').status_code==403
            assert h.get('/v1/auth/me',headers=[('X-Hiwar-Pilot-Key',key),('X-Hiwar-Pilot-Key',key)]).status_code==403
            h.headers['X-Hiwar-Pilot-Key']=key
            assert h.get('/v1/auth/me').status_code==401
            print('PASS invite gate before account authentication, duplicate rejection, DB TLS hostname verification')
            suite(h,restart);native_suite(h,native)
        finally:stop()
    print('PASS local Rust hosted mode with PostgreSQL TLS; hosted ingress and Android phones NOT tested')
if __name__=='__main__':main()
