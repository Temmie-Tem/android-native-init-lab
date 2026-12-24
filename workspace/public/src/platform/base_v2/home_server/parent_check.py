"""VM-only negative control. Measure the original launcher's mount parent
before user namespace entry. Never hand the old topology to a guest shell."""
import hashlib
import json
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile

BASE='1a36eda6ed'
OLD='96f83aa480a816c79f53d0ef117c7f6042cd87f0468c67a17e7b370b6930b880'
LENGTH=23380574


def frame(raw,digest):
    magic=bytes.fromhex('28b52ffd')
    frames=(raw[m.start():m.start()+LENGTH] for m in re.finditer(re.escape(magic),raw))
    blob,=(b for b in frames if hashlib.sha256(b).hexdigest()==digest)
    return blob


def build(work):
    import phone
    from s1 import only,require
    HERE=phone.HERE
    require(work.resolve()==work and work.parent==phone.old.PRIVATE/'home-server' and
            work.name.startswith('run-'),'private model')
    from s22plus_autonomous_inspect_v1 import unpack_boot
    ap=phone.OUT/'withdrawn-96f83aa4/AP.tar.md5'
    require(phone.sha(ap)==OLD,'wrong baseline')
    opaque=unpack_boot(ap.read_bytes())['kernel']
    digest=json.loads((ap.parent/'server7.json').read_bytes())['ramdisk']
    cpio=sp.check_output(['zstd','-dc'],input=frame(opaque,digest))
    network=(phone.ROOT/'server5.l1').read_text()
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        root=Path(tmp)
        for name in ('manager.inc','restrict.h','supervisor.c','layout.h'):
            data=sp.check_output(['git','show',BASE+':'+str((HERE/name).relative_to(HERE.parents[5]))])
            (root/name).write_bytes(data)
        phone.HERE=root
        out=root/'production'
        out.mkdir()
        original=phone.manager(out,network)
        require(cpio.count(original)==1,'did not reproduce withdrawn manager bytes')
        print('Prior manager rebuilt byte for byte',flush=True)
        current=(HERE/'supervisor.c').read_text()
        fn=current[current.index('#include <linux/magic.h>'):current.index('static void child_init(')]
        # Add only the same invariant and console logging to the old source.
        source=root/'supervisor.c'
        old=only(source.read_text(),'static void child_init(',fn+'static void child_init(')
        old=only(old,'    EQ(syscall(SYS_pivot_root,','    int pinned=handle(".",O_PATH|O_DIRECTORY);\n    EQ(syscall(SYS_pivot_root,')
        old=only(old,'    struct rlimit files=', '    check_root_parent(pinned);\n    _exit(98);\n    struct rlimit files=')
        source.write_text(old)
        (work/'prior-manager').write_bytes(phone.manager(root,network))


if __name__=='__main__':build(Path(sys.argv[1]))
