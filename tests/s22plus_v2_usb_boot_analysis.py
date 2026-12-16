"""FYG8 boot comparison from sealed inputs. Run with python3 -I -B.

No device transport. Guest time is inferred only on authenticated boots.
The ARM64 fake-bus check runs a source fragment, never the device executable.
"""
from hashlib import sha256
import errno
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parent))
from s22plus_v2_usb_history import OUT, SRC, pin, verify, read, station_timeline, x509
from s22plus_mainline_access_v1 import target, raw, endpoint
from s22plus_native_target_io_v3 import health_projection
import test_s22plus_max77705_route_h0 as model

EVENTS = OUT/"s22plus-v2-usb-debate-h0-20261216/host-events.json"
EVENTS_SHA = "147d141e66e9edbeed8f8d58a22424ff1556eb6c6a251b500713fc48cdcf0302"
INTEGRATED = ("bridge", "link")
STATION = ("station", "control", "readyfd", "reread")
NS = 10**9


def clock_bounds(proof, start, permit):
    """Every signed stamp is between the previous host record and this one.

    The host records before sending the permit or acknowledging a stage.
    The USB relay stamps the next frame after receiving that signal.
    Assume near-constant clock offset over the trace, allow ms truncation.
    """
    prev = permit["at"]
    lower, upper = [], []
    for event in proof["events"]:
        now = read(verify(event["ref"]))["at"]
        lower.append(prev - start - (event["ms"] + 1) * 10**6)
        upper.append(now - start - event["ms"] * 10**6)
        prev = now
    assert len(lower) == 27 and 0 < max(lower) <= min(upper)
    return [max(lower)/NS, min(upper)/NS]


def host_events(record, grant, start):
    paths = {"experiment": target.lane.CANDIDATE_TOPOLOGY, "original": target.lane.SOURCE_TOPOLOGY}
    result = []
    assert record["span_s"] == 160 and record["alignment_s"] < .010
    for row in record["events"]:
        assert row["_TRANSPORT"] == "kernel"
        assert sha256(str(UUID(row["_BOOT_ID"])).encode()).hexdigest() == grant["host_boot"]
        elapsed = (int(row["__MONOTONIC_TIMESTAMP"]) * 1000 - start) / NS
        assert 0 < elapsed < record["span_s"]
        label, = [k for k, v in paths.items()
                  if row["MESSAGE"].startswith("usb "+v.removeprefix("usb:")+": ")]
        kind, = [k for k, v in (("attach","New USB device found,"),("detach","USB disconnect,"))
                 if v in row["MESSAGE"]]
        result.append((elapsed,label,kind))
    assert result == sorted(result)
    return result


def timing():
    assert pin(EVENTS)["sha256"] == EVENTS_SHA
    records = read(EVENTS)
    assert set(records) == set(STATION) | set(INTEGRATED)
    results = {}
    common = None
    for study, record in records.items():
        closure = verify(record["closure"])
        c = read(closure)
        g = read(verify(c["grant"]))
        op = read(verify(c["operation"]))
        t = read(verify(c["task"]))
        item = read(verify(c["current_android_terminal"]))
        main = item["mainline"]
        assert record["grant"] == c["grant"] == op["grant"]
        assert c["task"] == op["task"] == g["task"] and t["N"] == op["N"]
        assert c["original_N_transfers_total"] == c["original_A_transfers_total"] == 1
        assert c["terminal_state"] == item["terminal_state"] == "ANDROID_CLOSED_HEALTHY"
        assert main["original_a_return_proved"] and not main["replay_authorized"]
        health = read(verify(read(verify(item["terminal_result"]))["health"]))
        assert health == health_projection(health["captures"], t["target"], t["A"])
        assert health["rooted_android_health"] and len(health["captures"]) == 7
        assert m4_name(study) in closure.parts
        v = read(verify(op["N"]["qualification"]))
        identity = [t["target"],t["lane"],t["A"],g["host_boot"]]
        for key in ("kernel", "dtb"):
            ref=v["runtime_sources"][key]
            verify(ref, maximum=128<<20)
            identity.append(ref["sha256"])
        if common is None:
            common = identity
        assert identity == common
        event, = [r for r in read(verify(c["canonical_timeline"]))["events"]
                  if r["event"] == "candidate_flash_done"]
        row = read(verify(event["journal"]))
        assert row["event"] == "step-complete" and row["data"]["step"] == "install-native-first"
        start = row["boottime_ns"]
        events = host_events(record,g,start)
        attached = [at for at,side,kind in events if side == "original" and kind == "attach"]
        guest = [(at,kind) for at,side,kind in events if side == "experiment"]
        result = dict(first_stock_attach_s=attached[0],guest_events=guest)
        folder = closure.parent/"operation-0001/io-mainline-evidence"
        if study in INTEGRATED:
            assert not guest and not main["authenticated_usb"] and main["status"]=="NO_PROOF"
            polls=sorted((folder/"network-W").glob("usb-*.capture.json"))
            assert len(polls)==117
            receipts=[r["receipt"] for r in read(verify(c["raw_captures"]))["captures"]]
            for poll in polls:
                assert pin(poll) in receipts
                handle=raw.load_handle(poll)
                assert endpoint(handle,dict(network=v["network"],candidate_id=v["ap"]["sha256"],port=v["port"])) is None
                assert json.loads(raw.read_stdout(handle,maximum=262144).splitlines()[1])["errno"]==errno.ENOENT
            obs = read(verify(main["automatic_recovery_observation"]))
            assert obs["status"] == "EXACT_DOWNLOAD_OBSERVED"
            result.update(absent=len(polls),download_verified_s=(obs["observed_ns"]-start)/NS)
        else:
            assert main["authenticated_usb"] and [k for _,k in guest]==["attach","detach"]
            station = folder/"station"
            permit=read(station/"consumed.json")
            cert=x509.load_pem_x509_certificate(verify(v["credentials"]["server.crt"]).read_bytes())
            hello = bytes.fromhex(permit["hello"])
            trace = station_timeline(station,v,main,permit,cert,hello,c)
            assert trace["packet_bytes"] == 164
            route = model.rec.decode(hello[140:972], before_client=True)
            assert route["route_writes"] == 1 and route["gate"] == "written"
            result.update(route_ms=route["write_ms"], dwell_ms=route["dwell_start_ms"],
                          configured_ms=next(x["t_ms"] for x in route["events"] if x["udc"]=="configured"),
                          route_io_errors=route["io_errors"])
            result.update(epoch_s=clock_bounds(main["observation"]["proof"],start,permit),
                          detach_to_stock_s=round(attached[0]-guest[1][0],9))
        results[study] = result
    return results


