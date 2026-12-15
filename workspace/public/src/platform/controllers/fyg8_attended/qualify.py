"""FYG8 pilot 01, cold admission inputs only. Does not issue or open a grant."""
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = Path.cwd().resolve()
SRC = ROOT/"workspace/public/src"
SOAK = SRC/"mainline/s22plus_soak_h0"
READER = SRC/"platform/targets/s22plus_fyg8"
OUT = ROOT/"workspace/private/outputs"
PREVIOUS = OUT/"s22plus-autonomous-run-h0-20261214-32/task-1"
PILOT = OUT/"s22plus-soak-12h-h0-20261214/pilot"
PROOF = OUT/"s22plus-fyg8-v2-enroll-20261216"
PACKET = OUT/"s22plus-fyg8-v2-prep-20261216/pilot-01/packet.json"
sys.path[:0] = list(map(str, (SRC, SRC/"scripts/revalidation", SOAK, SRC/"mainline/s22plus_wdt_h0/session")))
from s22plus_native_records_v3 import pin, publish, read, require, verify
from s22plus_mainline_base_v1 import member_receipt
from s22plus_mainline_backup_v1 import tls_context
from s22plus_native_target_io_v3 import health_projection
from mainline.s22plus_wdt_h0 import watchdog_owner as watcher
from twelve import registry
import completion_service_vm

CLOSED = "e5e5c30cf6a8cef2388a527171bfb854b9428101bf0fa8835960f770f7447f08"
PLAN = "0eaf51286e4e1d124fddce334a1a1022a61e2e83cefe82ec102bfcecdbf72a2b"
AP = "1651d9e3cdf196ceb5f63466e78531974cadef8f91e001d5414cade3eaa88433"
METER = "pc-power/pc_service_power.ko"


def tls_test(keys, credentials):
    """Mutual TLS identity and key check over a local Unix socket pair."""
    client, _ = tls_context(dict(credentials=credentials))
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.minimum_version = server.maximum_version = ssl.TLSVersion.TLSv1_3
    server.verify_mode = ssl.CERT_REQUIRED
    server.load_verify_locations(cafile=keys/"client.crt")
    server.load_cert_chain(keys/"server.crt", keys/"server.key")

    def exchange(ctx, raw, as_server, peer):
        raw.settimeout(5)
        with ctx.wrap_socket(raw, server_side=as_server) as conn:
            expected = ssl.PEM_cert_to_DER_cert((keys/peer).read_text())
            require(conn.version() == "TLSv1.3" and conn.getpeercert(binary_form=True) == expected,
                    "wrong TLS peer")
            conn.sendall(b"B" if as_server else b"A")
            require(conn.recv(1) == (b"A" if as_server else b"B"), "local exchange failed")

    left, right = socket.socketpair()
    with left, right, ThreadPoolExecutor(max_workers=1) as pool:
        job = pool.submit(exchange, server, right, True, "client.crt")
        exchange(client, left, False, "server.crt")
        job.result(timeout=6)


def prior():
    receipt = pin(PREVIOUS/"closed.json")
    require(receipt["sha256"] == CLOSED, "predecessor mismatch")
    closed = read(verify(receipt))
    terminal = read(verify(closed["current_android_terminal"]))
    task = read(verify(closed["task"]))
    health = read(verify(read(verify(terminal["terminal_result"]))["health"]))
    require(closed["task"] == pin(PREVIOUS/"task.json") and
            closed["terminal_state"] == terminal["terminal_state"] == "ANDROID_CLOSED_HEALTHY"
            and terminal["research_closed"] is True and terminal["mainline"]["original_a_return_proved"] is True
            and closed["original_A_transfers_total"] == closed["original_N_transfers_total"] == 1
            and health == health_projection(health["captures"], task["target"], task["A"])
            and health["rooted_android_health"] is True, "original return does not rederive")
    prior_delivery = read(verify(task["N"]["qualification"]))
    require(prior_delivery["ap"] == task["N"]["ap"] and prior_delivery["lan_seconds"] == 610,
            "wrong predecessor delivery")
    return receipt, prior_delivery


