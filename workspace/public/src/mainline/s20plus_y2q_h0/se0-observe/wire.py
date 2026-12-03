"""Decode the two fixed SE0 snapshots from one authenticated cable-owner exchange."""
from dataclasses import dataclass
import re
import secrets

PARENT = ("not_entered","enter_or_map","wrapper_clocks","populate_children")
CHILD = ("not_entered","allocation","map_or_core_clock","se_clock","irq_or_bus_frequency",
         "interconnect","clocks_or_pins","protocol_read","protocol_rejected","fifo_disabled",
         "fifo_setup","release_resources","register_adapter","fifo_changed")
PATH = ("not_attempted","of_node_resolution_error","of_node_mismatch","node_stat_error",
        "node_identity_mismatch","open_error","fd_stat_error","fd_identity_mismatch","opened")
ROW = re.compile(rb"([1-9][0-9]{0,5}),([0-9a-f]{8}),([0-9a-f]{8}),([0-8]),(0|[1-9][0-9]{0,3})")


def phase(word, names):
    if word == 0xffffffff:
        return dict(phase="unavailable")
    if word == 0:
        return dict(phase=names[0])
    index, proto, code = word >> 24, (word >> 16) & 255, word & 65535
    if not 0 < index < len(names) or (code>4095 and code not in (65534,65535)):
        raise ValueError("invalid probe word")
    if names is PARENT or index<8:
        if proto: raise ValueError("protocol before sample")
    elif (index==8)==(proto==3):
        raise ValueError("protocol inconsistent with gate")
    success_stage = 3 if names is PARENT else 12
    if names is CHILD and index==7 and code!=65535:
        raise ValueError("protocol read has no direct return")
    if names is CHILD and index==1 and code not in (12,65535):
        raise ValueError("unexpected allocation return")
    if code==0 and index!=success_stage:
        raise ValueError("probe returned success before its last stage")
    if names is CHILD and index in (8,9,13) and code not in (19,65535):
        raise ValueError("wrong gate return")
    if code==65535:
        status="in_progress"
    elif code==65534:
        status="unrepresentable_return"
    else:
        status=-code
    return dict(phase=names[index],result=status,protocol=proto if names is CHILD and index>=8 else None)


def snapshot(field):
    match=ROW.fullmatch(field)
    if match is None:
        raise ValueError("invalid snapshot fields")
    ms=int(match[1])
    wrapper=phase(int(match[2],16),PARENT)
    driver=phase(int(match[3],16),CHILD)
    path,error=int(match[4]),int(match[5])
    registered=driver["phase"]=="register_adapter" and driver.get("result")==0
    if not 5000<=ms<120000 or bool(path)!=registered or error>4095 or bool(error)!=(path in (1,3,5,6)):
        raise ValueError("inconsistent user-space endpoint observation")
    return dict(ms=ms,wrapper=wrapper,driver=driver,path=PATH[path],errno=error)


@dataclass(frozen=True)
class Query:
    build: bytes
    nonce: bytes

    @classmethod
    def fresh(cls,build):
        return cls(build,secrets.token_hex(16).encode())

    def packet(self):
        if not all(re.fullmatch(rb"[0-9a-f]{32}",s) for s in (self.build,self.nonce)):
            raise ValueError("invalid USB build or challenge")
        return b"\nY2QC Q "+self.build+b" "+self.nonce+b"\n"

    def decode(self,frame):
        self.packet()
        prefix=b"\nY2QC R "+self.build+b" "+self.nonce+b" G1 "
        if not frame.startswith(prefix) or not frame.endswith(b"\n") or len(frame)>256:
            raise ValueError("wrong SE0 frame")
        early,late=map(snapshot,frame[len(prefix):-1].split(b" "))
        if early["ms"]>late["ms"]:
            raise ValueError("reversed SE0 epochs")
        complete=all(s[k]["phase"]!="unavailable" for s in (early,late) for k in ("wrapper","driver"))
        return dict(state="se0_observed" if complete else "se0_partial",early=early,at_request=late)


def compare_with_host(query,frame,*,cue_ms,confirmed_ms,sent_ms,received_ms,first_generation,
                      query_generation,reply_generation,baseline_vacant_witnessed=False):
    if not (0<=cue_ms<=confirmed_ms<=sent_ms<=received_ms and query_generation
            and query_generation==reply_generation and query_generation!=first_generation
            and (first_generation or baseline_vacant_witnessed is True)):
        raise ValueError("wrong replug or request generation")
    return query.decode(frame)
