"""Synthetic local endpoint. Keys in memory, never sent to relay. Not Android/production."""
import ctypes as C, os, sqlite3, time, hmac
from contextlib import closing
from uuid import uuid4
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives import serialization
from .wire import *
class Hpke:
    def __init__(self,path):
        self.lib=C.CDLL(str(path)); p=C.c_char_p; n=C.c_size_t
        self.lib.seal.argtypes=[p,p,p,n,p,n,p,p];self.lib.seal.restype=C.c_int
        self.lib.open_packet.argtypes=[p,p,p,n,p,p,n,p];self.lib.open_packet.restype=C.c_int
    def seal(self,sk,pk,a,pt):
        if len(sk)!=32 or len(pk)!=32 or not 0<len(pt)<=4096: raise ValueError('bounds')
        e=C.create_string_buffer(32); c=C.create_string_buffer(len(pt)+16)
        if self.lib.seal(sk,pk,a,len(a),pt,len(pt),e,c)!=1: raise ValueError('encryption failed')
        return encode(e.raw),encode(c.raw)
    def open(self,sk,pk,a,e,c):
        e,c=decode(e),decode(c)
        if len(sk)!=32 or len(pk)!=32 or len(e)!=32 or not 16<len(c)<=4112: raise ValueError('bounds')
        p=C.create_string_buffer(len(c)-16)
        if self.lib.open_packet(sk,pk,a,len(a),e,c,len(c),p)!=1: raise ValueError('authentication failed')
        return p.raw
class Endpoint:
    def __init__(self,http,account,device,signer,engine,seen_path,clock=time.time,private=None):
        self.http=http;self.account=account;self.device=device;self.signer=signer;self.engine=engine;self.clock=clock;self.seen_path=seen_path
        self.private=private or x25519.X25519PrivateKey.generate();self.pins={}
        self.pub=encode(self.private.public_key().public_bytes_raw()); self.sk=self.private.private_bytes_raw()
        with closing(sqlite3.connect(seen_path)) as con,con: con.execute('CREATE TABLE IF NOT EXISTS seen(recipient TEXT,sender TEXT,message TEXT,PRIMARY KEY(recipient,sender,message))')
    def call(self,action,body):
        nonce=str(uuid4());stamp=int(self.clock()); data=command(self.account['session_id'],self.device,nonce,stamp,action,body)
        return self.http.post('/v1/e2ee-lab/command',headers={'Authorization':'Bearer '+self.account['access_token']},json=dict(device_id=self.device,nonce=nonce,timestamp=stamp,action=action,body=body,signature=sign(self.signer,data)))
    def publish(self): return self.call('publish',{'public_key':self.pub,'proof':sign(self.signer,binding(self.device,self.pub))})
    def trust(self,bundle,expected_fingerprint):
        if bundle['provider']!=PROVIDER or len(decode(bundle['public_key']))!=32: raise ValueError('provider/key')
        verify(decode(bundle['signing_key']),bundle['proof'],binding(bundle['device_id'],bundle['public_key']))
        f=fingerprint(bundle)
        if not hmac.compare_digest(f,expected_fingerprint): raise ValueError('fingerprint mismatch')
        old=self.pins.get(bundle['device_id']);
        if old and fingerprint(old)!=f: raise ValueError('pinned key changed')
        self.pins[bundle['device_id']]=dict(bundle)
    def make(self,recipient,pt,mid=None):
        b=self.pins[recipient];mid=mid or str(uuid4());e,c=self.engine.seal(self.sk,decode(b['public_key']),aad(self.device,recipient,mid),pt)
        return dict(recipient_device_id=recipient,message_id=mid,enc=e,ciphertext=c,provider=PROVIDER)
    def receive(self,packet):
        s=packet['sender_device_id'];m=packet['message_id']
        if packet['recipient_device_id']!=self.device or packet['provider']!=PROVIDER: raise ValueError('wrong destination/provider')
        pt=self.engine.open(self.sk,decode(self.pins[s]['public_key']),aad(s,self.device,m),packet['enc'],packet['ciphertext'])
        try:
            with closing(sqlite3.connect(self.seen_path)) as con,con: con.execute('INSERT INTO seen VALUES(?,?,?)',(self.device,s,m))
        except sqlite3.IntegrityError: raise ValueError('replay') from None
        return pt
