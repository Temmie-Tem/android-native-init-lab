"""Use the existing two-copy y2q loader and offline AP/rollback audits."""
from pathlib import Path
import json
import struct
import sys
import ramdisk as r
import package_stage as p

d,c = r.d,r.c
src = Path(sys.argv[4]).resolve(strict=True)
assert src.name == 'private'
for obj,keys in [(p.resident,['BASE_BOOT','MAGISKBOOT']), (p.transport.retained,['ROLLBACK_AP']),
                 (p.transport.prep,['LZ4'])]:
    for key in keys:
        setattr(obj,key,src/getattr(obj,key).relative_to(p.build.PRIVATE))
prep = p.transport.prep
prep.require_file(prep.LZ4,prep.LZ4_SIZE,prep.LZ4_SHA256,'lz4')
board = d/'obj-board'
if not (c/'kernel-build').exists():
    (c/'kernel-build').symlink_to('../obj-board')
assert (c/'kernel-build').resolve()==board
image = board/'arch/arm64/boot/Image'
extent = struct.unpack_from('<Q',image.read_bytes(),16)[0]
assert image.stat().st_size <= extent
for f in ['guardian.h','stop.h','peers.h','y2q-trial-data.h']:
    assert (d/'linux-board/init'/f).read_bytes() == (d/'linux-model/init'/f).read_bytes()
assert (c/'y2q-trial-data.h').read_bytes() == (d/'linux-board/init/y2q-trial-data.h').read_bytes()
# Only input paths change. All pinned reads remain in the original recipes.
recipe = r.ssh.local_adapter(r.y/'usb-ssh/build_ssh.py',
    '6f80e71548b9d3a4d6dd2a5550378fa02d5138337467cb30e3cefaa1b0f6b08b',[
    ('1446b9f5f640d61fbeeddfc527d47e4088256b5d9cf024a9ca76f31c0a8e0b2a',
     '7c720c02f83fa7477a46b2ad04f72cf903d6e86f0f7f0b5f10ba68ec39ece7d7'),
    ('usb-ssh-return-h0','debian1-h0'),
    ('    mod.c, mod.d, mod.prior =', '''    mod2 = mod.base.local_adapter
    def locate(path, pin, edits, bindings):
        lib = mod2(path, pin, edits, bindings)
        if path == Path(loader.__file__):
            for key in ('MODEL','BENCH','SOURCE'):
                setattr(lib,key,source_root/getattr(lib,key).relative_to(lib.PRIVATE))
        return lib
    mod.base.local_adapter = locate
    mod.c, mod.d, mod.prior =''')],dict(source_root=src))
recipe.REF = r.station/'reference'
recipe.BOARD = 'cb063c84e87b90374cfb94131e5c8511641946dba95df4b7bd5787126d162ad4'
recipe.PINS['board'] = (None,'b8614add70afd9e030686aeeb914e9fb38c4e5c56654c32b6d4cfd95e7a92e4f',extent)
recipe.package(d)
pair = json.loads((d/'packaged/pair.json').read_text())
old = json.loads((r.station/'packaged/pair.json').read_text())
for key in ('ap','only_member','decoded_boot'):
    assert all(pair['archives']['rollback'][key][x]==old['archives']['rollback'][key][x]
               for x in ('size','sha256'))
assert pair['nonce']!=old['nonce']
print('Both rollback archive and decoded BOOT equal station2')
