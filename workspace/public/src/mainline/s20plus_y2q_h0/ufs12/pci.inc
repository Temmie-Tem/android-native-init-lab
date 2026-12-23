# One offline QEMU LU. Never pass a block device or a caller-provided path.
import atexit
import hashlib
import stat

hd = d/'fixture-head'
assert stat.S_ISREG(hd.lstat().st_mode)
sector = bytearray(hd.read_bytes())
assert len(sector)==4096 and hashlib.sha256(sector).hexdigest()==(d/'private-header.sha256').read_text().strip()
if case=='bad-crc': sector[16]^=1
if case=='padding': sector[-1]^=1
lu=o/'test.raw'
with lu.open('xb') as f:
    f.seek(4096)
    f.write(sector)
    f.truncate((62458880-int(case=='small'))*4096)
lu.chmod(0o400)
atexit.register(lu.unlink)
cmd[cmd.index('-append')+1] += ' testcase='+('manual' if login and case!='no-acm' else case)
cmd += ['-device','ufs,id=testufs,addr=04.0,serial=fixture',
        '-drive','if=none,id=lu,file=test.raw,format=raw,readonly=on',
        '-device','ufs-lu,drive=lu,lun=0']
for name in ('ufs_*','blk_co_preadv','blk_co_pwritev','bdrv_co_pwritev_part'):
    cmd+=['-trace','enable='+name]
