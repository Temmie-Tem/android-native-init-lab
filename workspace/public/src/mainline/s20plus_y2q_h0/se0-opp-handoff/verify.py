"""Validate the exact y2q AP at the raw handoff and through a no-USB boot."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import time

import reader
from build_consolidated import local_adapter

parent = local_adapter(reader.PARENT / "verify.py",
    "5a6e60922ad33f39762909878842c764df1e06b37b2c9d5b2c586c090d2ff08e",
    [("import reader\n", ""), ("seed = usb.REFERENCE / \"seed.ram\"", "seed = selected_seed(exp, case)")],
    {"reader": reader, "selected_seed": lambda exp, case: parent.usb.REFERENCE / "seed.ram" if case == "no-anchor"
     else exp / "handoff-check-normal/after-entry.ram"})
usb = parent.usb
EARLY = ("normal", "no-geometry", "header-changed")


def symbols(path):
    return {row.split()[2]: int(row.split()[0], 16)
            for row in path.read_text().splitlines() if len(row.split()) == 3}


def physical_window(seed):
    pos = struct.unpack_from("<I", seed, usb.vm.GUARD + 8)[0] % usb.vm.RING
    return usb.vm.GUARD + usb.vm.HEADER + (pos if pos >= 256 else usb.vm.RING) - 256


def dt_spec(exp, output, layout, case):
    stock = exp.parent / "s20plus-y2q-mainline-compose-20261123/input-0.dtb"
    output.write_bytes(stock.read_bytes())
    def set_prop(*args):
        subprocess.run(["fdtput", *args], check=True)
    set_prop("-ts", output, "/", "compatible", "qcom,y2q", "qcom,kona")
    set_prop("-tx", output, "/chosen", "linux,initrd-end", "0", f'{layout["IN_RD_END"]:x}')
    # The retained generic loader fixture starts its RAM at a0000000.
    # Extend the VM's single input bank to cover the seeded Samsung log.
    set_prop("-tx", output, "/memory", "reg", "0", "9f000000", "0", "11000000")
    text = subprocess.check_output(["fdtget", "-ts", output, "/chosen", "bootargs"], text=True).strip()
    args = [arg for arg in text.split() if not arg.startswith("sec_log=")]
    if case != "no-geometry":
        args.append("sec_log=0x200000@0x9f200000")
    set_prop("-ts", output, "/chosen", "bootargs", " ".join(args))


def gdb_script(sock, paths, seed, dest, witness, case, original):
    base = usb.vm.BASE - usb.vm.GUARD
    log_size = seed.stat().st_size
    change = ""
    if case == "header-changed":
        change = f"python gdb.selected_inferior().write_memory({usb.vm.BASE}, bytes([{original[usb.vm.GUARD] ^ 1}]))\n"
    # Break before primary_entry, then just after the inline recorder while
    # translations and caching still match the reviewed entry conditions.
    return f"""set pagination off
