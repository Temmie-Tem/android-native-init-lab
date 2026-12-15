"""System-VM-only regression for a silent observer and absent ordinary return."""
from pathlib import Path
import sys
import os
import json
import re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from loss_build import guardian, vm, HERE, require, digest

def run(dest):
    require(dest.is_relative_to(vm.model.PRIOR.resolve()) and not dest.exists(),"use new private output")
    dest.mkdir(mode=0o700)
    src=guardian()
    fragment=src[src.index("#define RETURN_SOCKET "):src.index("static int open_bound,")]
    require(fragment.count("syscall(")==1 and fragment.count("syscall(SYS_reboot,")==1,"return sink")
    (dest/"owner.inc").write_text(fragment)
    (dest/"probe.c").write_bytes((HERE/"probe.c").read_bytes())
    vm.model.compile_arm(dest/"probe.c",dest/"init")
    lines=vm.model.system_vm(dest,dest/"init")
    require(lines[:4]==["boundaries passed","control returned","stale returned","malformed returned"] and
            len(lines)==7 and lines[-2:]==["unready refused","N9 end"],"VM did not complete")
    delay=re.fullmatch(r"without D wait_ms=(\d+)",lines[4])
    require(delay and 900<=int(delay[1])<1700,"unexpected loss response time")
    result=dict(authority=False,device_actions=0,scope="ARM64_VM_ONLY",without_D_ms=int(delay[1]),
                artifacts={f:digest(dest/f) for f in ("init","owner.inc","probe.c","vm.log")})
    (dest/"result.json").write_text(json.dumps(result,indent=2)+"\n")
    return result

if __name__=="__main__":
    os.umask(0o077)
    print(run(Path(sys.argv[1]).resolve())["without_D_ms"])
