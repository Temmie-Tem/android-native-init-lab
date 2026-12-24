"""Build the read-only BV21 meter and upstream nftables limiter against retained FYG8 headers."""
import shutil
import subprocess as sp

from ram_build import MAIN, only, require, sha
import battery

ACM = MAIN.parent/'android-native-init-lab-acm/workspace/private/outputs/acm'
POWER = MAIN/'workspace/private/outputs/s22plus-v2-soak12h-board-20261217/inputs/long/meter'


def modules(out, seconds, *, module_build=None, headers=None):
    limit = ACM/'src/net/netfilter/nft_limit.c'
    kernel = headers or ACM/'kernel'
    versions = kernel/('Module.symvers' if headers else 'vmlinux.symvers')
    require(sha(limit)=='57757198654d1640befb6a99f73ab40c008d163c635e6646a1904951bde30fea'
            and sha(kernel/'.config')=='97274b74568f7b73275557e9a60f708c9f223bd0d6f7e6b17cd8354ecc90c148'
            and sha(versions)=='68a01894e85e2a5b4b360cdba7b1e77ed6815af8968ea076b7c5087ceb780bcd',
            'module inputs')
    out.mkdir()
    shutil.copyfile(limit,out/limit.name)
    for name,digest in battery.METER.items():
        require(sha(POWER/name)==digest,'meter input')
        text=(POWER/name).read_text()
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
        sp.run(['make','-s','-C',kernel,'M='+str(out),'ARCH=arm64',
                'CROSS_COMPILE=aarch64-linux-gnu-','-j4','modules'],check=True)
    for name in ('pc_service_power.ko','nft_limit.ko'):
        path=out/name
        info=sp.check_output(['file',path],text=True)
        require('ARM aarch64' in info and b'vermagic=7.2.11-g0q-ram-h0 ' in path.read_bytes(),'module ABI')
        print(info.strip(),sha(path))
