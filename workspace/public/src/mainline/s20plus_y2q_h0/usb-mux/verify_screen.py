"""Framebuffer text of the --screen image, offline VM only.

Runs the unchanged mux and return cases with a framebuffer node at the real
address, then reads the virtual RAM back. The text is decoded by exact glyph
match, and every byte of the display reservation outside the text rows must
still hold the pattern written before boot.
"""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import struct
import subprocess
import time

from PIL import Image

import verify
import verify_return

# "build" already names the loader's module here.
spec = spec_from_file_location("mux_build", Path(__file__).with_name("build.py"))
build = module_from_spec(spec)
spec.loader.exec_module(build)
usb = verify.usb
FB, FB_SIZE, GUARD = 0x9c000000, 0x2300000, 0x100000
STRIDE = build.SCREEN_STRIDE
FIRST, ROWS = build.SCREEN_ROWS
GCC = 0x56000000
DISPLAY_CLOCKS = (0xb034, 0xb038, 0xb044)
OTHER_CLOCK = 0xb02c  # gcc_camera_hf_axi_clk, unused and on: the kernel must turn it off
DISPLAY_GDSC = (0x7d050, 0x7d054, 0x7d058, 0x7d06c)
fixture, qemu = usb.fixture, usb.vm.qemu

# mux and return cases, each with text that has to be on the screen
MUX = {"routed": "FINISHED VERIFIED", "wet": "FINISHED SKIP",
       "no-clock": "FINISHED NO_ADAPTER"}
RETURN = {"return-routed": "FINISHED VERIFIED", "return-no-udc": "stage=UDC_NOT_PRESENT",
          "stuck": " IN_PROGRESS udc="}


def put(dt, *args):
    subprocess.run(["fdtput", *args[:1], dt, *args[1:]], check=True)


def pattern():
    # A different word everywhere, so a wrong address or stride also shows.
    count = (FB_SIZE + 2 * GUARD) // 4
    return b"".join(struct.pack("<I", 0xa5000000 | i) for i in range(count))


def add_screen(dt):
    for key in ("#address-cells", "#size-cells"):
        put(dt, "-ti", "/chosen", key, "2")
    put(dt, "-tx", "/chosen", "ranges")
    node = build.SCREEN_NODE
    put(dt, "-pc", node)
    put(dt, "-ts", node, "compatible", "simple-framebuffer")
    put(dt, "-tx", node, "reg", "0", format(FB + FIRST * STRIDE, "x"), "0", format(ROWS * STRIDE, "x"))
    for key, value in (("width", 1440), ("height", ROWS), ("stride", STRIDE)):
        put(dt, "-ti", node, key, str(value))
    put(dt, "-ts", node, "format", "a8r8g8b8")
    reserve(dt, "display", FB - GUARD, FB_SIZE + 2 * GUARD)


def reserve(dt, name, base, size):
    node = f"/reserved-memory/{name}@{base:x}"
    put(dt, "-pc", node)
    put(dt, "-tx", node, "reg", "0", format(base, "x"), "0", format(size, "x"))
    put(dt, "-tx", node, "no-map")


def guest(work):
    """The usual VM, with RAM in a file that outlives a guest restart."""
    (work / "pattern.bin").write_bytes(pattern())
    cmd = qemu()
    at = cmd.index("-machine") + 1
    cmd[at] += ",memory-backend=ram"
    return cmd + ["-object", f"memory-backend-file,id=ram,size=2048M,mem-path={work}/ram,share=on",
                  "-device", f"loader,file={work}/pattern.bin,addr={FB - GUARD:#x},force-raw=on"]


def read(work, address, size):
    with (work / "ram").open("rb") as f:
        f.seek(address - 0x40000000)
        return f.read(size)


def glyphs(source):
    body = source.read_text()
    body = re.sub(r"/\*.*?\*/", "", body[body.index("FONTDATAMAX, 0 }"):], flags=re.S)
    data = bytes(int(x, 16) for x in re.findall(r"0x[0-9a-fA-F]{2}\b", body))
    assert len(data) == 256 * 64
    return {data[64 * c:64 * c + 64]: chr(c) for c in range(255, 31, -1)}


