"""Build the FYG8 early station diagnostic. Does not open USB or run a device task."""
from pathlib import Path
import os,sys,json,re,stat,subprocess,hashlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'lan'))
from baseline import ROOT,SRC,OUT,PILOT,build,codec,unpack,sha,PILOT_RAM,MEMBERS,require,read,pin
USB=OUT/'s22plus-debian-file-backup-h0-20261205/control/handset/board.inc'
GUARD=OUT/'s22plus-fyg8-v2-enroll-20261216/rebuild/guard/io.o'
STUB=SRC/'mainline/s22plus_wdt_h0/station_observation'
inputs={USB:'370f7fb827756be111c125857b60a35b982d7ca5df86eb3ab7063562108ab515',
        GUARD:'10915f529f7379bf3674006d1a5e811f83e8dbe7c67ba453bc9e9c523e9fafeb',
        PILOT/'board/owner.c':'4f77d61f98d685d536ae8f9f0bd01be1108f2a2c1ffa9e4276a11c88b653ff54',
        PILOT/'board/debian/service.c':'2899c1007b6e14afaee4f7c2a11a334fed852c6538aec5d243b7aeb5e04f9928',
        PILOT/'board/transport.go':'15bee014dbc4667fa6e1839213212a5d3cfe36cc1644d246ce2c51cb907d2127',
        PILOT/'board/phase_peer.h':'eb4575a9418ed998b19137830c9e78a4e8355b05dd6a4c9db163af563ef285fd',
        PILOT/'board/peer_constants.h':'17c5072cafda45cb670cdeb100e2475ffa140e3604aa656ad1854521ac29862d',
        STUB/'model.py':'61c52cf949f2206df41709aad791762296497ee151e9fe62b6a25dd4bebc8dc5'}
def only(s,a,b):
    require(s.count(a)==1,'unexpected donor layout')
    return s.replace(a,b)
def part(s,a,b):
    return s[s.index(a):s.index(b,s.index(a))]
def generate(folder,vm):
    for src,digest in inputs.items():
        require(sha(src)==digest,'source drift '+src.name)
    donor=PILOT/'board'
    base=(donor/'owner.c').read_text()
    svc=(donor/'debian/service.c').read_text()
    usb=USB.read_text()
    (folder/'board.inc').write_text(usb)
    constants=(donor/'peer_constants.h').read_text()
    if vm:
        constants,n=re.subn(r'(#define APT_HOST_IP )"[^"]+"',r'\1"192.168.73.1"',constants)
        require(n==1,'fixture net')
    (folder/'peer_constants.h').write_text(constants)
    (folder/'phase_peer.h').write_bytes((donor/'phase_peer.h').read_bytes())
    c=part(base,'#define _GNU_SOURCE','#define SERVICE_END')
    c+=part(base,'static int drop(', '#include "s22plus_fyg8_max77705_result_parser.inc.c"')
    c+='#include "s22plus_fyg8_max77705_result_parser.inc.c"\n#include "phase_peer.h"\n'
    c+=part(base,'static void must(','static int acquire_route(')
    c+=part((STUB/'probe.inc').read_text(),'static int address_matches','/* Defined after')
    station=part(svc,'static void board_station(void)','struct read_boot {')
    from s22plus_early_station_v1 import MODULES
    require('const char *modules[]={'+','.join('"'+m+'"' for m in MODULES)+'};' in station,'module stage drift')
    station=only(station,'board_station(void)','station(void)')
    station=only(station,'        char name[128];','''        mark('0'+i);
#ifdef STATION_VM
        if(i==2 && fixture("diag=module-error"))_exit(81);
        if(i==2 && fixture("diag=hang"))for(;;)pause();
#else
        char name[128];''')
    station=only(station,'close(f);\n    }','''close(f);
#endif
        mark('A'+i);
    }''')
    if vm:
        station=part(station,'static void station(void)','    must(mkdir("/run/wpa-root"')+station[station.index('    const char *modules[]'):]
        c+='#include <sys/reboot.h>\nstatic int system_vm_usb(void){child("/setup",NULL);return 0;}\n'
    c+=(HERE/'early.inc').read_text()+station
    (folder/'init.c').write_text(c)
    go=(donor/'transport.go').read_text().split('for step := byte(0);')[0]
    go=only(go,'"encoding/pem"','"encoding/pem"\n    "encoding/binary"\n    "syscall"\n    "unsafe"')
    for old,new in [('W12REQ01','STAREQ01'),('W12HEL01','STAHEL01'),('W12ALLOW','STAGO001')]:
        go=only(go,old,new)
    (folder/'transport.go').write_text(go+(HERE/'relay.inc').read_text())
    subprocess.run(['gofmt','-w',folder/'transport.go'],check=True)
    cc=['aarch64-linux-gnu-gcc','-std=gnu11','-O2','-static','-s','-ffunction-sections','-fdata-sections',
        '-Wl,--gc-sections','-Wall','-Werror','-Wno-unused-function','-Wno-misleading-indentation',
        '-I',SRC/'native-init',folder/'init.c']
    cc+=['-DSTATION_VM','-DBACKUP_VM','-DCANARY_H0_VM'] if vm else [GUARD]
    subprocess.run([*cc,'-o',folder/'init'],check=True)
    subprocess.run(['go','build','-buildvcs=false','-trimpath','-ldflags=-s -w -buildid=',
                    '-o',folder/'transport',folder/'transport.go'],check=True,
                   env=dict(os.environ,GOOS='linux',GOARCH='arm64',CGO_ENABLED='0',GOPROXY='off',GOTOOLCHAIN='local',GOFLAGS=''))
    for n in ('init','transport'):
        require(b'ARM aarch64' in subprocess.check_output(['file',folder/n]),'ARM64 only')

