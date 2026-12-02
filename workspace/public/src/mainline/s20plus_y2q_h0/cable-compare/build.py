"""Package the RAM-only S20+ cable comparison at a fresh private location."""
import argparse
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from build_consolidated import local_adapter, sub

PARENT = HERE.parent/"usb-control/build.py"
PIN = "5820dd57cae4b22eddab24e44edddef5aa90a86e958e57641ac72f84b4731a6b"


def instrument(candidate):
    shutil.copyfile(HERE/"observe.h", candidate/"return-acm.h")
    init = candidate/"init.c"
    code = sub(init.read_text(), "    mount_runtime();", "    mount_runtime();\n    start_observation();")
    code = sub(code, "attempt < 90;", "attempt < 360;")
    code = sub(code, "        sleep(1);", "        observe_tick();\n        usleep(250000);")
    # Opening ttyGS0 before the deliberate detach pins a hung-up tty generation.
    begin=code.index('    const int fd = open("/dev/ttyGS0"')
    end=code.index("    char ready[", begin)
    code=code[:begin]+code[end:]
    code=sub(code, "serve_nonce(fd, ready, length)", "serve_nonce(ready, length)")
    init.write_text(code)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output.resolve()
    parent = local_adapter(PARENT, PIN, [
        ("    elf=c/'ramfs/init'", "    instrument(c)\n    elf=c/'ramfs/init'"),
        ("'-Os'", "'-Os','-ffunction-sections','-fdata-sections','-Wl,--gc-sections'"),
        ('"-e","POWER_RESET_QCOM_PON"', '"-d","POWER_RESET_QCOM_PON"'),
        ("profile='usb-commanded-download-h0'", "profile='usb-cable-compare-h0'"),
    ], {"instrument": instrument})
    if target.parent != parent.root/"workspace/private/analysis" or target.exists():
        parser.error("choose a new directory directly under private analysis")
    parent.d, parent.c = target, target/"candidate"
    parent.build()


if __name__ == "__main__":
    main()
