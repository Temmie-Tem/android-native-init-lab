"""Build a USB-only S20+ board from the retained IYC2-compatible ACM source. Host only."""
from pathlib import Path
import gzip, hashlib, json, os, re, secrets, shutil, struct, subprocess, sys
root=Path(__file__).resolve().parents[6]
d=root/"workspace/private/analysis/s20plus-y2q-usb-download-20261203"
c=d/"candidate"
src=root/'workspace/public/src/mainline/s20plus_y2q_h0'; sys.path.insert(0,str(src))
import build_tlmm_flush_h0 as flush
import tlmm_live_h0 as reader
base=flush.base
prior=d.with_name('s20plus-y2q-acm-nonce-chat-h0-20261129')/'candidate'
def sh(args,**kw): return subprocess.check_output(args,**kw)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def save(o,p): p.write_text(json.dumps(o,indent=2)+'\n')
def prepare():
    nonce=secrets.token_hex(16)
    (c/'build-id.h').write_text('#define Y2Q_BUILD_ID "'+nonce+'"\n')
    (c/'return-key.h').write_text('#define Y2Q_RETURN_KEY "'+secrets.token_hex(16)+'"\n')
    (c/'return-key.h').chmod(0o600)
    (c/'ramfs').mkdir(exist_ok=True)
    code=(prior/'init.c').read_text()
    (c/'init.c').write_text(base.sub(code,'#include "nonce-acm.h"','#include "return-acm.h"'))
    shutil.copyfile(prior/'live-acm.h',c/'live-acm.h')
    for n in ('route.h','return-acm.h'): shutil.copyfile(src/'usb-control'/n,c/n)
    elf=c/'ramfs/init'
    sh(['aarch64-linux-gnu-gcc','-Os','-static','-Wall','-Wextra','-Werror','-o',elf,c/'init.c'])
    objdump=lambda f:sh(['aarch64-linux-gnu-objdump','-d','--disassemble='+f,elf],text=True)
    entry,=re.findall(r'^\s*([0-9a-f]+):\s+[0-9a-f]+\s+bl\s+[0-9a-f]+ <(?:__)?getpid>',objdump('main'),re.M)
    svc,=re.findall(r'^\s*([0-9a-f]+):\s+[0-9a-f]+\s+svc\s+#?0x0',objdump('__getpid'),re.M)
    sh(['aarch64-linux-gnu-strip','--strip-all',elf])
    meta=dict(nonce=nonce,pc=int(svc,16)+4,lr=int(entry,16)+4,init_bytes=elf.stat().st_size,init_elf=sha(elf),build_id=sha(c/'build-id.h'))
    manifest=(prior/'initramfs.list').read_text().replace(str(prior),str(c));(c/'initramfs.list').write_text(manifest)
    archive=sh([prior/'kernel-build/usr/gen_init_cpio','-t','0',c/'initramfs.list'])
    raw=gzip.compress(archive,compresslevel=9,mtime=0); prior_size=(prior/'initrd.gz').stat().st_size
    assert len(raw)<=prior_size,(len(raw),prior_size)
    (c/'initrd.gz').write_bytes(raw.ljust(prior_size,b'\0'));meta['initrd']=sha(c/'initrd.gz')
    board=c/'board.dtb';shutil.copyfile(prior/'board.dtb',board)
    q='/soc@0/geniqup@9c0000'; bus=q+'/i2c@980000'
    for node in (q,bus): sh(['fdtput','-ts',board,node,'status','okay'])
    assert sh(['fdtget',board,'/aliases','i2c0'],text=True).strip()==bus
    assert sh(['fdtget',board,'/soc@0/ufshc@1d84000','status'],text=True).strip()=='disabled'
    meta['board']=sha(board)
    hdr=c/'linux-6.18/init/y2q-trial-data.h'
    anchor=reader.frames(nonce)['fixed_anchor']
    text=''
    for name,raw in [('y2q_nonce',bytes.fromhex(nonce)),('y2q_anchor',bytes(b^0xa5 for b in anchor))]:
        text+=f'static const u8 {name}[] = {{'+', '.join(map(str,raw))+'};\n'
    hdr.write_text(text+f"#define Y2Q_INIT_BYTES {meta['init_bytes']}\n#define Y2Q_GETPID_PC {meta['pc']:#x}UL\n#define Y2Q_GETPID_LR {meta['lr']:#x}UL\n")
    save(meta,c/'kernel-inputs.json')
