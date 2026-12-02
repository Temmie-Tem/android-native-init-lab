"""One S20+ cable snapshot response on an already bound, same-generation ACM stream."""
from dataclasses import dataclass
import re
import secrets

HEX = re.compile(rb"[0-9a-f]{32}")
ROW = re.compile(rb"(0|[1-9][0-9]{0,5}),([NAPDBCSRU?]),([01][0-9a-f]{2}),([01][0-9a-f]{2}),([01][0-9a-f]{2})")
NAMES = ("initial", "vbus-off-cc-open", "vbus-on-cc-sink", "configured-after-reattach")


@dataclass(frozen=True)
class Query:
    build: bytes
    nonce: bytes

    @classmethod
    def fresh(cls, build):
        return cls(build, secrets.token_hex(16).encode())

    def packet(self):
        if not HEX.fullmatch(self.build) or not HEX.fullmatch(self.nonce):
            raise ValueError("invalid build or nonce")
        return b"\nY2QC Q "+self.build+b" "+self.nonce+b"\n"

    def decode(self, frame):
        self.packet()
        prefix = b"\nY2QC R "+self.build+b" "+self.nonce+b" "
        if len(frame)>256 or not frame.startswith(prefix) or not frame.endswith(b"\n"):
            raise ValueError("wrong cable response")
        fields = frame[len(prefix):-1].split(b" ")
        if not 4<=len(fields)<=7 or fields[0] not in (b"0",b"1",b"2") or fields[2]!=b"C":
            raise ValueError("invalid report header")
        if not re.fullmatch(rb"[1-9][0-9]{0,5}",fields[1]) or int(fields[1])>=120000:
            raise ValueError("invalid report time")
        report_ms=int(fields[1])
        if len(fields)<7 and report_ms<55000:
            raise ValueError("partial prefix before fallback")
        chip=int(fields[0])
        rows=[]
        for name, raw in zip(NAMES,fields[3:]):
            match=ROW.fullmatch(raw)
            if not match:
                raise ValueError("invalid phase row")
            ms=int(match[1])
            bc,cc,ctl=(int(v,16) for v in match.groups()[2:])
            if (ms<1000 or ms>report_ms or rows and ms<rows[-1]["ms"]+250
                    or max(bc,cc,ctl)>256 or (bc==256)!=(cc==256)
                    or (chip!=2 and bc!=256) or (bc==256 and ctl!=256)):
                raise ValueError("inconsistent phase observation")
            if name==NAMES[1]:
                initial=rows[0]
                initially_on=(initial["bc"] is not None and initial["bc"]&128 and initial["cc"]&7==1)
                if ms-initial["ms"] < (500 if initially_on else 1000):
                    raise ValueError("off edge is too early for the debounced samples")
            if name==NAMES[2] and ms-rows[-1]["ms"]<500:
                raise ValueError("return edge is too early for deglitch")
            if name==NAMES[1] and (bc==256 or bc&128 or cc&7):
                raise ValueError("off row has no matching electrical sample")
            if name in NAMES[2:] and (bc==256 or not bc&128 or cc&7!=1):
                raise ValueError("return row has no matching electrical sample")
            udc=match[2].decode()
            if name==NAMES[3] and udc!="C":
                raise ValueError("post-return UDC not configured")
            rows.append(dict(phase=name,ms=ms,udc=udc,bc=None if bc==256 else bc,
                             cc=None if cc==256 else cc,control1=None if ctl==256 else ctl))
        return dict(chip=("no-adapter","unverified-chip","identified")[chip], report_ms=report_ms,
                    observations=rows)


def compare_with_host(query, frame, *, cue_ms, confirmed_ms, sent_ms, received_ms,
                      first_generation, query_generation, reply_generation, baseline_vacant_witnessed=False):
    """Reduce one bound capture. All host timestamps come from the same monotonic clock."""
    facts=query.decode(frame)
    if not (0<=cue_ms<=confirmed_ms<=sent_ms<=received_ms and query_generation
            and query_generation==reply_generation and first_generation!=query_generation
            and (bool(first_generation) or baseline_vacant_witnessed is True)):
        raise ValueError("unbound replug window or endpoint generation")
    rows=facts["observations"]
    # Bounds from the actual request and reply. Leave at least a millisecond
    # for each clock's quantization; close calls are ambiguous, never rounded in.
    def window(row):
        age=facts["report_ms"]-row["ms"]
        return (sent_ms-age-2,received_ms-age+2)
    if len(rows)<4:
        return dict(state="partial",**facts)
    initial,off,on,configured=map(window,rows)
    # Projection covers timestamp quantization, not unmeasured oscillator drift
    # or suspend. Actual host-side USB attach and cue attribution remain separate.
    first=rows[0]
    if first["bc"] is None or not first["bc"]&128 or first["cc"]&7!=1:
        return dict(state="initial_cable_power_unproved",**facts)
    if not (initial[1]<cue_ms and cue_ms<=off[0] and off[1]<=confirmed_ms
            and cue_ms<=on[0] and on[1]<=confirmed_ms and cue_ms<=configured[0]):
        return dict(state="edge_timing_unproved",**facts)
    return dict(state="three_phases_timing_compatible",**facts)
