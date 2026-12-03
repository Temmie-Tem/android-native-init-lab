"""Two ordered RAM observations of platform registration and matching for the SE0 node."""
from dataclasses import dataclass
import re
import secrets

CREATE=("unseen","node_seen","no_compatible","skipped_type","populated_bus","disabled",
        "already_populated","allocation_failed","device_add","registered")
BIND=("unseen","entry_check","runtime_pm","global_defer","suppliers","resources_busy",
      "pinctrl","dma_configure","driver_sysfs","pm_activate","clock_defaults","pm_domain","driver_callback")
RESOURCE=("no_first_memory_resource","expected_0x980000_0x4000","other_memory_resource")
SUPPLIER=("unclassified","tlmm","gcc","power_controller","qup_virtual_icc","gem_noc",
          "config_icc","aggre2_noc","mc_virtual_icc","gpi_dma","interrupt_controller","iommu")
ROW=re.compile(rb"([1-9][0-9]{0,5}),([0-9a-f]{8}),([0-9a-f]{8}),([0-9a-f]{8})")

def unpack(word,names):
    if word==0:
        return dict(phase="unseen")
    if word==0xffffffff:
        return dict(phase="unavailable")
    stage,detail,rc=word>>24,(word>>16)&255,word&65535
    if not 0<stage<len(names) or rc not in (65534,65535) and rc>4095:
        raise ValueError("malformed binding stage")
    result=dict(phase=names[stage],result="pending" if rc==65535 else "unexpected_return" if rc==65534 else -rc)
    if names is CREATE:
        if stage<8 and (detail!=0 or rc!=(65535 if stage==1 else 0)):
            raise ValueError("invalid OF observation")
        if stage>=8:
            if detail>=len(RESOURCE) or (stage==9)!=(rc==0):
                raise ValueError("invalid platform registration")
            result["resource"]=RESOURCE[detail]
    else:
        if stage==4 and (rc not in (0,11,517,65535) or rc==517 and detail==0):
            raise ValueError("invalid supplier check result")
        if detail and not (stage==4 and rc==517 and (detail<len(SUPPLIER) or detail==255)):
            raise ValueError("misbound supplier")
        if stage==4 and rc==517:
            result["supplier"]=SUPPLIER[detail] if detail< len(SUPPLIER) else "other"
        if ((stage==1 and rc not in (65535,19,16)) or (stage==2 and rc!=65535)
                or (stage==3 and rc!=517) or (stage==5 and rc!=16)):
            raise ValueError("unreachable pre-probe outcome")
    return result

def sample(row):
    m=ROW.fullmatch(row)
    if not m or not 5000<=int(m[1])<120000:
        raise ValueError("invalid binding snapshot")
    of,bind,match=(int(x,16) for x in m.groups()[1:])
    match_names={0:"unseen",1:"no_match",2:"matched",0xffffffff:"unavailable"}
    if match not in match_names:
        raise ValueError("invalid platform match")
    return dict(ms=int(m[1]),creation=unpack(of,CREATE),binding=unpack(bind,BIND),match=match_names[match])

@dataclass(frozen=True)
class Query:
    build: bytes
    nonce: bytes

    @classmethod
    def fresh(cls,build):
        return cls(build,secrets.token_hex(16).encode())

    def packet(self):
        if not all(re.fullmatch(rb"[0-9a-f]{32}",s) for s in (self.build,self.nonce)):
            raise ValueError("invalid build or challenge")
        return b"\nY2QC Q "+self.build+b" "+self.nonce+b"\n"

    def decode(self,frame):
        self.packet()
        prefix=b"\nY2QC R "+self.build+b" "+self.nonce+b" G2 "
        if not frame.startswith(prefix) or not frame.endswith(b"\n") or len(frame)>256:
            raise ValueError("wrong binding response")
        early,late=map(sample,frame[len(prefix):-1].split(b" "))
        if early["ms"]>late["ms"]:
            raise ValueError("reversed samples")
        if (early["creation"]["phase"]=="registered" and late["creation"]["phase"]!="unavailable"
                and early["creation"]!=late["creation"]):
            raise ValueError("successful device registration record changed")
        full=all("unavailable" not in (s["creation"]["phase"],s["binding"]["phase"],s["match"])
                 for s in (early,late))
        return dict(state="binding_observed" if full else "binding_partial",early=early,at_request=late)

def compare_with_host(query,frame,*,cue_ms,confirmed_ms,sent_ms,received_ms,first_generation,
                      query_generation,reply_generation,baseline_vacant_witnessed=False):
    if not (0<=cue_ms<=confirmed_ms<=sent_ms<=received_ms and query_generation
            and query_generation==reply_generation and query_generation!=first_generation
            and (first_generation or baseline_vacant_witnessed is True)):
        raise ValueError("wrong replug or request generation")
    return query.decode(frame)
