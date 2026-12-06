import base64
import concurrent.futures
from contextlib import closing
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from fastapi.testclient import TestClient
from backend.reference_api.app import create_app, TTL, RECEIPT_TTL, SESSION_TTL, MAX_PAYLOAD

B64=lambda b: base64.b64encode(b).decode('ascii')
class RelayTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.db=Path(self.temp.name)/'relay.db'; self.t=1000000
        self.app=create_app(self.db, clock=lambda:self.t)
        self.c=TestClient(self.app); self.addCleanup(self.c.close)
        self.a=self.register('alice'); self.b=self.register('bob'); self.e=self.register('eve')
    def register(self,name,provider='lab',bundle=b'public fixture'):
        r=self.c.post('/v1/accounts',json={'username':name,'provider':provider,'public_bundle_b64':B64(bundle)})
        self.assertEqual(r.status_code,201,r.text); return r.json()
    def h(self,d): return {'Authorization':'Bearer '+d['access_token']}
    def env(self,target=None,**kw):
        return dict(version=1,client_message_id=str(uuid4()),recipient_device_id=(target or self.b)['device_id'],provider='lab',ciphertext_b64=B64(b'\x01\x02opaque synthetic fixture')) | kw
    def send(self,p=None,sender=None): return self.c.post('/v1/messages',headers=self.h(sender or self.a),json=p or self.env())
    def sync(self,d=None,**kw): return self.c.get('/v1/sync',headers=self.h(d or self.b),params=kw)
    def ack(self,ids,d=None): return self.c.post('/v1/acks',headers=self.h(d or self.b),json={'delivery_ids':ids})
    def sql(self,q,params=()):
        with closing(sqlite3.connect(self.db)) as con: return con.execute(q,params).fetchall()
    def test_health(self): self.assertEqual(self.c.get('/health').json()['mode'],'local-reference')
    def test_duplicate_name(self): self.assertEqual(self.c.post('/v1/accounts',json={'username':'alice','provider':'lab','public_bundle_b64':'YQ=='}).status_code,409)
    def test_invalid_name(self): self.assertEqual(self.c.post('/v1/accounts',json={'username':'A','provider':'lab','public_bundle_b64':'YQ=='}).status_code,422)
    def test_unauthenticated(self):
        for path in ['/v1/devices','/v1/sync','/v1/keys/'+self.a['device_id']]: self.assertEqual(self.c.get(path).status_code,401)
    def test_bad_token(self): self.assertEqual(self.c.get('/v1/sync',headers={'Authorization':'Bearer invalid'}).status_code,401)
    def test_token_hash_only(self):
        self.assertNotIn(self.a['access_token'],str(self.sql('SELECT * FROM sessions')))
        self.assertTrue(all(len(x[0])==64 for x in self.sql('SELECT token_hash FROM sessions')))
    def test_session_expiry(self): self.t+=SESSION_TTL; self.assertEqual(self.sync().status_code,401)
    def test_device_enroll_and_isolate(self):
        r=self.c.post('/v1/devices',headers=self.h(self.a),json={'provider':'lab','public_bundle_b64':'YQ=='})
        self.assertEqual(r.status_code,201); self.assertEqual(r.json()['account_id'],self.a['account_id'])
        self.assertEqual(len(self.c.get('/v1/devices',headers=self.h(self.a)).json()['devices']),2)
        self.assertEqual(len(self.c.get('/v1/devices',headers=self.h(self.b)).json()['devices']),1)
    def test_device_limit(self):
        with patch('backend.reference_api.app.MAX_DEVICES',1): self.assertEqual(self.c.post('/v1/devices',headers=self.h(self.a),json={'provider':'lab','public_bundle_b64':'YQ=='}).status_code,429)
    def test_directory(self):
        r=self.c.get('/v1/keys/'+self.b['device_id'],headers=self.h(self.a)); self.assertEqual(r.status_code,200); self.assertEqual(r.json()['public_bundle_b64'],B64(b'public fixture'))
    def test_directory_missing(self): self.assertEqual(self.c.get('/v1/keys/'+str(uuid4()),headers=self.h(self.a)).status_code,404)
    def test_foreign_revocation(self): self.assertEqual(self.c.delete('/v1/devices/'+self.b['device_id'],headers=self.h(self.a)).status_code,404)
    def test_revocation(self):
        delivery=self.send().json()['delivery_id']
        self.assertEqual(self.c.delete('/v1/devices/'+self.b['device_id'],headers=self.h(self.b)).status_code,204)
        self.assertEqual(self.sync().status_code,401); self.assertEqual(self.send().status_code,404)
        self.assertEqual(self.c.get('/v1/keys/'+self.b['device_id'],headers=self.h(self.a)).status_code,404)
        self.assertEqual(self.sql('SELECT status FROM receipts WHERE delivery_id=?',(delivery,)),[('revoked',)])
        self.assertEqual(self.sql('SELECT count(*) FROM queue'),[(0,)])
    def test_roundtrip_opaque(self):
        p=self.env(); receipt=self.send(p); self.assertEqual(receipt.status_code,201)
        m=self.sync().json()['messages'][0]; self.assertEqual(m['ciphertext_b64'],p['ciphertext_b64']); self.assertEqual(m['sender_device_id'],self.a['device_id']); self.assertEqual(m['client_message_id'],p['client_message_id'])
        self.assertEqual(self.sql('SELECT ciphertext FROM queue'),[(base64.b64decode(p['ciphertext_b64']),)])
    def test_foreign_sync(self): self.send(); self.assertEqual(self.sync(self.e).json()['messages'],[]); self.assertEqual(self.sync(self.a).json()['messages'],[])
    def test_no_sender_spoof(self): self.assertEqual(self.send(self.env(sender_device_id=self.e['device_id'])).status_code,422)
    def test_plaintext_field_rejected(self):
        r=self.send(self.env(plaintext='do not reflect this')); self.assertEqual(r.status_code,422); self.assertNotIn('do not reflect',r.text)
    def test_invalid_base64(self): self.assertEqual(self.send(self.env(ciphertext_b64='%%%%')).status_code,422)
    def test_noncanonical_base64(self): self.assertEqual(self.send(self.env(ciphertext_b64='YR==')).status_code,422)
    def test_payload_bound(self): self.assertEqual(self.send(self.env(ciphertext_b64=B64(b'x'*(MAX_PAYLOAD+1)))).status_code,422)
    def test_body_bound(self): self.assertEqual(self.c.post('/v1/messages',content=b'x'*100001,headers=self.h(self.a)).status_code,413)
    def test_unknown_version(self): self.assertEqual(self.send(self.env(version=2)).status_code,422)
    def test_provider_mismatch(self): self.assertEqual(self.send(self.env(provider='other')).status_code,409)
    def test_unknown_recipient(self): self.assertEqual(self.send(self.env(recipient_device_id=str(uuid4()))).status_code,404)
    def test_retry_idempotent(self):
        p=self.env(); r=self.send(p); retry=self.send(p); self.assertEqual(retry.status_code,200); self.assertEqual(r.json(),retry.json()); self.assertEqual(len(self.sync().json()['messages']),1)
    def test_retry_conflict(self):
        p=self.env(); self.send(p); self.assertEqual(self.send(p|{'ciphertext_b64':'YQ=='}).status_code,409)
    def test_concurrent_retry(self):
        p=self.env()
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex: results=list(ex.map(lambda _:self.send(p), range(8)))
        self.assertEqual(sorted(r.status_code for r in results),[200]*7+[201]); self.assertEqual(len({r.json()['delivery_id'] for r in results}),1)
    def test_ack_removes(self):
        delivery=self.send().json()['delivery_id']; self.assertEqual(self.ack([delivery]).status_code,200); self.assertEqual(self.sync().json()['messages'],[]); self.assertEqual(self.ack([delivery]).status_code,200)
    def test_ack_wrong_recipient(self):
        delivery=self.send().json()['delivery_id']; self.assertEqual(self.ack([delivery],self.e).status_code,404); self.assertEqual(len(self.sync().json()['messages']),1)
    def test_ack_atomic(self):
        delivery=self.send().json()['delivery_id']; self.assertEqual(self.ack([delivery,str(uuid4())]).status_code,404); self.assertEqual(len(self.sync().json()['messages']),1)
    def test_ack_duplicates(self):
        delivery=self.send().json()['delivery_id']; self.assertEqual(self.ack([delivery,delivery]).status_code,422)
    def test_retry_after_ack(self):
        p=self.env(); d=self.send(p).json()['delivery_id']; self.ack([d]); self.assertEqual(self.send(p).json()['status'],'acked'); self.assertEqual(self.sync().json()['messages'],[])
    def test_order_and_page(self):
        d=[self.send().json()['delivery_id'] for _ in range(3)]; first=self.sync(limit=2).json(); self.assertTrue(first['has_more']); self.assertEqual([x['delivery_id'] for x in first['messages']],d[:2]); self.ack(d[:2]); self.assertEqual([x['delivery_id'] for x in self.sync().json()['messages']],d[2:])
    def test_unacked_redelivery(self): self.send(); self.assertEqual(self.sync().json(),self.sync().json())
    def test_queue_limit(self):
        with patch('backend.reference_api.app.MAX_QUEUE',1): self.assertEqual(self.send().status_code,201); self.assertEqual(self.send().status_code,429)
    def test_expiry_and_purge(self):
        self.send(); self.t+=TTL; self.app.state.purge(); self.assertEqual(self.sql('SELECT count(*) FROM queue'),[(0,)]); self.assertEqual(self.sql('SELECT status FROM receipts'),[('expired',)]); self.t+=RECEIPT_TTL-TTL; self.app.state.purge(); self.assertEqual(self.sql('SELECT count(*) FROM receipts'),[(0,)])
    def test_restart_persists(self):
        p=self.env(); d=self.send(p).json()['delivery_id']; self.ack([d]); self.send(); app=create_app(self.db,clock=lambda:self.t)
        with TestClient(app) as c:
            self.assertEqual(c.post('/v1/messages',headers=self.h(self.a),json=p).json()['status'],'acked'); self.assertEqual(len(c.get('/v1/sync',headers=self.h(self.b)).json()['messages']),1)
    def test_no_cache(self): self.assertEqual(self.sync().headers['cache-control'],'no-store')
    def test_contract_matches_generated(self):
        schema=json.loads((Path(__file__).resolve().parents[1]/'protocol/openapi.json').read_text()); self.assertEqual(self.app.openapi(),schema); self.assertIn('HTTPBearer',schema['components']['securitySchemes'])
