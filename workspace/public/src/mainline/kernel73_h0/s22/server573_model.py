"""Recreate only the corrected virtual watchdog fixture, never a phone AP."""
from compression import zstd
from hashlib import sha256
from pathlib import Path
import shutil
import sys

import watch


def check(name,value,limit):
    if value!=limit:
        raise ValueError(f'check={name} value={value} limit={limit}')


def prepare(ref,work,kind):
    source=ref/'capped'/('vm-'+kind)
    model=work/'prep/src/lab/model'
    name='g0q_wdt_lifecycle.ko'
    watch.check(model/name,'7.3.11-g0q-ram-h0')
    old=(ref/'vm-modules'/name).read_bytes()
    current=(model/name).read_bytes()
    archive='init.cpio.zst'
    raw=zstd.decompress((source/archive).read_bytes())
    check('model_registration_count',raw.count(old),1)
    check('model_registration_size',len(current),len(old))
    check('model_driver_count',raw.count((model/'gunyah_wdt.ko').read_bytes()),1)
    dest=work/('vm-'+kind)
    shutil.copytree(source,dest,ignore=shutil.ignore_patterns(archive,'public.sha256'))
    updated=raw.replace(old,current)
    data=zstd.compress(updated,level=4)
    check('model_readback',zstd.decompress(data)==updated,True)
    (dest/archive).write_bytes(data)
    (dest/'public.sha256').write_text(sha256(data).hexdigest())


if __name__=='__main__':
    prepare(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