def scripts(ram,vm):
    f='network/station';g='network/lease'
    s=ram[f][0].decode()
    lease=ram[g][0].decode()
    notifier="""event() { printf '%s' "$1" >&7 && IFS= read -r ack <&7 && [ "$ack" = "$1" ] || exit 78; }
"""
    def edit(s,key,tag):
        return only(s,key,key+'\n'+tag)
    if vm:
        s=only(s,'b=/run/net/busybox','b=/tool')
        lease=only(lease,'b=/run/net/busybox','b=/tool')
        a=part(s,'        ep=','        /run/net/iw')
        s=only(s,a,'')
        s=only(s,'echo 1 >/proc/sys/net/ipv6/conf/wlan0/disable_ipv6',':')
    require(s.count('udhcpc -f -n -q -t 4 -T 3 -i wlan0')==1,'one-shot DHCP required')
    s=only(s,'-f /run/wpa.log','-f /run/wpa.log 7>&-')
    s=edit(s,'set -eu',notifier+'event w')
    s=only(s,'    "$b" chroot /run/wpa-root','    event r\n    event a\n    "$b" chroot /run/wpa-root')
    s=edit(s,'until ap=$(matched); do i=$((i+1)); [ "$i" -lt 45 ] || exit 1; "$b" sleep 1; done','    event p')
    s=only(s,'if ! "$b" udhcpc','event d\nif ! "$b" udhcpc')
    s=edit(s,'IFS= read -r gateway </run/net-gateway','event g')
    s=edit(s,'then [ "$(matched)" = "$ap" ]; fi','event h')
    lease=edit(lease,'set -eu',notifier)
    lease=edit(lease,'    bound) ;;\n    *) exit 1 ;;\nesac','event o')
    lease=edit(lease,'/run/net/check_lease "$ip" "$subnet" "$1" || exit 1','event l')
    lease=edit(lease,'"$b" ifconfig wlan0 "$ip" netmask "$subnet" up','/init --check-lease "$ip" || exit 1\nevent i')
    for k,data in [(f,s),(g,lease)]:ram[k]=(data.encode(),*ram[k][1:])
    if vm:
        for name,contents in (('setup','setup.sh'),('tool','tool.sh'),('network/wpa_cli','status.sh'),('network/iw','iw.sh')):
            ram[name]=((HERE/contents).read_bytes(),stat.S_IFREG|0o555,0,0,0)
        ram['network/ssid']=(b'model\n',stat.S_IFREG|0o400,0,0,0)

def archive(folder,vm):
    raw=build.checked(PILOT/'board/init.cpio.gz',PILOT_RAM)
    old=unpack(raw)
    fixed={'dev','dev/console','run','proc','sys','control','config','network','identity','init','transport',*MEMBERS}
    selected={'network/'+n for n in ['busybox','station','check_lease','lease','ssid','iw','wpa_cli']}
    ram={k:v for k,v in old.items() if k in fixed or (k in selected if vm else k.startswith(('network/','lib/')) or k=='lib')}
    require(fixed<=set(ram) and 'network/virtio-model' not in ram,'bad archive')
    scripts(ram,vm)
    for member,name in MEMBERS.items():
        raw=(folder/'keys'/name).read_bytes()
        require(raw!=old[member][0],'rekey failed')
        ram[member]=(raw,*old[member][1:])
    for k in ('init','transport'):ram[k]=((folder/k).read_bytes(),*old[k][1:])
    return codec().archive(ram)

def create(folder):
    require(__debug__ and folder.resolve()==folder and folder.is_relative_to(OUT) and folder.name in ('board','vm'),'new H0 folder')
    vm=folder.name=='vm'
    folder.mkdir(mode=0o700)
    build.credentials(folder/'keys')
    generate(folder,vm)
    data=archive(folder,vm)
    (folder/'init.cpio.gz').write_bytes(data)
    info=dict(vm=vm,device_actions=0,authority=False,kernel=build.PERF_SHA,
              initramfs=sha(folder/'init.cpio.gz'),components={k:sha(folder/k) for k in ('init','transport')})
    (folder/'build.json').write_text(json.dumps(info,sort_keys=True)+'\n')
    print(folder.name,info['initramfs'])

if __name__=='__main__':
    os.umask(0o077)
    create(Path(sys.argv[1]).absolute())
