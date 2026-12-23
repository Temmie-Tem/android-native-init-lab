"""For a later connected session only. Save raw SSH replies privately on the PC."""
from pathlib import Path
import hashlib
import os
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
BASE = ROOT.with_name("android-native-init-lab-s20usb")
LINK = BASE / "workspace/public/src/mainline/s20plus_y2q_h0/usb-ssh/connect.sh"
DEST = ROOT / "workspace/private/analysis/s20plus-y2q-diagnostics-20261223"
GROUPS = ("memory", "watchdog", "pmic", "thermal", "cpu", "display", "pcie", "ufs")


def summarize(raw, last):
    lines = raw.decode(errors="replace").splitlines()
    if last and "deferred until other groups attempted" in lines:
        return ["charger deferred, collect the ordinary groups first"], False
    summary = []
    complete = True
    for group in (("charger",) if last else GROUPS):
        start = [i for i, line in enumerate(lines) if line.startswith("begin "+group+" ")]
        end = [i for i, line in enumerate(lines) if line.startswith("end "+group+" ")]
        if len(start) != 1 or len(end) != 1 or end[0] <= start[0]:
            summary.append(group+(" pending" if "pending "+group+" no retry" in lines else " incomplete"))
            complete = False
            continue
        section = lines[start[0]+1:end[0]]
        status = "captured"
        if any("absent or failed" in x or "error=" in x for x in section):
            status = "read error"
            complete = False
        elif group in ("display", "ufs", "pcie"):
            status = "GCC only" if "skip GCC mapping" not in section else "GCC unavailable"
            domain = re.search(r"^(?:pcie_0|ufs_phy)_gdsc=([0-9a-f]+) ", "\n".join(section), re.M)
            if domain:
                status += ", domain PWR_ON=" + str(int(domain[1], 16) >> 31)
        elif group == "pmic":
            status = "primary only" if "PM8150 matched" in section else "identity unconfirmed"
        elif any("skip " in x or x.endswith("invalid") for x in section):
            status = "partial or skipped"
        summary.append(group+" "+status)
        if group == "charger":
            match = re.search(rb"\bmode_code=(\d+)\b", raw)
            if match and b"mode_changed=0" in raw:
                mode = int(match[1])
                # Samsung charger.h mode table. This is configuration only.
                meaning = "unknown" if mode == 11 or mode > 15 else (
                    "enabled" if mode in (5, 6, 7, 13, 15) else "disabled")
                summary.append("MAX charge mode "+meaning+" (setting only)")
    return summary, complete


def main(action):
    if action not in ("safe", "last"):
        raise SystemExit("Use safe or last")
    if hashlib.sha256(LINK.read_bytes()).hexdigest() != "cf986b983c66a3a9bb9da79bfae69332df63dfd542530a8e20d44a68e1f86269":
        raise SystemExit("Base connector changed")
    os.umask(0o077)
    last = action == "last"
    cmd = (HERE/("last.sh" if last else "ordinary.sh")).read_text()
    out = Path(tempfile.mkdtemp(prefix="capture-"+action+"-", dir=DEST))
    print("Private capture", out.name, flush=True)
    with (out/"raw").open("xb") as stdout, (out/"errors").open("xb") as stderr:
        rc = subprocess.run(["timeout", "-k", "3", "60", LINK, "ssh", cmd],
                            stdout=stdout, stderr=stderr).returncode
    messages, complete = summarize((out/"raw").read_bytes(), last)
    (out/"summary").write_text("\n".join(messages)+f"\nssh_status {rc}\n")
    print(*messages, sep="\n")
    if rc or not complete:
        raise SystemExit("Incomplete capture. See private files. No automatic retry.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) == 2 else "")
