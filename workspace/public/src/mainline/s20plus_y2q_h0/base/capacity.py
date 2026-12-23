"""Extra boundary handoff, never packaged. Use only the release inputs."""
from pathlib import Path
import os
import shutil
from build_base import D, SSH, ref, local_adapter, read, PINS

if __name__ == "__main__":
    os.umask(0o077)
    assert __debug__
    os.environ["TMPDIR"] = str(D/"tmp")
    c, trial = D/"candidate", D/"capacity"
    trial.mkdir()
    rd = (c/"initrd.gz").read_bytes()
    assert len(rd) < 4 << 20
    (trial/"initrd.gz").write_bytes(rd.ljust(4 << 20, b"\0"))
    (trial/"board.dtb").write_bytes(read(c/"board.dtb", ref.BOARD))
    (trial/"compose.c").write_bytes(read(ref.REF/"compose.c", "1446b9f5f640d61fbeeddfc527d47e4088256b5d9cf024a9ca76f31c0a8e0b2a"))
    image = (c/"kernel-build/arch/arm64/boot/Image").read_bytes()
    begin = "    cfg = layout(model, image, board, initrd)"
    adjust = """    board, initrd = trial_board, trial_ramdisk
    model["ramdisk"] = model["region"] + model["span"] - aligned(len(initrd), 4096) - 4096
    model["fdt"] = model["ramdisk"] - ALIGN - 4096
"""
    m = local_adapter(Path(ref.loader.__file__), "589a304798313ad4826c6370c5745d70bedbfcfac76e498d83dc82cfc6b413c9", [
        ("(0, 0x480000, 10)", f"(0, {PINS['board'][1]:#x}, 10)"),
        (begin, adjust + begin),
        ('*extra, "-c", unit,', '*extra, "-I", HERE, "-c", (trial_compose if unit == HERE / "compose.c" else unit),')],
        dict(trial_board=(trial/"board.dtb").read_bytes(), trial_ramdisk=(trial/"initrd.gz").read_bytes(),
             trial_compose=trial/"compose.c"))
    m.build(trial/"handoff", stage_image=image)
    (trial/"kernel-build").mkdir()
    shutil.copyfile(c/"kernel-build/System.map", trial/"kernel-build/System.map")
    check = local_adapter(SSH/"handoff.py", "c7985399673f836e43cd73c492d0b791aaa84cf36926bb5064dc7db0c48d26b5",
                          [('script, "candidate", folder', 'script, "capacity", folder')], {})
    check.run(D, "size-limit", [f"board-{i}" for i in range(6)] +
              ["wrong-initrd", "kernel-reserved", "initrd-bounds", "workspace-reserved", "source-reserved"])
