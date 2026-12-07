"""Source/configuration checks only; not compilation or database tests."""
import json,re,tomllib,unittest
from pathlib import Path
import yaml
ROOT=Path(__file__).resolve().parents[1]
S=ROOT/'backend/rust_server'; B=(S/'src/backend.rs').read_text(); M=(S/'src/main.rs').read_text(); Q=(S/'migrations/0002_local_backend.sql').read_text()
class Layout(unittest.TestCase):
    def test_routes_match_reference(self):
        expected=set(json.loads((ROOT/'protocol/identity-openapi.json').read_text())['paths'])|{'/v1/olm-reference/command'}
        norm=lambda s:re.sub(r'\{[^}]+\}','{}',s)
        actual=set(re.findall(r'\.route\("([^"]+)"',B))
        self.assertEqual({norm(s) for s in expected},{norm(s) for s in actual})
    def test_actions(self):
        for a in ('publish','prekey','lookup','claim','send','sync','ack','status'):self.assertIn(f'"{a}"',B)
    def test_opt_in(self):
        self.assertIn('Ok("1") if mode == Mode::Local',M);self.assertIn('if local_backend { app = app.merge',M);self.assertNotIn('/v1/',M)
    def test_tables(self):
        self.assertEqual(set(re.findall(r'CREATE TABLE (\w+)',Q)),set('identities account_sessions auth_limits crypto_devices device_challenges olm_identities olm_prekeys olm_nonces olm_queue'.split()))
    def test_db_constraints(self):
        for s in ['UNIQUE(sender,mid)','UNIQUE(claimant,claim_id)','PRIMARY KEY(device,nonce)','ON DELETE CASCADE',"(status='queued') = (envelope IS NOT NULL)"]:self.assertIn(s,Q)
    def test_no_private_keys(self):
        self.assertNotIn('private_key',Q);self.assertNotIn('access_token',Q);self.assertIn('password_hash',Q);self.assertIn('token_hash',Q)
    def test_dependencies_pinned(self):
        for v in tomllib.loads((S/'Cargo.toml').read_text())['dependencies'].values():self.assertTrue((v if isinstance(v,str) else v['version']).startswith('='))
    def test_ci_checks_real_backend(self):
        w=yaml.safe_load((ROOT/'.github/workflows/rust-backend.yml').read_text());commands='\n'.join(x.get('run','') for x in w['jobs']['migration']['steps']);
        for s in ['cargo test','cargo build','systemctl start postgresql','--rust backend/rust_server/target/debug/hiwar-foundation','--native security/ratchet_lab/target/debug/hiwar_olm_reference']:self.assertIn(s,commands)
    def test_foundation_proxy_unchanged(self):
        self.assertNotIn('/v1/',(ROOT/'infrastructure/staging/Caddyfile').read_text())
    def test_query_lock(self):
        self.assertIn('pg_advisory_xact_lock',B);self.assertIn('FOR UPDATE',B)
if __name__=='__main__':unittest.main()
