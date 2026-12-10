"""Isolated integration host: never use the normal TLS directory in UI tests."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app,connection_api,uvicorn

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,required=True)
    parser.add_argument('--lan-port',type=int,required=True)
    parser.add_argument('--tls-dir',type=Path,required=True)
    args=parser.parse_args()
    connection_api.PORT=args.lan_port
    connection_api.TLS_DIR=args.tls_dir
    uvicorn.run(app.app,host='127.0.0.1',port=args.port,log_level='warning')