def m4_name(study):
    suffix = 2 if study in ("station","bridge") else 1
    return f"s22plus-v2-{study}-attended-h0-20261216-{suffix}"


def code_check(case, board, tmp):
    """Compare exact production ELF and a symbol-bearing copy. Never execute either."""
    guard = OUT/"s22plus-fyg8-v2-enroll-20261216/rebuild/guard/io.o"
    assert sha256(guard.read_bytes()).hexdigest()=="10915f529f7379bf3674006d1a5e811f83e8dbe7c67ba453bc9e9c523e9fafeb"
    owner = OUT/m4_name(case)/"task-1"
    task = read(verify(read(owner/"closed.json")["task"]))
    runtime = read(verify(task["N"]["qualification"]))["runtime_sources"]
    original = board/"init"
    assert sha256(original.read_bytes()).hexdigest()==runtime["init"]["sha256"]
    sources = [board/"init.c"] if case=="reread" else [board/"debian/service.c",board/"owner.c"]
    cc = ["aarch64-linux-gnu-gcc","-std=gnu11","-O2","-static","-ffunction-sections",
          "-fdata-sections","-Wl,--gc-sections","-Wall","-Werror","-Wno-unused-function",
          "-Wno-misleading-indentation","-I",SRC/"mainline/s22plus_root_handoff_h0/resident",
          "-I",SRC/"native-init",*sources,guard]
    exact, symbols = tmp/"exact", tmp/"symbols"
    subprocess.run([*cc,"-s","-o",exact],check=True)
    assert exact.read_bytes()==original.read_bytes()
    subprocess.run([*cc,"-o",symbols],check=True)
    def section(binary):
        # Always write to a disposable copy, never let objcopy rewrite a retained ELF.
        subprocess.run(["aarch64-linux-gnu-objcopy","--dump-section",f".text={tmp}/text",
                        binary,tmp/"copy"],check=True)
        return (tmp/"text").read_bytes()
    assert section(symbols)==section(exact)
    nm = subprocess.check_output(["aarch64-linux-gnu-nm","-n",symbols],text=True)
    flag = re.findall(r"^([0-9a-f]+) b w12_route_authorized$",nm,re.M)
    if case=="reread":
        assert not flag
        return "same ELF and text, no service flag"
    assert len(flag)==1
    # Instruction shape checked only for these frozen binaries.
    addr = int(flag[0],16)
    def body(name):
        text=subprocess.check_output(["aarch64-linux-gnu-objdump","-d","--disassemble="+name,symbols],text=True)
        return [" ".join(s.split()[2:]) for s in text.splitlines() if re.match(r"^\s*[a-f0-9]+:\s+[a-f0-9]{8}\s",s)]
    def hit(ops, key):
        i, = [i for i,s in enumerate(ops) if s==f"{key}, [x0, #{addr%4096}]"]
        page=f"adrp x0, {addr&~4095:x} "
        assert any(row.startswith(page) for row in ops[max(i-5,0):i])
        return i
    owner=body("w12_session")
    route=body("mx_route")
    store=hit(owner,"str w1")
    assert owner[store-1].startswith("mov w1, #0x1 ")
    load=hit(route,"ldr w1")
    assert route[load+3].startswith("cbz w1, ")
    assert route[load+4]==f"str wzr, [x0, #{addr%4096}]"
    return "same ELF and text, same flag for store, load and clear"


