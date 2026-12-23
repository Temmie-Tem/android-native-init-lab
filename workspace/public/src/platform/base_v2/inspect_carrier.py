"""Run only the mechanical classes against the offline, unregistered AP.

This does not enroll a SESSION candidate or issue any authority. The
undecidable classes go to the independent attended execution reviewer.
"""
import os
from provision import DEST, EARLY, read, verify, pin, publish, require
from external import MAIN, prior, LIMIT
from provision import sk, build
import s22plus_autonomous_cycle_v1 as cycle


def inspect():
    ref=pin(DEST/"carrier/carrier.json")
    carrier=read(verify(ref))
    # Exact unchanged SK02 userspace binaries with generic /dev/block/
    # or /sys/block/ strings. List individually for the mandatory reachable
    # storage review. Nothing exempts new, changed or additional files.
    names=("network/busybox","network/lib/libc.so.6","network/lib/libsystemd.so.0")
    previous=prior()["runtime_sources"]["initramfs"]
    old=sk.unpack(verify(previous,maximum=LIMIT).read_bytes())
    slots={k:dict(sha256=build.sha(old[k][0])) for k in names}
    manifest=dict(schema=cycle.CANDIDATE_SCHEMA,candidate_id="BV2-30M" if EARLY else "BV2-12H",steps=None,
        ap=carrier["ap"]["path"],ap_sha256=carrier["ap"]["sha256"],
        **{k:v["path"] for k,v in carrier["runtime_sources"].items() if k!="transport"})
    harness=cycle.Cycle(MAIN)
    scan=DEST/"inspection"
    if not scan.exists():
        scan.mkdir(mode=0o700)
        raw=publish(scan/cycle.MANIFEST,manifest)
        publish(scan/"mechanical.json",dict(authority=False,device_actions=0,carrier=ref,
                manifest=raw,report=harness.denycheck(scan)))
    initial=pin(scan/"mechanical.json")
    first=read(verify(initial))
    hits=next(c["findings"] for c in first["report"]["classes"] if c["name"]=="block_references")
    require(first["carrier"]==ref and read(verify(first["manifest"]))==manifest and len(hits)==3 and
            {h["file"]:dict(sha256=h["sha256"]) for h in hits}==slots,"unexpected block references")
    folder=DEST/"review-inputs"
    folder.mkdir(mode=0o700)
    receipt=publish(folder/cycle.MANIFEST,dict(manifest,reviewed_files=slots))
    data=harness.inspect(harness.manifest(folder))
    report=harness.denycheck(folder,inspection=data)
    publish(folder/"mechanical.json",dict(authority=False,device_actions=0,carrier=ref,
                                           manifest=receipt,report=report,initial=initial,previous=previous))
    print("failed",report["failed"],"unknown",len(report["unknown_modules"]))
    for c in report["classes"]:
        if c["findings"]:
            print(c["name"],len(c["findings"]))
    require(not report["failed"],"mechanical check failed")


if __name__=="__main__":
    os.umask(0o077)
    inspect()
