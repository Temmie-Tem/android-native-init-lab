"""Reproduce the memladder clk-only loader control, without memclk hooks."""
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent/"memladder"))
from build_ladder import D, b, local_adapter, read, HERE
read(HERE/"variants.py", "a2406aaa9e40f56027a6efc1f3ca7404170ca2f4ac5a9e23f44b5e5c68a86e78")
from variants import package, verify

G = D.with_name("s20plus-y2q-usb-ssh-memgood-20261223")
flag = "clk_ignore_unused"


if __name__ == "__main__":
    assert __debug__ and D == D.resolve()
    os.umask(0o077)
    os.environ["TMPDIR"] = str(G/"tmp")
    step, = sys.argv[1:]
    if step == "package":
        package(G, flag)
    elif step in ("check", "verify"):
        if step == "check":
            handoff = local_adapter(b.SSH/"handoff.py",
                "c7985399673f836e43cd73c492d0b791aaa84cf36926bb5064dc7db0c48d26b5", [], {})
            handoff.run(G, "controls", [f"board-{i}" for i in range(6)])
        verify(G, flag)
        old = D.with_name(D.name.replace("memladder-", "memladder-clk-"))
        for name in ("candidate/handoff/handoff.bin", "packaged/boot.img"):
            assert (G/name).read_bytes() == (old/name).read_bytes()
    else:
        raise ValueError(step)
