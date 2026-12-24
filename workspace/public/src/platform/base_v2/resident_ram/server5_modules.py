"""Build the read-only BV21 meter and upstream nftables limiter against retained FYG8 headers."""
import shutil
import subprocess as sp

from ram_build import LAB, only, require, sha
from scripts.lab.build_inputs import resolve
import battery

MODULES = LAB/'workspace/private/l2ro'


def build_modules(out):
    sp.run(['make','-s','-C',MODULES/'src','O='+str(MODULES/'kbuild'),'M='+str(out),
            'ARCH=arm64','CROSS_COMPILE=aarch64-linux-gnu-','-j4','modules'],check=True)


def modules(out, seconds, *, module_build=None, headers=None):
    power = resolve('s22-host')/'meter'
    limit = resolve('s22-net')/'net/netfilter/nft_limit.c'
    kernel = headers or MODULES/'kbuild'
    versions = kernel/'Module.symvers'
    require(sha(limit)=='57757198654d1640befb6a99f73ab40c008d163c635e6646a1904951bde30fea'
            and sha(kernel/'.config')=='97274b74568f7b73275557e9a60f708c9f223bd0d6f7e6b17cd8354ecc90c148'
            and sha(versions)=='68a01894e85e2a5b4b360cdba7b1e77ed6815af8968ea076b7c5087ceb780bcd',
            'module inputs')
    out.mkdir()
    shutil.copyfile(limit,out/limit.name)
    for name,digest in battery.METER.items():
        require(sha(power/name)==digest,'meter input')
        text=(power/name).read_text()
        if name.endswith('.c'):
            text=only(battery.module_source(text,only),
                      '#define SAMPLE_COUNT 11\n#define LAST_SAMPLE_MS 410000',
                      f'#define SAMPLE_COUNT {seconds//30+1}\n#define LAST_SAMPLE_MS {(seconds+150)*1000}')
        if name=='Makefile':
            text+='\nobj-m += nft_limit.o\n'
        (out/name).write_text(text)
    if module_build:
        module_build(out)
    else:
        require(kernel == MODULES/'kbuild', 'custom headers require a matching builder')
        build_modules(out)
    for name in ('pc_service_power.ko','nft_limit.ko'):
        path=out/name
        info=sp.check_output(['file',path],text=True)
        require('ARM aarch64' in info and b'vermagic=7.2.11-g0q-ram-h0 ' in path.read_bytes(),'module ABI')
        print(info.strip(),sha(path))
