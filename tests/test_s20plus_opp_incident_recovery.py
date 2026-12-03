"""Apply the retained incident suite to the G4 owner, its snapshot and its G3 archive."""
import hashlib
from pathlib import Path

previous = Path(__file__).with_name("test_s20plus_g986n_reserved_incident_recovery.py")
source = previous.read_bytes()
if hashlib.sha256(source).hexdigest() != "24fde74ad79d89cbb5a335d3c99dfba5ed1f0d41eb0ba099a98859c44c5351c3":
    raise ValueError("retained incident suite changed")
for old, new, count in (
    ("s20plus_g986n_reserved_incident_recovery", "s20plus_g986n_opp_incident_recovery", 6),
    ("4c48aea14381a3056545dda579da071c7999e7a6795d41e9ec70cfc3c1bce8c8",
     "fe92731a9274fe0273d9d6b76e8e2019dc7f831a05a8db30b1515a668b8a2926", 1),
    ("r.trial.parent.ORIGINAL_AP", "r.ROOT/'workspace/private/outputs/s20plus_g986n/boot_recovery_canary_b0_v1/rollback/AP.tar.md5'", 1),
    ("s20plus_g986n_tlmm_direction_f1", "s20plus_g986n_se0_power_confirm_f1", 1),
    ("p.RUN_ROOT/'activation.json'", "p.RUN_ROOT/'activation-confirmation.json'", 1),
):
    if source.count(old.encode()) != count:
        raise ValueError("unexpected test fixture " + old)
    source = source.replace(old.encode(), new.encode())
exec(compile(source, str(previous), "exec"))