set confirm off
target remote {sock}
thbreak *{dest:#x}
continue
python
from pathlib import Path
def cut(at, path):
    assert int(gdb.parse_and_eval("$pc")) == at
    raw = gdb.selected_inferior().read_memory({base}, {log_size})
    Path(path).write_bytes(bytes(raw))
cut({dest}, {str(paths[0])!r})
dt = int(gdb.parse_and_eval("$x0"))
mem = gdb.selected_inferior().read_memory
length = int.from_bytes(bytes(mem(dt + 4, 4)), "big")
assert 40 <= length <= 262144
Path({str(paths[0].parent / "output.dtb")!r}).write_bytes(bytes(mem(dt, length)))
end
info registers x6 x7 x8 x15 cpsr
{change}thbreak *{witness:#x}
continue
python cut({witness}, {str(paths[1])!r})
detach
"""


def early(exp, case):
    pair, image = parent.verify_package(exp)
    candidate = exp / "candidate"
    handoff = candidate / "handoff"
    seal = json.loads((handoff / "result.json").read_bytes())
    cfg = seal["layout"]
    dest = cfg["OUT_KERNEL"]
    syms = symbols(image.parents[3] / "System.map")
    point = dest + syms["y2q_primary_witness_done"] - syms["_text"]
    assert dest < point < dest + image.stat().st_size
    out = exp / ("handoff-check-" + case)
    out.mkdir()
    stock = out / "input.dtb"
    dt_spec(exp, stock, cfg, case)
    trampoline = out / "entry-point.bin"
    address = cfg["SRC_MIN"] + 0x8000
    trampoline.write_bytes(struct.pack("<IIIIQQ", 0x58000080, 0x580000a1, 0xd61f0020,
                                       0xd503201f, cfg["IN_FDT"], address))
    seed = usb.REFERENCE / "seed.ram"
    original = seed.read_bytes()
    expected = reader.early_frames(pair["nonce"])
    captures = (out / "before-entry.ram", out / "after-entry.ram")
    with tempfile.TemporaryDirectory() as tmp:
        sock = Path(tmp) / "gdb"
        args = usb.vm.qemu() + ["-serial", "none", "-S", "-gdb", f"unix:{sock},server=on,wait=off"]
        for path, addr in (
            (handoff / "handoff.bin", address), (stock, cfg["IN_FDT"]),
            (handoff / "bound-initrd.gz", cfg["IN_RD"]), (trampoline, 0x41000000),
            (seed, usb.vm.BASE - usb.vm.GUARD),
        ):
            args.extend(["-device", f"loader,file={path},addr={addr:#x},force-raw=on"])
        args.extend(["-device", "loader,addr=0x41000000,cpu-num=0"])
        script = out / "capture.gdb"
        script.write_text(gdb_script(sock, captures, seed, dest, point, case, original))
        with (out / "qemu.log").open("wb") as qlog, subprocess.Popen(
                args, stdout=qlog, stderr=qlog, env=usb.vm.ENV) as proc:
            try:
                end = time.monotonic() + 6
                while not sock.exists():
                    if proc.poll() is not None or time.monotonic() >= end:
                        raise RuntimeError("virtual ARM64 debugger unavailable")
                    time.sleep(0.02)
                with (out / "gdb.log").open("wb") as glog:
                    subprocess.run([usb.vm.GDB, "-nx", "-q", "-batch", "-x", script],
                                   stdout=glog, stderr=glog, timeout=40, check=True)
            finally:
                proc.terminate()
                proc.wait(timeout=10)
    window = physical_window(original)
    expected_counts = {
        "normal": ((1, 0), (1, 1)), "no-geometry": ((0, 0), (0, 0)),
        "header-changed": ((1, 0), (1, 0)),
    }[case]
    summaries = {}
    for number, capture in enumerate(captures):
        raw = capture.read_bytes()
        want = bytearray(original)
        if expected_counts[number][0]:
            want[window+160:window+200] = expected["prebranch"]
        if expected_counts[number][1]:
            want[window+200:window+240] = expected["primary-entry"]
        if case == "header-changed" and number == 1:
            want[usb.vm.GUARD] ^= 1
        assert raw == want, (case, capture.name, "unexpected reserved RAM write")
        bb = exp.parent / "s20plus-y2q-fdt-d0-20261123/busybox"
        stock_view = usb.vm.stock_snapshot(raw[usb.vm.GUARD:-usb.vm.GUARD])
        decoded = parent.scan(stock_view, pair["nonce"], bb)
        assert tuple(decoded["early"].values()) == expected_counts[number], decoded
        summaries[capture.stem] = decoded
    (out / "result.json").write_text(json.dumps(summaries, indent=2) + "\n")
    print(case, summaries)


def late(exp, case):
    parent.vm(exp, case)
    result = json.loads((exp / ("vm-checkpoints-" + case) / "result.json").read_bytes())
    assert tuple(result["early"].values()) == ((0, 0) if case == "no-anchor" else (1, 1)), result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", type=Path)
    parser.add_argument("case", choices=(*EARLY, *parent.CASES))
    args = parser.parse_args()
    exp = args.experiment.resolve(strict=True)
    early(exp, args.case) if args.case in EARLY else late(exp, args.case)
