"""Private FYG8 L1 RAM overlays on the two pinned offline L0 fixtures."""
from ipaddress import IPv4Address, IPv4Network
import os
import re
import shutil
import subprocess
import sys

import build_l0 as l0
from build_l0 import HERE, ROOT, SRC, SK, PRIVATE, DTB, sk, build, only, require, sha, read, pin, publish

RETAINED = ROOT.parent / "android-native-init-lab-basev2/workspace/private/outputs" / l0.HOME.name
HOME = l0.HOME / "integrated-kernel"
KERNEL = (RETAINED/"integrated-kernel" if ROOT.name == "android-native-init-lab" else HOME)/"kernel"
L1_IMAGE_SHA = "feb2fb3f88c2f1b0e38363ce73b608104b591364488ff06b2df58e2a8eb0e39d"
if os.environ.get("BV2_ACM") == "1":
    KERNEL = sk.OUT/"acm/kernel"
IMAGE = KERNEL/"arch/arm64/boot/Image"
L0 = l0.HOME
LIB = PRIVATE / "analysis/s22plus-wifi-20261129/followup/dhcp-reprobe/dns-libs"
LIBS = ("libnftables.so.1", "libnftnl.so.11", "libmnl.so.0", "libjansson.so.4",
        "libxtables.so.12", "libgmp.so.10")
DONORS = {
    "vm": ("telemetry-vm01", "de2e1c6b7a8e46737292c71a0f506f410e9b95fe5085e1a3e28d3146ccfca299"),
    "board": ("recheck-board01", "d2a0e93028d3e5f6db36de754f2e45929307305805af56910fe17f66297d159c"),
}


def rules(lan, usb, router, witness):
    peers = [IPv4Address(x) for x in (lan, usb, router)]
    require(all(p.is_private and not (p.is_loopback or p.is_link_local or p.is_unspecified or
                p.is_reserved or p.is_multicast) for p in peers), "non-LAN peer")
    net = IPv4Network((lan, 24), strict=False)
    require(peers[1] not in net and peers[2] in net and
            all(p not in (net.broadcast_address, net.network_address) for p in peers) and
            witness == 48479, "unexpected STA1 binding")
    values = dict(lan=lan, usb=usb, router=router, time=lan, witness=str(witness),
                  broadcast=str(IPv4Address(2**32-1)))
    return re.sub(r"@(\w+)", lambda m: values[m[1]], (HERE/"l1.nft").read_text()).encode()


def policy(src, virtual):
    header = (src/"peer_constants.h").read_text()
    lan = re.search(r'APT_HOST_IP "([^"]+)"', header)[1]
    port = int(re.search(r'APT_CONTROL_PORT (\d+)', header)[1])
    usb = re.search(r'canary_host_ip\[\]="([^"]+)"', (src/"board.inc").read_text())[1]
    # H0 board fixture only. Adoption must bind the actual DHCP router and time peer.
    router = lan if virtual else str(IPv4Network((lan, 24), strict=False)[1])
    return rules(lan, usb, router, port)


def compile_arm(src, name, args):
    cmd = ["aarch64-linux-gnu-gcc", "-std=gnu11", "-O2", "-s", "-Wall", "-Werror",
           "-Wno-unused-variable", "-I", src, *args, "-o", src/name]
    env = dict(PATH="/usr/bin:/bin", TMPDIR=str(src))
    subprocess.run(cmd, env=env, check=True)
    description = subprocess.check_output(["file", src/name], text=True)
    require("ARM aarch64" in description, "guest ABI")
    with (src/"file.log").open("a") as f:
        f.write(description)
    return list(map(str, cmd))


