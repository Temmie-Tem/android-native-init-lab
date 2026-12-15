"""Seal a private, non-executable study packet and reproduce it from original evidence."""
from pathlib import Path
import secrets
import tempfile
from lab.files import encode, fingerprint, label, load, lock, mkdir, publish, put, read, require, sha
import archive
import images
import sensors
import terminal
import virt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
OUTPUTS = ROOT/"workspace/private/outputs"
HOME = OUTPUTS/"s22plus-platform-v2"
PILOT = OUTPUTS/"s22plus-soak-12h-h0-20261214/pilot"
STORE = OUTPUTS/"s22plus-fyg8-v2-prep-20261216"
VM = STORE/"vm"
NEEDS = ["qualified_attended_profile", "controller_registration", "fresh_identity_and_health",
         "saved_single_operation_approval_and_attendance"]


def dependencies():
    return {str(p.relative_to(HERE.parents[1])): sha(load(p))
            for folder in (HERE, HERE.parents[1]/"v2/lab")
            for p in sorted(folder.iterdir()) if p.suffix in (".py", ".h", ".c", ".json")}


def collect(vm):
    before = dependencies()
    suite = VM/label(vm)
    summary = virt.replay(HOME, suite)
    require(encode(summary) == load(suite/"verified.json"), "VM summary changed")
    with tempfile.TemporaryDirectory() as scratch:
        compiled = virt.build(Path(scratch))
        require(sha(compiled) == summary["guest_sha256"] and
                sha(load(Path(scratch)/"meter.o")) == summary["object_sha256"], "reader build drift")
    table = sensors.calibration(load(PILOT/"build/board/pc_power_calibration.h"))
    history = [archive.replay(OUTPUTS, i, table) for i in (11, 25, 26, 27, 28, 29, 30, 31, 32)]
    past = history[-1]
    require(all(h.original == past.original and h.binding == past.binding for h in history),
            "cross-device or changed original")
    echoed = terminal.observe(STORE/"observation.json", past, ROOT)
    profile, native, stock = images.check(PILOT, past.original)
    fixture = read(PILOT/"build/normal/idle.json")
    reference = sensors.decode(bytes.fromhex(fixture["raw"]), 180, fixture["steps"], table)
    require(before == dependencies(), "sources changed during preparation")
    evidence = dict(reader_vm=summary, archived=[h.result for h in history],
                    historical_status=echoed, retained_pilot_vm=reference)
    plan = dict(schema="s22plus-fyg8-v2-attended-study-1", state="PREPARED_UNAUTHORIZED",
                target=archive.TARGET, binding=fingerprint(past.binding), vm=vm, versions=before,
                transport="UNREGISTERED", device_authority=False, device_actions=0, missing=NEEDS,
                scope="host L1 consumer with retained native producer", profile=profile,
                seconds=180, operations=1, mode="attended", calibration=sensors.CAL_SHA,
                evidence=fingerprint(evidence), reader_object=summary["object_sha256"])
    return plan, evidence, native, stock


def stage(name, vm):
    directory = STORE/label(name)
    with lock(STORE):
        require(not directory.exists(), "already reserved")
        plan, evidence, native, stock = collect(vm)
        mkdir(directory)
        # Keep the two immutable APs in a private, non-controller layout.
        put(directory/"N.ap", native)
        put(directory/"A.ap", stock)
        publish(directory/"evidence.json", evidence)
        publish(directory/"packet.json", dict(name=name, nonce=secrets.token_hex(16), plan=plan))
    return verify(name)


def verify(name):
    directory = STORE/label(name)
    packet = read(directory/"packet.json")
    require(set(packet) == {"name", "nonce", "plan"} and packet["name"] == name and
            len(packet["nonce"]) == 32 and bytes.fromhex(packet["nonce"]).hex() == packet["nonce"],
            "packet identity")
    plan, evidence, native, stock = collect(packet["plan"]["vm"])
    require(encode(packet["plan"]) == encode(plan) and
            load(directory/"evidence.json") == encode(evidence) and
            load(directory/"N.ap", images.SIZE) == native and load(directory/"A.ap", images.SIZE) == stock,
            "staged material changed")
    return dict(name=name, packet=fingerprint(packet), state=plan["state"], vm=plan["vm"],
                target=plan["target"], physical_actions=0, authority=False,
                transport=plan["transport"], missing=plan["missing"])


def short_report(name):
    status = verify(name)
    data = read(STORE/name/"evidence.json")
    full = data["reader_vm"]["cases"]["full"]
    rows = []
    for case in data["archived"]:
        values = case["measurement"]
        row = dict(ordinal=case["ordinal"], health=case["health_captures"],
                   original_return_ms=case["return_ms"], science=case["science"],
                   automatic_a_dispatch=case["a_dispatched_automatically"])
        if values:
            row.update(duration_ms=values["duration_ms"], peak_deci_c=max(values["zone_peaks_deci_c"]),
                       max_gap_ms=values["max_gap_ms"], scans=values["scans"],
                       battery_deci_c=[s["deci_c"] for s in values["battery"]])
        rows.append(row)
    return dict(preparation=status, synthetic_vm=full, historical_only=rows)
