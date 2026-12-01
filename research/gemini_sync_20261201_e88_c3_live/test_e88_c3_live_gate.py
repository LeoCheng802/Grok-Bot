"""Offline unit, regression, and full-history parity tests for e88 C3 live candidate scripts v3.

Verifies:
  1. AST & default-OFF parity, C3_HISTORY_BARS == C3_MIN_WARMUP_BARS == 1600
  2. 199-bar warmup block (c3_ema_not_warm)
  3. [Updated in v3 per #7298292698] 200-bar short warmup now returns non-final c3_history_short (not final)
  4. 1600-bar exact equal boundary & 1601-bar EMA recursion parity with frozen c3_btc_regime_fixed_start.py
  5. Unclosed bar (confirm='0') exclusion & missing prev_bar block (with 1600 closed bars)
  6. Contiguous run gap (<200) fail-closed (c3_ema_not_warm)
  7. API exception fail-closed & not cached
  8. OPT01_Short_C3 format_cycle_summary human-readable title for C3_BTC_REGIME_BLOCKED
  9. Full 8,554 4H decision points (2023-01-01..2026-11-26 12:00 UTC) 100% decision parity
     (0 differences) between C3_HISTORY_BARS=1600 rolling window and fixed-start C3 reference
 10. [New in v3 per #7298292698] Regression: (a) 300 closed bars and (b) 1600 bars with 1 mid-bar gap
     must return non-final c3_history_short with actual run_len and must NOT write _C3_DECISION_CACHE;
     also verifies commit 16d7dc5d (v2) reproduced the bug by returning final decisions on (a) and (b)
 11. [New in v3 per #7298293826] Retry whitelist & cap: only c3_missing_prev_bar, c3_history_short,
     and c3_api_error:* are retryable; permanent data errors are non-retryable; C3_MAX_RETRIES_PER_BAR == 5
"""
import ast
import importlib.util
import json
import math
import subprocess
import unittest
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
H4 = 14_400_000
C3_DIR = Path("/working_dir/c_2489dfdd31128db8/work/c3_bundle/research/c3_btc_regime")
C3_REF_PATH = C3_DIR / "c3_v2" / "c3_btc_regime_fixed_start.py"
BTC_NORM_PATH = C3_DIR / "btc_4h_okx" / "btc_usdt_swap_4h_okx_normalized.json"
V2_COMMIT = "16d7dc5df3cc6d983c9d02f46e7142bcf466909a"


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


def _extract_l02_funcs(src: str):
    tree = ast.parse(src)
    ns = {
        "H4": H4,
        "C3_EMA_PERIOD": 200,
        "C3_HISTORY_BARS": 1600,
        "C3_MIN_WARMUP_BARS": 1600,
        "C3_FINAL_REASONS": ("c3_allow_long", "c3_bear_block_long", "c3_allow_short", "c3_bull_block_short"),
        "C3_RETRYABLE_REASONS": ("c3_missing_prev_bar", "c3_history_short"),
        "C3_MAX_RETRIES_PER_BAR": 5,
        "_C3_DECISION_CACHE": {},
        "math": math,
    }
    wanted = {
        "evaluate_c3_btc_regime_from_rows",
        "is_c3_retryable_reason",
        "check_c3_btc_regime_long",
    }
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            mod_ast = ast.Module(body=[node], type_ignores=[])
            exec(compile(mod_ast, f"<Long02_C3:{node.name}>", "exec"), ns)
    return ns


