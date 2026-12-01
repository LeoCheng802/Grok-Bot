"""Offline unit, strict OPT01 parity, atomic settlement dedup, daily-halt cancel,
and fail-closed 30m gap regression tests for lb1_forward_paper_logger.py v4.
"""
import ast
import hashlib
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent
H1 = 3_600_000
H4 = 14_400_000
H8 = 28_800_000
M30 = 1_800_000
DAY = 86_400_000

V1_COMMIT = "04a9c26ff89523d28bbfbe7f2b397fbb4dea963f"
V3_COMMIT = "f89df2984eb4517a4692a79eebed8e547d6a391e"
OPT01_REF_COMMIT = "6bbd19941b4f86a91e3c1a7c0a70aa7fa4ae6682"
OPT01_REF_SHA256 = "65b2bb4cd2fb35a83ab2854f66c5f0743586296541fcc5f87763ef755a081d76"


def _load_mod_from_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_opt01_ref_strict():
    env_p = os.getenv("OPT01_REF_PATH")
    raw_bytes = None
    if env_p and Path(env_p).is_file():
        raw_bytes = Path(env_p).read_bytes()
    else:
        proc = subprocess.run(
            ["git", "show", f"{OPT01_REF_COMMIT}:research/gemini_sync_20261201_e88_c3_live/OPT01_Short_C3.py"],
            cwd=str(BASE.parent.parent),
            capture_output=True,
        )
        if proc.returncode == 0 and proc.stdout:
            raw_bytes = proc.stdout
    if raw_bytes is None:
        raise AssertionError(
            f"OPT01_Short_C3.py reference not found (set OPT01_REF_PATH or fetch commit {OPT01_REF_COMMIT})."
        )
    got_sha = hashlib.sha256(raw_bytes).hexdigest()
    if got_sha != OPT01_REF_SHA256:
        raise AssertionError(f"OPT01_Short_C3.py SHA-256 mismatch: got {got_sha}, expected {OPT01_REF_SHA256}")
    tmp = tempfile.NamedTemporaryFile(suffix="_opt01_ref.py", delete=False)
    tmp.write(raw_bytes)
    tmp.close()
    try:
        return _load_mod_from_path("opt01_ref_strict", Path(tmp.name))
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def _make_flat_4h(start_ms, closes):
    return [[str(start_ms + i * H4), str(c), str(c), str(c), str(c), "1", "1", "1", "1"] for i, c in enumerate(closes)]


def _make_opt01_trigger_bars(bt: int, n_closed: int = 600):
    start_ms = bt - n_closed * H4
    closed = []
    px = 200.0
    for i in range(n_closed - 1):
        ts = start_ms + i * H4
        step = -0.30 if (i % 2 == 0) else +0.22
        px = max(80.0, px + step)
        closed.append([str(ts), f"{px+0.1:.4f}", f"{px+0.5:.4f}", f"{px-0.5:.4f}", f"{px:.4f}", "10", "10", "1000", "1"])
    prior12_min_l = min(float(r[3]) for r in closed[-12:])
    l_prev = prior12_min_l - 2.0
    h_prev = prior12_min_l + 0.5
    c_prev = l_prev + 0.15 * (h_prev - l_prev)
    o_prev = c_prev + 0.3
    closed.append([str(bt - H4), f"{o_prev:.4f}", f"{h_prev:.4f}", f"{l_prev:.4f}", f"{c_prev:.4f}", "10", "10", "1000", "1"])
    cur_open = c_prev - 0.1
    cur_bar = [str(bt), f"{cur_open:.4f}", f"{cur_open:.4f}", f"{cur_open:.4f}", f"{cur_open:.4f}", "0", "0", "0", "0"]
    dk = (bt + H8) // DAY * DAY - H8
    d1_ts = {dk - d * DAY for d in range(1, 66)}
    return closed, cur_bar, d1_ts


