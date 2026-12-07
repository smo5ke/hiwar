"""Source/configuration checks only. Actual Rust/PG runtime is separate CI."""
import runpy,unittest,yaml
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
settings=runpy.run_path(str(ROOT/'scripts/pilot_origin.py'))['settings']
class NorthflankPilot(unittest.TestCase):
    def test_provider_origin(self):
        origin='https://api--hiwar-api--hiwar--abc123.code.run'
        self.assertEqual(list(settings(origin,'false').values()),[origin,'true','true'])
    def test_invalid_provider_origins(self):
        for origin in ('http://hiwar.code.run','https://hiwar.code.run:443','https://hiwar.code.run/','https://hiwar.code.run.evil.org','https://hiwar.code.run\nEVIL=x','https://user@hiwar.code.run','https://code.run','https://hiwar.other.code.run','https://HIWAR.code.run','https://-hiwar.code.run','https://hiwar.code.run?secret=123'):
            with self.subTest(origin=origin),self.assertRaises(ValueError):settings(origin,'false')
    def test_conflicting_modes(self):
        with self.assertRaises(ValueError):settings('https://hiwar.code.run','true')
    def test_database_tls_and_role(self):
        s=(ROOT/'backend/rust_server/src/main.rs').read_text();mode=s.split('Mode::NorthflankPilot => {',1)[1].split('Mode::Staging | Mode::PrivateTest => {',1)[0]
        self.assertIn('PgSslMode::VerifyFull',mode);self.assertIn('ssl_root_cert',mode);self.assertIn('rolsuper OR rolcreaterole',mode);self.assertIn('sqlx::migrate!',mode);self.assertNotIn('PgSslMode::Disable',mode)
    def test_fail_closed_gate(self):
        s=(ROOT/'backend/rust_server/src/main.rs').read_text();g=(ROOT/'backend/rust_server/src/pilot_gate.rs').read_text()
        self.assertIn('std::env::var("HIWAR_PILOT_KEY_SHA256")?',s);self.assertIn('from_fn_with_state(gate, pilot_gate::authorize)',s);self.assertIn('router_with_slots(pool.clone(), 1)',s)
        self.assertIn('ct_eq',g);self.assertIn('StatusCode::FORBIDDEN',g);self.assertIn('values.next().is_some()',g);self.assertLess(g.index('req.headers_mut().remove(HEADER)'),g.index('next.run(req)'))
    def test_android_passes_invite_to_all_paths(self):
        app=ROOT/'android/app/src/main/java/com/hiwar/app'
        for path,expected in [('AccountScreen.kt','pilotKey=invitation'),('DeviceScreen.kt','pilotKey=pilotKey'),('OlmNetworkScreen.kt','account,vault,pilotKey'),('security/OlmNetworkClient.kt','IdentityTransport(origin,true,pilotKey)')]:self.assertIn(expected,(app/path).read_text())
        self.assertIn('pilotKey=""',(app/'AccountScreen.kt').read_text());self.assertNotIn('rememberSaveable',(app/'AccountScreen.kt').read_text())
        transport=(ROOT/'android/core/src/main/kotlin/com/hiwar/core/IdentityTransport.kt').read_text();self.assertIn('X-Hiwar-Pilot-Key',transport);self.assertIn('instanceFollowRedirects = false',transport)
    def test_build_gate(self):
        w=(ROOT/'.github/workflows/ratchet-lab.yml').read_text();self.assertLess(w.index('test_northflank_runtime.py --disposable-ci'),w.index('Upload emulator-tested debug APK'))
        self.assertNotIn('HIWAR_PILOT_KEY_SHA256:',w)
        standalone=(ROOT/'.github/workflows/northflank-pilot.yml').read_text();yaml.safe_load(w);yaml.safe_load(standalone);self.assertIn('test_northflank_runtime.py',standalone)
    def test_free_single_service(self):
        s=(ROOT/'backend/rust_server/Dockerfile').read_text();self.assertIn('EXPOSE 8080',s);self.assertIn('USER 10001:10001',s)
if __name__=='__main__':unittest.main()
