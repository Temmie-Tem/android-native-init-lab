"""Replay two vm.py --driver fixed --stats batches, recheck off then on."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

FIXED = "a5528bd739c618d1fa70c095b95cfe83b5ffd54c4daf1b106dd82acefe35b63a"
BURST = "6cedd388787f97a0c25eaf86186b06d9ac0ce4543c87f2f6a297be7f47f5f9d8"
CASES = ("none", "index", "quick", "bell", "marker", "markerlate")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(lines, prefix):
    row, = [line for line in lines if line.startswith(prefix)]
    values = {}
    for token in row.split():
        if "=" in token and not token.startswith("case="):
            key, value = token.split("=", 1)
            require(key not in values, f"duplicate field in {prefix}")
            values[key] = int(value)
    return values


def outcome(serial, peer, route, case, arm):
    """The guest sees cached indices. Only the peer can prove publication and drain."""
    require(serial.count("VM_DONE") == 1 and not any(s.startswith("FAIL ") for s in serial)
            and [s for s in serial if s.startswith("ROUTE=")] == [f"ROUTE={route}"], "guest")
    guest = fields(serial, "FINAL ")
    stats = fields(serial, "STATS FINAL jiffies=")
    tx = fields(serial, "STATS FINAL tx_submitted=")
    ring = fields(serial, "STATS FINAL ring tx_cpl ")
    end = fields(peer, f"FAULT_END case={case} ")
    require(stats["recheck"] == arm and not guest["busy"] and
            not end["errors"] and not end["neterr"] and not end["foreign"], "arm or peer")
    require(tx["tx_submitted"] == end["frames"] and
            tx["tx_submitted"] - tx["tx_completed"] == tx["tx_outstanding"] == guest["outstanding"]
            and tx["flow_blocked"] == guest["flow_blocked"] == guest["netif_stopped"]
            and (ring["w"], ring["r"]) == (guest["txcpl_host_w"], guest["txcpl_host_r"]), "guest/peer mismatch")
    stalled = case == "markerlate" or (not arm and case in ("index", "quick", "bell"))
    require(stats["marker_giveups"] == int(case == "markerlate"), "marker timeout")
    # Do not infer the injection or a drain from the scenario name or cached indices.
    events = [s.split()[0] for s in peer if s.startswith(
        ("FILLED ", "FAULT ", "READ ", "PUBLISH ", "DRAIN ", "FAULT_END "))]
    expected = [] if case == "none" else ["FILLED", "FAULT"]
    if expected:
        if case != "bell":
            expected.append("READ")
        expected.append("PUBLISH")
        if not stalled:
            expected.append("DRAIN")
    require(events == expected + ["FAULT_END"], "peer event order")
    if case == "none":
        require(end["batch"] == end["drained"] == 0 and end["frames"] == 1700, "no-fault control")
    else:
        fault = fields(peer, f"FAULT {case} ")
        pub = fields(peer, "PUBLISH ")
        require(fields(peer, "FILLED ")["tx_out"] == end["batch"] == pub["producer"] == 511
                and fault["consumer"] == pub["consumer"] == 0, "missing batch")
        if case == "bell":
            require(fault["producer"] == 0 and fault["irq"] == end["irq_before"] == pub["irq"]
                    and pub["since_read"] == -1, "unexpected doorbell IRQ")
        else:
            first = fields(peer, "READ ")
            require(fault["irq_before"] == end["irq_before"] < fault["irq_after"]
                    and first["producer"] == fault["producer"] == (511 if case.startswith("marker") else 0)
                    and first["irq"] == pub["irq"] and first["consumer"] == 0
                    and pub["since_read"] >= {"quick": 0, "markerlate": 1000}.get(case, 60),
                    "wrong first read or publication")
        if stalled:
            require(end["drained"] == 0 and end["drain_ms"] == -1 and end["producer"] == 511
                    and end["consumer"] == tx["tx_completed"] == 0
                    and end["irq_total"] == pub["irq"] and guest["outstanding"] == 511
                    and guest["netif_stopped"] == 1 and ring["w"] == (511 if case == "markerlate" else 0)
                    and ring["r"] == 0, "stall not reproduced")
            return "stalled"
        drained = fields(peer, "DRAIN ")
        require(end["drained"] == 1 and drained["batch"] == 511 and drained["irq"] == pub["irq"]
                and drained["after_publish_ms"] == end["drain_ms"] >= 0, "unconfirmed drain")
    require(guest["sent"] == end["frames"] and guest["outstanding"] == guest["netif_stopped"] == 0 and
            end["producer"] == end["consumer"] == ring["w"] == ring["r"], "incomplete TX")
    return "clear" if case == "none" else f"drained +{end['drain_ms']} ms"


def check(folder, route, case, arm):
    row = json.loads((folder / "result.json").read_bytes())
    require(row["mode"] == route and row["case"] == case and row["driver"] == "fixed"
            and row["stats"] is True and row["recheck_off"] is (not arm) and row["unbind"] is False
            and row["status"] == "ok" and row["done"] is True and not row["fail"]
            and row["sha256"] == FIXED, "wrong batch")
    ram = gzip.decompress((folder / "ram.gz").read_bytes())

    def member(name):
        return subprocess.run(["cpio", "--quiet", "-i", "--to-stdout", name], input=ram,
                              stdout=subprocess.PIPE, check=True).stdout

    init = Path(__file__).with_name("init").read_bytes()
    init = init.replace(b"@PARAM@", f"completion_stats=1 completion_recheck={arm}".encode())
    init = init.replace(b"@SAMPLES@", b"24").replace(b"@UNBIND@", b"no")
    require(sha256(member("brcmfmac.ko")).hexdigest() == FIXED and
            sha256(member("burst.ko")).hexdigest() == BURST and member("init") == init,
            "wrong packaged driver, workload or parameters")
    return outcome((folder / "serial").read_text().splitlines(),
                   (folder / "endpoint.log").read_text().splitlines(), route, case, arm)


if __name__ == "__main__":
    off, on = map(Path, sys.argv[1:])
    rows = []
    for case in CASES:
        results = [check(batch / f"{route}-{case}", route, case, arm)
                   for route in ("msi", "intx") for arm, batch in enumerate((off, on))]
        rows.append("| " + " | ".join([case, *results]) + " |")
    print("| Case | MSI off | MSI on | INTx off | INTx on |")
    print("| --- | --- | --- | --- | --- |")
    print(*rows, sep="\n")
