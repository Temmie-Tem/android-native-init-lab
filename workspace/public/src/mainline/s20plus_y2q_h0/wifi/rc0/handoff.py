# SPDX-License-Identifier: GPL-2.0-only
"""Build only the raw y2q loader. Keep the original model and placement checks."""
import hashlib
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

here = Path(__file__).resolve().parent
private = Path.cwd() / "workspace/private/scratch/y2q-wifi-h0/rc0"
work = Path(tempfile.mkdtemp(dir=private, prefix="layout."))
loader = work / "loader"
shutil.copytree(here.parents[1] / "mainline-handoff", loader)
image = private / "build/arch/arm64/boot/Image"
symbols = {s[2]: int(s[0], 16) for row in (private / "build/System.map").read_text().splitlines()
           if len(s := row.split()) == 3 and s[2] in ("_text", "_end", "_edata")}
runtime = symbols["_end"] - symbols["_text"]
if image.stat().st_size != symbols["_edata"] - symbols["_text"] or (
    struct.unpack_from("<3Q", image.read_bytes(), 8) != (0, runtime, 10)
):
    raise ValueError("Image and linker extents disagree")

# Preserve the exact initrd span in the six consolidated firmware fixtures.
size = 0x49661
ram = (private / "initrd.gz").read_bytes()
if not ram or len(ram) > size:
    raise ValueError("initrd exceeds the modeled span")
(work / "initrd.gz").write_bytes(ram.ljust(size, b"\0"))
shutil.copyfile(private / "board.dtb", work / "board.dtb")
shutil.copyfile(image, work / "Image")

def replace(path, before, after):
    text = path.read_text()
    if text.count(before) != 1:
        raise ValueError(f"unexpected {path.name} source")
    path.write_text(text.replace(before, after))

replace(loader / "compose.c", '"rdinit=/init"', '"rdinit=/init cpuidle.off=1"')
builder = loader / "build.py"
replace(builder, "(0, 0x480000, 10)", f"(0, {runtime:#x}, 10)")
text = builder.read_text()
start, stop = text.index("PRIVATE = "), text.index("TOOL = ")
replace(builder, text[start:stop], '''PRIVATE = HERE.parent
MODEL = PRIVATE.parent / "inputs/fixture-inputs.json"
SOURCE = PRIVATE.parent / "inputs/upstream.tar"
''')
start, stop = text.index("    if stage_image is None:"), text.index("    cfg = layout(")
inputs = ""
for key, name in (("image", "Image"), ("board", "board.dtb"), ("initrd", "initrd.gz")):
    digest = hashlib.sha256((work / name).read_bytes()).hexdigest()
    inputs += f'    {key} = read_bound(PRIVATE / "{name}", "{digest}")\n'
replace(builder, text[start:stop], inputs)
subprocess.run(["python3", "-B", builder, work / "handoff"], timeout=90, check=True)
print(work)
