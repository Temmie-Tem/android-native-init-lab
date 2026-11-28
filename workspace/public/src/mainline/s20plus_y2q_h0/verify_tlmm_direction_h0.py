"""Compare actual ARM64 MMIO loads, caller returns and authenticated RAM pairs."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import time

from build_tlmm_direction_h0 import OUT
from tlmm_direction_h0 import TILES, decode
from verify_tlmm_gpio_h0 import FIXTURE_SHA, REFERENCE, prior, vm

NODE = "/soc@0/pinctrl@f100000"
CUTS = (0, 4, 44, 133, 180)


def prop(tree, node, name, fmt="x"):
    words = subprocess.check_output(["fdtget", "-t" + fmt, tree, node, name], text=True).split()
    return [int(word, 16) for word in words] if fmt == "x" else words


def resources(tree, node):
    names, cells = prop(tree, node, "reg-names", "s"), prop(tree, node, "reg")
    assert len(cells) == 4 * len(names) and cells[::4] == cells[2::4] == [0] * len(names)
    return dict(zip(names, zip(cells[1::4], cells[3::4]), strict=True))


def plan(board, model):
    src = (OUT / "linux-6.18/drivers/pinctrl/qcom/pinctrl-sm8250.c").read_text()
    groups = {int(index): tile.lower() for index, pin, tile in
              re.findall(r"\[(\d+)\] = PINGROUP\((\d+), (WEST|SOUTH|NORTH),", src) if index == pin}
    assert sorted(groups) == list(range(180)) and "[180] = UFS_RESET(ufs_reset, 0xb8000)" in src
    groups[180] = "south"
    banks = resources(board, NODE)
    virt = resources(model, "/pinctrl@f100000")
    start, count = prop(board, NODE, "gpio-reserved-ranges")
    assert (start, count) == (40, 4)
    rows = []
    for pin, tile in sorted(groups.items()):
        if start <= pin < start + count:
            continue
        offset = 0xb8000 if pin == 180 else pin * 0x1000
        assert offset + 4 <= min(banks[tile][1], virt[tile][1])
        rows.append(dict(gpio=pin, tile=tile, offset=offset, board_pa=banks[tile][0]+offset,
                         model_pa=virt[tile][0]+offset))
    return rows


def load_instruction(obj):
    asm = subprocess.check_output(["aarch64-linux-gnu-objdump", "-d", "--disassemble=msm_gpio_get_direction",
                                   obj / "vmlinux"], text=True)
    tail = asm.split("<y2q_direction_before>")[1]
    match, = re.findall(r"^\s*([0-9a-f]+):\s+[0-9a-f]+\s+ldr\s+w\d+, \[(x\d+)\]\n"
                        r"\s*[0-9a-f]+:\s+[0-9a-f]+\s+dmb\s+oshld", tail, re.M)
    return int(match[0], 16), match[1]


def trace(out, socket, symbols, mmio, addr_reg, mode):
    return f"""set pagination off
set confirm off
target remote {socket}
python
import gdb, json, re
from pathlib import Path
out = Path({str(out)!r})
syms = {symbols!r}
def reg(name): return int(gdb.parse_and_eval('$'+name)) % (1<<64)
def breakpoint(addr):
    return gdb.Breakpoint('*'+hex(addr), type=gdb.BP_HARDWARE_BREAKPOINT, internal=True)
def go():
    gdb.execute('continue', to_string=True)
    return reg('pc')
def cut(name):
    gdb.execute('maintenance packet Qqemu.PhyMemMode:1', to_string=True)
    raw = gdb.selected_inferior().read_memory({vm.BASE-vm.GUARD}, {vm.LENGTH+2*vm.GUARD})
    (out/(name+'.ram')).write_bytes(bytes(raw))
    gdb.execute('maintenance packet Qqemu.PhyMemMode:0', to_string=True)
bp = breakpoint(syms['y2q_open'])
assert go() == syms['y2q_open']
bp.delete()
rows = []
if {mode == "ready"!r}:
    bps = [breakpoint(a) for a in (syms['y2q_direction_before'], {mmio}, syms['y2q_direction_return'])]
    for _ in range(177):
        assert go() == syms['y2q_direction_before']
        pin, tile, offset = [reg('x'+str(i)) & 0xffffffff for i in (1,2,3)]
        assert go() == {mmio}
        address = reg({addr_reg!r})
        translated = gdb.execute('monitor gva2gpa '+hex(address), to_string=True)
        physical = int(re.search(r'0x[0-9a-fA-F]+', translated).group(), 16)
        if pin in {CUTS!r}: cut('before-'+str(pin))
        bps[1].enabled = False
        gdb.execute('stepi', to_string=True)
        assert reg('pc') == {mmio + 4}
        bps[1].enabled = True
        assert go() == syms['y2q_direction_return'] and reg('x0') & 0xffffffff == pin
        if pin in {CUTS!r}:
            ret, sp = reg('x30'), reg('sp')
            caller = breakpoint(ret)
            assert go() == ret and reg('sp') == sp
            caller.delete()
            cut('returned-'+str(pin))
        rows.append([pin,tile,offset,physical])
    for b in bps: b.delete()
