"""Build one PID 1 from the archived 73 sources. No alternate reset mode."""
from pathlib import Path
import shutil
import subprocess
import sys

from server573 import HERE, FINAL, S5_INIT, s, check, SIX
sys.path.insert(0,str(HERE.parents[2]/'mainline/s22plus_canary_h0'))
from prepare import RDX, RDX_NODE


def render(out,src=FINAL,*,vm=False):
    out.mkdir(parents=True,exist_ok=True)
    for f in src.iterdir():
        if f.suffix in ('.c','.inc','.h'):
            shutil.copyfile(f,out/f.name)
    if not vm:
        s.base.compile_init(out,SIX)
        check('reproduce_73m',s.sha(out/'init'),S5_INIT)
        (out/'init').unlink()
    def edit(name,old,new,count=1):
        path=out/name
        data=path.read_text()
        check('anchor_'+name,data.count(old),count)
        path.write_text(data.replace(old,new))

    check('rdx_kib',(RDX[1]-RDX[0])//1024,177152)
    (out/'rdx_bounds.h').write_text(f'#define K_RDX_START {RDX[0]}ULL\n#define K_RDX_END {RDX[1]}ULL\n'
        f'#define K_REG "/sys/firmware/devicetree/base{RDX_NODE}/reg"\n')
    shutil.copyfile(HERE/'server573k.inc',out/'server573k.inc')
    edit('init.c','#include "boot.inc"','#include "boot.inc"\n#include "server573k.inc"')
    edit('init.c','    s4_setup();','    int valid_profile=k_profile("/identity/service");\n    s4_setup();')
    edit('init.c','if(!begin_watchdog() || !early_console())',
         'if(!begin_watchdog() || !early_console() || !valid_profile)')
    edit('init.c','    acm_note("usb-peer",1);','    acm_note("usb-peer",1);\n    k_reservation(K_REG,"/proc/iomem");')
    # Keep the original full-size shared array. Change only timed users.
    for name,n in [('board_live.inc',10),('radio_wire.inc',4),('server5_health.inc',1)]:
        edit(name,'SOAK_DURATION','service_seconds',n)
    horizon=1800 if vm else SIX
    for name,extra,count in [('init.c',160,1),('watchdog.inc',160,1),('guardian_prefix.inc',220,1),
                             ('guardian_prefix.inc',225,1),('board_live.inc',149,2),('radio_wire.inc',149,1)]:
        suffix='ULL' if name in ('watchdog.inc','guardian_prefix.inc') else ''
        edit(name,str((horizon+extra)*1000)+suffix,f'K_BOUND({extra})',count)
    edit('ram_guard.h',f'epoch+{horizon+220}*NS_S','epoch+(service_seconds+220ULL)*NS_S')
    # Only the four acknowledged progress milestones from restart2.
    edit('route.inc','static int pre_route(void)','static void progressed(void);\nstatic int pre_route(void)')
    edit('route.inc','!=2)_exit(82);','''!=2)_exit(82);
            if (strchr("rpih",*p)) {
                progressed();
                acm_note("station-step",(int)(p-completed+1));
            }''')
    if not vm:
        compile_init(out,False)


def compile_init(out,vm):
    flags=['-DSTATION_VM','-DBACKUP_VM','-DCANARY_H0_VM'] if vm else []
    s.base.compile_init(out,SIX,flags)
    info=subprocess.check_output(['file',out/'init'],text=True)
    check('aarch64_static','ARM aarch64' in info and 'statically linked' in info)
    print('static AArch64',s.sha(out/'init'),flush=True)
