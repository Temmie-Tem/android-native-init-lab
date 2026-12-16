"""FYG8 retained READYFD/REREAD comparison on a diskless ARM64 dummy USB bus.

Run in unshare --user --map-root-user --net --mount --pid --fork --kill-child
--mount-proc with HOST_net and HOST_mnt set to the outside namespace links,
the offline Go toolchain on PATH and python3 -I -B. No handset transport.
"""
import json
import subprocess
import tempfile
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s22plus_v2_usb_regression as lab

# Observe both views after bind. Use the same check in both virtual arms.
CHECK = r"""
    struct stat ours, pid1_ns, own_config, parent_config;
    if(stat("/proc/self/ns/mnt",&ours) || stat("/proc/1/ns/mnt",&pid1_ns) ||
       stat("/config/usb_gadget",&own_config))return 95;
    int seen=!stat("/proc/1/root/config/usb_gadget",&parent_config);
    if(!seen && errno!=ENOENT)return 96;
    if(seen && (own_config.st_dev!=parent_config.st_dev ||
                own_config.st_ino!=parent_config.st_ino))return 97;
    dprintf(2,"NS_CHECK distinct=%d parent_config=%d\n",ours.st_ino!=pid1_ns.st_ino,seen);
"""


def main():
    lab.require(__debug__ and sys.flags.isolated and Path.cwd() == lab.ROOT and
                os.geteuid() == 0 and all(os.readlink("/proc/self/ns/"+k) != os.environ["HOST_"+k]
                                       for k in ("net", "mnt")), "private VM only")
    control = lab.READY["readyfd"]
    latest = lab.OUT/"s22plus-v2-reread-qualification-20261216/01/build/board"
    for name in ("board.inc", "init.c", "init", "transport"):
        lab.require(lab.sha(control/name) == lab.sha(latest/name), "input drift")
    lab.require(lab.sha(latest/"init") == "78126bd0fa338e8d961b63c511d928fdcc2b15bd84a1c901d05d4a30190601c5",
                "different baseline")
    source = (lab.LINK/"owner.c").read_text()
    setup = source[source.index("    if(unshare(CLONE_NEWNS)"):source.index("    release_socket=socket(")]
    lab.require(setup.strip() == 'if(unshare(CLONE_NEWNS) || mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL))return 20;',
                "mount step drift")

    lab.require(lab.sha(lab.build.PERF_KERNEL) == "3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c"
                and lab.sha(lab.G) == "10915f529f7379bf3674006d1a5e811f83e8dbe7c67ba453bc9e9c523e9fafeb",
                "kernel/owner drift")
    lab.vm.checked(lab.vm.QEMU, "15d18809121fe6237c9170a5d820cc44196942d1df2df0dad0c5d8cd6154b35e")
    base = lab.OUT/"s22plus-v2-usb-debate-h0-20261216"
    base.mkdir(mode=0o700, exist_ok=True)
    lab.require(base.resolve() == base, "lab path")
    directory = Path(tempfile.mkdtemp(dir=base, prefix="mount-"))
    print(directory.name, flush=True)
    lab.modules(directory)
    subprocess.run(["go","build","-trimpath","-buildvcs=false","-o",directory/"client",lab.CLIENT], check=True,
                   env=dict(os.environ, GOARCH="arm64", GOOS="linux", CGO_ENABLED="0",
                            GOPROXY="off", GOTOOLCHAIN="local"))

    # The shared VM fixture verifies each original ELF before any instrumentation.
    # Apply its station hook only inside this process, one arm at a time.
    lab.READY["reread_mount"] = latest
    cases = ("readyfd", "reread_mount")
    for case in cases:
        separate = case == "reread_mount"

        def apply(text, step):
            lab.require(step == 0, "no cumulative changes")
            text = lab.once(text, "    int c=accept_peer", CHECK+"    int c=accept_peer")
            text = lab.once(text, "#include <signal.h>", "#include <signal.h>\n#include <sched.h>")
            return lab.once(text, "    unsigned char report[832]={0};",
                            (setup if separate else "")+"    unsigned char report[832]={0};")

        lab.station_steps = apply
        lab.trial(directory, case)
        lines = (directory/case/"serial.log").read_text(errors="replace").splitlines()
        expected = f"NS_CHECK distinct={int(separate)} parent_config={int(not separate)}"
        lab.require([s for s in lines if s.startswith("NS_CHECK")] == [expected], "mount visibility")
        print(case, expected, flush=True)

    files = [Path(__file__), Path(lab.__file__), lab.LAB, lab.CLIENT, lab.K/".config",
             lab.G, lab.vm.QEMU, lab.build.PERF_KERNEL, *(lab.K/"source"/f for f in lab.DRIVERS)]
    results = dict(inputs={f.name:lab.sha(f) for f in files},
                   cases={k:lab.sha(directory/k/"result.json") for k in cases},
                   physical=False, authority=False, device_actions=0)
    (directory/"result.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    os.umask(0o077)
    main()
