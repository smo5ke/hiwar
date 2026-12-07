"""Static checks + real GPG backup exercise with synthetic dump producer; no Docker."""
import os,runpy,stat,subprocess,tempfile,unittest,shutil
from pathlib import Path
import yaml
ROOT=Path(__file__).resolve().parents[1]
S=ROOT/'infrastructure/private-test'
class PrivateStack(unittest.TestCase):
    def setUp(self):
        self.c=yaml.safe_load((S/'compose.yaml').read_text());self.s=self.c['services'];self.proxy=(S/'Caddyfile').read_text();self.rust=(ROOT/'backend/rust_server/src/main.rs').read_text()
    def test_separate_stack(self):self.assertEqual(self.c['name'],'hiwar-private-test')
    def test_loopback_only(self):self.assertEqual(self.s['edge']['ports'],['127.0.0.1:8443:8443']);self.assertNotIn('ports',self.s['db']);self.assertNotIn('ports',self.s['api'])
    def test_internal_networks(self):self.assertTrue(self.c['networks']['upstream']['internal']);self.assertTrue(self.c['networks']['data']['internal']);self.assertEqual(self.s['db']['networks'],['data'])
    def test_mode(self):self.assertEqual(self.s['api']['environment']['HIWAR_MODE'],'private-test');self.assertIn('if private_backend { app = app.merge',self.rust);self.assertIn('private test schema incomplete',self.rust)
    def test_tls(self):self.assertIn('tls internal',self.proxy);self.assertIn('protocols tls1.3',self.proxy);self.assertIn('https://localhost:8443',self.proxy)
    def test_routes(self):self.assertIn('/v1/olm-reference/command',self.proxy);self.assertIn('respond "Not available in private test" 404',self.proxy);self.assertNotIn('/ready',self.proxy);self.assertNotIn('/v1/*',self.proxy)
    def test_secrets(self):self.assertEqual(self.s['api']['secrets'],['db_runtime_password']);self.assertNotIn('secrets',self.s['edge']);self.assertNotIn('DATABASE_URL',self.s['api']['environment'])
    def test_migrations(self):self.assertIn('0002_local_backend.sql',str(self.s['db']['volumes']));sql=(S/'03-runtime-role.sh').read_text();self.assertIn('GRANT USAGE, SELECT ON SEQUENCE',sql);self.assertNotIn('GRANT ALL',sql)
    def test_initialize(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);init=runpy.run_path(str(S/'setup.py'))['initialize'];init(p);self.assertEqual(stat.S_IMODE((p/'secrets').stat().st_mode),0o700);self.assertNotEqual((p/'secrets/db_admin_password').read_bytes(),(p/'secrets/db_runtime_password').read_bytes());self.assertRaises(FileExistsError,init,p)
    def test_public_stage_unchanged(self):self.assertNotIn('/v1/',(ROOT/'infrastructure/staging/Caddyfile').read_text());self.assertEqual(yaml.safe_load((ROOT/'infrastructure/staging/compose.yaml').read_text())['services']['api']['environment']['HIWAR_MODE'],'staging-foundation')
    def test_restore_isolation(self):
        r=(S/'restore-rehearsal.sh').read_text();self.assertIn('hiwar_restore_',r);self.assertIn('REVOKE ALL ON DATABASE',r);self.assertIn('--single-transaction',r);self.assertIn('DELETE FROM account_sessions',r);self.assertNotIn('--clean',r)
    def test_ci(self):
        w=yaml.safe_load((ROOT/'.github/workflows/private-test.yml').read_text());s='\n'.join(x.get('run','') for x in w['jobs']['private-test']['steps']);self.assertIn('test_private_stack.py --ca',s);self.assertIn('--native',s);self.assertIn('restore-rehearsal.sh',s);self.assertIn('docker compose down -v',s)
    @unittest.skipUnless(shutil.which('gpg') and os.name=='posix','GPG/POSIX required')
    def test_real_gpg_backup(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);g=p/'gnupg';g.mkdir(mode=0o700);env=dict(os.environ,GNUPGHOME=str(g),PATH=str(p)+':'+os.environ['PATH']);passfile=p/'secret';passfile.write_text('ab'*32+'\n');passfile.chmod(0o600);fake=p/'docker';fake.write_text('#!/bin/sh\nprintf "synthetic archive bytes"\n');fake.chmod(0o700);out=p/'backup.gpg';cmd=['bash',str(S/'backup.sh'),str(passfile),str(out)];subprocess.run(cmd,env=env,check=True,capture_output=True);self.assertNotIn(b'synthetic archive bytes',out.read_bytes());self.assertEqual(stat.S_IMODE(out.stat().st_mode),0o600)
            dec=['gpg','--batch','--no-tty','--pinentry-mode','loopback','--passphrase-file',str(passfile),'--decrypt',str(out)];self.assertEqual(subprocess.check_output(dec,env=env,stderr=subprocess.DEVNULL),b'synthetic archive bytes');old=out.read_bytes();self.assertNotEqual(subprocess.run(cmd,env=env,capture_output=True).returncode,0);self.assertEqual(out.read_bytes(),old)
            corrupt=p/'corrupt.gpg';corrupt.write_bytes(old[:-10]);self.assertNotEqual(subprocess.run(dec[:-1]+[str(corrupt)],env=env,capture_output=True).returncode,0)
            fake.write_text('#!/bin/sh\nprintf "partial"\nexit 1\n');failed=p/'failed.gpg';self.assertNotEqual(subprocess.run(cmd[:-1]+[str(failed)],env=env,capture_output=True).returncode,0);self.assertFalse(failed.exists());self.assertFalse(list(p.glob('*.partial.*')))
if __name__=='__main__':unittest.main()
