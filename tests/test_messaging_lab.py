import sqlite3, subprocess, tempfile, unittest
from contextlib import closing
from pathlib import Path
from uuid import uuid4
from fastapi.testclient import TestClient
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization
from backend.identity_api.app import create_app
from backend.identity_api.messaging import TTL
from security.messaging_lab.client import Endpoint,Hpke
from security.messaging_lab.wire import *
ROOT=Path(__file__).resolve().parents[1]
PW='synthetic messaging password only'
def register(http,name,engine,seen,clock):
 r=http.post('/v1/auth/register',json={'username':name,'password':PW});r.raise_for_status();a=r.json();h={'Authorization':'Bearer '+a['access_token']}
 k=ec.generate_private_key(ec.SECP256R1());pub=k.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
 r=http.post('/v1/crypto-devices/enroll-challenge',headers=h,json={'public_key':encode(pub)});r.raise_for_status();c=r.json()
 r=http.post('/v1/crypto-devices/complete',headers=h,json={'challenge_id':c['id'],'candidate_signature':sign(k,decode(c['transcript']))});r.raise_for_status();d=r.json()
 e=Endpoint(http,a,d['id'],k,engine,seen,clock);e.publish().raise_for_status();return e
def actual_bundle(e):
 return dict(device_id=e.device,account_id=e.account['account_id'],signing_key=encode(e.signer.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)),public_key=e.pub,provider=PROVIDER,proof=sign(e.signer,binding(e.device,e.pub)))
def trust(a,b):
 r=a.call('directory',{'account_id':b.account['account_id']});r.raise_for_status();bundle=next(x for x in r.json()['devices'] if x['device_id']==b.device);a.trust(bundle,fingerprint(actual_bundle(b)))
def send(a,b,pt=b'hello'):
 body=a.make(b.device,pt);r=a.call('send',body);r.raise_for_status();return body,r.json()
def inbox(e):
 r=e.call('sync',{});r.raise_for_status();return r.json()['messages']
class MessagingTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.build=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.build.cleanup);p=Path(cls.build.name)/'hpke.so';subprocess.run([str(ROOT/'scripts/build_messaging_lab.sh'),str(p)],check=True);cls.engine=Hpke(p)
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.path=self.root/'server';self.t=1800000000;self.clock=lambda:self.t
  self.c=TestClient(create_app(self.path,clock=self.clock,messaging_lab=True));self.addCleanup(self.c.close)
  self.a=register(self.c,'alice',self.engine,self.root/'a',self.clock);self.b=register(self.c,'bob',self.engine,self.root/'b',self.clock);trust(self.a,self.b);trust(self.b,self.a)
 def test_roundtrip_and_ack(self):
  text='مرحبا من حوار 🔐'.encode();_,r=send(self.a,self.b,text);self.assertEqual(self.b.receive(inbox(self.b)[0]),text);self.assertEqual(self.b.call('ack',{'delivery_id':r['delivery_id']}).json()['status'],'acked');self.assertEqual(inbox(self.b),[]);self.assertEqual(self.a.call('status',{'message_id':r['message_id']}).json()['status'],'acked')
 def test_bidirectional_binary(self):
  send(self.b,self.a,bytes(range(256)));self.assertEqual(self.a.receive(inbox(self.a)[0]),bytes(range(256)))
 def test_ciphertext_only(self):
  secret=b'private unique plaintext marker 029328';body,r=send(self.a,self.b,secret);self.assertNotIn(secret,self.path.read_bytes());self.assertNotIn(self.a.sk,self.path.read_bytes());self.assertNotIn(self.b.sk,self.path.read_bytes());self.assertNotIn(secret.decode(),str(inbox(self.b)));self.assertNotEqual(decode(body['ciphertext']),secret)
 def test_randomized(self):
  one=self.a.make(self.b.device,b'x');two=self.a.make(self.b.device,b'x',one['message_id']);self.assertNotEqual(one['enc'],two['enc']);self.assertNotEqual(one['ciphertext'],two['ciphertext'])
 def test_tamper(self):
  send(self.a,self.b);p=inbox(self.b)[0]
  for field in ('enc','ciphertext'):
   q=dict(p);v=bytearray(decode(q[field]));v[-1]^=1;q[field]=encode(v)
   with self.assertRaises(ValueError):self.b.receive(q)
  self.assertEqual(self.b.receive(p),b'hello')
 def test_header_tamper(self):
  send(self.a,self.b);p=inbox(self.b)[0]
  for field,value in [('message_id',str(uuid4())),('recipient_device_id',self.a.device),('provider','plain')]:
   with self.assertRaises(ValueError):self.b.receive(dict(p,**{field:value}))
 def test_wrong_private_key(self):
  send(self.a,self.b);p=inbox(self.b)[0];z=Endpoint(self.c,self.b.account,self.b.device,self.b.signer,self.engine,self.root/'z',self.clock);trust(z,self.a)
  with self.assertRaises(ValueError):z.receive(p)
 def test_replay_persistent(self):
  send(self.a,self.b);p=inbox(self.b)[0];self.b.receive(p);z=Endpoint(self.c,self.b.account,self.b.device,self.b.signer,self.engine,self.root/'b',self.clock,private=self.b.private);trust(z,self.a)
  with self.assertRaisesRegex(ValueError,'replay'):z.receive(p)
 def test_out_of_order(self):
  send(self.a,self.b,b'one');send(self.a,self.b,b'two');self.assertEqual(set(self.b.receive(p) for p in reversed(inbox(self.b))),{b'one',b'two'})
 def test_retry_conflict(self):
  body,r=send(self.a,self.b);self.assertEqual(self.a.call('send',body).json(),r);self.assertEqual(len(inbox(self.b)),1);changed=self.a.make(self.b.device,b'new',body['message_id']);self.assertEqual(self.a.call('send',changed).status_code,409)
 def test_isolation(self):
  _,r=send(self.a,self.b);self.assertEqual(inbox(self.a),[]);self.assertEqual(self.a.call('ack',{'delivery_id':r['delivery_id']}).status_code,404);self.assertEqual(self.b.call('status',{'message_id':r['message_id']}).status_code,404)
 def test_stolen_token_no_signer(self):
  z=Endpoint(self.c,self.b.account,self.b.device,self.a.signer,self.engine,self.root/'z',self.clock);self.assertEqual(z.call('sync',{}).status_code,403)
 def test_cross_account_device(self):
  z=Endpoint(self.c,self.a.account,self.b.device,self.b.signer,self.engine,self.root/'z',self.clock);self.assertEqual(z.call('sync',{}).status_code,403)
 def test_signed_command_replay_and_mutation(self):
  n=str(uuid4());stamp=self.t;body={};p=dict(device_id=self.b.device,nonce=n,timestamp=stamp,action='sync',body=body,signature=sign(self.b.signer,command(self.b.account['session_id'],self.b.device,n,stamp,'sync',body)));h={'Authorization':'Bearer '+self.b.account['access_token']};path='/v1/e2ee-lab/command'
  self.assertEqual(self.c.post(path,headers=h,json=dict(p,action='send')).status_code,403);self.assertEqual(self.c.post(path,headers=h,json=p).status_code,200);self.assertEqual(self.c.post(path,headers=h,json=p).status_code,409)
 def test_stale(self):
  self.b.clock=lambda:self.t-91;self.assertEqual(self.b.call('sync',{}).status_code,403)
 def test_no_fallback_and_bounds(self):
  p=self.a.make(self.b.device,b'hello');self.assertEqual(self.a.call('send',dict(p,provider='plain')).status_code,422);self.assertEqual(self.a.call('send',dict(p,ciphertext='YWJj')).status_code,422)
  for pt in (b'',b'x'*4097):
   with self.assertRaises(ValueError):self.a.make(self.b.device,pt)
 def test_maximum(self):
  pt=b'x'*4096;send(self.a,self.b,pt);self.assertEqual(self.b.receive(inbox(self.b)[0]),pt)
 def test_key_substitution(self):
  b=actual_bundle(self.b);b['public_key']=self.a.pub
  from cryptography.exceptions import InvalidSignature
  with self.assertRaises(InvalidSignature):self.a.trust(b,fingerprint(actual_bundle(self.b)))
  with self.assertRaises(ValueError):self.a.trust(actual_bundle(self.b),'0'*64)
 def test_key_rotation_rejected(self):
  z=Endpoint(self.c,self.a.account,self.a.device,self.a.signer,self.engine,self.root/'z',self.clock);self.assertEqual(z.publish().status_code,409)
 def test_no_unverified_recipient(self):
  self.a.pins.clear()
  with self.assertRaises(KeyError):self.a.make(self.b.device,b'x')
 def test_restart_queue(self):
  _,r=send(self.a,self.b);self.c.close();self.c=TestClient(create_app(self.path,clock=self.clock,messaging_lab=True));self.addCleanup(self.c.close);self.a.http=self.b.http=self.c;self.assertEqual(self.b.receive(inbox(self.b)[0]),b'hello');self.assertEqual(self.b.call('ack',{'delivery_id':r['delivery_id']}).status_code,200)
 def test_expiry(self):
  _,r=send(self.a,self.b);self.t+=TTL;res=self.c.post('/v1/auth/login',json={'username':'bob','password':PW});res.raise_for_status();self.b.account=res.json();self.assertEqual(inbox(self.b),[]);self.assertEqual(self.b.call('ack',{'delivery_id':r['delivery_id']}).json()['status'],'expired')
 def test_revoked_device(self):
  send(self.a,self.b)
  with closing(sqlite3.connect(self.path)) as c, c:c.execute('UPDATE crypto_devices SET revoked=? WHERE id=?',(self.t,self.b.device))
  self.assertEqual(self.b.call('sync',{}).status_code,403);self.assertEqual(self.a.call('send',self.a.make(self.b.device,b'x')).status_code,404)
 def test_session_revocation(self):
  self.c.post('/v1/auth/logout',headers={'Authorization':'Bearer '+self.b.account['access_token']});self.assertEqual(self.b.call('sync',{}).status_code,401)
 def test_disabled_by_default(self):
  with TestClient(create_app(self.root/'disabled')) as c:self.assertEqual(c.post('/v1/e2ee-lab/command',json={}).status_code,404)
