"""Check the new STA1 board derivative with a guest-only USB bus and two
injected failures. Use the isolation flags from s22plus_v2_usb_mount_vm.
No device access, physical credentials, external NIC, disk or live guardian.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from s22plus_v2_usb_mount_vm import CHECK, lab

BASE = lab.OUT/"s22plus-v2-mountns-qualification-20261216"
BOARD = BASE/"02/build/board"
PRIOR = lab.OUT/"s22plus-v2-reread-qualification-20261216/01/build/board"
FIRST = 'unshare(CLONE_NEWNS)'
SECOND = 'mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL)'
STEP = f'    if({FIRST} || {SECOND})return 20;\n'


def fail(directory, case, syscall):
    def inject(text, step):
        lab.require(step == 0, "not a station build")
        fake = '(dprintf(2,"NS_INJECT '+case+'\\n"),errno=EPERM,-1)'
        text = lab.once(text, STEP, STEP.replace(syscall, fake))
        return lab.once(text, '    if(child_pid>0)close(ready[0]);',
                        '    dprintf(2,"NS_WAIT %d\\n",status);\n    if(child_pid>0)close(ready[0]);')

    # No synthetic observer for these cases. PID 1 must reach the original
    # return request, which the in-guest harness converts to VM poweroff.
    src = lab.LAB.read_text()
    src = lab.once(src,'    peer=fork();\n    MUST(peer>=0);\n    if (!peer) observe();', '    peer=-1;')
    src = lab.once(src, '    int status;\n    MUST(waitpid(peer,&status,0)==peer && WIFEXITED(status) && !WEXITSTATUS(status));',
                   '    MUST(peer==-1 && access("/config/usb_gadget",F_OK) && errno==ENOENT);')
    folder = directory/case
    folder.mkdir()
    driver = folder/"negative.c"
    driver.write_text(src)
    with patch.object(lab, "LAB", driver), patch.object(lab, "station_steps", inject):
        lab.prepare(folder, case)
    cmd = [lab.vm.QEMU,"-machine","virt,gic-version=3,virtualization=on","-cpu","cortex-a76",
           "-smp","2","-m","768","-nodefaults","-display","none","-monitor","none","-no-reboot",
           "-serial","stdio","-nic","none","-kernel",lab.build.PERF_KERNEL,"-initrd",folder/"lab.cpio.gz"]
    log = folder/"serial.log"
    with log.open("xb") as out:
        subprocess.run(cmd, cwd=folder, check=True, stdin=subprocess.DEVNULL, stdout=out,
                       stderr=subprocess.STDOUT, timeout=40,
                       env=dict(LD_LIBRARY_PATH=str(lab.vm.QROOT/"usr/lib/x86_64-linux-gnu"),LANG="C"))
    lines = [s for s in log.read_text(errors="replace").splitlines() if s.startswith(("VM_", "NS_"))]
    lab.require(len(lines)==5 and lines[0].startswith("VM_GUARD ") and lines[1]=="NS_INJECT "+case
                and lines[2]=="NS_WAIT "+str(20<<8) and lines[3].startswith("VM_RETURN_REQUEST ")
                and int(lines[3].split()[1]) < 32000 and lines[4]=="VM_END", "unexpected negative path")
    print(case, lines, flush=True)
    (folder/"result.json").write_text(json.dumps(dict(events=lines, physical=False, authority=False,
        device_actions=0, serial=lab.sha(log), test_init=lab.sha(folder/"init"),
        original_init=lab.sha(folder/"rebuilt"))))


def main():
    lab.require(__debug__ and sys.flags.isolated and os.geteuid()==0 and
                all(os.readlink("/proc/self/ns/"+k)!=os.environ["HOST_"+k] for k in ("net","mnt")),
                "private VM only")
    lab.require(BASE.resolve()==BASE and lab.sha(PRIOR/"init")==
                "78126bd0fa338e8d961b63c511d928fdcc2b15bd84a1c901d05d4a30190601c5"
                and lab.sha(BOARD/"init")=="9e4e60a953bd092b89829fe2672b952494dc26541fd689ab0f3c09b9b19d6822",
                "unexpected comparison")
    baseline = (PRIOR/"init.c").read_text()
    candidate = (BOARD/"init.c").read_text()
    stripped = lab.once(lab.once(candidate, STEP, ""), "#include <sched.h>\n", "")
    stripped = lab.once(stripped, '"/network/fw"', '"/run/net/fw"')
    lab.require(stripped==baseline and STEP in (lab.LINK/"owner.c").read_text(), "source delta")
    lab.require(lab.sha(lab.build.PERF_KERNEL)=="3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c"
                and lab.sha(lab.G)=="10915f529f7379bf3674006d1a5e811f83e8dbe7c67ba453bc9e9c523e9fafeb",
                "kernel/owner drift")
    lab.vm.checked(lab.vm.QEMU,"15d18809121fe6237c9170a5d820cc44196942d1df2df0dad0c5d8cd6154b35e")
    directory = Path(tempfile.mkdtemp(dir=BASE, prefix="usb-vm-"))
    print(directory.name, flush=True)
    lab.modules(directory)
    subprocess.run(["go","build","-trimpath","-buildvcs=false","-o",directory/"client",lab.CLIENT],check=True,
                   env=dict(os.environ,GOARCH="arm64",GOOS="linux",CGO_ENABLED="0",GOPROXY="off",GOTOOLCHAIN="local"))
    cases = ("unshare_error","private_error","mountns")
    with patch.dict(lab.READY, dict.fromkeys(cases, BOARD)):
        fail(directory, cases[0], FIRST)
        fail(directory, cases[1], SECOND)
        def inspect(text, step):
            lab.require(step==0, "unexpected changes")
            return lab.once(text, "    int c=accept_peer", CHECK+"    int c=accept_peer")
        with patch.object(lab,"station_steps",inspect):
            lab.trial(directory, cases[2])
    lines = (directory/cases[2]/"serial.log").read_text(errors="replace").splitlines()
    lab.require([s for s in lines if s.startswith("NS_CHECK")] == ["NS_CHECK distinct=1 parent_config=0"],
                "private configfs visibility")
    result = dict(cases={k:lab.sha(directory/k/"result.json") for k in cases},
                  physical=False, authority=False, device_actions=0)
    (directory/"result.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    os.umask(0o077)
    main()