def check_modules(ram):
    expected = {name: data[0] for name, data in ram.items() if name.endswith(".ko")}
    aliases = {"g0q_wdt_lifecycle.ko": "reg.ko", "gunyah_wdt.ko": "driver.ko"}
    for line in (HOME/"modules.sha256").read_text().splitlines():
        digest, name = line.split()
        path = HOME/"module-build"/name
        leaf = aliases.get(path.name, path.name)
        member, = [k for k in expected if k.split("/")[-1] == leaf]
        require(sha(path) == digest == build.sha(expected.pop(member)), "module drift " + leaf)
    require(not expected, "missing module rebuild")


def add_service(ram, src, virtual):
    ram["init"] = ((src/"init").read_bytes(), *ram["init"][1:])
    if not virtual:
        check_modules(ram)
        root_interpreter(ram)
    additions = {"lib/aarch64-linux-gnu/"+name: (LIB/name).read_bytes() for name in LIBS}
    additions.update({name: (src/name).read_bytes() for name in ("l1-filter", "l1-time")})
    additions["l1.nft"] = policy(src, virtual)
    require(not additions.keys() & ram.keys(), "member collision")
    for name, data in additions.items():
        ram[name] = (data, 0o100400 if name.endswith(".nft") else 0o100500, 0, 0, 0)


def root_interpreter(ram):
    """L1 runs before station() creates /run/net. Preserve the private WPA view."""
    name = "lib/ld-linux-aarch64.so.1"
    direct = "network/" + name
    data, mode, *meta = ram[name]
    target = ("/" + direct).encode()
    require(mode == 0o120777 and data in (b"/run/net/lib/ld-linux-aarch64.so.1", target)
            and ram[direct][1] == 0o100555 and ram[direct][0].startswith(b"\x7fELF"),
            "unexpected board interpreter")
    ram[name] = (target, mode, *meta)


def overlay(src, kind):
    virtual = kind == "vm"
    refdir, digest = DONORS[kind]
    ref = L0/refdir/kind
    receipt = ref/"build-sk02.json"
    require(sha(receipt) == digest, "L0 receipt")
    old = read(receipt)
    require(sha(ref/"init.cpio.gz") == old["archive"] and sha(DTB) == old["dtb"] and
            old["vm"] is virtual and old["duration"] == 300 and old["wire"] == "BV21" and
            old["credentials"] == ("PUBLIC_VM" if virtual else "INERT_BOARD"), "L0 inputs")
    require(sha(ref/"transport") == old["transport"], "L0 relay")
    src.mkdir(mode=0o700)
    for name, expected in old["generated"].items():
        shutil.copyfile(ref/name, src/name)
        require(sha(src/name) == expected, "L0 generated input")
    shutil.copyfile(ref/"transport", src/"transport")
    if virtual:
        shutil.copytree(ref/"keys", src/"keys")
    else:
        (src/"meter").mkdir()
        shutil.copyfile(ref/"meter/pc_service_power.ko", src/"meter/pc_service_power.ko")
    ram = sk.unpack((ref/"init.cpio.gz").read_bytes())
    if virtual:
        # Force one real BusyBox renewal inside the short VM observation.
        script, *metadata = ram["network/station"]
        script = only(script.decode(), "dhcp=$!", """dhcp=$!
( /network/busybox sleep 90 && kill -USR1 "$dhcp" ) </dev/null 7>&- &""")
        ram["network/station"] = (script.encode(), *metadata)
    init = src/"init.c"
    code = only(init.read_text(), "    deadline=120000;",
                '    child("/l1-filter",NULL);\n    deadline=120000;')
    # One non-restarting time worker per boot, before the watchdog opens.
    # It runs in parallel with the service. No network wait in a feed loop.
    code = only(code, "    return sk02();", """    pid_t timer=fork();
    if (!timer) {
        helper(parent);
        execl("/l1-time","l1-time",NULL);
        _exit(95);
    }
    if (timer<0) return 15;
    return sk02();""")
    init.write_text(code)
    flags = ["-DSTATION_VM", "-DBACKUP_VM", "-DCANARY_H0_VM"] if virtual else []
    commands = [
        compile_arm(src, "init", ["-static", "-ffunction-sections", "-fdata-sections",
                    "-Wl,--gc-sections", "-Wno-unused-function", "-Wno-misleading-indentation",
                    "-I", SRC/"native-init", "-I", SK, "-I", SRC/"mainline/s22plus_soak_h0",
                    "-DSOAK_DURATION=300", *flags, init, src/"meter.c"]),
        compile_arm(src, "l1-filter", [HERE/"l1_filter.c", LIB/LIBS[0], f"-Wl,-rpath-link,{LIB}"]),
        compile_arm(src, "l1-time", ["-static", HERE/"l1_time.c"]),
    ]
    add_service(ram, src, virtual)
    raw = sk.archive(ram)
    (src/"init.cpio.gz").write_bytes(raw)
    require(sk.unpack(raw) == ram, "newc roundtrip")
    paths = [HERE/name for name in ("build_l1.py", "l1.nft", "l1_filter.c", "l1_time.c",
                                     "l1.config", "build_l1_kernel.sh", "build_l1_modules.sh")]
    paths += [LIB/name for name in LIBS] + [src/"meter.c", src/"meter.h",
              SRC/"native-init/s22plus_fyg8_max77705_result_parser.inc.c",
              SRC/"mainline/s22plus_soak_h0/guard.h"]
    return dict(vm=virtual, duration=300, device_actions=0, authority=False, donor=pin(receipt),
                layer="L1", wire="BV21", credentials=old["credentials"], transport=old["transport"],
                sources=[pin(p) for p in paths], commands=commands, archive=sha(src/"init.cpio.gz"),
                init=sha(init.with_suffix("")), dtb=sha(DTB), files={k:build.sha(v[0]) for k,v in ram.items()},
                generated={k:sha(src/k) for k in old["generated"]})


