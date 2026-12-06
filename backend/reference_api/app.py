"""HIWAR v1 transport contract prototype. Local synthetic data only."""
import base64
import binascii
import hashlib
import secrets
import sqlite3
import time
from contextlib import contextmanager, closing
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

MAX_BODY = 100_000
MAX_PAYLOAD = 48_000
MAX_QUEUE = 1000
MAX_DEVICES = 10
TTL = 7 * 86400
RECEIPT_TTL = 8 * 86400
SESSION_TTL = 3600
Username = Annotated[str, StringConstraints(pattern=r'^[a-z][a-z0-9_]{2,31}$')]
Provider = Annotated[str, StringConstraints(pattern=r'^[a-z0-9][a-z0-9.-]{0,63}$')]
B64Key = Annotated[str, StringConstraints(min_length=4, max_length=16384)]
B64Payload = Annotated[str, StringConstraints(min_length=4, max_length=64000)]

class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid')

def checked_b64(value: str, maximum: int) -> str:
    try:
        raw = base64.b64decode(value, validate=True)
        if not raw or len(raw) > maximum or base64.b64encode(raw).decode('ascii') != value:
            raise ValueError('invalid canonical base64')
    except (ValueError, binascii.Error):
        raise ValueError('invalid canonical base64') from None
    return value

class DeviceKeys(StrictModel):
    provider: Provider
    public_bundle_b64: B64Key
    @field_validator('public_bundle_b64')
    @classmethod
    def validate_key(cls, v): return checked_b64(v, 12288)

class Register(DeviceKeys):
    username: Username

class Envelope(StrictModel):
    version: Literal[1]
    client_message_id: UUID
    recipient_device_id: UUID
    provider: Provider
    ciphertext_b64: B64Payload
    @field_validator('ciphertext_b64')
    @classmethod
    def validate_payload(cls, v): return checked_b64(v, MAX_PAYLOAD)

class Ack(StrictModel):
    delivery_ids: Annotated[list[UUID], Field(min_length=1, max_length=50)]
    @field_validator('delivery_ids')
    @classmethod
    def unique(cls, v):
        if len(set(v)) != len(v): raise ValueError('duplicate delivery IDs')
        return v

class Enrollment(StrictModel):
    account_id: UUID
    device_id: UUID
    access_token: str
    expires_at: int
class DeviceItem(StrictModel):
    id: UUID
    provider: Provider
    revoked: bool
class DeviceList(StrictModel):
    devices: list[DeviceItem]
class KeyResult(DeviceKeys):
    device_id: UUID
class Receipt(StrictModel):
    delivery_id: UUID
    status: Literal['queued','acked','expired','revoked']
    expires_at: int
class Incoming(Envelope):
    delivery_id: UUID
    sender_device_id: UUID
    created_at: int
    expires_at: int
class SyncResult(StrictModel):
    messages: list[Incoming]
    has_more: bool
class AckResult(StrictModel):
    acknowledged: list[UUID]
class Health(StrictModel):
    status: Literal['ok']
    mode: Literal['local-reference']
class Error(StrictModel):
    error: str

class BodyLimit:
    def __init__(self, app): self.app = app
    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        chunks = bytearray()
        while True:
            message = await receive()
            if message['type'] == 'http.disconnect': return
            chunks.extend(message.get('body', b''))
            if len(chunks) > MAX_BODY:
                return await JSONResponse({'error': 'body_too_large'}, status_code=413)(scope, receive, send)
            if not message.get('more_body', False): break
        sent = False
        async def replay():
            nonlocal sent
            if sent: return await receive()
            sent = True
            return {'type': 'http.request', 'body': bytes(chunks), 'more_body': False}
        await self.app(scope, replay, send)

SCHEMA = '''
CREATE TABLE IF NOT EXISTS accounts(id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS devices(id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES accounts(id), provider TEXT NOT NULL, bundle TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, device_id TEXT NOT NULL REFERENCES devices(id), expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS receipts(delivery_id TEXT PRIMARY KEY, sender TEXT NOT NULL REFERENCES devices(id), recipient TEXT NOT NULL REFERENCES devices(id), client_id TEXT NOT NULL, digest TEXT NOT NULL, created INTEGER NOT NULL, expires INTEGER NOT NULL, status TEXT NOT NULL CHECK(status IN ('queued','acked','expired','revoked')), UNIQUE(sender,client_id,recipient));
CREATE TABLE IF NOT EXISTS queue(seq INTEGER PRIMARY KEY AUTOINCREMENT, delivery_id TEXT UNIQUE NOT NULL REFERENCES receipts(delivery_id) ON DELETE CASCADE, recipient TEXT NOT NULL REFERENCES devices(id), sender TEXT NOT NULL REFERENCES devices(id), provider TEXT NOT NULL, ciphertext BLOB NOT NULL, created INTEGER NOT NULL, expires INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS queue_recipient ON queue(recipient,seq);
CREATE INDEX IF NOT EXISTS receipt_created ON receipts(created);
CREATE INDEX IF NOT EXISTS session_expires ON sessions(expires);
'''

