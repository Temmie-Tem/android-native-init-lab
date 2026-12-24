# Sparse, read-only copies of the verified GPT sectors on all four virtual LUs.
import atexit
import stat

cmd[cmd.index('-append')+1] += ' testcase='+('manual' if login and case!='no-acm' else case)
cmd += ['-device','ufs,id=testufs,addr=04.0,serial=fixture']
for index,size in enumerate([62458880-int(case=='small'),2048,2048,15360]):
    lu=o/f'test{index}.raw'
    with lu.open('xb') as f:
        for chunk in sorted((d/'tables').glob(f'{index}-*')):
            assert stat.S_ISREG(chunk.lstat().st_mode)
            data = bytearray(chunk.read_bytes())
            pos = int(chunk.name.split('-')[1])
            if not index and not pos and case=='identity':
                data[4096+16] ^= 1
            f.seek(pos*4096)
            f.write(data)
        if not index and d.name == 's20-c1':
            # The F2FS fixture sits at the start of sda37 (first_sector512 24121344).
            fx = d/'fixtures'/case
            if not fx.is_file():
                fx = d/'fixtures'/'aged'
            assert stat.S_ISREG(fx.lstat().st_mode)
            with fx.open('rb') as g:
                pos = 24121344//8*4096
                while chunk := g.read(1<<20):
                    if chunk.count(0) != len(chunk):
                        f.seek(pos)
                        f.write(chunk)
                    pos += len(chunk)
        f.truncate(size*4096)
    lu.chmod(0o400)
    atexit.register(lu.unlink)
    cmd += ['-drive',f'if=none,id=lu{index},file={lu.name},format=raw,readonly=on',
            '-device',f'ufs-lu,drive=lu{index},lun={index}']
for name in ('ufs_*','blk_co_preadv','blk_co_pwritev','bdrv_co_pwritev_part'):
    cmd+=['-trace','enable='+name]
