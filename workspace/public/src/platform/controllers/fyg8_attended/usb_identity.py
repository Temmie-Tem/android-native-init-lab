"""Offline check of the FYG8 NCM identity in an already packaged service.

No registration or device entry points. Read the BOOT member and the exact
generated header. The embedded strings are a consistency check, not proof of
enumeration. Never print serial numbers or addresses.
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[6]
SRC = ROOT / "workspace/public/src"
sys.path[:0] = [str(SRC), str(SRC/"scripts/revalidation")]
from s22plus_autonomous_inspect_v1 import unpack_boot, initramfs_entries
from s22plus_native_records_v3 import require, verify

FIELDS = frozenset(("device_ip", "device_mac", "host_ip", "host_mac", "netmask", "serial", "udc"))
DECLARATION = re.compile(r'^static const char canary_(\w+)\[\]="([^"\\\r\n]+)";$', re.M)


def constants(header, executable):
    pairs = DECLARATION.findall(header)
    values = dict(pairs)
    require(len(pairs) == len(FIELDS) and set(values) == FIELDS, "missing or duplicate NCM fields")
    for name, text in pairs:
        require(text.isascii() and text.isprintable() and
                executable.count(text.encode("ascii")+b"\0") == 1, "unbound NCM field "+name)
    return values


def packaged_inputs(delivery, header):
    def payload(ref):
        return verify(ref, maximum=128 << 20).read_bytes()

    sources = delivery["runtime_sources"]
    kernel = unpack_boot(payload(delivery["ap"]))["kernel"]
    ram = payload(sources["initramfs"])
    require(kernel.count(ram) == 1, "unexpected embedded RAM archive")
    entries, _ = initramfs_entries(ram)
    programs = [x["data"] for x in entries if x["name"] == "init"]
    require(len(programs) == 1 and programs[0] == payload(sources["init"]), "unexpected init")
    return constants(header, programs[0])


def require_match(host, guest):
    require(set(guest) == set(host) == FIELDS, "NCM field set differs")
    mismatches = sorted(k for k in FIELDS if host[k] != guest[k])
    require(not mismatches, "NCM mismatch in "+", ".join(mismatches))


def network_for_service(guest, service, station):
    """Use the exact service identity. The station-only serial is not inherited."""
    require_match(service, guest)
    require(set(station) == FIELDS and all(guest[k] == station[k] for k in FIELDS-{"serial"}),
            "unexpected difference from station network")
    return dict(guest)


def compare_releases():
    """Diagnose the three sealed releases. Never write a replacement delivery."""
    import s22plus_mainline_m4_v1 as m4
    from s22plus_native_records_v3 import read, pin
    from s22plus_mainline_access_v1 import raw, endpoint

    station = m4.EARLY["station-20261216-2"]
    service = m4.BRIDGE["bridge-20261216-2"]
    releases = {}
    witnesses = {}
    for label, version, capture in (
        ("pilot", m4.V2_PILOT, "network-W/usb-after-connect.capture.json"),
        ("station", station, "station/network/usb-tls.capture.json"),
        ("bridge", service, None),
    ):
        base = ROOT/version.owner/"task-1"
        closure = read(base/"closed.json")
        operation = read(verify(closure["operation"]))
        receipt = operation["N"]["qualification"]
        require(receipt == pin(ROOT/version.delivery) and receipt["sha256"] == version.seal,
                "wrong release")
        delivery = read(verify(receipt))
        require(delivery["ap"]["sha256"] == version.ap and
                operation["N"]["ap"] == delivery["ap"], "wrong AP")
        header = Path(delivery["ap"]["path"]).parent/"board.inc"
        identity = packaged_inputs(delivery, header.read_text())
        releases[label] = (delivery, identity)
        if capture is not None:
            require_match(delivery["network"], identity)
            record = base/"operation-0001/io-mainline-evidence"/capture
            index = read(verify(closure["raw_captures"]))["captures"]
            require(any(r["receipt"] == pin(record) for r in index), "foreign NCM capture")
            witnesses[label] = raw.load_handle(record)

    delivery, guest = releases["bridge"]
    expected = network_for_service(guest, releases["pilot"][1], releases["station"][1])

    def accepted(plan, handle):
        try:
            result = endpoint(handle, dict(network=plan, candidate_id=service.ap, port=delivery["port"]))
        except ValueError as error:
            if str(error) != "wrong USB device on the bound path":
                raise
            return False
        require(result is not None, "missing positive control")
        return True

    return dict(mismatches=sorted(k for k in FIELDS if delivery["network"][k] != expected[k]),
                recorded={k: accepted(delivery["network"], h) for k, h in witnesses.items()},
                proposed={k: accepted(expected, h) for k, h in witnesses.items()},
                device_actions=0, authority=False)


if __name__ == "__main__":
    import json
    print(json.dumps(compare_releases(), sort_keys=True))
