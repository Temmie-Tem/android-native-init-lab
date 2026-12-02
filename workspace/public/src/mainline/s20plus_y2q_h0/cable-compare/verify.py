"""Host-only physical-edge model. No connected Android or host USB commands."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import verify_acm_nonce_h0 as usb
from wire import Query


def replace(text, old, new):
    if text.count(old)!=1:
        raise ValueError("fixture source mismatch")
    return text.replace(old,new)


def model(exp):
    prior=exp.with_name("s20plus-y2q-route-receipt-final-20261203")
    path=prior/"dummy-model.c"
    code=path.read_text()
    assert hashlib.sha256(path.read_bytes()).hexdigest()=="942ee3849a38d7b71f1e2bc654860638cf2e92303137a2c85fc033577eb46ed4"
    code=replace(code,"static u8 vm_opcode, vm_route=0x3f, vm_irq;", """static u8 vm_opcode, vm_route=0x3f, vm_irq;
static unsigned long first_sample;
static bool off_seen, on_seen;""")
    code=replace(code,"    u8 reg=m[0].buf[0],v=0;", """    u8 reg=m[0].buf[0],v=0;
    if(!first_sample)first_sample=jiffies;
    if (of_property_read_bool(of_root,"lab,cable-fixed") && vm_waiting) {
        if(!off_seen && time_after(jiffies,first_sample+3*HZ)){
            off_seen=true;vm_route=0;
            if(of_property_read_bool(of_root,"lab,initially-configured")) {
                dummy_pullup(vm_waiting,0);
                usb_gadget_set_state(vm_waiting,USB_STATE_NOTATTACHED);
            }
            pr_info("H0 phone end removed\\n");
        }
        if(!on_seen && time_after(jiffies,first_sample+6*HZ)){
            on_seen=true;vm_route=9;pr_info("H0 phone end returned\\n");dummy_pullup(vm_waiting,1);
        }
    }
    if (reg==0x21 && num==1 && m[0].len>=2 && m[0].buf[1]!=5){
        pr_err("H0 forbidden opcode\\n");return -EIO;
    }""")
    code=replace(code,'case 8:v=0x81;break;case 10:v=1;break;', 'case 8:v=off_seen&&!on_seen?0:0x81;break;case 10:v=off_seen&&!on_seen?0:1;break;')
    code=replace(code,'m[1].buf[0]=vm_opcode;m[1].buf[1]=vm_route;', '''m[1].buf[0]=of_property_read_bool(of_root,"lab,bad-echo")?7:vm_opcode;
        m[1].buf[1]=of_property_read_bool(of_root,"lab,always-usb")?9:vm_route;''')
    code=replace(code,'if (value && of_property_read_bool(of_root,"lab,cable-fixed") && vm_route != 9)',
                 'if (value && of_property_read_bool(of_root,"lab,initially-configured")) vm_waiting=_gadget;\n\tif (value && !of_property_read_bool(of_root,"lab,initially-configured") && of_property_read_bool(of_root,"lab,cable-fixed") && vm_route != 9)')
    (exp/"dummy-model.c").write_text(code)
    script=prior/"build-model.sh"
    assert hashlib.sha256(script.read_bytes()).hexdigest()=="32fc080bfa276f1e349677fa98067e3a29d43e24f88b7841f7427c774be63d78"
    shutil.copyfile(script,exp/script.name)
    # The historical model builder overlays this file; QCOM_PON is disabled.
    shutil.copyfile(prior/"model-pon.c",exp/"model-pon.c")
    subprocess.run(["bash",exp/script.name],check=True)


def verify(exp,case):
    out=exp/("vm-"+case)
    out.mkdir()
    usb.EXP=exp
    # The physical comparison opens the host tty on the returned generation.
    # In the VM, avoid keeping the host relay fd open across the removal.
    relay=(usb.SOURCE/"acm-nonce-vm-host.c").read_text()
    if case=="initially-configured":
        relay=replace(relay,"static void relay(void)\n{","static void relay(void)\n{\n    sleep(9);")
    relay=replace(relay,"poll(channels, 2, 15000)","poll(channels, 2, 100000)")
    (out/"acm-nonce-vm-host.c").write_text(relay)
    usb.SOURCE=out
    rd,serial=usb.test_ramdisk(out)
    dt=usb.fixture(out,anchor=True)
    def prop(*args):
        subprocess.run(["fdtput",*args],check=True)
    prop("-ts",dt,"/","compatible","samsung,y2q","lab,y2q-download","linux,dummy-virt")
    if case!="absent":
        prop(dt,"/","lab,cable-fixed")
        for path,compat in (("/soc@0","simple-bus"),("/soc@0/geniqup@9c0000","simple-bus"),
                            ("/soc@0/geniqup@9c0000/i2c@980000","lab,y2q-mailbox")):
            prop("-p","-c",dt,path);prop("-ts",dt,path,"compatible",compat)
    if case in ("always-usb","bad-echo","initially-configured"):
        prop(dt,"/","lab,"+case)
    cmd=usb.vm.qemu()+["-serial","stdio","-kernel",exp/"usb-model-kernel/arch/arm64/boot/Image",
                        "-dtb",dt,"-initrd",rd,"-append","console=ttyAMA0 rdinit=/lab-start cpuidle.off=1",
                        "-device",f"loader,file={usb.REFERENCE/'seed.ram'},addr={usb.vm.BASE-usb.vm.GUARD:#x},force-raw=on"]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=usb.vm.ENV) as guest:
        cap=usb.Capture(guest)
        try:
            cap.wait(lambda:b"stage=ACM_READY\n" in cap.rx,80)
            q=Query.fresh(serial[4:].encode())
            # A stale query must not consume the fresh request.
            cap.send(Query(b"0"*32,q.nonce).packet())
            cap.send(q.packet())
            cap.wait(lambda:re.search(rb"\nY2QC R [^\n]+\n",cap.rx),6)
            packet,=re.findall(rb"\nY2QC R [^\n]+\n",cap.rx)
            facts=q.decode(packet)
            values=[r["control1"] for r in facts["observations"]]
            expected={"edges":[63,0,9,9],"initially-configured":[63,0,9,9],"always-usb":[9,9,9,9],"bad-echo":[None]*4,"absent":[None]}
            assert values==expected[case],facts
            assert cap.log.count(b"Y2Q_MAIL trigger 5")=={"bad-echo":1,"absent":0}.get(case,4)
            assert b"H0 forbidden opcode" not in cap.log
            if case!="absent":
                assert cap.log.count(b"H0 phone end removed")==cap.log.count(b"H0 phone end returned")==1
                a,b,c,last=facts["observations"]
                assert (a["udc"],b["udc"],last["udc"])==(("C" if case=="initially-configured" else "N"),"N","C")
                assert (a["bc"],b["bc"],c["bc"])==(0x81,0,0x81)
            (out/"result.json").write_text(json.dumps(facts,indent=2)+"\n")
            print(case,values)
        finally:
            guest.terminate()
            guest.wait(timeout=8)
            (out/"serial.log").write_bytes(cap.log);(out/"rx.bin").write_bytes(cap.rx)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("experiment",type=Path)
    ap.add_argument("case",choices=("model","edges","always-usb","absent","bad-echo","initially-configured"))
    args=ap.parse_args()
    exp=args.experiment.resolve(strict=True)
    if exp.parent!=HERE.parents[4]/"private/analysis":
        ap.error("expected a private analysis experiment")
    model(exp) if args.case=="model" else verify(exp,args.case)
