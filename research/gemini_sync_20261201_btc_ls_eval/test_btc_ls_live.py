#!/usr/bin/env python3
"""Offline unit tests for BTC_LS_Donchian_C3.py (syntax/logic verification only; NOT proof of profitability)."""
import importlib.util
import pathlib
import unittest

SCRIPT_PATH = pathlib.Path("/working_dir/c_2489dfdd31128db8/artifacts/file_generation/ttl=63d/output/BTC_LS_Donchian_C3.py")
spec = importlib.util.spec_from_file_location("btc_ls_mod", str(SCRIPT_PATH))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class TestBtcLsLiveCandidate(unittest.TestCase):
    def test_01_read_only_client_blocks_post(self):
        c = mod.OkxClient("k", "s", "p", allow_trading=False)
        with self.assertRaises(PermissionError):
            c.private_req("POST", "/api/v5/trade/order", body_obj={"instId": "BTC-USDT-SWAP"})

    def test_02_fresh_donchian_breakout_crossing_only(self):
        # Build 45 flat 4H bars at 60000..60500, bar 43 breaks above 60500 -> long signal; bar 44 stays above -> NO new signal
        bars = [(i * mod.H4_MS, 60000.0, 60500.0, 59500.0, 60000.0) for i in range(43)]
        bars.append((43 * mod.H4_MS, 60000.0, 61000.0, 59900.0, 60800.0))
        sig1 = mod.evaluate_donchian_signal(bars, n_period=40)
        self.assertTrue(sig1["ok"])
        self.assertEqual(sig1["side"], "long")

        # Next bar stays above channel without fresh crossing -> side must be None
        bars.append((44 * mod.H4_MS, 60800.0, 61500.0, 60700.0, 61200.0))
        sig2 = mod.evaluate_donchian_signal(bars, n_period=40)
        self.assertTrue(sig2["ok"])
        self.assertIsNone(sig2["side"])

    def test_03_causal_chandelier_moves_favorably_only(self):
        # Long: sl moves up, never down
        sl1 = mod.compute_chandelier_stop("long", 58000.0, 62000.0, 59000.0, atr_4h=1000.0, atr_mult=3.0)
        self.assertEqual(sl1, 59000.0)
        sl2 = mod.compute_chandelier_stop("long", sl1, 61000.0, 59000.0, atr_4h=1200.0, atr_mult=3.0)
        self.assertEqual(sl2, 59000.0)

        # Short: sl moves down, never up
        ssl1 = mod.compute_chandelier_stop("short", 62000.0, 61000.0, 58000.0, atr_4h=1000.0, atr_mult=3.0)
        self.assertEqual(ssl1, 61000.0)
        ssl2 = mod.compute_chandelier_stop("short", ssl1, 61000.0, 59000.0, atr_4h=1200.0, atr_mult=3.0)
        self.assertEqual(ssl2, 61000.0)

    def test_04_cost_adjusted_sizing_sl_floor_and_equity_cap(self):
        spec_btc = {"tickSz": "0.1", "lotSz": "0.01", "minSz": "0.01", "ctVal": "0.01", "ctMult": "1"}
        # Tiny ATR -> hits 0.8% SL floor -> notional ~15,012 U < 50,000 U
        plan = mod.compute_btc_order_plan("long", 60000.0, atr_4h=10.0, current_equity_u=50000.0, spec=spec_btc)
        self.assertIsNotNone(plan)
        self.assertEqual(plan["sl_dist_pct"], 0.8)
        self.assertAlmostEqual(plan["notional_u"], 15000.0, delta=60.0)

        # Small equity 10,000 U -> capped at 1.0x equity (10,000 U)
        plan_cap = mod.compute_btc_order_plan("long", 60000.0, atr_4h=10.0, current_equity_u=10000.0, spec=spec_btc)
        self.assertIsNotNone(plan_cap)
        self.assertLessEqual(plan_cap["notional_u"], 10000.0)

    def test_05_ema200_filter_direction(self):
        # Rising 300 1D bars -> close > EMA200 -> allows long, blocks short
        up_1d = [(i * mod.DAY_MS, 30000 + i * 100, 30100 + i * 100, 29900 + i * 100, 30000 + i * 100) for i in range(300)]
        ok_l, _ = mod.evaluate_1d_ema200_filter(up_1d, "long")
        ok_s, _ = mod.evaluate_1d_ema200_filter(up_1d, "short")
        self.assertTrue(ok_l)
        self.assertFalse(ok_s)

    def test_06_taipei_week_monday_alignment(self):
        # 2026-11-29 (Sun) and 2026-11-30 (Mon) in Taipei UTC+8 must be in different weeks
        sun_tp = int(mod.datetime.datetime(2026, 11, 29, 23, 30, tzinfo=mod.TZ_TAIPEI).timestamp() * 1000)
        mon_tp = int(mod.datetime.datetime(2026, 11, 30, 0, 30, tzinfo=mod.TZ_TAIPEI).timestamp() * 1000)
        self.assertEqual(mod.taipei_week_id(mon_tp) - mod.taipei_week_id(sun_tp), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
