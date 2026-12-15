"""Read one sealed reference. Instrument branch markers in a TEMPORARY DISKLESS VM only, no transport."""
from pathlib import Path
import os,sys,hashlib,json
HERE=Path(__file__).resolve().parent
src=HERE.parent/"loss"
sys.path.insert(0,str(src))
from loss_build import guardian,vm,require
w=Path(sys.argv[1]).absolute()
require(__debug__ and w.resolve()==w and w.is_relative_to(vm.model.PRIOR),"fresh private VM output")
w.mkdir(mode=0o700)
c=(src/'probe.c').read_text()
source=guardian()
h=source[source.index("#define RETURN_SOCKET "):source.index("static int open_bound,")]
def edit(s,a,b):
 require(s.count(a)==1,a)
 return s.replace(a,b)
h=edit(h,(src/'interruption.inc').read_text(),(HERE/'eligibility.inc').read_text())
c=edit(c,'sizeof(*loss_stage)','sizeof(*loss_window)')
c=edit(c,'static int logfd,','static int mark;\nstatic int logfd,')
c=edit(c,'?93:95);','?(mark?mark:93):95);')
h=edit(h,'if (poll(p,2,(int)(1000-(now-before)))!=1 || p[0].revents ||','int pr=poll(p,2,(int)(1000-(now-before)));\n    if (pr==0)mark=94;\n    if (pr!=1 || p[0].revents ||')
h=edit(h,'if (!sample_current(&observer,timer)) break;', 'if (!sample_current(&observer,timer)) {if(!mark)mark=92; break;}')
h=edit(h,'if (who.pid!=1 || who.uid!=0) continue;',"""if (who.pid!=1 || who.uid!=0) continue;
        if(command=='D')mark=91;""")
c=edit(c,"CK(!m4_request_end(\"/control\",'D'));finish(93);","CK(!m4_request_end(\"/control\",'D'));finish(91);")
c=c.replace('CK(m4_start_return_owner()==0);finish(93);','CK(m4_start_return_owner()==0);finish(92);')
c=edit(c,'    finish(93);\n    uint64_t delay','    finish(94);\n    uint64_t delay')
anchor='    ready=0;write_meter("broken\\n");'
c=edit(c,anchor,r'''    for(int i=0;i<2;i++){
        write_meter("180000\n");
        CK(m4_start_return_owner()==0);
        usleep(1200000);
        CK(loss_after_seal()==1 && atomic_load(loss_stage)==LOSS_DROPPED);
        start=now_ms();
        usleep(50000);
        CK(!m4_request_end("/control",'D'));
        uint64_t queued=now_ms()-start;
        finish(94);
        delay=now_ms()-start;
        CK(queued>=49 && queued<300 && delay>=900 && delay<1700);
        dprintf(logfd,"D queued_ms=%llu poll_timeout_ms=%llu branch=94\n",(unsigned long long)queued,(unsigned long long)delay);
    }
    write_meter("180000\n");
    CK(m4_start_return_owner()==0);
    usleep(1200000);
    write_meter("90000\n");
    CK(!loss_after_seal() && atomic_load(loss_stage)==LOSS_ABORTED);
    finish(92);
    dprintf(logfd,"stale while armed aborted branch=92\n");
''' +anchor)
require('#define syscall intercept' in c and 'if(getpid()!=1) return 2;' in c and h.count('syscall(')==1,'VM intercept required')
(w/'owner.inc').write_text(h)
(w/'probe.c').write_text(c)
vm.model.compile_arm(w/'probe.c',w/'init')
lines=vm.model.system_vm(w,w/'init')
print('\n'.join(lines))
assert len(lines)==10 and lines[-3:]==['stale while armed aborted branch=92','unready refused','N9 end'] and sum('branch=94' in x for x in lines)==2
