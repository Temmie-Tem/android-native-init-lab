"""Standalone virtual loopback, no host network, radio, or home profile."""
import gzip,os,sys,subprocess as sp
from ipaddress import IPv4Address
from pathlib import Path
from assets import here
os.umask(0o077)
d=Path(sys.argv[1]).resolve()
o=d/'test-lan'
o.mkdir(exist_ok=True)
q=Path('workspace/private/tools/qemu-arm64-10.2.1/root').resolve()
rows=[]
for line in (d/'candidate/initramfs.list').read_text().splitlines():
    kind,path,*_=line.split()
    if kind in ('dir','slink','nod') or path.startswith('/lib/lib') or path.startswith('/lib/ld-') or path in (
            '/bin/busybox','/bin/dropbear','/bin/wifi','/etc/host','/home/lab/.ssh/authorized_keys'):
        rows.append(line)
for name in ('stop','lab'):
    rows.append(f'file /{name} {d}/endpoint/{name} 0700 0 0')
def put(name,text):
    f=o/name
    f.write_text(text)
    rows.append(f'file /{name.replace("_","/")} {f} 0700 0 0')
pc=IPv4Address(127<<24|2)
put('etc_station.pc',str(pc))
put('init','''#!/bin/sh
export PATH=/bin
busybox mount -t proc proc /proc
busybox mount -t sysfs sys /sys
busybox mount -t devtmpfs dev /dev
busybox mount -t tmpfs run /run
ip link set lo name wlan0 && ip link set wlan0 up || echo NET_FAIL
wifi broker </dev/null >/dev/null 2>&1 &
sleep 1
/lab attach && /lab scan && /lab join && /lab speed && /lab ssh && /check && echo LAN_OK
/lab speed && echo UNEXPECTED
/lab ssh && echo UNEXPECTED
/lab off
/stop
sleep 40
''')
# Mock the RF prerequisites and ping/iw text only. Exercise the real parser.
stage=(here/'stage').read_text().split('\nspeed)\n')[1].split('\noff)')[0]
put('bin_stage','''#!/bin/sh
[ "$1" = speed ] || exit 0
ready(){ return 0; }
echo synthetic >/run/gateway
iw(){ echo 'tx bitrate: 86.7 MBit/s'; }
ping(){
    echo '64 bytes from synthetic: seq=0 ttl=1 time=1.2 ms'
    echo '64 bytes from synthetic: seq=1 ttl=1 time=2.4 ms'
    echo '100 packets transmitted, 2 packets received, 98% packet loss'
}
''' + stage.rsplit(';;',1)[0])
sp.run(['aarch64-linux-gnu-gcc','-Wall','-Werror','-static','-Os','-s','-x','c','-','-o',o/'check'],input=b"""
#include <arpa/inet.h>
#include <fcntl.h>
#include <poll.h>
#include <unistd.h>
#include <string.h>
int main(void){
    struct sockaddr_in dst={.sin_family=AF_INET,.sin_port=htons(2222),.sin_addr.s_addr=htonl(INADDR_LOOPBACK)};
    int a=socket(AF_INET,SOCK_STREAM|SOCK_NONBLOCK,0);
    if(a<0 || !connect(a,(void*)&dst,sizeof dst))return 1;
    struct pollfd p={.fd=a,.events=POLLOUT};
    if(poll(&p,1,400)!=0)return 2;
    close(a);
    int b=socket(AF_INET,SOCK_STREAM,0);
    struct sockaddr_in src={.sin_family=AF_INET,.sin_addr.s_addr=htonl(INADDR_LOOPBACK+1)};
    alarm(6);
    if(bind(b,(void*)&src,sizeof src)||connect(b,(void*)&dst,sizeof dst))return 3;
    char buf[8];
    return recv(b,buf,sizeof buf,MSG_WAITALL)!=8||memcmp(buf,"SSH-2.0-",8);
}
""",check=True)
rows.append(f'file /check {o}/check 0700 0 0')
(o/'list').write_text('\n'.join(rows)+'\n')
rd=sp.check_output([d/'reference/gen_init_cpio','-t','0',o/'list'])
(o/'rd.gz').write_bytes(gzip.compress(rd,2,mtime=0))
with (o/'console').open('wb') as log:
    sp.run(['timeout','-k','2','28',q/'usr/bin/qemu-system-aarch64','-nodefaults','-machine',
            'virt,gic-version=3','-cpu','cortex-a76','-m','768M','-smp','2','-serial','stdio',
            '-display','none','-monitor','none','-nic','none','-no-reboot','-kernel',
            d/'usb-model-kernel/arch/arm64/boot/Image','-initrd',o/'rd.gz','-append','console=ttyAMA0 rdinit=/init'],
           env=dict(os.environ,LD_LIBRARY_PATH=str(q/'usr/lib/x86_64-linux-gnu')),stdout=log,stderr=sp.STDOUT,check=True)
raw=(o/'console').read_bytes()
assert b'LAN_OK' in raw and b'UNEXPECTED' not in raw and raw.count(b'rejected')==2
assert b'speed ok loss_pct=98 tx_Mbps=86.7 min_ms=1.200 avg_ms=1.800 max_ms=2.400' in raw
print('Guest PC allow, other source deny, Dropbear banner, speed arithmetic and duplicates passed')
