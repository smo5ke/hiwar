"""Opt-in loopback reference transport for Olm v2. No encryption implementation here.
Only public keys and opaque signed envelopes; Android network integration is pending.
"""
import hashlib, re, binascii, json
from typing import Annotated, Literal
from uuid import uuid4
from pydantic import Field, StringConstraints
from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from .devices import Strict, ID, encode, decode
from security.messaging_lab.wire import canonical, verify

PROVIDER = 'hiwar-olm-v2-reference'
TTL = 7 * 86400
WINDOW = 90
SCHEMA = '''
CREATE TABLE IF NOT EXISTS olm_identities(device TEXT PRIMARY KEY REFERENCES crypto_devices(id), curve TEXT UNIQUE NOT NULL, proof TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS olm_prekeys(device TEXT NOT NULL REFERENCES olm_identities(device), public_key TEXT UNIQUE NOT NULL, proof TEXT NOT NULL, claimant TEXT, claim_id TEXT, created INTEGER NOT NULL, PRIMARY KEY(device,public_key), UNIQUE(claimant,claim_id));
CREATE TABLE IF NOT EXISTS olm_nonces(device TEXT NOT NULL, nonce TEXT NOT NULL, expires INTEGER NOT NULL, PRIMARY KEY(device,nonce));
CREATE TABLE IF NOT EXISTS olm_queue(seq INTEGER PRIMARY KEY AUTOINCREMENT, delivery TEXT UNIQUE NOT NULL, sender TEXT NOT NULL, recipient TEXT NOT NULL, mid TEXT NOT NULL, digest TEXT NOT NULL, envelope TEXT, created INTEGER NOT NULL, expires INTEGER NOT NULL, status TEXT NOT NULL, UNIQUE(sender,mid));
CREATE INDEX IF NOT EXISTS olm_inbox ON olm_queue(recipient,status,seq);
'''

def transcript(session, device, nonce, stamp, action, body):
    return canonical('HIWAR-2.1.4-COMMAND', dict(session_id=session,device_id=device,nonce=nonce,timestamp=stamp,action=action,body=body))
def binding(device, curve):
    return canonical('HIWAR-2.1.4-IDENTITY',dict(device_id=device,curve=curve,provider=PROVIDER))
def prekey_binding(device, curve, public_key):
    return canonical('HIWAR-2.1.4-PREKEY',dict(device_id=device,curve=curve,public_key=public_key,provider=PROVIDER))
def envelope_binding(sender, body):
    return canonical('HIWAR-2.1.4-ENVELOPE',dict(sender_device_id=sender,**body))

class Command(Strict):
    device_id: ID
    nonce: ID
    timestamp: Annotated[int, Field(ge=0,le=2**53-1)]
    action: Literal['publish','prekey','lookup','claim','send','sync','ack','status']
    body: dict
    signature: Annotated[str,StringConstraints(min_length=1,max_length=128,pattern=r'^[A-Za-z0-9_-]+$')]

