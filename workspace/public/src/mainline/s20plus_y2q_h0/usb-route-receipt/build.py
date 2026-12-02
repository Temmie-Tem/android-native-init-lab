"""Build the S20+ untouched-cable diagnostic AP using the retained USB recipe."""
from pathlib import Path
import argparse
import subprocess
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from build_consolidated import local_adapter

USB = HERE.parent / "usb-control"
PARENT_SHA = "5820dd57cae4b22eddab24e44edddef5aa90a86e958e57641ac72f84b4731a6b"


def instrument(candidate):
    kernel = candidate / "linux-6.18"
    for filename in ("receipt.h", "userspace.h"):
        shutil.copyfile(HERE / filename, candidate / filename)
    shutil.copyfile(HERE / "receipt.h", kernel / "init/receipt.h")
    shutil.copyfile(HERE / "kernel.inc", kernel / "init/y2q-route.inc")

    with (HERE / "instrument.patch").open("rb") as changes:
        subprocess.run(["patch", "--batch", "--fuzz=0", "-p1"], cwd=candidate,
                       stdin=changes, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    out = parser.parse_args().output.resolve()
    parent = local_adapter(USB / "build.py", PARENT_SHA, [
        ("    elf=c/'ramfs/init'", "    instrument(c)\n    elf=c/'ramfs/init'"),
        ("'-Os'", "'-Os','-ffunction-sections','-fdata-sections','-Wl,--gc-sections'"),
        ("profile='usb-commanded-download-h0'", "profile='usb-route-receipt-h0'")], {"instrument": instrument})
    if out.parent != parent.root / "workspace/private/analysis" or out.exists():
        parser.error("a new private analysis directory is required")
    parent.d, parent.c = out, out / "candidate"
    parent.build()


if __name__ == "__main__":
    main()
