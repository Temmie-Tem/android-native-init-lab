"""Build an unregistered, observation-only S22+ board from the exact W12 r3 image."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import stat
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
SRC = ROOT / 'workspace/public/src'
OUTPUTS = ROOT / 'workspace/private/outputs'
R3 = OUTPUTS / 's22plus-wdt-lan-r3-h0-20261212'
SOURCE = HERE.parent / 'handset'
sys.path[:0] = [str(SRC/'scripts/revalidation'), str(SRC), str(SRC/'mainline/s22plus_canary_h0'),
                str(R3), str(OUTPUTS/'s22plus-mainline-loader-h0-20261028-1/python-deps')]
from s22plus_native_records_v3 import pin, publish, read, require, verify
import build_loader
import cpio_uid
import loader_entry_vm
import odin_bwrap
import package_loader
import qualify_loader


def replace_once(s, old, new):
    require(s.count(old) == 1, 'source anchor differs: '+old[:64])
    return s.replace(old, new)


def members(blob):
    raw = gzip.decompress(blob)
    offset = 0
    items = {}
    while raw[offset:offset+6] == b'070701':
        h = [int(raw[offset+6+i*8:offset+14+i*8], 16) for i in range(13)]
        start = offset+110
        name = raw[start:start+h[11]-1].decode('ascii')
        require(raw[start+h[11]-1] == 0 and name not in items, 'invalid member name')
        start = (start+h[11]+3) & ~3
        data = raw[start:start+h[6]]
        require(len(data) == h[6] and h[2] == h[3] and not any(h[9:11]), 'member metadata differs')
        offset = (start+h[6]+3) & ~3
        if name == 'TRAILER!!!':
            require(not any(raw[offset:]), 'trailing archive data')
            return items
        items[name] = (name, h[1], data, h[2], 0)
    raise ValueError('incomplete newc archive')


def compose(out):
    base = (SOURCE/'w12_init.c').read_text()
    board = (SOURCE/'board.inc').read_text().split('#define CANARY_DEBIAN_RAM 1')[0]
    board = replace_once(board, 'static int w12_route_authorized;', 'static char observed_product[121];')
    board = replace_once(board, '"G0Q RAM Canary"', 'observed_product')
    board = replace_once(board, '    if((e=network("usb0")))return e;', '')
    require('mx_write' not in board and '/dev/i2c' not in board, 'report must not change the USB route')
    (out/'board.inc').write_text(board)
    original = OUTPUTS/'s22plus-wdt-h0-20261209-retry/w12-wifi-usb/handset'
    for name in ('board.inc', 'phase_peer.h', 'init.c', 'station.inc'):
        public = 'w12_init.c' if name == 'init.c' else name
        require((original/name).read_bytes() == (SOURCE/public).read_bytes(), 'r3 source drift: '+name)
    shutil.copy2(original/'peer_constants.h',out/'peer_constants.h')
    shutil.copy2(SOURCE/'station.inc',out/'station.inc')
    shutil.copy2(SOURCE/'phase_peer.h',out/'phase_peer.h')
    helpers = base[base.index('static void must('):base.index('#ifndef BACKUP_VM\n#include "station.inc"')]
    timer = base[base.index('static int nextbyte'):base.index('static int accept_peer')]
    header = base[:base.index('extern int backup_pass_budget')].replace('#include <linux/watchdog.h>', '#include <sys/mman.h>')
    main = base[base.index('int main(void)'):]
    main = replace_once(main, 'int main(void)\n{', '''int main(int argc, char **argv)
{
    if(argc==3 && !strcmp(argv[1],"--check-lease"))return address_matches(argv[2]);''')
    main = replace_once(main, 'pid_t service=fork();', '''tx=mmap(NULL,sizeof(*tx),PROT_READ|PROT_WRITE,MAP_SHARED|MAP_ANONYMOUS,-1,0);
    if(tx==MAP_FAILED)park(errno);
    pid_t service=fork();''')
    main = replace_once(main, '_exit(w12_session());', '_exit(observe_wifi());')
    main = replace_once(main, 'while(now_ms()<SERVICE_END)', 'while(now_ms()<120000)')
    main = replace_once(main, '    if(now_ms()<SERVICE_END){ssize_t', '    report_wifi(rc);\n    if(now_ms()<SERVICE_END){ssize_t')
    phase = '''#include "s22plus_fyg8_max77705_result_parser.inc.c"
static ssize_t record_send(int, const void *, size_t, int);
#define send record_send
#include "phase_peer.h"
#undef send
'''
    (out/'init.c').write_text(header+timer+helpers+'\n#include "station.inc"\n'+phase+(HERE/'probe.inc').read_text()+main)
    subprocess.run(['aarch64-linux-gnu-gcc','-static','-O2','-Wall','-Werror=implicit-function-declaration',
                    '-Wno-unused-function','-I',str(SRC/'native-init'),str(out/'init.c'),'-o',str(out/'init')],check=True)
    print(subprocess.check_output(['file',out/'init'],text=True).strip(),flush=True)


def station_scripts(net):
    def edit(name, old, new):
        path = 'network/'+name
        _, mode, data, uid, minor = net[path]
        net[path] = (path, mode, replace_once(data.decode(),old,new).encode(),uid,minor)
    edit('station','until ap=$(matched); do i=$((i+1)); [ "$i" -lt 45 ] || exit 1; "$b" sleep 1; done',
         'until ap=$(matched); do i=$((i+1)); [ "$i" -lt 45 ] || exit 1; "$b" sleep 1; done\n    printf A >/run/wobs-associated')
    edit('lease','printf \'%s\\n\' "$1" >/run/net-gateway',
         '/init --check-lease "$ip" || exit 1\nprintf D >/run/wobs-lease\nprintf \'%s\\n\' "$1" >/run/net-gateway')


def build(out):
    os.umask(0o077)
    require(out.parent == OUTPUTS and not out.exists(),'fresh direct private output required')
    delivery = R3/'delivery.json'
    require(pin(delivery)['sha256']=='f46d1c99307b8b6de0297c8eb590ca6e449651dae4f3bc68eb5cde5311e52e91','r3 seal differs')
    donor = read(delivery)
    old = members(verify(donor['runtime_sources']['initramfs'],maximum=128<<20).read_bytes())
    require('lib' not in old and 'network/lib/ld-linux-aarch64.so.1' in old,'unexpected r3 loader layout')
    out.mkdir(mode=0o700)
    compose(out)
    net = {k:v for k,v in old.items() if k=='network' or k.startswith('network/')}
    station_scripts(net)
    entries=list(net.values())+[old[n] for n in ('proc','sys','dev','config','identity','run')]
    key=secrets.token_bytes(32);binding=secrets.token_bytes(32)
    (out/'wifi.key').write_bytes(key);(out/'binding').write_bytes(binding)
    entries += [('lib',stat.S_IFLNK|0o777,b'/run/net/lib',0,0),
                ('init',stat.S_IFREG|0o555,(out/'init').read_bytes(),0,0),
                ('wifi.key',stat.S_IFREG|0o400,key,0,0),('identity/binding',stat.S_IFREG|0o400,binding,0,0)]
    ir=out/'observation.cpio.gz';ir.write_bytes(cpio_uid.archive(entries))
    require(members(ir.read_bytes())=={v[0]:v for v in entries},'archive failed round-trip')
    case=out/'loader-input';case.mkdir()
    old_case=read(R3/'board/loader-input/result.json')
    publish(case/'result.json',dict(old_case,initramfs=pin(ir,maximum=128<<20),inputs=[donor['kernel']['config'],pin(out/'init')]))
    base=OUTPUTS/'s22plus-mainline-canary-h0-20261027-1'
    build_loader.build(base,R3/'board/prepared',case,out/'loader',kernel_label='w12')
    qualify_loader.qualify(out/'loader',out/'loader-tests')
    gdb=OUTPUTS/'s22plus-mainline-loader-h0-20261028-1/gdb-deps/root/usr/bin/gdb-multiarch'
    loader_entry_vm.qualify(out/'loader',gdb,out/'entry-tests')
    package_loader.package(out/'loader',out/'loader-tests',out/'entry-tests',out/'package')
    ap=out/'AP.tar.md5';shutil.copyfile(out/'package/pack-a/odin4/AP.tar.md5',ap)
    require(ap.read_bytes()==(out/'package/pack-b/odin4/AP.tar.md5').read_bytes(),'package not reproducible')
    with tarfile.open(ap) as archive:
        require(archive.getnames()==['boot.img.lz4'],'unexpected AP member')
        boot=subprocess.run(['lz4','-dc'],input=archive.extractfile('boot.img.lz4').read(),stdout=subprocess.PIPE,check=True).stdout
    for blob in (ir.read_bytes(),*(verify(donor['runtime_sources'][n],maximum=128<<20).read_bytes() for n in ('kernel','dtb'))):
        require(boot.count(blob)==1,'boot payload join failed')
    odin=out/'odin';odin.mkdir()
    ap_ref=pin(ap,maximum=128<<20)
    odin_ref=publish(odin/'result.json',odin_bwrap.qualify(ROOT,ap_ref,odin))
    publish(out/'candidate.json',dict(status='H0_OBSERVATION_ONLY',device_actions=0,authority=False,
        ap=ap_ref,odin=odin_ref,initramfs=pin(ir,maximum=128<<20),donor=pin(delivery),init=pin(out/'init'),
        loader=pin(out/'loader-tests/result.json'),entry=pin(out/'entry-tests/result.json'),
        sources=[pin(f) for f in (Path(__file__).resolve(), HERE/'probe.inc',out/'board.inc',out/'init.c',out/'peer_constants.h',out/'station.inc',out/'phase_peer.h')]))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    build(parser.parse_args().out.resolve())
