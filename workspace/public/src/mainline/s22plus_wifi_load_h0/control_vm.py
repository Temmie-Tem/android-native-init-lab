"""Host-only: the ARM64 brcmfmac module against slow, lost and dead control replies.

    cd <checkout>; python3 -B control_vm.py OUT DRIVER.ko [CASE...]

Reads the retained 17 December endpoint inputs, writes only below OUT."""
import json
import os
from pathlib import Path
import re
import shutil
import sys

HERE = Path(__file__).resolve().parent
MAIN = Path("/home/temmie/dev/android-native-init-lab")
sys.path.insert(0, str(HERE.parent/"s22plus_wifi_completion_h0"))
os.chdir(MAIN)
import vm

CASES = ["none"]+["ctl-"+s for s in ("slow", "quiet", "late", "cross", "drop", "dead")]
OLD = vm.OUT


def peer(out):
    protocol = (OLD/"revision-protocol.inc").read_text()
    protocol = vm.edit(protocol, "static bool ioctl(vfu_ctx_t *c,const uint8_t *q){",
                       '#include "control.inc"\nstatic bool ioctl(vfu_ctx_t *c,const uint8_t *q){')
    protocol = vm.edit(protocol, "    row[0]=10;\n    if(!completion(c,row))return false;",
                       """    if((cmd==262)){
        uint8_t done[24]={};done[0]=12;put32(done+4,slot.id);put16(done+8,(uint16_t)status);
        put16(done+12,size);put16(done+14,trans);put32(done+16,cmd);
        if(ctl_hold(c,name,cmd,done,reply,size,slot.addr))return true;
    }
    row[0]=10;\n    if(!completion(c,row))return false;""")
    protocol = vm.edit(protocol, "if(errors || !bell)return;", "if(errors || !bell || ctl_dead)return;")
    main = (OLD/"peer.c").read_text()
    main = vm.edit(main, "        if (next_event) {", """        bool fired = false;
        for (unsigned i = 0; i < 2; i++) if (held[i].at) {
            long rem = held[i].at - now_ms();
            if (rem <= 0) { if (!ctl_release(c, &held[i])) errors++; fired = true; break; }
            if (ms < 0 || rem < ms) ms = rem;
        }
        if (fired) continue;
        if (next_event) {""")
    main = vm.edit(main, "fault_end();", 'fault_end(); printf("CTL_END queries=%u released=%u dropped=%u errors=%u\\n",ctl_queries,ctl_released,ctl_dropped,errors);')
    fault = vm.edit((OLD/"fault.inc").read_text(), 'if (!strcmp(scenario, "none"))',
                    'if (!strcmp(scenario, "none") || !strncmp(scenario, "ctl-", 4))')
    for name, text in (("peer.c", main), ("revision-protocol.inc", protocol), ("fault.inc", fault),
                       ("revision-net.inc", (OLD/"revision-net.inc").read_text()),
                       ("control.inc", (HERE/"control.inc").read_text())):
        (out/name).write_text(text)
    lib = vm.FOLLOW/"cold-pci"
    vm.run("cc", "-O2", "-Wall", "-Wno-unused", "-I", out, "-I", vm.FOLLOW/"station-ring-sleep",
           "-I", vm.FOLLOW/"pcie-link-control/pci", "-I", lib/"vendor-lib/include", out/"peer.c",
           "-L", lib, "-lvfio-user", f"-Wl,-rpath,{lib}", "-o", out/"peer")


def main():
    os.umask(0o077)
    out, driver = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
    out.mkdir()
    peer(out)
    vm.OUT, vm.HERE = out, HERE
    (out/"guest").mkdir()
    shutil.copyfile(OLD/"guest/burst.ko", out/"guest/burst.ko")
    for case in sys.argv[3:] or CASES:
        d = out/case
        d.mkdir()
        vm.pack(d, driver, "", False)
        status = vm.boot(d, "msi", case)
        text = (d/"serial").read_text(errors="replace")
        lines = [x.strip() for x in text.splitlines()
                 if re.match(r"(LINK|STATS dcmd|KMSG|FAIL|VM_DONE)", x)]
        lines += [x for x in (d/"endpoint.log").read_text(errors="replace").splitlines()
                  if x.startswith("CTL") or "protocol error" in x]
        (d/"result.json").write_text(json.dumps(dict(case=case, status=status, driver=vm.digest(driver),
                                                     lines=lines), indent=1)+"\n")
        (d/"ram.gz").unlink()
        print(f"== {case} {status}", *lines, sep="\n   ", flush=True)


main()
