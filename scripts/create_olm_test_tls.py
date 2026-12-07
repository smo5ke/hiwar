"""Create disposable local TLS material. No production deployment, no private CA key on disk."""
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID

def create(path: Path):
    path=path.expanduser().resolve()
    root=Path(__file__).resolve().parents[1]
    if path==root or root in path.parents: raise ValueError('Choose a directory outside the repository')
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    now=datetime.now(timezone.utc)
    ca=rsa.generate_private_key(public_exponent=65537,key_size=3072)
    server=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    cn=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'HIWAR disposable local test CA')]);sn=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'localhost')])
    def builder(subject,issuer,key):
        return x509.CertificateBuilder().subject_name(subject).issuer_name(issuer).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=5)).not_valid_after(now+timedelta(days=7))
    rootcert=builder(cn,cn,ca).add_extension(x509.BasicConstraints(ca=True,path_length=0),True).add_extension(x509.KeyUsage(False,False,False,False,False,True,True,None,None),True).add_extension(x509.SubjectKeyIdentifier.from_public_key(ca.public_key()),False).sign(ca,hashes.SHA256())
    leaf=builder(sn,cn,server).add_extension(x509.BasicConstraints(ca=False,path_length=None),True).add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost')]),False).add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),False).add_extension(x509.KeyUsage(True,False,True,False,False,False,False,None,None),True).add_extension(x509.SubjectKeyIdentifier.from_public_key(server.public_key()),False).add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca.public_key()),False).sign(ca,hashes.SHA256())
    (path/'test-ca.cer').write_bytes(rootcert.public_bytes(serialization.Encoding.DER))
    (path/'test-ca.pem').write_bytes(rootcert.public_bytes(serialization.Encoding.PEM))
    (path/'server.pem').write_bytes(leaf.public_bytes(serialization.Encoding.PEM))
    import os
    fd=os.open(path/'server-key.pem',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f:f.write(server.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    print('Local TLS certificates created; install test-ca.cer only on disposable test phones. Remove after testing.')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('directory',type=Path);create(p.parse_args().directory)
