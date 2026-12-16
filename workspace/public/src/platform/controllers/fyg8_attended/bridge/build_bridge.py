"""Compose authenticated early observation and the existing 180 s server in RAM only."""
import json, os, shutil, stat, subprocess, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/n) for n in ('observed','early')]
import build_observed as service
import build_station as station
from build_station import only,part,require,sha
from baseline import OUT,SRC

def owner(s,svc,virtual):
    # Carry over the one conditional switch and its signed route record. No
    # legacy radio telemetry before the USB observer has released the worker.
    if not virtual:
        old=part(s,'#ifndef BACKUP_VM\n/* W3U1','static void must(')
        s=only(s,old,'static void usb_tick(void){mx_tick();}\n')
    s=only(s,part(s,'    if(!acquire_route()', '    int c=accept_peer("usb0")'),'''
#ifdef BACKUP_VM
    if(network("usb0"))return 11;
#else
    if(now_ms()>=60000 || !recovery_platform_ready())return 11;
    w12_route_authorized=1;
    mx_begin();
    if(usb())return 11;
#endif
''')
    if not virtual:
        s=only(s,part(s,'#ifndef BACKUP_VM\n    usb_note(9,','    if(c<0 || socketpair'),'')
    # The station script and the code reporting a successful send use fd 7.
    early=(station.HERE/'early.inc').read_text()
    ack=part(early,'static int acknowledged','static void usb_tick').replace('148000','120000')
    s=only(s,'#include "phase_peer.h"',ack+'#include "phase_peer.h"')
    init=part(s,'static int acquire_route(void)','#ifndef BACKUP_VM\n    usb_peer=' if not virtual else '    for(unsigned n=1;')
    init=only(init,'acquire_route','station_ready')
    init=only(init,'    unsigned i=0,j=0;', '    uuid[36]=0;\n    unsigned i=0,j=0;')
    init+='''
    unsigned char body[41]={1},reply=0;
    uint64_t start=now_ms();
    if(start>=105000)return 0;
    apt_w64(body+1,start);
    apt_sha("FYG8/READY/1",12,body+9);
    return !apt_call(&peer,5,body,sizeof body,&reply,1,3) && reply=='R' && now_ms()<119000;
}
'''
    radio=part(svc,'static void board_station(void)','struct read_boot {')
    require('const char *modules[]={"rfkill","cfg80211","brcmutil","brcmfmac","brcmfmac-wcc","g0q_wlan_gate","phy-qcom-qmp-pcie"};' in radio,'radio list')
    if virtual:
        radio=part(radio,'static void board_station','    must(mkdir("/run/wpa-root"')+radio[radio.index('    const char *modules[]'):]
    radio=only(radio,'        char name[128];',"""        mark('0'+i);
#ifndef BACKUP_VM
        char name[128];""")
    radio=only(radio,'close(f);\n    }',"""close(f);
#endif
        mark('A'+i);
    }""")
    check=part((station.STUB/'probe.inc').read_text(),'static int address_matches','/* Defined after')
    s=only(s,part(s,'static int acquire_route(void)','/* W12DIAG1:'),init+radio+check.replace('static int address_matches','int address_matches')+(HERE/'start.inc').read_text())
    s=only(s,'    obs_start();\n','')
    return only(s,'    int rc=send(pair[0],route,sizeof(route),MSG_NOSIGNAL)==sizeof(route) ? exercise(pair[0]) : 1;close(pair[0]);','''    if(send(pair[0],route,sizeof route,MSG_NOSIGNAL)!=sizeof route || bridge_start(pair[0])){
        close(pair[0]);return 15;
    }
    /* Announce readiness only after both optional listeners have been set up.
     * The station child has exited and cannot consume any W12 control byte. */
    obs_start();
    char ack[2];
    if(send(pair[0],"y",1,MSG_NOSIGNAL)!=1 ||
       recv(pair[0],ack,2,MSG_WAITALL)!=2 || ack[0]!='y' || ack[1]!='\\n' ||
       now_ms()>=120000)return 16;
    int rc=exercise(pair[0]);close(pair[0]);''')

def transport(s):
    s=only(s,'"encoding/pem"','"encoding/pem"\n    "encoding/binary"\n    "syscall"\n    "unsafe"')
    relay=part((station.HERE/'relay.inc').read_text(),'    chain:=','    return fmt.Errorf("too many events")')
    relay=only(relay,"if b[1]=='!' || b[1]=='s'{return nil}","if b[1]=='y'{break}; if n>=28{return fmt.Errorf(\"bridge order\")}")
    relay=only(relay,'ts.Sec>=150','ts.Sec>=120')
    relay=only(relay,'S22-STATION-EVENT-v1','FYG8-SERVICE-START-v1')
    key='if err = same(sc, append([]byte("W12ALLOW"), ctx[:]...));'
    return only(s,key,'''if err = same(sc, append([]byte("BSTART01"),ctx[:]...));err!=nil{return err}
    if err = sc.SetDeadline(time.Now().Add(100*time.Second));err!=nil{return err}
    if err = send(ctl,[]byte{'B'});err!=nil{return err}
'''+relay+'    '+key)

def ram_changes(ram,virtual):
    if virtual:
        base=service.unpack(service.old.checked(service.PILOT/'board/init.cpio.gz',service.PILOT_RAM))
        for n in ('network','network/busybox','network/station','network/check_lease','network/lease','network/ssid','network/iw','network/wpa_cli'):
            ram[n]=base[n]
        ram['diag']=(b'diag=normal\n',stat.S_IFREG|0o400,0,0,0)
        del ram['station-fixture']
    station.scripts(ram,virtual)

