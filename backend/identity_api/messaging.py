"""Opt-in local research relay. Does not import endpoint encryption or hold private keys."""
import hashlib, re, binascii
from typing import Literal, Annotated
from uuid import UUID,uuid4
from pydantic import Field, StringConstraints
from cryptography.exceptions import InvalidSignature,UnsupportedAlgorithm
from .devices import Strict, ID, encode, decode
from security.messaging_lab.wire import PROVIDER,canonical,command,binding,verify
TTL=7*86400; WINDOW=90; MAX_QUEUE=100; MAX_SEND_WINDOW=500; MAX_NONCES=1000
SCHEMA='''
CREATE TABLE IF NOT EXISTS lab_keys(device_id TEXT PRIMARY KEY REFERENCES crypto_devices(id), public_key TEXT UNIQUE NOT NULL, proof TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS lab_nonces(device_id TEXT NOT NULL, nonce TEXT NOT NULL, expires INTEGER NOT NULL, PRIMARY KEY(device_id,nonce));
CREATE TABLE IF NOT EXISTS lab_messages(delivery_id TEXT PRIMARY KEY, sender TEXT NOT NULL, recipient TEXT NOT NULL, message_id TEXT NOT NULL, digest TEXT NOT NULL, enc TEXT, ciphertext TEXT, created INTEGER NOT NULL, expires INTEGER NOT NULL, status TEXT NOT NULL, UNIQUE(sender,message_id));
CREATE INDEX IF NOT EXISTS lab_inbox ON lab_messages(recipient,status,created,delivery_id);
'''
class Command(Strict):
    device_id:ID
    nonce:ID
    timestamp:Annotated[int,Field(ge=0,le=2**53-1)]
    action:Literal['publish','directory','send','sync','ack','status']
    body:dict
    signature:Annotated[str,StringConstraints(min_length=1,max_length=256,pattern=r'^[A-Za-z0-9_-]+$')]

