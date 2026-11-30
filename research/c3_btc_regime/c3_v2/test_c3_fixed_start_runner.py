#!/usr/bin/env python3
"""Runner-level synthetic checks for the fixed-start local runner copy.
No main(), no history, no download."""
import importlib.util, os, unittest
from pathlib import Path
from types import SimpleNamespace
HERE = Path(__file__).resolve().parent
HEADP = Path(os.environ["C3_HEAD_RUNNER"])
def _load(p, n):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
HEAD = _load(HEADP, "head_runner")
NEW = _load(HERE / "run_combo_l02_opt01_shared_backtest.c3_fixed_start_local.py", "fixed_start_runner")
H4 = NEW.H4
CTRL = {"global_max_slots": 0, "global_daily_loss_u": 0.0, "same_inst_policy": "off", "leg_sides": ["long", "short"], "uncomputable": {}}
class R(unittest.TestCase):
    def test_c3_validate_still_refused(self):
        for M in (HEAD, NEW):
            with self.assertRaises(RuntimeError) as e:
                M.validate_candidate_args(SimpleNamespace(candidate_id=M.C3_ID))
            self.assertEqual(str(e.exception), str(HEAD.C3_REFUSAL))
    def test_absent_same_as_head(self):
        self.assertEqual(NEW._combo_init(dict(CTRL)), HEAD._combo_init(dict(CTRL)))
    def test_manifest_missing_blocks_both(self):
        os.environ["C3_IMPL_DIR"] = str(HERE)
        c = dict(CTRL); c["c3"] = {"bars": [(i * H4 + 1000 * H4, 5.0) for i in range(300)]}
        cb = NEW._combo_init(c); pos, pend = {}, {}
        t = 1300 * H4
        self.assertTrue(NEW._combo_gate(cb, 0, "X", t, pos, pend, None))
        self.assertTrue(NEW._combo_gate(cb, 1, "X", t, pos, pend, None))
        self.assertEqual(cb["c3"]["counts"], {"frozen_manifest_missing": 2})
        self.assertEqual((pos, pend), ({}, {}))
    def test_hash_mismatch_refused(self):
        os.environ["C3_IMPL_DIR"] = os.environ["C3_V1_DIR"]
        c = dict(CTRL); c["c3"] = {"bars": []}
        cb = NEW._combo_init(c)
        with self.assertRaises(RuntimeError):
            NEW._combo_gate(cb, 0, "X", 1300 * H4, {}, {}, None)
if __name__ == "__main__":
    unittest.main()
