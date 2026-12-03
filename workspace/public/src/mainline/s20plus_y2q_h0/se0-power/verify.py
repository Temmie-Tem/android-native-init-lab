"""Exercise the packaged PID 1 and the real supplier drivers using virtual MMIO and Command DB."""
import argparse
import json
from pathlib import Path
import re
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import verify_acm_nonce_h0 as usb
from wire import Query

CASES = ("before-child", "child-fails", "opp-disabled", "provider-ready", "other-rsc")
RSC = "/soc@0/rsc@18200000"
PD = RSC + "/power-controller"
QUP = "/soc@0/geniqup@9c0000"
SE = QUP + "/i2c@980000"

class OppModelQuery(Query):
    """The OPP-enabled guest is used only in the host-side positive control."""
    def decode(self, frame):
        return self._decode_words(frame)

def setup(dt, out, case):
    def prop(*args):
        subprocess.run(["fdtput", *args], check=True)
    def node(n, compat=None):
        prop("-pc", dt, n)
        if compat:
            prop("-ts", dt, n, "compatible", compat)
    def cells(n, k, *values):
        prop("-tx", dt, n, k, *(format(v, "x") for v in values))
    prop("-ts", dt, "/", "compatible", "samsung,y2q", "linux,dummy-virt")
    for path in ("/soc@0", QUP):
        node(path, "simple-bus")
        cells(path, "#address-cells", 2)
        cells(path, "#size-cells", 2)
        cells(path, "ranges")
    rsc = RSC if case != "other-rsc" else "/soc@0/rsc@18210000"
    pd = rsc + "/power-controller"
    node(rsc, "qcom,rpmh-rsc")
    cells(rsc, "reg", 0, 0x52000000, 0, 0x10000)
    prop("-ts", dt, rsc, "reg-names", "drv-0")
    cells(rsc, "qcom,drv-id", 0)
    cells(rsc, "qcom,tcs-offset", 0xd00)
    cells(rsc, "qcom,tcs-config", 2,2,0,3,1,3,3,1)
    cells(rsc, "interrupts", 0,95,4)
    node(pd, "qcom,sm8250-rpmhpd")
    cells(pd, "#power-domain-cells", 1)
    cells(pd, "phandle", 0xbeef)
    # Use the power controller's single OPP table from this candidate's DT.
    board = out.parent / "candidate/board.dtb"
    table = PD + "/opp-table"
    def prop_value(kind, n, k):
        return subprocess.check_output(["fdtget", "-t" + kind, board, n, k], text=True).split()
    modeled_table = pd + "/opp-table"
    node(modeled_table, prop_value("s", table, "compatible")[0])
    cells(modeled_table, "phandle", 0xcafe)
    cells(pd, "operating-points-v2", 0xcafe)
    for opp in subprocess.check_output(["fdtget","-l",board,table], text=True).split():
        node(modeled_table + "/" + opp)
        level, = prop_value("x", table + "/" + opp, "opp-level")
        cells(modeled_table + "/" + opp, "opp-level", int(level,16))
    node(SE, "qcom,geni-i2c")
    cells(SE, "reg", 0, 0x980000, 0, 0x4000)
    cells(SE, "power-domains", 0xbeef, 0)
    for name, addr in (("regs", 0x52000000), ("cmd-db", 0x54000000)):
        path = f"/reserved-memory/{name}@{addr:x}"
        node(path, "qcom,cmd-db" if name == "cmd-db" and case != "before-child" else None)
        cells(path, "reg", 0, addr, 0, 0x10000)
        cells(path, "no-map")
    registers = bytearray(0x10000)
    struct.pack_into("<I", registers, 0, 0x20700)
    struct.pack_into("<I", registers, 4, 1 << 24)
    struct.pack_into("<I", registers, 12, 8 | 16 << 27)
    db = bytearray(4096)
    resources = ["cx.lvl","mx.lvl","ebi.lvl","gfx.lvl","lcx.lvl","lmx.lvl","mmcx.lvl"]
    if case == "child-fails":
        resources.remove("cx.lvl")
    struct.pack_into("<I4s", db, 0, 1, bytes.fromhex("db30030c"))
    struct.pack_into("<8H", db, 8, 3, 0, 24 * len(resources), len(resources), 0x100, 0, 0, 0)
    for i, name in enumerate(resources):
        struct.pack_into("<8sIIIHH", db, 144+24*i, name.encode(), 0,0,0x30010+4*i,2,0)
    # One zero-level ARC entry needs no upward performance vote in this model.
    db_file = out / "db.bin"
    reg_file = out / "regs.bin"
    db_file.write_bytes(db)
    reg_file.write_bytes(registers)
    return [(reg_file, 0x52000000), (db_file, 0x54000000)]

