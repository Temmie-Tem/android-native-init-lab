"""Render the ten-minute variant from the retained SMP and M2 guest components."""
from pathlib import Path
import ipaddress
import json
import subprocess
import sys

HERE=Path(__file__).resolve().parent
M2=HERE.parent/'s22plus_service_reconnect_h0'
sys.path.insert(0,str(M2))
import m2_build as base

SOURCES=tuple(HERE/name for name in ('build.py','build_dhcp.py','udhcpc-renew.patch','station_watch.h','mlme_watch.h','long_proto.h','long_owner.h','long_station.h','thermal.h','long_result.h'))
DHCP_SHA256='6c1613db45780f0a553d954755385bf581489bdd676465a515162d156b75c80b'
rep=base.replace

def fixed_lan(peer,model):
    if model:
        return ipaddress.IPv4Interface(f'{peer}/24')
    delivery=base.OUTPUT/'s22plus-m2-corrected-20261204/delivery/candidate.json'
    import s22plus_mainline_m2_v1 as m2
    base.require(base.digest(delivery)==m2.DELIVERY_SHA,'reviewed M2 lab plan changed')
    wlan=ipaddress.IPv4Interface(json.loads(delivery.read_bytes())['lan_plan']['host'])
    base.require(str(wlan.ip)==peer,'handset WLAN peer differs from retained plan')
    return wlan

def render_observer(smp):
    s=base.render_m2(smp)
    # Embed both headers: a quoted include inside download-return.h would otherwise
    # resolve to the shared production file ahead of a candidate include directory.
    recovery=(base.LINK/'recovery.h').read_text()
    for before,after in [('555000U','825000U'),('570000U','840000U'),('540000U','795000U')]:
        recovery=rep(recovery,before,after)
    download=rep((base.CANARY/'download-return.h').read_text(),'#include "recovery.h"',recovery)
    s=rep(s,'#include "download-return.h"',download)
    s=rep(s,'#define ML030_END_MS 540000U','#define ML030_END_MS 795000U')
    s=rep(s,'static int installed_modules(void)','static int lw_module_allowed(void);\nstatic int installed_modules(void)')
    s=rep(s,'if (now_ms()>=440000) return ETIMEDOUT;','if (!lw_module_allowed() || now_ms()>=145000) return ETIMEDOUT;')
    s=rep(s,'#include "m2_result.h"','#include "long_proto.h"\n#include "m2_result.h"\n#include "long_result.h"\nstatic int lw_module_allowed(void){return lw_fresh() && now_ms()<145000;}')
    return rep(s,'error=installed_m2_result(client,post_witness);','error=lw_result(client,post_witness);')

def render_warm_observer(smp):
    return '#define LW_CPU_45_50 1\n'+render_observer(smp)


