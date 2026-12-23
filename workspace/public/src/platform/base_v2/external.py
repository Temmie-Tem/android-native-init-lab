"""External private personalization of the sole registered BV21 board.

The already closed SK02 BOOT is the identity source. Read it through its
original seal. Never import PC private keys into the board or log material.
"""
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from provision import base, build, sk, pin, verify, read, require, sha
import s22plus_v2_attended_registry as registry

MAIN = base.PRIVATE.parents[1]
LIMIT = 128 << 20


def prior():
    root=MAIN/registry.SOAK_OWNER/"task-1"
    receipt=pin(root/"closed.json")
    require(receipt["sha256"]==registry.BV2_PREVIOUS,"SK02 closure drift")
    closed=read(verify(receipt))
    require(closed["terminal_state"]=="ANDROID_CLOSED_HEALTHY" and
            closed["original_A_transfers_total"]==closed["original_N_transfers_total"]==1 and
            closed["task"]==pin(root/"task.json"),"wrong parent")
    image=read(verify(closed["task"]))["N"]
    old=read(verify(image["qualification"]))
    catalog=read(MAIN/registry.SOAK_CATALOG)
    require(catalog==read(base.ROOT/registry.SOAK_CATALOG) and
            image["qualification"]["sha256"]==catalog["seal"] and
            image["ap"]==old["ap"] and image["ap"]["sha256"]==catalog["ap"] and
            old["variant"]=="SK02" and old["runtime_sources"]==image["runtime_sources"],"wrong SK02 delivery")
    return old


def provision(ram,folder):
    old=prior()
    archive=verify(old["runtime_sources"]["initramfs"],maximum=LIMIT).read_bytes()
    from s22plus_autonomous_inspect_v1 import unpack_boot
    require(unpack_boot(verify(old["ap"],maximum=LIMIT).read_bytes())["kernel"].count(archive)==1,
            "unbound identity archive")
    source=sk.unpack(archive)
    for k,v in old["credentials"].items():
        if k!="client.key":
            require(verify(v).read_bytes()==source["identity/"+k][0],"different certificate")
    require(verify(old["wifi_key"]).read_bytes()==source["wifi.key"][0],"different station key")
    for role in ("client","server"):
        cert=x509.load_pem_x509_certificate(source["identity/"+role+".crt"][0])
        secret=(source["identity/server.key"][0] if role=="server"
                else verify(old["credentials"]["client.key"]).read_bytes())
        key=serialization.load_pem_private_key(secret,password=None)
        require(key.public_key()==cert.public_key(),"certificate mismatch")
    require("identity/client.key" not in ram and build.sha(ram["transport"][0])==
            old["runtime_sources"]["transport"]["sha256"],"wrong transport")
    # New public study identifier, never a credential. Same private identity
    # as run 2, but no SK02 permit, approval, nonce or host owner is portable.
    binding=bytes.fromhex(registry.bv2_binding())
    for k in (*sk.MEMBERS,"hostkey","network/ssid","network/station.conf"):
        require(ram[k][1:]==source[k][1:] and
                ram[k][0]!=source[k][0], "invalid identity slot")
        ram[k]=(binding if k=="identity/binding" else source[k][0],*ram[k][1:])
    require(all(base.h0_identity.SENTINEL not in v[0] and b"public H0 fixture" not in v[0]
                for v in ram.values()),"unprovisioned image")
    (folder/"binding").write_bytes(binding)
