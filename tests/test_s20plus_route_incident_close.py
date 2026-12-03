from contextlib import ExitStack
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"workspace/public/src/scripts/revalidation"))
import s20plus_g986n_route_incident_close as close


class IncidentClose(unittest.TestCase):
    def test_disposition_cuts(self):
        for case in ("normal","before-unlink","after-unlink","foreign","missing","reappeared"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp, ExitStack() as ctx:
                root=Path(tmp); guard=root/"guard"; ticket=root/"ticket";ticket.mkdir(mode=0o700)
                raw=b"original guard"; guard.write_bytes(raw)
                outcome={"historical_original_transfer_proved":False}
                for k,v in (("GUARD",guard),("TICKET",ticket),("STORE",root)):
                    ctx.enter_context(patch.object(close,k,v))
                ctx.enter_context(patch.dict(close.prior.HISTORY,{guard:close.io.sha(raw)}))
                ctx.enter_context(patch.object(close,"subject",return_value="input"))
                ctx.enter_context(patch.object(close,"pinned_history",return_value=outcome))
                close.publish("activation.json",{"subject":"input","review":"PASS_GO"})
                close.publish("decision.json",close.DECISION)
                if case in ("before-unlink","after-unlink","reappeared"): close.publish("close.json",outcome)
                if case in ("after-unlink","missing"): guard.unlink()
                if case=="foreign": guard.write_bytes(b"other")
                if case=="reappeared": close.publish("released.json",{"close":close.io.sha(close.encoded(outcome))})
                # Shared target lease is only taken for this fixture against a dummy registry.
                from contextlib import nullcontext
                ctx.enter_context(patch.object(close.registry,"target_session_lease",return_value=nullcontext()))
                ctx.enter_context(patch.object(close.registry,"require_no_f1_owner"))
                if case in ("missing","foreign","reappeared"):
                    with self.assertRaises((OSError,ValueError)):close.close()
                    if case!="missing": self.assertTrue(guard.is_file())
                else:
                    self.assertEqual(close.close(),outcome)
                    self.assertFalse(guard.exists())
                    self.assertEqual(close.close(),outcome)