def build(target,virtual):
    require(__debug__ and target.is_relative_to(OUT) and target.resolve()==target and
            target.name==('vm' if virtual else 'board'),'private H0 build only')
    target.mkdir(mode=0o700)
    (target/'debian').mkdir()
    service.inputs(target,virtual)
    for src,key in station.inputs.items():
        require(sha(src)==key,'donor source changed')
    svc=target/'debian/service.c'
    text=svc.read_text()
    p=target/'owner.c'
    generated=owner(p.read_text(),text,virtual)
    # Only station_ready can use the header's local send reporter. This
    # translation unit must not acquire any other caller, even post-arm.
    require(generated.count('apt_call')==1 and generated.count('station_ready(')==2 and
            'apt_call(&peer,5,body,sizeof body,&reply,1,3)' in generated and
            'unsigned char body[41]={1}' in generated and 'apt_call' not in text and
            'CLOCK_BOOTTIME' in (target/'board.inc').read_text(),'unexpected fd 7 user or clock')
    p.write_text(generated)
    text=only(text,part(text,'static void board_station(void)','struct read_boot {'),'')
    if virtual:
        text=only(text,'    child("/station-fixture",NULL);','    child("/setup",NULL);')
    else:
        text=only(text,'    board_station();\n','')
    key='int main(int argc,char **argv){'
    svc.write_text(only(text,key,'''extern int address_matches(const char *);
'''+key+'''
    if(argc==3 && !strcmp(argv[1],"--check-lease"))return address_matches(argv[2]);'''))
    p=target/'phase_peer.h'
    p.write_text(only(p.read_text(),'    if(one_way)goto done;',"""    unsigned char sent[33]={'s'};
    apt_sha(frame,123+n,sent+1);
    if(send(7,sent,sizeof sent,MSG_NOSIGNAL)!=sizeof sent || !acknowledged('s'))_exit(94);
    if(one_way)goto done;"""))
    p=target/'transport.go'
    p.write_text(transport(p.read_text()))
    subprocess.run(['gofmt','-w',p],check=True)
    cc=['aarch64-linux-gnu-gcc','-std=gnu11','-O2','-static','-s','-ffunction-sections','-fdata-sections',
        '-Wl,--gc-sections','-Wall','-Werror','-Wno-unused-function','-Wno-misleading-indentation',
        '-I',service.base.ROOT/'resident','-I',service.base.SRC/'native-init',target/'debian/service.c',target/'owner.c']
    if not virtual:
        obj=service.old.checks/'guard/io.o'
        require(service.old.digest(obj)=='10915f529f7379bf3674006d1a5e811f83e8dbe7c67ba453bc9e9c523e9fafeb' and
                service.old.digest(service.old.checks/'guard/init')=='96d4e5f54400525afe2a8a7dbadd196d241633e5ad0eb8980e6c003a06560edf','guardian')
        cc.append(obj)
    for i in ('init','init-repeat'):
        subprocess.run([*cc,'-o',target/i],check=True)
    require(service.old.digest(target/'init')==service.old.digest(target/'init-repeat'),'C repeat build')
    subprocess.run(['go','build','-buildvcs=false','-trimpath','-ldflags=-s -w -buildid=',
                    '-o',target/'transport',target/'transport.go',target/'roles.go'],check=True,
                   env=dict(os.environ,GOOS='linux',GOARCH='arm64',CGO_ENABLED='0',GOPROXY='off',GOTOOLCHAIN='local',GOFLAGS=''))
    for name in ('init','transport'):
        require(b'ARM aarch64' in subprocess.check_output(['file',target/name]),'ARM64 required')
    src=service.PILOT/target.name
    ram=service.unpack(service.old.checked(src/'init.cpio.gz',service.VM_RAM if virtual else service.PILOT_RAM))
    ram_changes(ram,virtual)
    info=json.loads((src/'build.json').read_bytes())
    cred=target/'keys'
    service.base.credentials(cred)
    for member,name in service.MEMBERS.items():
        ram[member]=((cred/name).read_bytes(),*ram[member][1:])
    for role,uid in [('observe',65533),('cancel',65532)]:
        service.base.credentials(cred/role)
        for name in ('client.crt','server.crt','server.key'):
            ram['identity/'+role+'-'+name]=((cred/role/name).read_bytes(),stat.S_IFREG|0o400,uid,0,0)
    for name in ('init','transport'):
        ram[name]=((target/name).read_bytes(),*ram[name][1:])
        info['components'][name]=service.old.digest(target/name)
    if not virtual:
        require(sha(src/'pc_service_power.ko')=='7fcf75a8d92157b82a602e061eae2e7987619c29ccd3d4feffa9e6593c64bad2',
                'power sampler changed')
        shutil.copyfile(src/'pc_service_power.ko',target/'pc_service_power.ko')
    data=service.codec().archive(ram)
    require(service.unpack(data)==ram,'cpio round trip')
    (target/'init.cpio.gz').write_bytes(data)
    info.update(initramfs=sha(target/'init.cpio.gz'),observation='bridge-1')
    (target/'build.json').write_text(json.dumps(info,indent=2)+'\n')
    print('built',target.name,info['initramfs'])


if __name__=='__main__':
    os.umask(0o077)
    path=Path(sys.argv[1]).resolve()
    require(path.name in ('board','vm'),'bad target')
    build(path,path.name=='vm')
