"""Emit a one-clock patch to stdout. No default clock, build or file edits.

Usage: python3 keep_clock.py PATH_TO_GCC_SM8250_C MEASURED_CCF_NAME
Use only after a reproducible loss and recovery on the named gate, and
only for an always-required resource. Prefer a consumer for a device vote.
"""
import difflib
import hashlib
from pathlib import Path
import sys

from inventory import blocks


def patch(source, name):
    if hashlib.sha256(source).hexdigest() != "b3b3865de3a297f906d5562a720d8d304538cef3c8d3703dee026cfd6dba06c8":
        raise ValueError("unexpected GCC source")
    text = source.decode()
    old = blocks(text).get(name)
    if not old or "CLK_IS_CRITICAL" in old or f'.name = "{name}",' not in old:
        raise ValueError("expected a noncritical GCC branch or fixed PLL")
    if ".flags =" in old:
        new = old.replace(".flags = CLK_SET_RATE_PARENT,",
                          ".flags = CLK_IS_CRITICAL | CLK_SET_RATE_PARENT,")
    else:
        new = old.replace(".ops = &", ".flags = CLK_IS_CRITICAL,\n\t\t\t.ops = &")
    if new.count("CLK_IS_CRITICAL") != 1 or text.count(old) != 1:
        raise ValueError("unrecognized init data")
    path = "drivers/clk/qcom/gcc-sm8250.c"
    return "".join(difflib.unified_diff(text.splitlines(True), text.replace(old, new).splitlines(True),
                                        "a/"+path, "b/"+path, n=3))


if __name__ == "__main__":
    source, measured_name = sys.argv[1:]
    sys.stdout.write(patch(Path(source).read_bytes(), measured_name))
