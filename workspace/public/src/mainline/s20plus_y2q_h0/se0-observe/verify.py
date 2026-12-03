"""Exercise the packaged ARM64 PID 1 and retained ACM relay using a USB model."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import verify_acm_nonce_h0 as usb
from wire import Query

CASES={"unprobed":(None,"not_entered","not_attempted"),
       "fifo":(0x09030013,"fifo_disabled","not_attempted"),
       "fifo-change":(0x0d030013,"fifo_changed","not_attempted"),
       "proto":(0x08ff0013,"protocol_rejected","not_attempted"),
       "defer":(0x05000205,"interconnect","not_attempted"),
       "opened":(0x0c030000,"register_adapter","opened"),
       "missing":(0x0c030000,"register_adapter","of_node_resolution_error")}

def build_model(exp):
    old=exp.with_name("s20plus-y2q-cable-return-tty-20261203")
    for name in ("dummy-model.c","model-pon.c"):
        shutil.copyfile(old/name,exp/name)
    build=(old/"build-model.sh").read_bytes()
    assert hashlib.sha256(build).hexdigest()=="32fc080bfa276f1e349677fa98067e3a29d43e24f88b7841f7427c774be63d78"
    src=(HERE/"probe.h").read_text()
    point='return sysfs_emit(buf, "%u\\n", READ_ONCE(se0_word));'
    mounts=[]
    for idx,(short,driver) in enumerate((("wrapper","soc/qcom"),("child","i2c/busses"))):
        mock=f'''u32 value;
	if (!of_property_read_u32_index(of_root, "lab,se0-words", {idx}, &value))
		return sysfs_emit(buf, "%u\\n", value);
	'''
        assert src.count(point)==1
        (exp/(short+".h")).write_text(src.replace(point,mock+point))
        mounts.append(f'--ro-bind "$p/{short}.h" "$src/drivers/{driver}/se0-probe.h"')
    before=b'-- make -s'
    assert build.count(before)==1
    script=exp/"build-model.sh"
    script.write_bytes(build.replace(before,(" ".join(mounts)+" -- make -s").encode()))
    subprocess.run(["bash",script],check=True)

def run(exp,case):
    out=exp/("vm-"+case);out.mkdir()
    usb.EXP=exp
    rd,serial=usb.test_ramdisk(out)
    dt=usb.fixture(out,anchor=True)
    def prop(*args):
        subprocess.run(["fdtput",*args],check=True)
    prop("-ts",dt,"/","compatible","samsung,y2q","linux,dummy-virt")
    value,stage,access=CASES[case]
    if value is not None:
        prop("-tx",dt,"/","lab,se0-words","03000000",format(value,"x"))
    if case=="opened":
        for node,compat in (("/soc@0","simple-bus"),("/soc@0/geniqup@9c0000","simple-bus"),
                            ("/soc@0/geniqup@9c0000/i2c@980000","lab,y2q-mailbox")):
            prop("-pc",dt,node);prop("-ts",dt,node,"compatible",compat)
    cmd=usb.vm.qemu()+["-serial","stdio","-kernel",exp/"usb-model-kernel/arch/arm64/boot/Image","-dtb",dt,
        "-initrd",rd,"-append","console=ttyAMA0 rdinit=/lab-start cpuidle.off=1",
        "-device",f"loader,file={usb.REFERENCE/'seed.ram'},addr={usb.vm.BASE-usb.vm.GUARD:#x},force-raw=on"]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=usb.vm.ENV) as guest:
        cap=usb.Capture(guest)
        try:
            cap.wait(lambda:b"stage=ACM_READY\n" in cap.rx,25)
            q=Query.fresh(serial[4:].encode())
            cap.send(Query(b"0"*32,q.nonce).packet())
            cap.send(q.packet())
            cap.wait(lambda:re.search(rb"\nY2QC R [^\n]+\n",cap.rx),6)
            packet,=re.findall(rb"\nY2QC R [^\n]+\n",cap.rx)
            result=q.decode(packet)
            for row in (result["early"],result["at_request"]):
                assert row["driver"]["phase"]==stage and row["path"]==access,(case,row)
            assert result["state"]=="se0_observed" and b"Y2Q_MAIL" not in cap.log
            (out/"result.json").write_text(json.dumps(result,indent=2)+"\n")
        finally:
            guest.terminate();guest.wait(timeout=8)
            (out/"rx.bin").write_bytes(cap.rx);(out/"serial.log").write_bytes(cap.log)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("exp",type=Path);ap.add_argument("case",choices=["model",*CASES])
    a=ap.parse_args();exp=a.exp.resolve(strict=True)
    if exp.parent!=HERE.parents[4]/"private/analysis":
        ap.error("expected a private analysis experiment")
    build_model(exp) if a.case=="model" else run(exp,a.case)
