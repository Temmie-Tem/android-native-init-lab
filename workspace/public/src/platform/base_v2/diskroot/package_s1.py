"""Reuse the run 22 loader, qualification and lean offline delivery format."""
import os
import sys
import struct
from s1 import (WORK, STORE, BOARD, DEST, KERNEL, TREE, INITRD, base,
                sha, require, s, sp, pin, publish, only)

os.umask(0o077)
os.environ.update(TMPDIR=str(WORK),DEBUGINFOD_URLS='',GIT_OPTIONAL_LOCKS='0')
canary=base.SRC/'mainline/s22plus_canary_h0'
sys.path[:0]=[str(WORK/'support/python-deps'),str(canary)]
dest=WORK/'carrier'


def loader():
    import build_loader
    import qualify_loader
    from prepare import fixed_reservations, ranges
    dest.mkdir()
    kernel=WORK/'kernel-build'
    tree,image=WORK/'dtb',WORK/'Image'
    expected=KERNEL
    if any(WORK.is_relative_to(base.LAB/'workspace/private'/name)
           for name in ('server6','server7-image')):
        from server4_thermal import HEAT_KERNEL
        if s.prev.read(WORK/'delivery.json')['duration']==1800:expected=HEAT_KERNEL
    config=s.CONFIG
    if WORK.is_relative_to(base.LAB/'workspace/private/server7-image'):
        import kernel_pin
        config,expected=kernel_pin.CONFIG,kernel_pin.IMAGE
    require(sha(kernel/'.config')==config and sha(tree)==TREE and sha(image)==expected,'server4 inputs')
    nodes=s.validate(tree)
    banks,=[ranges(n['reg']) for n in nodes.values() if n.get('device_type')==b'memory\0']
    prep=publish(dest/'prepared.json',dict(kernel_build=str(kernel),live_fdt=pin(s.LIVE),
                 config_sha256=config,dtb_sha256=TREE,memory_banks=banks,
                 candidate_reservations=fixed_reservations(nodes)))
    offset,size,flags=struct.unpack_from('<QQQ',image.read_bytes(),8)
    require(offset==0 and size>=image.stat().st_size and flags==10,'header')
    publish(dest/'kernel-1-result.json',dict(image=str(image),sha256=expected,runtime_size=size,
            text_offset=offset,flags=flags,config_sha256=config,
            command=dict(prepared_sha256=prep['sha256'],script=pin(base.Path(__file__)))))
    publish(dest/'result.json',dict(vm=False,dtb=pin(tree),initrd_address=build_loader.INITRD,
            kernel_release=(kernel/'include/config/kernel.release').read_text().strip(),
            inputs=[pin(kernel/'.config'),pin(BOARD/'init'),pin(WORK/'transport',maximum=32<<20)],
            initramfs=pin(BOARD/INITRD,maximum=32<<20)))
    build_loader.build(WORK/'support',dest,dest,dest/'loader',rdx_h0=True)
    qualify_loader.qualify(dest/'loader',dest/'loader-tests')


def entry():
    original=STORE/'l2ro/loader-tools/loader_entry_vm.py'
    require(sha(original)=='a590e9eac80cd115e3ac3f556c0fa2e2c84306d4c2e37255aa4b47bfa4af405a','GDB harness')
    harness=WORK/'entry.py'
    lock=base.Path(os.environ['VM7_LOCK'])
    require(lock.is_absolute() and lock.name=='vm7.lock' and lock.is_file(),'vm7 lock required')
    source=only(original.read_text(),str(lock.with_name('vm2.lock')),str(lock))
    if WORK.is_relative_to(base.LAB/'workspace/private/server7-image'):
        # The PC and destination are in the third GiB. Map it as the
        # upper DIMM rather than allocating the intervening hole. The
        # firmware stub enables GED. GDB must see the original PC and EL.
        stub=WORK/'entry-blank'
        stub.write_bytes(bytes(4))
        source=only(source,"'-m','3G'",repr(['-m','256M,slots=1,maxmem=1280M',
            '-bios',str(stub),'-object','memory-backend-ram,id=upper,size=1024M',
            '-device','pc-dimm,memdev=upper'])[1:-1])
    elif WORK.is_relative_to(base.LAB/'workspace/private/server6'):
        # virt RAM starts at 1 GiB. The linked destination is 1712 MiB
        # into RAM. Keep both source and complete relocation below 2 GB.
        source=only(source,"'-m','3G'","'-m','1856M'")
    harness.write_text(source)
    gdb=WORK/'support/gdb-deps/root/usr/bin/gdb-multiarch'
    require(sha(gdb)=='450401555504d3cd80e67a1a4b993e7e5b830f5d7a129153a29b01459b102039','GDB')
    sp.run([sys.executable,'-B',harness,'--loader',dest/'loader','--gdb',gdb,'--output',dest/'entry-tests'],
           env=dict(os.environ,PYTHONPATH=str(canary)),check=True)


def package():
    import delivery
    from package_loader import package
    _,peer=delivery.reader()
    package(dest/'loader',dest/'loader-tests',dest/'entry-tests',dest/'package')
    delivery.create(BOARD,dest/'package',DEST,peer.station.ARMED_STUDY)


if __name__=='__main__':
    for step in sys.argv[1:]:
        {'loader':loader,'entry':entry,'package':package}[step]()
