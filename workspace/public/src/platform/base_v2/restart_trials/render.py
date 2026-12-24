"""Generate small reviewed deltas against the two retained server5 fixtures."""
from pathlib import Path
import difflib
import re
import shutil

HERE=Path(__file__).resolve().parent


def render(path,vm,stall,restart2=False):
    before={p.name:p.read_text() for p in path.iterdir() if p.suffix in ('.h','.inc','.c') and p.name not in ('trial.inc','action.inc','inhibit.inc')}

    def edit(name,a,b,n=1):
        p=path/name
        s=p.read_text()
        if s.count(a)!=n:
            raise ValueError(f'check={name} value={s.count(a)} limit={n}')
        p.write_text(s.replace(a,b))

    def block(name,a,b,new):
        text=(path/name).read_text()
        start=text.index(a)
        edit(name,text[start:text.index(b,start)],new)

    for name in ('trial.inc','action.inc'):
        shutil.copyfile(HERE/name,path/name)
    macros=f'#define TRIAL_STALL {int(stall)}\n'
    if not vm:
        provider,=re.findall(r'\{"(soc[^"]+)/reboot-reason@48/reg"',before['board.inc'])
        macros+='#define TRIAL_PROVIDER "/sys/firmware/devicetree/base/'+provider+'"\n'
    edit('init.c','#include "route.inc"',macros+'#include "trial.inc"\n#include "route.inc"')
    edit('init.c','    acm_note("guardian",1);','    trial_boot();\n    acm_note("guardian",1);')
    # The unpermitted branch never accepts TLS, marks events or answers a
    # signed service request. Keep usb0 configured for the local server5 checks.
    edit('init.c','    int c=accept_peer("usb0"),pair[2];','''    if (!trial_route) {
        trial_log("rescue",1,120);
        if (mx.fd>=0 && close(mx.fd)) return 11;
        return sk02();
    }
    int c=accept_peer("usb0"),pair[2];''')
    block('route.inc','    if(s<0 || send(s,packet','    dprintf(2,"BV21 route accepted', '''    int sent=s>=0 && send(s,packet,sizeof packet,0)==sizeof packet;
    int n=sent ? poll(&p,1,8000) : -1;
    int got=n==1 && p.revents==POLLIN ? recv(s,reply,sizeof reply,MSG_DONTWAIT) : -1;
    int matched=got==32 && !memcmp(reply,expected,32);
    if (s>=0) close(s);
    trial_route=matched && now_ms()<90000;
    if (!trial_route) {
        trial_log("route_reply_bytes",got,32);
        trial_log("route_match",matched,1);
        trial_log("route_ms",now_ms(),90000);
        return 1; /* ordered bootstrap succeeded, local rescue only */
    }
''')
    if restart2:
        # The private echo peer validates the exact ordered transcript.
        # Publish each completed milestone once, never a poll or an attempt.
        edit('route.inc','static int pre_route(void)','static void progressed(void);\nstatic int pre_route(void)')
        edit('route.inc','!=2)_exit(82);',"""!=2)_exit(82);
            if (strchr("rpih",*p)) {
                progressed();
                trial_log("station_step",p-completed+1,sizeof completed-1);
            }""")
        edit('route.inc','    int n=sent ?', '    trial_log("route_sent",sent,1);\n    int n=sent ?')
        shutil.copyfile(HERE/'leave.inc',path/'leave.inc')
        edit('action.inc','static void trial_after_feed','#include "leave.inc"\nstatic void trial_after_feed')
        edit('action.inc','    life->neutral=last;', '''    int rc=wifi_leave();
    trial_log("disconnect_rc",rc,0);
#ifdef STATION_VM
    /* Virtio fixture has no supplicant. Real socket covered in hwsim. */
    if (rc==-ENOENT) rc=0;
#endif
    if (s4_error(rc,"disconnect_rc")) stop_armed(92);
    life->neutral=last;''')
    guard='board_guard.inc'
    live='board_live.inc'
    edit(guard,'    _Atomic int observing;', '''    _Atomic int observing, slot60;
    _Atomic uint64_t withheld, neutral;''')
    edit('radio_wire.inc',"        if (op=='H') return op;", """        if (op=='H') {
            if (due==60) life->slot60=1;
            return op;
        }""")
    edit(live,'static int sk02(void)','#include "action.inc"\nstatic int sk02(void)')
    block(live,'    pid_t wire=fork();','    pid_t battery=fork();','''    pid_t wire=0;
    if (trial_route) {
        wire=fork();
        if (!wire) { helper(parent); radio_wire(addr); _exit(53); }
        if (wire<0) return 63;
        while (!life->permitted && now_ms()<103000) {
            if (waitpid(wire,NULL,WNOHANG)) return 64;
            usleep(20000);
        }
        if (!life->permitted || now_ms()>=103000) return 65;
    } else {
        /* Local admission for panel, safety and SSH only. Never set trial_route. */
        life->permitted=1;
    }
    if (!bootstrap_wait(60000,wire)) return 65;
''')
    edit(live,'s4_error(waitpid(wire,NULL,WNOHANG),"wire_exit")',
         '(wire && s4_error(waitpid(wire,NULL,WNOHANG),"wire_exit"))',2)
    edit(live,'s4_fresh("usb_ms",usb,now,330000) &&','(!trial_route || s4_fresh("usb_ms",usb,now,330000)) &&')
    edit(live,'life->epoch=start; acm_note("service",1);','''life->epoch=start; acm_note("service",1);
            trial_log(trial_route?"primary":"local_ssh",start,105000);
#ifdef STATION_VM
            if (!trial_route && !strcmp(vm_mode,"stuck")) for (;;) pause();
#endif''')
    edit(live,'            s5_record(&row);','''            s5_record(&row);
            trial_log("cpu_mc",row.cpu_mc,65000);
            trial_log("battery_mc",row.battery_mc,45000);
            trial_log("soc_pct",row.soc,35);''')
    # Continue to check every real CPU sweep, health probe and new gauge
    # after withholding. Do not issue a synthetic keepalive to the meter.
    edit(live,'        if (life->acquired>life->head', '''        if (!trial_route && now>=start+120000) {
            trial_log("rescue_end",now-start,120000);
            stop_armed(0);
        }
        if (life->withheld) {
            if (s4_due("bite_missing",now,life->withheld,38000)) break;
            usleep(100000);
            continue;
        }
        if (life->acquired>life->head''')
    edit(live,'            watchdog(&m,previous/1000,1,1);','''            watchdog(&m,previous/1000,1,1);
            trial_after_feed(start,&m);''')
    if stall:
        shutil.copyfile(HERE/'inhibit.inc',path/'inhibit.inc')
        edit(guard,'static void return_owner(int ready_fd)',
             '#include "inhibit.inc"\nstatic void return_owner(int ready_fd)')
        edit('download.inc','    if (now_ms()>=limit+5000',
             '    inhibit_late_download();\n    if (now_ms()>=limit+5000')
        edit('download.inc',' _exit(73);',' _exit(73);\n    inhibit_late_download();')
        if vm:
            edit(live,'        if (life->withheld) {','''        if (life->withheld) {
            if (!strcmp(vm_mode,"late") && now-life->withheld>=16000) {
                trial_log("synthetic_failure_ms",now-life->withheld,16000);
                stop_armed(93);
            }''')
        edit(guard,'s4_due("guard_ping_ms",t,w.ping_ms,15000)',
             's4_due("guard_ping_ms",t,w.ping_ms,life->withheld && life->withheld==w.ping_ms ? 38000 : 15000)')
    else:
        edit(guard,'            struct ram_witness w=sample_life();','''            struct ram_witness w=sample_life();
            if (life->neutral) {
                /* No subsequent Download syscall after a restart attempt. */
                if (!s4_expect(recovery_platform_ready(),"neutral_platform")) break;
                uint64_t at=now_ms();
                if (!s4_error(life->failed,"neutral_helper") &&
                    !s4_error(life->stopped,"neutral_stopped") &&
                    s4_expect(life->armed,"neutral_armed") &&
                    s4_expect(life->slot60,"neutral_slot60") &&
                    S4_TEST(life->neutral==w.ping_ms,"neutral_ping",w.ping_ms,life->neutral,at) &&
                    s4_fresh("neutral_feed_ms",w.ping_ms,at,1000) &&
                    s4_fresh("neutral_cpu_ms",w.cpu_ms,at,750) &&
                    s4_fresh("neutral_gauge_ms",w.battery_ms,at,35000) &&
                    s4_fresh("neutral_health_ms",life->health,at,5000) &&
                    S4_TEST(w.peak_mc>0,"neutral_cpu_low",w.peak_mc,0,at) &&
                    S4_TEST(w.peak_mc<65000,"neutral_cpu_mc",w.peak_mc,65000,at) &&
                    S4_TEST(w.battery_mc>=0,"neutral_bat_low",w.battery_mc,0,at) &&
                    S4_TEST(w.battery_mc<45000,"neutral_bat_mc",w.battery_mc,45000,at) &&
                    !s4_due("neutral_uptime_ms",at,0,limit)) {
                    life->returning=1;
                    trial_log("neutral_restart",at-w.ping_ms,1000);
                    syscall(SYS_reboot,LINUX_REBOOT_MAGIC1,LINUX_REBOOT_MAGIC2,
                            LINUX_REBOOT_CMD_RESTART,NULL);
                    _exit(76);
                }
                break;
            }''')
    if restart2:
        edit(guard,'                    s4_fresh("neutral_feed_ms"', '                    s4_fresh("neutral_effect_ms",life->epoch,at,82000) &&\n                    s4_fresh("neutral_feed_ms"')
    # Short absolute safety timers independent of the observer and link.
    horizon=1800 if vm else 21600
    edit('guardian_prefix.inc','SOAK_EARLY_MS 820000ULL','SOAK_EARLY_MS 165000ULL')
    for plus in [220,225]:
        edit('guardian_prefix.inc',str(horizon+plus)+'000ULL',str(40+plus)+'000ULL')
    edit('ram_guard.h','epoch+820*NS_S, epoch+'+str(horizon+220)+'*NS_S',
         'epoch+165*NS_S, epoch+260*NS_S')
    for name in ('init.c','watchdog.inc','radio_wire.inc',live):
        for n,new in [(160,255),(149,250)]:
            src=str(horizon+n)+'000'
            if src in before[name]: edit(name,src,str(new)+'000',before[name].count(src))
    diff=''.join(''.join(difflib.unified_diff(before.get(p.name,'').splitlines(True),
              p.read_text().splitlines(True),fromfile='donor/'+p.name,tofile='rendered/'+p.name))
              for p in sorted(path.iterdir()) if p.suffix in ('.h','.c','.inc'))
    (path/'review.diff').write_text(diff)
