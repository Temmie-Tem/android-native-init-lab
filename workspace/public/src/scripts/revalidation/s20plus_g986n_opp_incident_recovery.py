#!/usr/bin/env python3
"""G4 incident's first original-only restoration using the retained recovery owner."""
from pathlib import Path
import sys
from types import SimpleNamespace
import s20plus_g986n_se0_opp_f1 as trial

SCRIPT = Path(__file__).resolve()
MECHANISM = SCRIPT.with_name("s20plus_g986n_deferred_incident_recovery.py")
impl = trial.stage.load(MECHANISM, "_s20_g4_incident_mechanism",
                        "e474b24daafb72ae07e126420d3b471e15a46f260d70a92b3db83cc4e50e95f7")
RUN = trial.RUN_ROOT / "run-1796264156113436101"
TICKET = RUN.with_name("ticket-1796264156113436101")
impl.trial = SimpleNamespace(bind=trial.bind, parent=trial.prior, cstage=trial.nonce.live.acm,
                             SCRIPT=trial.SCRIPT, render=trial.nonce.render, EXP=trial.EXP, LAST=trial.LAST)
impl.owner, impl.base, impl.stage, impl.require = trial.owner, trial.base, trial.stage, trial.require
impl.SCRIPT, impl.RUN, impl.TICKET = SCRIPT, RUN, TICKET
impl.BINDING = "309372048aa75eba2bc2dd40ddc7f914c1f4eeb1231666afe1d69fa90ff8e1b5"
impl.POLICY = impl.ROOT / "docs/operations/S20PLUS_OPP_ONE_RUN_RECOVERY_2026-12-03.md"
impl.TEST = impl.ROOT / "tests/test_s20plus_opp_incident_recovery.py"
impl.AUTH = TICKET / "incident-review.json"
impl.PREFIX = "S20PLUS-G986N-OPP-ORIGINAL-RECOVERY:"
impl.HISTORY = {
    "prepared.json": "c1bc2367ee9c8cbfd81ffa94f3afdf3807fe708b3cd6e4c9c5cb4d0ceaf5f907",
    "candidate-result.json": "e42889777f55b7bb4ac1fa1f6a5cef4512416d43fdb56e66a69df3f3a635e282",
    "physical-observation-miss.json": "cd83cebeb1648ed1fde69c0e22c2ddc093c8d414f88f163a97f6a0f3bf39d357",
}
impl.OLD_ACTIVATION = "def106d1e0ded30c6360e9b2186431b7f9f68cb44612ebd0a9bbc8d5e3f45510"
original_common = impl.owner.common_authority
original_identity = impl.identity

def historical_common(data):
    before, marker, addition = data.partition(b"\nFor S20+ G4 run ")
    before = before.replace(b"**93** (supersedes revision 92", b"**92** (supersedes revision 91", 1)
    impl.require(marker and impl.sha(before) == "09a831ff80c9cc19df8ab4e2545f1ea3ce7f69845ada32300bc79d0d891211c3"
                 and addition.endswith(b"The original physical observation remains consumed.\n"),
                 "G4 historical common authority differs")
    return original_common(before)

def identity():
    record = original_identity()
    for path in (MECHANISM,impl.ROOT/"docs/operations/S20PLUS_DEFERRED_WORKER_ONE_RUN_RECOVERY_2026-11-27.md"):
        record["files"][str(path.relative_to(impl.ROOT))] = impl.sha(impl.base.view.read_file(path))
    return record

impl.historical_common, impl.identity = historical_common, identity

if __name__ == "__main__":
    try:
        sys.exit(impl.main(sys.argv[1:]))
    except Exception as error:
        print(impl.json.dumps(dict(status="STOP_S20PLUS_OPP_RECOVERY",error=type(error).__name__,reason=str(error)[:180])))
        sys.exit(2)
