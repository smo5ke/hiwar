import hashlib,json,sqlite3,tempfile,unittest
from pathlib import Path
from fastapi.testclient import TestClient
from backend.identity_api.app import create_app, TTL, IDLE, WINDOW, PER_NAME
from backend.reference_api.app import create_app as relay_app
PW='a long synthetic passphrase 🔐'
class IdentityTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.path=Path(self.tmp.name)/'id.db'; self.t=1800000000
  self.client=TestClient(create_app(self.path,clock=lambda:self.t));self.addCleanup(self.client.close)
 def call(self,endpoint,name='alice',password=PW):return self.client.post('/v1/auth/'+endpoint,json={'username':name,'password':password})
 def register(self,name='alice'):
  r=self.call('register',name);self.assertEqual(r.status_code,201);return r.json()
 def login(self,name='alice'):
  r=self.call('login',name);self.assertEqual(r.status_code,200);return r.json()
 def auth(self,s):return {'Authorization':'Bearer '+s['access_token']}
 def me(self,s):return self.client.get('/v1/auth/me',headers=self.auth(s))
 def test_register(self):
  a=self.register();self.assertEqual(self.me(a).json()['username'],'alice');self.assertNotIn('access_token',self.me(a).json())
 def test_duplicate(self):self.register();self.assertEqual(self.call('register').status_code,409)
 def test_new_session(self):
  a=self.register();b=self.login();self.assertEqual(a['account_id'],b['account_id']);self.assertNotEqual(a['access_token'],b['access_token']);self.assertNotEqual(a['session_id'],b['session_id'])
 def test_generic_failure(self):
  self.register();a=self.call('login',password='wrong synthetic password');b=self.call('login','unknown');self.assertEqual((a.status_code,a.json()),(b.status_code,b.json()));self.assertEqual(a.status_code,401)
 def test_exact_password(self):self.register();self.assertEqual(self.call('login',password=PW+' ').status_code,401);self.login()
 def test_validation(self):
  for name,pw in [('alice','short'),('alice','x'*129),('ALICE',PW),('alice',1234567890123456),('alice',PW+'\n')]:
   with self.subTest(name=name,pw=str(pw)[:5]):self.assertEqual(self.call('register',name,pw).status_code,422)
 def test_extra_phone(self):
  r=self.client.post('/v1/auth/register',json={'username':'alice','password':PW,'phone':'123'});self.assertEqual(r.status_code,422);self.assertNotIn(PW,r.text)
 def test_hashes(self):
  a=self.register();self.register('bob')
  with sqlite3.connect(self.path) as db:
   hashes=[r[0] for r in db.execute('SELECT password_hash FROM identities')];self.assertEqual(len(set(hashes)),2);self.assertTrue(hashes[0].startswith('$argon2id$v=19$m=65536,t=3,p=1$'));self.assertIn(hashlib.sha256(a['access_token'].encode()).hexdigest(),[r[0] for r in db.execute('SELECT token_hash FROM account_sessions')]);self.assertNotIn(PW.encode(),self.path.read_bytes());self.assertNotIn(a['access_token'].encode(),self.path.read_bytes())
 def test_no_token(self):self.assertEqual(self.client.get('/v1/auth/me').status_code,401);self.assertEqual(self.me({'access_token':'x'*43}).status_code,401)
 def test_logout(self):
  a=self.register();b=self.login();self.assertEqual(self.client.post('/v1/auth/logout',headers=self.auth(a)).status_code,204);self.assertEqual(self.me(a).status_code,401);self.assertEqual(self.me(b).status_code,200)
 def test_logout_all(self):
  a=self.register();b=self.login();c=self.register('bob');self.assertEqual(self.client.post('/v1/auth/logout-all',headers=self.auth(a)).status_code,204);self.assertEqual(self.me(a).status_code,401);self.assertEqual(self.me(b).status_code,401);self.assertEqual(self.me(c).status_code,200)
 def test_list_owner(self):
  a=self.register();b=self.login();self.register('bob');rows=self.client.get('/v1/auth/sessions',headers=self.auth(a)).json()['sessions'];self.assertEqual({r['id'] for r in rows},{a['session_id'],b['session_id']});self.assertEqual([r['id'] for r in rows if r['current']],[a['session_id']]);self.assertNotIn('token_hash',json.dumps(rows))
 def test_revoke(self):
  a=self.register();b=self.login();self.assertEqual(self.client.delete('/v1/auth/sessions/'+b['session_id'],headers=self.auth(a)).status_code,204);self.assertEqual(self.me(b).status_code,401);self.assertEqual(self.me(a).status_code,200)
 def test_cross_account(self):
  a=self.register();b=self.register('bob');self.assertEqual(self.client.delete('/v1/auth/sessions/'+b['session_id'],headers=self.auth(a)).status_code,404);self.assertEqual(self.me(b).status_code,200)
 def test_idle(self):a=self.register();self.t+=IDLE;self.assertEqual(self.me(a).status_code,401)
 def test_absolute(self):
  a=self.register()
  for _ in range(5):self.t+=600;self.assertEqual(self.me(a).status_code,200)
  self.t+=TTL-3000;self.assertEqual(self.me(a).status_code,401)
 def test_rate_restart(self):
  for _ in range(PER_NAME):self.assertEqual(self.call('login','unknown').status_code,401)
  self.assertEqual(self.call('login','unknown').status_code,429)
  with TestClient(create_app(self.path,clock=lambda:self.t)) as c:self.assertEqual(c.post('/v1/auth/login',json={'username':'unknown','password':PW}).status_code,429)
  self.t+=WINDOW;self.assertEqual(self.call('login','unknown').status_code,401)
 def test_session_restart(self):
  a=self.register()
  with TestClient(create_app(self.path,clock=lambda:self.t)) as c:self.assertEqual(c.get('/v1/auth/me',headers=self.auth(a)).status_code,200)
 def test_legacy_boundary(self):
  a=self.register()
  with TestClient(relay_app(Path(self.tmp.name)/'relay.db')) as c:self.assertEqual(c.get('/v1/devices',headers=self.auth(a)).status_code,401)
 def test_no_cache(self):self.assertEqual(self.call('login').headers['cache-control'],'no-store')
 def test_no_message_route(self):self.assertEqual(self.client.post('/v1/messages',json={}).status_code,404)
 def test_body_limit(self):self.assertEqual(self.client.post('/v1/auth/register',content=b'x'*100001).status_code,413)
 def test_openapi(self):self.assertEqual(json.loads((Path(__file__).resolve().parents[1]/'protocol/identity-openapi.json').read_text()),self.client.app.openapi())