def install(app, tx, Auth, authenticate, now, fail):
    def shape(b, fields):
        if set(b)!=set(fields): fail(422,'invalid_body')
    def uid(s):
        if type(s) is not str or not re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}',s): fail(422,'invalid_id')
        return s
    def raw(s,lo,hi):
        if type(s) is not str or len(s)>((hi+2)//3)*4 or not re.fullmatch(r'[A-Za-z0-9_-]+',s): fail(422,'invalid_encoding')
        try: b=decode(s)
        except (ValueError,binascii.Error): fail(422,'invalid_encoding')
        if not lo<=len(b)<=hi: fail(422,'invalid_size')
        return b
    def curve(s):
        if raw(s,32,32)==bytes(32): fail(422,'invalid_key')
        return s
    def signed(public,sig,data):
        raw(sig,1,80)
        try: verify(public,sig,data)
        except (ValueError,TypeError,InvalidSignature,UnsupportedAlgorithm,binascii.Error): fail(403,'invalid_signature')
    def bundle(r):
        return dict(device_id=r['id'],account_id=r['account_id'],signing_key=encode(r['public_key']),curve=r['curve'],proof=r['proof'],provider=PROVIDER)
    def identity(con,dev):
        return con.execute('SELECT d.*,i.curve,i.proof FROM crypto_devices d JOIN olm_identities i ON i.device=d.id WHERE d.id=? AND d.revoked IS NULL',(dev,)).fetchone()
    def receipt(r):
        return dict(delivery_id=r['delivery'],message_id=r['mid'],status=r['status'],expires_at=r['expires'])
    def prune(con,t):
        con.execute('DELETE FROM olm_nonces WHERE expires<=?',(t,))
        con.execute("UPDATE olm_queue SET status='expired',envelope=NULL WHERE status='queued' AND expires<=?",(t,))
        con.execute("UPDATE olm_queue SET status='revoked',envelope=NULL WHERE status='queued' AND (sender IN (SELECT id FROM crypto_devices WHERE revoked IS NOT NULL) OR recipient IN (SELECT id FROM crypto_devices WHERE revoked IS NOT NULL))")
        con.execute('DELETE FROM olm_queue WHERE expires<=?',(t-86400,))
    @app.post('/v1/olm-reference/command')
    def handle(p:Command,token:Auth):
        with tx() as con:
            t=now(); a=authenticate(con,token,t); dev=p.device_id; b=p.body
            d=con.execute('SELECT * FROM crypto_devices WHERE id=? AND account_id=? AND revoked IS NULL',(dev,a['account_id'])).fetchone()
            if not d: fail(403,'device_not_authorized')
            if abs(t-p.timestamp)>WINDOW: fail(403,'stale_command')
            try: data=transcript(a['id'],dev,p.nonce,p.timestamp,p.action,b)
            except (ValueError,TypeError,RecursionError): fail(422,'invalid_body')
            signed(d['public_key'],p.signature,data); prune(con,t)
            if con.execute('SELECT 1 FROM olm_nonces WHERE device=? AND nonce=?',(dev,p.nonce)).fetchone(): fail(409,'replayed_command')
            if con.execute('SELECT count(*) FROM olm_nonces WHERE device=?',(dev,)).fetchone()[0]>=1000: fail(429,'command_limit')
            con.execute('INSERT INTO olm_nonces VALUES(?,?,?)',(dev,p.nonce,t+2*WINDOW+1))
            if p.action=='publish':
                shape(b,['curve','proof']); c=curve(b['curve']); signed(d['public_key'],b['proof'],binding(dev,c)); old=identity(con,dev)
                if old and old['curve']!=c: fail(409,'identity_rotation_not_supported')
                if not old:
                    if con.execute('SELECT 1 FROM olm_identities WHERE curve=?',(c,)).fetchone(): fail(409,'key_unavailable')
                    con.execute('INSERT INTO olm_identities VALUES(?,?,?)',(dev,c,b['proof']))
                return {'published':True}
            own=identity(con,dev)
            if not own: fail(403,'no_olm_identity')
            if p.action=='prekey':
                shape(b,['public_key','proof']); k=curve(b['public_key']); signed(d['public_key'],b['proof'],prekey_binding(dev,own['curve'],k))
                if k==own['curve']: fail(422,'invalid_key')
                old=con.execute('SELECT * FROM olm_prekeys WHERE public_key=?',(k,)).fetchone()
                if old:
                    if old['device']!=dev: fail(409,'key_unavailable')
                    return {'published':True,'available':old['claimant'] is None}
                if con.execute('SELECT count(*) FROM olm_prekeys WHERE device=?',(dev,)).fetchone()[0]>=1000: fail(429,'prekey_history_limit')
                if con.execute('SELECT count(*) FROM olm_prekeys WHERE device=? AND claimant IS NULL',(dev,)).fetchone()[0]>=50: fail(429,'prekey_pool_full')
                con.execute('INSERT INTO olm_prekeys VALUES(?,?,?,NULL,NULL,?)',(dev,k,b['proof'],t)); return {'published':True,'available':True}
            if p.action=='lookup':
                shape(b,['username']); name=b['username']
                if type(name) is not str or not re.fullmatch(r'[a-z][a-z0-9_]{2,31}',name): fail(422,'invalid_username')
                rows=con.execute('SELECT d.*,i.curve,i.proof FROM identities a JOIN crypto_devices d ON a.id=d.account_id JOIN olm_identities i ON i.device=d.id WHERE a.username=? AND d.revoked IS NULL ORDER BY d.id',(name,))
                return {'devices':[bundle(r) for r in rows]}
            if p.action=='claim':
                shape(b,['recipient_device_id','claim_id']); recipient=uid(b['recipient_device_id']); cid=uid(b['claim_id']); peer=identity(con,recipient)
                if recipient==dev or not peer: fail(404,'recipient_unavailable')
                old=con.execute('SELECT * FROM olm_prekeys WHERE claimant=? AND claim_id=?',(dev,cid)).fetchone()
                if old and old['device']!=recipient: fail(409,'claim_conflict')
                if not old:
                    old=con.execute('SELECT * FROM olm_prekeys WHERE device=? AND claimant IS NULL ORDER BY created,public_key LIMIT 1',(recipient,)).fetchone()
                    if not old: fail(409,'no_prekey')
                    con.execute('UPDATE olm_prekeys SET claimant=?,claim_id=? WHERE public_key=?',(dev,cid,old['public_key']))
                return dict(bundle=bundle(peer),public_key=old['public_key'],proof=old['proof'])
            if p.action=='send':
                shape(b,['recipient_device_id','message_id','provider','kind','ciphertext','envelope_signature']); recipient=uid(b['recipient_device_id']); mid=uid(b['message_id'])
                if b['provider']!=PROVIDER or type(b['kind']) is not int or b['kind'] not in (0,1): fail(422,'unsupported_envelope')
                raw(b['ciphertext'],16,8192); payload={k:v for k,v in b.items() if k!='envelope_signature'}
                signed(d['public_key'],b['envelope_signature'],envelope_binding(dev,payload))
                dg=hashlib.sha256(canonical('HIWAR-2.1.4-RETRY',b)).hexdigest(); old=con.execute('SELECT * FROM olm_queue WHERE sender=? AND mid=?',(dev,mid)).fetchone()
                if old:
                    if old['digest']!=dg: fail(409,'message_conflict')
                    return receipt(old)
                if recipient==dev or not identity(con,recipient): fail(404,'recipient_unavailable')
                if con.execute("SELECT count(*) FROM olm_queue WHERE recipient=? AND status='queued'",(recipient,)).fetchone()[0]>=100: fail(429,'queue_full')
                if con.execute('SELECT count(*) FROM olm_queue WHERE sender=? AND created>?',(dev,t-86400)).fetchone()[0]>=500: fail(429,'send_limit')
                delivery=str(uuid4()); con.execute('INSERT INTO olm_queue(delivery,sender,recipient,mid,digest,envelope,created,expires,status) VALUES(?,?,?,?,?,?,?,?,?)',(delivery,dev,recipient,mid,dg,json.dumps(b,sort_keys=True),t,t+TTL,'queued'))
                return receipt(con.execute('SELECT * FROM olm_queue WHERE delivery=?',(delivery,)).fetchone())
            if p.action=='sync':
                shape(b,[]); return {'messages':[dict(delivery_id=r['delivery'],sender_device_id=r['sender'],**json.loads(r['envelope'])) for r in con.execute("SELECT * FROM olm_queue WHERE recipient=? AND status='queued' ORDER BY seq LIMIT 50",(dev,))]}
            if p.action=='ack':
                shape(b,['delivery_id']); delivery=uid(b['delivery_id']); row=con.execute('SELECT * FROM olm_queue WHERE delivery=? AND recipient=?',(delivery,dev)).fetchone()
                if not row: fail(404,'delivery_unavailable')
                if row['status']=='queued': con.execute("UPDATE olm_queue SET status='acked',envelope=NULL WHERE delivery=?",(delivery,))
                return receipt(con.execute('SELECT * FROM olm_queue WHERE delivery=?',(delivery,)).fetchone())
            shape(b,['message_id']); mid=uid(b['message_id']); row=con.execute('SELECT * FROM olm_queue WHERE sender=? AND mid=?',(dev,mid)).fetchone()
            if not row: fail(404,'message_unavailable')
            return receipt(row)
