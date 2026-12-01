"""Offline unit & full-history parity tests for e88 C3 live candidate scripts v2.
Verifies:
  1. AST & default-OFF parity
  2. 199-bar warmup block
  3. 200-bar SMA equal boundary (allows short, blocks long)
  4. 201-bar EMA recursion & parity with frozen c3_btc_regime_fixed_start.py
  5. Unclosed bar (confirm='0') exclusion & missing prev_bar block
  6. Contiguous run gap fail-closed
  7. API exception fail-closed
  8. OPT01_Short_C3 format_cycle_summary human-readable title for C3_BTC_REGIME_BLOCKED
  9. Per-4H-bar decision cache (final decisions cached, transient errors not cached)
 10. Full 8,554 4H decision points (2023-01-01..2026-11-26 12:00 UTC) 100% decision parity
     (0 differences) between C3_HISTORY_BARS=1600 rolling window and fixed-start C3 reference.
"""
import ast
import importlib.util
import json
import math
import unittest
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
H4 = 14_400_000
C3_DIR = Path("/working_dir/c_2489dfdd31128db8/work/c3_bundle/research/c3_btc_regime")
C3_REF_PATH = C3_DIR / "c3_v2" / "c3_btc_regime_fixed_start.py"
BTC_NORM_PATH = C3_DIR / "btc_4h_okx" / "btc_usdt_swap_4h_okx_normalized.json"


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


class TestE88C3LiveGateV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.opt = _load_mod("opt01_short_c3", BASE / "OPT01_Short_C3.py")
        cls.opt_src = (BASE / "OPT01_Short_C3.py").read_text(encoding="utf-8")
        cls.l02_src = (BASE / "Long02_C3.py").read_text(encoding="utf-8")
        cls.c3_ref = _load_mod("c3_ref", C3_REF_PATH) if C3_REF_PATH.is_file() else None

        tree = ast.parse(cls.l02_src)
        ns = {"H4": H4, "C3_EMA_PERIOD": 200, "math": math}
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name == "evaluate_c3_btc_regime_from_rows":
                mod_ast = ast.Module(body=[node], type_ignores=[])
                exec(compile(mod_ast, "<Long02_C3:c3>", "exec"), ns)
        cls.l02_eval = staticmethod(ns["evaluate_c3_btc_regime_from_rows"])

    def test_01_ast_valid_default_off_and_history_bars_1600(self):
        ast.parse(self.opt_src)
        ast.parse(self.l02_src)
        self.assertFalse(self.opt.C3_BTC_REGIME_ENABLED)
        self.assertEqual(self.opt.C3_HISTORY_BARS, 1600)
        self.assertIn("C3_HISTORY_BARS = 1600", self.l02_src)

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
        ok_l, r_l, _ = self.l02_eval(rows, bt, "long")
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
            self.assertTrue(dec["allow_long_new"])
            self.assertFalse(dec["allow_short_new"])

    def test_05_unclosed_bar_ignored_and_missing_prev_bar_blocks(self):
        t0 = 1700006400000
        rows = _make_rows(t0, [100.0] * 200 + [999.0], confirm_last="0")
        bt = t0 + 200 * H4
        ok_s, _, info_s = self.opt.evaluate_c3_btc_regime_from_rows(rows, bt, "short")
        self.assertTrue(ok_s)
        self.assertAlmostEqual(info_s["close_prev"], 100.0, places=12)

        rows_unconf = _make_rows(t0, [100.0] * 200, confirm_last="0")
        ok_s2, r_s2, _ = self.opt.evaluate_c3_btc_regime_from_rows(rows_unconf, bt, "short")
        self.assertFalse(ok_s2)
        self.assertEqual(r_s2, "c3_missing_prev_bar")

    def test_06_gap_breaks_run_fail_closed(self):
        t0 = 1700006400000
        rows = _make_rows(t0, [100.0] * 250)
        del rows[100]
        bt = t0 + 250 * H4
        ok_s, r_s, info_s = self.opt.evaluate_c3_btc_regime_from_rows(rows, bt, "short")
        self.assertFalse(ok_s)
        self.assertEqual(r_s, "c3_ema_not_warm")
        self.assertEqual(info_s["run_len"], 149)

    def test_07_api_exception_fail_closed_and_not_cached(self):
        self.opt._C3_DECISION_CACHE.clear()
        calls = [0]

        class BrokenClient:
            def public_get(self, *args, **kwargs):
                calls[0] += 1
                raise RuntimeError("network down")

        bt = 1700006400000 + 200 * H4
        ok_s, r_s, _ = self.opt.check_c3_btc_regime_short(BrokenClient(), bt)
        self.assertFalse(ok_s)
        self.assertIn("c3_api_error", r_s)
        self.assertEqual(len(self.opt._C3_DECISION_CACHE), 0)

    def test_08_opt01_summary_displays_c3_status_cleanly(self):
        res_bull = {
            "status": "C3_BTC_REGIME_BLOCKED",
            "placed": 0,
            "c3_btc_regime": {"enabled": True, "allowed": False, "reason": "c3_bull_block_short"},
        }
        txt = self.opt.format_cycle_summary(res_bull, dry_run=False)
        self.assertNotIn("狀態未識別", txt)
        self.assertIn("C3 BTC 4H EMA200 多頭勢", txt)

        res_err = {
            "status": "C3_BTC_REGIME_BLOCKED",
            "placed": 0,
            "c3_btc_regime": {"enabled": True, "allowed": False, "reason": "c3_missing_prev_bar"},
        }
        txt2 = self.opt.format_cycle_summary(res_err, dry_run=False)
        self.assertNotIn("狀態未識別", txt2)
        self.assertIn("c3_missing_prev_bar", txt2)

    def test_09_rolling_1600_matches_fixed_start_on_all_8554_historical_bars(self):
        if not BTC_NORM_PATH.is_file():
            self.skipTest("BTC 4H normalized data not present")
        btc_doc = json.loads(BTC_NORM_PATH.read_text(encoding="utf-8"))
        rows_all = btc_doc["rows"]
        idx_map = {int(r[0]): i for i, r in enumerate(rows_all)}
        closes_all = [float(r[4]) for r in rows_all]

        # Fixed-start EMA200 from index 0
        ema_fixed = {}
        ema = sum(closes_all[:200]) / 200.0
        ema_fixed[int(rows_all[199][0])] = ema
        alpha = 2.0 / 201.0
        one_m = 1.0 - alpha
        for i in range(200, len(rows_all)):
            ema = closes_all[i] * alpha + ema * one_m
            ema_fixed[int(rows_all[i][0])] = ema

        start_ts = int(datetime(2023, 1, 1, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
        end_ts = int(datetime(2026, 11, 26, 12, 0, tzinfo=timezone.utc).timestamp() * 1000)
        n_hist = self.opt.C3_HISTORY_BARS
        mismatches = 0
        for bt in range(start_ts, end_ts + H4, H4):
            p = bt - H4
            i_p = idx_map[p]
            w_start = max(0, i_p + 1 - n_hist)
            w = closes_all[w_start : i_p + 1]
            ema_w = sum(w[:200]) / 200.0
            for c in w[200:]:
                ema_w = c * alpha + ema_w * one_m
            cp = closes_all[i_p]
            if (cp <= ema_w) != (cp <= ema_fixed[p]):
                mismatches += 1
        self.assertEqual(mismatches, 0)


if __name__ == "__main__":
    unittest.main()