def bind():
    rows = (KERNEL.parent/"kernel.sha256").read_text().splitlines()
    for line in rows:
        digest, name = line.split()
        require(sha(KERNEL/name)==digest, "kernel output drift")
    expected = L1_IMAGE_SHA
    config = "f7e65db3501aa6150bd649c6a12db462198b08640ab76b359491c3dd91ccc7b8"
    if KERNEL == sk.OUT/"acm/kernel":
        expected = "ac4f605ad97d25cfc7c8358c77dd1e7c53ef184aae87f91b3e9267d138db4591"
        config = "97274b74568f7b73275557e9a60f708c9f223bd0d6f7e6b17cd8354ecc90c148"
    require(sha(IMAGE) == expected and sha(KERNEL/".config") == config, "L1 identity")
    build.PERF_KERNEL, build.PERF_SHA = IMAGE, expected
    import station_soak_vm as vm
    vm.sta.vm.QROOT = PRIVATE/"tools/qemu-arm64-10.2.1/root"
    vm.sta.vm.QEMU = vm.sta.vm.QROOT/"usr/bin/qemu-system-aarch64"
    return vm


def destination(name):
    dest = HOME/name
    require(ROOT.name == "android-native-init-lab-basev2" and dest.parent == HOME and
            dest.resolve() == dest, "private L1 run")
    dest.mkdir(mode=0o700)
    return dest


if __name__ == "__main__":
    os.umask(0o077)
    require(len(sys.argv)==3 and sys.argv[1] in DONORS, "vm|board NEW_DIRECTORY")
    kind = sys.argv[1]
    dest = destination(sys.argv[2])
    src = dest/kind
    vm = bind()
    info = overlay(src, kind)
    again = overlay(dest/"repeat", kind)
    require(again["archive"] == info["archive"], "L1 rebuild mismatch")
    publish(src/"build-sk02.json", dict(info, kernel=sha(IMAGE), config=sha(HOME/"kernel/.config")))
    if kind == "vm":
        import host_tail
        with host_tail.capture():
            l0.qualify(src)
