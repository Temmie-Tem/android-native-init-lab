"""G4 OPP-enabled board receipts and one conditional post-confirmation read."""
import hashlib
from pathlib import Path
import re

def retained(directory, digest):
    path = Path(__file__).resolve().parent.parent / directory / "wire.py"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("changed retained " + directory)
    namespace = {"__file__": str(path), "__name__": __name__}
    exec(compile(raw, str(path), "exec"), namespace)
    return namespace

power = retained("se0-power", "4ffe710b4ba4d5844f0f625d011854241bf2dc06f2154f8f3fc3453f0ee9f4f3")
probe = retained("se0-observe", "f384a9b62c644f5f8fed61c9a2137766a96aef75ea86d969ecf6a77ba1b72738")
compare_with_host = power["compare_with_host"]
CONTROL = ("skipped", "adapter_unavailable", "id_read_failed", "id_unsupported",
           "mailbox_not_idle", "command_uncertain", "completion_unproved")

class Query(power["Query"]):
    def decode(self, frame):
        self.packet()
        prefix = b"\nY2QC R " + self.build + b" " + self.nonce
        header = prefix + b" G4 "
        if len(frame)>256 or not frame.startswith(header) or not frame.endswith(b"\n"):
            raise ValueError("invalid OPP report")
        early, late, control = frame[len(header):-1].split(b" ")
        rows = [early.split(b","), late.split(b",")]
        if any(len(r)!=8 or not re.fullmatch(rb"[0-9a-f]{8}",r[-1]) for r in rows):
            raise ValueError("invalid adapter field")
        g3 = prefix+b" G3 "+b" ".join(b",".join(r[:-1]) for r in rows)+b"\n"
        result = self._decode_words(g3)
        complete = result["state"] == "power_observed"
        for key, row in zip(("early","at_request"),rows):
            state = probe["phase"](int(row[-1],16), probe["CHILD"])
            result[key]["adapter"] = state
            complete &= state["phase"] != "unavailable"
        if not re.fullmatch(rb"[0-9a-f]{4}",control):
            raise ValueError("invalid CONTROL1 word")
        code = int(control,16)
        r = rows[1]
        eligible = (r[1],r[2],r[3],r[6],r[7]) == (
            b"09010000", b"0c000000", b"00000002", b"03000000", b"0c030000")
        if bool(code) != eligible or (code >= len(CONTROL) and not 256 <= code <= 511):
            raise ValueError("CONTROL1 receipt inconsistent with adapter")
        result["control1"] = {"state":"read","value":code-256} if code>=256 else {"state":CONTROL[code]}
        result["state"] = "opp_observed" if complete else "opp_partial"
        return result
