"""One worker for the handover module and the PCI adapter."""
from pathlib import Path
import shutil

import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"diskroot"))
import pair_build
import slot_build
from profiles import MODEL, STAYS
from s1 import BOARD, only, sha, require

HERE = Path(__file__).resolve().parent


def specialize(out, profile, vm):
    spec = STAYS[profile]
    worker = out/'worker.inc'
    c = slot_build.specialize(out, profile, worker.read_text(), vm, working=spec)
    for name in ('working.inc','replay.inc'):
        shutil.copyfile(HERE/name, out/name)
    c = f'''#define S7_CUT {int(spec.job==7)}
#define S7_MAP_BASE {MODEL.map_base}
#define RESERVE_BLOCKS {MODEL.reserve_blocks}
#define RESERVE_FLUSHES {MODEL.reserve_flushes}
#define SLOT_BLOCK_LIMIT {spec.blocks}
#define SLOT_FLUSH_LIMIT {MODEL.flushes}
''' + c
    c = only(c, 'if ((rc=census_map(part_fd,&plan,proof.before))) return fault(9,rc);',
             'if ((rc=census_map(part_fd,&plan,proof.before))) return problem("initial_map",rc,0);')
    c = only(c, '    emit_record();\n    acm_note', '    s7_finish();\n    emit_record();\n    acm_note')
    c = only(c,'    proof.rc=s2_snapshot();', """    proof.rc=s2_snapshot();
    if (life->slot_heat) {
        uint64_t elapsed=now_ms()-life->heat_at;
        acm_note("heat-close-ms",(int)elapsed);
        if (!proof.rc && elapsed>=S4_DRAIN_MS)
            proof.rc=problem("cpu_drain_ms",elapsed,S4_DRAIN_MS);
    }""")
    worker.write_text(c)
    path = out/'census.inc'
    t = only(path.read_text(),'!fs1_superblock(buf+', '!s7_super(buf+')
    t = only(t,'!l2_clean(fd,p,1)', '!s7_before(fd,p)')
    path.write_text('#include "replay.inc"\n'+t)
    path = out/'operate.inc'
    t = only(path.read_text(), '#include "service.inc"', '#include "working.inc"\n#include "runtime.inc"')
    # No noload mount of a journal requiring replay. Opening the window
    # still needs the original identity, GPT, live permit and drained LU.
    t = only(t,'else if (pass!=3 && space_for_job(root)) rc=EIO;', '')
    a = t.index('    if (memcmp(proof.before')
    b = t.index('    int end=window',a)
    path.write_text(t[:a]+'''    if ((rc=read_inventory())) return rc;
    if (!s7_replay) {
        if ((rc=fingerprints())) return fault(11,rc);
        if ((rc=l2_run(L2_VERIFY,whole_fd,part_fd,&plan))) return fault(16,rc);
        if ((rc=run_pass(1))) return rc;
        if (!l2_clean(part_fd,&plan,1)) return fault(50,EUCLEAN);
    }
    if (!l2_identity(whole_fd,part_fd,&plan)) return fault(69,ESTALE);
    _Alignas(FS1_BLOCK) uint8_t first[FS1_BLOCK];
    if (pread(part_fd,first,sizeof first,0)!=sizeof first ||
        memcmp(first,plan.first,sizeof first) || !s7_before(part_fd,&plan))
        return problem("revalidate",0,1);
    proof.phase=4;
    rc=window(L2_BEGIN);
    if (!rc) rc=window(L2_RESERVE);
    if (!rc) rc=run_pass(2);
''' + t[b:])
    require(sha(slot_build.ROOT/'inventory')==slot_build.PLAN,'inventory pin')


