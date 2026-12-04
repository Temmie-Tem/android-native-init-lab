"""Build a fresh S20+ OPP candidate with disjoint pre-MMU and late checkpoint slots."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from types import SimpleNamespace

import reader
from build_consolidated import local_adapter, sub

HERE = Path(__file__).resolve().parent
LATE = HERE.parent / "se0-opp-boot"
parent = local_adapter(LATE / "build.py",
    "ea332b4185b4bd0e045b6007950290318ed684d6f4c3104d3d58d1d196f04553", [], {})
usb_recipe = parent.opp.power.previous.parent
BASE = HERE.parent / "mainline-handoff"
ROOT = HERE.parents[5]
HISTORY = "e6dcf2a313"
OUT_FDT = 0xa0a00000


def digest(data):
    return hashlib.sha256(data).hexdigest()


def historic(name, sha):
    rel = (BASE / name).relative_to(ROOT).as_posix()
    raw = subprocess.check_output(["git", "-C", ROOT, "show", f"{HISTORY}:{rel}"])
    if digest(raw) != sha:
        raise ValueError(f"reviewed early writer dependency changed: {name}")
    return raw.decode("ascii")


def assembly(nonce):
    original = historic("early-pair.S.inc",
        "6a13149f1ef81033c65a9503e91ab13c95cf2a136408395118483e1a19e5fdee")
    for before, after in (
        ("    sub     x10, x10, #240       /* 16 + end - 256 */",
         "    sub     x10, x10, #80        /* 16 + end - 256 + 160 */"),
        ("    add     x10, x10, #128", "    add     x10, x10, #40"),
        ("    pair_copy 8, 128", "    pair_copy 8, 40"),
        ("    pair_compare 8, 128, \\stop", "    pair_compare 8, 40, \\stop"),
    ):
        original = sub(original, before, after)
    cmp = "    pair_compare 0, 128, \\stop"
    if original.count(cmp) != 2:
        raise ValueError("early writer comparison sites changed")
    original = original.replace(cmp, "    pair_compare 0, 40, \\stop")
    pre, entry = reader.early_frames(nonce).values()
    cookie = int.from_bytes(hashlib.sha256(("y2q-pair:" + nonce).encode()).digest()[:8], "little")
    if not cookie:
        raise ValueError("zero handoff cookie")
    header = "\n".join(
        [f"#define PAIR_C{i} {(cookie >> (16 * i)) & 0xffff}" for i in range(4)] +
        [f"#define PAIR_FDT_LO {OUT_FDT & 0xffff}", f"#define PAIR_FDT_HI {OUT_FDT >> 16}"] +
        [f"#define PAIR_{slot}_BYTES " + ",".join(f"0x{b ^ 0xa5:02x}" for b in frame)
         for slot, frame in (("PRE", pre), ("ENTRY", entry))]
    )
    return sub(original, '#include "y2q-pair-data.h"', header)


def nonce_for(candidate):
    return re.fullmatch(r'#define Y2Q_BUILD_ID "([0-9a-f]{32})"\n',
                        (candidate / "build-id.h").read_text("ascii"))[1]


def instrument(candidate):
    parent.instrument(candidate)
    kernel = candidate / "linux-6.18"
    arch = kernel / "arch/arm64/kernel"
    (arch / "y2q-handoff-pair.inc").write_text(assembly(nonce_for(candidate)))
    entry = arch / "head.S"
    raw = entry.read_bytes()
    if digest(raw) != "805d3f0d2aef717c0c2ce5ae0e7f9add65cf1f669d1791cc34b4765a7c1caa3a":
        raise ValueError("primary entry source differs")
    entry.write_text(sub(raw.decode(), "SYM_CODE_START(primary_entry)\n",
        '#include "y2q-handoff-pair.inc"\nSYM_CODE_START(primary_entry)\n'
        '\tpair_record 1, y2q_primary_witness_done\n'
        '\t.global y2q_primary_witness_done\ny2q_primary_witness_done:\n'))
    progress = kernel / "init/y2q-progress.c"
    code = sub(progress.read_text(), "static u32 sequence[2];\n", "")
    # Keep old worker observations in normal RAM. Only the early writer may
    # publish at 160 and 200; the OPP writer retains offsets 0, 80, and 120.
    start = code.index("void noinline y2q_checkpoint(void)\n{")
    end = code.index("\n}\n", start) + 3
    progress.write_text(code[:start] + "void noinline y2q_checkpoint(void) {}\n" + code[end:])


def loader_sources(candidate):
    nonce = nonce_for(candidate)
    (candidate / "y2q-handoff-pair.inc").write_text(assembly(nonce))
    entry = (BASE / "entry.S").read_bytes()
    if digest(entry) != "16b0f5ff36663eec353803568b3b77f392563955d533b16768e45e468af82275":
        raise ValueError("retained loader entry differs")
    code = sub(entry.decode(), '#include "layout.h"',
               '#include "layout.h"\n#include "y2q-handoff-pair.inc"')
    code = sub(code, "    isb\n    ldr x0,=OUT_FDT",
               "    isb\n    ldr x0,=OUT_FDT\n    bl y2q_pair_permitted\n    mov w15,w0\n    ldr x0,=OUT_FDT")
    code = sub(code, "y2q_before_branch:\n    br x4",
               "    pair_record 0, y2q_before_branch\ny2q_before_branch:\n    br x4")
    (candidate / "entry.S").write_text(code)
    compose = candidate / "compose.c"
    original = historic("compose.c",
        "a3d293e33aee9bb4e5e740df8e08bae4ebd96af5780e63cd8471a49c50756e94")
    gate = original[original.index("int y2q_pair_permitted"):].split("\n#endif", 1)[0]
    compose.write_text(sub(compose.read_text(), '#include "stage-geometry.h"',
                           '#include "stage-geometry.h"\n' + gate))


def assert_payload(candidate):
    nonce = nonce_for(candidate)
    handoff = candidate / "handoff"
    data = json.loads((handoff / "result.json").read_bytes())
    if data["layout"]["OUT_FDT"] != OUT_FDT:
        raise ValueError("actual loader FDT address differs")
    raw = (handoff / "handoff.bin").read_bytes()
    image = (handoff / "bound-Image").read_bytes()
    for name, frame in reader.early_frames(nonce).items():
        masked = bytes(b ^ 0xa5 for b in frame)
        expected = 2 if name == "prebranch" else 1
        if raw.count(masked) != expected or image.count(masked) != 1 or frame in raw:
            raise ValueError("encoded early witness or package layout differs")


def frame_set(retained, nonce):
    return dict(retained.frames(nonce), **reader.early_frames(nonce))


def recipe(out):
    # Preserve the established kernel, boot image, validation and original-AP
    # packager. Only select the two fixed observation sources for this build.
    build = local_adapter(usb_recipe.PARENT, usb_recipe.PARENT_SHA, [
        ("    elf=c/'ramfs/init'", "    instrument(c)\n    elf=c/'ramfs/init'"),
        ("'-Os'", "'-Os','-ffunction-sections','-fdata-sections','-Wl,--gc-sections'"),
        ('"-e","POWER_RESET_QCOM_PON"', '"-d","POWER_RESET_QCOM_PON"'),
        ("profile='usb-commanded-download-h0'", "profile='se0-opp-handoff-h0'"),
        ("    begin='    cfg = layout", "    loader_sources(c)\n    begin='    cfg = layout"),
        ("(trial_compose if unit == HERE", '(trial_entry if unit == HERE / "entry.S" else '
         "trial_compose if unit == HERE"),
        ("trial_compose=comp))", "trial_compose=comp,trial_entry=c/'entry.S'))"),
        ("    trial.build(c/'handoff',stage_image=image)", "    trial.build(c/'handoff',stage_image=image)\n    assert_payload(c)"),
        ("reader.frames(nonce).items()", "frame_set(reader, nonce).items()"),
        ("reader_sha=sha(Path(reader.__file__))", "reader_sha=sha(combined_reader_path)"),
        ("    pkg.return_stage=reader", "    pkg.return_stage=stage_reader(reader)"),
    ], dict(instrument=instrument, loader_sources=loader_sources, assert_payload=assert_payload,
            frame_set=frame_set, combined_reader_path=HERE / "reader.py",
            stage_reader=lambda retained: SimpleNamespace(frames=lambda nonce: frame_set(retained, nonce))))
    build.d, build.c = out, out / "candidate"
    return build


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    out = parser.parse_args().output.resolve()
    if out.parent != ROOT / "workspace/private/analysis" or out.exists():
        parser.error("a fresh private analysis directory is required")
    recipe(out).build()
