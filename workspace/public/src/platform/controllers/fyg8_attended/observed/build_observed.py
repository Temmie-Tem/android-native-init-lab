"""Build one fixed attended observer profile from the closed pilot, offline only."""
from pathlib import Path
import json
import os
import shutil
import stat
import subprocess
import sys
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'loss'),str(HERE.parent/'lan')]
import loss_build as old
from baseline import unpack,codec,PILOT_RAM,VM_RAM,MEMBERS
from s22plus_native_records_v3 import require
from hashlib import sha256

base=old.base
PILOT=old.old/'build'
PINS={
 'owner.c':('4f77d61f98d685d536ae8f9f0bd01be1108f2a2c1ffa9e4276a11c88b653ff54',
            'd441639924ca1a1dbc029835f130cac1709457a1ace0d19f811c702d5999b6dd'),
 'debian/service.c':('2899c1007b6e14afaee4f7c2a11a334fed852c6538aec5d243b7aeb5e04f9928',
                     'b29a78b0eae340fc887a8940c5a0f5844885075a225f730472df8b11c9566ea7'),
 'transport.go':('15bee014dbc4667fa6e1839213212a5d3cfe36cc1644d246ce2c51cb907d2127',)*2}
change=old.change
def actor(s):
    key='static int notify_owner(const char *path,char tag)'
    s=change(s,key,'''const char *obs_lan_host(void){return APT_HOST_IP;}
static uint16_t obs_peak;
'''+key)
    s=change(s,'    int ok=!connect(c,', '''    unsigned char q[3]={'Q',obs_peak&255,obs_peak>>8};
    if(tag=='Q'){
        int got=!connect(c,(struct sockaddr*)&addr,sizeof(addr)) &&
              send(c,q,sizeof q,MSG_NOSIGNAL)==sizeof q && poll(&p,1,8000)==1 &&
              recv(c,&answer,1,MSG_TRUNC)==1;
        close(c);
        return !got?0:answer=='C'?2:answer=='Y'?1:0;
    }
    int ok=!connect(c,''')
    s=change(s,'    last_scan=now;TRACE.scans++;','    last_scan=now;TRACE.scans++;obs_peak=peak/100;')
    return change(s,'        if(!supervising(CPUSOCK) || active_lighttpd()!=pid)goto aborted;', '''
        int gate=notify_owner(CPUSOCK,'Q');
        if(!gate || active_lighttpd()!=pid)goto aborted;
        if(gate==2){cpu_stop(109);goto stopped;}''')

def owner(s):
    a='static int request(int *release)'
    s=change(s,a,(HERE/'observe.inc').read_text()+'\n'+a)
    s=change(s,"    if(tag=='P' && peer.pid>1", """    if(tag=='Q' && peer.pid>1 && peer.pid==perf_observer && !perf_seen){
        unsigned char q[3];
        if(recv(c,q,sizeof(q),MSG_TRUNC)!=sizeof(q) || q[0]!='Q'){close(c);return -1;}
        unsigned peak=q[1]+256U*q[2];
        struct obs_copy copy={now_ms(),peak?(int)peak:-1,0,-1};
        return obs_query(c,&copy);
    }
    if(tag=='P' && peer.pid>1""")
    s=change(s,'perf_observer=peer.pid;idle_service=1;', 'perf_observer=peer.pid;obs_actor=pidfd_open(peer.pid,0);idle_service=1;')
    a='static int idle_publish(int ctl)'
    s=change(s,a,'''static int obs_query(int fd,const struct obs_copy *copy)
{
    struct obs_copy report=*copy;
    if(readings){
        report.sampled=history[readings-1].end;
        report.battery=history[readings-1].deci;
    }
    (void)send(obs_output,&report,sizeof report,MSG_DONTWAIT|MSG_NOSIGNAL);
    char cmd=0;
    struct pollfd actor={obs_actor,POLLIN,0};
    if(obs_actor>=0 && poll(&actor,1,0)==0 && !obs_cancelled && !experiment.error && !power_fault && !pending.ping &&
       readings && !perf_seen && recv(obs_input,&cmd,1,MSG_DONTWAIT|MSG_TRUNC)==1 && cmd=='C'){
        obs_cancelled=1;
    }
    int ok=send(fd,obs_cancelled?"C":"Y",1,MSG_NOSIGNAL)==1;
    close(fd);return ok?0:-1;
}
''' + a)
    s=change(s,'    APPEND("I1 1 L1 ");','''    if(obs_cancelled){
        if(!perf_seen || perf.trace.error!=109 || !readings || power_fault || experiment.error)return -1;
        APPEND("I1 1 E1 109 %u %u %u\\n",readings,health_checks,perf.trace.scans);
        data[0]=len>>8;data[1]=len&255;
        return send(ctl,data,len+2,MSG_NOSIGNAL|MSG_DONTWAIT)==(ssize_t)(len+2)?0:-1;
    }
    APPEND("I1 1 L1 ");''')
    s=change(s,'    const unsigned char done=255;', '''    if(obs_cancelled && (!perf_seen || perf.trace.error!=109 || !readings || power_fault || experiment.error))return 6;
    const unsigned char done=255;''')
    s=change(s,'power_fault || readings!=METER_SLOTS || idle_publish','power_fault || (!obs_cancelled && readings!=METER_SLOTS) || idle_publish')
    # The coordinator serializes Q and meter orders. Never begin another
    # conversion during a committed early shutdown, including the 60 s edge.
    s=change(s,'long_power(step,t)','(!obs_cancelled && long_power(step,t))')
    return change(s,'    int tls=fork();','    obs_start();\n    int tls=fork();')

