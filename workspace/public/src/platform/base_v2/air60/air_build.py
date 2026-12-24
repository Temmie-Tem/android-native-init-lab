"""Private FYG8 H0 only. Reproduce the pinned server5 base in a fresh tree."""
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'resident_ram'))
import server5 as donor
import server5_init
import server5_root
import server5_modules
from ram_build import only, require, compile_init, sha

render_base = server5_init.render
root_base = server5_root.overlay


def meter():
    out = donor.WORK/'kbuild'
    src = out/'pc_service_power.c'
    text = src.read_text()
    for old, new in [
        ('static int read_gauge(', (HERE/'meter.inc').read_text()+'\nstatic int read_gauge('),
        ('u64 deadline,int *detail)', 'u64 deadline,int *detail,u8 extra[4])'),
        ('if (*detail<0) rc=*detail;', 'if (*detail<0) rc=*detail; else rc=air_snapshot(charger,deadline,extra);'),
        ('int rc,processed=0','u8 extra[4];\n    int rc,processed=0'),
        ('now+3000,&detail);','now+3000,&detail,extra);'),
        ('"P2 %u %llu %llu %d %u %u %u %u', '"P3 %u %llu %llu %d %u %u %u %u %u %u %u %u'),
        ('gauge.current_raw,detail);','gauge.current_raw,detail,extra[0],extra[1],extra[2],extra[3]);'),
    ]:
        text=only(text,old,new)
    src.write_text(text)
    sp.run(['make','-s','-C',server5_modules.ACM/'kernel','M='+str(out),'ARCH=arm64',
            'CROSS_COMPILE=aarch64-linux-gnu-','-j4','modules'],check=True)
    ko=out/'pc_service_power.ko'
    undefined=sp.check_output(['aarch64-linux-gnu-nm','-u',ko])
    require(b'smbus_read_byte' in undefined and b'smbus_write' not in undefined
            and b'i2c_transfer' not in undefined and b'charge_once' not in ko.read_bytes(),'meter writer')
    print(sp.check_output(['file',ko],text=True).strip(),sha(ko))


def render(out,seconds,case):
    render_base(out,seconds,case)
    board=case=='board'
    def edit(name,*pairs):
        p=out/name
        s=p.read_text()
        for old,new in pairs:
            if isinstance(old,tuple):
                a,b=old
                i=s.index(a)
                old=s[i:s.index(b,i)]
            s=only(s,old,new)
        p.write_text(s)

    # No configfs, mux command, transport listener, permission packet or NTP.
    edit('init.c',
         (('    static const struct sockaddr_un rendezvous','    life->observing=1;'),''),
         ('    mx_fill(report);\n#else','\n#else'),
         (('    if(network("usb0"))','    return sk02();'),''),
         (' || !early_console()', ''),
         ('    if(mx.fd>=0)close(mx.fd);',''),
         (('            acm_note("fsa-mask"', '        }\n        if(life->handover'), ''))
    if not board:
        edit('init.c',('    vm_report();',''))
    edit('route.inc',
         ('static unsigned char challenge[64];','static unsigned char air_boot[37];'),
         (('    unsigned char id[37]','    return 1;'),'''
    if(fixed_bytes("/proc/sys/kernel/random/boot_id",air_boot,37) ||
       fixed_bytes("/wifi.key",apt_key,32) || air_boot[36]!='\\n')return 0;
    air_boot[36]=0;
'''))
    p=out/'route.inc'
    p.write_text('/* Local ordered bootstrap. No listening or approval socket. */\nstatic const char completed'+
                 p.read_text().split('static const char completed')[1].split('/* Single nonblocking report')[0])
    page=out/'server4_diag.inc'
    text=page.read_text()
    require(text.count('3*S4_WIDTH')==2,'health allocation')
    page.write_text(text.replace('3*S4_WIDTH','(4+SOAK_DURATION/30)*S4_WIDTH'))
    edit('board_guard.inc', (('static int contacts_live','/* PID 1 is the guardian'), ''))
    edit('board_live.inc',
         ('#include "radio_wire.inc"', '#include "air.inc"'),
         (', usb=life->usb;', ';'),
         ('        s4_fresh("usb_ms",usb,now,330000) &&\n',''),
         ('!s4_expect(life->health>life->usb,"final_health_after_usb")',
          '!s4_expect(life->health>life->ring[(life->head-1)%SLOTS].boot_ms,"final_local_probe")'),
         ('shutdown_note(kicks,now,last);','air_finish(kicks,now,last);'),
         (('    pid_t wire=fork();','    pid_t battery=fork();'),'''    /* Permit means local bootstrap completed in this PID namespace. */
    if (!bootstrap_wait(60000,0) || !s4_expect(read_radio(&m),"initial_radio")) return 65;
    if (!s4_expect(lease_info(&m,addr,now_ms()),"initial_lease")) return 65;
    life->permitted=1;
'''),
         ('            s5_record(&row);','            s5_record(&row);\n            air_row(&row,r);'))
    p=out/'board_live.inc'
    text=p.read_text()
    wire='            s4_error(waitpid(wire,NULL,WNOHANG),"wire_exit") ||\n'
    done='if (life->done && life->head==SOAK_DURATION/30+1) { result=0; break; }'
    require(text.count(wire)==text.count(done)==2,'coordinator changed')
    p.write_text(text.replace(wire,'').replace(done,'''if (life->head==SOAK_DURATION/30+1 &&
            life->health>life->ring[(life->head-1)%SLOTS].boot_ms) {
            life->done=1; result=0; break;
        }'''))
    p=out/'battery.inc'
    p.write_text((HERE/'decoder.inc').read_text()+'\n#ifdef STATION_VM'+p.read_text().split('#ifdef STATION_VM')[1])
    edit('battery.inc',('"P2 %u %llu %llu %d %u %u %u %u"', '"P3 %u %llu %llu %d %u %u %u %u 64 96 12 5"'))
    shutil.copyfile(HERE/'air.inc',out/'air.inc')
    model=HERE.parent/'detached_h0'
    flags=[] if board else ['-DSTATION_VM','-DBACKUP_VM','-DCANARY_H0_VM']
    # A continuous H0 fixture uses the long model's normal network,
    # 90 s of service and the unmodified phone freshness limits.
    compile_init(out,90 if case=='continuous' else seconds,[*flags,'-I',model,model/'model.c'])
    code=(out/'init').read_bytes()
    require(all(x not in code for x in (b'BV2ALLOW',b'BV2ROUTE',b'functions/ncm',b'usb-peer',
                                        b'/transport\0',b'BV2ARMED')), 'legacy route')
    print(sp.check_output(['file',out/'init'],text=True).strip())


