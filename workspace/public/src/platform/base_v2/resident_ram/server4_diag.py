"""Attach diagnostics at the predicates of the verified resident init."""
from pathlib import Path
import shutil

from server4 import base, require


def instrument(dest):
    shutil.copyfile(Path(__file__).with_suffix('.inc'), dest/'server4_diag.inc')

    def edit(name, *edits):
        path = dest/name
        text = path.read_text()
        for old, new in edits:
            text = base.only(text, old, new)
        path.write_text(text)

    edit('init.c', ('    if (life==MAP_FAILED || m4_start_return_owner())',
                    '    s4_setup();\n    if (life==MAP_FAILED || m4_start_return_owner())'))
    edit('board_guard.inc',
         ('    _Atomic uint64_t health;', '''    _Atomic uint64_t health;
    _Atomic uint64_t diag_start;
    _Atomic int diag_claim;
    char diag_end[192];'''),
         ('static int contacts_live', '#include "server4_diag.inc"\nstatic int contacts_live'),
         ('fresh(life->lan,now,90000) && fresh(life->usb,now,330000)',
          's4_fresh("lan_ms",life->lan,now,90000) && s4_fresh("usb_ms",life->usb,now,330000)'),
         ('if (life->stopped || t>=limit || (!active && t>=165000)) break;',
          '''if (life->stopped || s4_due("guard_ms",t,0,limit) ||
            (!active && s4_due("promotion_ms",t,0,165000))) break;'''),
         ('if (!fresh(life->health,now_ms(),5000) || t>=w.cpu_ms+2000 || t>=w.ping_ms+15000 || t>=w.battery_ms+35000) break;',
          '''if (!s4_fresh("guard_health_ms",life->health,now_ms(),5000) ||
                s4_due("guard_cpu_ms",t,w.cpu_ms,2000) ||
                s4_due("guard_ping_ms",t,w.ping_ms,15000) ||
                s4_due("guard_gauge_ms",t,w.battery_ms,35000)) break;'''),
         ('if (n<0 || p[3].revents || p[0].revents || now_ms()>=limit) break;',
          '''if (!s4_expect(n>=0,"guard_poll") || s4_error(p[3].revents,"coordinator_exit") ||
            s4_error(p[0].revents,"alarm") || s4_due("guard_ms",now_ms(),0,limit)) break;'''),
         ('        if (p[1].revents) {', '''        if (p[1].revents) {
            s4_end("end_request",p[1].revents,0,now_ms());'''),
         ('if (!ram_promote(&owner,guard_channel,&w)) break;',
          'if (!s4_expect(ram_promote(&owner,guard_channel,&w),"promotion")) break;'),
         ('if (active || p[2].revents!=POLLIN) break;',
          'if (s4_error(active,"repeat_promotion") || !s4_expect(p[2].revents==POLLIN,"guard_channel")) break;'),
         ('if (!ram_name(&owner,guard_channel) || (coordinator=syscall(SYS_pidfd_open,owner.child,0))<0) break;',
          '''if (!s4_expect(ram_name(&owner,guard_channel),"guard_name") ||
                !s4_expect((coordinator=syscall(SYS_pidfd_open,owner.child,0))>=0,"pidfd")) break;'''),
         ('if (send(guard_channel,"Y",1,MSG_NOSIGNAL|MSG_DONTWAIT)!=1) break;',
          'if (!s4_expect(send(guard_channel,"Y",1,MSG_NOSIGNAL|MSG_DONTWAIT)==1,"guard_ack")) break;'),
         ('    life->returning=1;', '''    s4_end("guard_return",1,0,now_ms());
    life->returning=1;'''))
    guard = dest/'board_guard.inc'
    text = guard.read_text()
    require(text.count('if (!sample_current(&observer,timer)) break;')==2,'guardian sample drift')
    guard.write_text(text.replace('if (!sample_current(&observer,timer)) break;',
                                  'if (!s4_expect(sample_current(&observer,timer),"current_sample")) break;'))

    edit('radio_wire.inc',
         ('fresh(life->epoch,now,SOAK_DURATION*1000ULL+20000)',
          's4_fresh("duration_ms",life->epoch,now,SOAK_DURATION*1000ULL+20000)'),
         ('    life->stopped=1;\n    return 0;', '''    s4_end("contact_window",0,1,now);
    life->stopped=1;
    return 0;'''))
    edit('endpoint.inc', ("if (diagnostic || op=='W') life->failed=1;",
                           """if (diagnostic || op=='W') {
        s4_end("station_stop",1,0,now_ms());
        life->failed=1;
    }"""))
    edit('handoff.inc',
         ('    life->stopped=1;', '    s4_end(stage,1,0,now_ms());\n    life->stopped=1;'),
         ('if (!life->health && start>=103000)', 'if (!life->health && s4_due("debian_start_ms",start,0,103000))'),
         ('        pid_t child=fork();', '        s4_probe_start(start);\n        pid_t child=fork();'),
         ('if (WEXITSTATUS(status)) resident_stop("debian-failed");',
          'if (s4_error(WEXITSTATUS(status),"probe_exit")) resident_stop("debian-failed");'),
         ('''        if (!fresh(start,now_ms(),5000)) resident_stop("probe-stale");
        life->health=start;''', '''        uint64_t end=now_ms();
        if (!s4_fresh("probe_ms",start,end,5000)) resident_stop("probe-stale");
        uint64_t prior=life->health;
        life->health=start;
        s4_probe_done(start,end,prior);'''))

    edit('board_live.inc',
         ('static void fail_helper(void) { life->failed=1;', '''static void fail_helper(void) {
    s4_end("helper_failure",1,0,now_ms());
    life->failed=1;'''),
         ('!fresh(r->end_ms,published,35000)', '!s4_fresh("gauge_read_ms",r->end_ms,published,35000)'),
         ('!fresh(life->gauge_end,published,35000)', '!s4_fresh("gauge_interval_ms",life->gauge_end,published,35000)'),
         ('if (meter_load()) fail_helper();','if (s4_error(meter_load(),"meter_load")) fail_helper();'),
         ('if (meter_line(line,sizeof line)) fail_helper();',
          'if (s4_error(meter_line(line,sizeof line),"meter_line")) fail_helper();'),
         ('if (!battery_decode(r,line,k+1,before,now_ms())) fail_helper();',
          'if (!s4_expect(battery_decode(r,line,k+1,before,now_ms()),"gauge_decode")) fail_helper();'),
         ('if (clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&ts,NULL)) fail_helper();',
          'if (s4_error(clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&ts,NULL),"gauge_sleep")) fail_helper();'),
         ('if (!fresh(life->health,now_ms(),5000) || life->stopped) fail_helper();',
          'if (!s4_fresh("initial_health_ms",life->health,now_ms(),5000) || life->stopped) fail_helper();'),
         ('''if (!early_safe() || !in_window(previous,now_ms()) ||
            (!life->health && now_ms()>=103000) || now_ms()>=104000 ||
            waitpid(wire,NULL,WNOHANG) || waitpid(battery,NULL,WNOHANG))''',
          '''if (!s4_expect(early_safe(),"startup_safe") || !s4_expect(in_window(previous,now_ms()),"startup_ping") ||
            (!life->health && s4_due("startup_health_ms",now_ms(),0,103000)) ||
            s4_due("startup_ms",now_ms(),0,104000) ||
            s4_error(waitpid(wire,NULL,WNOHANG),"wire_exit") ||
            s4_error(waitpid(battery,NULL,WNOHANG),"gauge_exit"))'''),
         ('''if (!life->gauge_end || life->failed || last>=104000 ||
        !thermal(zones,&skin) || !read_radio(&m)) stop_armed(67);''',
          '''if (!s4_expect(life->gauge_end!=0,"initial_gauge") || s4_error(life->failed,"helper") ||
        s4_due("startup_ms",last,0,104000) || !s4_expect(thermal(zones,&skin),"thermal_read") ||
        !s4_expect(read_radio(&m),"radio_read")) stop_armed(67);'''),
         ('    life->stopped=1;\n    park(reason);', '''    if (reason) s4_end("armed_return",reason,0,now_ms());
    life->stopped=1;
    park(reason);'''),
         ('''return fresh(health,now,5000) && life->permitted && !m->current.reason &&
        battery>=0 && battery<45000 && peak>0 && peak<70000 &&
        fresh(life->last_cpu,now,750) && fresh(gauge,now,35000) &&
        now<radio_until && now/1000<m->expiry && now<1949000 &&
        (start ? fresh(start,now,SOAK_DURATION*1000ULL+20000) : now<105000) &&
        fresh(lan,now,90000) && fresh(usb,now,330000) &&
        !life->failed && !life->returning && !life->stopped;''',
          '''return s4_fresh("health_ms",health,now,5000) && s4_expect(life->permitted,"permit") &&
        !s4_reason(&m->current) &&
        S4_TEST(battery>=0,"battery_low_mc",battery,0,now) &&
        S4_TEST(battery<45000,"battery_mc",battery,45000,now) &&
        S4_TEST(peak>0,"cpu_low_mc",peak,0,now) &&
        S4_TEST(peak<70000,"backstop_mc",peak,70000,now) &&
        s4_fresh("cpu_ms",life->last_cpu,now,750) && s4_fresh("gauge_ms",gauge,now,35000) &&
        !s4_due("radio_until_ms",now,0,radio_until) &&
        S4_TEST(now/1000<m->expiry,"lease_s",now/1000,m->expiry,now) &&
        !s4_due("uptime_ms",now,0,1949000) &&
        (start ? s4_fresh("duration_ms",start,now,SOAK_DURATION*1000ULL+20000) :
                 !s4_due("start_ms",now,0,105000)) &&
        s4_fresh("lan_ms",lan,now,90000) && s4_fresh("usb_ms",usb,now,330000) &&
        !s4_error(life->failed,"helper") && !s4_error(life->returning,"returning") &&
        !s4_error(life->stopped,"stopped");'''),
         ('''if (!life->armed || step>=8700 || !within_limits(m,&now) ||
        !in_window(previous,now) || life->done) return 0;''',
          '''if (!s4_expect(life->armed,"armed") || !S4_TEST(step<8700,"step",step,8700,now_ms()) ||
        !within_limits(m,&now) || !S4_TEST(in_window(previous,now),"ping_ms",now-previous,15000,now) ||
        s4_error(life->done,"done")) return 0;'''),
         ('''if (ioctl(fd,WDIOC_KEEPALIVE,&zero) ||
        !read_state(-1,ACTIVE,step,previous,now)) return 0;''',
          '''if (s4_error(ioctl(fd,WDIOC_KEEPALIVE,&zero),"keepalive_rc") ||
        !s4_expect(read_state(-1,ACTIVE,step,previous,now),"watchdog_state")) return 0;'''),
         ('    shutdown_note(kicks,now,last);', '''    shutdown_note(kicks,now,last);
    s4_end("complete_ms",now-life->epoch,SOAK_DURATION*1000ULL,now);'''),
         ('if (!guardian_alive()) return 0;', 'if (!s4_expect(guardian_alive(),"guardian")) return 0;'),
         ('if (!guardian_alive()) stop_armed(71);', 'if (!s4_expect(guardian_alive(),"guardian")) stop_armed(71);'),
         ('''if (result || life->health<=life->usb || !life->armed || !life->done || !life->epoch ||
        life->head!=SOAK_DURATION/30+1 || !within_limits(m,&now) ||
        now<life->epoch+SOAK_DURATION*1000ULL || !in_window(life->last_ping,now)) stop_armed(72);''',
          '''if (s4_error(result,"coordinator") || !s4_expect(life->health>life->usb,"final_health_after_usb") ||
        !s4_expect(life->armed,"armed") || !s4_expect(life->done,"done") || !s4_expect(life->epoch!=0,"epoch") ||
        !s4_expect(life->head==SOAK_DURATION/30+1,"sample_count") || !within_limits(m,&now) ||
        !s4_expect(now>=life->epoch+SOAK_DURATION*1000ULL,"final_duration") ||
        !s4_expect(in_window(life->last_ping,now),"final_ping")) stop_armed(72);'''),
         ('if (zones[j]>=S4_ACTIVE_STOP) stop_armed(68);',
          'if (!S4_TEST(zones[j]<S4_ACTIVE_STOP,"cpu_mc",zones[j],S4_ACTIVE_STOP,now_ms())) stop_armed(68);'),
         ('if (!policies() || !guardian_alive() || !within_limits(&m,NULL))',
          'if (!s4_expect(policies(),"policies") || !guardian_alive() || !within_limits(&m,NULL))'),
         ('''if (!guardian_alive() || life->stopped || now>=1949000 || life->failed || !fresh(last,now,750) ||
            now>=life->gauge_end+35000 || !thermal(zones,&skin) ||
            waitpid(wire,NULL,WNOHANG) ||\x20
            waitpid(battery,NULL,WNOHANG) || !lease_info(&m,addr,now_ms())) break;''',
          '''if (!s4_expect(guardian_alive(),"guardian") || s4_error(life->stopped,"stopped") ||
            s4_due("uptime_ms",now,0,1949000) || s4_error(life->failed,"helper") ||
            !s4_fresh("cpu_loop_ms",last,now,750) ||
            s4_due("gauge_ms",now,life->gauge_end,35000) ||
            !s4_expect(thermal(zones,&skin),"thermal_read") ||
            s4_error(waitpid(wire,NULL,WNOHANG),"wire_exit") ||
            s4_error(waitpid(battery,NULL,WNOHANG),"gauge_exit") ||
            !s4_expect(lease_info(&m,addr,now_ms()),"lease_read")) break;'''),
         ('if (m.current.reason) break;', 'if (s4_reason(&m.current)) break;'),
         ('if (!fresh(last,now_ms(),750)) break;', 'if (!s4_fresh("cpu_read_ms",last,now_ms(),750)) break;'),
         ('if (!read_radio(&m)) break;', 'if (!s4_expect(read_radio(&m),"radio_read")) break;'),
         ('if (!read_radio(&m) || !lease_info(&m,addr,now_ms()) ||',
          '''if (!s4_expect(read_radio(&m),"radio_read") ||
                !s4_expect(lease_info(&m,addr,now_ms()),"lease_read") ||'''),
         ('if (!base_panel() || !within_limits(&m,NULL) || !select_long_timer() ||',
          '''if (!s4_expect(base_panel(),"panel") || !within_limits(&m,NULL) ||
                !s4_expect(select_long_timer(),"long_timer") ||'''),
         ('if (!fresh(r->end_ms,row.boot_ms,5000)) break;',
          'if (!s4_fresh("gauge_row_ms",r->end_ms,row.boot_ms,5000)) break;'),
         ('if (row.reason || !row.lease_s) break;',
          'if (s4_reason(&row) || !s4_expect(row.lease_s!=0,"lease_remaining")) break;'),
         ('if (clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&ts,NULL)) break;',
          'if (s4_error(clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&ts,NULL),"loop_sleep")) break;'))

    if dest.name.startswith('vm-'):
        edit('board_live.inc',
             ('    int result=70;\n    for (;;) {', '''    int result=70;
    uint64_t total_ns=0, max_ns=0, max_gap=0;
    unsigned loops=0;
    for (;;) {
        uint64_t enter=s4_vm_ns();'''),
             ('        life->last_cpu=last=now;', '''        if (now-last>max_gap) max_gap=now-last;
        life->last_cpu=last=now;'''),
             ('        uint64_t due=now+200;', '''        uint64_t work_ns=s4_vm_ns()-enter;
        total_ns+=work_ns;
        if (work_ns>max_ns) max_ns=work_ns;
        if (++loops%150==0)
            dprintf(2,"S4_LOOP n=%u total_ns=%lu max_ns=%lu max_gap_ms=%lu\\n",
                    loops,total_ns,max_ns,max_gap);
        uint64_t due=now+200;'''))
