"""Build the exact fixed-argument ARM64 lease client from its private source archive."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tarfile

HERE=Path(__file__).resolve().parent
UPSTREAM='3311dff32e746499f4df0d5df04d7eb396382d7e108bb9250e7b519b837043a4'
def build(archive,out):
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=UPSTREAM:raise ValueError('different BusyBox source')
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    with tarfile.open(archive) as tar:tar.extractall(out,filter='data')
    src=out/'busybox-1.37.0'
    subprocess.run(['patch','-p1','--batch','--fuzz=0','-i',str(HERE/'udhcpc-renew.patch')],cwd=src,check=True)
    env=dict(os.environ,ARCH='arm64',CROSS_COMPILE='aarch64-linux-gnu-',KCONFIG_NOTIMESTAMP='1',
             SOURCE_DATE_EPOCH='0',LC_ALL='C')
    def make(*args,stdin=None):
        subprocess.run(['make',*args],cwd=src,env=env,stdin=stdin,check=True)
    make('allnoconfig')
    config=src/'.config';text=config.read_text()
    for opt in ('STATIC','UDHCPC','FEATURE_UDHCPC_SANITIZEOPT'):
        off=f'# CONFIG_{opt} is not set'
        if text.count(off)!=1:raise ValueError('unexpected config entry '+opt)
        text=text.replace(off,f'CONFIG_{opt}=y')
    shell='CONFIG_SH_IS_ASH=y'
    no_shell='# CONFIG_SH_IS_NONE is not set'
    if text.count(shell)!=1 or text.count(no_shell)!=1:
        raise ValueError('unknown shell selection')
    config.write_text(text.replace(shell,'# CONFIG_SH_IS_ASH is not set').replace(no_shell,'CONFIG_SH_IS_NONE=y'))
    make('oldconfig',stdin=subprocess.DEVNULL)
    make('-j4','busybox')
    table=(src/'include/applet_tables.h').read_text()
    if '#define NUM_APPLETS 1\n' not in table or '#define APPLET_NO_udhcpc 0\n' not in table:
        raise ValueError('the sealed client must contain only udhcpc')
    elf=src/'busybox'
    info=subprocess.check_output(['file',elf],text=True)
    if 'ARM aarch64' not in info or 'statically linked' not in info:raise ValueError(info)
    print(info.strip())
if __name__=='__main__':build(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
