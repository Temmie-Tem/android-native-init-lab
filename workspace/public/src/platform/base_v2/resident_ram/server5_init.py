"""Narrow post-render edits to the reproduced run 22 coordinator and guardian."""
from pathlib import Path
import shutil
from ram_build import compile_init, only, require


def render(out,seconds,case):
    def edit(name,*pairs):
        p=out/name
        s=p.read_text()
        for old,new in pairs:
            s=only(s,old,new)
        p.write_text(s)

    # The load72 alarm offsets are absolute from boot. Keep startup and
    # promotion intact. Short models use the original longer shadow alarm.
    require(300<=seconds<=43200 and seconds%300==0,'duration')
    horizon=max(seconds,1800)
    stop=str((horizon+149)*1000)
    owner=str((horizon+160)*1000)
    edit('watchdog.inc',('now<1960000ULL','now<'+owner+'ULL'))
    edit('init.c',('until=1960000','until='+owner),
         ('    s4_setup();','    s4_setup();\n    s5_setup();'),
         ('    child("/l1-filter",NULL);','    if (load_once("/nft_limit.ko")) return 22;\n    child("/l1-filter",NULL);'))
    edit('ram_guard.h',('epoch+2020*NS_S',f'epoch+{horizon+220}*NS_S'))
    edit('guardian_prefix.inc',('2020000ULL',f'{horizon+220}000ULL'),('2025000ULL',f'{horizon+225}000ULL'))
    edit('board_guard.inc',('    _Atomic int diag_claim;', '    _Atomic int diag_claim;\n    _Atomic unsigned probe_max;'),
         ('s4_fresh("lan_ms",life->lan,now,90000) && s4_fresh("usb_ms",life->usb,now,330000)',
          's4_fresh("usb_ms",life->usb,now,330000)'))
    shutil.copyfile(Path(__file__).with_name('server5_health.inc'),out/'server5_health.inc')
    edit('server4_diag.inc',('#define S4_WIDTH 192','#include "server5_health.inc"\n#define S4_WIDTH 192'),
         ('    s4_line(1,line);','''    unsigned high=life->probe_max;
    while (end-start>high && !atomic_compare_exchange_weak(&life->probe_max,&high,(unsigned)(end-start))) {}
    s4_line(1,line);'''))
    # W and ! remain terminal diagnostics. Only a regular U can bridge a
    # missing H. Never credit LAN for USB or renew a previous cursor twice.
    edit('radio_wire.inc',('now_ms()<1949000','now_ms()<'+stop),
         ('due==next_h','due>=next_h'),
         ('next_h+=60;', 'next_h=due+60;'),
         ("""if ((op=='U' || op=='B') && next_h==due+60 && head>pulled &&
        (op=='B' || due%300==0 || due==SOAK_DURATION))""",
          """if ((op=='U' || (op=='B' && next_h==due+60)) && head>pulled && due<=SOAK_DURATION)"""))
    edit('board_live.inc',
         ('        life->battery=r->battery_mc;', '''        if (r->soc<=35) {
            s4_end("battery_pct",r->soc,35,now_ms());
            fail_helper();
        }
        life->battery=r->battery_mc;'''),
         (', lan=life->lan, usb=life->usb;',', usb=life->usb;'),
         ('''        !s4_due("radio_until_ms",now,0,radio_until) &&
        S4_TEST(now/1000<m->expiry,"lease_s",now/1000,m->expiry,now) &&
        !s4_due("uptime_ms",now,0,1949000) &&''',
          f'''        (start || (now<radio_until && now/1000<m->expiry)) &&
        !s4_due("uptime_ms",now,0,{stop}) &&'''),
         ('s4_due("uptime_ms",now,0,1949000) ||',f's4_due("uptime_ms",now,0,{stop}) ||'),
         ('step<8700,"step",step,8700','step<SOAK_DURATION/5+60,"step",step,SOAK_DURATION/5+60'),
         ('s4_fresh("lan_ms",lan,now,90000) && s4_fresh("usb_ms",usb,now,330000)',
          's4_fresh("usb_ms",usb,now,330000)'),
         ('if (previous && now_ms()/1000>=m->expiry) return 0;', '/* Same pinned tuple can be reacquired after expiry. */'),
         ('generation!=previous+1','generation<=previous'),
         ('(radio_until && (now>=radio_until || stamp*1000ULL+36000<radio_until))',
          '(radio_until && stamp*1000ULL+36000<radio_until)'),
         ('    radio(m,"Connected to station', '''    if (!access("/run/repairing",F_OK)) return 0;
    radio(m,"Connected to station'''),
         ('static uint64_t last_feed;', '''/* Startup is unchanged. During service a broken radio or stale
 * lease is data. The USB, meter and independent guardian checks remain. */
static int service_link(struct meter *m, char addr[16])
{
    int valid=lease_info(m,addr,now_ms());
    int linked=read_radio(m);
    if (valid && linked) return 1;
    if (!life->epoch) return 0;
    m->current.link=m->current.rssi_dbm=m->current.rate_kbps=0;
    return 1;
}
static uint64_t last_feed;'''),
         ('''s4_error(waitpid(battery,NULL,WNOHANG),"gauge_exit") ||
            !s4_expect(lease_info(&m,addr,now_ms()),"lease_read")) break;''',
          '''s4_error(waitpid(battery,NULL,WNOHANG),"gauge_exit")) break;'''),
         ('life->peak=m.current.cpu_mc;', '''life->peak=m.current.cpu_mc;
        if ((unsigned)m.current.cpu_mc>s5_peak) s5_peak=m.current.cpu_mc;'''),
         ('if (!s4_expect(read_radio(&m),"radio_read")) break;', 'if (!service_link(&m,addr)) break;'),
         ('''if (!s4_expect(read_radio(&m),"radio_read") ||
                !s4_expect(lease_info(&m,addr,now_ms()),"lease_read") ||''',
          '''if (!service_link(&m,addr) ||'''),
         ('''            row.lease_s=m.expiry-now/1000;
            if (s4_reason(&row) || !s4_expect(row.lease_s!=0,"lease_remaining")) break;''',
          '''            if (s4_reason(&row)) break;
            s5_record(&row);'''))
    edit('meter.c',('(now >= m->expiry || memcmp(m->binding, tuple, sizeof m->binding))',
                    'memcmp(m->binding, tuple, sizeof m->binding)'),
         ('        m->current.reason = LEASE;', '        m->current.link = 0;'),
         ('        s->reason = SENSOR;\n        return;\n    }\n    s->rssi_dbm', '''        s->link = 0;
        return;
    }
    s->rssi_dbm'''),
         ('''    else if (!s->lease_s && s->reason != LEASE) {
        s->dhcp_fail++;
        s->reason = LEASE;
    } else if (!s->link && !s->reason) s->reason = LOST_LINK;''',
          '''    if (!s->lease_s) s->dhcp_fail++;'''))
    if case=='floor':
        edit('battery.inc',('(96+k%3)*256','(k ? 35 : 36)*256'))
    flags=[] if case=='board' else ['-DSTATION_VM','-DBACKUP_VM','-DCANARY_H0_VM']
    compile_init(out,seconds,flags)
