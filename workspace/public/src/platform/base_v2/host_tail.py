"""Private H0 snapshots of the USB rows already accepted by the station probe."""
from contextlib import contextmanager
import hashlib
import json
import uuid
from unittest.mock import patch

import build_l0 as lab
import classify
import probe


def snapshot(ring, prefix):
    """The raw transaction was fsynced before decode. Bind just that prefix."""
    lab.require(ring.boot and not ring.reset and ring.rows and
                ring.rows[-1]["seq"] == ring.seen and prefix.endswith(b"\n"),
                "no complete same-boot USB tail")
    classify.validate_rows(ring.rows)
    rows = ring.rows[-lab.battery.LIMIT:]
    return dict(schema="BV21_USB_TAIL", authority=False, device_actions=0,
                boot=str(uuid.UUID(bytes=ring.boot)), last_sequence=ring.seen,
                prefix_bytes=len(prefix), prefix_sha256=hashlib.sha256(prefix).hexdigest(),
                rows=rows, panic_reason=None)


@contextmanager
def capture():
    """Wrap only the local VM. No extra pull, connection, timer or control."""
    class Recording(probe.Probe):
        def exchange(self, op, due):
            result = super().exchange(op, due)
            if op == "U" and result and not self.ring.reset:
                lab.require(self.key and result[0] == self.ring.boot, "unbound USB tail")
                data = snapshot(self.ring, self.trace.read_bytes())
                lab.publish(self.folder/f"usb-tail-{self.ring.seen:08d}.json", data)
            return result
    with patch.object(probe, "Probe", Recording):
        yield


class Replay(classify.Replay):
    """Decode only authenticated complete transactions from an H0 trace.

    The prefix callback fires before an incomplete later transaction can
    abort replay. It never assigns a terminal verdict to a partial trace.
    """
    def __init__(self, raw, key, save):
        lab.require(len(key) == 32 and len(raw) <= 2 << 20, "trace or key bound")
        self.lines = raw.splitlines(keepends=True)
        events = [json.loads(line) for line in self.lines if line.endswith(b"\n")]
        super().__init__(events, 1, key=key, permit_seconds=100)
        self.save = save

    def transaction(self, op, due):
        reply = super().transaction(op, due)
        if op == "U" and reply and not self.ring.reset:
            prefix = b"".join(self.lines[:self.pos])
            self.save(f"usb-tail-{self.ring.seen:08d}.json", snapshot(self.ring, prefix))
        return reply


def check_tail(folder, raw, key):
    files = []
    def compare(name, value):
        path = folder/name
        lab.require(lab.read(path) == json.loads(json.dumps(value)), "USB tail drift")
        files.append(lab.pin(path))
    decoder = Replay(raw, key, compare)
    decoder.assess(lab.SECONDS)
    lab.require(len(files) == 2 == len(list(folder.glob("usb-tail-*.json"))),
                "USB snapshot count")
    return files
