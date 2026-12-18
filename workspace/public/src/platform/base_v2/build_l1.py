"""Private FYG8 L1 RAM overlays on the two pinned offline L0 fixtures."""
from ipaddress import IPv4Address, IPv4Network
import os
import re
import shutil
import subprocess
import sys

from build_l0 import HERE, ROOT, SRC, SK, PRIVATE, DTB, sk, build, only, require, sha, read, pin, publish

HOME = sk.OUT / "s22plus-base-v2-l1-h0-20261218"
IMAGE = HOME / "kernel/arch/arm64/boot/Image"
L0 = ROOT.parent / "android-native-init-lab-basev2/workspace/private/outputs/s22plus-base-v2-h0-20261218"
LIB = PRIVATE / "analysis/s22plus-wifi-20261129/followup/dhcp-reprobe/dns-libs"
LIBS = ("libnftables.so.1", "libnftnl.so.11", "libmnl.so.0", "libjansson.so.4",
        "libxtables.so.12", "libgmp.so.10")
DONORS = {
    "vm": ("vm02", "71eb994b0565c2eb4fe938ce82f2abc801339c7c384b887bfeceb9177fa9c4a0"),
    "board": ("board01", "b1526618f820bdfe1b02d543627d39c53fb8d52e0bfb06a4709e84b6204a501c"),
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


def overlay(src, kind):
    virtual = kind == "vm"
    refdir, digest = DONORS[kind]
    ref = L0/refdir/kind
    receipt = ref/"build-sk02.json"
    require(sha(receipt) == digest, "L0 receipt")
    old = read(receipt)
    require(sha(ref/"init.cpio.gz") == old["archive"] and sha(DTB) == old["dtb"] and
            old["vm"] is virtual and old["duration"] == 300, "L0 inputs")
    src.mkdir(mode=0o700)
    for name, expected in old["generated"].items():
        shutil.copyfile(ref/name, src/name)
        require(sha(src/name) == expected, "L0 generated input")
    if virtual:
        shutil.copytree(ref/"keys", src/"keys")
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
    # The worker has completed STA1. Do not pass the protocol socket to SNTP.
    code = only(code, "        first_request();", """        first_request();
        close(7);
        pid_t sync_pid=fork();
        if (!sync_pid) { execl("/l1-time","l1-time",NULL); _exit(1); }
        int sync_status;
        if (sync_pid<0 || waitpid(sync_pid,&sync_status,0)!=sync_pid ||
            !WIFEXITED(sync_status) || (WEXITSTATUS(sync_status)!=0 &&
            WEXITSTATUS(sync_status)!=2)) _exit(95);""")
    init.write_text(code)
    flags = ["-DSTATION_VM", "-DBACKUP_VM", "-DCANARY_H0_VM"] if virtual else []
    commands = [
        compile_arm(src, "init", ["-static", "-ffunction-sections", "-fdata-sections",
                    "-Wl,--gc-sections", "-Wno-unused-function", "-Wno-misleading-indentation",
                    "-I", SRC/"native-init", "-I", SK, "-I", SRC/"mainline/s22plus_soak_h0",
                    "-DSOAK_DURATION=300", *flags, init, SK/"meter.c"]),
        compile_arm(src, "l1-filter", [HERE/"l1_filter.c", LIB/LIBS[0], f"-Wl,-rpath-link,{LIB}"]),
        compile_arm(src, "l1-time", ["-static", HERE/"l1_time.c"]),
    ]
    ram["init"] = ((src/"init").read_bytes(), *ram["init"][1:])
    if not virtual:
        check_modules(ram)
    additions = {"lib/aarch64-linux-gnu/"+name: (LIB/name).read_bytes() for name in LIBS}
    additions.update({name: (src/name).read_bytes() for name in ("l1-filter", "l1-time")})
    additions["l1.nft"] = policy(src, virtual)
    require(not additions.keys() & ram.keys(), "member collision")
    for name, data in additions.items():
        ram[name] = (data, 0o100400 if name.endswith(".nft") else 0o100500, 0, 0, 0)
    raw = sk.archive(ram)
    (src/"init.cpio.gz").write_bytes(raw)
    require(sk.unpack(raw) == ram, "newc roundtrip")
    paths = [HERE/name for name in ("build_l1.py", "l1.nft", "l1_filter.c", "l1_time.c",
                                     "l1.config", "build_l1_kernel.sh")]
    paths += [LIB/name for name in LIBS] + [SK/"meter.c", SK/"meter.h",
              SRC/"native-init/s22plus_fyg8_max77705_result_parser.inc.c",
              SRC/"mainline/s22plus_soak_h0/guard.h"]
    return dict(vm=virtual, duration=300, device_actions=0, authority=False, donor=pin(receipt),
                sources=[pin(p) for p in paths], commands=commands, archive=sha(src/"init.cpio.gz"),
                init=sha(init.with_suffix("")), dtb=sha(DTB), files={k:build.sha(v[0]) for k,v in ram.items()},
                generated={k:sha(src/k) for k in old["generated"]})


def bind():
    rows = (HOME/"kernel.sha256").read_text().splitlines()
    for line in rows:
        digest, name = line.split()
        require(sha(HOME/"kernel"/name)==digest, "kernel output drift")
    expected = "feb2fb3f88c2f1b0e38363ce73b608104b591364488ff06b2df58e2a8eb0e39d"
    require(sha(IMAGE) == expected and sha(HOME/"kernel/.config") ==
            "f7e65db3501aa6150bd649c6a12db462198b08640ab76b359491c3dd91ccc7b8", "L1 identity")
    build.PERF_KERNEL, build.PERF_SHA = IMAGE, expected
    import station_soak_vm as vm
    vm.sta.vm.QROOT = PRIVATE/"tools/qemu-arm64-10.2.1/root"
    vm.sta.vm.QEMU = vm.sta.vm.QROOT/"usr/bin/qemu-system-aarch64"
    return vm


def destination(name):
    dest = HOME/name
    require(ROOT.name == "android-native-init-lab-l1" and dest.parent == HOME and
            dest.resolve() == dest, "private L1 run")
    dest.mkdir(mode=0o700)
    return dest


if __name__ == "__main__":
    os.umask(0o077)
    require(len(sys.argv)==3 and sys.argv[1] in DONORS, "vm|board NEW_DIRECTORY")
    kind = sys.argv[1]
    dest = destination(sys.argv[2])
    src = dest/kind
    info = overlay(src, kind)
    vm = bind()
    publish(src/"build-sk02.json", dict(info, kernel=sha(IMAGE), config=sha(HOME/"kernel/.config")))
    if kind == "vm":
        vm.HOME = dest
        vm.run(src)
