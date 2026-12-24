"""Build only a diskless test guest using the pinned restart2 VM fixture."""
import os
from pathlib import Path
import runpy
import shutil
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'restart_trials'
sys.path.insert(0,str(BASE))
trial=runpy.run_path(str(BASE/'build.py'))
check=trial['check']


def render(folder,vm,stall,restart2):
    check('vm_only',(vm,stall,restart2),(True,False,True))
    trial['render'](folder,vm,stall,restart2)

    def edit(file,old,new):
        path=folder/file
        data=path.read_text()
        check('fixture_'+file,data.count(old),1)
        path.write_text(data.replace(old,new))

    guard='board_guard.inc'
    live='board_live.inc'
    edit(guard,'struct life {','struct life {\n    _Atomic uint64_t test_end, test_start;')
    shutil.copyfile(HERE/'fixture.inc',folder/'fixture.inc')
    edit(guard,'#include "server4_diag.inc"','#include "server4_diag.inc"\n#include "fixture.inc"')
    edit('init.c','trial_log("rescue",1,120);','if (!continuation()) return 8;')
    # Reuse the reviewed stall trial's late-bite interlock on the middle boot.
    shutil.copyfile(BASE/'inhibit.inc',folder/'inhibit.inc')
    edit(guard,'static void return_owner','#include "inhibit.inc"\nstatic void return_owner')
    edit('download.inc','    if (now_ms()>=limit+5000','    inhibit_late_download();\n    if (now_ms()>=limit+5000')
    edit('download.inc',' _exit(73);',' _exit(73);\n    inhibit_late_download();')
    edit(guard,'s4_due("guard_ping_ms",t,w.ping_ms,15000)',
         's4_due("guard_ping_ms",t,w.ping_ms,life->withheld && life->withheld==w.ping_ms ? 38000 : 15000)')
    edit(guard,'        if (active) {','''        uint64_t end=life->test_end;
        if (end && s4_due("total_ms",t,0,end)) break;
        if (active) {''')
    edit(live,'if (!trial_route && now>=start+120000) {\n            trial_log("rescue_end",now-start,120000);',
         '''if (!trial_route && now>=life->test_end) {
            trial_log("total_ms",now,life->test_end);''')
    edit(live,'trial_after_feed(start,&m);','''if (life->test_start==2 && now_ms()-start>=45000) {
                if (!within_limits(&m,NULL) || !guardian_alive() ||
                    !s4_fresh("bite_feed",previous,now_ms(),1000) ||
                    !s4_expect(life->panel_bytes!=0,"panel_bytes") ||
                    !s4_expect(life->test_end>now_ms()+140000,"bite_budget"))
                    stop_armed(93);
                life->withheld=previous;
                trial_log("withhold",previous,32000);
            } else trial_after_feed(start,&m);''')


if __name__=='__main__':
    os.umask(0o077)
    trial['s'].paths('solo1-h0')
    prepare=trial['prepare']
    prepare.__globals__['render']=render
    prepare('restart2',True)
