"""Decode the fixed G3 frame, retaining the G2 checks on the SE0 consumer."""
import hashlib
from pathlib import Path
import re

source = Path(__file__).resolve().parent.parent / "se0-bind/wire.py"
retained = source.read_bytes()
if hashlib.sha256(retained).hexdigest() != "1eafa4cdc52bb9dbae243e2fb8927d458abb47c183c600ec89dac6b79e1b3f9c":
    raise ValueError("SE0 wire dependency changed")
binding = {"__name__": __name__, "__file__": str(source)}
exec(compile(retained, str(source), "exec"), binding)
compare_with_host = binding["compare_with_host"]
RSC = ("unseen", "suppliers", "pm_domain", "command_db", "populate_children")
CHILD = ("unseen", "device_add")
PD = ("unseen", "callback_entry", "callback_error", "register_provider")

def checkpoint(raw, phases):
    if not re.fullmatch(rb"[0-9a-f]{8}", raw):
        raise ValueError("malformed provider word")
    word = int(raw, 16)
    if word in (0, 0xffffffff):
        return {"phase": "unseen" if word == 0 else "unavailable"}
    stage, result = word >> 24, word & 0xffff
    if not 0 < stage < len(phases) or word & 0xff0000:
        raise ValueError("invalid provider stage")
    if result > 4095 and result not in (65534, 65535):
        raise ValueError("invalid provider result")
    if phases is PD and ((stage == 1 and result != 65535) or
                         (stage == 2 and result not in (12, 19, 22, 517))):
        raise ValueError("invalid RPMhPD callback result")
    if phases is RSC and stage == 1 and result not in (0, 11, 517, 65535):
        raise ValueError("invalid supplier check")
    if phases is RSC and stage == 3 and result not in (0, 22, 517, 65535):
        raise ValueError("invalid Command DB result")
    if phases is RSC and stage == 4 and result not in (0, 12, 65535):
        raise ValueError("invalid OF population result for this board")
    return {"phase": phases[stage], "result": "pending" if result == 65535 else
            "unexpected_return" if result == 65534 else -result}

class Query(binding["Query"]):
    def decode(self, frame):
        result = self._decode_words(frame)
        for key in ("early", "at_request"):
            if result[key]["rpmhpd"] == {"phase":"register_provider", "result":0}:
                raise ValueError("OPP-disabled transfer cannot register the RPMhPD provider")
        return result

    def _decode_words(self, frame):
        self.packet()
        prefix = b"\nY2QC R " + self.build + b" " + self.nonce
        header = prefix + b" G3 "
        if not frame.startswith(header) or not frame.endswith(b"\n") or len(frame) > 256:
            raise ValueError("incorrect provider report")
        early, late = (row.split(b",") for row in frame[len(header):-1].split(b" "))
        if len(early) != 7 or len(late) != 7:
            raise ValueError("incorrect provider field count")
        consumer = super().decode(prefix + b" G2 " + b" ".join(b",".join(row[:4]) for row in (early, late)) + b"\n")
        full = consumer["state"] == "binding_observed"
        for key, row in (("early", early), ("at_request", late)):
            for name, raw, phases in zip(("rsc", "pd_child", "rpmhpd"), row[4:], (RSC, CHILD, PD)):
                event = checkpoint(raw, phases)
                consumer[key][name] = event
                full &= event["phase"] != "unavailable"
        first, last = consumer["early"]["pd_child"], consumer["at_request"]["pd_child"]
        if first.get("result") == 0 and last != first and last["phase"] != "unavailable":
            raise ValueError("child registration receipt changed")
        consumer["state"] = "power_observed" if full else "power_partial"
        return consumer
