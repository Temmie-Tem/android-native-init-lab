"""Run the packaged PID 1 with real OF creation/matching in an isolated virtual kernel."""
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

CASES=("absent","disabled","unmatched","wrong-resource","pin-error","power-defer","callback","clock-callback-defer","held-supplier")

def build_model(exp):
    old=exp.with_name("s20plus-y2q-cable-return-tty-20261203")
    for name in ("dummy-model.c","model-pon.c"):
        shutil.copyfile(old/name,exp/name)
    script=(old/"build-model.sh").read_bytes()
    assert hashlib.sha256(script).hexdigest()=="32fc080bfa276f1e349677fa98067e3a29d43e24f88b7841f7427c774be63d78"
    mounts=[]
    for name,call,prop,err in (
        ("dd","pinctrl_bind_pins(dev)","pin-error","-EINVAL"),
        ("platform","dev_pm_domain_attach(_dev, PD_FLAG_ATTACH_POWER_ON |\n\t\t\t\t\t PD_FLAG_DETACH_POWER_OFF)","power-defer","-EPROBE_DEFER")):
        src=(exp/"candidate/linux-6.18/drivers/base"/(name+".c")).read_text()
        before="ret = "+call+";"
        assert src.count(before)==1
        code=src.replace(before,f'ret = (trace && of_property_read_bool(of_root,"lab,{prop}")) ? {err} : '+call+';')
        (exp/(name+"-vm.c")).write_text(code)
        mounts.append(f'--ro-bind "$p/{name}-vm.c" "$src/drivers/base/{name}.c"')
    before=b'-- make -s'
    assert script.count(before)==1
    path=exp/"build-model.sh";path.write_bytes(script.replace(before,(" ".join(mounts)+" -- make -s").encode()))
    subprocess.run(["bash",path],check=True)

def run(exp,case):
    out=exp/("vm-"+case);out.mkdir()
    usb.EXP=exp
    rd,serial=usb.test_ramdisk(out)
    dt=usb.fixture(out,anchor=True)
    def prop(*args):
        subprocess.run(["fdtput",*args],check=True)
    prop("-ts",dt,"/","compatible","samsung,y2q","linux,dummy-virt")
    if case!="absent":
        for n in ("/soc@0","/soc@0/geniqup@9c0000"):
            prop("-pc",dt,n);prop("-ts",dt,n,"compatible","simple-bus")
            for k in ("#address-cells","#size-cells"):prop("-tu",dt,n,k,"2")
            prop(dt,n,"ranges")
        n="/soc@0/geniqup@9c0000/i2c@980000";prop("-pc",dt,n)
        prop("-tx",dt,n,"reg","0","981000" if case=="wrong-resource" else "980000","0","4000")
        prop("-ts",dt,n,"compatible","lab,no-match" if case in ("wrong-resource","unmatched") else "qcom,geni-i2c")
        if case=="disabled":prop("-ts",dt,n,"status","disabled")
        if case in ("pin-error","power-defer"):prop(dt,"/","lab,"+case)
        if case in ("clock-callback-defer","held-supplier"):
            provider="/soc@0/clock-controller@100000"
            prop("-pc",dt,provider);prop("-ts",dt,provider,"compatible","qcom,geni-i2c" if case=="held-supplier" else "lab,absent-clock-driver")
            prop("-tu",dt,provider,"#clock-cells","0");prop("-tx",dt,provider,"phandle","beef")
            prop("-tx",dt,n,"clocks","beef");prop("-ts",dt,n,"clock-names","se")
    cmd=usb.vm.qemu()+["-serial","stdio","-kernel",exp/"usb-model-kernel/arch/arm64/boot/Image","-dtb",dt,
        "-initrd",rd,"-append","console=ttyAMA0 rdinit=/lab-start cpuidle.off=1",
        "-device",f"loader,file={usb.REFERENCE/'seed.ram'},addr={usb.vm.BASE-usb.vm.GUARD:#x},force-raw=on"]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=usb.vm.ENV) as guest:
        cap=usb.Capture(guest)
        try:
            cap.wait(lambda:b"stage=ACM_READY\n" in cap.rx,30)
            q=Query.fresh(serial[4:].encode()); cap.send(Query(b"0"*32,q.nonce).packet());cap.send(q.packet())
            cap.wait(lambda:re.search(rb"\nY2QC R [^\n]+\n",cap.rx),6)
            frame,=re.findall(rb"\nY2QC R [^\n]+\n",cap.rx)
            v=q.decode(frame)
            print(case,v,flush=True)
            for row in (v["early"],v["at_request"]):
                phase=row["creation"]["phase"]
                if case in ("absent","disabled"):
                    assert phase==("disabled" if case=="disabled" else "unseen") and row["binding"]["phase"]=="unseen"
                else:
                    assert phase=="registered" and row["creation"]["resource"]==("other_memory_resource" if case=="wrong-resource" else "expected_0x980000_0x4000")
                    if case in ("wrong-resource","unmatched"):
                        assert row["match"]=="no_match" and row["binding"]["phase"]=="unseen"
                    else:
                        assert row["match"]=="matched"
                        if case=="pin-error":assert row["binding"]==dict(phase="pinctrl",result=-22)
                        if case=="power-defer":assert row["binding"]==dict(phase="pm_domain",result=-517)
                        if case=="callback":assert row["binding"]["phase"]=="driver_callback" and row["binding"]["result"]<0
                        if case=="clock-callback-defer":assert row["binding"]==dict(phase="driver_callback",result=-517)
                        if case=="held-supplier":assert row["binding"]==dict(phase="suppliers",result=-517,supplier="gcc")
            assert v["state"]=="binding_observed" and b"Y2Q_MAIL" not in cap.log
            (out/"result.json").write_text(json.dumps(v,indent=2)+"\n")
        finally:
            guest.terminate();guest.wait(timeout=8)
            (out/"rx.bin").write_bytes(cap.rx);(out/"serial.log").write_bytes(cap.log)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("exp",type=Path);ap.add_argument("case",choices=["model",*CASES])
    a=ap.parse_args();exp=a.exp.resolve(strict=True)
    if exp.parent!=HERE.parents[4]/"private/analysis":ap.error("expected private experiment")
    build_model(exp) if a.case=="model" else run(exp,a.case)
