"""Offline dual-build and entry tests for a session base. No dispatch."""
from pathlib import Path
import datetime,gzip,hashlib,json,os,secrets,shutil,stat,struct,subprocess,sys,tarfile
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes,serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec
if __name__!='__main__' or not __debug__:raise RuntimeError('offline CLI only')
q=Path(sys.argv[1]).absolute();r=Path.cwd();b=r/'workspace/private/outputs';src=r/'workspace/public/src';can=src/'mainline/s22plus_canary_h0'
sys.path[:0]=[str(can),str(src),str(src/'scripts/revalidation'),str(b/'s22plus-mainline-loader-h0-20261028-1/python-deps')]
import build_loader,qualify_loader,loader_entry_vm,package_loader
from s22plus_native_records_v3 import pin,publish,read,verify
from s22plus_wifi_odin_preflight_v1 import verify_evidence

os.umask(0o077)
assert q.resolve()==q and q.is_relative_to(b)
dest=q/'build/board';creds=dest/'keys'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def big(p):return pin(p,maximum=128<<20)
from mainline.s22plus_wdt_h0.station_runtime import exercise
from s22plus_autonomous_inspect_v1 import initramfs_entries
retained=b/'s22plus-wdt-h0-20261208/w12-usb-first'
ir=dest/'init.cpio.gz'
old=read(b/'s22plus-wdt-w3-usb-h0-20261213/w3/delivery.json')
files={n:dest/n for n in ('init','transport')}
archive={e['name']:(e['name'],e['mode'],e['data'],0,0) for e in initramfs_entries(ir.read_bytes())[0]}
assert all(archive[n][2]==f.read_bytes() for n,f in files.items())
assert {k:sha(v) for k,v in files.items()}==read(dest/'build.json')['components']
assert all(n.startswith('network/modules/') for n in archive if n.endswith('.ko'))
assert not any(n in archive for n in ('diag','setup','tool','newroot','inittab'))
orig=r/'workspace/private/analysis/s22plus-wifi-return-check-20261204/workspace/private/m2-out/handset'
prep=dest/'prepared';prep.mkdir();config_base=read(orig/'prepared/prepared.json');dt=read(orig/'init/result.json')['dtb']
assert big(Path(dt['path']))==dt
k=b/'s22plus-performance-h0-20261214/kernel'
previous_board=b/'s22plus-wdt-h0-20261209-retry/w3-stall/board'
assert (k/'include/config/kernel.release').read_text().strip()==read(previous_board/'loader-input/result.json')['kernel_release']
assert sha(k/'arch/arm64/boot/Image')==read(dest/'build.json')['kernel']
assert (k/'.config').read_bytes()==(retained/'kernel/.config').read_bytes().replace(b' cpuidle.off=1"',b'"')
assert (k/'vmlinux.symvers').read_bytes()==(retained/'kernel/vmlinux.symvers').read_bytes()
cfg=config_base.copy();cfg.update(config_sha256=sha(k/'.config'),kernel_build=str(k))
pr=publish(prep/'prepared.json',cfg)
image=k/'arch/arm64/boot/Image';data=image.read_bytes();off,sz,flags=struct.unpack_from('<QQQ',data,8);assert data[56:60]==b'ARM\x64' and sz>=len(data)
publish(prep/'session-result.json',dict(command={'operation':'W12 kernel with common WFI default for idle comparison','prepared_sha256':pr['sha256']},config_sha256=cfg['config_sha256'],device_actions=0,file_size=len(data),flags=flags,image=str(image),runtime_size=sz,sha256=sha(image),status='H0_IDLE_KERNEL_SESSION',text_offset=off))
case=dest/'loader-input';case.mkdir()
publish(case/'result.json',dict(vm=False,dtb=dt,initrd_address=build_loader.INITRD,kernel_release=(k/'include/config/kernel.release').read_text().strip(),initramfs=big(ir),inputs=[pin(k/'.config')]+[big(p) for p in files.values()]))
scratch=q/'pack-scratch'
build_loader.build(b/'s22plus-mainline-canary-h0-20261027-1',prep,case,scratch/'loader',kernel_label='session')
qualify_loader.qualify(scratch/'loader',dest/'loader-tests')
loader_entry_vm.qualify(scratch/'loader',b/'s22plus-mainline-loader-h0-20261028-1/gdb-deps/root/usr/bin/gdb-multiarch',dest/'entry-tests')
package_loader.package(scratch/'loader',dest/'loader-tests',dest/'entry-tests',scratch/'package')
ap=dest/'AP.tar.md5';shutil.copyfile(scratch/'package/pack-a/odin4/AP.tar.md5',ap)
assert sha(ap)==sha(scratch/'package/pack-b/odin4/AP.tar.md5')
with tarfile.open(ap) as t:
    assert t.getnames()==['boot.img.lz4'];boot=subprocess.run(['lz4','-dc'],input=t.extractfile('boot.img.lz4').read(),stdout=subprocess.PIPE,check=True).stdout
assert boot.count(data)==1 and boot.count(ir.read_bytes())==1 and boot.count(Path(dt['path']).read_bytes())==1

assert sha(image)==read(dest/'build.json')['kernel'] and dt==old['runtime_sources']['dtb']
publish(dest/'station-tools.json',exercise(archive,dest/'station-tools'))
publish(dest/'image.json',dict(physical=False,authority=False,ap=big(ap),kernel=big(image),dtb=dt,initramfs=big(ir),runtime={n:big(p) for n,p in files.items()},scope='unregistered H0 station diagnostic',variant='STA1'))
print("AP match",sha(ap),flush=True)
