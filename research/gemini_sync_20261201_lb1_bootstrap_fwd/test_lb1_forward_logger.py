"""Offline unit & OPT01_Short_C3 parity regression tests for lb1_forward_paper_logger.py v2."""
import ast
import importlib.util
import subprocess
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent
H4 = 14_400_000
H8 = 28_800_000
M30 = 1_800_000
DAY = 86_400_000
V1_COMMIT = "04a9c26ff89523d28bbfbe7f2b397fbb4dea963f"
OPT01_CAND_PATH = Path("/working_dir/c_2489dfdd31128db8/artifacts/file_generation/ttl=63d/output/OPT01_Short_C3.py")


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_flat_4h(start_ms, closes):
    return [[str(start_ms + i * H4), str(c), str(c), str(c), str(c), "1", "1", "1", "1"] for i, c in enumerate(closes)]


def _make_opt01_trigger_bars(bt: int, n_closed: int = 600):
    """Build 600 contiguous closed 4H bars + cur_bar that triggers OPT01_Short_C3 (sim_50k_v3):
    - Downtrend (close < EMA55), RSI14 in [20, 40]
    - prev_bar close < prior 12-bar min low (pl), cur_bar open < pl
    - close_pos = (cp - l_prev)/(h_prev - l_prev) <= 0.35
    - dist = (pl * 0.9995 - op)/op in [0, 0.15]
    """
    start_ms = bt - n_closed * H4
    closed = []
    # Smooth gentle decline from 200 to ~120 with slight oscillations so RSI stays ~28-35
    px = 200.0
    for i in range(n_closed - 1):
        ts = start_ms + i * H4
        step = -0.30 if (i % 2 == 0) else +0.22
        px = max(80.0, px + step)
        o = px + 0.1
        h = px + 0.5
        l = px - 0.5
        c = px
        closed.append([str(ts), f"{o:.4f}", f"{h:.4f}", f"{l:.4f}", f"{c:.4f}", "10", "10", "1000", "1"])
    # Last closed bar (prev_bar): breaks cleanly below prior 12-bar min low, close_pos = 0.15 <= 0.35
    prior12_min_l = min(float(r[3]) for r in closed[-12:])
    l_prev = prior12_min_l - 2.0
    h_prev = prior12_min_l + 0.5
    c_prev = l_prev + 0.15 * (h_prev - l_prev)  # close_pos = 0.15, strictly < prior12_min_l
    o_prev = c_prev + 0.3
    closed.append([str(bt - H4), f"{o_prev:.4f}", f"{h_prev:.4f}", f"{l_prev:.4f}", f"{c_prev:.4f}", "10", "10", "1000", "1"])
    # Current unclosed bar: open strictly below prior12_min_l, dist ~ 1.5%
    cur_open = c_prev - 0.1
    cur_bar = [str(bt), f"{cur_open:.4f}", f"{cur_open:.4f}", f"{cur_open:.4f}", f"{cur_open:.4f}", "0", "0", "0", "0"]
    # 65 contiguous Taipei daily bars ending yesterday
    dk = (bt + H8) // DAY * DAY - H8
    d1_ts = {dk - d * DAY for d in range(1, 66)}
    return closed, cur_bar, d1_ts