bp = breakpoint(syms['y2q_progress'])
while go() == syms['y2q_progress'] and reg('x0') != 309: pass
assert reg('pc') == syms['y2q_progress'] and reg('x0') == 309
cut('final')
(out/'loads.json').write_text(json.dumps(rows)+'\\n')
end
detach
"""


def run(out, mode):
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    model = out / "virt.dtb"
    data = (prior.EXP / "verified-ready/virt.dtb").read_bytes()
    assert hashlib.sha256(data).hexdigest() == FIXTURE_SHA
    model.write_bytes(data)
    node = "/pinctrl@f100000"
    vm.dt_change(model, "-tx", node, "gpio-reserved-ranges", "28", "4")
    if mode == "other":
        regs = prop(model, node, "reg")
        regs[1] = 0xf200000
        vm.dt_change(model, "-tx", node, "reg", *(format(x, "x") for x in regs))
    expected = plan(OUT / "board.dtb", model)
    obj = OUT / "kernel-build"
    wanted = {"y2q_open", "y2q_direction_before", "y2q_direction_return", "y2q_progress"}
    symbols = {n: int(a, 16) for a, _, n in (line.split() for line in
               (obj / "System.map").read_text().splitlines()) if n in wanted}
    seed = REFERENCE / "seed.ram"
    with tempfile.TemporaryDirectory() as tmp:
        socket = Path(tmp) / "gdb"
        script = out / "trace.gdb"
        script.write_text(trace(out, socket, symbols, *load_instruction(obj), mode))
        cmd = vm.qemu() + ["-serial", "stdio", "-kernel", obj / "arch/arm64/boot/Image",
                           "-initrd", OUT / "initrd.gz", "-dtb", model, "-append",
                           "console=ttyAMA0 rdinit=/init cpuidle.off=1", "-S",
                           "-gdb", f"unix:{socket},server=on,wait=off", "-device",
                           f"loader,file={seed},addr={vm.BASE-vm.GUARD:#x},force-raw=on"]
        with (out/"console.log").open("wb") as log, subprocess.Popen(cmd, env=vm.ENV,
                stdout=log, stderr=subprocess.STDOUT) as guest:
            try:
                deadline = time.monotonic() + 8
                while not socket.exists() and guest.poll() is None and time.monotonic() < deadline:
                    time.sleep(.02)
                with (out/"gdb.log").open("wb") as debug:
                    subprocess.run([vm.GDB, "-nx", "-q", "-batch", "-x", script], stdout=debug,
                                   stderr=subprocess.STDOUT, check=True, timeout=90)
            finally:
                guest.terminate()
    actual = json.loads((out/"loads.json").read_text())
    if mode == "ready":
        assert actual == [[r["gpio"], TILES.index(r["tile"]), r["offset"], r["model_pa"]] for r in expected]
        (out/"board-read-order.json").write_text(json.dumps(expected, indent=2)+"\n")
    nonce = json.loads((OUT/"kernel-inputs.json").read_text())["nonce"]
    tag = b"TLFIXED2" + bytes.fromhex(nonce)
    baseline = seed.read_bytes()
    results = {}
    for path in sorted(out.glob("*.ram")):
        raw = path.read_bytes()
        assert raw.count(tag) == 1
        at = raw.index(tag)
        assert raw[:at] == baseline[:at] and raw[at+240:] == baseline[at+240:]
        recovered = decode(raw[at:at+240], nonce)
        slots = recovered["directions"]
        if mode == "other":
            assert not slots and not any(r["worker"] for r in recovered["milestones"])
        else:
            latest = max(slots, key=lambda r: r["sequence"])  # Single known VM boot only.
            name = path.stem
            pin = 180 if name == "final" else int(name.split("-")[1])
            idx = next(i for i, r in enumerate(expected) if r["gpio"] == pin)
            before = name.startswith("before-")
            previous = expected[idx-1]["gpio"] if idx else None
            assert latest == dict(sequence=2*idx+(1 if before else 2), before_gpio=pin,
                                  returned_gpio=previous if before else pin, tile=expected[idx]["tile"],
                                  ctl_offset=expected[idx]["offset"])
        results[path.stem] = recovered
    (out/"recovered.json").write_text(json.dumps(results, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("ready", "other"))
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    run(args.out, args.mode)