def screen(work, out, want):
    size = FB_SIZE + 2 * GUARD
    raw, before = read(work, FB - GUARD, size), (work / "pattern.bin").read_bytes()
    a = GUARD + FIRST * STRIDE
    b = a + ROWS * STRIDE
    assert raw[:a] == before[:a] and raw[b:] == before[b:], "wrote outside the text rows"
    text = raw[a:b]
    image = Image.frombuffer("RGB", (1440, ROWS), text, "raw", "BGRX", STRIDE, 1)
    image.save(out / "screen.png")
    colors = {n for _, n in image.getcolors(64)}
    assert (0, 0, 0) in colors and len(colors) >= 2 and set(text[3::4]) == {255}, colors
    font, lines = glyphs(out.parent / "candidate/linux-6.18/lib/fonts/font_ter16x32.c"), []
    bits = image.convert("L").point(lambda v: 255 if v else 0).convert("1")
    for y in range(ROWS // 32):
        lines.append("".join(font.get(bits.crop((16 * x, 32 * y, 16 * x + 16, 32 * y + 32)).tobytes(), "\x7f")
                             for x in range(90)).rstrip())
    joined = "\n".join(lines)
    (out / "screen.txt").write_text(joined + "\n")
    assert joined.count("\x7f") <= 1, "unknown glyphs"  # one for the cursor
    # A 90 column console wraps long lines, so compare without line breaks.
    whole = "".join(line.ljust(90) for line in lines)
    nonce = json.loads((out.parent / "packaged/pair.json").read_bytes())["nonce"]
    assert want in whole and f"Y2Q {nonce[:8]} t=" in whole, joined
    return joined


def clean(work):
    for name in ("ram", "pattern.bin"):
        (work / name).unlink(missing_ok=True)
    work.rmdir()


def direct(exp, case):
    """The candidate Image with the phone's own command line and no serial
    console, plus a register model of the display parts of GCC."""
    out = exp / ("screen-" + case)
    out.mkdir()
    work = out / "work"
    work.mkdir()
    dt = fixture(out, anchor=True)
    add_screen(dt)
    put(dt, "-ts", "/", "compatible", "samsung,y2q", "linux,dummy-virt")
    put(dt, "-d", "/chosen", "stdout-path")
    reserve(dt, "gcc", GCC, 0x1f0000)
    node = "/clock-controller@56000000"
    put(dt, "-pc", node)
    put(dt, "-ts", node, "compatible", "qcom,gcc-sm8250")
    put(dt, "-tx", node, "reg", "0", format(GCC, "x"), "0", "1f0000")
    for key in ("#clock-cells", "#reset-cells", "#power-domain-cells"):
        put(dt, "-ti", node, key, "1")
    regs = bytearray(0x1f0000)
    for at in (*DISPLAY_CLOCKS, OTHER_CLOCK):
        struct.pack_into("<I", regs, at, 1)
    if case != "gdsc-off":
        for at in DISPLAY_GDSC:
            struct.pack_into("<I", regs, at, 1 << 31)
    (out / "gcc.bin").write_bytes(regs)
    cmd = guest(work) + ["-serial", "file:" + str(out / "serial.log"),
        "-kernel", exp / "candidate/kernel-build/arch/arm64/boot/Image", "-dtb", dt,
        "-initrd", exp / "candidate/initrd.gz", "-append", "rdinit=/init cpuidle.off=1",
        "-device", f"loader,file={out}/gcc.bin,addr={GCC:#x},force-raw=on",
        "-device", f"loader,file={usb.REFERENCE}/seed.ram,addr={usb.vm.BASE - usb.vm.GUARD:#x},force-raw=on"]
    # PID 1 gives up on the missing controller after 90 s.
    with (out / "qemu.log").open("wb") as err, subprocess.Popen(
            cmd, stdin=subprocess.DEVNULL, stdout=err, stderr=err, env=usb.vm.ENV) as vm:
        try:
            time.sleep(100)
            assert vm.poll() is None
        finally:
            vm.terminate()
            vm.wait(timeout=8)
    word = lambda at: struct.unpack("<I", read(work, GCC + at, 4))[0]
    result = dict(case=case, clocks=[word(x) for x in DISPLAY_CLOCKS],
                  gdsc=[hex(word(x)) for x in DISPLAY_GDSC], other=word(OTHER_CLOCK))
    (out / "result.json").write_text(json.dumps(result) + "\n")
    print(result, flush=True)
    screen(work, out, "stage=UDC_NOT_PRESENT")
    assert not (out / "serial.log").read_bytes()
    assert all(word(x) & 1 for x in DISPLAY_CLOCKS) and not word(OTHER_CLOCK) & 1
    if case == "phone-args":
        assert not any(word(x) & 1 for x in DISPLAY_GDSC)
    clean(work)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", type=Path)
    parser.add_argument("case", choices=(*MUX, *RETURN, "phone-args", "gdsc-off"))
    args = parser.parse_args()
    exp = args.experiment.resolve(strict=True)
    if args.case in ("phone-args", "gdsc-off"):
        return direct(exp, args.case)
    work = exp / ("work-" + args.case)
    work.mkdir()

    def screened(out, anchor):
        dt = fixture(out, anchor)
        add_screen(dt)
        return dt

    usb.fixture, usb.vm.qemu = screened, lambda: guest(work)
    # The virtual host reports on /dev/console, so serial stays the last one.
    verify.APPEND = "console=tty0 " + verify.APPEND
    verify.SETTLE = 4  # a new state is drawn after one steady second
    (verify if args.case in MUX else verify_return).check(exp, args.case)
    out = exp / (("mux-" if args.case in MUX else "return-") + args.case)
    screen(work, out, {**MUX, **RETURN}[args.case])
    clean(work)
    print(args.case, "screen ok", flush=True)


if __name__ == "__main__":
    main()