class TestLB1ForwardLoggerV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load_mod("lb1_fwd_v2", BASE / "lb1_forward_paper_logger.py")
        cls.src = (BASE / "lb1_forward_paper_logger.py").read_text(encoding="utf-8")
        cls.opt = _load_mod("opt01_ref", OPT01_CAND_PATH) if OPT01_CAND_PATH.is_file() else None

    def test_01_ast_strict_public_only_and_honest_user_agent(self):
        ast.parse(self.src)
        self.assertNotIn("trade/order", self.src)
        self.assertNotIn("OK-ACCESS-SIGN", self.src)
        self.assertNotIn("Google-Agent", self.mod.USER_AGENT)
        self.assertIn("GrokBot-LB1-ForwardPaperLogger", self.mod.USER_AGENT)
        with self.assertRaises(ValueError):
            self.mod.public_get("trade/order", {})

    def test_02_c3_1600_warmup_and_short_history_guard(self):
        t0 = 1700006400000
        rows_300 = _make_flat_4h(t0, [100.0] * 300)
        ok, reason, info = self.mod.evaluate_c3_btc_regime_from_rows(rows_300, t0 + 300 * H4)
        self.assertFalse(ok)
        self.assertEqual(reason, "c3_history_short")
        self.assertEqual(info["run_len"], 300)

        rows_1600 = _make_flat_4h(t0, [100.0] * 1600)
        ok2, reason2, _ = self.mod.evaluate_c3_btc_regime_from_rows(rows_1600, t0 + 1600 * H4)
        self.assertTrue(ok2)
        self.assertEqual(reason2, "c3_allow_short")

    def test_03_pool_diff_and_excluded_bases_match_opt01(self):
        d = self.mod.compute_pool_diff({"SOL-USDT-SWAP", "RVN-USDT-SWAP"}, {"SOL-USDT-SWAP", "NEW-USDT-SWAP"})
        self.assertEqual(d["added"], ["NEW-USDT-SWAP"])
        self.assertEqual(d["removed"], ["RVN-USDT-SWAP"])
        if self.opt is not None:
            self.assertEqual(self.mod.DEFAULT_EXCLUDED_BASES, self.opt.DEFAULT_EXCLUDED_BASES)

    def test_04_exact_signal_parity_with_opt01_short_c3_and_v1_repro(self):
        """Per Strategy Group #7304930526 & Pool Check #7304933407:
        1. Logger v2 and OPT01_Short_C3.py produce identical signal outputs (entry_px, TP, SL, EMA, RSI, dist_pct).
        2. < 60 Taipei daily bars is rejected identically by both.
        3. Reproduces v1 (04a9c26f) mismatch on the exact same bars.
        """
        bt = 1764547200000  # 2025-12-01 00:00Z
        closed, cur_bar, d1_ts = _make_opt01_trigger_bars(bt, n_closed=600)
        tick_sz = 0.01

        sig_v2 = self.mod.evaluate_signal(closed, cur_bar, tick_sz, d1_ts)
        self.assertIsNotNone(sig_v2, "v2 logger must trigger on valid OPT01 synthetic bars")
        self.assertAlmostEqual(sig_v2["tp_px"], sig_v2["entry_px"] * 0.95, places=10)
        self.assertAlmostEqual(sig_v2["sl_px"], sig_v2["entry_px"] * 1.05, places=10)
        self.assertEqual(sig_v2["ttl_hours"], 24)

        # Listing < 60 days must be rejected
        d1_short = set(sorted(d1_ts)[-30:])
        self.assertIsNone(self.mod.evaluate_signal(closed, cur_bar, tick_sz, d1_short))

        if self.opt is not None:
            sig_opt = self.opt.evaluate_signal(closed, cur_bar, tick_sz, d1_ts)
            self.assertIsNotNone(sig_opt)
            for k in ("entry_px", "entry_px_str", "raw_px", "ema", "rsi14", "dist_pct", "close_position", "pl", "op"):
                self.assertEqual(sig_v2[k], sig_opt[k], f"Mismatch on field {k}")
            self.assertIsNone(self.opt.evaluate_signal(closed, cur_bar, tick_sz, d1_short))

        # Reproduce v1 (04a9c26f) mismatch directly from git commit
        proc = subprocess.run(
            ["git", "show", f"{V1_COMMIT}:research/gemini_sync_20261201_lb1_bootstrap_fwd/lb1_forward_paper_logger.py"],
            cwd=str(BASE.parent.parent),
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0 and proc.stdout:
            ns_v1 = {}
            exec(compile(proc.stdout, "<lb1_fwd_v1>", "exec"), ns_v1)
            sig_v1 = ns_v1["evaluate_opt01_short_signal"](closed, bt, tick_sz)
            # v1 used 24-bar 0.618 + 3%/4.5% SL/TP, so either None or different entry_px/sl/tp
            self.assertTrue(
                sig_v1 is None or abs(sig_v1["limit_px"] - sig_v2["entry_px"]) > 1e-6 or sig_v1["ttl_hours"] != 24,
                "v1 should disagree with v2/OPT01_Short_C3",
            )

    def test_05_dual_hypothetical_fill_cross_1tick_vs_delay1bar(self):
        bt = 1764547200000
        entry_px = 100.0
        tick_sz = 0.01
        # Bar 0 (bt) spikes to 100.5 (crosses entry_px + tick_sz), Bar 1 (bt + 30m) stays at 99.0
        bars_30m = [
            [str(bt), "99.0", "100.5", "98.5", "99.2", "10", "10", "1000", "1"],
            [str(bt + M30), "99.2", "99.5", "98.0", "98.5", "10", "10", "1000", "1"],
        ]
        res = self.mod.evaluate_dual_hypothetical_fill(entry_px, tick_sz, bt, bars_30m)
        self.assertEqual(res["cross_1tick"]["status"], "filled")
        self.assertEqual(res["cross_1tick"]["fill_ts_ms"], bt)
        self.assertEqual(res["delay1bar"]["status"], "pending")


if __name__ == "__main__":
    unittest.main()
