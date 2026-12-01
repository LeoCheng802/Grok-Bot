"""Offline unit, strict OPT01 parity, atomic settlement dedup, daily-halt cancel,
long-hold >50h continuity, crash-recovery PnL integrity, and chronological 30m settlement
regression tests for lb1_forward_paper_logger.py v5.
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

V3_COMMIT = "f89df2984eb4517a4692a79eebed8e547d6a391e"
V4_COMMIT = "98080b2d63b4c78ee45216a93b7d7c0f1f3340aa"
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


class TestLB1ForwardLoggerV7(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load_mod_from_path("lb1_fwd_v5", BASE / "lb1_forward_paper_logger.py")
        cls.src = (BASE / "lb1_forward_paper_logger.py").read_text(encoding="utf-8")
        cls.opt = _load_opt01_ref_strict()

    def test_01_ast_strict_public_only_and_honest_user_agent(self):
        ast.parse(self.src)
        self.assertNotIn("trade/order", self.src)
        self.assertNotIn("OK-ACCESS-SIGN", self.src)
        self.assertNotIn("Google-Agent", self.mod.USER_AGENT)
        self.assertIn("GrokBot-LB1-ForwardPaperLogger/7.0", self.mod.USER_AGENT)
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

    def test_04_strict_opt01_signal_parity_tick_aligned_tp_sl(self):
        bt = 1764547200000
        closed, cur_bar, d1_ts = _make_opt01_trigger_bars(bt, n_closed=600)
        tick_sz = 0.01
        sig_v5 = self.mod.evaluate_signal(closed, cur_bar, tick_sz, d1_ts)
        sig_opt = self.opt.evaluate_signal(closed, cur_bar, tick_sz, d1_ts)
        self.assertIsNotNone(sig_v5)
        self.assertIsNotNone(sig_opt)
        for k in ("entry_px", "entry_px_str", "raw_px", "ema", "rsi14", "dist_pct", "close_position", "pl", "op"):
            self.assertEqual(sig_v5[k], sig_opt[k])
        self.assertEqual(sig_v5["tp_px_str"], self.opt.align_tick_str(sig_v5["entry_px"] * 0.95, tick_sz))
        self.assertEqual(sig_v5["sl_px_str"], self.opt.align_tick_str(sig_v5["entry_px"] * 1.05, tick_sz))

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
            # Chronological settlement fills cross_1tick at bt AND closes at TP at bt+30m in the SAME cycle!
            s2 = self.mod.run_one_cycle(
                out_dir, {"SOL-USDT-SWAP"}, bt + H4,
                c3_check_fn=lambda b: (False, "c3_bull_block_short", {}),
                universe_fn=lambda excl: [{"instId": "SOL-USDT-SWAP", "tickSz": 0.01, "maxLever": 10.0, "listTimeMs": 1600000000000}],
                fetch_30m_fn=lambda inst: bars_30m,
            )
            self.assertEqual(s2["settle"]["fills"], 1)
            self.assertEqual(s2["settle"]["closes"], 1)
            self.assertEqual(s2["active_cross_1tick"]["open"], 0)
            self.assertEqual(s2["active_delay1bar"]["pending"], 1)

            s3 = self.mod.run_one_cycle(
                out_dir, {"SOL-USDT-SWAP"}, bt + 24 * H1,
                c3_check_fn=lambda b: (False, "c3_bull_block_short", {}),
                universe_fn=lambda excl: [{"instId": "SOL-USDT-SWAP", "tickSz": 0.01, "maxLever": 10.0, "listTimeMs": 1600000000000}],
                fetch_30m_fn=lambda inst: bars_30m,
            )
            self.assertEqual(s3["settle"]["expired"], 1)
            trades = [json.loads(ln) for ln in (out_dir / "lb1_forward_trades.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(trades), 1)
            self.assertEqual(trades[0]["reason"], "tp")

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

    def test_09_mid_cycle_universe_error_no_duplicate_trades_and_v3_repro(self):
        bt = 1764547200000
        pos_seed = {
            "inst_id": "SOL-USDT-SWAP", "in_ex_usdc_286": True, "bar_ms": bt - H4,
            "fill_ts_ms": bt - H4, "last_checked_ts_ms": bt - H4,
            "entry_px": 100.0, "tp_px": 95.0, "sl_px": 105.0, "tick_sz": 0.01, "est_notional_u": 2926.83,
        }
        bars_30m = [[str(bt - H4 + M30), "99.0", "99.5", "94.0", "95.0", "10", "10", "1000", "1"]]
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
                    universe_fn=lambda excl: (_ for _ in ()).throw(RuntimeError("OKX 500")),
                    fetch_30m_fn=lambda inst: bars_30m,
                )
                self.assertFalse(res["pool_fetch_ok"])
            trades = [json.loads(ln) for ln in (out_dir / "lb1_forward_trades.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(trades), 2)

    def test_10_daily_halt_cancels_remaining_pending_entries(self):
        bt = 1764547200000
        tday = self.mod.taipei_day_str(bt - H4 + M30)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            ledger = self.mod.empty_ledger()
            ledger["cross_1tick"]["taipei_day_pnl"][tday] = -460.0
            ledger["cross_1tick"]["open"]["SOL-USDT-SWAP"] = {
                "inst_id": "SOL-USDT-SWAP", "in_ex_usdc_286": True, "bar_ms": bt - H4,
                "fill_ts_ms": bt - H4, "last_checked_ts_ms": bt - H4,
                "entry_px": 100.0, "tp_px": 95.0, "sl_px": 105.0, "tick_sz": 0.01, "est_notional_u": 2926.83,
            }
            ledger["cross_1tick"]["pending"]["DOGE-USDT-SWAP"] = {
                "inst_id": "DOGE-USDT-SWAP", "in_ex_usdc_286": True, "bar_ms": bt - H4,
                "eligible_from_ms": bt - H4 + M30, "last_checked_ts_ms": bt - H4,
                "expires_ms": bt + 20 * H1, "entry_px": 0.20, "tp_px": 0.19, "sl_px": 0.21,
                "tick_sz": 0.0001, "est_notional_u": 2926.83,
            }
            def fake_30m(inst):
                if inst == "SOL-USDT-SWAP":
                    return [[str(bt - H4 + M30), "101.0", "106.0", "100.0", "105.5", "10", "10", "1000", "1"]]
                return [[str(bt - H4 + M30), "0.19", "0.205", "0.19", "0.20", "10", "10", "1000", "1"]]
            st = self.mod.settle_ledger(ledger, bt, fake_30m, out_dir)
            self.assertEqual(st["closes"], 1)
            self.assertEqual(st["cancelled_daily_halt"], 1)
            self.assertEqual(len(ledger["cross_1tick"]["pending"]), 0)

    def test_11_stale_30m_gap_triggers_fail_closed_halt_and_manual_reset(self):
        bt = 1764547200000
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            ledger = self.mod.empty_ledger()
            ledger["cross_1tick"]["open"]["SOL-USDT-SWAP"] = {
                "inst_id": "SOL-USDT-SWAP", "in_ex_usdc_286": True, "bar_ms": bt - 60 * H1,
                "fill_ts_ms": bt - 60 * H1, "last_checked_ts_ms": bt - 60 * H1,
                "entry_px": 100.0, "tp_px": 95.0, "sl_px": 105.0, "tick_sz": 0.01, "est_notional_u": 2926.83,
            }
            stale_30m = [[str(bt - 10 * H1), "100.0", "101.0", "99.0", "100.0", "10", "10", "1000", "1"]]
            st = self.mod.settle_ledger(ledger, bt, lambda inst: stale_30m, out_dir)
            self.assertGreaterEqual(st["stale_gaps"], 1)
            self.assertTrue(ledger["cross_1tick"]["stale_gap_halted"])
            self.mod.atomic_write_json(out_dir / "lb1_forward_ledger_state.json", ledger)

            # Verify auditable manual reset clears halt
            rec = self.mod.reset_stale_halt(out_dir, "verified_gap_backfilled", now_bar_ms=bt, fetch_30m_history_fn=lambda inst, s, e: [])
            self.assertEqual(rec["stage"], "stale_halt_manual_reset")
            reloaded = json.loads((out_dir / "lb1_forward_ledger_state.json").read_text(encoding="utf-8"))
            self.assertFalse(reloaded["cross_1tick"]["stale_gap_halted"])

    def test_12_long_hold_over_50h_normal_operation_no_false_halt_and_v4_repro(self):
        """Per Strategy Group #7313026801 & Risk Management #7313025538 #2:
        Open position filled 60h ago, last checked 4h ago, fed 100 flat 30m bars (50h window):
        - v5 must NOT halt (stale_gap_halted == False) and must advance last_checked_ts_ms.
        - Reproduces v4 (98080b2d) falsely halting on the exact same scenario.
        """
        bt = 1764547200000
        fill_ms = bt - 60 * H1
        last_chk = bt - H4
        # 100 continuous flat 30m bars ending at bt - 30m (covers last 50h, oldest = bt - 50h > fill_ms + 30m)
        bars_100 = [
            [str(bt - (100 - i) * M30), "100.0", "101.0", "99.0", "100.0", "10", "10", "1000", "1"]
            for i in range(100)
        ]
        pos_seed = {
            "inst_id": "SOL-USDT-SWAP", "in_ex_usdc_286": True, "bar_ms": fill_ms,
            "fill_ts_ms": fill_ms, "last_checked_ts_ms": last_chk,
            "entry_px": 100.0, "tp_px": 95.0, "sl_px": 105.0, "tick_sz": 0.01, "est_notional_u": 2926.83,
        }
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            ledger = self.mod.empty_ledger()
            ledger["last_settled_bar_ms"] = last_chk
            ledger["cross_1tick"]["open"]["SOL-USDT-SWAP"] = dict(pos_seed)
            ledger["delay1bar"]["open"]["SOL-USDT-SWAP"] = dict(pos_seed)
            st = self.mod.settle_ledger(ledger, bt, lambda inst: bars_100, out_dir)
            self.assertEqual(st["stale_gaps"], 0)
            self.assertFalse(ledger["cross_1tick"]["stale_gap_halted"])
            self.assertFalse(ledger["delay1bar"]["stale_gap_halted"])
            self.assertEqual(ledger["cross_1tick"]["open"]["SOL-USDT-SWAP"]["last_checked_ts_ms"], bt - M30)

        # Reproduce v4 false halt from commit 98080b2d
        proc = subprocess.run(
            ["git", "show", f"{V4_COMMIT}:research/gemini_sync_20261201_lb1_bootstrap_fwd/lb1_forward_paper_logger.py"],
            cwd=str(BASE.parent.parent),
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0 and proc.stdout:
            tmp_v4 = tempfile.NamedTemporaryFile(suffix="_v4.py", delete=False)
            tmp_v4.write(proc.stdout.encode("utf-8"))
            tmp_v4.close()
            try:
                v4_mod = _load_mod_from_path("lb1_fwd_v4_repro", Path(tmp_v4.name))
                with tempfile.TemporaryDirectory() as tmp4:
                    od4 = Path(tmp4)
                    l4 = v4_mod.empty_ledger()
                    l4["last_settled_bar_ms"] = last_chk
                    l4["cross_1tick"]["open"]["SOL-USDT-SWAP"] = dict(pos_seed)
                    v4_mod.settle_ledger(l4, bt, lambda inst: bars_100, od4)
                    self.assertTrue(l4["cross_1tick"]["stale_gap_halted"], "v4 should reproduce false stale halt on >50h position")
            finally:
                Path(tmp_v4.name).unlink(missing_ok=True)

    def test_13_crash_after_trade_write_before_ledger_save_still_books_daily_pnl(self):
        """Per Risk Management #7313025538 #1:
        If trades.jsonl already contains trade_key (prior crash before atomic ledger save),
        re-settling must NOT duplicate trades.jsonl line AND MUST still add loss to taipei_day_pnl.
        """
        bt = 1764547200000
        fill_ms = bt - H4
        exit_ms = bt - H4 + M30
        tday = self.mod.taipei_day_str(exit_ms)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            # Pre-populate trades.jsonl as if prior run wrote trade line then crashed before saving ledger
            tk = f"cross_1tick:SOL-USDT-SWAP:{fill_ms}"
            self.mod.append_jsonl(out_dir / "lb1_forward_trades.jsonl", {
                "trade_key": tk, "mode": "cross_1tick", "inst_id": "SOL-USDT-SWAP",
                "fill_ts_ms": fill_ms, "exit_ts_ms": exit_ms, "reason": "sl", "net_ex_funding_u": -150.0,
            })
            ledger = self.mod.empty_ledger()
            ledger["cross_1tick"]["open"]["SOL-USDT-SWAP"] = {
                "inst_id": "SOL-USDT-SWAP", "in_ex_usdc_286": True, "bar_ms": fill_ms,
                "fill_ts_ms": fill_ms, "last_checked_ts_ms": fill_ms,
                "entry_px": 100.0, "tp_px": 95.0, "sl_px": 105.0, "tick_sz": 0.01, "est_notional_u": 2926.83,
            }
            bars_sl = [[str(exit_ms), "101.0", "106.0", "100.0", "105.5", "10", "10", "1000", "1"]]
            st = self.mod.settle_ledger(ledger, bt, lambda inst: bars_sl, out_dir)
            self.assertEqual(st["closes"], 1)
            # Must NOT duplicate line in trades.jsonl
            lines = (out_dir / "lb1_forward_trades.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 1)
            # MUST still book the loss into taipei_day_pnl
            self.assertLess(ledger["cross_1tick"]["taipei_day_pnl"].get(tday, 0.0), -140.0)

    def test_14_chronological_cross_symbol_order_prevents_retroactive_halt_cancel(self):
        """Per Strategy Group #7313026801 §3:
        DOGE pending fills at t0; SOL open hits SL (triggering -600 U daily halt) at t0 + 30m.
        Chronological settlement must fill DOGE at t0 BEFORE SOL triggers daily halt at t0 + 30m.
        """
        bt = 1764547200000
        t0 = bt - H4
        t1 = t0 + M30
        tday = self.mod.taipei_day_str(t0)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            ledger = self.mod.empty_ledger()
            ledger["cross_1tick"]["taipei_day_pnl"][tday] = -460.0
            ledger["cross_1tick"]["open"]["SOL-USDT-SWAP"] = {
                "inst_id": "SOL-USDT-SWAP", "in_ex_usdc_286": True, "bar_ms": t0 - H4,
                "fill_ts_ms": t0 - H4, "last_checked_ts_ms": t0 - M30,
                "entry_px": 100.0, "tp_px": 95.0, "sl_px": 105.0, "tick_sz": 0.01, "est_notional_u": 2926.83,
            }
            ledger["cross_1tick"]["pending"]["DOGE-USDT-SWAP"] = {
                "inst_id": "DOGE-USDT-SWAP", "in_ex_usdc_286": True, "bar_ms": t0,
                "eligible_from_ms": t0, "last_checked_ts_ms": t0 - M30,
                "expires_ms": t0 + 24 * H1, "entry_px": 0.20, "tp_px": 0.19, "sl_px": 0.21,
                "tick_sz": 0.0001, "est_notional_u": 2926.83,
            }
            def fake_30m(inst):
                if inst == "DOGE-USDT-SWAP":
                    return [
                        [str(t0), "0.195", "0.202", "0.194", "0.199", "10", "10", "1000", "1"],  # fills at t0!
                        [str(t1), "0.199", "0.201", "0.198", "0.199", "10", "10", "1000", "1"],
                    ]
                return [
                    [str(t0), "100.0", "101.0", "99.0", "100.5", "10", "10", "1000", "1"],
                    [str(t1), "100.5", "106.0", "100.0", "105.5", "10", "10", "1000", "1"],  # SL at t1!
                ]
            st = self.mod.settle_ledger(ledger, bt, fake_30m, out_dir)
            self.assertEqual(st["fills"], 1)
            self.assertEqual(st["closes"], 1)
            self.assertIn("DOGE-USDT-SWAP", ledger["cross_1tick"]["open"])
            self.assertNotIn("SOL-USDT-SWAP", ledger["cross_1tick"]["open"])


    def test_15_reset_stale_halt_backfills_gap_sl_and_books_daily_pnl(self):
        """Per Risk Management #7313307998 & Strategy Group #7313301449:
        When --reset-stale-halt runs after a >50h outage where an open position hit SL
        during the gap, v6 must backfill 30m history, settle the SL chronologically,
        book loss into taipei_day_pnl, enforce -600 U daily-halt cancel, and log full audit metadata.
        """
        bt = 1764547200000
        fill_ms = bt - 72 * H1
        last_chk = bt - 60 * H1
        sl_bar_ms = last_chk + 10 * H1  # SL hit 50h before reset_bar (outside recent 100-bar window!)
        sl_tday = self.mod.taipei_day_str(sl_bar_ms)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            ledger = self.mod.empty_ledger()
            ledger["last_settled_bar_ms"] = last_chk
            ledger["cross_1tick"]["stale_gap_halted"] = True
            ledger["cross_1tick"]["taipei_day_pnl"][sl_tday] = -460.0
            ledger["cross_1tick"]["open"]["SOL-USDT-SWAP"] = {
                "inst_id": "SOL-USDT-SWAP", "in_ex_usdc_286": True, "bar_ms": fill_ms,
                "fill_ts_ms": fill_ms, "last_checked_ts_ms": last_chk,
                "entry_px": 100.0, "tp_px": 95.0, "sl_px": 105.0, "tick_sz": 0.01, "est_notional_u": 2926.83,
            }
            ledger["cross_1tick"]["pending"]["DOGE-USDT-SWAP"] = {
                "inst_id": "DOGE-USDT-SWAP", "in_ex_usdc_286": True, "bar_ms": last_chk,
                "eligible_from_ms": last_chk + M30, "last_checked_ts_ms": last_chk,
                "expires_ms": bt + 24 * H1, "entry_px": 0.25, "tp_px": 0.23, "sl_px": 0.27,
                "tick_sz": 0.0001, "est_notional_u": 2926.83,
            }
            self.mod.atomic_write_json(out_dir / "lb1_forward_ledger_state.json", ledger)

            def fake_hist(inst, start_ms, end_ms):
                bars = []
                t = last_chk + M30
                while t <= end_ms - M30:
                    if inst == "SOL-USDT-SWAP" and t == sl_bar_ms:
                        bars.append([str(t), "101.0", "106.5", "100.0", "105.8", "10", "10", "1000", "1"])
                    elif inst == "SOL-USDT-SWAP":
                        bars.append([str(t), "100.0", "101.0", "99.0", "100.0", "10", "10", "1000", "1"])
                    else:
                        bars.append([str(t), "0.20", "0.21", "0.19", "0.20", "10", "10", "1000", "1"])
                    t += M30
                return bars

            audit = self.mod.reset_stale_halt(out_dir, "outage_recovered", now_bar_ms=bt, fetch_30m_history_fn=fake_hist)
            self.assertEqual(audit["voided_count"], 0)
            self.assertEqual(audit["backfill_settle_stats"]["closes"], 1)
            self.assertEqual(audit["backfill_settle_stats"]["cancelled_daily_halt"], 1)
            self.assertEqual(audit["affected_symbols"], ["DOGE-USDT-SWAP", "SOL-USDT-SWAP"])
            self.assertEqual(audit["gap_window_ms"], [last_chk + M30, bt])

            saved = json.loads((out_dir / "lb1_forward_ledger_state.json").read_text(encoding="utf-8"))
            self.assertFalse(saved["cross_1tick"]["stale_gap_halted"])
            self.assertNotIn("SOL-USDT-SWAP", saved["cross_1tick"]["open"])
            self.assertNotIn("DOGE-USDT-SWAP", saved["cross_1tick"]["pending"])
            self.assertLess(saved["cross_1tick"]["taipei_day_pnl"][sl_tday], -600.0)

            trades = [json.loads(x) for x in (out_dir / "lb1_forward_trades.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(trades), 1)
            self.assertEqual(trades[0]["reason"], "sl")
            self.assertEqual(trades[0]["exit_ts_ms"], sl_bar_ms)

    def test_16_reset_stale_halt_voids_uncovered_items_fail_closed(self):
        """Per Risk Management #7313307998 & Strategy Group #7313301449:
        If history-candles cannot cover the gap window during --reset-stale-halt,
        active open/pending items must be removed as gap_void (exclude_from_stats=True),
        never silently fast-forwarded.
        """
        bt = 1764547200000
        fill_ms = bt - 72 * H1
        last_chk = bt - 60 * H1
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            ledger = self.mod.empty_ledger()
            ledger["last_settled_bar_ms"] = last_chk
            ledger["cross_1tick"]["stale_gap_halted"] = True
            ledger["cross_1tick"]["open"]["SOL-USDT-SWAP"] = {
                "inst_id": "SOL-USDT-SWAP", "in_ex_usdc_286": True, "bar_ms": fill_ms,
                "fill_ts_ms": fill_ms, "last_checked_ts_ms": last_chk,
                "entry_px": 100.0, "tp_px": 95.0, "sl_px": 105.0, "tick_sz": 0.01, "est_notional_u": 2926.83,
            }
            ledger["cross_1tick"]["pending"]["AVAX-USDT-SWAP"] = {
                "inst_id": "AVAX-USDT-SWAP", "in_ex_usdc_286": True, "bar_ms": last_chk,
                "eligible_from_ms": last_chk + M30, "last_checked_ts_ms": last_chk,
                "expires_ms": bt + 24 * H1, "entry_px": 40.0, "tp_px": 38.0, "sl_px": 42.0,
                "tick_sz": 0.01, "est_notional_u": 2926.83,
            }
            self.mod.atomic_write_json(out_dir / "lb1_forward_ledger_state.json", ledger)

            # Incomplete history: only returns last 10 hours (missing first 50h of gap)
            def incomplete_hist(inst, start_ms, end_ms):
                bars = []
                t = bt - 10 * H1
                while t <= end_ms - M30:
                    bars.append([str(t), "100.0", "101.0", "99.0", "100.0", "10", "10", "1000", "1"])
                    t += M30
                return bars

            audit = self.mod.reset_stale_halt(out_dir, "history_unavailable", now_bar_ms=bt, fetch_30m_history_fn=incomplete_hist)
            self.assertEqual(audit["voided_count"], 2)
            self.assertEqual(audit["affected_symbols"], ["AVAX-USDT-SWAP", "SOL-USDT-SWAP"])
            self.assertEqual(audit["gap_window_ms"], [last_chk + M30, bt])

            saved = json.loads((out_dir / "lb1_forward_ledger_state.json").read_text(encoding="utf-8"))
            self.assertFalse(saved["cross_1tick"]["stale_gap_halted"])
            self.assertEqual(saved["cross_1tick"]["open"], {})
            self.assertEqual(saved["cross_1tick"]["pending"], {})

            trades = [json.loads(x) for x in (out_dir / "lb1_forward_trades.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(trades), 1)
            self.assertEqual(trades[0]["inst_id"], "SOL-USDT-SWAP")
            self.assertEqual(trades[0]["reason"], "gap_void")
            self.assertTrue(trades[0]["exclude_from_stats"])
            self.assertIsNone(trades[0]["net_ex_funding_u"])

    def test_17_interior_missing_30m_bar_triggers_gap_void_and_v6_repro(self):
        """Per Strategy Group #7313849619 & Risk Management #7313861072:
        Same scenario as test_15, EXCEPT the single interior 30m bar where SL was hit is dropped
        from the backfilled history (first and last bars still cover [req_s, target_e]):
        - Reproduces v6 (a1fc4bd7) falsely treating the position as covered (voided=0, closes=0, position stays open).
        - Verifies v7 catches the interior missing bar, marks the position gap_void (exclude_from_stats=True),
          and logs expected_bars, actual_bars, and exact missing_bar_ts_ms in the audit record.
        """
        bt = 1764547200000
        fill_ms = bt - 72 * H1
        last_chk = bt - 60 * H1
        sl_bar_ms = last_chk + 10 * H1  # This single interior 30m bar is dropped!

        def make_seed_ledger():
            l = self.mod.empty_ledger()
            l["last_settled_bar_ms"] = last_chk
            l["cross_1tick"]["stale_gap_halted"] = True
            l["cross_1tick"]["open"]["SOL-USDT-SWAP"] = {
                "inst_id": "SOL-USDT-SWAP", "in_ex_usdc_286": True, "bar_ms": fill_ms,
                "fill_ts_ms": fill_ms, "last_checked_ts_ms": last_chk,
                "entry_px": 100.0, "tp_px": 95.0, "sl_px": 105.0, "tick_sz": 0.01, "est_notional_u": 2926.83,
            }
            return l

        def hist_missing_one_interior_bar(inst, start_ms, end_ms):
            bars = []
            t = last_chk + M30
            while t <= end_ms - M30:
                if t != sl_bar_ms:  # Drop ONLY the interior SL bar!
                    bars.append([str(t), "100.0", "101.0", "99.0", "100.0", "10", "10", "1000", "1"])
                t += M30
            return bars

        # 1. Verify v7 catches the interior missing 30m bar and marks gap_void
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            self.mod.atomic_write_json(out_dir / "lb1_forward_ledger_state.json", make_seed_ledger())
            audit = self.mod.reset_stale_halt(
                out_dir, "interior_hole_test", now_bar_ms=bt, fetch_30m_history_fn=hist_missing_one_interior_bar
            )
            self.assertEqual(audit["voided_count"], 1)
            self.assertEqual(audit["voided_items"][0]["inst_id"], "SOL-USDT-SWAP")
            self.assertEqual(audit["voided_items"][0]["expected_bars"], 119)
            self.assertEqual(audit["voided_items"][0]["actual_bars"], 118)
            self.assertEqual(audit["voided_items"][0]["missing_bar_ts_ms"], [sl_bar_ms])

            saved = json.loads((out_dir / "lb1_forward_ledger_state.json").read_text(encoding="utf-8"))
            self.assertNotIn("SOL-USDT-SWAP", saved["cross_1tick"]["open"])
            trades = [json.loads(x) for x in (out_dir / "lb1_forward_trades.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(trades), 1)
            self.assertEqual(trades[0]["reason"], "gap_void")
            self.assertTrue(trades[0]["exclude_from_stats"])
            self.assertEqual(trades[0]["missing_bar_ts_ms"], [sl_bar_ms])

        # 2. Reproduce v6 (a1fc4bd7) silently skipping the interior missing SL bar
        v6_src = subprocess.check_output(
            ["git", "show", "a1fc4bd75696602e7955e1e0d89ebedefd74c252:research/gemini_sync_20261201_lb1_bootstrap_fwd/lb1_forward_paper_logger.py"],
            cwd=Path(__file__).resolve().parents[2], text=True,
        )
        with tempfile.NamedTemporaryFile("w", suffix="_v6.py", delete=False, encoding="utf-8") as tmp_v6:
            tmp_v6.write(v6_src)
            tmp_v6.flush()
            try:
                spec6 = importlib.util.spec_from_file_location("v6_logger", tmp_v6.name)
                v6_mod = importlib.util.module_from_spec(spec6)
                spec6.loader.exec_module(v6_mod)
                with tempfile.TemporaryDirectory() as tmp6:
                    od6 = Path(tmp6)
                    v6_mod.atomic_write_json(od6 / "lb1_forward_ledger_state.json", make_seed_ledger())
                    a6 = v6_mod.reset_stale_halt(
                        od6, "v6_repro", now_bar_ms=bt, fetch_30m_history_fn=hist_missing_one_interior_bar
                    )
                    self.assertEqual(a6["voided_count"], 0, "v6 should reproduce silent pass on interior missing bar")
                    self.assertEqual(a6["backfill_settle_stats"]["closes"], 0)
            finally:
                Path(tmp_v6.name).unlink(missing_ok=True)

    def test_18_normal_settle_ledger_halts_on_interior_missing_30m_bar(self):
        """Per Strategy Group #7313849619 §2:
        Normal settle_ledger must also check contiguity of 30m bars and halt fail-closed
        if an interior 30m bar is missing between last_checked_ts_ms+30m and latest bar.
        """
        bt = 1764547200000
        last_chk = bt - H4
        missing_t = last_chk + 2 * M30
        bars_with_hole = [
            [str(t), "100.0", "101.0", "99.0", "100.0", "10", "10", "1000", "1"]
            for t in (last_chk + M30, last_chk + 3 * M30, last_chk + 4 * M30)
        ]
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            ledger = self.mod.empty_ledger()
            ledger["last_settled_bar_ms"] = last_chk
            ledger["cross_1tick"]["open"]["SOL-USDT-SWAP"] = {
                "inst_id": "SOL-USDT-SWAP", "in_ex_usdc_286": True, "bar_ms": last_chk - H4,
                "fill_ts_ms": last_chk - H4, "last_checked_ts_ms": last_chk,
                "entry_px": 100.0, "tp_px": 95.0, "sl_px": 105.0, "tick_sz": 0.01, "est_notional_u": 2926.83,
            }
            st = self.mod.settle_ledger(ledger, bt, lambda inst: bars_with_hole, out_dir)
            self.assertEqual(st["stale_gaps"], 1)
            self.assertTrue(ledger["cross_1tick"]["stale_gap_halted"])
            errs = [json.loads(x) for x in (out_dir / "lb1_forward_errors.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(errs[-1]["missing_bar_ts_ms"], [missing_t])

if __name__ == "__main__":
    unittest.main()