def render_service():
    s=(M2/'service_supervisor.c').read_text()
    s=rep(s,'#include "m2_proto.h"','#include "long_proto.h"')
    s=rep(s,'static pid_t spawn(char *const argv[],', 'static int lw_expired(void);\nstatic pid_t spawn(char *const argv[],')
    s=rep(s,'    pid_t pid = fork();\n    if (pid) return pid;', '    if(lw_expired()){errno=ECANCELED;return -1;}\n    pid_t pid = fork();\n    if (pid) return pid;\n    if(lw_expired())_exit(125);')
    s=rep(s,'static int lw_expired(void);\nstatic pid_t spawn', 'static int lw_expired(void);\nstatic int lw_deadman=-1,lw_lease_fd=-1;\nstatic int station_pipe[2]={-1,-1};\nstatic pid_t spawn')
    s=rep(s,'#include "lan-peer.h"','#include "lan-peer.h"\n#include "wifi-prefix.h"')
    s=rep(s,'static int station_pipe[2] = {-1, -1};','')
    s=rep(s,'    close(station_pipe[0]); station_pipe[0] = -1;', '    /* Retain the stop-pipe read end for the sealed DHCP client. */')
    s=s.replace('    if (syscall(SYS_close_range, 3, ~0U, 0)) _exit(126);', '''    unsigned first_close=3;
    if (!strcmp(argv[0],"/run/net/udhcpc")) {
        int timer=fcntl(lw_deadman,F_DUPFD_CLOEXEC,6);
        int stop=fcntl(station_pipe[0],F_DUPFD_CLOEXEC,6);
        int lease=fcntl(lw_lease_fd,F_DUPFD_CLOEXEC,6);
        if(timer<0 || stop<0 || lease<0 || dup2(timer,3)<0 || dup2(stop,4)<0 || dup2(lease,5)<0)_exit(126);
        first_close=6;
    }
    if (syscall(SYS_close_range, first_close, ~0U, 0)) _exit(126);''',1)
    s=rep(s,'{BB, "udhcpc", "-f"', '{"/run/net/udhcpc", "-f"')
    a=s.index('    for (;;) {',s.index('static int run(char *const argv[]'))
    b=s.index('    close(pipefd[0]);',a)
    s=s[:a]+s[a:b].replace('if (now >= until) break;', 'if (lw_expired() || now >= until) break;').replace('(int)(until - now)', '(int)(until-now>40?40:until-now)').replace('if (rc <= 0) break;', 'if (rc<0)break; if (!rc)continue;').replace('if (rc<0)break; if (!rc)continue;', 'if (rc<0)break;\n        if (!rc)continue;')+s[b:]
    s=rep(s,'if (wait_until(pid, &status, until)) { stop_child(pid, &status, 200); return -ETIMEDOUT; }',
          'if(lw_expired() || wait_until(pid,&status,until)){stop_child(pid,&status,200);return -ETIMEDOUT;}')
    s=rep(s,'static int station_stopped(void)','static int lw_expired(void);\nstatic int station_stopped(void)')
    s=rep(s,'return station_pipe[0] < 0 || rc != 0;', 'return lw_expired() || station_pipe[0] < 0 || rc != 0;')
    s=rep(s,'static int wpa_open(struct station *s)','static int dhcp_line(struct station *,char *,size_t);\n#include "long_station.h"\nstatic int wpa_open(struct station *s)')
    s=rep(s,'        buf[n] = 0;\n        if (strstr(buf, "CTRL-EVENT-CONNECTED")', '''        buf[n] = 0;
        if (!shutting_down && lw_wpa_datagram(buf)) return stop_monitor(s,ENOLINK);
        if (strstr(buf, "CTRL-EVENT-CONNECTED")''')
    s=rep(s,'    return read_events(s, 0);', '''    int e=read_events(s,0);
    if (!e && s->association_limit) {
        int err=lw_station_events(s);
        if(err){LOG("continuity failure errno=%d at=%llu\\n",err,(unsigned long long)now_ms());e=stop_monitor(s,err);}
    }
    return e;''')
    s=rep(s,'if (s->used == sizeof(s->line)) s->used = 0;', 'if (s->used == sizeof(s->line)) return -1;')
    s=rep(s,'        if (n <= 0) return 0;\n        s->used', '''        if (n < 0 && errno==EINTR) continue;
        if (n < 0 && (errno==EAGAIN||errno==EWOULDBLOCK)) return 0;
        if (n<=0) return -1;
        s->used''')
    s=rep(s,'        if (!dhcp_line(s, line, sizeof(line)))', '''        int line_status=dhcp_line(s,line,sizeof(line));
        if(line_status<0){*err=EIO;return M2_LEASE_REJECTED;}
        if (!line_status)''')
    s=rep(s,'        struct in_addr have, have_mask;', '''        struct in_addr have, have_mask;
        if(lw_expired() || lw_station->bound){*err=ECANCELED;return M2_LEASE_REJECTED;}
        struct in_addr offered_ip,offered_mask,offered_gateway,lab_peer;
        if(inet_pton(AF_INET,ip,&offered_ip)!=1 || inet_pton(AF_INET,mask,&offered_mask)!=1 ||
           inet_pton(AF_INET,router,&offered_gateway)!=1 || inet_pton(AF_INET,G0Q_LAN_PEER,&lab_peer)!=1 ||
           ntohl(offered_mask.s_addr)!=LW_LAN_MASK ||
           ntohl(offered_ip.s_addr&offered_mask.s_addr)!=LW_LAN_NETWORK ||
           ntohl(offered_gateway.s_addr&offered_mask.s_addr)!=LW_LAN_NETWORK ||
           offered_ip.s_addr==lab_peer.s_addr){*err=EADDRNOTAVAIL;return M2_LEASE_REJECTED;}
        if(!lw_valid_lease()){*err=ESTALE;return M2_LEASE_REJECTED;}
        char *const check[]={"/run/net/check_lease",ip,mask,router,NULL};
        if(sh_ok(check,1000)){*err=EINVAL;return M2_LEASE_REJECTED;}
        char *const address[]={BB,"ifconfig","wlan0",ip,"netmask",mask,"up",NULL};
        if(sh_ok(address,1000)){*err=EADDRNOTAVAIL;return M2_LEASE_REJECTED;}''')
    s=rep(s,'        /* Direct connected route to the gateway', '''        if(lw_station_events(s) || lw_mlme.connects!=1){*err=EIO;return M2_STATION_FAILED;}
        lw_station->address=s->ip.s_addr;lw_station->mask=s->mask.s_addr;
        if(lw_station_note(WIFI_BOUND)){*err=EPROTO;return M2_LEASE_REJECTED;}
        /* Direct connected route to the gateway''')
    s=rep(s,'    if ((*err = sh_ok(up, 3000))) return M2_STATION_FAILED;', '''    struct in_addr peer;
    if(lw_expired() || inet_pton(AF_INET,G0Q_LAN_PEER,&peer)!=1 ||
       (*err=wifi_open_watch(lw_station,if_nametoindex("wlan0"),peer.s_addr,now_ms())))return M2_STATION_FAILED;
#ifndef M2_WIRED_FIXTURE
    if((*err=mlme_open()))return M2_OBSERVER_MISMATCH;
#endif
    if ((*err = sh_ok(up, 3000))) return M2_STATION_FAILED;''')
    s=rep(s,'    if ((*err = wpa_request(s, "ENABLE_NETWORK', '    if (lw_expired()){*err=ETIMEDOUT;return M2_STATION_FAILED;}\n    if ((*err = wpa_request(s, "ENABLE_NETWORK')
    s=rep(s,'    int e = start_dhcp(s, gen);','    if(lw_expired() || lw_lease_fd<0){*err=ETIMEDOUT;return M2_STATION_FAILED;}\n    int e = start_dhcp(s, gen);')
    s=rep(s,"        case 'G':\n            err = station_checkpoint", """        case LW_SEAL:
            r=make(LW_SEAL);
            r.v[0]=wpa_events(&s) || lw_station_note(WIFI_SEALED);
            msg_send(ctl,&r);
            break;
        case 'G':
            err = station_checkpoint""")
    # Keep the original scope and all normal cleanup, including namespaced procfs.
    s=rep(s,'static int owner_main(int obs,', '#include "long_owner.h"\nstatic int owner_main(int obs,')
    s=rep(s,'    struct m2_msg stopped = make(M2_STOPPED);','''    struct m2_msg timer=make(LW_FD);
    if(msg_send(obs,&timer) || (lw_deadman=lw_get_timer(obs))<0 || lw_expired())_exit(82);
    lw_lease_fd=timerfd_create(CLOCK_BOOTTIME,TFD_CLOEXEC|TFD_NONBLOCK);
    if(lw_lease_fd<0)_exit(82);
    lw_station=mmap(NULL,sizeof(*lw_station),PROT_READ|PROT_WRITE,MAP_SHARED|MAP_ANONYMOUS,-1,0);
    if(lw_station==MAP_FAILED)_exit(82);
    struct m2_msg stopped = make(M2_STOPPED);''')
    a=s.index('    uint32_t published;',s.index('static int owner_main('));s=s[:a]+s[a:].replace('    uint32_t published;','',1)
    a=s.index('    struct m2_msg p = make(M2_PHASE);',s.index('    struct m2_msg lease1 = r;'))
    b=s.index('stop:\n    /* Stop accepting',a)
    s=s[:a]+'''    if ((err=lw_run_slots(&o,lease1))) o.terminal=M2_OBSERVER_MISMATCH;
    goto stop;
out:
    o.terminal=status;
'''+s[b:]
    s=rep(s,'    uint32_t phase = M2_BASELINE_READY;', '')
    s=rep(s,'    msg_send(obs, &stopped);','    if(lw_send_journal(obs))return 89;\n    msg_send(obs, &stopped);')
    return rep(s,'struct probe_result pr;','struct probe_result pr={0};')

