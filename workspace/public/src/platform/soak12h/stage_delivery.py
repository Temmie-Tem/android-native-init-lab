"""H0 import of an unconsumed SK02 build into another checkout, before review.

Odin's capture names an absolute path. Copy the bytes, do a new isolated
parse there and emit a PRIVATE proposed catalog. Never edit a binding,
rewrite an original receipt, import an owner or select a review.
"""
from pathlib import Path
import os
import sys

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1]
ROOT = SRC.parents[2]
sys.path[:0] = [str(SRC), str(SRC/"scripts/revalidation"), str(SRC/"scripts/host_tools"), str(HERE)]
import s22plus_v2_attended_registry as reg
from s22plus_native_records_v3 import pin, read, verify, publish, require, private_path
from s22plus_wifi_odin_preflight_v1 import verify_evidence
from s22plus_mainline_smp_v1 import member_receipt
from build_board import PINS


def copy_private(ref, path):
    source = verify(ref, maximum=128 << 20)
    require(path.parent.resolve(strict=True)==path.parent, "indirect destination")
    with path.open("xb") as out:
        out.write(source.read_bytes())
        out.flush()
        os.fsync(out.fileno())
    receipt = pin(path, maximum=128 << 20)
    require(receipt == dict(ref, path=str(path)), "copy mismatch")
    return receipt


def stage(source, root):
    require(source.is_absolute() and source.resolve(strict=True)==source and source!=root,
            "expected a separate retained H0 checkout")
    work = private_path(root, root/reg.SOAK_BASE, exists=False)
    require(not work.exists() and not (root/reg.SOAK_OWNER).exists() and not (source/reg.SOAK_OWNER).exists(),
            "do not rebind a delivery in use")
    row = read(root/reg.SOAK_CATALOG)
    original = pin(private_path(source, source/reg.SOAK_BASE/"delivery.json"))
    value = read(verify(original))
    require(row == read(source/reg.SOAK_CATALOG) and row["state"]=="PENDING_CONTRACT"
            and row["seal"]==original["sha256"] and row["ap"]==value["ap"]["sha256"]
            and not value["authority"] and not value["device_actions"], "source seal")
    evidence = read(verify(value["qualification"]))
    carrier = read(verify(evidence["carrier"]))
    require(carrier["ap"]==evidence["ap"]==value["ap"] and
            carrier["runtime_sources"]==value["runtime_sources"], "unbound carrier")
    verify_evidence(source, value["ap"], read(verify(value["odin"])))
    updated = [pin(root/n) for n in reg.SOAK_SOURCES[1:]]
    require(evidence["observer"] == [dict(p, path=str(source/n)) for p,n in zip(updated,reg.SOAK_SOURCES[1:])],
            "observer changes need new qualification")
    harness = source/reg.SOAK_BASE
    tool = pin(harness.parent/"inputs/odin_bwrap.py")
    require(tool["sha256"]==PINS["odin_bwrap.py"], "wrong isolated harness")
    work.mkdir(mode=0o700, parents=True)
    # Only copy the fixed parser, never import code by searching the donor.
    parser = copy_private(tool, work/"odin_bwrap.py")
    sys.path.insert(0, str(work))
    import odin_bwrap
    require(pin(Path(odin_bwrap.__file__).resolve())==parser, "foreign parser")
    ap = copy_private(value["ap"], work/"AP.tar.md5")
    require(member_receipt(ap)==value["member"], "different BOOT member")
    odin = work/"odin"
    odin.mkdir(mode=0o700)
    result = odin_bwrap.qualify(root, ap, odin)
    verify_evidence(root, ap, result)
    common = dict(ap=ap, odin=publish(odin/"result.json", result),
                  runtime_sources={k:copy_private(v, work/k) for k,v in value["runtime_sources"].items()})
    lan = copy_private(value["lan_identity"], work/"lan.json")
    records = {}
    for k,ref in evidence["records"].items():
        raw = read(verify(ref))
        copied = {field:copy_private(raw[field], work/(k+"-"+field)) for field in ("trace","console")}
        records[k] = publish(work/(k+".json"), dict(raw, **copied, original=ref))
    # Keep original build, code and VM provenance intact. Copy the current
    # consumer's private inputs so the live owner needs no other checkout.
    build = copy_private(carrier["build"], work/"build-sk02.json")
    carrier_copy = publish(work/"carrier.json", dict(carrier, **common, build=build,
                           isolation=pin(odin/"isolation.json"), original=evidence["carrier"]))
    ram = [copy_private(ref, work/f"ram-{i}.json") for i,ref in enumerate(evidence["ram"])]
    proof = publish(work/"qualification.json", dict(evidence, ram=ram, original=value["qualification"],
                    carrier=carrier_copy, observer=updated, records=records, ap=ap, lan_identity=lan))
    creds = {k:copy_private(v, work/k) for k,v in value["credentials"].items()}
    delivery = publish(work/"delivery.json", dict(value, **common, qualification=proof, lan_identity=lan,
                       qemu=[records[k] for k in ("realtime", "model")], credentials=creds,
                       wifi_key=copy_private(value["wifi_key"], work/"wifi.key"),
                       binding=copy_private(value["binding"], work/"binding"), original=original))
    proposed = publish(work/"catalog.proposed.json", dict(row, seal=delivery["sha256"]))
    print("private catalog", proposed["sha256"], "delivery", delivery["sha256"])
    return proposed


if __name__=="__main__":
    os.umask(0o077)
    require(len(sys.argv)==2, "retained H0 checkout required")
    stage(Path(sys.argv[1]), ROOT)