def fail(code, reason): raise HTTPException(code, detail=reason)
def digest_token(token): return hashlib.sha256(token.encode('ascii')).hexdigest()

def create_app(db_path: str | Path, *, clock=time.time) -> FastAPI:
    db_path = str(db_path)
    @contextmanager
    def transaction():
        con = sqlite3.connect(db_path, timeout=10, isolation_level=None)
        con.row_factory = sqlite3.Row
        try:
            con.execute('PRAGMA foreign_keys=ON')
            con.execute('BEGIN IMMEDIATE')
            yield con
            con.commit()
        except BaseException:
            con.rollback()
            raise
        finally: con.close()
    with closing(sqlite3.connect(db_path)) as con, con: con.executescript(SCHEMA)
    app = FastAPI(title='HIWAR local relay contract', version='0.3.0', description='Local synthetic-data reference only; no production authentication or crypto provider.', servers=[{'url':'http://127.0.0.1:8080'}], responses={code:{'model':Error} for code in (401,404,409,413,422,429)})
    app.add_middleware(BodyLimit)
    @app.middleware('http')
    async def no_cache(request, call_next):
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        return response
    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc): return JSONResponse({'error':'invalid_request'}, status_code=422)
    @app.exception_handler(HTTPException)
    async def error(request, exc): return JSONResponse({'error':exc.detail}, status_code=exc.status_code, headers={'WWW-Authenticate':'Bearer'} if exc.status_code == 401 else None)
    def now(): return int(clock())
    def cleanup(con, t):
        con.execute("UPDATE receipts SET status='expired' WHERE status='queued' AND expires<=?", (t,))
        con.execute('DELETE FROM queue WHERE expires<=?', (t,))
        con.execute('DELETE FROM receipts WHERE created<=?', (t-RECEIPT_TTL,))
        con.execute('DELETE FROM sessions WHERE expires<=?', (t,))
    def authenticate(con, authorization):
        if not authorization or not authorization.startswith('Bearer '): fail(401,'unauthorized')
        token = authorization[7:]
        if len(token) != 43 or not token.isascii() or not all(c.isalnum() or c in '-_' for c in token): fail(401,'unauthorized')
        d = con.execute('SELECT d.* FROM devices d JOIN sessions s ON s.device_id=d.id WHERE s.token_hash=? AND s.expires>? AND d.revoked=0',(digest_token(token), now())).fetchone()
        if d is None: fail(401,'unauthorized')
        return d
    def add_device(con, account, payload):
        ident, token, expiry = str(uuid4()), secrets.token_urlsafe(32), now()+SESSION_TTL
        con.execute('INSERT INTO devices(id,account_id,provider,bundle) VALUES(?,?,?,?)',(ident,account,payload.provider,payload.public_bundle_b64))
        con.execute('INSERT INTO sessions VALUES(?,?,?)',(digest_token(token),ident,expiry))
        return {'account_id':account,'device_id':ident,'access_token':token,'expires_at':expiry}
    bearer = HTTPBearer(auto_error=False)
    def auth_header(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
        return None if credentials is None else "Bearer " + credentials.credentials
    Auth = Annotated[str | None, Depends(auth_header)]
    @app.get('/health', response_model=Health)
    def health(): return {'status':'ok','mode':'local-reference'}
    @app.post('/v1/accounts', status_code=201, response_model=Enrollment)
    def register(payload: Register):
        with transaction() as con:
            account = str(uuid4())
            try: con.execute('INSERT INTO accounts VALUES(?,?)',(account,payload.username))
            except sqlite3.IntegrityError: fail(409,'username_unavailable')
            return add_device(con, account, payload)
    @app.get('/v1/devices', response_model=DeviceList)
    def devices(authorization: Auth):
        with transaction() as con:
            d=authenticate(con,authorization)
            return {'devices':[dict(r) for r in con.execute('SELECT id,provider,revoked FROM devices WHERE account_id=? ORDER BY id',(d['account_id'],))]}
    @app.post('/v1/devices', status_code=201, response_model=Enrollment)
    def enroll(payload: DeviceKeys, authorization: Auth):
        with transaction() as con:
            d=authenticate(con,authorization)
            if con.execute('SELECT COUNT(*) FROM devices WHERE account_id=? AND revoked=0',(d['account_id'],)).fetchone()[0]>=MAX_DEVICES: fail(429,'device_limit')
            return add_device(con,d['account_id'],payload)
    @app.delete('/v1/devices/{device_id}',status_code=204)
    def revoke(device_id: UUID, authorization: Auth):
        with transaction() as con:
            d=authenticate(con,authorization)
            target=str(device_id)
            peer=con.execute('SELECT id FROM devices WHERE id=? AND account_id=?',(target,d['account_id'])).fetchone()
            if not peer: fail(404,'not_found')
            con.execute("UPDATE devices SET revoked=1,bundle='' WHERE id=?",(target,))
            con.execute('DELETE FROM sessions WHERE device_id=?',(target,))
            con.execute("UPDATE receipts SET status='revoked' WHERE recipient=? AND status='queued'",(target,))
            con.execute('DELETE FROM queue WHERE recipient=?',(target,))
        return Response(status_code=204)
    @app.get('/v1/keys/{device_id}', response_model=KeyResult)
    def keys(device_id: UUID, authorization: Auth):
        with transaction() as con:
            authenticate(con,authorization)
            r=con.execute('SELECT id,provider,bundle FROM devices WHERE id=? AND revoked=0',(str(device_id),)).fetchone()
            if not r: fail(404,'not_found')
            return {'device_id':r['id'],'provider':r['provider'],'public_bundle_b64':r['bundle']}
    @app.post('/v1/messages',status_code=201, response_model=Receipt, responses={200:{'model':Receipt}})
    def submit(payload: Envelope, response: Response, authorization: Auth):
        with transaction() as con:
            sender=authenticate(con,authorization)
            t=now(); cleanup(con,t)
            recipient=str(payload.recipient_device_id); client=str(payload.client_message_id)
            raw=base64.b64decode(payload.ciphertext_b64)
            fingerprint=hashlib.sha256(payload.provider.encode()+b'\0'+raw).hexdigest()
            old=con.execute('SELECT * FROM receipts WHERE sender=? AND client_id=? AND recipient=?',(sender['id'],client,recipient)).fetchone()
            if old:
                if old['digest']!=fingerprint: fail(409,'idempotency_conflict')
                response.status_code=200
                return receipt(old)
            target=con.execute('SELECT * FROM devices WHERE id=? AND revoked=0',(recipient,)).fetchone()
            if not target: fail(404,'not_found')
            if target['provider']!=payload.provider or sender['provider']!=payload.provider: fail(409,'provider_mismatch')
            if con.execute('SELECT COUNT(*) FROM queue WHERE recipient=?',(recipient,)).fetchone()[0]>=MAX_QUEUE: fail(429,'queue_full')
            delivery=str(uuid4()); expiry=t+TTL
            con.execute('INSERT INTO receipts VALUES(?,?,?,?,?,?,?,?)',(delivery,sender['id'],recipient,client,fingerprint,t,expiry,'queued'))
            con.execute('INSERT INTO queue(delivery_id,recipient,sender,provider,ciphertext,created,expires) VALUES(?,?,?,?,?,?,?)',(delivery,recipient,sender['id'],payload.provider,raw,t,expiry))
            return {'delivery_id':delivery,'status':'queued','expires_at':expiry}
    def receipt(row): return {'delivery_id':row['delivery_id'],'status':row['status'],'expires_at':row['expires']}
    @app.get('/v1/sync', response_model=SyncResult)
    def sync(authorization: Auth, limit: Annotated[int, Query(ge=1,le=50)]=20):
        with transaction() as con:
            d=authenticate(con,authorization); cleanup(con,now())
            rows=con.execute('SELECT q.*,r.client_id FROM queue q JOIN receipts r ON r.delivery_id=q.delivery_id WHERE q.recipient=? ORDER BY q.seq LIMIT ?',(d['id'],limit+1)).fetchall()
            return {'messages':[{'version':1,'delivery_id':r['delivery_id'],'client_message_id':r['client_id'],'sender_device_id':r['sender'],'recipient_device_id':r['recipient'],'provider':r['provider'],'ciphertext_b64':base64.b64encode(r['ciphertext']).decode(),'created_at':r['created'],'expires_at':r['expires']} for r in rows[:limit]],'has_more':len(rows)>limit}
    @app.post('/v1/acks', response_model=AckResult)
    def ack(payload: Ack, authorization: Auth):
        with transaction() as con:
            d=authenticate(con,authorization); cleanup(con,now())
            for item in payload.delivery_ids:
                r=con.execute('SELECT status FROM receipts WHERE delivery_id=? AND recipient=?',(str(item),d['id'])).fetchone()
                if not r or r['status'] not in ('queued','acked'): fail(404,'not_found')
                con.execute("UPDATE receipts SET status='acked' WHERE delivery_id=?",(str(item),))
                con.execute('DELETE FROM queue WHERE delivery_id=?',(str(item),))
            return {'acknowledged':[str(item) for item in payload.delivery_ids]}
    def purge():
        with transaction() as con: cleanup(con,now())
    app.state.purge=purge
    return app
