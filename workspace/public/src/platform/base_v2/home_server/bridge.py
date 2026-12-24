"""Build only the modular Linux bridge and its two dependencies."""
from pathlib import Path
import shutil
import subprocess as sp


def build(out,private):
    src=private.parents[1].parent/'android-native-init-lab-acm/workspace/private/outputs/acm/src'
    for tree in ('bridge','llc','802'):
        shutil.copytree(src/'net'/tree,out/tree,ignore=shutil.ignore_patterns('*.o','*.ko','*.cmd'))
    # Trace headers include ../../../net/bridge/br_private.h.
    search=out/'headers/trace/events'
    search.mkdir(parents=True)
    (out/'net').mkdir()
    (out/'net/bridge').symlink_to('../bridge')
    (out/'Kbuild').write_text(f'subdir-ccflags-y := -I{search}\nobj-m := llc/ 802/ bridge/\n')
    (out/'llc/Kbuild').write_text('obj-m := llc.o\nllc-y := llc_core.o llc_input.o llc_output.o\n')
    (out/'802/Kbuild').write_text('obj-m := stp.o\n')
    rules=(out/'bridge/Makefile').read_text()
    (out/'bridge/Kbuild').write_text('\n'.join(x for x in rules.splitlines()
        if 'br_netfilter' not in x and 'netfilter/' not in x)+'\n')
    sp.run(['make','-s','-j4','-C',private/'l2ro/src','O='+str(private/'l2ro/kbuild'),
            'M='+str(out),'ARCH=arm64','CROSS_COMPILE=aarch64-linux-gnu-','modules'],check=True)
    for name in ('llc/llc.ko','802/stp.ko','bridge/bridge.ko'):
        sp.run(['file',out/name],check=True)
