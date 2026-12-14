"""ARM64 virtual-time terminal tests. Intercept before any platform operation."""
import contextlib
import hashlib
import json
from pathlib import Path
import subprocess
import sys

if __package__:
    from . import accelerate, build_long as build, evidence, plan, wire
else:
    import accelerate
    import build_long as build
    import evidence
    import plan
    import wire

require=wire.require
# Mode, boot milliseconds, acknowledgement, timers, early retired, D seen, slot, outcome.
CASES=[
    ("release",43350000,1,2,1,1,720,0),
    ("no-release",43399000,1,2,1,0,720,0),
    ("last-missing",43339000,1,2,1,0,719,0),
    ("observer-stall",43301000,1,2,1,0,719,0),
    ("future-sample",43300000,1,2,1,0,719,0),
    *((name,165000,0,1,0,0,0,0) for name in
      ("channel-closed","no-B","wrong-parent","other-coordinator","not-root","truncated","late-request")),
    ("arm-failed",109000,0,1,0,0,0,0),
    ("shadow-mismatch",109000,0,2,0,0,0,0),
    ("retire-failed",109000,0,2,0,0,0,0),
    ("ack-loss",109000,0,2,1,0,0,0),
    ("fresh-to-alarm",43420000,1,2,1,0,720,0),
    ("platform-unavailable",43350000,1,2,1,1,720,73),
    ("last-deadline",43425000,1,2,1,0,720,73)
]


def fragment(src):
    def part(start,end):
        return src[src.index(start):src.index(end,src.index(start))]
    defines=part("#define SOAK_EARLY_MS","static int return_message")
    fresh=part("static int fresh_completion","static void observe_completions")
    observe=part("static int sample_current","/* Isolated prototype.")
    # The isolated observer is modeled as already started. Its poll/read
    # and sample age checks are retained, with no file or process creation.
    observe=build.change(observe,part("    if (*channel<0) {",'    if (send(*channel,"T"'),"")
    credential=part('#include "guard.h"',"static void return_owner")
    loop=part("    pid_t coordinator=0;","    syscall(SYS_reboot")
    loop=build.change(loop,"_exit(73);","return 73;")
    text=defines+fresh+observe+credential+"""
static int simulate(void)
{
    struct deadline_pair arms={0};
    int fd=PARENT,observer=OBSERVER;
    if (!start_pair(&arms,SOAK_EARLY_MS*NS_MS,M4_FALLBACK_MS*NS_MS)) return 72;
"""+loop+"""
    return 0;
}
"""
    require(not any(x in text for x in ("syscall","reboot","fork(","/sys/","_exit(")),"unmodeled endpoint")
    return text


def validate(lines):
    require(len(lines)==len(CASES)+1 and lines[-1]=="N9 end","unfinished simulation")
    results=[]
    for i,(ref,line) in enumerate(zip(CASES,lines[:-1],strict=True)):
        tag,index,at,ack,n,retired,d,slot,count,rc,error=line.split()
        values=tuple(map(int,(at,ack,n,retired,d,slot,rc)))
        require((tag,index,error)==("S12",str(i),"0") and values==ref[1:],"guardian case "+ref[0]+": "+line)
        require((int(count)>43000)==bool(int(ack)),"incorrect sample observation count")
        results.append(dict(case=ref[0],at_ms=int(at),handoff=bool(int(ack)),timers=int(n),
                            d_seen=bool(int(d)),last_sample=int(slot),reads=int(count),
                            outcome="intercept" if rc=="0" else "no-request"))
    return results


def run(out):
    p=plan.Plan("full")
    require(__debug__ and out.parent==build.ROOT.resolve() and not out.exists(),"new private H0 output only")
    obj=build.ROOT/"objects2"
    src=build.checked(obj/"io.c","35e4b4f7d987a521e2878caee8196833a54bf1b221bd3b3bbc1bb495b40fce31").decode()
    require(src==build.guardian(p),"guardian source changed")
    header=build.checked(obj/"guard.h","8327097843c2435428f2d9bb305035bdf00acea34e9269da32d42151273d285b")
    require(header==(plan.HERE.parent/"guard.h").read_bytes(),"different timer implementation")
    raw=build.checked(build.ROOT/"accel1/actor.bin","dee3df904bfad4835274363cffc41ba2f8672bba8c3d48d34c65f700069f7981")
    trace=evidence.trace(raw,p,accelerate.STEPS,accelerate.calibration())
    stamps=[row[1] for row in trace["meters"]]
    require(len(stamps)==721 and stamps[-1]==43308005,"different final gauge")
    out.mkdir(mode=0o700)
    (out/"samples.inc").write_text("static const unsigned stamps[]={"+",".join(map(str,stamps))+"};\n")
    (out/"guard.h").write_bytes(header)
    (out/"logic.inc").write_text(fragment(src))
    file=out/"probe.c"
    file.write_bytes((plan.HERE/"guardian_probe.c").read_bytes())
    exe=out/"probe"
    with contextlib.redirect_stdout(sys.stderr):
        build.model.compile_arm(file,exe,strict=False)
    lines=subprocess.check_output(["qemu-aarch64",exe],text=True,timeout=40).splitlines()
    checks=validate(lines)
    require(build.model.system_vm(out,exe)==lines,"ARM64 VM outcomes differ")
    return dict(physical=False,authority=False,device_actions=0,clock="modeled",same_system_vm=True,
                source=hashlib.sha256(src.encode()).hexdigest(),cases=checks)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).resolve()),indent=2))