class TestE88C3LiveGateV3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.opt = _load_mod("opt01_short_c3", BASE / "OPT01_Short_C3.py")
        cls.opt_src = (BASE / "OPT01_Short_C3.py").read_text(encoding="utf-8")
        cls.l02_src = (BASE / "Long02_C3.py").read_text(encoding="utf-8")
        cls.c3_ref = _load_mod("c3_ref", C3_REF_PATH) if C3_REF_PATH.is_file() else None
        cls.l02_ns = _extract_l02_funcs(cls.l02_src)
        cls.l02_eval = staticmethod(cls.l02_ns["evaluate_c3_btc_regime_from_rows"])
        cls.l02_retryable = staticmethod(cls.l02_ns["is_c3_retryable_reason"])

    def test_01_ast_valid_default_off_and_warmup_constants_1600(self):
        ast.parse(self.opt_src)
        ast.parse(self.l02_src)
        self.assertFalse(self.opt.C3_BTC_REGIME_ENABLED)
        self.assertEqual(self.opt.C3_HISTORY_BARS, 1600)
        self.assertEqual(self.opt.C3_MIN_WARMUP_BARS, 1600)
        self.assertIn("C3_HISTORY_BARS = 1600", self.l02_src)
        self.assertIn("C3_MIN_WARMUP_BARS = C3_HISTORY_BARS", self.l02_src)
        self.assertIn("C3_MAX_RETRIES_PER_BAR = 5", self.l02_src)

    def test_02_199_bars_not_warm_blocks_both(self):
        t0 = 1700006400000
        rows = _make_rows(t0, [100.0] * 199)
        bt = t0 + 199 * H4
        ok_s, r_s, info_s = self.opt.evaluate_c3_btc_regime_from_rows(rows, bt, "short")
        ok_l, r_l, info_l = self.l02_eval(rows, bt, "long")
        self.assertFalse(ok_s)
        self.assertFalse(ok_l)
        self.assertEqual(r_s, "c3_ema_not_warm")
        self.assertEqual(r_l, "c3_ema_not_warm")
        self.assertEqual(info_s["run_len"], 199)
        self.assertEqual(info_l["run_len"], 199)

    def test_03_200_bars_short_warmup_rejected_as_non_final_history_short(self):
        """Updated in v3 per Strategy Group #7298292698:
        200 bars is insufficient warmup (<1600); must return non-final c3_history_short, NOT final decision.
        """
        t0 = 1700006400000
        rows = _make_rows(t0, [100.0] * 200)
        bt = t0 + 200 * H4
        ok_s, r_s, info_s = self.opt.evaluate_c3_btc_regime_from_rows(rows, bt, "short")
        ok_l, r_l, info_l = self.l02_eval(rows, bt, "long")
        self.assertFalse(ok_s)
        self.assertEqual(r_s, "c3_history_short")
        self.assertNotIn(r_s, self.opt.C3_FINAL_REASONS)
        self.assertEqual(info_s["run_len"], 200)
        self.assertEqual(info_s["required_warmup_bars"], 1600)
        self.assertFalse(ok_l)
        self.assertEqual(r_l, "c3_history_short")
        self.assertEqual(info_l["run_len"], 200)
        self.assertEqual(info_l["required_warmup_bars"], 1600)

    def test_04_1600_equal_boundary_and_1601_ema_recursion_parity(self):
        t0 = 1700006400000
        # Exact equal boundary with full 1600-bar warmup
        rows_eq = _make_rows(t0, [100.0] * 1600)
        bt_eq = t0 + 1600 * H4
        ok_s_eq, r_s_eq, info_s_eq = self.opt.evaluate_c3_btc_regime_from_rows(rows_eq, bt_eq, "short")
        ok_l_eq, r_l_eq, _ = self.l02_eval(rows_eq, bt_eq, "long")
        self.assertTrue(ok_s_eq)
        self.assertEqual(r_s_eq, "c3_allow_short")
        self.assertAlmostEqual(info_s_eq["ema200"], 100.0, places=12)
        self.assertFalse(ok_l_eq)
        self.assertEqual(r_l_eq, "c3_bear_block_long")

        # 1601-bar bull breakout & exact parity with frozen reference
        closes_bull = [100.0] * 1600 + [110.0]
        rows_bull = _make_rows(t0, closes_bull)
        bt = t0 + 1601 * H4
        exp_ema_bull = 110.0 * (2.0 / 201.0) + 100.0 * (199.0 / 201.0)
        ok_s, r_s, info_s = self.opt.evaluate_c3_btc_regime_from_rows(rows_bull, bt, "short")
        ok_l, r_l, info_l = self.l02_eval(rows_bull, bt, "long")
        self.assertFalse(ok_s)
        self.assertEqual(r_s, "c3_bull_block_short")
        self.assertTrue(ok_l)
        self.assertEqual(r_l, "c3_allow_long")
        self.assertAlmostEqual(info_s["ema200"], exp_ema_bull, places=12)
        self.assertAlmostEqual(info_l["ema200"], exp_ema_bull, places=12)

        if self.c3_ref is not None:
            bars_ref = [(t0 + i * H4, c) for i, c in enumerate(closes_bull)]
            runs_ref = [(t0, t0 + 1600 * H4)]
            dec = self.c3_ref.regime_at(bt, bars_ref, runs_ref)
            self.assertAlmostEqual(info_s["ema200"], dec["ema200"], places=12)
            self.assertTrue(dec["allow_long_new"])
            self.assertFalse(dec["allow_short_new"])

    def test_05_unclosed_bar_ignored_and_missing_prev_bar_blocks(self):
        t0 = 1700006400000
        rows = _make_rows(t0, [100.0] * 1600 + [999.0], confirm_last="0")
        bt = t0 + 1600 * H4
        ok_s, r_s, info_s = self.opt.evaluate_c3_btc_regime_from_rows(rows, bt, "short")
        self.assertTrue(ok_s)
        self.assertEqual(r_s, "c3_allow_short")
        self.assertAlmostEqual(info_s["close_prev"], 100.0, places=12)

        rows_unconf = _make_rows(t0, [100.0] * 1600, confirm_last="0")
        ok_s2, r_s2, _ = self.opt.evaluate_c3_btc_regime_from_rows(rows_unconf, bt, "short")
        self.assertFalse(ok_s2)
        self.assertEqual(r_s2, "c3_missing_prev_bar")

    def test_06_gap_breaks_run_below_200_fail_closed(self):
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

        class BrokenClient:
            def public_get(self, *args, **kwargs):
                raise RuntimeError("network down")

        bt = 1700006400000 + 1600 * H4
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

        res_short_hist = {
            "status": "C3_BTC_REGIME_BLOCKED",
            "placed": 0,
            "c3_btc_regime": {"enabled": True, "allowed": False, "reason": "c3_history_short"},
        }
        txt2 = self.opt.format_cycle_summary(res_short_hist, dry_run=False)
        self.assertNotIn("狀態未識別", txt2)
        self.assertIn("c3_history_short", txt2)

    def test_09_rolling_1600_matches_fixed_start_on_all_8554_historical_bars(self):
        if not BTC_NORM_PATH.is_file():
            self.skipTest("BTC 4H normalized data not present")
        btc_doc = json.loads(BTC_NORM_PATH.read_text(encoding="utf-8"))
        rows_all = btc_doc["rows"]
        idx_map = {int(r[0]): i for i, r in enumerate(rows_all)}
        closes_all = [float(r[4]) for r in rows_all]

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

    def test_10_short_history_300_and_mid_gap_1600_regression_and_v2_repro(self):
        """Regression per Strategy Group #7298292698:
        (a) 300 closed bars -> non-final c3_history_short, NOT cached.
        (b) 1600 bars with 1 mid-bar removed -> non-final c3_history_short, NOT cached.
        (c) Verify v2 (commit 16d7dc5d) returned final decisions on both (a) and (b).
        """
        t0 = 1700006400000
        # Case (a): only 300 closed bars
        rows_300 = _make_rows(t0, [100.0] * 300)
        bt_300 = t0 + 300 * H4
        # Case (b): 1600 bars with 1 bar removed in the middle (index 500 -> trailing run_len = 1099)
        rows_gap = _make_rows(t0, [100.0] * 1600)
        del rows_gap[500]
        bt_gap = t0 + 1600 * H4

        # Check OPT01_Short_C3 v3 (both evaluate and check_c3 cache guard)
        orig_opt_fetch = self.opt.fetch_4h_history
        try:
            for rows_case, bt_case, expected_run in [(rows_300, bt_300, 300), (rows_gap, bt_gap, 1099)]:
                self.opt._C3_DECISION_CACHE.clear()
                self.opt.fetch_4h_history = lambda client, inst, n_closed=1600, _r=rows_case: _r
                ok_s, r_s, info_s = self.opt.check_c3_btc_regime_short(object(), bt_case)
                self.assertFalse(ok_s)
                self.assertEqual(r_s, "c3_history_short")
                self.assertNotIn(r_s, self.opt.C3_FINAL_REASONS)
                self.assertEqual(info_s["run_len"], expected_run)
                self.assertEqual(len(self.opt._C3_DECISION_CACHE), 0)
        finally:
            self.opt.fetch_4h_history = orig_opt_fetch

        # Check Long02_C3 v3 (both evaluate and check_c3 cache guard)
        for rows_case, bt_case, expected_run in [(rows_300, bt_300, 300), (rows_gap, bt_gap, 1099)]:
            self.l02_ns["_C3_DECISION_CACHE"].clear()
            self.l02_ns["fetch_c3_btc_4h_history"] = lambda api, n_closed=1600, _r=rows_case: _r
            ok_l, r_l, info_l = self.l02_ns["check_c3_btc_regime_long"](object(), bt_case)
            self.assertFalse(ok_l)
            self.assertEqual(r_l, "c3_history_short")
            self.assertNotIn(r_l, self.l02_ns["C3_FINAL_REASONS"])
            self.assertEqual(info_l["run_len"], expected_run)
            self.assertEqual(len(self.l02_ns["_C3_DECISION_CACHE"]), 0)

        # Case (c): Reproduce v2 bug directly from git commit 16d7dc5d if inside git repo
        proc = subprocess.run(
            ["git", "show", f"{V2_COMMIT}:research/gemini_sync_20261201_e88_c3_live/Long02_C3.py"],
            cwd=str(BASE.parent.parent),
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0 and proc.stdout:
            v2_ns = _extract_l02_funcs(proc.stdout)
            v2_eval = v2_ns["evaluate_c3_btc_regime_from_rows"]
            _, v2_r_300, _ = v2_eval(rows_300, bt_300, "short")
            _, v2_r_gap, _ = v2_eval(rows_gap, bt_gap, "short")
            # Confirm v2 erroneously returned final decision c3_allow_short on both (a) and (b)
            self.assertEqual(v2_r_300, "c3_allow_short")
            self.assertEqual(v2_r_gap, "c3_allow_short")

    def test_11_retry_whitelist_and_cap_per_risk_review(self):
        """Per Risk Management #7298293826:
        Only transient reasons retry; permanent data errors do not retry; max retries == 5.
        """
        for r in ("c3_missing_prev_bar", "c3_history_short", "c3_api_error:TimeoutError", "c3_api_error:RuntimeError"):
            self.assertTrue(self.opt.is_c3_retryable_reason(r), f"OPT01 should retry {r}")
            self.assertTrue(self.l02_retryable(r), f"Long02 should retry {r}")
        for r in (
            "c3_ema_not_warm",
            "c3_duplicate_conflict",
            "c3_invalid_bar",
            "c3_parse_error",
            "c3_empty_rows",
            "c3_invalid_side",
            "c3_allow_long",
            "c3_bear_block_long",
            "c3_allow_short",
            "c3_bull_block_short",
        ):
            self.assertFalse(self.opt.is_c3_retryable_reason(r), f"OPT01 must NOT retry {r}")
            self.assertFalse(self.l02_retryable(r), f"Long02 must NOT retry {r}")


    def test_12_long02_c3_la1_ast_and_tp5_guard_present(self):
        """Verifies Long02_C3_LA1.py (L-A1 control arm) locks TP_PCT=0.05 and logs effective TP/SL at startup."""
        la1_src = (BASE / "Long02_C3_LA1.py").read_text(encoding="utf-8")
        ast.parse(la1_src)
        self.assertIn("EXPECTED_TP_PCT = D('0.05')", la1_src)
        self.assertIn("if TP_PCT != EXPECTED_TP_PCT:", la1_src)
        self.assertIn("止盈止損設定｜TP_PCT=", la1_src)
        self.assertIn("SL_PCT = _num('SL_PCT', '0.04')", la1_src)
        self.assertIn("C3_MIN_WARMUP_BARS = C3_HISTORY_BARS", la1_src)
        self.assertIn("C3_MAX_RETRIES_PER_BAR = 5", la1_src)

    def test_13_long02_c3_la1_rejects_mismatched_tp_env_override(self):
        """Regression per Strategy Group #7299580593:
        Setting TP_PCT=0.025 in environment must cause Long02_C3_LA1.py to reject startup (SystemExit).
        Uses a temporary stub long02_risk module on PYTHONPATH so the script loads offline.
        """
        import os, sys, tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            (Path(tmpdir) / "long02_risk.py").write_text("SR_VERSION = 'stub'\nstrategy_for_prefix = lambda p: 'long02'\nclass RiskLedger:\n    pass\n", encoding="utf-8")
            base_env = dict(os.environ)
            base_env["PYTHONPATH"] = tmpdir + (os.pathsep + base_env["PYTHONPATH"] if base_env.get("PYTHONPATH") else "")

            env_bad = dict(base_env)
            env_bad["TP_PCT"] = "0.025"
            proc_bad = subprocess.run(
                [sys.executable, str(BASE / "Long02_C3_LA1.py"), "--help"],
                env=env_bad,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc_bad.returncode, 0)
            self.assertIn("Long02_C3_LA1 僅允許 TP_PCT=0.05", proc_bad.stderr + proc_bad.stdout)

            env_ok = dict(base_env)
            env_ok["TP_PCT"] = "0.05"
            proc_ok = subprocess.run(
                [sys.executable, str(BASE / "Long02_C3_LA1.py"), "--help"],
                env=env_ok,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc_ok.returncode, 0)


if __name__ == "__main__":
    unittest.main()
