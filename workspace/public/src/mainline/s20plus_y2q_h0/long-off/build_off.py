"""Reduced first run. Reuse the pinned long builder and base2 return path."""
import os
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
LONG = HERE.parent/"long"
sys.path.insert(0, str(LONG))
import build_stay as parent
from build_stay import Z, b, prev, paths, local_adapter, run, read

D = parent.D.with_name("s20plus-y2q-usb-ssh-longoff-20261223")


def reduced(src):
    target = src/"init"
    for path in HERE.glob("*.h"):
        shutil.copyfile(path, target/path.name)
    # Keep the unchanged I2C guard, snapshot, admission and gauge reader.
    bus = read(LONG/"bus.h", "7f79fac97abc595219a462fdf1bc1933e1f1067ab10bee70d9b0a40bd1f3f558").decode()
    bus = bus[:bus.index("/* Only the controller")] + """static void release_bus(void)
{
	if (bus)
		i2c_put_adapter(bus);
}
""" + bus[bus.index("#endif\n\nstatic bool byte_in"):]
    (target/"bus.h").write_text("".join(line for line in bus.splitlines(True)
                                        if "spmi" not in line))
    run("patch", "--batch", "--no-backup-if-mismatch", "--fuzz=0", "-p1", cwd=src,
        input=(HERE/"off.patch").read_bytes())
    for f in ["base.c", "bus.h", "off.h", "model.h", "bindings.h"]:
        assert not any(x in (target/f).read_text() for x in
                       ("permit_on", "spmi_", "adc_read", "adc_write", "STAY_MINUTES", "extended()"))


pin = "2fd70c3e57a6b2b2fb57eb750a3f301afc2da2709774017950bc808d39e4e341"
source = read(LONG/"build_stay.py", pin).decode()


def span(begin, end):
    return source[source.index(begin):source.index(end, source.index(begin))]


builder = local_adapter(LONG/"build_stay.py", pin, [
    ("s20plus-y2q-usb-ssh-longstay-20261223", D.name),
    # Add the immediate B stop and cached ACM suffix without a close handshake.
    (span('    body = (c/"return.h")', '    path = c/"init.c"'),
     '    run("patch", "--batch", "--fuzz=0", "-p1", cwd=c, input=(OFF/"guardian.patch").read_bytes())\n'),
    (span("        for path in HERE.glob", '        (target/"rates.h")'), '''        for name in ("thermal.h", "bandwidth.h"):
            shutil.copyfile(HERE/name, target/name)
        (target/"bindings.h").write_text(f'#define SE0_PATH "{se}"\\n')
'''),
    ("        patch(osm)", "        patch(osm)\n        reduced(src)"),
    ("file /bin/heartbeat {longdir}/heartbeat", "file /bin/status {longdir}/status"),
    ("dict(longdir=HERE)", "dict(longdir=OFF)"),
    ('"bin/heartbeat"', '"bin/status"'),
], dict(reduced=reduced, OFF=HERE))
PINS = builder.PINS
prev.PINS = PINS
assert D == builder.D == prev.D == b.D


if __name__ == "__main__":
    assert __debug__ and D == D.resolve()
    os.umask(0o077)
    os.environ["TMPDIR"] = str(D/"tmp")
    step, = sys.argv[1:]
    if step == "build":
        builder.build(10)
        c = D/"candidate"
        assert b"if (code == 'H' || code == 'B')" in (c/"return.h").read_bytes()
        assert b"y2q_power" not in (c/"return.h").read_bytes()
    elif step in ("setup", "package", "audit"):
        getattr(builder, step)()
    else:
        raise ValueError(step)