class TestLB1ForwardLoggerV4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load_mod_from_path("lb1_fwd_v4", BASE / "lb1_forward_paper_logger.py")
        cls.src = (BASE / "lb1_forward_paper_logger.py").read_text(encoding="utf-8")
        cls.opt = _load_opt01_ref_strict()

    def test_01_ast_strict_public_only_and_honest_user_agent(self):
        ast.parse(self.src)
        self.assertNotIn("trade/order", self.src)
        self.assertNotIn("OK-ACCESS-SIGN", self.src)
        self.assertNotIn("Google-Agent", self.mod.USER_AGENT)
        self.assertIn("GrokBot-LB1-ForwardPaperLogger/4.0", self.mod.USER_AGENT)
        with self.assertRaises(ValueError):
            self.mod.public_get("trade/order", {})

    def test_02_c3_1600_warmup_and_short_history_guard(self):
        t0 = 1700006400000
        ok, reason, info = self.mod.evaluate_c3_btc_regime_from_rows(_make_flat_4h(t0, [100.0] * 300), t0 + 300 * H4)
        self.assertFalse(ok)
        self.assertEqual(reason, "c3_history_short")
        self.assertEqual(info["run_len"], 300)

        ok2, reason2, _ = self.mod.evaluate_c3_btc_regime_from_rows(_make_flat_4h(t0, [100.0] * 1600), t0 + 1600 * H4)
        self.assertTrue(ok2)
        self.assertEqual(reason2, "c3_allow_short")

    def test_03_strict_opt01_excluded_bases_and_pool_diff(self):
        self.assertEqual(self.mod.DEFAULT_EXCLUDED_BASES, self.opt.DEFAULT_EXCLUDED_BASES)
        d = self.mod.compute_pool_diff({"SOL-USDT-SWAP", "RVN-USDT-SWAP"}, {"SOL-USDT-SWAP", "NEW-USDT-SWAP"})
        self.assertEqual(d["added"], ["NEW-USDT-SWAP"])
        self.assertEqual(d["removed"], ["RVN-USDT-SWAP"])

    def test_04_strict_opt01_signal_parity_tick_aligned_tp_sl_and_v1_repro(self):
        bt = 1764547200000
        closed, cur_bar, d1_ts = _make_opt01_trigger_bars(bt, n_closed=600)
        tick_sz = 0.01
        sig_v4 = self.mod.evaluate_signal(closed, cur_bar, tick_sz, d1_ts)
        sig_opt = self.opt.evaluate_signal(closed, cur_bar, tick_sz, d1_ts)
        self.assertIsNotNone(sig_v4)
        self.assertIsNotNone(sig_opt)
        for k in ("entry_px", "entry_px_str", "raw_px", "ema", "rsi14", "dist_pct", "close_position", "pl", "op"):
            self.assertEqual(sig_v4[k], sig_opt[k])
        self.assertEqual(sig_v4["tp_px_str"], self.opt.align_tick_str(sig_v4["entry_px"] * 0.95, tick_sz))
        self.assertEqual(sig_v4["sl_px_str"], self.opt.align_tick_str(sig_v4["entry_px"] * 1.05, tick_sz))

        d1_short = set(sorted(d1_ts)[-30:])
        self.assertIsNone(self.mod.evaluate_signal(closed, cur_bar, tick_sz, d1_short))
        self.assertIsNone(self.opt.evaluate_signal(closed, cur_bar, tick_sz, d1_short))

    def test_05_dual_ledger_end_to_end_fill_tp_and_24h_expiry(self):
        bt = 1764547200000
        closed, cur_bar, d1_ts = _make_opt01_trigger_bars(bt, n_closed=600)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            s1 = self.mod.run_one_cycle(
                out_dir, {"SOL-USDT-SWAP"}, bt,
                c3_check_fn=lambda b: (True, "c3_allow_short", {"close_prev": 80000.0, "ema200": 85000.0}),
                universe_fn=lambda excl: [{"instId": "SOL-USDT-SWAP", "tickSz": 0.01, "maxLever": 10.0, "listTimeMs": 1600000000000}],
                fetch_4h_fn=lambda inst, n: closed + [cur_bar],
                fetch_d1_fn=lambda inst: d1_ts,
                fetch_30m_fn=lambda inst: [],
            )
            self.assertEqual(s1["signals_logged"], 1)
            sig_rec = json.loads((out_dir / "lb1_forward_signals.jsonl").read_text(encoding="utf-8").splitlines()[0])
            ep, tp = sig_rec["entry_px"], sig_rec["tp_px"]

            bars_30m = [
                [str(bt), f"{ep-0.5:.4f}", f"{ep+0.2:.4f}", f"{ep-0.8:.4f}", f"{ep-0.4:.4f}", "10", "10", "1000", "1"],
                [str(bt + M30), f"{ep-0.4:.4f}", f"{ep-0.3:.4f}", f"{tp-0.5:.4f}", f"{tp:.4f}", "10", "10", "1000", "1"],
            ]
            s2 = self.mod.run_one_cycle(
                out_dir, {"SOL-USDT-SWAP"}, bt + H4,
                c3_check_fn=lambda b: (False, "c3_bull_block_short", {}),
                universe_fn=lambda excl: [{"instId": "SOL-USDT-SWAP", "tickSz": 0.01, "maxLever": 10.0, "listTimeMs": 1600000000000}],
                fetch_30m_fn=lambda inst: bars_30m,
            )
            self.assertEqual(s2["settle"]["fills"], 1)
            s3 = self.mod.run_one_cycle(
                out_dir, {"SOL-USDT-SWAP"}, bt + 24 * H1,
                c3_check_fn=lambda b: (False, "c3_bull_block_short", {}),
                universe_fn=lambda excl: [{"instId": "SOL-USDT-SWAP", "tickSz": 0.01, "maxLever": 10.0, "listTimeMs": 1600000000000}],
                fetch_30m_fn=lambda inst: bars_30m,
            )
            self.assertEqual(s3["settle"]["closes"], 1)
            self.assertEqual(s3["settle"]["expired"], 1)
            trades = [json.loads(ln) for ln in (out_dir / "lb1_forward_trades.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(trades), 1)
            self.assertEqual(trades[0]["reason"], "tp")
            self.assertTrue(trades[0]["pnl_excludes_funding"])

    def test_06_portfolio_gate_enforces_same_inst_12_slots_and_daily_loss_600(self):
        bt = 1764547200000
        ms = {"pending": {"SOL-USDT-SWAP": {}}, "open": {}, "taipei_day_pnl": {}, "stale_gap_halted": False}
        self.assertEqual(self.mod.check_portfolio_gate(ms, "SOL-USDT-SWAP", bt), (False, "same_inst_active"))
        ms_full = {"pending": {f"C{i}-USDT-SWAP": {} for i in range(12)}, "open": {}, "taipei_day_pnl": {}, "stale_gap_halted": False}
        self.assertEqual(self.mod.check_portfolio_gate(ms_full, "NEW-USDT-SWAP", bt), (False, "max_slots_12"))
        tday = self.mod.taipei_day_str(bt)
        ms_dl = {"pending": {}, "open": {}, "taipei_day_pnl": {tday: -600.0}, "stale_gap_halted": False}
        self.assertEqual(self.mod.check_portfolio_gate(ms_dl, "NEW-USDT-SWAP", bt), (False, "taipei_daily_loss_600"))

    def test_07_fetch_errors_are_logged_not_swallowed(self):
        bt = 1764547200000
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            s = self.mod.run_one_cycle(
                out_dir, set(), bt,
                c3_check_fn=lambda b: (True, "c3_allow_short", {}),
                universe_fn=lambda excl: [{"instId": "SOL-USDT-SWAP", "tickSz": 0.01, "maxLever": 10.0, "listTimeMs": None}],
                fetch_4h_fn=lambda inst, n: (_ for _ in ()).throw(RuntimeError("simulated timeout")),
            )
            self.assertEqual(s["fetch_error_count"], 1)
            errs = [json.loads(ln) for ln in (out_dir / "lb1_forward_errors.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(errs), 1)

    def test_08_stablecoin_guard_and_exclude_file(self):
        univ = [
            {"instId": "SOL-USDT-SWAP", "tickSz": 0.01},
            {"instId": "MYUSD-USDT-SWAP", "tickSz": 0.001},
            {"instId": "WILDUSD-USDT-SWAP", "tickSz": 0.001},
        ]
        def fake_1dutc(inst, lim):
            if inst == "MYUSD-USDT-SWAP":
                return [["0", "1.0", "1.01", "0.99", "1.0", "1", "1", "1", "1"]]
            return [["0", "1.0", "1.20", "0.90", "1.1", "1", "1", "1", "1"]]
        kept, iso = self.mod.stablecoin_guard(univ, set(self.mod.DEFAULT_EXCLUDED_BASES), fetch_1dutc_fn=fake_1dutc)
        self.assertEqual([u["instId"] for u in kept], ["SOL-USDT-SWAP", "WILDUSD-USDT-SWAP"])
        self.assertEqual([u["instId"] for u in iso], ["MYUSD-USDT-SWAP"])
        with tempfile.TemporaryDirectory() as tmp:
            ef = Path(tmp) / "excl.txt"
            ef.write_text("# comment\nDOGE\npepe # inline\n", encoding="utf-8")
            self.assertEqual(self.mod.load_exclude_file(ef), {"DOGE", "PEPE"})

    def test_09_mid_cycle_universe_error_no_duplicate_trades_and_v3_repro(self):
        """Per Strategy Group #7312733046:
        Both ledgers hold 1 open position hitting TP on next 30m bar, while universe_fn raises API error.
        Running 2 consecutive cycles must record EXACTLY 2 trades (not 4).
        Also reproduces v3 (f89df298) writing 4 duplicate trades on the exact same scenario.
        """
        bt = 1764547200000
        pos_seed = {
            "inst_id": "SOL-USDT-SWAP",
            "in_ex_usdc_286": True,
            "bar_ms": bt - H4,
            "fill_ts_ms": bt - H4,
            "entry_px": 100.0,
            "tp_px": 95.0,
            "sl_px": 105.0,
            "tick_sz": 0.01,
            "est_notional_u": 2926.83,
        }
        bars_30m = [
            [str(bt - H4 + M30), "99.0", "99.5", "94.0", "95.0", "10", "10", "1000", "1"],
        ]

        # Test v4: must persist ledger right after settle & deduplicate -> exactly 2 trades across 2 cycles
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            init_ledger = self.mod.empty_ledger()
            init_ledger["cross_1tick"]["open"]["SOL-USDT-SWAP"] = dict(pos_seed)
            init_ledger["delay1bar"]["open"]["SOL-USDT-SWAP"] = dict(pos_seed)
            self.mod.atomic_write_json(out_dir / "lb1_forward_ledger_state.json", init_ledger)

            for step in range(2):
                res = self.mod.run_one_cycle(
                    out_dir, {"SOL-USDT-SWAP"}, bt + step * H4,
                    c3_check_fn=lambda b: (True, "c3_allow_short", {}),
                    universe_fn=lambda excl: (_ for _ in ()).throw(RuntimeError("OKX 500 universe error")),
                    fetch_30m_fn=lambda inst: bars_30m,
                )
                self.assertFalse(res["pool_fetch_ok"])

            trades = [json.loads(ln) for ln in (out_dir / "lb1_forward_trades.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(trades), 2)
            self.assertEqual(len({t["trade_key"] for t in trades}), 2)

        # Reproduce v3 bug from git commit f89df298: crashes mid-cycle -> 4 duplicate trades across 2 cycles
        proc = subprocess.run(
            ["git", "show", f"{V3_COMMIT}:research/gemini_sync_20261201_lb1_bootstrap_fwd/lb1_forward_paper_logger.py"],
            cwd=str(BASE.parent.parent),
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0 and proc.stdout:
            tmp_v3 = tempfile.NamedTemporaryFile(suffix="_v3.py", delete=False)
            tmp_v3.write(proc.stdout.encode("utf-8"))
            tmp_v3.close()
            try:
                v3_mod = _load_mod_from_path("lb1_fwd_v3_repro", Path(tmp_v3.name))
                with tempfile.TemporaryDirectory() as tmp3:
                    od3 = Path(tmp3)
                    l3 = v3_mod.empty_ledger()
                    l3["cross_1tick"]["open"]["SOL-USDT-SWAP"] = dict(pos_seed)
                    l3["delay1bar"]["open"]["SOL-USDT-SWAP"] = dict(pos_seed)
                    (od3 / "lb1_forward_ledger_state.json").write_text(json.dumps(l3), encoding="utf-8")
                    for step in range(2):
                        try:
                            v3_mod.run_one_cycle(
                                od3, {"SOL-USDT-SWAP"}, bt + step * H4,
                                c3_check_fn=lambda b: (True, "c3_allow_short", {}),
                                universe_fn=lambda excl: (_ for _ in ()).throw(RuntimeError("OKX 500")),
                                fetch_30m_fn=lambda inst: bars_30m,
                            )
                        except RuntimeError:
                            pass
                    v3_trades = (od3 / "lb1_forward_trades.jsonl").read_text(encoding="utf-8").splitlines()
                    self.assertEqual(len(v3_trades), 4, "v3 should reproduce 4 duplicate trades on mid-cycle crash")
            finally:
                Path(tmp_v3.name).unlink(missing_ok=True)

    def test_10_daily_halt_cancels_remaining_pending_entries(self):
        """Per Risk Management #7312734587 #1:
        When a closing SL pushes Taipei daily PnL <= -600 U, all remaining pending orders are cancelled.
        """
        bt = 1764547200000
        tday = self.mod.taipei_day_str(bt)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            ledger = self.mod.empty_ledger()
            ledger["cross_1tick"]["taipei_day_pnl"][tday] = -460.0
            ledger["cross_1tick"]["open"]["SOL-USDT-SWAP"] = {
                "inst_id": "SOL-USDT-SWAP", "in_ex_usdc_286": True, "bar_ms": bt - H4,
                "fill_ts_ms": bt - H4, "entry_px": 100.0, "tp_px": 95.0, "sl_px": 105.0,
                "tick_sz": 0.01, "est_notional_u": 2926.83,
            }
            ledger["cross_1tick"]["pending"]["DOGE-USDT-SWAP"] = {
                "inst_id": "DOGE-USDT-SWAP", "in_ex_usdc_286": True, "bar_ms": bt - H4,
                "eligible_from_ms": bt - H4, "expires_ms": bt + 20 * H1, "entry_px": 0.20,
                "tp_px": 0.19, "sl_px": 0.21, "tick_sz": 0.0001, "est_notional_u": 2926.83,
            }
            def fake_30m(inst):
                if inst == "SOL-USDT-SWAP":
                    return [[str(bt - H4 + M30), "101.0", "106.0", "100.0", "105.5", "10", "10", "1000", "1"]]
                return [[str(bt - H4 + M30), "0.19", "0.205", "0.19", "0.20", "10", "10", "1000", "1"]]

            st = self.mod.settle_ledger(ledger, bt, fake_30m, out_dir)
            self.assertEqual(st["closes"], 1)
            self.assertEqual(st["cancelled_daily_halt"], 1)
            self.assertEqual(len(ledger["cross_1tick"]["pending"]), 0)
            self.assertEqual(len(ledger["cross_1tick"]["open"]), 0)

    def test_11_stale_30m_gap_triggers_fail_closed_halt(self):
        """Per Risk Management #7312734587 #3:
        If oldest fetched 30m bar is later than fill_ts_ms + 30m (downtime > 50h), ledger halts fail-closed.
        """
        bt = 1764547200000
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            ledger = self.mod.empty_ledger()
            ledger["cross_1tick"]["open"]["SOL-USDT-SWAP"] = {
                "inst_id": "SOL-USDT-SWAP", "in_ex_usdc_286": True, "bar_ms": bt - 60 * H1,
                "fill_ts_ms": bt - 60 * H1, "entry_px": 100.0, "tp_px": 95.0, "sl_px": 105.0,
                "tick_sz": 0.01, "est_notional_u": 2926.83,
            }
            # Oldest 30m bar is only 10h ago -> 50h gap after fill_ts_ms
            stale_30m = [[str(bt - 10 * H1), "100.0", "101.0", "99.0", "100.0", "10", "10", "1000", "1"]]
            st = self.mod.settle_ledger(ledger, bt, lambda inst: stale_30m, out_dir)
            self.assertGreaterEqual(st["stale_gaps"], 1)
            self.assertTrue(ledger["cross_1tick"]["stale_gap_halted"])
            self.assertEqual(self.mod.check_portfolio_gate(ledger["cross_1tick"], "NEW-USDT-SWAP", bt), (False, "stale_gap_halted"))


if __name__ == "__main__":
    unittest.main()
