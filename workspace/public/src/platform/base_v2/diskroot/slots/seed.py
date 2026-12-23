"""Compile the signed run 11 PAX inventory to a fixed private copy plan."""
import hashlib
import os
import struct
import tarfile
from cuts import backup, manifest, PRIVATE, require

OUT=PRIVATE/'diskroot4'
TREE=OUT/'inventory'
DATA=OUT/'vm-data'
ENTRY=struct.Struct('<Q6I32s112s112s')
COUNT=9191
BYTES=198993404


def build():
    src=backup()
    rows=manifest(src)
    require(len(rows)==COUNT and './.diskroot/' not in rows,'inventory')
    payload=bytearray()
    meta=bytearray()
    with tarfile.open(src) as t:
        for key,values in rows.items():
            typ,uid,gid,mode,size,ns,target,digest,extras=values
            name=key.rstrip('/').removeprefix('./')
            link=target.removeprefix('./') if typ==49 else target
            require(not extras and max(len(name.encode()),len(link.encode()))<112
                    and typ in (48,49,50,53),'unrepresentable PAX entry')
            meta+=ENTRY.pack(ns,typ,uid,gid,mode,size,len(payload),bytes.fromhex(digest),
                             name.encode(),link.encode())
            if typ==48:
                data=t.extractfile(key).read()
                require(hashlib.sha256(data).hexdigest()==digest,'content')
                payload+=data
    require(len(payload)==BYTES,'wrong content length')
    for path,blob in ((TREE,meta),(DATA,payload+bytes(-len(payload)%512))):
        if not path.exists():
            with path.open('xb') as f: f.write(blob)
        require(path.read_bytes()==blob,'stale fixture')
    print(len(meta),hashlib.sha256(meta).hexdigest(),len(payload))


if __name__=='__main__':
    os.umask(0o077)
    build()
