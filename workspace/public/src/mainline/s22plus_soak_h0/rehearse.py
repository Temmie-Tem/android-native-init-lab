"""Offline S22+ nine-hour design study. Never reads or controls a handset.

From the checkout root use python3 <this file> NEW_OUTPUT_DIRECTORY.
Requires the retained VM kernel, emulator and intercepted guardian fixture.
"""
import csv
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
PRIVATE = HERE.parents[3] / "private"
PRIOR = PRIVATE / "outputs"
VIRT = PRIVATE / "tools/qemu-arm64-10.2.1/root"
EMULATOR = VIRT / "usr/bin/qemu-system-aarch64"
KERNEL = PRIOR / "s22plus-performance-h0-20261214/kernel/arch/arm64/boot/Image"
GUARD = PRIOR / "s22plus-pc-day-h0-20261207/day-guardian"
TARGET = 32400
WORK = TARGET + 10
FALLBACK = 32620
LAST_RESET = FALLBACK + 5
PROPOSED_LIMIT = 35100
RESERVE = 680
NORMAL_COST = 240 + 120 + LAST_RESET + 105 + RESERVE
FAULT_COST = NORMAL_COST + 32 + 120 + 825


def checked(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Fixture changed: {path.name}")
    return data


def compile_arm(source, output, strict=True):
    warnings = ["-Wall", "-Wextra", "-Werror"] if strict else []
    subprocess.run(["aarch64-linux-gnu-gcc", "-static", "-O2", *warnings, source,
                    "-o", output], check=True, timeout=40)
    result = subprocess.check_output(["file", "-b", output], text=True)
    if "ARM aarch64" not in result or "statically linked" not in result:
        raise ValueError("Unexpected guest binary")
    print(result.strip())


def initrd(binary, *, fixture_module=None):
    # This kernel forces tty0. Open the emulator's PL011 explicitly.
    # No host device node is created. The archive includes no storage drivers.
    archive = bytearray()
    entries = [("fixture-console", 0o20600, 204, 64, b""),
               ("init", 0o100755, 0, 0, binary),
               ("TRAILER!!!", 0, 0, 0, b"")]
    if fixture_module is not None:
        entries[-1:-1] = [("sys", 0o40755, 0, 0, b""),
                          ("control", 0o40700, 0, 0, b""),
                          ("fixture.ko", 0o100400, 0, 0, fixture_module)]
    for i, (name, mode, major, minor, data) in enumerate(entries, 1):
        header = (i, mode, 0, 0, 1, 0, len(data), 0, 0, major, minor, len(name)+1, 0)
        archive.extend(b"070701" + b"".join(b"%08x" % x for x in header))
        archive.extend(name.encode() + b"\x00")
        archive.extend(bytes(-len(archive) % 4))
        archive.extend(data)
        archive.extend(bytes(-len(archive) % 4))
    return gzip.compress(bytes(archive), mtime=0)


def system_vm(tmp, binary, *, fixture_module=None):
    checked(KERNEL, "3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c")
    checked(EMULATOR, "15d18809121fe6237c9170a5d820cc44196942d1df2df0dad0c5d8cd6154b35e")
    ram = tmp / "fixture.cpio.gz"
    ram.write_bytes(initrd(binary.read_bytes(), fixture_module=fixture_module))
    output = tmp / "vm.log"
    argv = [EMULATOR, "-machine", "virt,gic-version=3,virtualization=on",
            "-cpu", "cortex-a76", "-smp", "2", "-m", "512", "-nodefaults",
            "-nic", "none", "-display", "none", "-monitor", "none", "-no-reboot",
            "-serial", "stdio", "-kernel", KERNEL, "-initrd", ram]
    env = {"LD_LIBRARY_PATH": str(VIRT / "usr/lib/x86_64-linux-gnu"), "LANG": "C"}
    with output.open("xb") as stream:
        proc = subprocess.Popen(argv, stdout=stream, stderr=subprocess.STDOUT,
                                env=env, stdin=subprocess.DEVNULL)
        try:
            until = time.monotonic() + (145 if fixture_module is not None else 40)
            while time.monotonic() < until and proc.poll() is None:
                lines = output.read_bytes().splitlines()
                if lines and lines[-1] == b"N9 end":
                    return [line.decode("ascii") for line in lines]
                time.sleep(.1)
            raise RuntimeError("Incomplete VM serial trace: " + repr(output.read_bytes()[-180:]))
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait(timeout=5)


FIELDS = ("boot_label", "guest_ms", "service_ms", "acks", "scans", "gauges",
          "cpu_points", "health_ticks", "modeled_bodies", "modeled_bytes")
CASES = (
    ("steady", "MODEL_COMPLETE"), ("start_105s", "ADMISSION"),
    ("start_cpu_45C", "SENSOR"), ("start_battery_35C", "BATTERY"),
    ("lease_short_1ms", "ADMISSION"), ("last_scan_70C", "SENSOR"),
    ("last_battery_38C", "BATTERY"), ("stale_battery", "STALE_METER"),
    ("scanner_stall", "WORKER_EXPIRED"), ("control_lost", "CONTROL_LOST"),
    ("last_get_missing", "HTTP"), ("changed_boot", "NEW_BOOT"),
    ("legacy_byte_wrap", "STEP"), ("legacy_row_limit", "LOG_FULL"),
    ("late_storage_seal", "UNSEALED"), ("bad_sensor", "SENSOR"),
    ("start_104950ms", "MODEL_COMPLETE"),
)


def expected(second):
    """Independently count all events through this checkpoint, inclusive."""
    cpu = max(0, min(second - 16, WORK))
    bodies = min(TARGET * 4, max(0, 4 * (second - 21) + 1))
    scans = min(max(0, 5 * (second-10) + 1), 5 * (WORK+6) + 1)
    return (41, (64 + second)*1000, second*1000, second//5+1, scans, second//60+1,
            cpu//10 + int(second >= 16), min(WORK, cpu+1) if second >= 16 else 0,
            bodies, bodies*65536)


def reconstruct(lines):
    seconds = [*range(0, WORK+32, 60), WORK+32]
    trailer = [f"N9 case {i} {status}" for i, (_, status) in enumerate(CASES)] + ["N9 end"]
    if lines[len(seconds):] != trailer:
        raise ValueError("Unexpected completion, failure case, or extra record")
    points = []
    for line, t in zip(lines[:len(seconds)], seconds, strict=True):
        fields = line.split()
        if fields[:2] != ["N9", "point"] or tuple(map(int, fields[2:])) != expected(t):
            raise ValueError(f"Wrong epoch, discontinuity or counter at {t}")
        points.append(dict(zip(FIELDS, expected(t), strict=True)))
    return points


def guardian(tmp):
    """Use only the archived reset-intercepting simulator. No live I/O."""
    code = checked(GUARD / "model.c",
                   "a6ee9cf1bd66a65ccce8a5ad8f2e82f08f3d047a1df6f3023193472eac25281a")
    prior = checked(GUARD / "io.c",
                    "4ff888116ff22e479ef32c1e4fe21466b0bd9c4668ecd332df3aa720f4e22b9d")
    body = prior[prior.index(b"static int day_sample_current"):
                 prior.index(b"\nstatic int return_armed;")]
    if body not in code or b"#define syscall reset" not in code:
        raise ValueError("Guardian interception or source differs")
    # Code under test is unchanged. Only the model's two absolute times move.
    source, exe = tmp / "guardian.c", tmp / "guardian"
    for old, seconds in [(b"86620000", FALLBACK), (b"86625000", LAST_RESET)]:
        if code.count(old) != 1:
            raise ValueError("Ambiguous simulator timing")
        code = code.replace(old, str(seconds*1000).encode())
    source.write_bytes(code)
    compile_arm(source, exe, strict=False)
    # Inputs: sequence, simulated now, sample time, sensor mode, platform, UID.
    vectors = [
        ("missing_startup", "", 1000, 0, 2, 1, 0, 165000),
        ("fresh_until_cutoff", "B", 1000, 60000, 1, 1, 0, 32620000),
        ("midpoint_stale", "B", 16240000, 16239000, 0, 1, 0, 16329000),
        ("malformed", "B", 166000, 0, 3, 1, 0, 166000),
        ("future", "B", 166000, 166001, 0, 1, 0, 166000),
        ("sensor_disappears", "B", 32464000, 32463000, 2, 1, 0, 32464000),
        ("timely_release", "BD", 32522000, 32464000, 0, 1, 0, 32522000),
        ("untrusted_sender", "BD", 32522000, 32464000, 0, 1, 1000, 32554000),
        ("stale_at_release", "BD", 32554000, 32464000, 0, 1, 0, 32554000),
        ("unavailable_platform", "", 166000, 0, 2, 0, 0, None),
        ("last_reset_limit", "", 32625000, 0, 2, 1, 0, None),
    ]
    results = []
    for name, seq, now, last, mode, ready, uid, at in vectors:
        r = subprocess.run(["qemu-aarch64", exe, seq, *map(str, (now, last, mode, ready, uid))],
                           timeout=8, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if r.returncode != (73 if at is None else 11) or r.stdout.strip() != (
                "" if at is None else str(at)):
            raise ValueError(f"Unexpected intercepted guardian outcome in {name}")
        results.append(dict(case=name, intercepted_ms=at, rc=r.returncode))
    return results


def margin_seconds(total, elapsed, grant_remaining):
    """Planning only. Positive margin must remain at departure, including a late reset."""
    if not all(type(x) is int and x >= 0 for x in (total, elapsed, grant_remaining)):
        raise ValueError("Invalid time")
    return min(total-elapsed, grant_remaining) - FAULT_COST


# In-memory ordering study. These names have no connection to a device driver.
HANDOFF = ("consume", "confirm_guards", "arm_long", "verify_long", "retire_short", "work")


def check_order(order):
    """Find the first unsafe prefix of one proposed handoff, or return None."""
    if sorted(order) != sorted(HANDOFF):
        raise ValueError("Missing or duplicated stage")
    seen = set()
    for stage in order:
        seen.add(stage)
        short = "retire_short" not in seen
        long = "arm_long" in seen
        if not short and not long:
            return "no_timer"
        if "confirm_guards" in seen and "consume" not in seen:
            return "unbound_confirmation"
        if long and "confirm_guards" not in seen:
            return "unconfirmed_protection"
        if "verify_long" in seen and not long:
            return "false_readback"
        if not short and "verify_long" not in seen:
            return "unverified_timer"
        if "work" in seen and short:
            return "early_work"
    return None


def interruptions():
    """Lose the controller immediately before or after each modeled event.

    The last confirmed state and an arm with unknown completion are distinct.
    Reboot always discards volatile state. No new work is modeled on re-entry.
    """
    orders = list(itertools.permutations(HANDOFF))
    safe = [o for o in orders if check_order(o) is None]
    if safe != [HANDOFF]:
        raise ValueError("Unexpected handoff ordering")
    cuts = []
    for index in range(len(HANDOFF)+1):
        seen = HANDOFF[:index]
        deadlines = []
        if "retire_short" not in seen:
            deadlines.append(825)
        if "verify_long" in seen:
            deadlines.append(LAST_RESET)
        if not deadlines:
            raise ValueError("No confirmed fallback")
        cuts.append(dict(after=seen[-1] if seen else "before",
                         consumed="consume" in seen,
                         confirmed_reset_bound_s=min(deadlines)))
    return dict(orders=len(orders), rejected=len(orders)-len(safe),
                acceptable_order=HANDOFF, modeled_cuts=cuts)


def tail_model(*, reboots=0, boot_permits=1, resets_at_s=LAST_RESET, host=True,
               a_intent=False, android_ok=False, b_sealed=True, disarmed=True):
    """Classify a synthetic tail. There is no transport or new permit here.

    Assume a consumed experiment and at most one late unplanned restart.
    A transfer intent with no proof is ambiguous, never a reason to resend.
    """
    if not host or reboots not in (0, 1) or boot_permits != 1:
        return "PARK"
    if not 0 <= resets_at_s <= LAST_RESET:
        return "PARK"
    tail = resets_at_s + (32 + 120 + 825 if reboots else 0)
    if 240 + 120 + tail + 105 + RESERVE >= PROPOSED_LIMIT:
        return "PARK"
    if not a_intent:
        return "PARK" if android_ok else "ORIGINAL_RETURN_UNPROVEN"
    if not android_ok:
        return "NO_REPLAY"
    if reboots or not b_sealed or not disarmed:
        return "RECOVERED_INCOMPLETE"
    return "NORMAL_TAIL_ONLY"


TAIL_CASES = {
    "single_healthy_tail": (dict(a_intent=True, android_ok=True), "NORMAL_TAIL_ONLY"),
    "late_reset": (dict(reboots=1, a_intent=True, android_ok=True), "RECOVERED_INCOMPLETE"),
    "unexpected_regrant": (dict(reboots=1, boot_permits=2), "PARK"),
    "reboot_loop": (dict(reboots=2), "PARK"),
    "host_lost": (dict(host=False), "PARK"),
    "past_deadline": (dict(resets_at_s=LAST_RESET+1), "PARK"),
    "missing_transfer": (dict(), "ORIGINAL_RETURN_UNPROVEN"),
    "no_intent_but_healthy": (dict(android_ok=True), "PARK"),
    "unknown_after_intent": (dict(a_intent=True), "NO_REPLAY"),
    "no_seal": (dict(a_intent=True, android_ok=True, b_sealed=False), "RECOVERED_INCOMPLETE"),
    "no_disarm": (dict(a_intent=True, android_ok=True, disarmed=False), "RECOVERED_INCOMPLETE"),
}


def main(destination):
    if destination.exists():
        raise FileExistsError(destination)
    tails = {}
    for name, (fixture, result) in TAIL_CASES.items():
        tails[name] = tail_model(**fixture)
        if tails[name] != result:
            raise ValueError("Unexpected modeled return classification")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        exe = tmp / "init"
        compile_arm(HERE / "trace.c", exe)
        arm = subprocess.check_output(["qemu-aarch64", exe], timeout=15, text=True).splitlines()
        system = system_vm(tmp, exe)
        points = reconstruct(system)
        if system != arm:
            raise ValueError("System and user ARM64 models disagree")
        guard_cases = guardian(tmp)
    summary = dict(scope="S22+ FYG8 H0 synthetic clock only", physical=False,
                   elapsed_nine_hours=False, device_actions=0, network_requests=0,
                   authority=False, candidate_created=False, scheduled=False,
                   handoff=interruptions(), previous_limit_s=2100, proposed_only_s=PROPOSED_LIMIT,
                   normal_cost_s=NORMAL_COST, late_reset_cost_s=FAULT_COST,
                   proposal_margin_s=margin_seconds(PROPOSED_LIMIT, 0, PROPOSED_LIMIT),
                   control_points=len(points), final=points[-1],
                   synthetic_work_s=WORK, synthetic_window_s=TARGET,
                   model_cases=dict(CASES), guardian_cases=guard_cases, tail_cases=tails,
                   trace_sha256=hashlib.sha256("\n".join(system).encode()).hexdigest())
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    with (destination / "points.csv").open("x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(points)
    (destination / "serial.txt").write_text("\n".join(system)+"\n")
    (destination / "model.json").write_text(json.dumps(summary, indent=2)+"\n")
    print("Offline only", len(CASES), "system cases,", len(guard_cases), "guardian cases")
    print(points[-1])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Expected a new output folder")
    main(Path(sys.argv[1]))
