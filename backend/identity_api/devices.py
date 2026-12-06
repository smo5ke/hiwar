"""Device enrollment reference. Signing identity only, NOT an E2EE protocol."""
import base64, binascii, hashlib, secrets
from typing import Annotated, Literal
from uuid import UUID, uuid4
from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from pydantic import BaseModel, ConfigDict, StringConstraints

LIFETIME=180
MAX_DEVICES=8
MAX_HISTORY=64
SCHEMA='''
CREATE TABLE IF NOT EXISTS crypto_devices(id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES identities(id), public_key BLOB UNIQUE NOT NULL, created INTEGER NOT NULL, revoked INTEGER);
CREATE INDEX IF NOT EXISTS crypto_devices_owner ON crypto_devices(account_id);
CREATE TABLE IF NOT EXISTS device_challenges(id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES identities(id), session_id TEXT NOT NULL, purpose TEXT NOT NULL, target TEXT NOT NULL, approver TEXT, public_key BLOB, nonce TEXT NOT NULL, expires INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS device_challenges_owner ON device_challenges(account_id);
'''
B64=Annotated[str,StringConstraints(min_length=1,max_length=256,pattern=r'^[A-Za-z0-9_-]+$')]
ID=Annotated[str,StringConstraints(pattern=r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')]
class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
class Enroll(Strict):
    public_key:B64
    approver_id:ID|None=None
class Revoke(Strict):
    target_id:ID
    approver_id:ID
class Finish(Strict):
    challenge_id:ID
    candidate_signature:B64|None=None
    approval_signature:B64|None=None
class Challenge(Strict):
    id:str
    account_id:str
    session_id:str
    purpose:Literal['enroll','revoke']
    target_id:str
    approver_id:str|None
    key_sha256:str
    nonce:str
    expires_at:int
    transcript:str
class Device(Strict):
    id:str
    account_id:str
    public_key:str
    fingerprint:str
    created_at:int
    revoked_at:int|None
class DeviceList(Strict):
    devices:list[Device]

def encode(b): return base64.urlsafe_b64encode(b).rstrip(b'=').decode('ascii')
def decode(s):
    b=base64.b64decode(s+'='*(-len(s)%4),altchars=b'-_',validate=True)
    if encode(b)!=s: raise ValueError('noncanonical')
    return b

def key(raw):
    k=serialization.load_der_public_key(raw)
    if not isinstance(k,ec.EllipticCurvePublicKey) or not isinstance(k.curve,ec.SECP256R1): raise ValueError('wrong key')
    if k.public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)!=raw: raise ValueError('noncanonical key')
    return k

def fingerprint(raw): return hashlib.sha256(raw).hexdigest()
def transcript(r):
    return ('HIWAR-DEVICE-V1\n'+ '\n'.join((r['purpose'],r['id'],r['account_id'],r['session_id'],r['target'],r['approver'] or '-',fingerprint(r['public_key']) if r['public_key'] else '-',r['nonce'],str(r['expires'])))+'\n').encode('ascii')

def wire(r):
    return dict(id=r['id'],account_id=r['account_id'],session_id=r['session_id'],purpose=r['purpose'],target_id=r['target'],approver_id=r['approver'],key_sha256=fingerprint(r['public_key']) if r['public_key'] else '-',nonce=r['nonce'],expires_at=r['expires'],transcript=encode(transcript(r)))
def view(r):
    return dict(id=r['id'],account_id=r['account_id'],public_key=encode(r['public_key']),fingerprint=fingerprint(r['public_key']),created_at=r['created'],revoked_at=r['revoked'])

def install(app, tx, Auth, authenticate, now, fail):
    def active(con,owner,id):
        r=con.execute('SELECT * FROM crypto_devices WHERE id=? AND account_id=? AND revoked IS NULL',(id,owner)).fetchone()
        if r is None: fail(403,'device_not_authorized')
        return r
    def count(con,owner): return con.execute('SELECT count(*) FROM crypto_devices WHERE account_id=? AND revoked IS NULL',(owner,)).fetchone()[0]
    def enroll_policy(con,owner,approver,raw):
        n=count(con,owner)
        if n==0:
            # Never treat an account with historical devices as a new account.
            if approver is not None or con.execute('SELECT 1 FROM crypto_devices WHERE account_id=?',(owner,)).fetchone(): fail(403,'device_not_authorized')
        else: active(con,owner,approver)
        if n>=MAX_DEVICES or con.execute('SELECT count(*) FROM crypto_devices WHERE account_id=?',(owner,)).fetchone()[0]>=MAX_HISTORY: fail(409,'device_limit')
        if con.execute('SELECT 1 FROM crypto_devices WHERE public_key=?',(raw,)).fetchone(): fail(409,'key_unavailable')
    def challenge(con,r,t,purpose,target,approver,raw):
        con.execute('DELETE FROM device_challenges WHERE expires<=? OR session_id NOT IN (SELECT id FROM account_sessions)',(t,))
        if con.execute('SELECT count(*) FROM device_challenges WHERE account_id=?',(r['account_id'],)).fetchone()[0]>=8: fail(429,'challenge_limit')
        id=str(uuid4()); con.execute('INSERT INTO device_challenges VALUES(?,?,?,?,?,?,?,?,?)',(id,r['account_id'],r['id'],purpose,target,approver,raw,secrets.token_urlsafe(32),t+LIFETIME))
        return wire(con.execute('SELECT * FROM device_challenges WHERE id=?',(id,)).fetchone())
    def verify(raw,sig,data):
        if sig is None: fail(403,'invalid_proof')
        try: key(raw).verify(decode(sig),data,ec.ECDSA(hashes.SHA256()))
        except (ValueError,TypeError,InvalidSignature,binascii.Error,UnsupportedAlgorithm): fail(403,'invalid_proof')
    @app.post('/v1/crypto-devices/enroll-challenge',response_model=Challenge)
    def enroll(payload:Enroll,token:Auth):
        try: raw=decode(payload.public_key); key(raw)
        except (ValueError,TypeError,binascii.Error,UnsupportedAlgorithm): fail(422,'invalid_public_key')
        with tx() as con:
            t=now(); r=authenticate(con,token,t); enroll_policy(con,r['account_id'],payload.approver_id,raw)
            return challenge(con,r,t,'enroll',str(uuid4()),payload.approver_id,raw)
    @app.post('/v1/crypto-devices/revoke-challenge',response_model=Challenge)
    def revoke(payload:Revoke,token:Auth):
        with tx() as con:
            t=now();r=authenticate(con,token,t); owner=r['account_id']; active(con,owner,payload.approver_id); target=active(con,owner,payload.target_id)
            if count(con,owner)<=1: fail(409,'last_device')
            return challenge(con,r,t,'revoke',payload.target_id,payload.approver_id,target['public_key'])
    @app.post('/v1/crypto-devices/complete',response_model=Device)
    def complete(payload:Finish,token:Auth):
        with tx() as con:
            t=now();r=authenticate(con,token,t);owner=r['account_id']
            c=con.execute('SELECT * FROM device_challenges WHERE id=? AND account_id=? AND session_id=? AND expires>?',(payload.challenge_id,owner,r['id'],t)).fetchone()
            if c is None: fail(404,'challenge_unavailable')
            data=transcript(c)
            if c['purpose']=='enroll':
                enroll_policy(con,owner,c['approver'],c['public_key']);verify(c['public_key'],payload.candidate_signature,data)
                if c['approver']: verify(active(con,owner,c['approver'])['public_key'],payload.approval_signature,data)
                elif payload.approval_signature is not None: fail(422,'unexpected_approval')
                con.execute('INSERT INTO crypto_devices VALUES(?,?,?,?,NULL)',(c['target'],owner,c['public_key'],t))
            else:
                active(con,owner,c['target']); approver=active(con,owner,c['approver'])
                if count(con,owner)<=1: fail(409,'last_device')
                if payload.candidate_signature is not None: fail(422,'unexpected_candidate')
                verify(approver['public_key'],payload.approval_signature,data)
                con.execute('UPDATE crypto_devices SET revoked=? WHERE id=?',(t,c['target']))
            con.execute('DELETE FROM device_challenges WHERE id=?',(c['id'],))
            return view(con.execute('SELECT * FROM crypto_devices WHERE id=?',(c['target'],)).fetchone())
    @app.get('/v1/crypto-devices',response_model=DeviceList)
    def own(token:Auth):
        with tx() as con:
            r=authenticate(con,token,now()); return {'devices':[view(x) for x in con.execute('SELECT * FROM crypto_devices WHERE account_id=? ORDER BY created,id',(r['account_id'],))]}
    @app.get('/v1/crypto-directory/{account_id}',response_model=DeviceList)
    def directory(account_id:UUID,token:Auth):
        with tx() as con:
            authenticate(con,token,now()); return {'devices':[view(x) for x in con.execute('SELECT * FROM crypto_devices WHERE account_id=? AND revoked IS NULL ORDER BY created,id',(str(account_id),))]}
