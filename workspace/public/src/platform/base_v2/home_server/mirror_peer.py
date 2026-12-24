"""QEMU-only mirror, on one of the simulated clock servers' veth addresses."""
import os
import socket
import sys
from pathlib import Path

if not os.fork():
    payload=Path('/slot/view/model.deb').read_bytes()
    with socket.socket() as server:
        server.bind((sys.argv[2],80))
        server.listen(4)
        while True:
            conn,_=server.accept()
            with conn:
                conn.settimeout(5)
                data=conn.recv(4096)
                if data.startswith(b'GET /tree.deb HTTP/'):
                    conn.sendall(b'HTTP/1.1 200 OK\r\nConnection: close\r\nContent-Length: '+
                                 str(len(payload)).encode()+b'\r\n\r\n'+payload)
                    print('MODEL_DOWNLOAD',flush=True)