def vm_include(out, seed, profile):
    import json
    pair_build.reader(out,True)
    facts = json.loads((seed/'fixture.json').read_text())
    facts['map_sha256'] = (seed/'map').read_text()
    pair_build.bindings(out, facts, (seed/'nonce').read_bytes())
    specialize(out, profile, True)
    shutil.copyfile(HERE/'vm_runtime.inc',out/'runtime.inc')
    init = (BOARD/'init.c').read_text()
    phase = (BOARD/'phase_peer.h').read_text()
    code = '''#include "s22plus_fyg8_max77705_result_parser.inc.c"
#include <sys/sysmacros.h>
#include <stdatomic.h>
static uint8_t apt_key[32];
static void helper(pid_t parent){EQ(getppid(),parent);}
static void acm_note(const char *label,int n){dprintf(2,"NOTE %s=%d\\n",label,n);}
static struct {
    uint64_t health,last_cpu,last_ping,gauge_end,lan,usb,epoch;
    int armed,permitted,done,stopped,failed,returning,battery,peak;
    _Atomic int slot_state,slot_stop,slot_utc,slot_heat;
    _Atomic uint64_t heat_at;
} state,*life=&state;
static int fresh(uint64_t old,uint64_t now,uint64_t limit){
    return old && now>=old && now-old<limit;
}
static uint64_t now_ms(void){
    state.health=state.last_cpu=state.last_ping=state.gauge_end=state.lan=state.usb=ms();
    return state.health;
}
'''
    code += phase[phase.index('static void apt_sha'):phase.index('static int apt_call_observed')]
    code += init[init.index('static int fixed_bytes'):init.index('static int address_matches')]
    (out/'storage.inc').write_text(code+'\n#include "worker.inc"\n')


def board_runtime(out):
    import route
    path = out/'init.c'
    marker='    if (load_once("/nft_limit.ko")) return 22;'
    modules=''.join(f'    if (load_once("/{mod}.ko")) return 22;\n' for mod in (*route.NAT,'veth'))
    path.write_text(only(path.read_text(),marker,modules+marker))
    key_runtime(out)
    require('heat_close(m.current.cpu_mc)' in (out/'board_live.inc').read_text() and
            'S4_ACTIVE_STOP S4_CPU_STOP_MC' in (out/'meter.h').read_text(),
            'thermal stop not bound')


def key_runtime(out):
    src=slot_build.SLOTS
    session=(src/'session.inc').read_text()
    keys=(src/'operators.inc').read_text()
    keys=keys[:keys.index('static void slot_status')]+keys[keys.index('static int sign_operators'):]
    # Bootstrap an independent operator list. Never rewrite the old
    # server6 list or let it authenticate as the C list.
    keys=keys.replace('server6.keys','server7.keys').replace('S6KEYS01','S7KEYS01')
    keys=only(keys,'#define S6_RAM "/debian/slot/"','#define S6_RAM "/debian/slot/view/"')
    keys=only(keys,'#define S6_CTL S6_RAM "enroll"','#define S6_CTL "/debian/slot/enroll"')
    # StrictModes checks the path as seen from the guest user namespace.
    keys=only(keys,' && !fchmod(fd,0644);',f' && !fchown(fd,{MODEL.map_base},{MODEL.map_base}) && !fchmod(fd,0644);')
    keys=only(keys,'    slot_status("disk ready");','')
    broker=session[session.index('static int broker_socket'):session.index('static int mount_view')]
    broker=only(broker,'chmod(name,0666)','chmod(name,0600)')
    (out/'keys.inc').write_text('static int fresh_pair;\n'+broker+keys)
    shutil.copyfile(HERE/'board_runtime.inc',out/'runtime.inc')


if __name__ == '__main__':
    work, source = (Path(p) for p in sys.argv[1:3])
    home = slot_build.PRIVATE
    require(work.parent==home/'home-server' and work.resolve()==work and work.name.startswith('run-') and
            source.parent==home/'diskroot4' and source.name.startswith('s3-vm-'),'private VM paths')
    vm_include(work,source,sys.argv[3])
    if sys.argv[4]=='station':
        key_runtime(work)
        shutil.copyfile(HERE/'thermal_vm.inc',work/'thermal_vm.inc')
        shutil.copyfile(slot_build.SLOTS/'thermal.inc',work/'thermal.inc')
        # Only advance the manager clock to the cut-off. All kernel,
        # guardian and storage timestamps remain the actual monotonic time.
        runtime=work/'runtime.inc'
        runtime.write_text(only(runtime.read_text(), 'if (!closed && now+180000',
            'if (!access("/simulate_late",F_OK)) now=finish-180000;\n        if (!closed && now+180000'))
