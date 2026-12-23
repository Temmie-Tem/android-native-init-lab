"""Bounded VM tests. No host network or device is used."""
from pathlib import Path
import argparse
import json
import os
import re
import subprocess as sp
import sys
import time

from build_rc0 import X, PINS, recipe, read, HERE
import model
import vm

RETURN = {"wet":546,"no-udc":360,"no-enumeration":474,"stuck":354}
CASES = ["all","suppliers","link","bad-reset","bad-pipe","bad-rc","selector","no-link",
         "wrong","ones","zero","gen2","wide","hang","idle","late","already","late-service","stall-command",*RETURN]


def peer(d):
    original = read(X/"peer.c", "7a2891b3d362138dd9ce946f03711f60d5a9fd568f56366258c1437a5638d14e").decode()
    text = original.replace("int main(void)",(HERE/"auto.inc").read_text()+"\nint main(void)")
    text = text.replace("    if (!fork()) witness();","    if (!fork()) witness();\n    if (!fork()) { test_steps(); _exit(0); }")
    text = text.replace("if (!fork()) witness();", "if (number(\"/action\") != 5 && !fork()) witness();")
    (d/"peer.c").write_text(text)
    sp.run(["aarch64-linux-gnu-gcc","-Os","-static","-s","-Werror","-Wall","-Wextra","-I",d/"candidate",
            d/"peer.c","-o",d/"peer"],check=True,timeout=30)


def run(d, name, case, login=False):
    out = d/name
    out.mkdir()
    pair, _ = vm.boot.verify_package(d)
    dt, loads = vm.fixture(out, case)
    seeds = model.populate(dt,d/"candidate/board.dtb",case)
    rd = d/"candidate/initrd.gz"
    if case not in RETURN:
        what = "channels" if login else "action"
        val = 7 if login else {"idle":0,"suppliers":1,"link":2,"late":4,"late-service":5}.get(case,3)
        (out/what).write_text(str(val)+"\n")
        manifest = out/"overlay.list"
        manifest.write_text(f"file /lab-host {d}/peer 0700 0 0\nfile /{what} {out/what} 0400 0 0\n")
        both = out/"vm.gz"
        both.write_bytes(rd.read_bytes()+recipe(d,d).archive(manifest))
        rd = both
    log = out/"console.log"
    cmd = ["timeout","-k","4","170" if login else "120",*vm.usb.vm.qemu(),"-no-reboot","-serial","file:"+str(log),
           "-kernel",d/"usb-model-kernel/arch/arm64/boot/Image","-dtb",dt,"-initrd",rd,
           "-append","console=ttyAMA0 cpuidle.off=1 rdinit=/init"]
    for path,addr in loads:
        cmd += ["-device", f"loader,file={path},addr={addr:#x},force-raw=on"]
    for addr,value,size in seeds:
        cmd += ["-device",f"loader,addr={addr:#x},data={value:#x},data-len={size}"]
    if login:
        cmd += ["-device","virtio-serial-device"]
        for i in range(1,8):
            cmd += ["-chardev",f"socket,id=s{i},path=ch{i},server=on,wait=off",
                    "-device",f"virtserialport,chardev=s{i},name=ncm{i},nr={i}"]
    else:
        cmd += ["-icount","shift=2,sleep=off"]
    with (out/"qemu.log").open("wb") as err, sp.Popen(cmd,cwd=out,stdin=sp.DEVNULL,stdout=err,
                                                     stderr=err,env=vm.usb.vm.ENV) as guest:
        try:
            if login:
                from ssh_test import exercise
                exercise(d,out,guest)
            else:
                assert guest.wait(timeout=130)==0
        finally:
            if guest.poll() is None:
                guest.terminate()
                guest.wait(timeout=10)
    if not login:
        check(out,case,pair)
    if rd.parent==out:
        rd.unlink()


