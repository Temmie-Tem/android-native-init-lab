"""H0 virtual RPMhPD, SE0 and one read-only MAX77705 command."""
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
from build_consolidated import local_adapter, sub
from wire import Query

model = local_adapter(HERE.parent/"se0-power/verify.py", "9d31918cbab3d7c683f5c27b9bdceb0bc29340a9a44c18d6fb9734f015ed73e2", [], {})
usb = model.usb
CASES=("before-child","child-fails","no-clock","other-rsc","read-open","read-usb","bad-echo","bad-id","busy")

def build(exp):
    old = exp.with_name("s20plus-y2q-se0-power-confirm-20261203")
    for name, digest in (("model-pon.c","f3ed7ce3429dc793d8311d92ed5153d50d81024a232f7e4673fc239c845b2787"),
                         ("dummy-model.c","27d873b43b849fa6e7054e9f55ffd50e64889448a1e799598e914b8e8f1141f5"),
                         ("build-model.sh","32fc080bfa276f1e349677fa98067e3a29d43e24f88b7841f7427c774be63d78")):
        assert hashlib.sha256((old/name).read_bytes()).hexdigest()==digest
        shutil.copyfile(old/name,exp/name)
    f = exp/"dummy-model.c"
    src = sub(f.read_text(),"static int vm_bus_probe(", "int vm_bus_probe(struct platform_device *pdev);\nint vm_bus_probe(")
    src = sub(src,"m[1].buf[0]=0x15;",'m[1].buf[0]=of_property_read_bool(of_root,"lab,bad-id")?0:0x15;')
    f.write_text(sub(src,"case 2:v=vm_irq;",'case 2:v=of_property_read_bool(of_root,"lab,busy")?0x80:vm_irq;'))
    src = (exp/"candidate/linux-6.18/drivers/i2c/busses/i2c-qcom-geni.c").read_text()
    statement = 'return se0_finish(word, geni_i2c_probe_observed(pdev, word));'
    # For the read-path controls only, use a virtual adapter at the same OF
    # node. All cases use the real RPMhPD, OF and platform binding code.
    (exp/"geni-vm.c").write_text(sub(src,statement,'''if (word && of_property_read_bool(pdev->dev.of_node, "lab,adapter")) {
		extern int vm_bus_probe(struct platform_device *pdev);
		se0_mark(word, 12, 3);
		return se0_finish(word, vm_bus_probe(pdev));
	}
	'''+statement))
    # A passive RAM bank never signals TCS completion. Deliver the synthetic
    # completion to the real TX handler; only the virtual kernel sees this file.
    rsc=(exp/"candidate/linux-6.18/drivers/soc/qcom/rpmh-rsc.c").read_text()
    trigger="__tcs_set_trigger(drv, tcs_id, true);"
    (exp/"rsc-vm.c").write_text(sub(rsc,trigger,trigger+"""
	if (of_property_read_bool(drv->dev->of_node, "lab,tcs-completion")) {
		unsigned long flags;
		local_irq_save(flags);
		writel_relaxed(BIT(tcs_id), drv->tcs_base + drv->regs[RSC_DRV_IRQ_STATUS]);
		tcs_tx_done(0, drv);
		writel_relaxed(0, drv->tcs_base + drv->regs[RSC_DRV_IRQ_STATUS]);
		local_irq_restore(flags);
	}"""))
    path=exp/"build-model.sh"
    mounts='--ro-bind "$p/geni-vm.c" "$src/drivers/i2c/busses/i2c-qcom-geni.c" --ro-bind "$p/rsc-vm.c" "$src/drivers/soc/qcom/rpmh-rsc.c"'
    path.write_text(sub(path.read_text(),"-- make -s",mounts+" -- make -s"))
    subprocess.run(["bash",path],check=True)

def run(exp,case):
    out=exp/("vm-"+case)
    out.mkdir()
    usb.EXP=exp
    rd, serial=usb.test_ramdisk(out)
    dt=usb.fixture(out,anchor=True)
    loads=model.setup(dt,out,case)
    synthetic=case in ("read-open","read-usb","bad-echo","busy","bad-id")
    if synthetic:
        subprocess.run(["fdtput",dt,model.RSC,"lab,tcs-completion"],check=True)
        subprocess.run(["fdtput",dt,model.SE,"lab,adapter"],check=True)
        if case != "read-open":
            prop="always-usb" if case=="read-usb" else case
            subprocess.run(["fdtput",dt,"/","lab,"+prop],check=True)
    loads.append((usb.REFERENCE/"seed.ram",usb.vm.BASE-usb.vm.GUARD))
    command=usb.vm.qemu()+["-serial","stdio","-kernel",exp/"usb-model-kernel/arch/arm64/boot/Image",
                            "-dtb",dt,"-initrd",rd,"-append","console=ttyAMA0 rdinit=/lab-start cpuidle.off=1"]
    for path,address in loads:
        command.extend(["-device",f"loader,file={path},addr={address:#x},force-raw=on"])
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,env=usb.vm.ENV) as proc:
        cap=usb.Capture(proc)
        try:
            cap.wait(lambda:b"stage=ACM_READY\n" in cap.rx,40)
            q=Query.fresh(serial[4:].encode())
            cap.send(Query(b"0"*32,q.nonce).packet())
            cap.send(q.packet())
            cap.wait(lambda:re.search(rb"\nY2QC R [^\n]+\n",cap.rx),12)
            frame,=re.findall(rb"\nY2QC R [^\n]+\n",cap.rx)
            v=q.decode(frame)
            print(v,flush=True)
            assert v["state"]=="opp_observed"
            for row in (v["early"],v["at_request"]):
                if case=="before-child":
                    assert row["rsc"]==dict(phase="command_db",result=-517)
                    assert row["pd_child"]==row["rpmhpd"]==dict(phase="unseen")
                elif case=="other-rsc":
                    assert row["rsc"]==row["pd_child"]==row["rpmhpd"]==dict(phase="unseen")
                elif case=="child-fails":
                    assert row["rpmhpd"]==dict(phase="callback_error",result=-19)
                else:
                    assert row["rpmhpd"]==dict(phase="register_provider",result=0)
                    assert row["binding"]==dict(phase="driver_callback",result=0 if synthetic else -2)
                    assert row["adapter"]["phase"]==("register_adapter" if synthetic else "se_clock")
            wanted={"read-open":dict(state="read",value=0x3f),"read-usb":dict(state="read",value=9),
                    "bad-echo":dict(state="completion_unproved"),"bad-id":dict(state="id_unsupported"),
                    "busy":dict(state="mailbox_not_idle")}.get(case,dict(state="skipped"))
            assert v["control1"]==wanted
            count=int(case in ("read-open","read-usb","bad-echo"))
            assert cap.log.count(b"Y2Q_MAIL stage 5")==cap.log.count(b"Y2Q_MAIL trigger 5")==count
            assert b"H0 forbidden opcode" not in cap.log
            (out/"result.json").write_text(json.dumps(v,indent=2)+"\n")
        finally:
            proc.terminate();proc.wait(timeout=8)
            (out/"rx.bin").write_bytes(cap.rx)
            (out/"serial.log").write_bytes(cap.log)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment",type=Path)
    parser.add_argument("case",choices=("model",*CASES))
    args=parser.parse_args()
    exp=args.experiment.resolve(strict=True)
    build(exp) if args.case=="model" else run(exp,args.case)