def payload(directory,*,peer,model,station_modules=None,case=None):
    files,modes,_=base.m2_payload(directory,peer=peer,model=model,station_modules=station_modules)
    lan=fixed_lan(peer,model)
    (directory/'wifi-prefix.h').write_text(f'#define LW_LAN_MASK {int(lan.network.netmask)}U\n#define LW_LAN_NETWORK {int(lan.network.network_address)}U\n')
    source=directory/'service-supervisor.c';source.write_text(render_service())
    exe=directory/'service-supervisor'
    cmd=['aarch64-linux-gnu-gcc','-std=gnu11','-O2','-static','-s','-Wall','-Wextra','-Werror',
         '-Wno-unused-function','-I',str(directory),'-I',str(M2),'-I',str(HERE)]
    if model:cmd.append('-DM2_WIRED_FIXTURE')
    subprocess.run(cmd+[str(source),'-o',str(exe)],check=True)
    info=subprocess.check_output(['file',exe],text=True)
    base.require('ARM aarch64' in info and 'statically linked' in info,'wrong ELF')
    files['network/service-supervisor']=exe.read_bytes()
    client=base.OUTPUT/'s22plus-wifi-ten-minute-input-h0-20261204/dhcp-final/busybox-1.37.0/busybox'
    base.require(base.digest(client)==DHCP_SHA256,'sealed DHCP client changed')
    files['network/udhcpc']=client.read_bytes()
    modes['network/udhcpc']=0o555
    # A renew reports its tuple; it cannot change an address or route.
    hook=files['network/m2-lease']
    anchor=b'"$b" ifconfig wlan0 "$ip" netmask "$subnet" up'
    base.require(hook.count(anchor)==1,'changed DHCP hook')
    files['network/m2-lease']=hook.replace(anchor,b': # The station parent alone configures the initial lease.').replace(b'"$b" ip -4 addr flush dev wlan0',b': # Report deconfiguration without changing the kernel address.')
    if model:
        files['network/lw-case']=(case or 'normal').encode();modes['network/lw-case']=0o444
    return files,modes,info.strip()
