"""VM-only upstream TLS peer. Never import board credentials into QEMU."""
from pathlib import Path
import hashlib
import os
import struct
import subprocess as sp
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent


def fixture(work, lab, out):
    # Pin the executable to the signed-backup-derived S3 manifest.
    inventory = (lab/'diskroot4/inventory').read_bytes()
    import slot_read
    if hashlib.sha256(inventory).hexdigest()!=slot_read.PLAN:
        raise ValueError("inventory drift")
    digest, = [row[7] for row in struct.iter_unpack('<Q6I32s112s112s',inventory)
               if row[8].split(b'\0')[0]==b'usr/bin/openssl']
    archive=lab.parents[1].parent/'android-native-init-lab-l2store/workspace/private/l2export'
    source, = [f for f in archive.glob('backup-*/files.tar') if f.is_file() and
              hashlib.sha256(f.read_bytes()).hexdigest()=='a933edffcc9bef8c5a7b3f5660170474af60988fd93123db610330be5738375c']
    with tarfile.open(source) as tar:
        exe=tar.extractfile('./usr/bin/openssl').read()
    if hashlib.sha256(exe).digest()!=digest:
        raise ValueError('openssl mismatch')
    with tempfile.TemporaryDirectory(dir=work) as temp:
        root=Path(temp)
        sp.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','2',
                '-subj','/CN=Fixture','-addext','basicConstraints=critical,CA:TRUE',
                '-out',root/'ca','-keyout',root/'cakey'],stderr=sp.DEVNULL,check=True)
        sp.run(['openssl','req','-new','-newkey','rsa:2048','-nodes','-subj','/CN=mirror.test',
                '-out',root/'req','-keyout',root/'key'],stderr=sp.DEVNULL,check=True)
        (root/'ext').write_text('subjectAltName=DNS:mirror.test\nbasicConstraints=CA:FALSE\n')
        sp.run(['openssl','x509','-req','-in',root/'req','-CA',root/'ca','-CAkey',root/'cakey',
                '-extfile',root/'ext','-days','2',
                '-out',root/'crt'],stderr=sp.DEVNULL,check=True)
        sp.run([sys.executable,'-B',HERE/'phone.py','fixture',root],check=True)
        files={str(f.relative_to(root)):f.read_bytes() for f in (root/'s7').iterdir()}
        files.update({'prove-late':(HERE/'fixture_late.sh').read_bytes(),
                      'fixture-ca':(root/'ca').read_bytes(),
                      'debian/slot/view/sudo.deb':(root/'debian/slot/view/sudo.deb').read_bytes(),
                      'tls-cert':(root/'crt').read_bytes(),'tls-key':(root/'key').read_bytes(),
                      'openssl':exe,'operator.seed':(out/'client.pub').read_bytes(),
                      's7/host':(out/'host').read_bytes(),'network/busybox':(out/'busybox').read_bytes(),
                      'debian/slot/view/status':b'waiting\n'})
        modes={name:(root/name).stat().st_mode for name in files
               if name.startswith('s7/') and name!='s7/host' or name=='debian/slot/view/sudo.deb'}
        modes.update({'s7/host':0o100400,'operator.seed':0o100400,
                      'debian/slot/view/status':0o100644})
        return files,modes
