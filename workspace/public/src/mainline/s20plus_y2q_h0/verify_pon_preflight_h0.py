"""Drive the packaged read-only PON PID 1 on a diskless virtual USB bus."""
import argparse
import json
import re
import subprocess

from build_pon_preflight_h0 import EXP
import verify_acm_nonce_h0 as usb
import pon_preflight_wire as wire

CASES = ("dvdd", "warm", "unavailable", "stale-build")


def model():
    src = EXP/"candidate/linux-6.18"
    obj = EXP/"usb-model-kernel"
    obj.mkdir(exist_ok=True)
    (obj/".config").write_bytes((EXP/"candidate/kernel-build/.config").read_bytes())
    subprocess.run([src/"scripts/config","--file",obj/".config","-e","USB","-e","USB_ACM","-e","USB_DUMMY_HCD"],check=True)
    udc = src/"drivers/usb/gadget/udc/core.c"
    source = udc.read_text()
    anchor = 'kobject_name(&gadget->dev.parent->kobj));'
    assert source.count(anchor)==1
    udc_model = EXP/"model-udc.c"
    udc_model.write_text(source.replace(anchor,'!strcmp(kobject_name(&gadget->dev.parent->kobj), "dummy_udc.0") ? "a600000.usb" : '+anchor))
    backend = src/"kernel/y2q-ufs.h"
    source = backend.read_text()
    anchor = 'if (!of_machine_is_compatible("samsung,y2q"))'
    assert source.count(anchor)==1
    model_input = '''if (of_machine_is_compatible("lab,pon-snapshot")) {
		u8 raw[12];
		if (of_property_read_u8_array(of_root, "lab,key", raw, 12))
			return -ENODEV;
		memcpy(y2q_pon_snapshot.key, raw, 12);
		y2q_pon_snapshot.subtype = 4;
		y2q_pon_snapshot.reason[0] = 1;
		y2q_pon_snapshot.reason[2] = 32;
		y2q_pon_snapshot.reason[3] = 128;
		return 0;
	}
	'''
    backend_model = EXP/"model-pon.h"
    backend_model.write_text(source.replace(anchor,model_input+anchor))
    subprocess.run(["bwrap","--ro-bind","/","/","--dev","/dev","--proc","/proc","--tmpfs","/tmp",
                    "--unshare-net","--bind",EXP,EXP,"--ro-bind",udc_model,udc,
                    "--ro-bind",backend_model,backend,"--","make","-s","-C",src,f"O={obj}","ARCH=arm64",
                    "CROSS_COMPILE=aarch64-linux-gnu-","-j14","olddefconfig","Image"],check=True)


def run(case):
    out = EXP/("vm-"+case)
    out.mkdir()
    usb.EXP = EXP
    rd,serial = usb.test_ramdisk(out)
    dt = usb.fixture(out,anchor=True)
    if case != "unavailable":
        subprocess.run(["fdtput","-ts",dt,"/","compatible","lab,pon-snapshot","linux,dummy-virt"],check=True)
        keys = [0]*12
        keys[8:]=[14,6,1 if case=="warm" else 8,128]
        subprocess.run(["fdtput","-t","bx",dt,"/","lab,key",*(format(v,"x") for v in keys)],check=True)
    cmd = usb.vm.qemu()+["-serial","stdio","-kernel",EXP/"usb-model-kernel/arch/arm64/boot/Image",
                         "-dtb",dt,"-initrd",rd,"-append","console=ttyAMA0 rdinit=/lab-start cpuidle.off=1",
                         "-device",f"loader,file={usb.REFERENCE/'seed.ram'},addr={usb.vm.BASE-usb.vm.GUARD:#x},force-raw=on"]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=usb.vm.ENV) as guest:
        cap=usb.Capture(guest)
        try:
            cap.wait(lambda: usb.acm(bytes(cap.rx),serial,serial[4:]) is not None,30)
            nonce,req = wire.request(serial)
            if case=="stale-build":
                req=req.replace(serial[4:].encode(),b"0"*32)
            (out/"request.bin").write_bytes(req)
            cap.send(req[:-1]);cap.send(req[-1:])
            if case=="stale-build":
                cap.wait(lambda:b"stage=REQUEST_INVALID" in cap.log,4)
                assert b"Y2QP R" not in cap.rx
                result=None
            else:
                cap.wait(lambda:re.search(rb"\nY2QP R [^\n]+\n",cap.rx) and b"stage=REPLY_COMPLETE" in cap.log,6)
                frame,=re.findall(rb"\nY2QP R [^\n]+\n",cap.rx)
                (out/"reply.bin").write_bytes(frame)
                result=wire.response(frame,serial,nonce)
                if case=="unavailable":
                    assert result==dict(state="unavailable",errno=-19)
                else:
                    assert result["both_s2_mode"] == (8 if case=="dvdd" else 1) and result["both_s2_enabled"]
                    assert not result["resin_s2_enabled"] and not result["power_s2_enabled"]
        finally:
            guest.terminate()
            guest.wait(timeout=5)
            (out/"console.log").write_bytes(cap.log)
            (out/"acm-rx.bin").write_bytes(cap.rx)
    (out/"result.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case",choices=("model",*CASES))
    case=parser.parse_args().case
    if case=="model":
        model()
    else:
        run(case)