def inputs(target,virtual):
    src=PILOT/('vm' if virtual else 'board')
    for name in ('board.inc','peer_constants.h','phase_peer.h','pc_power_calibration.h','debian/phase_peer.h','debian/peer_constants.h'):
        shutil.copyfile(src/name,target/name)
    for name,adapt in [('owner.c',owner),('debian/service.c',actor),('transport.go',lambda x:change(x,
        'if err = send(sc, []byte("W12DONE1"), ctx[:]); err != nil {',
        '''terminal := "W12DONE1"
            if bytes.HasPrefix(report,[]byte("I1 1 E1 ")){terminal="W12HALT1"}
            if err = send(sc, []byte(terminal), ctx[:]); err != nil {'''))]:
        s=old.checked(src/name,PINS[name][virtual]).decode()
        (target/name).write_text(adapt(s))
    shutil.copyfile(HERE/'roles.go',target/'roles.go')


def build(target,virtual):
    require(__debug__ and target.is_relative_to(old.vm.model.PRIOR.resolve()),'private build only')
    target.mkdir(mode=0o700)
    (target/'debian').mkdir()
    inputs(target,virtual)
    cc=['aarch64-linux-gnu-gcc','-std=gnu11','-O2','-static','-s','-ffunction-sections','-fdata-sections',
        '-Wl,--gc-sections','-Wall','-Werror','-Wno-unused-function','-Wno-misleading-indentation',
        '-I',base.ROOT/'resident','-I',base.SRC/'native-init',target/'debian/service.c',target/'owner.c']
    if not virtual:
        obj=old.checks/'guard/io.o'
        require(old.digest(obj)=='10915f529f7379bf3674006d1a5e811f83e8dbe7c67ba453bc9e9c523e9fafeb' and
                old.digest(old.checks/'guard/init')=='96d4e5f54400525afe2a8a7dbadd196d241633e5ad0eb8980e6c003a06560edf','guardian')
        cc.append(obj)
    for i in ('init','init-repeat'):
        subprocess.run([*cc,'-o',target/i],check=True)
    require(old.digest(target/'init')==old.digest(target/'init-repeat'),'C repeat build')
    subprocess.run(['go','build','-buildvcs=false','-trimpath','-ldflags=-s -w -buildid=',
                    '-o',target/'transport',target/'transport.go',target/'roles.go'],check=True,
                   env=dict(os.environ,GOOS='linux',GOARCH='arm64',CGO_ENABLED='0',GOPROXY='off',GOTOOLCHAIN='local',GOFLAGS=''))
    for name in ('init','transport'):
        require(b'ARM aarch64' in subprocess.check_output(['file',target/name]),'ARM64 required')
    src=PILOT/target.name
    ram=unpack(old.checked(src/'init.cpio.gz',VM_RAM if virtual else PILOT_RAM))
    info=json.loads((src/'build.json').read_bytes())
    cred=target/'keys'
    base.credentials(cred)
    for member,name in MEMBERS.items():
        ram[member]=((cred/name).read_bytes(),*ram[member][1:])
    for role,uid in [('observe',65533),('cancel',65532)]:
        base.credentials(cred/role)
        for name in ('client.crt','server.crt','server.key'):
            ram['identity/'+role+'-'+name]=((cred/role/name).read_bytes(),stat.S_IFREG|0o400,uid,0,0)
    for name in ('init','transport'):
        ram[name]=((target/name).read_bytes(),*ram[name][1:])
        info['components'][name]=old.digest(target/name)
    if not virtual:
        shutil.copyfile(src/'pc_service_power.ko',target/'pc_service_power.ko')
    data=codec().archive(ram)
    require(unpack(data)==ram,'cpio round trip')
    (target/'init.cpio.gz').write_bytes(data)
    info.update(initramfs=sha256(data).hexdigest(),observation='observer-1')
    (target/'build.json').write_text(json.dumps(info,indent=2)+'\n')
    print('built',target.name,info['initramfs'])


if __name__=='__main__':
    os.umask(0o077)
    path=Path(sys.argv[1]).resolve()
    require(path.name in ('board','vm'),'bad target')
    build(path,path.name=='vm')
