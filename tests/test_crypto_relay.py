"""Actual Linux C HPKE laboratory over a real loopback HTTP server. Not production E2EE."""
import base64
import ctypes as C
import os
from pathlib import Path
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from uuid import uuid4
import httpx

ROOT=Path(__file__).resolve().parents[1]
class Identity(C.Structure):
    _fields_=[('private_key', C.c_void_p),('public_key', C.c_ubyte*32)]
class Packet(C.Structure):
    _fields_=[('header',C.c_ubyte*81),('enc',C.c_ubyte*32),('ciphertext',C.c_ubyte*4112),('length',C.c_size_t)]
class Replay(C.Structure):
    _fields_=[('ids',(C.c_ubyte*16)*256),('count',C.c_size_t)]
U8P=C.POINTER(C.c_ubyte)

def encode(raw): return base64.b64encode(raw).decode('ascii')

@unittest.skipUnless(shutil.which('cc') and shutil.which('pkg-config'),'C compiler and pkg-config required')
class CryptoRelay(unittest.TestCase):
    def test_real_ciphertext_over_loopback(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t); libpath=path/'liblab.so'
            flags=shlex.split(subprocess.check_output(['pkg-config','--cflags','--libs','openssl'],text=True))
            subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-fPIC','-shared',str(ROOT/'security/crypto_lab/hiwar_lab.c'),'-o',str(libpath),*flags],check=True)
            lib=C.CDLL(str(libpath))
            lib.hw_identity_new.argtypes=[C.POINTER(Identity)]; lib.hw_identity_new.restype=C.c_int
            lib.hw_identity_free.argtypes=[C.POINTER(Identity)]; lib.hw_identity_free.restype=None
            lib.hw_seal.argtypes=[C.POINTER(Identity),U8P,U8P,C.c_size_t,C.POINTER(Packet)]; lib.hw_seal.restype=C.c_int
            lib.hw_open.argtypes=[C.POINTER(Identity),U8P,C.POINTER(Packet),C.POINTER(Replay),U8P,C.c_size_t,C.POINTER(C.c_size_t)]; lib.hw_open.restype=C.c_int
            a,b=Identity(),Identity()
            with socket.socket() as s: s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
            server=subprocess.Popen([sys.executable,'-m','backend.reference_api','--db',str(path/'relay.db'),'--port',str(port)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                self.assertEqual(lib.hw_identity_new(C.byref(a)),1); self.assertEqual(lib.hw_identity_new(C.byref(b)),1)
                with httpx.Client(base_url=f'http://127.0.0.1:{port}',timeout=2,trust_env=False) as client:
                    for _ in range(100):
                        if server.poll() is not None: self.fail('server exited')
                        try:
                            if client.get('/health').status_code==200: break
                        except httpx.TransportError: pass
                        time.sleep(.05)
                    else: self.fail('server not ready')
                    def register(name,identity):
                        r=client.post('/v1/accounts',json={'username':name,'provider':'hpke-lab','public_bundle_b64':encode(bytes(identity.public_key))}); self.assertEqual(r.status_code,201); return r.json()
                    aa,bb=register('alice',a),register('bob',b)
                    ah={'Authorization':'Bearer '+aa['access_token']}; bh={'Authorization':'Bearer '+bb['access_token']}
                    directory=client.get('/v1/keys/'+bb['device_id'],headers=ah).json()
                    # Independently pinned for this test, rather than trusting directory alone.
                    self.assertEqual(base64.b64decode(directory['public_bundle_b64']),bytes(b.public_key))
                    msg='رسالة اختبار حوار — synthetic only'.encode(); packet=Packet()
                    self.assertEqual(lib.hw_seal(C.byref(a),b.public_key,(C.c_ubyte*len(msg)).from_buffer_copy(msg),len(msg),C.byref(packet)),1)
                    wire=bytes(packet.header)+bytes(packet.enc)+bytes(packet.ciphertext[:packet.length])
                    self.assertNotIn(msg,wire)
                    body={'version':1,'client_message_id':str(uuid4()),'recipient_device_id':bb['device_id'],'provider':'hpke-lab','ciphertext_b64':encode(wire)}
                    r=client.post('/v1/messages',headers=ah,json=body); self.assertEqual(r.status_code,201)
                    received=client.get('/v1/sync',headers=bh).json()['messages'][0]; data=base64.b64decode(received['ciphertext_b64']); self.assertEqual(data,wire)
                    outpacket=Packet(); outpacket.header[:]=data[:81]; outpacket.enc[:]=data[81:113]; outpacket.length=len(data)-113; outpacket.ciphertext[:outpacket.length]=data[113:]
                    output=(C.c_ubyte*4096)(); n=C.c_size_t(); replay=Replay()
                    self.assertEqual(lib.hw_open(C.byref(b),a.public_key,C.byref(outpacket),C.byref(replay),output,len(output),C.byref(n)),1); self.assertEqual(bytes(output[:n.value]),msg)
                    outpacket.ciphertext[0]^=1
                    self.assertEqual(lib.hw_open(C.byref(b),a.public_key,C.byref(outpacket),C.byref(Replay()),output,len(output),C.byref(n)),0)
                    self.assertEqual(client.post('/v1/acks',headers=bh,json={'delivery_ids':[received['delivery_id']]}).status_code,200)
                    self.assertEqual(client.get('/v1/sync',headers=bh).json()['messages'],[])
                    self.assertNotIn(msg,(path/'relay.db').read_bytes())
            finally:
                lib.hw_identity_free(C.byref(a));lib.hw_identity_free(C.byref(b))
                server.terminate()
                try: server.wait(timeout=5)
                except subprocess.TimeoutExpired: server.kill();server.wait()