def check(out,case,pair):
    raw = (out/"console.log").read_bytes()
    assert not any(s in raw for s in (b"WARNING:", b"Kernel panic", b"Oops:", b"H0_ERROR", b"Y2Q_MAIL unexpected"))
    assert raw.count(b"Y2Q_MODEL write 88f 2b")==raw.count(b"Y2Q_MODEL write ")==1
    ts, = re.findall(rb"\[\s*([\d.]+)\] Y2Q_MODEL write",raw)
    assert abs(float(ts)-(474 if case=="late-service" else RETURN.get(case,552)))<.1 and raw.count(b"Restarting system")==1
    assert raw.count(b"Y2Q_MAIL trigger 6")==int(case not in ("already","wet","no-udc","stuck"))
    events = re.findall(rb"Y2Q_RC0 request=(\w+)",raw)
    assert events in ([],[b"binding"],[b"binding",b"training"],[b"binding",b"training",b"reading"])
    assert raw.count(b"Y2Q_RC0 reads=1")<=1
    line = b""
    if case=="late-service":
        assert b"SIM late connect" in raw and b"SIM no late service" in raw
        assert b"ttyACM0: USB ACM device" in raw and not events and b"SIM pin" not in raw
    elif case in RETURN:
        assert not events and b"SIM pin" not in raw
    else:
        blob, = re.findall(rb"H0_ACM 00 480 (.*?)H0_ACM_END",raw,re.S)
        lines = blob.splitlines()
        assert len(lines)>=3 and len(set(lines))==1
        line = lines[0]
        assert len(line)<512 and line.startswith(b"S20PLUS_Y2Q_MAINLINE_V1 id="+pair["nonce"].encode()+b" pid=1 timer=1 ")
        result = line.split(b" Y2Q_RC0 ")[1]
        if case in ("late","idle"):
            assert not events and result==b"idle" and b"SIM pin" not in raw
        else:
            assert raw.index(b"stage=ARMED") < raw.index(b"Y2Q_RC0 request=binding") < raw.index(b"SIM pin0=0")
            if case=="suppliers":
                assert result==b"ready wl_bind=0 qmp=0" and b"SIM pin1" not in raw
            elif case in ("bad-reset","bad-pipe","selector"):
                label={"bad-reset":b"qmp_pcie_reset_init=", "bad-pipe":b"devm_clk_bulk_get=",
                       "selector":b"qmp_pcie_get_4ln_config=-524"}[case]
                assert label in result and b" end=-" in result and b"SIM pin1" not in raw
            elif case=="stall-command":
                assert b"rc=-110" in result and b"end=-110" in result and b"SIM pin1" not in raw
            elif case=="hang":
                assert result.startswith(b"training ") and result.endswith(b" ltssm=0")
            elif case=="bad-rc":
                assert b"pciephy=" in result and b" end=-" in result
            else:
                assert all(s in result for s in [b"wl_bind=0 qmp=0 rc=0",b"reset=0",b"qmp_off=0",b"wlan_off=0"])
                active = case not in ("link","no-link","gen2","wide")
                assert (b"reads=1" in result)==active
                good=case in ("all","already","link")
                assert result.endswith(b" end=0")==good
                if case=="link":
                    assert b"link_only=1" in result
                if good and active:
                    assert b"vendor=5348 device=17525" in result
                pins=re.findall(rb"SIM (pin[01]=[01])",raw)
                assert pins[:3]==[b"pin0=0",b"pin1=0",b"pin1=0"] and pins[-4:]==[b"pin0=1",b"pin1=1",b"pin1=0",b"pin0=0"]
    result=dict(case=case,pon=float(ts),requests=len(events),reads=raw.count(b"Y2Q_RC0 reads=1"),
                bytes=len(line)+1 if line else 0)
    (out/"result.json").write_text(json.dumps(result)+"\n")
    print(result,flush=True)


if __name__=="__main__":
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("exp",type=Path)
    p.add_argument("cases",nargs="*")
    a=p.parse_args()
    d=a.exp.resolve(strict=True)
    assert __debug__ and d.parent == vm.BASE.parent and d.name.startswith("s20plus-y2q-7-rc0-ssh-")
    read(d/"usb-model-kernel/.config",PINS["model"][1])
    peer(d)
    for case in a.cases or CASES:
        assert case in CASES+["login"]
        run(d,"vm-"+case,case,case=="login")
