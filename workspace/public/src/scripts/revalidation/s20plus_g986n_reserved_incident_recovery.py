#!/usr/bin/env python3
"""First original-only restore for the S20+ upstream reservation incident."""
from pathlib import Path
import sys
from types import SimpleNamespace

import s20plus_g986n_tlmm_reserved_f1 as trial

SCRIPT = Path(__file__).resolve()
prior = SCRIPT.with_name("s20plus_g986n_deferred_incident_recovery.py")
impl = trial.stage.load(prior, "_s20_incident_mechanism",
                        "e474b24daafb72ae07e126420d3b471e15a46f260d70a92b3db83cc4e50e95f7")
RUN = trial.RUN_ROOT / "run-1795893866079887990"
TICKET = RUN.with_name("ticket-1795893866079887990")
impl.trial = SimpleNamespace(bind=trial.bind, parent=trial.parent, cstage=trial.acm,
                             SCRIPT=trial.SCRIPT, render=trial.render, EXP=trial.EXP, LAST=trial.LAST)
impl.owner, impl.base, impl.stage, impl.require = trial.owner, trial.base, trial.stage, trial.require
impl.SCRIPT, impl.RUN, impl.TICKET = SCRIPT, RUN, TICKET
impl.BINDING = "5f4de7b8c0e02ff6318da4bb918bcbe988a08f210ea4624e28fb5e59d454ff4e"
impl.POLICY = impl.ROOT / "docs/operations/S20PLUS_RESERVED_GPIO_ONE_RUN_RECOVERY_2026-11-29.md"
impl.TEST = impl.ROOT / "tests/test_s20plus_g986n_reserved_incident_recovery.py"
impl.AUTH = TICKET / "incident-review.json"
impl.PREFIX = "S20PLUS-G986N-RESERVED-ORIGINAL-RECOVERY:"
impl.HISTORY = {
    "prepared.json": "37884b49446f98e6c37613286ede318bb4f38169da21f1d3d95c1fa39e44651d",
    "candidate-result.json": "ffd6b2b15f1621178be3a520c9e3b5b502df01e16f780a3845b9f923e6a4ae6d",
    "physical-observation-miss.json": "964396d54ad89ded97ca7d8c20eec0137ac29bb0baacbbc740f714831a9d506c",
}
impl.OLD_ACTIVATION = "496a2ac6f0884796e83821a60af8ded794eba9d6d96c5f4c8b667cbe682d0c29"
historical_authority = trial.owner.common_authority
inherited_identity = impl.identity


def historical_common(data):
    previous, marker, addition = data.partition(b"\nFor S20+ GPIO reservation run ")
    impl.require(marker and impl.sha(previous) == "4b0a3d4971678855262e13b09fc55c3c4a5b5074016a5154ab26bdc4b53a5ce2"
                 and addition.endswith(b"The original observation remains consumed.\n"),
                 "historical common authority differs")
    return historical_authority(previous)


def identity():
    record = inherited_identity()
    for path in (prior, impl.ROOT / "docs/operations/S20PLUS_DEFERRED_WORKER_ONE_RUN_RECOVERY_2026-11-27.md"):
        record["files"][str(path.relative_to(impl.ROOT))] = impl.sha(impl.base.view.read_file(path))
    return record


impl.historical_common, impl.identity = historical_common, identity

if __name__ == "__main__":
    try:
        sys.exit(impl.main(sys.argv[1:]))
    except Exception as error:
        print(impl.json.dumps(dict(status="STOP_S20PLUS_RESERVED_RECOVERY", error=type(error).__name__,
                                   reason=str(error)[:180])))
        sys.exit(2)
