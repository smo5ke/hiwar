"""Canonical, versioned application envelopes; not a new crypto primitive."""
import json, hashlib
from backend.identity_api.devices import encode,decode,key
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
PROVIDER='research-hpke-auth-v1'
def canonical(domain, obj):
    return domain.encode('ascii')+b'\n'+json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')
def sign(k,data): return encode(k.sign(data,ec.ECDSA(hashes.SHA256())))
def verify(raw,sig,data): key(raw).verify(decode(sig),data,ec.ECDSA(hashes.SHA256()))
def binding(device,public): return canonical('HIWAR-2.1-BIND',{'device_id':device,'public_key':public,'provider':PROVIDER})
def aad(sender,recipient,mid): return canonical('HIWAR-2.1-AAD',{'sender':sender,'recipient':recipient,'message_id':mid,'provider':PROVIDER})
def command(session,device,nonce,stamp,action,body): return canonical('HIWAR-2.1-COMMAND',dict(session_id=session,device_id=device,nonce=nonce,timestamp=stamp,action=action,body=body))
def fingerprint(bundle): return hashlib.sha256(canonical('HIWAR-2.1-CONTACT', {k:bundle[k] for k in ('device_id','account_id','signing_key','public_key','provider')})).hexdigest()
