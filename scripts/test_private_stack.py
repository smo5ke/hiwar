"""Runtime integration against disposable private stack; synthetic data only."""
import argparse
import ssl
import subprocess
import time
from pathlib import Path
import httpx
from test_rust_backend_contract import suite, native_suite
ROOT = Path(__file__).resolve().parents[1]
STACK = ROOT / 'infrastructure/private-test'

def compose(*args):
    return subprocess.check_output(['docker','compose',*args], cwd=STACK, text=True)

def wait(h):
    for _ in range(90):
        try:
            r = h.get('/health')
            if r.status_code == 200 and r.json()['mode'] == 'rust-private-test':
                return
        except httpx.TransportError:
            pass
        time.sleep(1)
    raise RuntimeError('private test HTTPS unavailable')

def main():
    p = argparse.ArgumentParser();p.add_argument('--ca',required=True);p.add_argument('--native',required=True);args=p.parse_args()
    context=ssl.create_default_context(cafile=args.ca)
    context.minimum_version=ssl.TLSVersion.TLSv1_3
    origin='https://localhost:8443'
    with httpx.Client(base_url=origin, verify=context, timeout=30, trust_env=False) as h:
        wait(h)
        assert h.get('/health').json()['messaging_enabled'] is False
        assert h.get('/ready').status_code == 404
        assert h.get('/v1/unknown').status_code == 404
        try:
            with httpx.Client(base_url=origin, timeout=5,trust_env=False) as untrusted:
                untrusted.get('/health')
        except httpx.ConnectError: pass
        else: raise AssertionError('untrusted certificate accepted')
        print('PASS private TLS and route allowlist')
        def restart():
            compose('restart','api');wait(h)
            # Health is independent of DB; readiness checked from internal container.
            compose('exec','-T','api','curl','-fsS','http://127.0.0.1:8080/ready')
        suite(h,restart)
        native_suite(h,str(Path(args.native).resolve(strict=True)))
    # Runtime role can query service tables but not change schema or metadata.
    compose('exec','-T','db','bash','-euc', '''
        export PGPASSWORD=$(cat /run/secrets/db_runtime_password)
        args=(-h 127.0.0.1 -U hiwar_runtime -d hiwar -v ON_ERROR_STOP=1 -At)
        [[ $(psql "${args[@]}" -c 'SELECT count(*) FROM identities') -ge 5 ]]
        if psql "${args[@]}" -c 'CREATE TABLE forbidden(id int)' >/dev/null 2>&1; then exit 1; fi
        if psql "${args[@]}" -c 'UPDATE hiwar_schema_metadata SET schema_version=2' >/dev/null 2>&1; then exit 1; fi
        if psql "${args[@]}" -c 'CREATE ROLE forbidden LOGIN' >/dev/null 2>&1; then exit 1; fi
    ''')
    print('PASS runtime database privilege checks')
if __name__=='__main__':main()
