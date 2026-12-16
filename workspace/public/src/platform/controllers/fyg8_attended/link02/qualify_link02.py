"""Offline only. No registration, candidate packaging, grants or hardware observers."""
import difflib
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
TESTS = HERE.parents[6]/"tests"
sys.path[:0] = [str(HERE), str(TESTS)]
import build_link02 as build
from build_link02 import LINK, SRC, GUARD, RAM, RENEW, SOURCES, only, part, sha, require
from s22plus_native_records_v3 import pin, publish, read
import receiver
import s22plus_v2_link02_vm as vm


def source_check(board):
    # Reverse the complete allowed prologue edits independently of render().
    src = (LINK/"owner.c").read_text()
    new = (board/"owner.c").read_text()
    require(sha(LINK/"owner.c") == "2da10b028447019295a0f29ba15766b927918491e7bd938a7df2ad5783fad8c5"
            and sha(LINK/"board.inc") == "533c397a2ea77f3459393fe12c4266b35801c5b351e5d9b2dd3638d97c2dcefd",
            "LINK_01 owner drift")
    block = part(new, "/* LINK_02.", "static int w12_session(void)")
    restored = only(new, block, "")
    restored = only(restored, "    deadline=90000;", "    deadline=120000;")
    restored = only(restored, "while(now_ms()<90000)", "while(now_ms()<120000)")
    restored = only(restored, "    int usb_errno=usb();\n    if(usb_errno)return link02_failure(11,usb_errno);",
                    "    if(usb())return 11;")
    restored = only(restored, "    if(c==-1)return link02_failure(12,0);\n", "")
    require(restored == src and new == build.render(src)
            and all(sha(board/n) == sha(LINK/n) for n in SOURCES if n != "owner.c"), "unlisted edit")
    require("apt_call" not in block and "send(7," not in part(block, "static void diag_send", "static void diag_mark")
            and block.count("sendto(") == 1 and '"/network/fw"' in block and '"/run/net/fw"' not in block,
            "diagnostic scope")
    diff = "".join(difflib.unified_diff(src.splitlines(True), new.splitlines(True),
                                       "LINK_01/owner.c", "LINK_02/owner.c"))
    require(diff == (board.parent/"owner.diff").read_text(), "different diff")
    require("#define MX_TICK_GUARD_MS 1000U" in (board/"board.inc").read_text()
            and "deadline-tick>=MX_TICK_GUARD_MS" in new and new.count(">=120000") == 4
            and "ts.Sec >= 120" in (board/"transport.go").read_text(), "deadline drift")
    host = SRC/"scripts/revalidation/s22plus_v2_service_start.py"
    worker = SRC/"mainline/s22plus_wdt_h0/watchdog_owner.py"
    require(sha(host) == "f04209bdc3e75249f8fd062b607de4247171f3f9742efc50f8374f5dcc277844"
            and sha(worker) == "04c0e04a85801670ac8d1134859a1577d1ebadaed760ddd3f74f6e3ef78bf88e",
            "unchanged stage consumer and worker required")
    for t in range(89001):
        require((120000-t >= 1000) == (90000-t >= 1000) and t < 90000, "different tick")
    return dict(last_common_tick_ms=89000, diff=pin(board.parent/"owner.diff"),
                host_stages=pin(host), watchdog_owner=pin(worker))


def archive_check(board):
    meta = read(board/"build.json")
    require(not meta["authority"] and not meta["device_actions"] and not meta["sealed"]
            and sha(GUARD) == meta["guard"] == "10915f529f7379bf3674006d1a5e811f83e8dbe7c67ba453bc9e9c523e9fafeb"
            and meta["inputs"] == {n: sha(HERE/n) for n in ("build_link02.py", "failure.inc")}
            and meta["components"] == {n: sha(board/n) for n in SOURCES+("init", "transport", "init.cpio.gz")}
            and sha(board/"init") == sha(board/"init-repeat"), "build provenance")
    old = LINK/"init.cpio.gz"
    candidate = board/"init.cpio.gz"
    require(sha(old) == RAM == meta["link01"], "original RAM")
    before, after = [build.service.unpack(p.read_bytes()) for p in (old, candidate)]
    changes = RENEW | {"init"}
    require(before.keys() == after.keys() and {k for k in before if before[k] != after[k]} == changes
            and all(before[k][1:] == after[k][1:] for k in changes)
            and all(after[k][0] == (board/k).read_bytes() for k in ("init", "transport"))
            and "network/virtio-model" not in after, "RAM member scope")
    keys = board.parent/"board/keys"
    for k in RENEW:
        source = build.service.MEMBERS.get(k) or k.split("/")[1].replace("-", "/", 1)
        require(after[k][0] == (keys/source).read_bytes(), "wrong fresh member")
    image = pin(candidate, maximum=128 << 20)
    identity = receiver.Identity.from_delivery(dict(runtime_sources=dict(initramfs=image),
                                                    binding=pin(keys/"binding"), wifi_key=pin(keys/"wifi.key")))
    require(identity.image == image["sha256"], "different image")
    return dict(image=image, members=sorted(changes), build=pin(board/"build.json"))


def main():
    board = build.create()
    evidence = dict(sources=source_check(board), archive=archive_check(board))
    print("PASS source and RAM scope", flush=True)
    tests = TESTS/"test_s22plus_v2_link02.py"
    subprocess.run([sys.executable, "-I", "-B", tests], check=True, timeout=40)
    home = vm.run(board)
    files = [Path(__file__), HERE/"receiver.py", tests, Path(vm.__file__), TESTS/"s22plus_v2_link02_guest.c"]
    publish(board.parent/"qualification.json", dict(**evidence, scripts=[pin(p) for p in files],
            vm=pin(home/"result.json"), authority=False, device_actions=0, status="H0_ONLY"))
    print("PASS H0_ONLY", board.parent.name)


if __name__ == "__main__":
    main()
