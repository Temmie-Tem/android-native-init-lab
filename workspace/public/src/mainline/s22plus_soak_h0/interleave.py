"""Build-only 180 s integration. Nothing here creates a delivery, AP or live authorization."""
from pathlib import Path
import hashlib
import json
import os
import sys

HERE=Path(__file__).resolve().parent
SRC=HERE.parents[1]
SESSION=HERE.parent/"s22plus_wdt_h0/session"
sys.path[:0]=[str(SESSION),str(SRC),str(SRC/"scripts/revalidation"),str(SRC/"scripts/host_tools")]
import build as base


def integrate(s, vm, fault=None):
    replace=base.replace
    if fault and not vm:
        raise ValueError("VM fault only")
    old=base.checked(SESSION/"sustain_owner.inc",
        "bdd1ea76d622dcd43a6ae6d8ed58bc298ae724144adccc74a4e099c7567e4573").decode()
    helper=(HERE/"meter_interleave.inc").read_text()
    if fault=="stuck":
        helper=replace(helper,"if(slot==1) usleep(1100000);","if(slot==1) for(;;)pause();")
    elif fault=="hot":
        helper=replace(helper,"r.value.power_error=meter_read(&r.value);",
                       "r.value.power_error=meter_read(&r.value); if(slot==1)r.value.deci=380;")
    elif fault is not None:
        raise ValueError("unknown fixture")
    if fault:
        helper=replace(helper,"    power_fault=reason;",
            '    dprintf(2,"METER_FAULT reason=%u checks=%u\\n",reason,health_checks);\n    power_fault=reason;')
    s=replace(s,old,helper)
    s=replace(s,"s->power_error=meter_read(s);","if(experiment.count==0)s->power_error=meter_read(s);")
    s=replace(s,'    int f=open("/dev/watchdog0",',
              '    if(sampler_start())return 3;\n    int f=open("/dev/watchdog0",')
    s=replace(s,'    if(f<0)return 3;', '    if(f<0){sampler_end();return 3;}')
    s=replace(s,'        if(step && (now_ms()>=RUN_LIMIT',
              '        if(pending.ping || power_fault)goto cleanup;\n        if(step && (now_ms()>=RUN_LIMIT')
    s=replace(s,'            if(now-t>=5000)break;',
              '            if(pending.ping && sampler_collect())goto cleanup;\n            if(now-t>=5000){if(pending.ping || power_fault)goto cleanup;break;}')
    before=base.section(s,"            struct pollfd pollers[2]=", "        }\n    }\ncleanup:")
    s=replace(s,before,'''            struct pollfd pollers[3]={{release_socket,POLLIN,0},{ctl,POLLIN,0},
                                      {pending.ping?sampler_fd:-1,POLLIN,0}};
            int ms=(int)(5000-(now-t));
            if(pending.ping){
                if(now<pending.ping || now-pending.ping>=4000)goto cleanup;
                int remaining=(int)(4000-(now-pending.ping));
                if(ms>remaining)ms=remaining;
            }
            int n=poll(pollers,3,ms);
            if(n<0 || pollers[1].revents)goto cleanup;
            if(pending.ping && sampler_collect())goto cleanup;
            if(pollers[0].revents &&
               (pollers[0].revents!=POLLIN || request(&release)))goto cleanup;
''')
    s=replace(s,"cleanup:\n    ;","cleanup:\n    ;\n    int quiet=sampler_end()==0;")
    s=replace(s,"    if(idle_restore()){\n        /* No further pings", """    if(idle_restore() || !quiet || pending.ping || power_fault ||
       (health_checks && release<0) ||
       (release>=0 && (!in_window(previous,now_ms()) || now_ms()>=RUN_LIMIT))){
        close(release_socket);
#ifdef BACKUP_VM
        dprintf(2,"METER_PARK quiet=%d pending=%d fault=%u\\n",quiet,!!pending.ping,power_fault);
#endif
        /* No further pings""")
    s=replace(s,"    if(idle_publish(ctl))return 6;",
              "    if(pending.ping || power_fault || readings!=METER_SLOTS || idle_publish(ctl))return 6;")
    return s


def build_h0(out, fault=None):
    if not __debug__:
        raise ValueError("assertions required")
    base.checked(SESSION/"build.py",
        "9a400bb6327f5924593063be3627d2b7fbebc4990d04005e45c9529d5ba09267")
    root=base.OUT.resolve()
    if not out.is_relative_to(root) or out.exists():
        raise ValueError("fresh private directory required")
    os.umask(0o077)
    out.mkdir(mode=0o700,parents=True)
    original=base.cpu_source
    def draft(source, cpu, vm, owner):
        src=original(source,cpu,vm,owner)
        return integrate(src,vm,fault) if owner else src
    base.cpu_source=draft
    try:
        for vm in ([True] if fault else [True,False]):
            dest=out/("vm" if vm else "board")
            base.build(dest,vm,idle_mode="deep",performance="current",cpu="lan180")
            m=json.loads((dest/"build.json").read_bytes())
            if m["device_actions"] or m["sealed"] or m["cpu"]!="lan180":
                raise RuntimeError("unexpected build")
            print(dest.name,m["components"]["init"],flush=True)
    finally:
        base.cpu_source=original


if __name__=="__main__":
    if len(sys.argv) not in (2,3):
        raise SystemExit("new private directory, optional VM fixture stuck or hot")
    build_h0(Path(sys.argv[1]).resolve(),*sys.argv[2:])
