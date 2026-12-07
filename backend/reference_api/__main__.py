import argparse
import os
from pathlib import Path
import uvicorn
from .app import create_app

def main():
    parser=argparse.ArgumentParser(description='Local-only HIWAR contract reference')
    parser.add_argument('--db',type=Path,required=True)
    parser.add_argument('--port',type=int,default=8080)
    parser.add_argument('--purge',action='store_true')
    args=parser.parse_args()
    os.umask(0o077)
    app=create_app(args.db)
    if args.purge: app.state.purge(); return
    uvicorn.run(app,host='127.0.0.1',port=args.port,access_log=False)
if __name__=='__main__': main()
