"""Exercise the lean terminal event decoder offline with guest-produced fields.
All signing, WLAN and boot inputs here are disposable fixture values.
"""
import hashlib
import hmac
import ipaddress
import re
import secrets
import struct
import sys
import tempfile
import uuid
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

from delivery_ro import WORK, peer, pin, require
from read_ro import join


def reject(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError('accepted alteration')


def check(log, value, secret, binding):
    data=log.read_text()
    field=bytes.fromhex(re.search(r'L2 signed-field=(\w+)',data)[1])
    station=peer.station
    key=ec.generate_private_key(ec.SECP256R1())
    boot=uuid.uuid4()
    packet=(b'S22APTQ1\5'+boot.bytes+field+binding+bytes([0,41,1])+
            struct.pack('>Q',61000)+hashlib.sha256(b'FYG8-STATION-1').digest())
    packet+=hmac.digest(secret,packet,'sha256')
    i=station.ORDER.index(b's')
    body=bytes([i+1,115])+struct.pack('>Q',61500)+hashlib.sha256(packet).digest()
    chain=secrets.token_bytes(32)
    sig=key.sign(b'S22-STATION-EVENT-v1'+chain+body,ec.ECDSA(hashes.SHA256()))
    station.stage(key,chain,i,60000,body,sig)
    source=str(ipaddress.ip_interface(value['lan_plan']['host']).network[2])
    station.check_packet(value,str(boot),packet,source,body[10:])
    join(field,data)
    reject(station.stage,key,chain,i,60000,body[:-1]+bytes([body[-1]^1]),sig)
    reject(station.check_packet,value,str(boot),packet[:34]+bytes([packet[34]^1])+packet[35:],source,body[10:])
    reject(join,field,data.replace('l2-writes=0','l2-writes=1'))
    reject(join,field,re.sub(r'L2 dpkg-status=\w+','L2 dpkg-status=',data))


if __name__=='__main__':
    logs=sorted(Path(sys.argv[1]).glob('*.log'))
    require(logs,'missing VM cases')
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        folder=Path(tmp)
        secret,binding=secrets.token_bytes(32),secrets.token_bytes(32)
        (folder/'key').write_bytes(secret)
        (folder/'binding').write_bytes(binding)
        net=ipaddress.ip_network(0xc0000200).supernet(new_prefix=24)
        value=dict(wifi_key=pin(folder/'key'),binding=pin(folder/'binding'),
                   lan_plan=dict(host=str(net[1])+'/24'))
        for log in logs:
            check(log,value,secret,binding)
    print('signed fixtures',len(logs),'alterations refused',4*len(logs))
