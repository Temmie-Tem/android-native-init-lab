"""Exercise the exact short return loop with a slow VM-only module and intercepted resets."""
import json
import os
from pathlib import Path
import re
import sys

if __package__:
    from . import completion as build
else:
    import completion as build

model = build.model
HERE = build.HERE


def parse(lines):
    if (len(lines) != 7 or lines[:3] != ["N9 missing zero platform cutoff ok",
            "N9 fresh phase ok", "N9 blocked start"] or
            lines[-2:] != ["N9 error unchanged", "N9 end"]):
        raise ValueError(f"Incomplete guest checks: {lines[-4:]}")
    m = re.fullmatch(r"N9 stale age_ms=([0-9]+) polls=([0-9]+) max_ms=([0-9]+)", lines[3])
    if not m:
        raise ValueError("Missing stale transition")
    age, polls, worst = map(int,m.groups())
    if not (90000 <= age < 92000 and 150 <= polls <= 180 and worst < 1000):
        raise ValueError("Outside blocked-read envelope")
    delay = re.fullmatch(r"N9 observer blocked return_ms=([0-9]+)",lines[4])
    if not delay or not 990 <= int(delay[1]) < 2000:
        raise ValueError("Return owner stalled behind its observer")
    return dict(blocked_observer_return_ms=int(delay[1]), return_request_age_ms=age, observations=polls, max_observation_ms=worst)


def probe(root, out):
    if (not root.is_relative_to(model.PRIOR.resolve()) or
            not out.is_relative_to(model.PRIOR.resolve()) or out.exists()):
        raise ValueError("Expected private build and new private output directory")
    os.umask(0o077)
    out.mkdir(parents=True)
    data = json.loads((root/"objects.json").read_text())
    for name in ("completion.py","completed_sample.inc"):
        model.checked(HERE/name, data["inputs"][name])
    for name, key in (("guard/init","init"),("guard/io.o","io"),("meter/pc_service_power.ko","meter")):
        model.checked(root/name,data[key])
    owner = build.guardian_source()
    if owner != (root/"guard/io.c").read_text():
        raise ValueError("Owner source mismatch")
    src = model.checked(root/"meter/pc_service_power.c",
        "5360a1be9152c61818e761b6a749dd8e7087c827f15e0fb8672831e65b590cbd").decode()
    a = src.index("static atomic64_t completed_ms")
    (out/"fixture_attr.inc").write_text(src[a:src.index("\n#endif",a)]+"\n")
    preamble = "\n".join(line for line in owner.splitlines()
                         if line.startswith(("#define RETURN_SOCKET ", "#define M4_FALLBACK_MS ",
                                             "#define M4_LAST_RESET_MS ")))
    body = owner[owner.index("static int fresh_completion("):owner.index("static int return_armed;")]
    if body.count("syscall(SYS_reboot,") != 1:
        raise ValueError("Recheck intercept")
    (out/"fixture_owner.inc").write_text(preamble+"\n"+body)
    (out/"pc_service_power.c").write_bytes((HERE/"completion_fixture.c").read_bytes())
    (out/"Makefile").write_text("obj-m += pc_service_power.o\n")
    fixture = build.module(out,root/"kernel")
    (out/"probe.c").write_bytes((HERE/"completion_probe.c").read_bytes())
    model.compile_arm(out/"probe.c",out/"probe")
    metrics = parse(model.system_vm(out,out/"probe",fixture_module=fixture.read_bytes()))
    summary = dict(physical=False, authority=False, device_actions=0, reset_intercepted=True,
                   clock_offset_ms=180000, callback_sleep_ms=96000, kernel=build.digest(model.KERNEL),
                   fixture=build.digest(fixture), probe=build.digest(out/"probe"),
                   objects=build.digest(root/"objects.json"), serial=build.digest(out/"vm.log"), **metrics)
    (out/"completion-vm.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(metrics)


if __name__=="__main__":
    if len(sys.argv)!=3:
        raise SystemExit("Expected completion build and fresh probe directory")
    probe(*(Path(arg).resolve() for arg in sys.argv[1:]))