def fake_bus(board,tmp):
    """Run the extracted setup through usb() with a modelled bus and clock.

    Only the physical branch prologue is compiled. The normal USB function,
    credentials, listener, PID1, controller, power and recovery are absent.
    """
    header=(board/"board.inc").read_text()
    route=header[header.index("/* ---- rendered max77705-usb-route.h"):]
    fake=(model.SOURCE/"max77705_route_fake.c").read_text()
    source=(board/"owner.c").read_text()
    start=source.index("static int w12_session(void)")
    block=source[start:source.index('    int c=accept_peer("usb0"),pair[2];',start)]
    assert block.count("w12_route_authorized=1;")==1
    assert header.splitlines()[0]=="static int w12_route_authorized;"
    insert="\n".join([header.splitlines()[0],"static uint64_t deadline;",route,
        "static int usb(void){return 0;}",
        "#define clock_nanosleep(a,b,c,d) ((void)(c),0)",
        "#define now_ms() 32000ULL","#define recovery_platform_ready() 1",
        block,"    return 0;","}"])
    code=fake.replace('#include "max77705-usb-route.h"',insert).replace(
        "    mx_begin();\n    fake_ms = 2000;",
        "    if(w12_session() || !w12_route_authorized)return 95;\n    fake_ms = 2000;")
    assert code.count("w12_route_authorized=1;")==code.count("if(w12_session()")==1
    assert "#define MX_FAKE 1" in code
    cfile=tmp/"fixture.c"
    program=tmp/"fixture"
    cfile.write_text(code)
    subprocess.run(["aarch64-linux-gnu-gcc","-static","-O2","-std=gnu11","-Wall","-Werror",
                    "-Wno-unused-function",cfile,"-o",program],check=True)
    for case,(verdict,gate,count) in model.EXPECTED.items():
        line,raw_record=subprocess.check_output(["qemu-aarch64",program,case],text=True,timeout=5).splitlines()
        meta=dict(kv.split("=") for kv in line.split())
        result=model.rec.decode(bytes.fromhex(raw_record))
        assert meta["bad_writes"]=="0" and int(meta["route_bus_writes"])==result["route_writes"]==count
        assert result["gate"]==gate and model.rec.verdict(result)==verdict
    return len(model.EXPECTED), code


def combined_wait(board, tmp, code, peer):
    """Drive the integrated prologue and poll timeout through fake mx_tick.

    Keep the synthetic UDC disconnected after a successful mock bind. No
    physical adapter, configfs, host connection or reboot is simulated.
    """
    tick = "static void usb_tick(void){mx_tick();}"
    assert (board/"owner.c").read_text().count(tick) == 1
    start = code.index("    if(w12_session()")
    setup = code[:start].replace("#define now_ms() 32000ULL", "#define now_ms() fake_ms")
    poll = r"""
#include <poll.h>
static int no_data(struct pollfd *p, int n, int timeout) {
    if(n!=1 || timeout!=200 || fake_ms>120000)abort();
    fake_ms+=timeout;
    if(is("dwell_change") && fake_ms==33000)usbc[0x03]=1;
    return 0;
}
#define poll no_data
static int peer_wait(void) {
    int s=-1;
""" + peer + r"""
        abort();
    }
    return -1;
}
"""
    assert setup.count("int main(") == 1 and "#define now_ms() fake_ms" in setup
    code = setup.replace("int main(", tick+"\n"+poll+"\nint main(") + r"""
    fake_ms=32000;
    if(is("initial_read_error"))fail_status_until=32001;
    if(w12_session() || !w12_route_authorized || peer_wait()!=-1 ||
       fake_ms!=120000 || bad_writes || mx.route_writes!=route_bus_writes ||
       fake_udc!=MX_UDC_NOT_ATTACHED)return 95;
    printf("%d %d %d %u %llu\n",mx.adapter_status,mx.have_last,mx.gate,
           route_bus_writes,(unsigned long long)fake_ms);
}
"""
    source, exe = tmp/"combined.c", tmp/"combined"
    source.write_text(code)
    subprocess.run(["aarch64-linux-gnu-gcc","-static","-O2","-Wall","-Werror",
                    "-Wno-unused-function",source,"-o",exe], check=True)
    cases = {"no_identity": (3,0,0,0), "initial_read_error": (0,0,0,0),
             "dwell_change": (0,1,10,0), "stationary": (0,1,1,1)}
    results = {}
    for name, expected in cases.items():
        row = subprocess.check_output(["qemu-aarch64",exe,name],text=True,timeout=5)
        fields = tuple(map(int,row.split()))
        assert fields == (*expected,120000), (name, fields)
        results[name] = dict(fake_route_writes=fields[3], end_ms=fields[4])
    return results


