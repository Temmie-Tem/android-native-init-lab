# All four private VM LUs are sparse, read-only regular files. Fill only
# the seven validated LU0 blocks, in ascending physical order.
import atexit
import stat

hd = d/'fixture-gpt'
assert stat.S_ISREG(hd.lstat().st_mode)
sectors = bytearray(hd.read_bytes())
assert len(sectors)==7*4096
if case=='bad-crc': sectors[4096+16]^=1
if case=='padding': sectors[8191]^=1
if case=='backup': sectors[-1]^=1
cmd[cmd.index('-append')+1] += ' testcase='+('manual' if login and case!='no-acm' else case)
cmd += ['-device','ufs,id=testufs,addr=04.0,serial=fixture']
for index,size in enumerate([62458880-int(case=='small'),2048,2048,15360]):
    lu=o/f'test{index}.raw'
    with lu.open('xb') as f:
        if not index:
            for i,lba in enumerate([0,1,2,3,62458847,62458848,62458879]):
                f.seek(lba*4096)
                f.write(sectors[4096*i:4096*i+4096])
        f.truncate(size*4096)
    lu.chmod(0o400)
    atexit.register(lu.unlink)
    cmd += ['-drive',f'if=none,id=lu{index},file={lu.name},format=raw,readonly=on',
            '-device',f'ufs-lu,drive=lu{index},lun={index}']
for name in ('ufs_*','blk_co_preadv','blk_co_pwritev','bdrv_co_pwritev_part'):
    cmd+=['-trace','enable='+name]
