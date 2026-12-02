#!/usr/bin/env python3
"""Exact attended S20+ cable-attached diagnostic successor, dormant until adopted."""
from pathlib import Path
import hashlib
import json
import sys
import types

import s20plus_g986n_mainline_stage_f1 as stage

ACTIVE = True
SCRIPT = Path(__file__).resolve()
PREVIOUS = SCRIPT.with_name("s20plus_g986n_usb_download_f1.py")
PREVIOUS_SHA = "09eb2e405738a6d2827e30c75687251bc7ee524db623a7a7408513bdeacc5924"
PROFILE = "s20plus-g986n-usb-route-receipt-f1"
SOURCE = stage.ROOT / "workspace/public/src/mainline/s20plus_y2q_h0/usb-route-receipt"
PINS = SOURCE / "qualification.json"
PINS_SHA = "922471e520da13974a7782b36fdbab33721b149c8b993bad8d2acdc49811f266"


def pinned(path, expected):
    data = stage.view.read_file(path)
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("changed route diagnostic input " + path.name)
    return data


def predecessor():
    # The old source names the earlier positive PM8150 experiment. The diagnostic
    # owner must validate the latest negative USB result and its proved rollback.
    data = pinned(PREVIOUS, PREVIOUS_SHA)
    for old, new in (
        (b'b\'candidate["version"] == "s20plus-g986n-pon-preflight-f1"\'',
         b'b\'candidate["version"] == "s20plus-g986n-usb-download-f1"\''),
        (b'b\'== "OBSERVED_PON_CONFIGURATION_ORIGINAL_RETURNED"\'',
         b'b\'== "NO_PROOF_USB_COMMANDED_DOWNLOAD_ORIGINAL_RETURNED"\''),
        (b'(b\'meta["profile"]', b'(b\'terminal["experiment_pass"] is True\', b\'terminal["experiment_pass"] is False\'),\n            (b\'meta["profile"]'),
        (b'b\'meta["profile"] == "usb-commanded-download-h0"\'', b'b\'meta["profile"] == "usb-route-receipt-h0"\''),
    ):
        if data.count(old) != 1:
            raise ValueError("predecessor calibration adapter changed")
        data = data.replace(old, new)
    module = types.ModuleType("_s20_route_receipt_usb")
    module.__file__ = str(PREVIOUS)
    sys.modules[module.__name__] = module
    exec(compile(data, str(PREVIOUS), "exec"), vars(module))
    return module


usb = predecessor()
identity = json.loads(pinned(PINS, PINS_SHA))
last_root, previous_ap = usb.RUN_ROOT, usb.CANDIDATE
usb.ACTIVE, usb.SCRIPT, usb.PROFILE = ACTIVE, SCRIPT, PROFILE
usb.HEADING = "## S20+ attended USB route diagnostic successor\n"
usb.PREFIX = "S20PLUS-G986N-USB-ROUTE-RECEIPT-F1-APPROVE:"
usb.RUN_ROOT = last_root.with_name(PROFILE)
usb.LAST = last_root / "run-1796233728284110570"
usb.EXP = usb.EXP.with_name("s20plus-y2q-route-receipt-final-20261203")
usb.PREDECESSOR = previous_ap
usb.SOURCE_PINS = {usb.LAST/name: val for name, val in identity["previous"].items()}
usb.BUILD, usb.TEST = SOURCE/"build.py", stage.ROOT/"tests/test_s20plus_usb_route_receipt.py"
usb.H0, usb.QUAL = usb.EXP/"qualification.json", usb.EXP/"physical-preparation/qualification.json"
usb.PAIR, usb.STAGE = usb.EXP/"packaged/pair.json", usb.EXP/"candidate/stage.json"
c = usb.EXP/"candidate"
usb.HEADER, usb.INIT_ELF = c/"build-id.h", c/"ramfs/init"
usb.BOARD, usb.INITRD = c/"handoff/bound-board.dtb", c/"handoff/bound-initrd.gz"
for name, digest in identity["artifacts"].items():
    setattr(usb, name, digest)
base_review, base_scope = usb.review, usb.scope


def review():
    record = base_review()
    details = stage.ROOT/"docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md"
    common = stage.view.read_file(details)
    head = b"   The single S20+ cable-attached USB route diagnostic successor "
    if common.count(head) != 1:
        raise ValueError("exact common USB diagnostic scope missing")
    section = common[common.index(head):].split(b"\n\n", 1)[0]
    if hashlib.sha256(section).hexdigest() != identity["scope_sha256"]:
        raise ValueError("USB route diagnostic scope changed")
    for path, digest in {PREVIOUS: PREVIOUS_SHA, PINS: PINS_SHA,
                         **{SOURCE/n: h for n, h in identity["source"].items()}}.items():
        pinned(path, digest)
        record["frozen"][str(path)] = digest
    record["schema"] = "s20plus_attended_usb_route_receipt_v1"
    return record


def scope():
    return dict(base_scope(), route_records_max=8, route_reader_stdout_max=256,
                route_evidence="one independently authenticated sample at a time")


def _configure_runtime(module):
    usb._configure_runtime(module)


def bind():
    usb.review, usb.scope = review, scope
    # Exact current host generation of the previously recovered physical connector.
    usb.t.MAPPING_SHA = "cfd84da833ba73cc159ca653c29d62fdac746f8d78072fdcd05d62bdf03ec3b8"
    usb.bind()
    stage._configure_runtime = _configure_runtime
    scanner = stage.load(SOURCE/"reader.py", "_s20_route_receipt_scanner", identity["source"]["reader.py"])
    # Preserve the existing telemetry and ACM decoders; replace only the
    # boot-bracketed stock command and its compact result on this owner.
    stage.reader = types.SimpleNamespace(**{**vars(stage.reader), "shell": scanner.shell,
        "parse": scanner.parse, "MAX_STDOUT": 256})
    usb.owner.ACTIVATION = usb.RUN_ROOT/"activation-route-receipt-current-port.json"
    stage.APPROVAL = "S20PLUS-G986N-USB-ROUTE-RECEIPT-BOUND:"
    stage.CONFIRM = "S20PLUS-G986N-USB-ROUTE-RECEIPT-ARRIVAL:"


if __name__ == "__main__":
    usb.nonce.ACTIVE, usb.nonce.bind = ACTIVE, bind
    if len(sys.argv) == 3 and sys.argv[1] == "--await-chat":
        bind()
        usb.t.chat.await_chat(Path(sys.argv[2]))
    else:
        usb.nonce.main(sys.argv[1:])