def simulated_waits(board, tmp, fake):
    """Retain the two negative wait branches, substitute only synthetic inputs.

    No binding, controller or socket. This tests timing degeneracy, not the
    likelihood of encountering either path. Sleeping and polling cost exactly
    the requested duration, all other work is instantaneous.
    """
    header = (board/"board.inc").read_text()
    owner = (board/"owner.c").read_text()
    udc = header[header.index("static int usb(void) {"):header.index("    if(strcmp(udc,canary_udc))")]
    peer = owner[owner.index("    while(now_ms()<120000)", owner.index("static int accept_peer(")):]
    peer = peer[:peer.index("        struct sockaddr_in peer;")]
    assert header.count("#define MX_TICK_GUARD_MS 1000U") == 1
    assert owner.count("    deadline=120000;") == 1
    assert "if(usb())return 11;" in owner and "0,pair))return 12;" in owner
    code = r"""
#include <errno.h>
#include <limits.h>
#include <poll.h>
#include <stdint.h>
#include <time.h>
#include <stdio.h>
#include <stdlib.h>
static uint64_t ms, deadline=120000;
#define MX_TICK_GUARD_MS 1000U
static int missing, sleeps, polls, ticks;
static uint64_t now_ms(void) { return ms; }
static int one_entry(const char *path, char *out) { return missing; }
static int pause_for(struct timespec *t, void *unused) {
    if(t->tv_sec || t->tv_nsec!=10000000 || ++sleeps>9000)abort();
    ms+=t->tv_nsec/1000000;
    return 0;
}
static int no_data(struct pollfd *fds, int n, int timeout) {
    if(n!=1 || timeout!=200 || ++polls>450)abort();
    ms+=timeout;
    return 0;
}
static void usb_tick(void) { ticks++; }
#define nanosleep pause_for
#define poll no_data
""" + udc + r"""
    return 0;
}
static int peer_wait(void) {
    int s=-1;
""" + peer + r"""
        abort();
    }
    return -1;
}
int main(void) {
    ms=32000; missing=ENOENT;
    if(usb()!=ENOENT || ms!=120000 || sleeps!=8800)return 1;
    printf("%llu %d ",(unsigned long long)ms,sleeps);
    ms=32000; missing=EEXIST;
    if(usb()!=EEXIST || ms!=32000 || sleeps!=8800)return 2;
    printf("%llu ",(unsigned long long)ms);
    missing=0;
    if(usb() || peer_wait()!=-1 || ms!=120000 || polls!=440 || ticks!=435)return 3;
    printf("%llu %d %d\n",(unsigned long long)ms,polls,ticks);
}
"""
    source, executable = tmp/"waits.c", tmp/"waits"
    source.write_text(code)
    subprocess.run(["aarch64-linux-gnu-gcc","-static","-O2","-Wall","-Werror",
                    source,"-o",executable], check=True)
    row = subprocess.check_output(["qemu-aarch64",executable],text=True,timeout=5)
    result = dict(zip(("udc_missing_ms","sleeps","multiple_ms","no_peer_ms","polls","ticks"),
                    map(int,row.split()),strict=True))
    result["with_fake_bus"] = combined_wait(board, tmp, fake, peer)
    return result


def main():
    if not __debug__ or not sys.flags.isolated:
        raise SystemExit("run with python3 -I -B without optimization")
    os.umask(0o077)
    boards={k:OUT/f"s22plus-v2-{k}-qualification-20261216"/("02" if k=="bridge" else "01")/"build/board"
            for k in ("bridge","link","reread")}
    boards["pilot"]=OUT/"s22plus-soak-12h-h0-20261214/pilot/build/board"
    assert len({(boards[k]/"board.inc").read_bytes() for k in (*INTEGRATED,"pilot")})==1
    with TemporaryDirectory(dir=OUT) as scratch:
        tmp=Path(scratch)
        times = timing()
        elf = {k:code_check(k,d,tmp) for k,d in boards.items()}
        bus = {k:fake_bus(boards[k],tmp) for k in INTEGRATED}
        print(json.dumps(dict(timing=times,elf=elf,
                              simulated={k:bus[k][0] for k in INTEGRATED},
                              waits={k:simulated_waits(boards[k],tmp,bus[k][1]) for k in INTEGRATED},
                              device_actions=0),indent=2))


if __name__=="__main__":
    main()
