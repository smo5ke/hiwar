"""Phase 1.3 local reference. No connection to legacy relay or cryptographic devices."""
import hashlib
import re
import secrets
import sqlite3
import time
from threading import BoundedSemaphore
from contextlib import contextmanager, closing
from typing import Annotated
from uuid import UUID, uuid4

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError
from fastapi import FastAPI, HTTPException, Depends, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

from backend.reference_api.app import BodyLimit
from . import devices

TTL = 3600
IDLE = 900
WINDOW = 300
PER_NAME = 5
GLOBAL = 120
MAX_SESSIONS = 10
PH = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=1, hash_len=32, salt_len=16, type=Type.ID)
SCHEMA = '''
CREATE TABLE IF NOT EXISTS identities(id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS account_sessions(id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES identities(id), token_hash TEXT UNIQUE NOT NULL, created INTEGER NOT NULL, expires INTEGER NOT NULL, last_seen INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS account_sessions_owner ON account_sessions(account_id);
CREATE TABLE IF NOT EXISTS auth_limits(bucket TEXT PRIMARY KEY, window INTEGER NOT NULL, used INTEGER NOT NULL);
'''
class Credentials(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    username: Annotated[str, StringConstraints(pattern=r'^[a-z][a-z0-9_]{2,31}$')]
    password: Annotated[str, StringConstraints(min_length=15, max_length=128)]
    @field_validator('password')
    @classmethod
    def valid_password(cls, value):
        if any(ord(c)<32 or 127<=ord(c)<160 or 0xD800<=ord(c)<=0xDFFF for c in value):
            raise ValueError('invalid password')
        return value
class SessionInfo(BaseModel):
    id: UUID
    created_at: int
    expires_at: int
    last_seen: int
    current: bool
class AuthResult(BaseModel):
    account_id: UUID
    username: str
    session_id: UUID
    access_token: str
    expires_at: int
class Me(BaseModel):
    account_id: UUID
    username: str
    session_id: UUID
    expires_at: int
class Sessions(BaseModel):
    sessions: list[SessionInfo]

def digest(value): return hashlib.sha256(value.encode('ascii')).hexdigest()
def fail(status, code): raise HTTPException(status, detail=code)

def create_app(path, *, clock=time.time, messaging_lab=False, olm_reference=False):
    @contextmanager
    def tx():
        with closing(sqlite3.connect(str(path), timeout=15, isolation_level=None)) as con:
            con.row_factory=sqlite3.Row
            con.execute('PRAGMA foreign_keys=ON')
            con.execute('BEGIN IMMEDIATE')
            try:
                yield con
                con.commit()
            except BaseException:
                con.rollback()
                raise
    with closing(sqlite3.connect(str(path))) as con, con: con.executescript(SCHEMA + devices.SCHEMA)
    dummy=PH.hash(secrets.token_urlsafe(32))
    hash_slots=BoundedSemaphore(4)
    @contextmanager
    def hashing():
        if not hash_slots.acquire(blocking=False): fail(429,"try_later")
        try: yield
        finally: hash_slots.release()
    app=FastAPI(title='HIWAR isolated identity reference', version='1.4.0', description='Development only. Account sessions do not authorize relay; device mutations require signing proofs except first-device bootstrap.', servers=[{'url':'https://localhost:8443'}])
    app.add_middleware(BodyLimit)
    @app.middleware('http')
    async def no_store(request, call_next):
        response=await call_next(request)
        response.headers['Cache-Control']='no-store'
        return response
    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc): return JSONResponse({'error':'invalid_request'},status_code=422)
    @app.exception_handler(HTTPException)
    async def error(request, exc):
        headers={'WWW-Authenticate':'Bearer'} if exc.status_code==401 else {'Retry-After':str(WINDOW)} if exc.status_code==429 else None
        return JSONResponse({'error':exc.detail}, status_code=exc.status_code, headers=headers)
    def now(): return int(clock())
    def prune(con,t):
        con.execute('DELETE FROM account_sessions WHERE expires<=? OR last_seen<=?',(t,t-IDLE))
    def reserve(username):
        # Commit rate-limit charges before returning any auth failure. Both known and unknown names count.
        t=now(); w=t//WINDOW
        with tx() as con:
            con.execute('DELETE FROM auth_limits WHERE window<?',(w,))
            buckets=[('global',GLOBAL),('name:'+username,PER_NAME)]
            counts=[con.execute('SELECT used FROM auth_limits WHERE bucket=? AND window=?',(b,w)).fetchone() for b,_ in buckets]
            if any(row and row['used']>=lim for row,(_,lim) in zip(counts,buckets)): return False
            for b,_ in buckets:
                con.execute('INSERT INTO auth_limits VALUES(?,?,1) ON CONFLICT(bucket) DO UPDATE SET used=used+1',(b,w))
            return True
    def charge(username):
        if not reserve(username): fail(429,'try_later')
    def issue(con,account,username,t):
        prune(con,t)
        if con.execute('SELECT count(*) FROM account_sessions WHERE account_id=?',(account,)).fetchone()[0]>=MAX_SESSIONS: fail(429,'session_limit')
        ident=str(uuid4()); token=secrets.token_urlsafe(32)
        con.execute('INSERT INTO account_sessions VALUES(?,?,?,?,?,?)',(ident,account,digest(token),t,t+TTL,t))
        return dict(account_id=account,username=username,session_id=ident,access_token=token,expires_at=t+TTL)
    bearer=HTTPBearer(auto_error=False)
    def token_header(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
        if credentials is None or not re.fullmatch(r'[A-Za-z0-9_-]{43}',credentials.credentials): fail(401,'unauthorized')
        return digest(credentials.credentials)
    Auth=Annotated[str,Depends(token_header)]
    def authenticate(con,token,t):
        r=con.execute('SELECT s.*,i.username FROM account_sessions s JOIN identities i ON i.id=s.account_id WHERE token_hash=? AND expires>? AND last_seen>?',(token,t,t-IDLE)).fetchone()
        if r is None: fail(401,'unauthorized')
        con.execute('UPDATE account_sessions SET last_seen=? WHERE id=?',(t,r['id']))
        return r
    @app.post('/v1/auth/register',status_code=201,response_model=AuthResult)
    def register(payload:Credentials):
        charge(payload.username)
        with hashing(): hashed=PH.hash(payload.password)
        with tx() as con:
            account=str(uuid4()); t=now()
            try: con.execute('INSERT INTO identities VALUES(?,?,?,?)',(account,payload.username,hashed,t))
            except sqlite3.IntegrityError: fail(409,'username_unavailable')
            return issue(con,account,payload.username,t)
    @app.post('/v1/auth/login',response_model=AuthResult)
    def login(payload:Credentials):
        charge(payload.username)
        with hashing(), tx() as con:
            r=con.execute('SELECT * FROM identities WHERE username=?',(payload.username,)).fetchone()
            # Same Argon2id operation for unknown identities. No password truncation.
            try: valid=PH.verify(r['password_hash'] if r else dummy,payload.password)
            except VerifyMismatchError: valid=False
            if not valid or r is None: fail(401,'invalid_credentials')
            if PH.check_needs_rehash(r['password_hash']):
                con.execute('UPDATE identities SET password_hash=? WHERE id=?',(PH.hash(payload.password),r['id']))
            return issue(con,r['id'],r['username'],now())
    @app.get('/v1/auth/me',response_model=Me)
    def me(token:Auth):
        with tx() as con:
            r=authenticate(con,token,now())
            return dict(account_id=r['account_id'],username=r['username'],session_id=r['id'],expires_at=r['expires'])
    @app.get('/v1/auth/sessions',response_model=Sessions)
    def sessions(token:Auth):
        with tx() as con:
            t=now(); r=authenticate(con,token,t); prune(con,t)
            return {'sessions':[dict(id=s['id'],created_at=s['created'],expires_at=s['expires'],last_seen=s['last_seen'],current=s['id']==r['id']) for s in con.execute('SELECT * FROM account_sessions WHERE account_id=? ORDER BY created,id',(r['account_id'],))]}
    @app.delete('/v1/auth/sessions/{session_id}',status_code=204)
    def revoke(session_id:UUID,token:Auth):
        with tx() as con:
            r=authenticate(con,token,now())
            if not con.execute('DELETE FROM account_sessions WHERE id=? AND account_id=?',(str(session_id),r['account_id'])).rowcount: fail(404,'not_found')
        return Response(status_code=204)
    @app.post('/v1/auth/logout',status_code=204)
    def logout(token:Auth):
        with tx() as con:
            r=authenticate(con,token,now()); con.execute('DELETE FROM account_sessions WHERE id=?',(r['id'],))
        return Response(status_code=204)
    @app.post('/v1/auth/logout-all',status_code=204)
    def logout_all(token:Auth):
        with tx() as con:
            r=authenticate(con,token,now()); con.execute('DELETE FROM account_sessions WHERE account_id=?',(r['account_id'],))
        return Response(status_code=204)
    devices.install(app, tx, Auth, authenticate, now, fail)
    if messaging_lab:
        from . import messaging
        with closing(sqlite3.connect(str(path))) as con, con: con.executescript(messaging.SCHEMA)
        messaging.install(app,tx,Auth,authenticate,now,fail)
    if olm_reference:
        from . import olm_relay
        with closing(sqlite3.connect(str(path))) as con, con: con.executescript(olm_relay.SCHEMA)
        olm_relay.install(app,tx,Auth,authenticate,now,fail)
    return app
