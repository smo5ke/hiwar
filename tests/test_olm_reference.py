import os, sqlite3, tempfile, unittest
from contextlib import closing
from pathlib import Path
from uuid import uuid4
from fastapi.testclient import TestClient
from cryptography.hazmat.primitives.asymmetric import ec,x25519
from cryptography.hazmat.primitives import serialization
from cryptography.exceptions import InvalidSignature
from backend.identity_api.app import create_app
from backend.identity_api.devices import encode,decode
from backend.identity_api.olm_relay import PROVIDER,transcript,binding,prekey_binding,envelope_binding,TTL
from security.messaging_lab.wire import sign,verify

PATH='/v1/olm-reference/command'
PW='synthetic password for reference only'
def uid(): return str(uuid4())
def public(): return encode(x25519.X25519PrivateKey.generate().public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw))
class Peer:
    def __init__(self,client,name,clock,curve=None):
        self.client=client;self.clock=clock;self.name=name
        r=client.post('/v1/auth/register',json={'username':name,'password':PW});r.raise_for_status();self.a=r.json()
        self.key=ec.generate_private_key(ec.SECP256R1());self.spki=self.key.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
        r=client.post('/v1/crypto-devices/enroll-challenge',headers=self.headers,json={'public_key':encode(self.spki)});r.raise_for_status();c=r.json()
        r=client.post('/v1/crypto-devices/complete',headers=self.headers,json={'challenge_id':c['id'],'candidate_signature':sign(self.key,decode(c['transcript']))});r.raise_for_status();self.dev=r.json()['id'];self.curve=curve or public()
        self.call('publish',dict(curve=self.curve,proof=sign(self.key,binding(self.dev,self.curve)))).raise_for_status()
    @property
    def headers(self): return {'Authorization':'Bearer '+self.a['access_token']}
    def command(self,action,body,nonce=None):
        n=nonce or uid(); t=self.clock(); return dict(device_id=self.dev,nonce=n,timestamp=t,action=action,body=body,signature=sign(self.key,transcript(self.a['session_id'],self.dev,n,t,action,body)))
    def call(self,action,body): return self.client.post(PATH,headers=self.headers,json=self.command(action,body))
    def prekey(self,k=None):
        k=k or public();return k,self.call('prekey',dict(public_key=k,proof=sign(self.key,prekey_binding(self.dev,self.curve,k))))
    def claim(self,p,cid=None): return self.call('claim',dict(recipient_device_id=p.dev,claim_id=cid or uid()))
    def envelope(self,p,**kw):
        # Random opaque test bytes, deliberately NOT Olm ciphertext.
        b=dict(recipient_device_id=p.dev,message_id=uid(),provider=PROVIDER,kind=0,ciphertext=encode(os.urandom(96)));b.update(kw)
        return dict(**b,envelope_signature=sign(self.key,envelope_binding(self.dev,b)))
    def login(self):
        r=self.client.post('/v1/auth/login',json={'username':self.name,'password':PW});r.raise_for_status();self.a=r.json()
class RelayTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name)/'db';self.t=1800000000;self.clock=lambda:self.t
        self.c=TestClient(create_app(self.path,clock=self.clock,olm_reference=True));self.addCleanup(self.c.close)
        self.a=Peer(self.c,'alice',self.clock);self.b=Peer(self.c,'bob',self.clock)
    def test_lookup_and_verify(self):
        r=self.a.call('lookup',{'username':'bob'});self.assertEqual(r.status_code,200);b=r.json()['devices'][0];self.assertEqual(b['device_id'],self.b.dev);verify(self.b.spki,b['proof'],binding(self.b.dev,b['curve']))
        self.assertEqual(self.a.call('lookup',{'username':'unknown'}).json(),{'devices':[]})
    def test_claim_once_and_retry(self):
        k,r=self.b.prekey();self.assertEqual(r.status_code,200);cid=uid();r=self.a.claim(self.b,cid);self.assertEqual(r.status_code,200);self.assertEqual(r.json()['public_key'],k);verify(self.b.spki,r.json()['proof'],prekey_binding(self.b.dev,self.b.curve,k));self.assertEqual(self.a.claim(self.b,cid).json(),r.json());self.assertEqual(self.a.claim(self.b).status_code,409)
        self.assertFalse(self.b.prekey(k)[1].json()['available'])
    def test_claim_exclusive(self):
        self.b.prekey()[1].raise_for_status();z=Peer(self.c,'charlie',self.clock);self.assertEqual(self.a.claim(self.b).status_code,200);self.assertEqual(z.claim(self.b).status_code,409)
    def test_reject_bad_prekey(self):
        self.assertEqual(self.b.call('prekey',dict(public_key=public(),proof=sign(self.a.key,b'wrong'))).status_code,403)
        self.assertEqual(self.b.prekey(self.b.curve)[1].status_code,422)
    def test_identity_replacement(self):
        k=public();self.assertEqual(self.a.call('publish',dict(curve=k,proof=sign(self.a.key,binding(self.a.dev,k)))).status_code,409)
    def test_queue_and_ack(self):
        b=self.a.envelope(self.b);r=self.a.call('send',b);r.raise_for_status();v=r.json();self.assertEqual(v['status'],'queued');m=self.b.call('sync',{}).json()['messages'][0];self.assertEqual(m['ciphertext'],b['ciphertext']);verify(self.a.spki,m['envelope_signature'],envelope_binding(self.a.dev,{k:b[k] for k in b if k!='envelope_signature'}));self.assertEqual(self.a.call('sync',{}).json(),{'messages':[]});self.assertEqual(self.a.call('ack',{'delivery_id':v['delivery_id']}).status_code,404);self.assertEqual(self.b.call('ack',{'delivery_id':v['delivery_id']}).json()['status'],'acked');self.assertEqual(self.b.call('sync',{}).json(),{'messages':[]});self.assertEqual(self.a.call('status',{'message_id':b['message_id']}).json()['status'],'acked')
        with closing(sqlite3.connect(self.path)) as con:self.assertIsNone(con.execute('SELECT envelope FROM olm_queue').fetchone()[0])
    def test_retry_and_conflict(self):
        b=self.a.envelope(self.b);r=self.a.call('send',b);r.raise_for_status();self.assertEqual(self.a.call('send',b).json(),r.json());self.assertEqual(self.a.call('send',self.a.envelope(self.b,message_id=b['message_id'])).status_code,409)
    def test_reject_modified_signature(self):
        b=self.a.envelope(self.b);b['ciphertext']=encode(os.urandom(100));self.assertEqual(self.a.call('send',b).status_code,403)
    def test_reject_wrong_provider_and_kind(self):
        for args in ({'provider':'plaintext'},{'kind':2},{'kind':True},{'ciphertext':'YQ'}):self.assertEqual(self.a.call('send',self.a.envelope(self.b,**args)).status_code,422)
    def test_command_replay(self):
        c=self.a.command('sync',{});self.assertEqual(self.c.post(PATH,headers=self.a.headers,json=c).status_code,200);self.assertEqual(self.c.post(PATH,headers=self.a.headers,json=c).status_code,409);self.assertEqual(self.c.post(PATH,headers=self.b.headers,json=c).status_code,403)
    def test_revocation(self):
        self.a.call('send',self.a.envelope(self.b)).raise_for_status();self.b.prekey()[1].raise_for_status()
        with closing(sqlite3.connect(self.path)) as con,con:con.execute('UPDATE crypto_devices SET revoked=? WHERE id=?',(self.t,self.b.dev))
        self.assertEqual(self.b.call('sync',{}).status_code,403);self.assertEqual(self.a.claim(self.b).status_code,404);self.assertEqual(self.a.call('send',self.a.envelope(self.b)).status_code,404)
    def test_restart(self):
        b=self.a.envelope(self.b);self.a.call('send',b).raise_for_status();self.c.close();self.c=TestClient(create_app(self.path,clock=self.clock,olm_reference=True));self.addCleanup(self.c.close);self.a.client=self.b.client=self.c;self.assertEqual(self.b.call('sync',{}).json()['messages'][0]['message_id'],b['message_id'])
    def test_expiry(self):
        b=self.a.envelope(self.b);self.a.call('send',b).raise_for_status();self.t+=TTL;self.b.login();self.a.login();self.assertEqual(self.b.call('sync',{}).json(),{'messages':[]});self.assertEqual(self.a.call('status',{'message_id':b['message_id']}).json()['status'],'expired')
    def test_disabled(self):
        with TestClient(create_app(Path(self.tmp.name)/'disabled')) as c:self.assertEqual(c.post(PATH,json={}).status_code,404)
if __name__=='__main__':unittest.main()