def package():
    image=(c/'kernel-build/arch/arm64/boot/Image').read_bytes()
    runtime=struct.unpack_from('<Q',image,16)[0]; print('runtime',hex(runtime),flush=True)
    meta=json.loads((c/'kernel-inputs.json').read_bytes()); loader=base.loader
    comp=c/'compose.c';shutil.copyfile(prior/'compose.c',comp)
    begin='    cfg = layout(model, image, board, initrd)'
    trial=base.local_adapter(Path(loader.__file__),'589a304798313ad4826c6370c5745d70bedbfcfac76e498d83dc82cfc6b413c9',[
      ('(0, 0x480000, 10)',f'(0, {runtime:#x}, 10)'),
      (begin,'    board, initrd = trial_board, trial_ramdisk\n'+begin),
      ('*extra, "-c", unit,','*extra, "-I", HERE, "-c", (trial_compose if unit == HERE / "compose.c" else unit),')],dict(trial_board=(c/'board.dtb').read_bytes(),trial_ramdisk=(c/'initrd.gz').read_bytes(),trial_compose=comp))
    trial.build(c/'handoff',stage_image=image)
    order,syms=flush.table(c/'kernel-build',image)
    key=syms['y2q_nonce']-syms['_text']; nonce=meta['nonce']
    assert image[key:key+16]==bytes.fromhex(nonce)
    meta.update(kind='HOST_ONLY_Y2Q_KERNEL_STAGE_WITNESS',profile='usb-commanded-download-h0',image=hashlib.sha256(image).hexdigest(),raw=sha(c/'handoff/handoff.bin'),stages={k:hashlib.sha256(v).hexdigest() for k,v in reader.frames(nonce).items()},initcalls=order)
    save(meta,c/'stage.json')
    pkg=base.local_adapter(Path(base.packager.__file__),'672ea2268c813ef009ee0c2d1fc00260d494819b5084f5840be0e662c6066f7d',[
      ('"46757f90128509a95836df46dbab0a1b66af21c10522e6497780f57c32280a46"','stage["initrd"]'),
      ('kernel.count(bytes(byte ^ 0xa5 for byte in frame)) != 1','kernel[key_offset:key_offset+16] != bytes.fromhex(stage["nonce"])'),
      ('return_template=build.digest(\n            return_stage.shell(stage["nonce"], "0" * 64).encode()\n        )','offline_reader_sha256=reader_sha')],dict(key_offset=key,reader_sha=sha(Path(reader.__file__))))
    pkg.return_stage=reader
    pkg.package(c,d/'packaged')
def build():
    c.mkdir(parents=True, exist_ok=False)
    kernel=c/"linux-6.18"
    obj=c/"kernel-build"
    shutil.copytree(prior/"linux-6.18",kernel,symlinks=True)
    with (src/"usb-control/board.patch").open("rb") as patch:
        subprocess.run(["patch","--batch","--fuzz=0","-p1"],cwd=kernel,stdin=patch,check=True)
    shutil.copyfile(src/"usb-control/pon-download.inc",kernel/"drivers/power/reset/y2q-pon-download.inc")
    obj.mkdir()
    shutil.copyfile(prior/"kernel-build/.config",obj/".config")
    settings=["-e", "I2C", "-e", "I2C_CHARDEV", "-e", "QCOM_GENI_SE", "-e", "I2C_QCOM_GENI",
              "-e","SPMI","-e","SPMI_MSM_PMIC_ARB","-e","MFD_SPMI_PMIC","-e","POWER_RESET_QCOM_PON",
              "-d","MFD_MAX77705","-d","INPUT_PM8941_PWRKEY","-d","SCSI_UFSHCD","-d","BLOCK"]
    sh([kernel/"scripts/config","--file",obj/".config",*settings])
    prepare()
    for step in ("olddefconfig","Image"):
        subprocess.run(["make","-s","-C",kernel,"O="+str(obj),"ARCH=arm64","CROSS_COMPILE=aarch64-linux-gnu-","-j16",step],check=True)
    package()

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description="Build a fresh, host-only y2q USB control image.")
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    analysis=root/"workspace/private/analysis"
    target=args.output.resolve()
    if target.parent!=analysis or target.exists():
        parser.error("choose a new directory directly under workspace/private/analysis")
    d=target
    c=d/"candidate"
    build()
