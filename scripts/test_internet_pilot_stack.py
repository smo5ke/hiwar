#!/usr/bin/env python3
"""Disposable CI only. Exercise the loopback upstream, not Tailscale or public TLS."""
import argparse
import subprocess
import time
from pathlib import Path
import httpx
from test_rust_backend_contract import suite, native_suite

ROOT = Path(__file__).resolve().parents[1]
STACK = ROOT / 'infrastructure/internet-pilot'

def compose(*args):
    subprocess.run(['docker', 'compose', *args], cwd=STACK, check=True)

def wait(h):
    for _ in range(60):
        try:
            response = h.get('/health')
            if response.status_code == 200 and response.json()['mode'] == 'rust-private-test':
                return
        except httpx.TransportError:
            pass
        time.sleep(1)
    raise RuntimeError('Pilot loopback upstream unavailable')

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--native', required=True)
    p.add_argument('--disposable-ci', action='store_true', required=True)
    args = p.parse_args()
    with httpx.Client(base_url='http://127.0.0.1:9080', timeout=30, trust_env=False) as h:
        wait(h)
        assert h.get('/ready').status_code == 404
        assert h.get('/v1/unknown').status_code == 404
        assert h.get('/v1/auth/me').status_code == 401
        print('PASS loopback route allowlist and authentication')
        def restart():
            compose('restart', 'api')
            wait(h)
            compose('exec', '-T', 'api', 'curl', '-fsS', 'http://127.0.0.1:8080/ready')
        suite(h, restart)
        native_suite(h, str(Path(args.native).resolve(strict=True)))
    print('PASS disposable loopback pilot; remote TLS and two phones NOT tested')

if __name__ == '__main__':
    main()
