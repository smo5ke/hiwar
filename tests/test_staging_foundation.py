"""Local configuration checks. Does not build containers or run Rust."""
import importlib.util
import os
from pathlib import Path
import stat
import tempfile
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[1]
STAGING = ROOT / "infrastructure/staging"
SPEC = importlib.util.spec_from_file_location("stage_setup", STAGING / "setup.py")
setup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(setup)

class StagingConfig(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.compose = yaml.safe_load((STAGING / "compose.yaml").read_text())
        cls.services = cls.compose["services"]
        cls.caddy = (STAGING / "Caddyfile").read_text()
        cls.rust = (ROOT / "backend/rust_server/src/main.rs").read_text()
        cls.sql = (STAGING / "02-runtime-role.sh").read_text()

    def test_domain_accept(self):
        self.assertEqual(setup.validate_domain("localhost", False), "localhost")
        self.assertEqual(setup.validate_domain("stage.example.org", True), "stage.example.org")

    def test_domain_reject(self):
        for name in ["localhost", "*.example.org", "https://a.org", "a.org/path", "a.org\nX=1", "a.org {", "127.0.0.1", "-a.org", "a-.org", "A.org", "a.test", "a..org", "a." + "b"*64, "a.org:443"]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                setup.validate_domain(name, True)

    def test_initialization_private_default(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); setup.initialize(p, "localhost")
            self.assertEqual((p / ".env").read_text(), "HIWAR_DOMAIN=localhost\nHIWAR_EDGE_BIND=127.0.0.1\n")

    def test_public_health_opt_in(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); setup.initialize(p, "stage.example.org", True)
            self.assertIn("HIWAR_EDGE_BIND=0.0.0.0", (p / ".env").read_text())

    def test_random_distinct_secrets(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as e:
            p, q = Path(d), Path(e)
            setup.initialize(p, "localhost"); setup.initialize(q, "localhost")
            values = [(root / "secrets" / name).read_text() for root in [p,q] for name in ["db_admin_password", "db_runtime_password"]]
            self.assertEqual(len(set(values)), 4)
            for value in values: self.assertRegex(value, r"^[a-f0-9]{64}\n$")

    @unittest.skipUnless(os.name == "posix", "POSIX permissions")
    def test_secret_permissions(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); setup.initialize(p, "localhost")
            for path, mode in [(p / "secrets",0o700),(p / ".env",0o600),(p / "secrets/db_admin_password",0o444),(p / "secrets/db_runtime_password",0o444)]:
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), mode)

    def test_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); setup.initialize(p, "localhost")
            before = (p / "secrets/db_runtime_password").read_bytes()
            with self.assertRaises(FileExistsError): setup.initialize(p,"localhost")
            self.assertEqual((p / "secrets/db_runtime_password").read_bytes(), before)

    def test_refuse_existing_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); (p / "secrets").symlink_to(p / "nonexistent")
            with self.assertRaises(FileExistsError): setup.initialize(p,"localhost")

    def test_invalid_domain_creates_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            with self.assertRaises(ValueError): setup.initialize(p,"bad/path")
            self.assertFalse(list(p.iterdir()))

    def test_only_edge_published(self):
        self.assertEqual(set(self.services), {"db","api","edge"})
        self.assertNotIn("ports", self.services["db"])
        self.assertNotIn("ports", self.services["api"])
        self.assertEqual(self.services["edge"]["ports"], ["${HIWAR_EDGE_BIND:-127.0.0.1}:80:80", "${HIWAR_EDGE_BIND:-127.0.0.1}:443:443"])

    def test_database_network_isolation(self):
        self.assertEqual(self.services["db"]["networks"], ["data"])
        self.assertEqual(self.services["api"]["networks"], ["data","upstream"])
        self.assertEqual(self.services["edge"]["networks"], ["edge","upstream"])
        for n in ["data","upstream"]: self.assertIs(self.compose["networks"][n]["internal"], True)

    def test_secret_scope(self):
        self.assertEqual(self.services["api"]["secrets"], ["db_runtime_password"])
        self.assertNotIn("secrets", self.services["edge"])
        self.assertNotIn("DATABASE_URL", self.services["api"]["environment"])
        self.assertEqual(self.services["db"]["environment"]["POSTGRES_PASSWORD_FILE"], "/run/secrets/db_admin_password")
        self.assertNotIn("POSTGRES_PASSWORD", self.services["db"]["environment"])

    def test_hardened_services(self):
        for name in ["api","edge"]:
            s = self.services[name]
            self.assertIs(s["read_only"], True)
            self.assertEqual(s["cap_drop"], ["ALL"])
            self.assertIn("no-new-privileges:true", s["security_opt"])
        self.assertIn("USER 10001:10001", (ROOT / "backend/rust_server/Dockerfile").read_text())

    def test_ready_dependencies(self):
        self.assertEqual(self.services["api"]["depends_on"]["db"]["condition"], "service_healthy")
        self.assertEqual(self.services["edge"]["depends_on"]["api"]["condition"], "service_healthy")
        self.assertIn("/ready", " ".join(self.services["api"]["healthcheck"]["test"]))
        self.assertIn("SELECT schema_version", self.rust)

    def test_edge_only_health(self):
        self.assertEqual(self.caddy.count("reverse_proxy"), 1)
        for required in ["path /health", "method GET", 'respond "Not available in staging" 404', "protocols tls1.3", "admin off", "308"]:
            self.assertIn(required,self.caddy)
        self.assertNotIn("/v1/",self.caddy)

    def test_db_permissions_declared(self):
        for required in ["NOSUPERUSER", "NOCREATEDB", "NOCREATEROLE", "NOREPLICATION", "REVOKE ALL ON DATABASE", "GRANT SELECT ON TABLE", "REVOKE ALL ON SCHEMA"]:
            self.assertIn(required,self.sql)
        self.assertNotIn("GRANT ALL", self.sql)
        self.assertEqual(self.services["db"]["environment"]["POSTGRES_HOST_AUTH_METHOD"],"scram-sha-256")

    def test_no_prod_mode_or_user_routes(self):
        self.assertIn('messaging_enabled: false',self.rust)
        self.assertIn('"staging-foundation" => Ok(Self::Staging)', self.rust)
        self.assertNotIn('"production" =>', self.rust)
        self.assertEqual(self.rust.count('.route('),2)
        self.assertIn('URL override prohibited in staging',self.rust)

    def test_secret_exclusions(self):
        self.assertIn('/infrastructure/staging/secrets/',(ROOT/'.gitignore').read_text())
        self.assertIn('.env',(ROOT/'.gitignore').read_text())
        self.assertTrue((ROOT/'backend/rust_server/.dockerignore').read_text().startswith('*\n'))

    def test_ci_has_runtime_gate(self):
        workflow = yaml.safe_load((ROOT/'.github/workflows/staging-foundation.yml').read_text())
        commands = '\n'.join(step.get('run','') for step in workflow['jobs']['staging']['steps'])
        for expected in ['cargo test','docker compose config --quiet','docker compose up -d --build --wait','bash infrastructure/staging/smoke.sh','docker compose down -v']:
            self.assertIn(expected,commands)
        smoke = (STAGING/'smoke.sh').read_text()
        self.assertNotIn('curl -k',smoke)
        self.assertNotIn('--insecure',smoke)
        self.assertIn('503',smoke)
        self.assertIn('CREATE ROLE forbidden',smoke)

if __name__ == '__main__': unittest.main()
