"""Use the six-hour coordinator's finish and deadline code in a time-stepped ARM VM."""
import hmac
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys

from server573 import FINAL,HERE,SIX,W,check,s

EDGE=W/'edge'


def build(*,source=None,program=None):
    EDGE.mkdir()
    for f in (source or W/'vm-short').iterdir():
        if f.suffix in ('.c','.inc','.h'):
            shutil.copyfile(f,EDGE/f.name)
    for name in ('watchdog.inc','board_live.inc','radio_wire.inc','ram_guard.h','guardian_prefix.inc'):
        shutil.copyfile(FINAL/name,EDGE/name)
    # Use the VM's inert controller and intercepted return. Replace the
    # input clock only. Capture the actual signed datagram on the model UART.
    path=EDGE/'board.inc'
    data=path.read_text()
    path.write_text(data[:data.index('static uint64_t now_ms(')]+'''
static _Atomic uint64_t *test_ms;
static uint64_t now_ms(void) { return *test_ms; }
'''+data[data.index('static _Noreturn void park'):])
    path=EDGE/'route.inc'
    data=path.read_text()
    check('receipt_source',data==(FINAL/'route.inc').read_text())
    wire=data[data.index('static void shutdown_note'):]
    path.write_text('''static unsigned char challenge[64];
static int witness_socket(void) { return dup(2); }
static ssize_t uart(int fd,const unsigned char *packet,size_t len,int flags) {
    char line[233];
    assert(len==116);
    for (unsigned i=0;i<len;i++) snprintf(line+2*i,3,"%02x",packet[i]);
    dprintf(fd,"EDGE_FRAME %s\\n",line);
    return len;
}
#define send uart
'''+wire+'\n#undef send\n')
    path=EDGE/'init.c'
    data=path.read_text()
    if program is None:
        program=(HERE/'server573_edge.c').read_text()
    path.write_text(data[:data.index('static int observe(void)')]+program)
    s.base.compile_init(EDGE,SIX,['-DSTATION_VM','-DBACKUP_VM','-DCANARY_H0_VM'])
    print(sp.check_output(['file',EDGE/'init'],text=True).strip())
    for name in ('key','challenge'):
        (EDGE/name).write_bytes(os.urandom(32 if name=='key' else 64))
    model=W/'prep/src/lab/model'
    files={'init':EDGE/'init','key':EDGE/'key','challenge':EDGE/'challenge',
           'reg.ko':model/'g0q_wdt_lifecycle.ko','driver.ko':model/'gunyah_wdt.ko'}
    ram={k:(b'',0o40700,0,0,0) for k in ('dev','proc','sys','control')}
    ram.update({k:(f.read_bytes(),0o100700,0,0,0) for k,f in files.items()})
    (EDGE/'init.cpio.gz').write_bytes(s.sk.archive(ram))


def run(out,seconds=SIX):
    check('edge_duration',seconds in (1800,SIX))
    log=out/'console.log'
    cmd=[W/'qemu/bin/qemu-system-aarch64','-machine','virt,gic-version=3,virtualization=on',
         '-cpu','cortex-a76','-smp','8','-m','512','-accel','tcg,thread=multi',
         '-nodefaults','-display','none','-monitor','none','-no-reboot','-serial','stdio',
         '-kernel',W/'Image','-initrd',EDGE/'init.cpio.gz','-device','virtio-rng-device']
    with log.open('xb') as f:
        sp.run(cmd,stdout=f,stderr=sp.STDOUT,stdin=sp.DEVNULL,check=True,timeout=55,
               env=dict(os.environ,LD_LIBRARY_PATH=str(W/'qemu/lib/x86_64-linux-gnu')))
    lines=log.read_bytes().replace(b'\r',b'')
    frames=re.findall(rb'^EDGE_FRAME ([0-9a-f]{232})$',lines,re.M)
    check('armed_frames',len(frames),1)
    packet=bytes.fromhex(frames[0].decode())
    check('header',packet[:64]==b'BV2ARMED'+(EDGE/'challenge').read_bytes()[8:])
    check('auth',hmac.compare_digest(packet[84:],hmac.digest((EDGE/'key').read_bytes(),packet[:84],'sha256')))
    rows,kicks=seconds//30+1,seconds//5+2
    duration=seconds*1000
    for a,b,label,target in ((64,72,'uptime_ms',duration+72500),(72,76,'kicks',kicks),(76,84,'feed_ms',duration+69000)):
        check(label,int.from_bytes(packet[a:b],'big'),target)
    for token in (b'SOAK long ', f'S4_END name=complete_ms value={duration+8500} limit={duration}'.encode(),
                  f'VM finish ms={duration+72500} fds=1'.encode(), f'SOAK return active=1 armed=1 rows={rows} '.encode(),
                  b'VM intercepted RESTART2 download'):
        check('terminal_'+token.decode().split()[0],token in lines)
    check('zero_stops',bool(re.search(rb'^VM end .* starts=1 pings=\d+ stops=0$',lines,re.M)))
    print(f'PASS {rows} acquisitions, {kicks} feeds, signed finish at service +{duration+8500} ms, armed Download')


if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1]=='build':
        build()
    else:
        run(W/sys.argv[2])
