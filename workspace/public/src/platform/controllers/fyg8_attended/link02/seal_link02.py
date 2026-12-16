"""Seal the retained LINK_02 USB1 delivery from offline evidence. No parser launch or dispatch."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import package_link02 as package
from package_link02 import BASE, DEST, LINK, checks, usb_identity
from build_link02 import GO, sha
import qualify_link as prior
import s22plus_mainline_m4_v1 as m4
import s22plus_v2_attended_registry as registry
from s22plus_native_records_v3 import pin, publish, read, require, verify
from s22plus_wifi_odin_preflight_v1 import verify_evidence
from mainline.s22plus_installed_network_h0.lan import direct_route

ROOT = registry.ROOT
ORIGIN = LINK.parents[1]


def retain(name, value):
    path = DEST/name
    if not path.exists():
        return publish(path, value)
    require(read(path) == value, "different retained "+name)
    return pin(path)


def predecessor():
    parent = m4.LISTENER["listener-20261216-1"]
    base = ROOT/parent.owner/"task-1"
    ref = pin(base/"closed.json")
    require(ref["sha256"] == registry.LINK02_PARENT, "wrong predecessor")
    closed = read(verify(ref))
    task = read(verify(closed["task"]))
    terminal = read(verify(closed["current_android_terminal"]))
    health = read(verify(read(verify(terminal["terminal_result"]))["health"]))
    result = terminal["mainline"]
    proof = result["observation"]["proof"]
    require(task["N"] == m4.image_for(ROOT, parent) and closed["task"] == pin(base/"task.json")
            and closed["terminal_state"] == terminal["terminal_state"] == "ANDROID_CLOSED_HEALTHY"
            and closed["original_A_transfers_total"] == closed["original_N_transfers_total"] == 1
            and terminal["research_closed"] and result["original_a_return_proved"] and not result["replay_authorized"]
            and closed["scientific_status"] == result["status"] == "AUTHENTICATED_STATION_TRACE"
            and result["authenticated_usb"] and not proof["virtual"] and len(proof["events"]) == 27
            and proof["send_accepted"] and proof["packet_received"] and proof["next_unconfirmed"] is None
            and health["rooted_android_health"] and len(health["captures"]) == 7
            and health == prior.old.health_projection(health["captures"], task["target"], task["A"]),
            "incomplete LISTENER_01 closure")
    return ref, read(verify(task["N"]["qualification"]))


def lan_identity(last, donor, board):
    receipt = pin(DEST/"host-lan-b9tkr4ly/lan_plan.json")
    link = read(verify(receipt))
    plan = link["plan"]
    raw = checks.receiver.raw
    def output(key):
        handle = raw.load_handle(verify(link[key]))
        raw.require_success(handle)
        return raw.read_stdout(handle, maximum=262144)
    require(registry.address(json.loads(output("address")), plan) == (plan["ifindex"], link["mac"])
            and plan == last["lan_plan"] and donor["lan_plan"] == dict(plan, ifindex=donor["lan_plan"]["ifindex"])
            and all(link[k] == read(verify(donor["lan_identity"]))[k] for k in ("mac","station"))
            and '#define APT_HOST_IP "'+plan["host"].split("/")[0]+'"' in (board/"peer_constants.h").read_text(),
            "different on-link peer or adapter")
    direct_route(dict(station=link["station"], listening=True), plan, output("route"))
    prior.old.owner.require_wifi_interface(plan)
    return receipt, plan


def carrier_inputs(board, runtime, donor):
    carrier = package.checked(DEST/"carrier.json", "aab90414f43824c7957f9b54772a91ac3ea7c6e0272f113cc5991e14b9c1c536")
    ap = carrier["ap"]
    require(carrier["packaging"] == pin(HERE/"package_link02.py") and carrier["runtime_sources"] == runtime
            and carrier["qualification"] == pin(BASE/"qualification.json")
            and ap["sha256"] == read(ROOT/registry.LINK02_CATALOG)["ap"], "carrier drift")
    path = verify(ap, maximum=128 << 20)
    loader, placement, entry, packaged = [read(verify(p)) for p in carrier["loader"]]
    flashed = hashlib.sha256(usb_identity.unpack_boot(path.read_bytes())["kernel"]).hexdigest()
    require(packaged["copies"][0]["ap"] == ap and len(packaged["copies"]) == 2
            and all(verify(row["ap"], maximum=128 << 20) and row["ap"]["sha256"] == ap["sha256"]
                    for row in packaged["copies"])
            and all(x["device_actions"] == 0 for x in (loader, placement, entry, packaged))
            and entry["status"] == "PASS_H0_QEMU_ACTUAL_EXCEPTION_LEVELS" and len(entry["cases"]) == 3
            and placement["status"] == "PASS_H0_ACTUAL_ARM64_LOADER" and len(placement["cases"]) == 20
            and flashed == loader["loader"]["sha256"] == placement["loader_sha256"]
            == entry["loader_sha256"] == packaged["loader_sha256"]
            and packaged["qualification_sha256"] == carrier["loader"][1]["sha256"]
            and packaged["entry_vm_sha256"] == carrier["loader"][2]["sha256"], "loader tests or AP copies")
    odin = pin(DEST/"odin/result.json")
    evidence = read(verify(odin))
    verify_evidence(ROOT, ap, evidence)
    capture = verify(evidence["capture"])
    isolation = pin(capture.parent/"isolation.json")
    require(capture.parent.parent == DEST/"odin" and read(verify(isolation)) == read(ORIGIN/"odin/isolation.json")
            and read(capture)["argv0_name"] == "bwrap", "isolated parser identity")
    data = prior.old.prior.cycle.Cycle().inspect(dict(_ap=path, ap_sha256=ap["sha256"],
        **{"_"+k:Path(runtime[k]["path"]) for k in ("init","kernel","dtb","initramfs")}))
    ram = prior.old.unpack(verify(runtime["initramfs"], maximum=128 << 20).read_bytes())
    require(not data["payload"] and not data["binding"] and data["facts"]["boot_ramdisk"] == "RETAINED_BASE_RAMDISK"
            and len(data["entries"]) == len(ram) and {x["name"] for x in data["entries"]} == set(ram)
            and all((x["data"],x["mode"]) == ram[x["name"]][:2] for x in data["entries"]), "AP RAM contents")
    net = usb_identity.packaged_inputs(carrier, (board/"board.inc").read_text())
    usb_identity.require_match(donor["network"], net)
    identity = carrier["usb_identity"]
    require(net == carrier["network"] and identity["network_digest"] == registry.network_digest(net)
            and identity["header"] == pin(board/"board.inc") and identity["fields"] == sorted(net)
            and identity["positive"] == prior.replay(prior.old.prior.PREV, "network-W/usb-after-connect.capture.json", carrier, True)
            and identity["negative"] == prior.replay(prior.old.PREVIOUS, "station/network/usb-tls.capture.json", carrier, False),
            "wrong USB identity controls")
    return carrier, odin, isolation


def service_cases(donor, scratch):
    # The virtual USB1 service fixture is unchanged. Rebuild that fixture and
    # rederive the original interruption results without relabeling its image.
    previous = read(verify(donor["qualification"]))
    require(all(verify(p) for p in previous["input_sources"]), "USB1 inputs changed")
    vm = ORIGIN/"build/vm"
    os.environ.update(GOROOT=str(GO), GOCACHE=str(scratch/"gocache"), GOENV="off",
                      PATH=str(GO/"bin")+os.pathsep+os.environ["PATH"])
    prior.old.check_build(shutil.copytree(vm, scratch/"vm"), True)
    require(sha(vm/"transport") == sha(BASE/"link02/transport"), "different service transport")
    records, results = {}, {}
    for case in prior.CASES:
        records[case], results[case] = prior.unit(ORIGIN, case)
    require(previous["records"] == records and previous["results"] == results
            and set(records) == registry.OBS_CASES | set(registry.PREFIX), "USB1 case drift")
    return previous["input_sources"], records, results


def failure_cases(carrier, scratch):
    # Re-evaluate the two actual ARM64 failure logs with the current decoder.
    # Use the unchanged private captures for boot attribution and compare every byte.
    vm = checks.vm
    rx = checks.receiver
    ref = read(verify(carrier["qualification"]))["vm"]
    home = verify(ref).parent
    report = read(verify(ref))
    identity = rx.Identity.from_delivery(dict(binding=pin(home/"binding"), wifi_key=pin(home/"wifi_key"),
        runtime_sources=dict(initramfs=pin(home/"guest.cpio.gz", maximum=128 << 20))))
    require(report["owner"] == sha(BASE/"link02/owner.c") and report["guest"] == sha(home/"guest")
            and report["vm_image"] == identity.image and not report["authority"] and not report["device_actions"]
            and all(sha(home/name/"serial.log") == digest for name,digest in report["logs"].items()),
            "different diagnostic qualification")
    window = rx.Window(0, 2100*rx.SECOND, home/"closed.json")
    trials, captures = [], []
    for name, field in (("matrix","cases"), ("second","second")):
        dest = scratch/name
        dest.mkdir()
        rows = (home/name/"serial.log").read_bytes().splitlines()
        results, boot, rebuilt = vm.verify_matrix(dest, rows, identity, window)
        require(results == report[field], "changed failure matrix")
        original = {}
        for case, handle in rebuilt.items():
            path = home/name/"raw-captures"/handle.receipt_path.name
            old = rx.raw.load_handle(path)
            require(rx.raw.read_stdout(old, maximum=184) == rx.raw.read_stdout(handle, maximum=184)
                    and rx.raw.read_stderr(old, maximum=rx.SOURCE.size) == rx.raw.read_stderr(handle, maximum=rx.SOURCE.size),
                    "retained frame or source mismatch")
            original[case] = old
            captures.append(pin(path))
        trials.append((results, boot, original))
    require(vm.verify_multiboot(identity, window, *trials) == report["multiboot"], "boot attribution")
    return dict(matrix=ref, captures=captures, receiver=pin(HERE/"receiver.py"))


def seal():
    board, donor, _, _, runtime, _ = package.inputs()
    predecessor_ref, last = predecessor()
    carrier, odin, isolation = carrier_inputs(board, runtime, donor)
    lan, plan = lan_identity(last, donor, board)
    keys = BASE/"board/keys"
    credentials = {k:pin(keys/k) for k in ("client.crt","client.key","server.crt")}
    roles = prior.old.credentials(keys.parent)
    prior.old.tls_test(keys, credentials)
    prior.old.usb.contexts(roles)
    for role, refs in roles.items():
        prior.old.tls_test(keys/role, refs)
    require(all(ref["sha256"] != donor["credentials"][k]["sha256"] for k,ref in credentials.items())
            and all(pin(keys/name)["sha256"] != old[key]["sha256"] for old in (last, donor)
                    for name,key in (("binding","binding"), ("wifi.key","wifi_key"))), "reused identity")
    with tempfile.TemporaryDirectory(dir=DEST) as tmp:
        scratch = Path(tmp)
        failure = failure_cases(carrier, scratch)
        inputs, records, results = service_cases(donor, scratch)
    ap = carrier["ap"]
    image = dict(ap=ap, authority=False, physical=False, variant="SESSION", scope="unregistered H0 session candidate",
                 runtime={k:v for k,v in runtime.items() if k not in ("kernel","dtb","initramfs")},
                 **{k:runtime[k] for k in ("kernel","dtb","initramfs")})
    value = dict(schema=donor["schema"], variant="SESSION", steps=None, service_observer="SVO1", station_start="USB1",
                 ap=ap, member=prior.old.member_receipt(ap), image=retain("image.json", image), runtime_sources=runtime,
                 odin=odin, kernel=donor["kernel"], network=carrier["network"], port=carrier["port"], control_port=48479,
                 credentials=credentials, observed_keys=roles, binding=pin(keys/"binding"), wifi_key=pin(keys/"wifi.key"),
                 predecessor=predecessor_ref, idle_mode="deep", performance="current", lan_plan=plan, lan_identity=lan,
                 lan_seconds=180, lan_diagnostics="stages-1", authority=False, device_actions=0)
    prior.old.owner.keys(value)
    inputs += [pin(HERE/name) for name in ("build_link02.py","failure.inc","qualify_link02.py",
                                            "package_link02.py","seal_link02.py")]
    inputs += [pin(Path(checks.vm.__file__).resolve()), pin(checks.TESTS/"s22plus_v2_link02_guest.c"),
               pin(ROOT/"workspace/private/outputs/s22plus-v2-listener-qualification-20261216/01/odin_bwrap.py")]
    proof = dict(schema="USB1", status="H0_ONLY", authority=False, device_actions=0, ap=ap,
                 predecessor=predecessor_ref, loader=carrier["loader"][1:3], usb_identity=carrier["usb_identity"],
                 input_sources=inputs, lan_identity=lan, records=records, results=results, parser_isolation=isolation,
                 owner_source=pin(Path(prior.old.owner.__file__).resolve()), observer_source=pin(ROOT/registry.OBS_HOST),
                 start_source=pin(ROOT/registry.BRIDGE_HOST), service_origin=donor["qualification"],
                 link02_carrier=pin(DEST/"carrier.json"), link02_observer=[pin(ROOT/p) for p in registry.LINK02_OBSERVER],
                 link02_failure=failure)
    qualification = retain("qualification.json", proof)
    delivery = retain("delivery.json", dict(value, qualification=qualification, qemu=list(records.values())))
    print("USB1", len(records), "diagnostic frames", len(failure["captures"]))
    print("qualification", qualification["sha256"], "delivery", delivery["sha256"])


if __name__ == "__main__":
    seal()
