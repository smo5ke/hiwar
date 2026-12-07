import argparse
import os
from pathlib import Path
import uvicorn
from .app import create_app

def main():
    p=argparse.ArgumentParser(description='HIWAR local TLS identity reference; synthetic accounts only')
    p.add_argument('--db',type=Path,required=True)
    p.add_argument('--cert',type=Path,required=True)
    p.add_argument('--key',type=Path,required=True)
    p.add_argument('--port',type=int,default=8443)
    p.add_argument('--messaging-lab',action='store_true',help='Enable research-only local encrypted relay')
    p.add_argument('--olm-reference',action='store_true',help='Enable loopback-only opaque Olm transport tests')
    a=p.parse_args(); os.umask(0o077)
    uvicorn.run(create_app(a.db,messaging_lab=a.messaging_lab,olm_reference=a.olm_reference),host='127.0.0.1',port=a.port,ssl_certfile=str(a.cert),ssl_keyfile=str(a.key),access_log=False,log_level='warning')
if __name__=='__main__': main()