def run(exp, case):
    out = exp / ("vm-power-" + case)
    out.mkdir()
    usb.EXP = exp
    ramdisk, serial = usb.test_ramdisk(out)
    dt = usb.fixture(out, anchor=True)
    loads = setup(dt, out, case)
    loads.append((usb.REFERENCE / "seed.ram", usb.vm.BASE-usb.vm.GUARD))
    model = "usb-opp-kernel" if case == "provider-ready" else "usb-model-kernel"
    command = usb.vm.qemu() + ["-serial","stdio","-kernel",exp/model/"arch/arm64/boot/Image",
        "-dtb",dt,"-initrd",ramdisk,"-append","console=ttyAMA0 rdinit=/lab-start cpuidle.off=1"]
    for path, addr in loads:
        command.extend(["-device", f"loader,file={path},addr={addr:#x},force-raw=on"])
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=usb.vm.ENV) as guest:
        capture = usb.Capture(guest)
        try:
            capture.wait(lambda: b"stage=ACM_READY\n" in capture.rx, 38)
            query_type = OppModelQuery if case == "provider-ready" else Query
            query = query_type.fresh(serial[4:].encode())
            capture.send(query.packet())
            capture.wait(lambda: re.search(rb"\nY2QC R [^\n]+\n", capture.rx), 8)
            frame, = re.findall(rb"\nY2QC R [^\n]+\n", capture.rx)
            result = query.decode(frame)
            print(json.dumps(result), flush=True)
            assert result["state"] == "power_observed"
            for row in (result["early"], result["at_request"]):
                assert row["creation"]["phase"] == "registered" and row["match"] == "matched"
                if case == "other-rsc":
                    assert all(row[n] == {"phase":"unseen"} for n in ("rsc","pd_child","rpmhpd"))
                elif case == "before-child":
                    assert row["rsc"] == {"phase":"command_db","result":-517}
                    assert row["pd_child"] == row["rpmhpd"] == {"phase":"unseen"}
                else:
                    assert row["rsc"] == {"phase":"populate_children","result":0}
                    assert row["pd_child"] == {"phase":"device_add","result":0}
                    if case == "child-fails":
                        assert row["rpmhpd"] == {"phase":"callback_error","result":-19}
                    elif case == "opp-disabled":
                        assert row["rpmhpd"] == {"phase":"register_provider","result":-95}
                    else:
                        assert row["rpmhpd"] == {"phase":"register_provider","result":0}
                        assert row["binding"] == {"phase":"driver_callback","result":-2}
                if case in ("before-child","child-fails","opp-disabled"):
                    assert row["binding"] == {"phase":"suppliers","result":-517,"supplier":"power_controller"}
            (out/"result.json").write_text(json.dumps(result, indent=2)+"\n")
        finally:
            guest.terminate()
            guest.wait(timeout=8)
            (out/"rx.bin").write_bytes(capture.rx)
            (out/"serial.log").write_bytes(capture.log)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", type=Path)
    parser.add_argument("case", choices=CASES)
    args = parser.parse_args()
    run(args.experiment.resolve(strict=True), args.case)
