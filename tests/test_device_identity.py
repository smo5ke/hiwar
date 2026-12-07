import tempfile, unittest, sqlite3
from pathlib import Path
from fastapi.testclient import TestClient
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from backend.identity_api.app import create_app
from backend.identity_api.devices import encode,decode,fingerprint,LIFETIME
PW='synthetic long device passphrase'
BASE='/v1/crypto-devices'
class DeviceTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name)/'db';self.t=1800000000
  self.c=TestClient(create_app(self.path,clock=lambda:self.t));self.addCleanup(self.c.close);self.a=self.account('alice')
 def account(self,name,action='register'):
  r=self.c.post('/v1/auth/'+action,json={'username':name,'password':PW});self.assertIn(r.status_code,(200,201));return r.json()
 def h(self,a=None):return {'Authorization':'Bearer '+(a or self.a)['access_token']}
 def post(self,path,payload,a=None):return self.c.post(BASE+path,json=payload,headers=self.h(a))
 def gen(self):return ec.generate_private_key(ec.SECP256R1())
 def pub(self,k):return k.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
 def sig(self,k,c):return encode(k.sign(decode(c['transcript']),ec.ECDSA(hashes.SHA256())))
 def challenge(self,k,approver=None,a=None):
  r=self.post('/enroll-challenge',dict(public_key=encode(self.pub(k)),approver_id=approver),a);self.assertEqual(r.status_code,200,r.text);return r.json()
 def finish(self,c,k=None,approver=None,a=None):return self.post('/complete',dict(challenge_id=c['id'],candidate_signature=self.sig(k,c) if k else None,approval_signature=self.sig(approver,c) if approver else None),a)
 def enroll(self,k=None,prior=None,prior_id=None,a=None):
  k=k or self.gen();c=self.challenge(k,prior_id,a);r=self.finish(c,k,prior,a);self.assertEqual(r.status_code,200,r.text);return k,r.json()
 def revoke(self,target,approver):
  r=self.post('/revoke-challenge',dict(target_id=target,approver_id=approver));self.assertEqual(r.status_code,200,r.text);return r.json()
 def test_first(self):
  k,d=self.enroll();self.assertEqual(d['fingerprint'],fingerprint(self.pub(k)));self.assertEqual(d['account_id'],self.a['account_id']);self.assertIsNone(d['revoked_at'])
 def test_wrong_key(self):
  k=self.gen();c=self.challenge(k);self.assertEqual(self.finish(c,self.gen()).status_code,403);self.assertEqual(self.finish(c,k).status_code,200)
 def test_missing_proof(self):
  c=self.challenge(self.gen());self.assertEqual(self.finish(c).status_code,403)
 def test_replay(self):
  k=self.gen();c=self.challenge(k);self.assertEqual(self.finish(c,k).status_code,200);self.assertEqual(self.finish(c,k).status_code,404)
 def test_expiration(self):
  k=self.gen();c=self.challenge(k);self.t+=LIFETIME;self.assertEqual(self.finish(c,k).status_code,404)
 def test_other_session(self):
  k=self.gen();c=self.challenge(k);b=self.account('alice','login');self.assertEqual(self.finish(c,k,a=b).status_code,404)
 def test_other_account(self):
  k=self.gen();c=self.challenge(k);b=self.account('bob');self.assertEqual(self.finish(c,k,a=b).status_code,404)
 def test_second_requires_approval(self):
  k,d=self.enroll();n=self.gen();self.assertEqual(self.post('/enroll-challenge',dict(public_key=encode(self.pub(n)))).status_code,403);c=self.challenge(n,d['id']);self.assertEqual(self.finish(c,n).status_code,403);self.assertEqual(self.finish(c,n,k).status_code,200)
 def test_wrong_approver(self):
  k,d=self.enroll();n=self.gen();c=self.challenge(n,d['id']);self.assertEqual(self.finish(c,n,self.gen()).status_code,403)
 def test_cross_owner_approver(self):
  k,d=self.enroll();b=self.account('bob');self.enroll(a=b);self.assertEqual(self.post('/enroll-challenge',dict(public_key=encode(self.pub(self.gen())),approver_id=d['id']),b).status_code,403)
 def test_racing_bootstrap(self):
  k,n=self.gen(),self.gen();c,b=self.challenge(k),self.challenge(n);self.assertEqual(self.finish(c,k).status_code,200);self.assertEqual(self.finish(b,n).status_code,403)
 def test_revocation(self):
  k,d=self.enroll();n,e=self.enroll(prior=k,prior_id=d['id']);c=self.revoke(e['id'],d['id']);self.assertEqual(self.finish(c,approver=n).status_code,403);self.assertEqual(self.finish(c,approver=k).status_code,200);rows=self.c.get('/v1/crypto-directory/'+self.a['account_id'],headers=self.h()).json()['devices'];self.assertEqual([x['id'] for x in rows],[d['id']]);self.assertEqual(self.post('/enroll-challenge',dict(public_key=encode(self.pub(self.gen())),approver_id=e['id'])).status_code,403)
 def test_revoked_approver_pending(self):
  k,d=self.enroll();n,e=self.enroll(prior=k,prior_id=d['id']);z=self.gen();c=self.challenge(z,e['id']);self.assertEqual(self.finish(self.revoke(e['id'],d['id']),approver=k).status_code,200);self.assertEqual(self.finish(c,z,n).status_code,403)
 def test_last_device(self):
  k,d=self.enroll();self.assertEqual(self.post('/revoke-challenge',dict(target_id=d['id'],approver_id=d['id'])).status_code,409)
 def test_public_key_validation(self):
  for k in [rsa.generate_private_key(public_exponent=65537,key_size=2048),ec.generate_private_key(ec.SECP384R1())]:self.assertEqual(self.post('/enroll-challenge',dict(public_key=encode(self.pub(k)))).status_code,422)
  self.assertEqual(self.post('/enroll-challenge',dict(public_key='abc')).status_code,422)
 def test_duplicate_key(self):
  k,d=self.enroll();self.assertEqual(self.post('/enroll-challenge',dict(public_key=encode(self.pub(k)),approver_id=d['id'])).status_code,409)
 def test_tampered_transcript(self):
  k=self.gen();c=self.challenge(k);sig=encode(k.sign(decode(c['transcript'])+b'!',ec.ECDSA(hashes.SHA256())));self.assertEqual(self.post('/complete',dict(challenge_id=c['id'],candidate_signature=sig)).status_code,403)
 def test_challenge_limit(self):
  for _ in range(8):self.challenge(self.gen())
  self.assertEqual(self.post('/enroll-challenge',dict(public_key=encode(self.pub(self.gen())))).status_code,429)
 def test_persistence(self):
  k,d=self.enroll();n=self.gen();c=self.challenge(n,d['id']);self.c.close();self.c=TestClient(create_app(self.path,clock=lambda:self.t));self.addCleanup(self.c.close);self.assertEqual(self.finish(c,n,k).status_code,200);self.assertEqual(len(self.c.get(BASE,headers=self.h()).json()['devices']),2)
 def test_no_auth(self):self.assertEqual(self.c.get(BASE).status_code,401)
 def test_owner_list(self):
  self.enroll();b=self.account('bob');self.assertEqual(self.c.get(BASE,headers=self.h(b)).json()['devices'],[])
 def test_no_private_key_in_database(self):
  k,d=self.enroll();raw=k.private_bytes(serialization.Encoding.DER,serialization.PrivateFormat.PKCS8,serialization.NoEncryption());self.assertNotIn(raw,self.path.read_bytes());self.assertNotIn('private_key',str(d))
 def test_revoked_session(self):
  k=self.gen();c=self.challenge(k);self.c.post('/v1/auth/logout',headers=self.h());self.assertEqual(self.finish(c,k).status_code,401)
 def test_signed_action_not_interchangeable(self):
  k,d=self.enroll();n,e=self.enroll(prior=k,prior_id=d['id']);c=self.revoke(e['id'],d['id']);z=self.gen();other=self.challenge(z,d['id']);self.assertEqual(self.post('/complete',dict(challenge_id=c['id'],approval_signature=self.sig(k,other))).status_code,403)