def inspect():
    require(__debug__ and pin(PACKET)["sha256"] == PLAN, "wrong packet")
    result = json.loads(subprocess.check_output([sys.executable, "-I", "-B", READER, "verify", "pilot-01"],
                                               cwd=ROOT, timeout=90))
    require(result["state"] == "PREPARED_UNAUTHORIZED" and result["packet"] == PLAN
            and result["physical_actions"] == 0 and result["authority"] is False, "wrong V2 preparation")
    predecessor, old = prior()
    board = PILOT/"build/board"
    image = read(board/"image.json")
    match = registry.match("pilot")
    require(image["ap"]["sha256"] == match["ap"] == AP and match["seconds"] == 180
            and match["cpu"] == "lan180" and match["profile"] == "check", "wrong board")
    vm = completion_service_vm.verify(PILOT/"build")
    require(vm["normal"]["done"] and vm["normal"]["lan_s"] == 170 and
            vm["service-stop"]["stopped"] == 1 and vm["service-stop"]["done"] is False
            and not vm["physical"] and vm["device_actions"] == 0, "return rehearsal")
    runtime = dict(image["runtime"], **{k: image[k] for k in ("dtb", "kernel", "initramfs")})
    before = old["runtime_sources"]
    require(set(runtime) == set(before) and
            {k for k in runtime if runtime[k]["sha256"] != before[k]["sha256"]} == {"init", METER, "initramfs"},
            "unexpected change to the sustained profile")
    for ref in runtime.values():
        verify(ref, maximum=128 << 20)
    verify(old["kernel"]["config"])
    rebuilt = PROOF/"rebuild"
    originals = read(rebuilt/"objects.json")
    require(originals["stage"] == "H0_ONLY" and originals["cpu"] == "lan180" and
            originals["reproduced"][-1] == before[METER]["sha256"] and
            originals["inputs"] == {f:pin(SOAK/f)["sha256"] for f in ("completion.py", "completed_sample.inc")},
            "wrong build inputs")
    for role, field, local in (("init", "init", "guard/init"), (METER, "meter", "meter/pc_service_power.ko")):
        require(runtime[role]["sha256"] == originals[field] == pin(rebuilt/local)["sha256"],
                "rebuilt bytes do not match pilot")
    scope = PILOT.parent/"local-scope-2/pilot"
    audit = read(scope/"scope.json")
    require(audit["ap"] == AP and audit["profile"] == "lan180" and
            audit["components"] == read(board/"build.json")["components"] and
            all(pin(scope/k, maximum=16 << 20)["sha256"] == row["copy"]
                for k, row in audit["inputs"].items()), "source review packet changed")
    for name, local in (("io.c", rebuilt/"guard/io.c"), ("meter/pc_service_power.c", rebuilt/"meter/pc_service_power.c"),
                        ("owner.c", board/"owner.c"), ("service.c", board/"debian/service.c")):
        require(pin(local)["sha256"] == audit["inputs"][name]["sha256"], "wrong source provenance")
    keys = board/"keys"
    creds = {n: pin(keys/n) for n in ("client.crt", "client.key", "server.crt")}
    require(all(r["sha256"] != old["credentials"][k]["sha256"] for k,r in creds.items()) and
            all(pin(keys/k)["sha256"] != old[k.replace(".", "_")]["sha256"] for k in ("binding", "wifi.key")),
            "previous credentials reused")
    tls_test(keys, creds)
    watcher.require_wifi_interface(old["lan_plan"])
    results = [pin(PILOT/"build"/x/"result.json") for x in ("normal", "service-stop")]
    proof = dict(schema="fyg8-v2-pilot-offline-qualification-1", packet=pin(PACKET), predecessor=predecessor,
                 profile=match, vm=vm, rebuild=pin(rebuilt/"objects.json"),
                 review_inputs=pin(scope/"scope.json"), program=pin(Path(__file__).resolve()), tls="LOCAL_TLS13_MUTUAL",
                 qemu=results, device_actions=0, authority=False)
    data = dict(schema="s22plus-mainline-watchdog-delivery-v1", variant="SESSION", steps=None,
                ap=image["ap"], member=member_receipt(image["ap"]), odin=pin(PILOT/"odin/result.json"),
                image=pin(board/"image.json"), runtime_sources=runtime, credentials=creds,
                wifi_key=pin(keys/"wifi.key"), binding=pin(keys/"binding"), qemu=results,
                predecessor=predecessor, idle_mode="deep", performance="current", lan_seconds=180,
                device_actions=0, authority=False,
                **{k:old[k] for k in ("kernel","lan_plan","network","port","control_port")})
    watcher.keys(data)
    return proof, data


if __name__ == "__main__":
    os.umask(0o077)
    proof, data = inspect()
    require(sys.argv[1:] in ([], ["--seal"]), "unsupported operation")
    if sys.argv[1:]:
        ref = publish(PROOF/"qualification.json", proof)
        receipt = publish(PROOF/"delivery.json", dict(data, qualification=ref))
        print("H0 delivery", receipt["sha256"])
    else:
        print("H0 only", proof["profile"]["profile"], proof["tls"], len(proof["profile"]["modules"]))
