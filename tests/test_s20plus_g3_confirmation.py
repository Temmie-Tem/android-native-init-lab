from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "workspace/public/src/mainline/s20plus_y2q_h0/se0-power-confirm"))
import confirmation as window

class Confirmation(unittest.TestCase):
    def dialog(self, second, code=0, observation_ends=200):
        now = [0.0]
        events, commands = [], []
        clock = SimpleNamespace(monotonic=lambda:now[0], time=lambda:now[0],
                                sleep=lambda delta:now.__setitem__(0, round(now[0]+delta, 3)))
        def launch(cmd, **kwargs):
            commands.append(cmd)
            return SimpleNamespace(poll=lambda:code if now[0]>=second else None,
                                   kill=lambda:None, wait=lambda:None)
        popup = window.popup
        with patch.dict(popup.__globals__, time=clock):
            popup(lambda: True, lambda name, stamp:events.append(name),
                  observing=lambda: now[0] < observation_ends, spawn=launch,
                  notice=SimpleNamespace(TITLE="fixture", SOUND="fixture", TEXT="fixture"))
        self.assertIn("--timeout=55", commands[0])
        return events

    def test_extended_confirmation(self):
        self.assertEqual(self.dialog(42), ["shown","operator-confirmed"])
        self.assertEqual(self.dialog(54.8), ["shown","operator-confirmed"])

    def test_timeout_cancel_and_observation_end(self):
        for second, code, end in ((55,0,200),(60,0,200),(40,1,200),(40,0,39)):
            with self.subTest(second=second,code=code,end=end):
                self.assertEqual(self.dialog(second,code,end), ["shown"])

    def test_stored_confirmation_bounds(self):
        folder = Path("ticket")
        for delay, original_ok, expected in ((54_999_999_999,True,True),(55_000_000_000,True,False),
                                              (-1,True,False),(35_000_000_000,False,False)):
            obs = SimpleNamespace(ticket=lambda run:folder,
                   saved=lambda p:{"monotonic_ns":10+(delay if "confirmed" in p.name else 0)})
            self.assertEqual(window.within_window(lambda *args:original_ok, obs,Path("run"),{},"generation"), expected)
