"""Offline unit tests for e88 C3 live candidate scripts (OPT01_Short_C3.py & Long02_C3.py).
Synthetic data only. Verifies AST, default-OFF parity, exact SMA200+EMA200 parity against
frozen c3_btc_regime_fixed_start.py, boundary rules, unclosed-bar exclusion, and fail-closed.
"""
import ast
import importlib.util
import math
import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent
H4 = 14_400_000

# Load frozen C3 reference module if available
C3_REF_PATH = Path("/working_dir/c_2489dfdd31128db8/work/c3_bundle/research/c3_btc_regime/c3_v2/c3_btc_regime_fixed_start.py")


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_rows(start_ms, closes, confirm_last="1"):
    rows = []
    for i, c in enumerate(closes):
        ts = start_ms + i * H4
        conf = confirm_last if i == len(closes) - 1 else "1"
        rows.append([str(ts), str(c), str(c), str(c), str(c), "1", "1", "1", conf])
    return rows


class TestE88C3LiveGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.opt = _load_mod("opt01_short_c3", BASE / "OPT01_Short_C3.py")
        # Long02_C3 imports long02_risk at top-level; add its repo dir to sys.path temporarily if needed
        # Let's check if long02_risk is importable; if not, test via AST/exec of evaluate_c3_btc_regime_from_rows
        cls.opt_src = (BASE / "OPT01_Short_C3.py").read_text(encoding="utf-8")
        cls.l02_src = (BASE / "Long02_C3.py").read_text(encoding="utf-8")
        cls.c3_ref = _load_mod("c3_ref", C3_REF_PATH) if C3_REF_PATH.is_file() else None

        # Extract Long02's evaluate_c3_btc_regime_from_rows cleanly in isolated namespace
        tree = ast.parse(cls.l02_src)
        ns = {"H4": H4, "C3_EMA_PERIOD": 200, "math": math}
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name == "evaluate_c3_btc_regime_from_rows":
                mod_ast = ast.Module(body=[node], type_ignores=[])
                exec(compile(mod_ast, "<Long02_C3:c3>", "exec"), ns)
        cls.l02_eval = staticmethod(ns["evaluate_c3_btc_regime_from_rows"])

    def test_01_ast_valid_and_default_off(self):
        ast.parse(self.opt_src)
        ast.parse(self.l02_src)
        self.assertFalse(self.opt.C3_BTC_REGIME_ENABLED)
        self.assertIn("C3_BTC_REGIME_ENABLED = os.getenv('C3_BTC_REGIME_ENABLED', '0')", self.l02_src)

    def test_02_199_bars_not_warm_blocks_both(self):
        t0 = 1700006400000
        rows = _make_rows(t0, [100.0] * 199)
        bt = t0 + 199 * H4
        ok_s, r_s, _ = self.opt.evaluate_c3_btc_regime_from_rows(rows, bt, "short")
        ok_l, r_l, _ = self.l02_eval(rows, bt, "long")
        self.assertFalse(ok_s)
        self.assertFalse(ok_l)
        self.assertEqual(r_s, "c3_ema_not_warm")
        self.assertEqual(r_l, "c3_ema_not_warm")

    def test_03_exact_200_sma_equal_boundary_allows_short_blocks_long(self):
        t0 = 1700006400000
        rows = _make_rows(t0, [100.0] * 200)
        bt = t0 + 200 * H4
        ok_s, r_s, info_s = self.opt.evaluate_c3_btc_regime_from_rows(rows, bt, "short")
        ok_l, r_l, info_l = self.l02_eval(rows, bt, "long")
        self.assertTrue(ok_s)
        self.assertEqual(r_s, "c3_allow_short")
        self.assertAlmostEqual(info_s["ema200"], 100.0, places=12)
        self.assertFalse(ok_l)
        self.assertEqual(r_l, "c3_bear_block_long")

    def test_04_bull_and_bear_direction_and_ema201_parity(self):
        t0 = 1700006400000
        closes_bull = [100.0] * 200 + [110.0]
        rows_bull = _make_rows(t0, closes_bull)
        bt = t0 + 201 * H4
        exp_ema_bull = 110.0 * (2.0 / 201.0) + 100.0 * (199.0 / 201.0)
        ok_s, _, info_s = self.opt.evaluate_c3_btc_regime_from_rows(rows_bull, bt, "short")
        ok_l, _, info_l = self.l02_eval(rows_bull, bt, "long")
        self.assertFalse(ok_s)
        self.assertTrue(ok_l)
        self.assertAlmostEqual(info_s["ema200"], exp_ema_bull, places=12)
        self.assertAlmostEqual(info_l["ema200"], exp_ema_bull, places=12)

        if self.c3_ref is not None:
            bars_ref = [(t0 + i * H4, c) for i, c in enumerate(closes_bull)]
            runs_ref = [(t0, t0 + 200 * H4)]
            dec = self.c3_ref.regime_at(bt, bars_ref, runs_ref)
            self.assertAlmostEqual(info_s["ema200"], dec["ema200"], places=12)
            self.assertTrue(dec["allow_long_new"]); self.assertFalse(dec["allow_short_new"])

        closes_bear = [100.0] * 200 + [90.0]
        rows_bear = _make_rows(t0, closes_bear)
        ok_s2, _, _ = self.opt.evaluate_c3_btc_regime_from_rows(rows_bear, bt, "short")
        ok_l2, _, _ = self.l02_eval(rows_bear, bt, "long")
        self.assertTrue(ok_s2)
        self.assertFalse(ok_l2)

    def test_05_unclosed_bar_ignored_and_missing_prev_bar_blocks(self):
        t0 = 1700006400000
        # 200 closed + 1 unclosed at bt (confirm="0") -> must use bar 199 (prev_bar), ignore bar 200
        rows = _make_rows(t0, [100.0] * 200 + [999.0], confirm_last="0")
        bt = t0 + 200 * H4
        ok_s, _, info_s = self.opt.evaluate_c3_btc_regime_from_rows(rows, bt, "short")
        self.assertTrue(ok_s)
        self.assertAlmostEqual(info_s["close_prev"], 100.0, places=12)

        # If prev_bar itself is confirm="0", must fail-closed
        rows_unconf = _make_rows(t0, [100.0] * 200, confirm_last="0")
        ok_s2, r_s2, _ = self.opt.evaluate_c3_btc_regime_from_rows(rows_unconf, bt, "short")
        self.assertFalse(ok_s2)
        self.assertEqual(r_s2, "c3_missing_prev_bar")

    def test_06_gap_breaks_run_fail_closed(self):
        t0 = 1700006400000
        # 250 bars but delete bar at index 100 -> latest contiguous run has only 149 bars < 200
        rows = _make_rows(t0, [100.0] * 250)
        del rows[100]
        bt = t0 + 250 * H4
        ok_s, r_s, info_s = self.opt.evaluate_c3_btc_regime_from_rows(rows, bt, "short")
        self.assertFalse(ok_s)
        self.assertEqual(r_s, "c3_ema_not_warm")
        self.assertEqual(info_s["run_len"], 149)

    def test_07_api_exception_fail_closed(self):
        class BrokenClient:
            def public_get(self, *args, **kwargs):
                raise RuntimeError("network down")
        bt = 1700006400000 + 200 * H4
        ok_s, r_s, _ = self.opt.check_c3_btc_regime_short(BrokenClient(), bt)
        self.assertFalse(ok_s)
        self.assertIn("c3_api_error", r_s)


if __name__ == "__main__":
    unittest.main()
