"""Local configuration and source checks; no hosted services or Rust execution."""
import runpy, unittest
from pathlib import Path
import yaml
R=Path(__file__).resolve().parents[1]
settings=runpy.run_path(str(R/'scripts/pilot_origin.py'))['settings']
class RenderAiven(unittest.TestCase):
    def test_origin(self):
        self.assertEqual(list(settings('https://hiwar-api.onrender.com','false').values()),['https://hiwar-api.onrender.com','true','true'])
    def test_invalid_origins(self):
        for origin in ('http://hiwar.onrender.com','https://hiwar.onrender.com:443','https://hiwar.onrender.com/','https://hiwar.onrender.com?x=1','https://hiwar.onrender.com.evil.org','https://evil@hiwar.onrender.com','https://hiwar.onrender.com\nEVIL=1','https://HIWAR.onrender.com','https://onrender.com','https://a.b.onrender.com','https://-a.onrender.com'):
            with self.subTest(origin=origin),self.assertRaises(ValueError):settings(origin,'false')
    def test_exclusive_mode(self):
        with self.assertRaises(ValueError):settings('https://hiwar.onrender.com','true')
    def test_blueprint_free(self):
        cfg=yaml.safe_load((R/'render.yaml').read_text()); self.assertEqual(set(cfg),{'services'}); self.assertEqual(len(cfg['services']),1)
        s=cfg['services'][0]; self.assertEqual(s['plan'],'free'); self.assertEqual(s['runtime'],'docker'); self.assertEqual(s['autoDeployTrigger'],'off');self.assertEqual(s['healthCheckPath'],'/ready'); self.assertNotIn('disk',s)
        for key in ['dockerfilePath','dockerContext']:self.assertTrue((R/s[key]).exists())
        self.assertEqual({e['key']:e['value'] for e in s['envVars']},{'HIWAR_MODE':'render-pilot','HIWAR_BIND':'0.0.0.0:8080','PORT':'8080'})
    def test_tls_ca_and_role(self):
        s=(R/'backend/rust_server/src/main.rs').read_text();block=s.split('Mode::RenderPilot => {',1)[1].split('Mode::NorthflankPilot => {',1)[0]
        for t in ['render_secret("hiwar-db-url")','PgSslMode::VerifyFull','/etc/secrets/aiven-ca.pem','rolsuper OR rolcreaterole','sqlx::migrate!']:self.assertIn(t,block)
        self.assertNotIn('PgSslMode::Disable',block); self.assertNotIn('std::env::var("DATABASE_URL")',block); self.assertIn('max_connections(if pilot_gate.is_some() { 3 }',s)
    def test_gate(self):
        s=(R/'backend/rust_server/src/main.rs').read_text(); self.assertIn('Gate::from_hex(&render_secret("hiwar-pilot-digest")?)',s);self.assertIn('router_with_slots(pool.clone(), 1)',s)
    def test_secret_file_policy(self):
        for p in ['.gitignore','backend/rust_server/.dockerignore']:
            s=(R/p).read_text();self.assertTrue(all(n in s for n in ['hiwar-db-url','hiwar-pilot-digest','aiven-ca.pem']))
        docker=(R/'backend/rust_server/Dockerfile.render').read_text();self.assertNotIn('COPY . .',docker);self.assertNotIn('ARG DATABASE_URL',docker);self.assertIn('--gid 1000 rendersecrets',docker);self.assertIn('--groups rendersecrets',docker);self.assertIn('USER hiwar',docker)
    def test_client_wake_before_sign(self):
        tr=(R/'android/core/src/main/kotlin/com/hiwar/core/IdentityTransport.kt').read_text();self.assertIn('onrender\\\\.com',tr); self.assertIn('75000',tr)
        warm=tr.split('fun awaitReady()',1)[1].split('data class Reply',1)[0]; self.assertNotIn('pilotKey',warm); self.assertNotIn('Authorization',warm);self.assertIn('instanceFollowRedirects = false',warm)
        app=(R/'android/app/src/main/java/com/hiwar/app/security/OlmNetworkClient.kt').read_text();self.assertLess(app.index('api.awaitReady()'),app.index('Wire.signedRequest('))
        account=(R/'android/app/src/main/java/com/hiwar/app/AccountScreen.kt').read_text();self.assertIn('origin.endsWith(".onrender.com")',account);self.assertIn('pilotKey=invitation',account)
    def test_workflow_gate(self):
        for p in ['.github/workflows/ratchet-lab.yml','.github/workflows/render-aiven.yml']:
            s=(R/p).read_text();yaml.safe_load(s); self.assertIn('ci-setup.sh',s);self.assertIn('test_northflank_runtime.py --disposable-ci --render',s);self.assertNotIn('continue-on-error',s)
            if 'ratchet' in p:self.assertLess(s.index('test_northflank_runtime.py --disposable-ci --render'),s.index('Upload emulator-tested debug APK'))
    def test_startup_diagnostics_redacted(self):
        s=(R/'backend/rust_server/src/main.rs').read_text()
        for marker in ('HIWAR startup diagnostics v2','secret file {name} ({:?})','hiwar-pilot-digest format','PostgreSQL connection','PostgreSQL public schema USAGE/CREATE missing','PostgreSQL migrations','HTTP listener ready'):
            self.assertIn(marker,s)
        self.assertIn('error.kind()',s)
        self.assertNotIn('eprintln!("{error',s)
        self.assertNotIn('eprintln!("{url',s)
        self.assertIn('PgSslMode::VerifyFull',s)
    def test_rate_query_type(self):
        s=(R/'backend/rust_server/src/backend.rs').read_text();self.assertIn('SELECT COALESCE((SELECT used FROM auth_limits WHERE bucket=$1 AND window_start=$2),0)::bigint',s)
    def test_migration_reserved_identifier_fixed(self):
        q=(R/'backend/rust_server/migrations/0002_local_backend.sql').read_text()
        b=(R/'backend/rust_server/src/backend.rs').read_text()
        self.assertIn('window_start BIGINT NOT NULL',q)
        self.assertNotRegex(q,r'\bwindow\b')
        self.assertNotRegex(b,r'\bwindow\b')
        self.assertIn('INSERT INTO auth_limits(bucket,window_start,used)',b)
        self.assertIn('WHERE window_start<$1',b)
    def test_safe_migration_diagnostics(self):
        s=(R/'backend/rust_server/src/main.rs').read_text()
        block=s.split('fn migration_stage(',1)[1].split('fn read_render_file(',1)[0]
        for marker in ['ExecuteMigration','VersionMismatch','SQLSTATE','is_ascii_uppercase','code.len() == 5']:
            self.assertIn(marker,block)
        self.assertNotIn('.message()',block)
        self.assertNotIn('{cause}',block)
if __name__=='__main__':unittest.main()
