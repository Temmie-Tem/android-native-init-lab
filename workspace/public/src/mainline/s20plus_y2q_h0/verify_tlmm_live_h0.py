"""Exercise the packaged Image at ARM64 instruction boundaries, without a USB device."""
import argparse
import json
import re
from pathlib import Path
import struct
import subprocess
import tempfile
import time

from build_tlmm_live_h0 import EXP, OUT
from tlmm_live_h0 import report, return_snapshot
from verify_tlmm_direction_h0 import load_instruction
from verify_tlmm_gpio_h0 import FIXTURE_SHA, REFERENCE, prior, vm


def fixture(out, anchor):
    dt = out / "virt.dtb"
    data = (prior.EXP / "verified-ready/virt.dtb").read_bytes()
    assert vm.sha(data) == FIXTURE_SHA
    dt.write_bytes(data)
    vm.dt_change(dt, "-ti", "/pinctrl@f100000", "gpio-reserved-ranges", "20", "4", "40", "4")
    if not anchor:
        # The same no-map RAM remains present; only the writer's DT admission fails.
        vm.dt_change(dt, "-ts", vm.REGION, "status", "okay")
    return dt


def first_trigger(obj):
    asm = subprocess.check_output(["aarch64-linux-gnu-objdump", "-d",
        "--disassemble=deferred_probe_initcall", obj/"vmlinux"], text=True)
    calls = re.findall(r"^\s*([0-9a-f]+):.*\bbl\s+\w+ <driver_deferred_probe_trigger[^>]*>", asm, re.M)
    assert calls
    return int(calls[0], 16)


def trace(socket, out, obj, idle):
    names = ("tlmm", "progress", "recording", "y2q_open", "y2q_direction_before",
             "y2q_direction_return", "y2q_flush", "y2q_progress")
    symbols = {}
    for addr, _, name in (line.split() for line in (obj / "System.map").read_text().splitlines()):
        if name in names:
            assert name not in symbols
            symbols[name] = int(addr, 16)
    mmio, _ = load_instruction(obj)
    from verify_tlmm_gpio_h0 import trace as prior_trace
    prefix = prior_trace(socket, out, symbols, "ready").split("reach(symbols['y2q_open'])")[0]
    code = prefix + f"""
import json
out = Path({str(out)!r})
def word(addr):
    return int.from_bytes(bytes(gdb.selected_inferior().read_memory(addr,4)), 'little')
rows = {{}}
def sample(name):
    save(name)
    worker = word(symbols['tlmm']+4)
    flags = word(symbols['progress'])
    anchor = bytes(gdb.selected_inferior().read_memory(symbols['recording'],1))[0]
    rows[name] = [((worker >> 25) & 7) * 256 + (flags & 255), anchor]
reach(symbols['y2q_open'])
work = reg('x0')
"""
    if idle:
        # Controlled no-work case: suppress only the first trigger in the VM.
        code += f"reach({first_trigger(obj)})\ngdb.execute('set $pc=$pc+4')\n"
    else:
        code += f"""
reach(symbols['y2q_direction_before'], lambda: reg('x1') == 24)
reach({mmio})
sample('before24')
reach(symbols['y2q_direction_return'], lambda: reg('x0') == 24)
resume, sp = reg('x30'), reg('sp')
reach(resume, lambda: reg('sp') == sp)
sample('returned24')
reach(symbols['y2q_flush'], lambda: reg('x0') == work and reg('x1') == 5)
resume, sp = reg('x30'), reg('sp')
reach(resume, lambda: reg('sp') == sp)
sample('after-wait')
"""
    return code + """
reach(symbols['y2q_progress'], lambda: reg('x0') == 309)
sample('outer-return')
(out/'ram.json').write_text(json.dumps(rows))
end
detach
"""


def verify(out, anchor, idle):
    out.mkdir(exist_ok=False)
    obj = OUT / "kernel-build"
    dt = fixture(out, anchor)
    seed = REFERENCE / "seed.ram"
    with tempfile.TemporaryDirectory() as tmp:
        socket = Path(tmp) / "gdb"
        script = out / "trace.gdb"
        script.write_text(trace(socket, out, obj, idle))
        args = vm.qemu() + ["-serial","stdio","-kernel",obj/"arch/arm64/boot/Image","-initrd",OUT/"initrd.gz",
            "-dtb",dt,"-append","console=ttyAMA0 rdinit=/init cpuidle.off=1","-S","-gdb",f"unix:{socket},server=on,wait=off",
            "-device", f"loader,file={seed},addr={vm.BASE-vm.GUARD:#x},force-raw=on"]
        with (out/"console.log").open("wb") as log, subprocess.Popen(args,env=vm.ENV,stdout=log,stderr=log) as guest:
            try:
                end=time.monotonic()+8
                while not socket.exists() and guest.poll() is None and time.monotonic()<end:
                    time.sleep(.02)
                with (out/"gdb.log").open("wb") as debug:
                    subprocess.run([vm.GDB,"-nx","-q","-batch","-x",script],stdout=debug,stderr=debug,timeout=60,check=True)
            finally:
                guest.terminate()
    nonce = json.loads((OUT/"stage.json").read_bytes())["nonce"]
    baseline = seed.read_bytes()
    offset = vm.GUARD + vm.HEADER + (struct.unpack_from("<I",baseline,vm.GUARD+8)[0] % vm.RING) - 256
    result = {}
    expected = {"before24": (3,False,None), "returned24":(7,False,None),
                "after-wait":(7,True,None), "outer-return":(0,False,False) if idle else (7,True,True)}
    for name,(value,armed) in json.loads((out/"ram.json").read_bytes()).items():
        raw = (out/(name+".ram")).read_bytes()
        assert bool(armed) == anchor and raw[:offset] == baseline[:offset] and raw[offset+240:] == baseline[offset+240:]
        assert anchor or raw == baseline
        facts = report(value)
        assert (value >> 8, facts["wait_completed"],facts["outer_return"]) == expected[name]
        saved = vm.stock_snapshot(raw[vm.GUARD:-vm.GUARD])
        decoded = return_snapshot(saved,nonce)
        if anchor:
            rows, = decoded["windows"]
            assert facts in rows
            assert not any(row["gpio24_return"] and not facts["gpio24_return"] or
                           row["wait_completed"] and not facts["wait_completed"] or
                           row["outer_return"] is not None and facts["outer_return"] is None for row in rows)
        else:
            assert not decoded["windows"]
        result[name]=dict(ram=value,events=facts,retained=decoded)
    (out/"checks.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("case",choices=("ready","no-anchor","idle"))
    args=ap.parse_args()
    verify(EXP/args.case, args.case!="no-anchor", args.case=="idle")