def install(app,tx,Auth,authenticate,now,fail):
    def shape(body,fields):
        if set(body)!=set(fields): fail(422,'invalid_body')
    def uid(s):
        try:
            if type(s) is str and str(UUID(s))==s: return s
        except ValueError: pass
        fail(422,'invalid_id')
    def raw(s,lo,hi):
        if type(s) is not str or len(s)>((hi+2)//3)*4 or not re.fullmatch(r'[A-Za-z0-9_-]+',s): fail(422,'invalid_encoding')
        try: b=decode(s)
        except (ValueError,binascii.Error): fail(422,'invalid_encoding')
        if not lo<=len(b)<=hi: fail(422,'invalid_size')
        return b
    def signed(public,sig,data):
        try: verify(public,sig,data)
        except (ValueError,TypeError,InvalidSignature,UnsupportedAlgorithm,binascii.Error): fail(403,'invalid_device_signature')
    def prune(con,t):
        con.execute('DELETE FROM lab_nonces WHERE expires<=?',(t,))
        con.execute("UPDATE lab_messages SET status='expired',enc=NULL,ciphertext=NULL WHERE status='queued' AND expires<=?",(t,))
        con.execute("UPDATE lab_messages SET status='revoked',enc=NULL,ciphertext=NULL WHERE status='queued' AND (sender IN (SELECT id FROM crypto_devices WHERE revoked IS NOT NULL) OR recipient IN (SELECT id FROM crypto_devices WHERE revoked IS NOT NULL))")
        con.execute('DELETE FROM lab_messages WHERE expires<=?',(t-86400,))
    def bundle(row):
        return dict(device_id=row['id'],account_id=row['account_id'],signing_key=encode(row['signing']),public_key=row['public_key'],proof=row['proof'],provider=PROVIDER)
    def receipt(row): return dict(delivery_id=row['delivery_id'],message_id=row['message_id'],status=row['status'],expires_at=row['expires'])
    @app.post('/v1/e2ee-lab/command')
    def handle(p:Command,token:Auth):
        with tx() as con:
            t=now(); a=authenticate(con,token,t); d=con.execute('SELECT * FROM crypto_devices WHERE id=? AND account_id=? AND revoked IS NULL',(p.device_id,a['account_id'])).fetchone()
            if not d: fail(403,'device_not_authorized')
            if abs(t-p.timestamp)>WINDOW: fail(403,'stale_command')
            try: transcript=command(a['id'],p.device_id,p.nonce,p.timestamp,p.action,p.body)
            except (ValueError,TypeError,RecursionError): fail(422,'invalid_body')
            signed(d['public_key'],p.signature,transcript)
            prune(con,t)
            if con.execute('SELECT 1 FROM lab_nonces WHERE device_id=? AND nonce=?',(p.device_id,p.nonce)).fetchone(): fail(409,'replayed_command')
            if con.execute('SELECT count(*) FROM lab_nonces WHERE device_id=?',(p.device_id,)).fetchone()[0]>=MAX_NONCES: fail(429,'command_limit')
            con.execute('INSERT INTO lab_nonces VALUES(?,?,?)',(p.device_id,p.nonce,t+2*WINDOW+1))
            b=p.body; action=p.action; dev=p.device_id
            if action=='publish':
                shape(b,['public_key','proof']); pub=raw(b['public_key'],32,32);raw(b['proof'],1,128)
                if pub==bytes(32): fail(422,'invalid_key')
                signed(d['public_key'],b['proof'],binding(dev,b['public_key']))
                old=con.execute('SELECT * FROM lab_keys WHERE device_id=?',(dev,)).fetchone()
                if old and old['public_key']!=b['public_key']: fail(409,'key_rotation_not_supported')
                if not old:
                    if con.execute('SELECT 1 FROM lab_keys WHERE public_key=?',(b['public_key'],)).fetchone(): fail(409,'key_unavailable')
                    con.execute('INSERT INTO lab_keys VALUES(?,?,?)',(dev,b['public_key'],b['proof']))
                return {'published':True}
            if action=='directory':
                shape(b,['account_id']); owner=uid(b['account_id'])
                return {'devices':[bundle(r) for r in con.execute('SELECT d.id,d.account_id,d.public_key AS signing,k.public_key,k.proof FROM crypto_devices d JOIN lab_keys k ON d.id=k.device_id WHERE d.account_id=? AND d.revoked IS NULL ORDER BY d.id',(owner,))]}
            if not con.execute('SELECT 1 FROM lab_keys WHERE device_id=?',(dev,)).fetchone(): fail(403,'no_messaging_key')
            if action=='send':
                shape(b,['recipient_device_id','message_id','enc','ciphertext','provider']); recipient=uid(b['recipient_device_id']);mid=uid(b['message_id'])
                if b['provider']!=PROVIDER: fail(422,'unsupported_provider')
                raw(b['enc'],32,32);raw(b['ciphertext'],17,4112)
                dg=hashlib.sha256(canonical('HIWAR-2.1-ENVELOPE',b)).hexdigest()
                old=con.execute('SELECT * FROM lab_messages WHERE sender=? AND message_id=?',(dev,mid)).fetchone()
                if old:
                    if old['digest']!=dg: fail(409,'message_conflict')
                    return receipt(old)
                if not con.execute('SELECT 1 FROM crypto_devices d JOIN lab_keys k ON d.id=k.device_id WHERE d.id=? AND d.revoked IS NULL',(recipient,)).fetchone(): fail(404,'recipient_unavailable')
                if con.execute("SELECT count(*) FROM lab_messages WHERE recipient=? AND status='queued'",(recipient,)).fetchone()[0]>=MAX_QUEUE: fail(429,'queue_full')
                if con.execute('SELECT count(*) FROM lab_messages WHERE sender=? AND created>?',(dev,t-86400)).fetchone()[0]>=MAX_SEND_WINDOW: fail(429,'send_limit')
                delivery=str(uuid4());con.execute('INSERT INTO lab_messages VALUES(?,?,?,?,?,?,?,?,?,?)',(delivery,dev,recipient,mid,dg,b['enc'],b['ciphertext'],t,t+TTL,'queued'))
                return receipt(con.execute('SELECT * FROM lab_messages WHERE delivery_id=?',(delivery,)).fetchone())
            if action=='sync':
                shape(b,[])
                return {'messages':[dict(delivery_id=r['delivery_id'],sender_device_id=r['sender'],recipient_device_id=r['recipient'],message_id=r['message_id'],enc=r['enc'],ciphertext=r['ciphertext'],provider=PROVIDER) for r in con.execute("SELECT * FROM lab_messages WHERE recipient=? AND status='queued' ORDER BY created,delivery_id LIMIT 50",(dev,))]}
            if action=='ack':
                shape(b,['delivery_id']); delivery=uid(b['delivery_id']);row=con.execute('SELECT * FROM lab_messages WHERE delivery_id=? AND recipient=?',(delivery,dev)).fetchone()
                if not row: fail(404,'delivery_unavailable')
                if row['status']=='queued': con.execute("UPDATE lab_messages SET status='acked',enc=NULL,ciphertext=NULL WHERE delivery_id=?",(delivery,))
                return receipt(con.execute('SELECT * FROM lab_messages WHERE delivery_id=?',(delivery,)).fetchone())
            shape(b,['message_id']);mid=uid(b['message_id']);r=con.execute('SELECT * FROM lab_messages WHERE sender=? AND message_id=?',(dev,mid)).fetchone()
            if not r: fail(404,'message_unavailable')
            return receipt(r)
