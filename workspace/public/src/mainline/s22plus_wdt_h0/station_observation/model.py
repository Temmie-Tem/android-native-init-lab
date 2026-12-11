"""ARM64 station controls with a QEMU-only DHCP server and no passthrough devices."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import stat
import struct
import subprocess

from build import ROOT, R3, cpio_uid, members, replace_once, read, verify, publish, pin
from report import decode, join_packet
SRC = ROOT/'workspace/public/src'

# The station/lease decision logic is retained. Stub only radio status, physical setup and
# timeout pacing. The positive case runs the guest DHCP client, real address ioctl and UDP send.
SHELL = '''#!/network/busybox sh
B=/network/busybox
if [ "$1" = --check-lease ]; then exec /probe "$@"; fi
$B mount -t devtmpfs dev /dev
exec >/dev/ttyAMA0 2>&1
set -eu
$B mount -t proc proc /proc
$B mkdir -p /run/net /run/wpa_supplicant /run/sshd /tmp /bin
$B ln -s /network/busybox /bin/sh
$B mount -o bind /network /run/net
export PATH=/bin:/network
$B mkdir -p /sys/bus/pci/devices/0000:01:00.0/net/wlan0 /sys/bus/pci/drivers/brcmfmac /sys/class/net/wlan0
ep=/sys/bus/pci/devices/0000:01:00.0
$B ln -s "$ep" /sys/class/net/wlan0/device
$B ln -s /sys/bus/pci/drivers/brcmfmac "$ep/driver"
echo 0x14e4 >"$ep/vendor"; echo 0x4441 >"$ep/device"
$B ip link set eth0 name wlan0
for c in assoc-fail dhcp-fail lease-mismatch pre-send send-error sent; do
    echo "$c" >/run/case
    $B rm -f /run/wobs-associated /run/wobs-lease /run/net-gateway
    $B ip -4 addr flush dev wlan0
    /probe "$c"
    [ ! -e /run/dhcp.log ] || $B cat /run/dhcp.log
done
$B ip -4 addr flush dev wlan0
$B ip link set wlan0 down
[ -z "$($B ip -4 addr show dev wlan0 | $B grep 'inet ')" ]
$B mount -t sysfs sysfs /sys
$B mkdir -p /config
$B insmod /dummy_hcd.ko
read saved </run/model-negative
/probe --usb "$saved"
for i in 1 2 3 4 5; do
    for node in /sys/bus/usb/devices/*/product; do
        if [ -f "$node" ] && [ "$($B cat "$node")" = "$saved" ]; then
            echo "WOBS_USB $saved"
            echo WOBS_MODEL_COMPLETE
            $B poweroff -f
            exit
        fi
    done
    $B sleep 1
done
echo WOBS_USB_MISSING
$B poweroff -f
exit 1
'''
TOOL = '''#!/network/busybox sh
B=/network/busybox
read c </run/case
case "$1" in
sleep) exit 0;;
chroot) exit 0;;
udhcpc) [ "$c" != dhcp-fail ] || exit 1;;
ifconfig) if [ "$c" = lease-mismatch ] && [ "$#" -gt 3 ]; then exit 0; fi;;
ping) if [ "$c" = pre-send ]; then exit 1; fi;;
esac
exec "$B" "$@"
'''
STATUS = '''#!/network/busybox sh
read c </run/case
if [ "$c" = assoc-fail ]; then echo wpa_state=SCANNING; exit 0; fi
echo ssid=model
echo wpa_state=COMPLETED
echo key_mgmt=WPA2-PSK
echo bssid=model
'''
DRIVER = r'''
#undef main
int main(int argc,char **argv)
{
    if(argc==3 && !strcmp(argv[1],"--check-lease"))return address_matches(argv[2]);
    if(argc==3 && !strcmp(argv[1],"--usb")){
        if(strlen(argv[2])>=sizeof(observed_product))return 5;
        strcpy(observed_product,argv[2]);deadline=now_ms()+5000;return usb();
    }
    if(argc!=2)return 1;
    tx=mmap(NULL,sizeof(*tx),PROT_READ|PROT_WRITE,MAP_SHARED|MAP_ANONYMOUS,-1,0);
    if(tx==MAP_FAILED)return 2;
    pid_t child=fork();if(child==0)_exit(observe_wifi());
    int st;if(child<0 || waitpid(child,&st,0)!=child || !WIFEXITED(st))return 3;
    report_wifi(WEXITSTATUS(st));
    if(!strcmp(argv[1],"dhcp-fail")){
        FILE *f=fopen("/run/model-negative","w");if(!f)return 4;
        fprintf(f,"%s\n",observed_product);if(fclose(f))return 4;
    }
    printf("WOBS_MODEL %s %s\n",argv[1],observed_product);
    return 0;
}
'''

def frames(path):
    # QEMU filter-dump PCAP: Ethernet / IPv4 / UDP.
    data=path.read_bytes()
    order={b'\xd4\xc3\xb2\xa1':'<',b'\xa1\xb2\xc3\xd4':'>'}[data[:4]]
    assert struct.unpack_from(order+'I',data,20)[0]==1
    i=24
    while i<len(data):
        _,_,n,_=struct.unpack_from(order+'4I',data,i); i+=16
        pkt=data[i:i+n];i+=n
        if pkt[12:14]!=b'\x08\x00' or pkt[23]!=17:continue
        pos=14+(pkt[14]&15)*4
        if struct.unpack_from('>H',pkt,pos+2)[0]==48479:
            yield pkt[pos+8:pos+struct.unpack_from('>H',pkt,pos+4)[0]]


def check_loaders(board, out):
    donor=read(R3/'delivery.json')
    old=members(verify(donor['runtime_sources']['initramfs'],maximum=128<<20).read_bytes())
    new=members((board/'observation.cpio.gz').read_bytes())
    assert 'lib' not in old and not any(k.startswith('lib/') for k in old)
    assert new['lib'][2]==b'/run/net/lib' and stat.S_ISLNK(new['lib'][1])
    # Extract only the two public tools and their shared libraries, with no station credentials.
    network=out/'tool-root'
    network.mkdir(mode=0o700)
    for name,item in old.items():
        if name not in ('network/iw','network/wpa_cli') and not name.startswith('network/lib/'):
            continue
        assert item==new[name]
        target=network/name.removeprefix('network/')
        target.parent.mkdir(exist_ok=True,parents=True)
        if stat.S_ISREG(item[1]):
            target.write_bytes(item[2])
            target.chmod(0o500)
        elif stat.S_ISLNK(item[1]):
            target.symlink_to(item[2].decode())
        else:
            assert stat.S_ISDIR(item[1])
            target.mkdir(exist_ok=True)
    results=[]
    for fixed in (False, True):
        cmd=['/usr/bin/bwrap','--unshare-all','--die-with-parent','--ro-bind',network,'/run/net',
             '--ro-bind','/usr/bin/qemu-aarch64','/qemu','--dev','/dev','--proc','/proc',
             '--setenv','LD_LIBRARY_PATH','/run/net/lib','--setenv','QEMU_LD_PREFIX','/']
        if fixed:
            cmd+=['--symlink','/run/net/lib','/lib']
        for tool,arg in [('iw','--version'),('wpa_cli','-v')]:
            run=subprocess.run(cmd+['--','/qemu','/run/net/'+tool,arg],capture_output=True,timeout=5)
            if fixed:
                assert run.returncode==0 and tool.encode() in run.stdout
            else:
                assert run.returncode!=0 and b"/lib/ld-linux-aarch64.so.1" in run.stderr and b"No such file" in run.stderr
            results.append(dict(fixed=fixed,tool=tool,exit_status=run.returncode,
                                stdout=run.stdout.decode(),stderr=run.stderr.decode()))
    return publish(out/'elf-execution.json',results)


def model(board, out):
    os.umask(0o077)
    out.mkdir(mode=0o700)
    candidate=pin(board/'candidate.json')
    record=read(verify(candidate))
    assert verify(record['initramfs'],maximum=128<<20)==board/'observation.cpio.gz'
    for receipt in record['sources']:
        verify(receipt)
    elf=check_loaders(board,out)
    entries=members((board/'observation.cpio.gz').read_bytes())
    # No handset station credentials, derived firmware, or real run keys in the fixture.
    keep={k:v for k,v in entries.items() if k in ('network','network/busybox','network/station','network/lease',
         'network/check_lease','dev','proc','run','sys','identity','lib')}
    def add(path,data,mode=0o555):
        keep[path]=(path,stat.S_IFREG|mode,data,0,0)
    station=keep['network/station'][2].decode()
    # Use guest command shims for fault injection. The IPv6 sysctl is irrelevant to this IPv4 fixture.
    station=replace_once(station,'b=/run/net/busybox','b=/tool')
    station=replace_once(station,'echo 1 >/proc/sys/net/ipv6/conf/wlan0/disable_ipv6',':')
    add('network/station',station.encode());add('network/lease',replace_once(keep['network/lease'][2].decode(),'b=/run/net/busybox','b=/tool').encode())
    add('network/ssid',b'model\n',0o400)
    add('network/wpa_cli',STATUS.encode())
    add('network/iw',b'#!/network/busybox sh\necho "type managed"\n')
    add('init',SHELL.encode());add('tool',TOOL.encode())
    key=bytes(range(1,33));binding=bytes(range(32))
    add('identity/binding',binding,0o400);add('wifi.key',key,0o400)
    add('dummy_hcd.ko',(R3.parent/'s22plus-backup-ufs-ready-h0-20261205-1/ncm-model-modules/dummy_hcd.ko').read_bytes())
    # Use the retained virtual USB controller with the candidate's actual descriptor writer.
    board_header=(board/'board.inc').read_text()
    board_header,n=re.subn(r'(static const char canary_udc\[\]=)"[^"]+";',r'\1"dummy_udc.0";',board_header)
    assert n==1
    (out/'board.inc').write_text(board_header)
    code=(board/'init.c').read_text()
    code=replace_once(code,'    board_station();','    child("/run/net/station",NULL);')
    code=replace_once(code,'ssize_t rc = send(fd, data, size, flags);', '''ssize_t rc;
    char mode[32]={0};FILE *f=fopen("/run/case","r");if(f){if(!fgets(mode,sizeof mode,f))mode[0]=0;fclose(f);}
    if(!strcmp(mode,"send-error\\n")){errno=ENETUNREACH;rc=-1;}else rc=send(fd,data,size,flags);''')
    # The guest serial carries the actual signed product bytes; no Samsung UDC in virt.
    code=replace_once(code,'if (!usb()) {','if (0) {')
    (out/'fixture.c').write_text('#define main candidate_main\n'+code+DRIVER)
    subprocess.run(['aarch64-linux-gnu-gcc','-static','-O2','-I',board,'-I',SRC/'native-init',out/'fixture.c','-o',out/'probe'],check=True)
    add('probe',(out/'probe').read_bytes())
    ir=out/'model.cpio.gz';ir.write_bytes(cpio_uid.archive(keep.values()))
    emu=ROOT/'workspace/private/tools/qemu-arm64-10.2.1/root'
    assert hashlib.sha256((emu/'usr/bin/qemu-system-aarch64').read_bytes()).hexdigest()==read(board/'entry-tests/result.json')['qemu_sha256']
    kernel=verify(read(R3/'delivery.json')['runtime_sources']['kernel'],maximum=128<<20)
    # Same private prefix as the compiled peer. QEMU's user gateway exists only inside this restricted VM.
    import ipaddress
    addr=ipaddress.ip_interface(read(R3/'delivery.json')['lan_plan']['host'])
    net=str(addr.network);gateway=str(addr.ip)
    cmd=['/usr/bin/bwrap','--unshare-all','--die-with-parent','--ro-bind','/','/','--bind',out,out,
         '--dev','/dev','--tmpfs','/sys','--proc','/proc','--',emu/'usr/bin/qemu-system-aarch64','-machine','virt,gic-version=3','-cpu','cortex-a76','-m','512',
         '-display','none','-monitor','none','-no-reboot','-serial','stdio','-kernel',kernel,'-initrd',ir,
         '-netdev',f'user,id=n,ipv6=off,net={net},host={gateway},dhcpstart={addr.network[64]}',
         '-device','virtio-net-device,netdev=n','-object',f'filter-dump,id=cap,netdev=n,file={out/"packets.pcap"}',
         '-device','virtio-rng-device']
    with (out/'guest.log').open('xb') as log:
        subprocess.run(cmd,env=dict(os.environ,LD_LIBRARY_PATH=str(emu/'usr/lib/x86_64-linux-gnu')),stdout=log,stderr=subprocess.STDOUT,timeout=120,check=True)
    log=(out/'guest.log').read_text(errors='replace')
    assert 'WOBS_MODEL_COMPLETE' in log
    expected={'assoc-fail':0,'dhcp-fail':1,'lease-mismatch':1,'pre-send':3,'send-error':7,'sent':15}
    seen={}
    for case,product in re.findall(r'^WOBS_MODEL (\S+) (WOBS1-[^\s]+)',log,re.M):
        result=decode(product,key)
        bits=sum(int(result[k])<<i for i,k in enumerate(('association_confirmed','address_confirmed','first_send_entered','datagram_accepted_locally')))
        assert case not in seen and bits==expected[case],(case,bits,expected[case])
        seen[case]=result
    assert set(seen)==set(expected)
    usb=re.findall(r'^WOBS_USB (WOBS1-[^\s]+)',log,re.M)
    assert len(usb)==1 and decode(usb[0],key)==seen['dhcp-fail']
    packets=list(frames(out/'packets.pcap'))
    assert len(packets)==1 and join_packet(seen['sent'],packets[0],key,binding)
    # An interrupted child may leave a prepared digest without publishing the attempt,
    # or be killed between the successful send and publishing its local completion.
    import hmac
    sent=re.search(r'^WOBS_MODEL sent (WOBS1-[^\s]+)',log,re.M)[1]
    def interrupted(bits):
        fields=sent.split('-')[:-1]; fields[2]=bits; fields[3]='5a'
        data='-'.join(fields)
        return decode(data+'-'+hmac.digest(key,data.encode(),'sha256')[:16].hex(),key)
    assert interrupted('03')['frame_digest'] is None
    cut=interrupted('07')
    assert not cut['datagram_accepted_locally'] and join_packet(cut,packets[0],key,binding)
    for bad_key,bad_packet,bad_binding in [(bytes(32),packets[0],binding),(key,packets[0][:-1]+bytes([packets[0][-1]^1]),binding),(key,packets[0],bytes(32))]:
        try:join_packet(cut,bad_packet,bad_key,bad_binding)
        except ValueError:pass
        else:raise AssertionError('foreign packet accepted')
    publish(out/'result.json',dict(model='ARM64 QEMU in isolated host network namespace, simulated association, real DHCP on positive path',cases=seen,
        candidate=candidate,checker=pin(Path(__file__).resolve()),decoder=pin(Path(__file__).with_name('report.py').resolve()),
        elf_execution=elf,matching_datagrams=1,usb_negative_readback=True,interrupted_send_controls=2,serial=pin(out/'guest.log'),capture=pin(out/'packets.pcap'),device_actions=0))
    print('Validated six stage outcomes and one matching captured Wi-Fi request.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('board',type=Path);parser.add_argument('out',type=Path)
    args=parser.parse_args();model(args.board.resolve(),args.out.resolve())
