"""Offline SMP session board. Produces an initramfs, no AP, grant, registration or device IO."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[2]
OUT = SRC.parents[1] / 'private/outputs'
HAND = HERE.parent / 'handset'
R4 = OUT / 's22plus-oled-off-h0-20261207/r4'
WDT = OUT / 's22plus-wdt-h0-20261208/w12-usb-first'
LIFE = OUT / 's22plus-wdt-lifecycle-h0-20261213'
ROOT = SRC / 'mainline/s22plus_root_handoff_h0'
KERNEL = WDT / 'kernel/arch/arm64/boot/Image'
DTB = OUT / 's22plus-smp-v1-20261203/candidate/loader/source/blob/dtb'
DISK = OUT / 's22plus-pair-service-h0-20261206/board-vm-t__bvnf6/working.ext4'
VIRT = OUT / 's22plus-mainline-debian-root-5a-h0-20261201-1/virtio/virtio_blk.ko'
BASE = R4 / 'board-pfh69qcs'
if not __debug__:
    raise RuntimeError('checks required')


def sha(b):
    return hashlib.sha256(b).hexdigest()


def checked(p, digest):
    b = p.read_bytes()
    if sha(b) != digest:
        raise ValueError(p)
    return b


def replace(s, a, b):
    if s.count(a) != 1:
        raise ValueError(a)
    return s.replace(a, b)


def section(s, a, b):
    i = s.index(a)
    return s[i:s.index(b, i)]


def credentials(dest):
    dest.mkdir(mode=0o700)
    for label in ('client', 'server'):
        key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'Session H0 '+label)])
        now = datetime.datetime.now(datetime.timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
                .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(days=1))
                .not_valid_after(now+datetime.timedelta(days=30)).sign(key, hashes.SHA256()))
        (dest/(label+'.crt')).write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        (dest/(label+'.key')).write_bytes(key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    for name in ('binding', 'wifi.key'):
        (dest/name).write_bytes(secrets.token_bytes(32))


PANEL_MODULE = 'g0q_dsi0_panel_off.ko'
PANEL_SHA = 'b1bcb1e661f50f6fa0842539442992a26eda282de558a800e9abb3cf669181a6'


IDLE_BASE = OUT/'s22plus-idle-comparison-h0-20261214'
IDLE_KERNEL = IDLE_BASE/'kernel/arch/arm64/boot/Image'
IDLE_SHA = 'c623b267d76594f593f8ab4a5fb8888dc47526a3ddcb3bbb1da595e39cded5e9'
METER = {'pc_service_power.ko':'0674d450c0486f888ea92186d9e233909a7c14ecdccc13f177ee8b60767217a1',
         'qcom-vadc-common.ko':'fce95fe9a3dc8b119d12801fceb8bc419d7f438e9f7501d36ee0867fdcb762c2',
         'qcom-spmi-adc5.ko':'f4b8213e45097d533d689a505552df8a0e23143bccff54e05e5b5e4ca88c0d88'}


PERF_KERNEL = OUT/'s22plus-performance-h0-20261214/kernel/arch/arm64/boot/Image'
PERF_SHA = '3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c'
PROFILES = ('current','clocks','domains')


def session_kernel(manifest):
    if 'performance' in manifest:
        if (manifest['performance'] not in PROFILES or manifest.get('idle_mode')!='deep' or
                manifest['kernel']!=PERF_SHA):
            raise ValueError('performance carrier differs')
        return PERF_KERNEL
    if 'idle_mode' in manifest:
        if manifest['idle_mode'] not in ('wfi','deep') or manifest['kernel']!=IDLE_SHA:
            raise ValueError('idle kernel identity')
        return IDLE_KERNEL
    return KERNEL


def performance_owner(s, profile):
    packet=(HERE/'perf_packet.inc').read_text()
    devices=(HERE/'perf_owner.inc').read_text()
    split=devices.index('static int perf_snapshot')
    s='#define PERF_MODE '+str(PROFILES.index(profile))+'\n'+s
    s=replace(s,'static int idle_service;', packet+devices[:split]+'static int idle_service;')
    s=replace(s,'static int idle_publish(int ctl)',devices[split:]+'\nstatic int idle_publish(int ctl)')
    s=replace(s,'recv(c,&tag,1,MSG_TRUNC)!=1','recv(c,&tag,1,MSG_PEEK)!=1')
    s=replace(s,"    if(peer.pid==1 && tag=='B'){",'''    if(tag=='P' && peer.pid>1 && peer.pid==perf_observer && !perf_seen){
        struct perf_packet incoming={0};
        if(recv(c,&incoming,sizeof incoming,MSG_TRUNC)!=sizeof incoming || incoming.tag!='P'){
            close(c);return -1;
        }
        perf=incoming;perf_seen=1;tag='?';
    }else if(recv(c,&tag,1,MSG_TRUNC)!=1){close(c);return -1;}
    if(peer.pid==1 && tag=='B'){''')
    s=replace(s,'        idle_service=1;', '        perf_observer=peer.pid;idle_service=1;')
    s=replace(s,'        if(!step && (now_ms()>=FIRST_LIMIT || send(ready_fd,', '''        if(step && experiment.first==step && !experiment.error && perf_apply(ctl,t))break;
        if(perf_status==2 && experiment.count==2){
            perf_status=perf_snapshot(2,PERF_MODE)?4:3;
        }
        if(!step && (now_ms()>=FIRST_LIMIT || send(ready_fd,''')
    finish=r'    APPEND("\n");'
    s=replace(s,finish,'''    APPEND(" P1 %d %d %d",PERF_MODE,perf_status,perf_seen);
    for(int j=0;j<3;j++){
        const struct perf_masks *m=&perf_snap[j];
        APPEND(" %u %u %u %u %u %u %u",m->mode,m->cs,m->co,m->ca,m->ds,m->don,m->da);
    }
    for(int j=0;j<5;j++){
        const struct perf_row *v=&perf.rows[j];
        APPEND(" %"PRIu64" %"PRIu64" %"PRIu64" %"PRIu64" %"PRIu64" %"PRIu64" %d",
               v->at_ms,v->little_ns,v->big_ns,v->copy_ns,v->read_ns,v->digest,v->io_error);
    }
'''+finish)
    return s


CPU_TESTS = ('auto', 'burst', 'soak', 'little', 'paced', 'service48', 'service52', 'little52', 'lan180', 'lan360', 'lan610')

# The sustained service uses the exact PC_TEN readback-only timer, meter and
# read-only admission. No new initial admission or writable window.
TEN = OUT/'s22plus-pc-ten-h0-20261207'
LONG = {'lan180':180, 'lan360':360, 'lan610':610}
TEN_UFS = 'da8a41d093dd77d085f437ba5b33add788d18fb3f272b0ec6f9b510c437964ec'
TEN_METER = {**METER,'pc_service_power.ko':'5c560d560d77d37bd539803a361d23b0707e485cd537033d52241751526061f8'}


def sustained(s, cpu, vm, owner):
    seconds = LONG[cpu]
    packet=(HERE/'perf_packet.inc').read_text()
    common=(HERE/'cpu_packet.inc').read_text()
    common=(HERE/'sustain_packet.inc').read_text()+common[common.index('static const unsigned domains'):]
    s=replace(s,packet,common+replace(packet,'    struct perf_row rows[5];','    struct cpu_trace trace;'))
    s=f'#define CPU_CASE {CPU_TESTS.index(cpu)}U\n#define SUSTAIN_SECONDS {seconds}U\n'+s
    if owner:
        s=replace(s,'#define RUN_LIMIT 240000U','#define RUN_LIMIT 760000U')
        s=replace(s,'#define MAX_STEPS 50','#define MAX_STEPS 154')
        s=replace(s,'static int request(int *release)', 'static int cpu_command(char);\nstatic int request(int *release)')
        s=replace(s,"    if(peer.pid==1 && tag=='B'){","""    if(peer.pid>1 && peer.pid==perf_observer && !perf_seen && tag=='H'){
        int ok=cpu_command(tag);
        int sent=send(c,ok?"Y":"N",1,MSG_NOSIGNAL)==1;
        close(c);return sent?0:-1;
    }
    if(peer.pid==1 && tag=='B'){""")
        s=replace(s,'#define IDLE_SAMPLE_GAP 12','#define IDLE_SAMPLE_GAP 12\nstatic unsigned readings;')
        assert s.count('experiment.count+1')==2
        s=s.replace('experiment.count+1','readings+1')
        s=replace(s,'static int idle_publish(int ctl)',(HERE/'sustain_owner.inc').read_text()+'\nstatic int idle_publish(int ctl)')
        s=replace(s,'idle_tick(step,t) ||','idle_tick(step,t) || long_power(step,t) ||')
        old=section(s,'    APPEND("I1 %d','    APPEND("\\n");')
        encoded=(HERE/'cpu_publish.inc').read_text()
        encoded=encoded[encoded.index('    const unsigned char *src='):]
        return replace(s,old,'''    perf.trace.meters=readings;
    perf.trace.meter_error=power_fault || experiment.error || !perf_seen || perf_status!=3;
    perf.trace.first=experiment.first;
    perf.trace.health_checks=health_checks;
    memcpy(perf.trace.battery,history,sizeof history);
    APPEND("I1 1 L1 ");
'''+encoded)

    if vm:s='#define BACKUP_VM\n'+s
    s=replace(s,section(s,'static void perf_sample(unsigned n)','static int notify_owner(const char *path'),'')
    actor=(HERE/'cpu_actor.inc').read_text().split('static void cpu_sample(int fast)')[0]
    actor=replace(actor,'static unsigned last_work[3];','')
    actor=replace(actor,'#define CPU_SECONDS (CPU_EXTENDED?52U:48U)','#define CPU_SECONDS SUSTAIN_SECONDS')
    actor=replace(actor,'TRACE.busy_ms[j]=47800;','TRACE.busy_ms[j]=SUSTAIN_SECONDS*1000-200;')
    # Start only after service, watchdog and battery. Preserve the independent
    # fault seal on any early CPU stop and never count it as a completed run.
    mark='static int service_window(pid_t pid)'
    s=replace(s,mark,actor+(HERE/'sustain_actor.inc').read_text()+'\n'+mark)
    loop=section(s,'    for(unsigned i=0;i<82;i++){','    uint64_t end=uptime_ms();')
    s=replace(s,loop,'    if(!cpu_window(pid,start))return 0;\n')
    s=replace(s,'if(start>=140000 || !notify_owner','if(start>=105000 || !notify_owner')
    s=replace(s,'end-start<82000 || end>=225000','(!TRACE.error && end-start<1000*(SUSTAIN_SECONDS+32)) || end>=749000')
    # Existing one-host restriction is unchanged. One non-secret volatile
    # file, restricted to one URL. The original document root is read-only.
    mark='    const char *dirs[]={"old","sys","dev","control","trial"};'
    s=replace(s,mark,'''    must(mkdir("/newroot/run/lan",0755),"LAN fixture");
    static unsigned char payload[1U<<20];
    memset(payload,0x5a,sizeof payload);
    read_exact_file("/proc/sys/kernel/random/boot_id",payload,37);
    store_file("/newroot/run/lan/sustain.bin",payload,sizeof payload,0444);
'''+mark)
    s=replace(s,'size=1m,mode=0755"),"RAM log"', 'size=16m,mode=0755"),"RAM log"')
    return replace(s,r'url.access-deny = (\"\") }\n",ip,APT_HOST_IP);',
                   r'url.access-deny = (\"\") }\n$HTTP[\"url\"] == \"/sustain.bin\" { server.document-root = \"/run/lan\" }\n",ip,APT_HOST_IP);')


def cpu_source(s, cpu, vm, owner):
    if cpu in LONG:return sustained(s,cpu,vm,owner)
    level=CPU_TESTS.index(cpu)
    s='#define CPU_CASE '+str(level)+'U\n'+s
    packet=(HERE/'perf_packet.inc').read_text()
    common=(HERE/'cpu_packet.inc').read_text()
    s=replace(s,packet,common+replace(packet,'    struct perf_row rows[5];',
                                      '    struct perf_row rows[5];\n    struct cpu_trace trace;'))
    if owner:
        s=replace(s,'static int request(int *release)', 'static int cpu_command(char tag);\nstatic int request(int *release)')
        s=replace(s,"    if(peer.pid==1 && tag=='B'){","""    if(peer.pid>1 && peer.pid==perf_observer && !perf_seen &&
       (tag=='G' || tag=='U' || tag=='H')){
        int ok=cpu_command(tag);
        int ret=send(c,ok?"Y":"N",1,MSG_NOSIGNAL)==1;
        close(c);return ret?0:-1;
    }
    if(peer.pid==1 && tag=='B'){""")
        s=replace(s,'static int idle_publish(int ctl)',(HERE/'cpu_owner.inc').read_text()+'\nstatic int idle_publish(int ctl)')
        s=replace(s,'            if(now-t>=5000)break;', '''            if(cpu_expiry(now))goto cleanup;
            if(now-t>=5000)break;''')
        s=replace(s,'int n=poll(pollers,2,(int)(5000-(now-t)));', '''int wait=(int)(5000-(now-t));
            if(cpu_pending && cpu_deadline-now<(uint64_t)wait)wait=(int)(cpu_deadline-now);
            int n=poll(pollers,2,wait);''')
        if cpu=='burst':
            # Never enter continued() with a performance request pending. The
            # local receiver also shares the 1.5 s deadline, including a peer
            # that connects without sending its command.
            s=replace(s,'static int cpu_command(char tag);',
                      'static int cpu_budget(void);\nstatic int cpu_command(char tag);')
            s=replace(s,'poll(&p,1,1000)!=1 || recv(c,&tag,1,MSG_PEEK)',
                      'poll(&p,1,cpu_budget())!=1 || recv(c,&tag,1,MSG_PEEK)')
            s=replace(s,'static int cpu_expiry(uint64_t now)', '''static int cpu_budget(void)
{
    uint64_t t=now_ms();
    if(!cpu_pending)return 1000;
    if(t>=cpu_deadline)return 0;
    return cpu_deadline-t<1000?(int)(cpu_deadline-t):1000;
}

static int cpu_expiry(uint64_t now)''')
            s=replace(s,'''            if(now-t>=5000)break;
            struct pollfd pollers[2]={{release_socket,POLLIN,0},{ctl,POLLIN,0}};
            int wait=(int)(5000-(now-t));
            if(cpu_pending && cpu_deadline-now<(uint64_t)wait)wait=(int)(cpu_deadline-now);''',
                      '''            if(!cpu_pending && now-t>=5000)break;
            struct pollfd pollers[2]={{release_socket,POLLIN,0},{ctl,POLLIN,0}};
            int wait=cpu_pending?(int)(cpu_deadline-now):(int)(5000-(now-t));''')
        s=replace(s,'    if(idle_restore()){','    int governor_error=cpu_restore();\n    if(idle_restore() || governor_error){')
        finish=r'    APPEND("\n");'
        return replace(s,finish,(HERE/'cpu_publish.inc').read_text()+finish)
    if vm:s='#define BACKUP_VM\n'+s
    s=replace(s,'static void perf_sample(unsigned n)','static void cpu_post(unsigned n,unsigned j);\nstatic void perf_sample(unsigned n)')
    s=replace(s,'    p->big_ns=perf_cpu(7,&d7);','''    cpu_post(n,0);
    uint64_t d4=0;
    perf.trace.after[n].mid_ns=perf_cpu(4,&d4);
    cpu_post(n,1);
    p->big_ns=perf_cpu(7,&d7);
    cpu_post(n,2);''')
    s=replace(s,'if(d0==d7)p->digest=d7;', 'if(d0==d7 && d4==d7)p->digest=d7;')
    start='static int service_window(pid_t pid)'
    s=replace(s,start,(HERE/'cpu_actor.inc').read_text()+'\n'+start)
    if cpu in ('service48','service52','little52'):
        s=replace(s,'/* CPU_HTTP_CLIENT */',(HERE/'cpu_http.inc').read_text())
        s=replace(s,'    unsigned char complete=service_window(pid);',
                  '    hexdigest(s.peer.token,http_body);\n    unsigned char complete=service_window(pid);')
        s=replace(s,'    const char *dirs[]={"old","sys","dev","control","trial"};',
                  '    must(mkdir("/newroot/run/bench",0700),"private HTTP");\n'
                  '    const char *dirs[]={"old","sys","dev","control","trial"};')
        # Preserve the original address and remote IP rule. Only the named
        # Unix listener inside the root-only directory serves the local probe.
        s=replace(s,r'url.access-deny = (\"\") }\n",ip,APT_HOST_IP);',
                  r'url.access-deny = (\"\") }\n$SERVER[\"socket\"] == \"/run/bench/http.sock\" { url.access-deny = () }\n",ip,APT_HOST_IP);')
    if cpu in ('paced','service48','service52'):
        s=replace(s,'worker_mask=CPU_CASE==2?255:15;', 'worker_mask=255;')
        s=replace(s,'        if(now>=until){atomic_store(&halted,1);break;}',
                  '        if(now>=until){atomic_store(&halted,1);break;}\n'+(HERE/'cpu_paced.inc').read_text())
        s=replace(s,'TRACE.busy_ms[j]=47800;', 'TRACE.busy_ms[j]=j<4?47800:j<7?18700:14600;')
    if cpu in ('service52','little52'):
        s=replace(s,'47800;', '51800;') if cpu=='little52' else replace(s,'47800:j<7?18700:14600;', '51800:j<7?20200:15800;')
    loop=section(s,'    for(unsigned i=0;i<82;i++){','    uint64_t end=uptime_ms();')
    return replace(s,loop,'    if(!cpu_window(pid,start))return 0;\n')


def owner(x, vm, panel_window=None, idle_mode=None, performance=None, cpu=None):
    w = checked(HAND/'w12_init.c', '1cd588566aa51f0359df3d937ea997ce54e16aee8d4d57da0358adca8ed351df').decode()
    if cpu in LONG and not vm:
        # Reuse only the W3 diagnostic sections before the existing TLS
        # experiment. No W3 stall, reset command or watchdog logic enters
        # the session. Exactly the same mx_tick, write and permit.
        obs=checked(HAND/'w3_init.c','ce81909c55e8b4bfd5105cf19300967d3b228c6cae99ff864257c62e2482399e').decode()
        for start,end in (('static int accept_peer(', '#ifndef BACKUP_VM\n#include "station.inc"'),
                          ('static int acquire_route(', '/* W12DIAG1'),
                          ('    mx_begin();if(usb())return 11;', '    if(c<0 || socketpair(')):
            new_start = '    mx_begin();\n    usb_note(4,0);' if start.startswith('    mx_begin') else start
            w=replace(w,section(w,start,end),section(obs,new_start,end))
    helpers = section(w, 'static int parameter(', 'static int exercise(')
    # Same registration, device identity and fresh active/disabled checks as W12.
    s = w[:w.index('static void timer_owner(')] + '#include <sys/sysinfo.h>\n'
    if cpu in LONG and not vm:
        s += 'static void usb_tick(void);\n'
    s += section(w, 'static int accept_peer(', '#ifndef BACKUP_VM\n#include "station.inc"')
    s += section(w, 'static int acquire_route(', 'struct observation {')
    s += replace((HERE/'session.inc').read_text(), '/* W12_HELPERS */', helpers)
    s += replace(section(w, 'static int w12_session(', 'int main(void)'), '    board_station();', '')
    if cpu in LONG:
        # Absolute floor before even the first request. Keep the full
        # acceptance, chip observation and deadline logic after it.
        s = replace(s, '    if(!acquire_route())', '''    const struct timespec earliest={32,0};
    if(clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&earliest,NULL))return 10;
    uint64_t arrived=now_ms();
    if(arrived<32000 || arrived>=105000)return 10;
    if(!acquire_route())''')
    s += (HERE/'child.inc').read_text()
    if vm:
        s = '#define BACKUP_VM\n'+replace(s, 'if(ncm_fixture())return 11;', 'if(network("usb0"))return 11;')
    if panel_window:
        s = replace(s, 'static int exercise(int ctl)', (HERE/'panel.inc').read_text()+'\nstatic int exercise(int ctl)')
        s = replace(s, '        previous=t;', """        previous=t;
        if(!step && (now_ms()>=FIRST_LIMIT || !in_window(t,now_ms()) || panel_once(ctl) ||
                     !in_window(t,now_ms())))break;""")
    if idle_mode:
        (x/'pc_power_calibration.h').write_bytes(checked(R4/'pc_power_calibration.h',
            '4596230590d7827d39938643f89e4a9f13212870af9874a2e357dc1ce20f35e8'))
        s = '#define IDLE_DEEP '+str(int(idle_mode=='deep'))+'\n'+s
        s = replace(s,'static int request(int *release)', 'static int idle_service;\nstatic int request(int *release)')
        s = replace(s, "    int ok=tag=='?'", """    if(tag=='I' && peer.pid>1 && !idle_service){
        idle_service=1;
        tag='?';
    }
    int ok=tag=='?'""")
        s = replace(s,'static int exercise(int ctl)',(HERE/'idle.inc').read_text()+'\nstatic int exercise(int ctl)')
        s = replace(s,'        if(!step && (now_ms()>=FIRST_LIMIT || send(ready_fd,',
                    """        if(!step)experiment.power_setup=meter_load();
        if(!in_window(t,now_ms()) || idle_tick(step,t) || !in_window(t,now_ms()))break;
        if(!step && (now_ms()>=FIRST_LIMIT || send(ready_fd,""")
        s = replace(s,'    int magic=write(f,', """    if(idle_restore()){
        /* No further pings, DONE, explicit close or implicit release ping.
         * Keep the fd open for the already-armed watchdog and RAM guardian. */
        shutdown(ctl,SHUT_RDWR);
        for(;;)pause();
    }
    int magic=write(f,""")
        s = replace(s,'    struct pollfd ack={ctl,','    if(idle_publish(ctl))return 6;\n    struct pollfd ack={ctl,')
    if performance:s=performance_owner(s,performance)
    if cpu:s=cpu_source(s,cpu,vm,True)
    (x/'owner.c').write_text(s)
    for name in ('board.inc', 'phase_peer.h'):
        shutil.copyfile(HAND/name, x/name)
    (x/'peer_constants.h').write_text('#define APT_CONTROL_PORT 48479\n#define APT_NET_IF "wlan0"\n'
                                        '#define APT_HOST_IP "'+('192.168.73.1' if vm else '192.168.0.8')+
                                        '"\nstatic unsigned char apt_key[32];\n')
    go = checked(HAND/'w12_transport.go', '5096370611e3d2983b54bd6766a0ade1474202ac4445901ef118b590f348efd3').decode()
    go = (go[:go.index('// Relay bounded')] + section(go, 'func run()', '    for i:=byte(0);i<14;') +
          (HERE/'relay.inc').read_text() + go[go.index('func main()'):])
    if panel_window:
        ack = '        if err=send(ctl,request[:]);err!=nil{return err}'
        go = replace(go, ack, ack+'\n'+(HERE/'panel_relay.inc').read_text())
    if idle_mode:
        done='            if err=send(sc,[]byte("W12DONE1"),ctx[:]);err!=nil{return err}'
        go=replace(go,done,(HERE/'idle_relay.inc').read_text()+done)
    if performance:
        mark='        if request[0]==255 && step>0 {'
        go=replace(go,mark,'''        if request[0]==254 && step>1 {
            if err=send(sc,[]byte("W12PERF1"),ctx[:]);err!=nil{return err}
            if _,err=io.ReadFull(ctl,request[:]);err!=nil{return err}
            if err=sc.SetDeadline(time.Now().Add(6*time.Second));err!=nil{return err}
        }
'''+mark)
    if cpu in LONG:go=replace(go,'step<50','step<154')
    (x/'transport.go').write_text(go)
    subprocess.run(['gofmt', '-w', x/'transport.go'], check=True)
    subprocess.run(['go', 'build', '-buildvcs=false', '-trimpath', '-ldflags=-s -w -buildid=',
                    '-o', x/'transport', x/'transport.go'], check=True,
                   env=dict(os.environ, GOOS='linux', GOARCH='arm64', CGO_ENABLED='0', GOPROXY='off'))


def service(x, vm, panel_window=None, performance=None, cpu=None):
    y = x/'debian'
    y.mkdir()
    hdr = checked(BASE/'peer_constants.h', 'c9d867dd5e9d2942a6be53843380581069454e26be7c45c14904e0a7bfc07df8').decode()
    # Retire the donor's old control channel. SESSION has fresh credentials.
    hdr = re.sub(r'apt_key\[\] = \{[^}]+\}', 'apt_key[32] = {0}', hdr)
    assert 'apt_key[32] = {0}' in hdr
    if vm:
        with DISK.open('rb') as f:
            page = f.read(4096)
        hdr = hdr.replace('192.168.0.8','192.168.73.1')
        hdr = re.sub(r'service_block\[\] = \{[^}]+\}',
                     'service_block[] = {'+','.join(map(str,hashlib.sha256(page).digest()))+'}', hdr)
    (y/'peer_constants.h').write_text(hdr)
    (y/'phase_peer.h').write_bytes(checked(BASE/'phase_peer.h','eb4575a9418ed998b19137830c9e78a4e8355b05dd6a4c9db163af563ef285fd'))
    s = checked(R4/'core-local.inc','a6fc0333467335f686aff2e462bcd0d6bee9420cb723014b3c04d42af9c0355e').decode().split('#include <sched.h>\n#include <linux/fs.h>')[0]
    s = s[:s.index('static int worker_process;')] + '''
static _Noreturn void fail(const char *why){
    dprintf(2,"BASE_STOP %s %d\\n",why,errno);
    if(getpid()!=1)_exit(125);
    for(;;){while(waitpid(-1,NULL,WNOHANG)>0){} sleep(1);}
}
'''+s[s.index('static void must('):]
    m = checked(R4/'main-power.inc','dec392bfd2f21dbb92bc213d5e388e933c3df9d38dfc7bef7bb4798e3570cce0').decode()
    s += checked(R4/'board-station.c.inc','9ff4cda7a6ddaae32cc845233a9523f7b3bdb5f9ee3dbfaadae125b400ae136e').decode()
    s += section(m, 'struct read_boot {', 'static void observe_service(')
    s += (HERE/'service.inc').read_text()
    s += section(m, 'static void observe_service(', '    hello(&s.peer);')
    s += '    store_file("/run/observed-state",&s,sizeof(s),0400);\n    unsigned char complete=service_window(pid);\n    store_file("/run/service-window",&complete,1,0400);\n'
    s += section(m, '    child("/etc/init.d/ssh"', '    (void)released(')
    s = replace(s,'    must(chdir("/run"),"RAM release");',
                '    unsigned char complete=0; read_exact_file("/run/service-window",&complete,1);\n    must(chdir("/run"),"RAM release");')
    s += '    sealed_release(complete==1);\n}\n'
    s += m[m.index('static void fixture_state('):]
    s = replace(s, '    stage_panel_off();','')
    s = replace(s, '    s.power_setup=power_load();','')
    s = replace(s, ' /run/trial/power /run/trial/display-off','')
    s = replace(s, '    board_station();','    board_station();\n    await_watchdog();')
    # Keep the 60-second admission floor, with a live guard check on
    # each side. The retained storage path enforces its own floor too.
    s = replace(s,'    int disk=-1;','''
    while(uptime_ms()<60000){
        require_owner();
        usleep(500000);
    }
    require_owner();
    int disk=-1;''')
    s = replace(s, '    mount_media(disk,0);','    require_owner();\n    mount_media(disk,0);')
    s = replace(s, '    start_service_boot(&s);','    require_owner();\n    start_service_boot(&s);')
    if vm:
        adapter = checked(R4/'board-vm-adapter.inc','1e24c12b60b4629ab9541a57e07e05f8aa9c6f303766fa45f88fe9d82a1b37cc').decode()
        s = replace(s, 'static void board_start(void)',adapter+'\nstatic void board_start(void)')
        s = replace(s, '    board_station();','    model_early_net();')
        s = replace(s,'open("/dev/console",O_RDWR','open("/dev/ttyAMA0",O_RDWR')
        s = replace(s,'{"console",5,1,0600}','{"console",204,64,0600}')
        s = replace(s,'if(strcmp(argv[0],"apt-return-actor"))execl',
                    'int con=open("/dev/console",O_RDWR);if(con>=0){dup2(con,2);if(con>2)close(con);}'
                    'if(strcmp(argv[0],"apt-return-actor"))execl')
    if panel_window:
        s = replace(s, 'for(unsigned i=0;i<30;i++)', f'for(unsigned i=0;i<{panel_window};i++)')
        s = replace(s, 'end-start<30000', f'end-start<{panel_window * 1000}')
    if panel_window==82:
        s = replace(s,'static int supervising(const char *path)','static int notify_owner(const char *path,char tag)')
        s = replace(s,'send(c,"?",1,MSG_NOSIGNAL)','send(c,&tag,1,MSG_NOSIGNAL)')
        s = replace(s,'static void require_owner(void)',"""static int supervising(const char *path)
{
    return notify_owner(path,'?');
}
static void require_owner(void)""")
        s = replace(s,'if(start>=190000 || !supervising("/run/control/session-release"))',
                    """if(start>=140000 || !notify_owner("/run/control/session-release",'I'))""")
    if performance:
        s=replace(s,'static int notify_owner(const char *path', (HERE/'perf_packet.inc').read_text()+
                  (HERE/'perf_actor.inc').read_text()+'\nstatic int notify_owner(const char *path')
        s=replace(s,'send(c,&tag,1,MSG_NOSIGNAL)==1', '''(tag=='P'?send(c,&perf,sizeof perf,MSG_NOSIGNAL)==sizeof perf:send(c,&tag,1,MSG_NOSIGNAL)==1)''')
        s=replace(s,'        if(active_lighttpd()!=pid', '''        if(i>=11 && i<=51 && (i-11)%10==0){
            perf_sample((i-11)/10);
            if(i==51){
                perf.tag='P';
                if(!notify_owner("/run/control/session-release",'P'))return 0;
            }
        }
        if(active_lighttpd()!=pid''')
    if cpu:s=cpu_source(s,cpu,vm,False)
    (y/'service.c').write_text(s)
    objs = []
    if not vm:
        if cpu in LONG:
            checked(TEN/'io/io.o','6e4e7a78582cc07ea26245a25d75bd09098ba6fba82fb0845cf16431ee80c2f8')
        else:checked(R4/'io/io.o','ae6da9fdc77509a45ac7cc872930c23a67e536ee25e7d139509a5c8c4c7e9b14')
        objs.append((TEN if cpu in LONG else R4)/'io/io.o')
    subprocess.run(['aarch64-linux-gnu-gcc','-std=gnu11','-O2','-static','-s','-ffunction-sections',
                    '-fdata-sections','-Wl,--gc-sections','-Wall','-Werror','-Wno-unused-function',
                    '-Wno-misleading-indentation','-I',ROOT/'resident','-I',SRC/'native-init',
                    y/'service.c',x/'owner.c',*objs,'-o',x/'init'],check=True)


def build(x, vm, panel_window=None, idle_mode=None, performance=None, panel_power=None, cpu=None):
    if cpu is not None and (cpu not in CPU_TESTS or performance!='current' or panel_power is not None):
        raise ValueError('CPU comparison uses the unchanged deep service with retained r4')
    from mainline.s22plus_wdt_h0.watchdog_owner import PANEL_POWER
    from panel_power import fixture
    if panel_power is not None and (panel_power not in PANEL_POWER or performance != 'current'):
        raise ValueError('display release requires the unchanged benchmark profile')
    if performance is not None and (performance not in PROFILES or idle_mode!='deep'):
        raise ValueError('performance requires the deep-idle service')
    if idle_mode is not None:
        if idle_mode not in ('wfi','deep') or panel_window is not None:
            raise ValueError('use the fixed idle service window')
        panel_window=82
    elif panel_window not in (None,30,45):
        raise ValueError('unknown panel service interval')
    os.umask(0o077)
    x.mkdir(parents=True)
    cred = x/'keys'
    credentials(cred)
    owner(x, vm, panel_window, idle_mode, performance,cpu)
    service(x, vm, panel_window, performance,cpu)
    for item in ('init','transport'):
        assert 'ARM aarch64' in subprocess.check_output(['file',x/item],text=True)
    checked(R4/'cpio_model.py','f8a902f9d0883a29dd56bf156bb8a3e1e20c16e6ee4e4c30bd2e85e3fc0cbb1a')
    sys.path.insert(0,str(R4))
    import cpio_model as cp
    rows = cp.unpack(checked(BASE/'apt-board.cpio.gz','1a9bb428143393e877b64f6f08a512833b742df579ebca218f94b30f0ed68af9'))
    rows = {k:v for k,v in rows.items() if (not k.startswith('pc-power') or (idle_mode and not vm)) and
            (not vm or (not k.startswith('network/') and k!='g0q_ml030.ko') or k=='network/busybox')}
    for n in ('identity','config'):
        rows[n]=(b'',stat.S_IFDIR|0o755,0,0,0)

    def add(n, data, mode=0o400, uid=0):
        rows[n]=(data,stat.S_IFREG|mode,uid,0,0)

    add('init',(x/'init').read_bytes(),0o500)
    add('transport',(x/'transport').read_bytes(),0o555)
    add('wifi.key',(cred/'wifi.key').read_bytes())
    for n in ['server.crt','server.key','client.crt','binding']:
        add('identity/'+n,(cred/n).read_bytes(),0o400,65534)
    if vm:
        add('disk.ko',checked(VIRT,'d6f030d0f5dcf19a094a3fd39dbe29996267b985c2e2f296fed5a803a1101838'))
        add('station-fixture',(HERE/'station.sh').read_bytes(),0o555)
        add('reg.ko',checked(LIFE/'vm/fixture/g0q_wdt_lifecycle.ko','93780e3b79058babbddef3f9d1d84f5030c0e5b9b57be220862bf18423f70e71'))
        add('driver.ko',checked(WDT/'modules/gunyah_wdt.ko','b98011c53c3628c2486c7b78c8479fb49f04ce2a053b360d600a5fb48db34fb9'))
    else:
        add('reg.ko',checked(LIFE/'mod/g0q_wdt_lifecycle.ko','a70a96a4a3bbca77b18c0fb3b46f14252bc80e05ceeba3b3e962139d87025295'))
        add('driver.ko',checked(WDT/'hw-module/gunyah_wdt.ko','3dde355986e45b799119c46e099d41d5bda0547d82edc91db0ed83921c87c24a'))
        assert sha(rows['g0q_ml030.ko'][0])=='43cd65448c6f203bb9c8543d8c4d27c4ca7f5ad9b5740be404ddde89285bed4c'
    assert 'stall.ko' not in rows and 'identity/client.key' not in rows
    if panel_window:
        if vm:
            cases = json.loads(checked(R4/'kernel-result.json',
                '27531551aa38307511f5f474ba88773f1389826eb2dfe145ce7dfc63a7305ee5'))
            add('model-panel-result',fixture(cases['raw_lines']['live-drain'].encode(),panel_power))
        elif panel_power:
            module = OUT/'s22plus-panel-power-h0-20261214'/panel_power/PANEL_MODULE
            add(PANEL_MODULE,checked(module,PANEL_POWER[panel_power]))
        else:
            add(PANEL_MODULE,checked(R4/'module'/PANEL_MODULE,PANEL_SHA))
    if cpu in LONG:
        panel_window=LONG[cpu]+32
        if not vm:
            lease='network/lease'
            raw,mode,uid,gid,dev=rows[lease]
            assert sha(raw)=='44d68f2a0c82a9f7be2aad3e0d4e2caf8b8750c3113e1cbb904e83cb9840267e'
            rows[lease]=(checked(HERE/'sustain-dhcp.sh','901dd3ec46af185b2b25fe56e1f00fcd96a303b45dfd2b8814597e6054648301'),mode,uid,gid,dev)
            add('g0q_ml030.ko',checked(TEN/'storage/g0q_ml030.ko',TEN_UFS))
            add('pc-power/pc_service_power.ko',checked(TEN/'modules/pc_service_power.ko',TEN_METER['pc_service_power.ko']))
    image = cp.archive(rows)
    (x/'init.cpio.gz').write_bytes(image)
    kernel=PERF_KERNEL if performance else IDLE_KERNEL if idle_mode else KERNEL
    checked(kernel,PERF_SHA if performance else IDLE_SHA if idle_mode else '6f6cc159aed5765ab1c267a9e084568d3382539ecd180467bc1c83ecfcabfacc')
    checked(DTB,'2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19')
    manifest = dict(target='SM-S906N/g0q/FYG8', vm=vm, device_actions=0, sealed=False,
                    kernel=sha(kernel.read_bytes()),board_dtb=sha(DTB.read_bytes()),initramfs=sha(image),
                    components={n:sha(rows[n][0]) for n in ('init','transport','reg.ko','driver.ko','g0q_ml030.ko') if n in rows})
    if panel_window:
        manifest['panel_window']=panel_window
        if not vm:
            manifest['components'][PANEL_MODULE]=sha(rows[PANEL_MODULE][0])
    if panel_power:manifest['panel_power']=panel_power
    if idle_mode:
        manifest['idle_mode']=idle_mode
        if not vm:
            for name,digest in (TEN_METER if cpu in LONG else METER).items():
                assert sha(rows['pc-power/'+name][0])==digest
                manifest['components']['pc-power/'+name]=digest
    if cpu:manifest['cpu']=cpu
    if performance:manifest['performance']=performance
    (x/'build.json').write_text(json.dumps(manifest,indent=2)+'\n')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    parser.add_argument('--panel-window',type=int,choices=(30,45))
    parser.add_argument('--idle-mode',choices=('wfi','deep'))
    parser.add_argument('--performance',choices=PROFILES)
    parser.add_argument('--panel-power',choices=('hold','icc','mmcx'))
    parser.add_argument('--cpu',choices=CPU_TESTS)
    args=parser.parse_args()
    for variant in ('board','vm'):
        build(args.directory.resolve()/variant,variant=='vm',args.panel_window,args.idle_mode,args.performance,args.panel_power,args.cpu)
