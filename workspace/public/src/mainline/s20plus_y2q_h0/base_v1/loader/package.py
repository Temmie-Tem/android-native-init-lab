"""Offline Android v2 container, canonical one-member AP and rollback audit."""
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import subprocess as sp
import tarfile
from tempfile import TemporaryDirectory

from .container import parse_ap_tar_md5, split_boot
from .handoff import aligned, build, digest, read_bound

# This is the lean runner's existing optional reader binding. There is no
# progress recorder in this image. Its live witness is the ACM line.
READER = '6d4393e49571a48b9b86c7309dbfb6e513c3261aa370dc916b3ccd6f68a0fcce'
BOOT = 'd67d0af219d40d29f9e4d34da873e7aa33577d56fab68e2beccfe707418f7efc'
ROLLBACK = '1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2'


def audit(path, raw, lz4):
    blob = path.read_bytes()
    _, member = parse_ap_tar_md5(blob)
    assert member[:4] == bytes.fromhex('04224d18')
    decoded = sp.check_output([lz4, '-d', '-q', '-c'], input=member)
    assert decoded == raw and len(decoded) == 64 << 20
    return dict(ap=dict(path=str(path), size=len(blob), sha256=digest(blob)),
                only_member=dict(name='boot.img.lz4', size=len(member), sha256=digest(member)),
                decoded_boot=dict(size=len(decoded), sha256=digest(decoded)))


def package(d):
    c, src, out = d/'candidate', d/'input', d/'packaged'
    base, tool, lz4 = src/'boot.img', src/'magiskboot', src/'lz4'
    read_bound(tool, 'a18ecbd7981179494b7d281453d6c4e25b5c719e7d2ef7f6eba3c6be3043c58e')
    read_bound(lz4, '4be960d6f6b0d7ef69e01a9e1a056591c17b8687e9851db128018b2ac5f01da0')
    original = read_bound(base, BOOT)
    header, _, _, stock = split_boot(original)
    assert digest(stock) == '09ce85eab63208c985486bba8b450d17fd5907839361b53bf1971e0eeaceb883'
    rollback = src/'rollback.tar.md5'
    read_bound(rollback, ROLLBACK)
    archives = dict(rollback=audit(rollback, original, lz4))
    image = (d/'obj-board/arch/arm64/boot/Image').read_bytes()
    board = (c/'board.dtb').read_bytes()
    rd = (c/'initrd.gz').read_bytes()
    nonce, = re.findall('"([0-9a-f]{32})"', (c/'build-id.h').read_text())
    witness = b'S20PLUS_Y2Q_MAINLINE_V1 id=' + nonce.encode() + b' pid=1 '
    assert witness in (c/'ramfs/init').read_bytes()
    build(c/'handoff', image, board, rd, src)
    loader = (c/'handoff/handoff.bin').read_bytes()
    assert loader.endswith(image)
    out.mkdir(mode=0o700)
    boot = out/'boot.img'
    with TemporaryDirectory(dir=d/'tmp') as tmp, (out/'container.log').open('xb') as log:
        work = Path(tmp)

        def execute(*args):
            sp.run([tool,*args], check=True, cwd=work, stdout=log, stderr=log)
        execute('unpack','-n','-h',base)
        assert {f.name for f in work.iterdir()} == {'header','kernel','ramdisk.cpio','dtb'}
        (work/'kernel').write_bytes(loader)
        (work/'ramdisk.cpio').write_bytes(rd)
        execute('repack','-n',base,boot)
    data = boot.read_bytes()
    head, payload, initrd, dtb = split_boot(data)
    assert (payload, initrd, dtb) == (loader, rd, stock)
    mutable = {*range(8,12), *range(16,20), *range(576,608)}
    assert all(a == b or i in mutable for i,(a,b) in enumerate(zip(header,head)))
    end = 4096 + sum(aligned(len(x),4096) for x in (payload,initrd,dtb))
    size, offset, length = struct.unpack_from('>3Q',data,len(data)-52)
    assert len(data) == 64 << 20 and end <= size <= offset and offset+length <= len(data)-64
    frame = sp.check_output([lz4,'--content-size','-B6','-q','-c',boot])
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w', format=tarfile.USTAR_FORMAT) as a:
        info = tarfile.TarInfo('boot.img.lz4')
        info.size = len(frame)
        a.addfile(info,io.BytesIO(frame))
    prefix = stream.getvalue()
    ap = out/'AP.tar.md5'
    ap.write_bytes(prefix + hashlib.md5(prefix).hexdigest().encode() + b'  AP.tar\n')
    for path in (ap, boot):
        path.chmod(0o400)
    archives['candidate'] = audit(ap, data, lz4)
    assert all(witness not in b and bytes.fromhex(nonce) not in b for b in (original, data))
    pair = dict(kind='HOST_ONLY_S20PLUS_Y2Q_STAGE_AP_PAIR',target='SM-G986N/y2q/G986NKSS8IYC2',
                raw=digest(loader), nonce=nonce, clear_frames_absent_from_both_boots=True,
                offline_reader_sha256=READER, archives=archives, device_commands=0)
    (out/'pair.json').write_text(json.dumps(pair,indent=2)+'\n')
    print('Image/run extent, ramdisk, loader, used/BOOT',len(image),struct.unpack_from('<Q',image,16)[0],
          len(rd),len(loader),end,len(data))
    for name in ('AP.tar.md5','pair.json','boot.img'):
        print(name,digest((out/name).read_bytes()))