def overlay(ram,out,work,host,operators,case):
    root_base(ram,out,work,host,operators,case)
    def update(path,change):
        old,*meta=ram[path]
        ram[path]=(change(old.decode()).encode(),*meta)

    update('l1.nft',lambda s: ''.join(l for l in s.splitlines(True) if '"usb0"' not in l))
    def local_only(conf):
        first,second=[l for l in conf.splitlines(True) if l.startswith('ListenAddress ')]
        return only(conf,first,'')
    update('debian/etc/ssh/sshd_config',local_only)
    # One boot, two launches of the optional payload. systemd owns the
    # counter, outside both workers. Rescue neither touches nor restarts SSH.
    units='debian/etc/systemd/system/'
    rescue=(HERE/'rescue.service').read_bytes()
    ram[units+'air-rescue.service']=(rescue,0o100644,0,0,0)
    for unit in ('honey-app','honey-proxy'):
        path=units+unit+'.service'
        update(path,lambda s: only(s,'[Unit]','[Unit]\nConditionPathExists=!/run/air-rescue'))
    app=units+'honey-app.service'
    def bounded(text):
        text=only(text,'[Unit]','[Unit]\nStartLimitIntervalSec=infinity\nStartLimitBurst=2\nOnFailure=air-rescue.service')
        text=only(text,'Restart=on-failure','Restart=on-failure\nRestartMode=direct')
        if case=='short':
            text=only(text,'ExecStart=/usr/bin/python3 -IB /opt/honeydispatch/passive.py',
                      'ExecStart=/bin/sh -c "echo AIR_INJECTED_EXIT >&2 && exit 7"')
        return text
    update(app,bounded)
    for k in ('transport','l1-time','identity/client.crt','identity/server.crt','identity/server.key'):
        ram.pop(k)


def build(case):
    with patch.object(server5_init,'render',render), patch.object(server5_root,'overlay',overlay):
        donor.build(case)


if __name__=='__main__':
    os.umask(0o077)
    donor.paths('air60')
    action,=sys.argv[1:]
    if action=='prepare':
        donor.prepare(3600)
        meter()
    elif action=='loader':
        donor.loader()
    elif action=='pack':
        from seal import pack
        pack()
    else:
        require(action in ('short','floor','board','continuous'),'case')
        build(action)
