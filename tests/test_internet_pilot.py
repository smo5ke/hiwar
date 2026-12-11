"""Local policy/config checks; not Docker, Android, Tailscale or Rust runtime tests."""
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import yaml
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / 'infrastructure/internet-pilot'
SCRIPT = ROOT / 'scripts/pilot_origin.py'
settings = runpy.run_path(str(SCRIPT))['settings']
GOOD = 'https://hiwar-node.example-tail.ts.net'
class PilotTests(unittest.TestCase):
    def test_default_closed(self):
        self.assertEqual(list(settings('', 'false').values()), ['', 'false', 'false'])
    def test_local_mode(self):
        self.assertEqual(list(settings('', 'true').values()), ['https://localhost:8443', 'true', 'false'])
    def test_explicit_private(self):
        self.assertEqual(list(settings(GOOD, 'false').values()), [GOOD, 'true', 'true'])
    def test_mixed_modes(self):
        with self.assertRaises(ValueError): settings(GOOD, 'true')
    def test_invalid_flags(self):
        for flag in ('', '1', 'FALSE', 'true\n'):
            with self.subTest(flag=flag), self.assertRaises(ValueError): settings('', flag)
    def test_invalid_origins(self):
        for origin in ('http://hiwar.example.ts.net','https://localhost:8443','https://example.org','https://1.2.3.4','https://hiwar.example.ts.net:443','https://hiwar.example.ts.net/','https://hiwar.example.ts.net?x=1','https://hiwar.example.ts.net#x','https://user@hiwar.example.ts.net','https://hiwar.example.ts.net.evil.org','https://hiwar.example.ts.net\nEVIL=x',' https://hiwar.example.ts.net','https://hiwar.EXAMPLE.ts.net','https://-hiwar.example.ts.net','https://hiwar-.example.ts.net','https://a_b.example.ts.net','https://'+('a'*64)+'.example.ts.net','https://hiwar.ts.net'):
            with self.subTest(origin=origin), self.assertRaises(ValueError): settings(origin,'false')
    def test_real_env_output(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'env';env=dict(os.environ,GITHUB_ENV=str(f),HIWAR_LOCAL_TEST='false',HIWAR_REQUESTED_ORIGIN=GOOD)
            subprocess.run([sys.executable,str(SCRIPT),'--github-env'],env=env,check=True,capture_output=True)
            self.assertEqual(f.read_text().splitlines(),[f'{k}={v}' for k,v in settings(GOOD,'false').items()])
            original=f.read_bytes();env['HIWAR_REQUESTED_ORIGIN']=GOOD+'\nEVIL=1'
            self.assertNotEqual(subprocess.run([sys.executable,str(SCRIPT),'--github-env'],env=env,capture_output=True).returncode,0)
            self.assertEqual(f.read_bytes(),original)
    def test_isolated_stack(self):
        cfg=yaml.safe_load((S/'compose.yaml').read_text());s=cfg['services']
        self.assertEqual(cfg['name'],'hiwar-internet-pilot')
        self.assertEqual(s['edge']['ports'],['127.0.0.1:9080:9080'])
        self.assertNotIn('ports',s['db']);self.assertNotIn('ports',s['api'])
        self.assertTrue(cfg['networks']['data']['internal']);self.assertTrue(cfg['networks']['upstream']['internal'])
        self.assertEqual(s['api']['environment']['HIWAR_MODE'],'private-test')
        self.assertEqual(s['api']['secrets'],['db_runtime_password'])
        for service in s.values():
            for volume in service.get('volumes',[]):
                source=volume.split(':')[0]
                if source.startswith('.'):self.assertTrue((S/source).exists(),source)
    def test_route_allowlist(self):
        proxy=(S/'Caddyfile').read_text();self.assertIn('http://:9080',proxy);self.assertIn('respond "Not available in internet pilot" 404',proxy)
        self.assertIn('/v1/olm-reference/command',proxy);self.assertNotIn('/ready',proxy);self.assertNotIn('/v1/*',proxy)
        self.assertIn('max_size 32KB',proxy)
    def test_secrets_initialization(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);init=runpy.run_path(str(S/'setup.py'))['initialize'];init(p)
            self.assertEqual((p/'secrets').stat().st_mode&0o777,0o700)
            self.assertNotEqual((p/'secrets/db_admin_password').read_bytes(),(p/'secrets/db_runtime_password').read_bytes())
            self.assertRaises(FileExistsError,init,p)
        self.assertIn('/infrastructure/internet-pilot/secrets/',(ROOT/'.gitignore').read_text())
    def test_tls_policy(self):
        xml=ET.parse(ROOT/'android/app/src/debug/res/xml/network_security_config.xml').getroot()
        self.assertEqual(xml.find('base-config').get('cleartextTrafficPermitted'),'false')
        self.assertEqual([n.get('src') for n in xml.findall('base-config/trust-anchors/certificates')],['system'])
        for cfg in xml.findall('domain-config'):
            if any(n.get('src')=='user' for n in cfg.findall('trust-anchors/certificates')):
                self.assertEqual([n.text for n in cfg.findall('domain')],['localhost'])
        source=(ROOT/'android/core/src/main/kotlin/com/hiwar/core/IdentityTransport.kt').read_text()
        self.assertIn('instanceFollowRedirects = false',source);self.assertNotIn('hostnameVerifier =',source);self.assertNotIn('sslSocketFactory =',source)
    def test_workflow_build_gates(self):
        wf=(ROOT/'.github/workflows/ratchet-lab.yml').read_text()
        for t in ('scripts/pilot_origin.py --github-env','test_internet_pilot.py','scripts/test_internet_pilot_stack.py --disposable-ci','test_debug_apk_device.sh emulator'):
            self.assertLess(wf.index(t),wf.index('Upload emulator-tested debug APK'))
        self.assertNotIn('continue-on-error',wf)
        self.assertNotIn('run: ${{ inputs.',wf)
    def test_release_disabled_by_default(self):
        g=(ROOT/'android/app/build.gradle.kts').read_text();self.assertIn('if (!privateReleaseEnabled) it.enable = false',g);self.assertIn('INTERNET_PILOT_ENABLED',g)
        self.assertIn('tailnetOrigin.matches(identityOrigin)',g)
    def test_public_stack_unchanged(self):
        self.assertNotIn('/v1/',(ROOT/'infrastructure/staging/Caddyfile').read_text())

if __name__ == '__main__': unittest.main()
