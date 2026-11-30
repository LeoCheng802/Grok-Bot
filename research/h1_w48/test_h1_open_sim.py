"""Offline tests for H1 W=48 research implementation. Synthetic bars only. No history run."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_audit_sim_frozen import run_audit_sim, M30, H4, H8
from h1_open_sim import run_h1_open_sim

INST_A = "SYN-A-SWAP"
INST_B = "SYN-B-SWAP"

def bars_n(n, start=0):
    return [start + i * M30 for i in range(n)]

def raw_inst(ts_list, ohlc_by_ts, fmap=None):
    index = {t: i for i, t in enumerate(ts_list)}
    rows = [ohlc_by_ts[t] for t in ts_list]
    return {"d30": [index, rows], "fmap": fmap or {}, "d1h": [{}, []]}

def flat_ohlc(ts_list, px=100.0):
    return {t: [px, px, px, px] for t in ts_list}

def long_leg(**kw):
    d = {
        "mode": "fib_long",
        "max_slots": 4,
        "daily_loss_limit": 1e12,
        "risk_per_trade": 100.0,
        "sl_pct": 0.05,
        "tp_pct": 0.50,
        "ttl_hours": 96,
        "loss_streak_limit": 0,
    }
    d.update(kw)
    return d

def short_leg(**kw):
    d = long_leg(**kw)
    d["mode"] = "fib_short"
    return d

def spec(legs, cap=50000.0):
    return {
        "legs": legs,
        "initial_capital_u": cap,
        "leverage": 10.0,
        "mmr_approx": 0.01,
        "maker_fee": 0.0002,
        "taker_fee": 0.0005,
        "slip_mkt": 0.0003,
    }

def cands_at(t0, items):
    """items: list of (li, inst, px, tr). Rank is list order."""
    return {t0: [(i, li, inst, px, tr) for i, (li, inst, px, tr) in enumerate(items)]}

def run3(raw, bars, spec, cands, max_lev, ov=None, **kw):
    common = dict(raw=raw, bars=bars, spec=spec, ov_raw_ts=ov, cands_pre=cands, max_lev_pre=max_lev, record_trades_detail=True)
    b = run_h1_open_sim(**common, h1_mode="baseline", **kw)
    off = run_h1_open_sim(**common, h1_mode="open_h1_off", **kw)
    on = run_h1_open_sim(**common, h1_mode="open_h1_on", **kw)
    return b, off, on

def parent(raw, bars, spec, cands, max_lev, ov=None):
    return run_audit_sim(raw, bars, spec, ov, cands, max_lev, "default", False, True)

class TestH1W48(unittest.TestCase):
    def test_w_locked(self):
        ts = bars_n(3)
        raw = {INST_A: raw_inst(ts, flat_ohlc(ts))}
        sp = spec([long_leg()])
        with self.assertRaises(ValueError):
            run_h1_open_sim(raw, ts, sp, None, {}, {INST_A: 10.0}, h1_mode="open_h1_on", h1_w=24)

    def test_baseline_matches_frozen_parent(self):
        ts = bars_n(60)
        ohlc = flat_ohlc(ts, 100.0)
        ohlc[ts[0]] = [100.0, 101.0, 99.0, 100.0]
        ohlc[ts[20]] = [100.0, 100.0, 90.0, 95.0]  # later sl on parent if still held? sl=95, l=90 so sl
        raw = {INST_A: raw_inst(ts, ohlc)}
        sp = spec([long_leg()])
        cands = cands_at(ts[0], [(0, INST_A, 100.0, False)])
        ml = {INST_A: 10.0}
        p = parent(raw, ts, sp, cands, ml)
        b = run_h1_open_sim(raw, ts, sp, None, cands, ml, h1_mode="baseline")
        self.assertEqual(p["trades"], b["trades"])
        self.assertEqual(p["final_eq_u"], b["final_eq_u"])
        self.assertEqual(p["mtm_mdd_pct"], b["mtm_mdd_pct"])
        self.assertEqual([t["reason"] for t in p.get("trades_detail", [])] , [t["reason"] for t in b.get("trades_detail", [])] )

    def test_fill_and_h1_at_e_open_not_high_or_close(self):
        ts = bars_n(55)
        ohlc = flat_ohlc(ts, 100.0)
        ohlc[ts[0]] = [100.0, 101.0, 99.5, 100.0]
        # D = age 48, close <= ep
        d = ts[48]
        e = ts[49]
        ohlc[d] = [100.0, 100.2, 99.8, 99.0]
        # E open below ep, high would hit TP, close back above ep. H1 must fill at open, not TP, not close.
        ohlc[e] = [98.0, 200.0, 97.0, 150.0]
        raw = {INST_A: raw_inst(ts, ohlc)}
        sp = spec([long_leg()])
        cands = cands_at(ts[0], [(0, INST_A, 100.0, False)])
        ml = {INST_A: 10.0}
        b, off, on = run3(raw, ts, sp, cands, ml)
        self.assertTrue(on["h1_result_acceptable"])
        on_reasons = [t["reason"] for t in self._trades_of(on)]
        off_reasons = [t["reason"] for t in self._trades_of(off)]
        b_reasons = [t["reason"] for t in self._trades_of(b)]
        self.assertIn("h1_late_unrl_le0", on_reasons)
        self.assertNotIn("h1_late_unrl_le0", off_reasons)
        self.assertNotIn("h1_late_unrl_le0", b_reasons)
        h1 = [t for t in self._trades_of(on) if t["reason"] == "h1_late_unrl_le0"][0]
        self.assertEqual(h1["xts"], e)
        self.assertAlmostEqual(h1["fill_px"], 98.0 * (1.0 - 0.0003), places=9)
        self.assertEqual(h1["d_ts"], d)
        self.assertAlmostEqual(h1["age_e_bars"], 49.0, places=9)
        self.assertNotIn("tp", on_reasons)
        # parent / timing-off still see the later high as TP if still held
        self.assertIn("tp", off_reasons)
        self.assertIn("tp", b_reasons)
        intents = [ev for ev in on["h1_events"] if ev["kind"] == "h1_intent_d"]
        self.assertTrue(intents)
        self.assertEqual(intents[0]["t30"], d)
        too_early = [ev for ev in on["h1_events"] if ev["kind"] == "h1_intent_d" and ev["age_d_bars"] < 48]
        self.assertEqual(too_early, [])

    def test_close_above_ep_does_not_force_exit(self):
        ts = bars_n(55)
        ohlc = flat_ohlc(ts, 101.0)
        ohlc[ts[0]] = [100.0, 101.0, 99.5, 100.5]
        ohlc[ts[48]] = [101.0, 101.2, 100.8, 101.0]  # close > ep
        ohlc[ts[49]] = [90.0, 90.0, 90.0, 90.0]  # would be a bad E open if forced
        raw = {INST_A: raw_inst(ts, ohlc)}
        sp = spec([long_leg()])
        cands = cands_at(ts[0], [(0, INST_A, 100.0, False)])
        ml = {INST_A: 10.0}
        b, off, on = run3(raw, ts, sp, cands, ml)
        self.assertEqual([t["reason"] for t in self._trades_of(on)], [t["reason"] for t in self._trades_of(off)])
        self.assertNotIn("h1_late_unrl_le0", [t["reason"] for t in self._trades_of(on)])

    def test_age_47_does_not_intent(self):
        ts = bars_n(50)
        ohlc = flat_ohlc(ts, 99.0)
        ohlc[ts[0]] = [100.0, 101.0, 99.5, 100.0]
        ohlc[ts[47]] = [99.0, 99.1, 98.9, 98.0]
        ohlc[ts[48]] = [80.0, 80.0, 80.0, 80.0]
        raw = {INST_A: raw_inst(ts, ohlc)}
        sp = spec([long_leg()])
        cands = cands_at(ts[0], [(0, INST_A, 100.0, False)])
        ml = {INST_A: 10.0}
        _, _, on = run3(raw, ts, sp, cands, ml)
        self.assertFalse(any(ev["kind"] == "h1_intent_d" and ev["t30"] == ts[47] for ev in on["h1_events"]))
        self.assertFalse(any(t["reason"] == "h1_late_unrl_le0" and t["xts"] == ts[48] for t in self._trades_of(on)))

    def test_missing_open_unverified_does_not_use_last_c_or_later_range(self):
        ts = bars_n(55)
        ohlc = flat_ohlc(ts, 100.0)
        ohlc[ts[0]] = [100.0, 101.0, 99.5, 100.0]
        d = ts[48]
        e = ts[49]
        ohlc[d] = [100.0, 100.0, 100.0, 99.0]
        # E bar exists but open is None. Parent step 5 would fall back to last_c/ep.
        ohlc[e] = [None, 1.0, 1.0, 1.0]
        raw = {INST_A: raw_inst(ts, ohlc)}
        sp = spec([long_leg()])
        cands = cands_at(ts[0], [(0, INST_A, 100.0, False)])
        ml = {INST_A: 10.0}
        on = run_h1_open_sim(raw, ts, sp, None, cands, ml, h1_mode="open_h1_on")
        off = run_h1_open_sim(raw, ts, sp, None, cands, ml, h1_mode="open_h1_off")
        self.assertFalse(on["h1_result_acceptable"])
        self.assertTrue(any(ev["kind"] == "open_path_unverified" and ev["t30"] == e for ev in on["h1_events"]))
        e_exits = [t for t in self._trades_of(on) if t["xts"] == e]
        self.assertEqual(e_exits, [])
        # later bars after E still have prices; because E was skipped, pos remains and may trade later.
        # Must not have used E's 1.0 range. If a later trade exists, fill must not be ~1.0
        for t in self._trades_of(on):
            if "fill_px" in t:
                self.assertGreater(t["fill_px"], 50.0)

    def test_s0_liq_before_open_sl_and_uses_o_both_sides(self):
        ts = bars_n(8)
        # Two positions fill bar 0. Bar 1 open is a gap that liquidates the account on S0,
        # while one of them is also through SL. S0 must liquidate both at o, reason open_liq,
        # and must not rewrite S0 by doing SL first.
        ts0, ts1 = ts[0], ts[1]
        ohlc_a = flat_ohlc(ts, 100.0)
        ohlc_b = flat_ohlc(ts, 100.0)
        ohlc_a[ts0] = [100.0, 101.0, 99.5, 100.0]
        ohlc_b[ts0] = [100.0, 101.0, 99.5, 100.0]
        # Gap open far below. sl = 95. o=10 hits SL and also should liq the book.
        ohlc_a[ts1] = [10.0, 10.0, 1.0, 10.0]
        ohlc_b[ts1] = [10.0, 200.0, 1.0, 10.0]  # high must not be the liq fill
        raw = {INST_A: raw_inst(ts, ohlc_a), INST_B: raw_inst(ts, ohlc_b)}
        sp = spec([long_leg(risk_per_trade=20000.0), long_leg(risk_per_trade=4000.0)], cap=50000.0)
        cands = cands_at(ts0, [(0, INST_A, 100.0, False), (1, INST_B, 100.0, False)])
        ml = {INST_A: 10.0, INST_B: 10.0}
        # A gaps through SL; B open is not through SL. Combined mark-to-open must S0-liq both.
        ohlc_a[ts1] = [50.0, 50.0, 1.0, 50.0]
        ohlc_b[ts1] = [99.0, 200.0, 99.0, 99.0]
        raw = {INST_A: raw_inst(ts, ohlc_a), INST_B: raw_inst(ts, ohlc_b)}
        on = run_h1_open_sim(raw, ts, sp, None, cands, ml, h1_mode="open_h1_on")
        off = run_h1_open_sim(raw, ts, sp, None, cands, ml, h1_mode="open_h1_off")
        for mode, r in (("on", on), ("off", off)):
            xs = [t for t in self._trades_of(r) if t["xts"] == ts1]
            self.assertEqual(sorted(t["inst"] for t in xs), [INST_A, INST_B], mode)
            self.assertTrue(all(t["reason"] == "open_liq" for t in xs), (mode, xs))
            fills = {t["inst"]: t["fill_px"] for t in xs}
            self.assertAlmostEqual(fills[INST_A], 50.0 * (1.0 - 0.0003), places=9)
            self.assertAlmostEqual(fills[INST_B], 99.0 * (1.0 - 0.0003), places=9)
            self.assertNotIn("sl_gap_open", [t["reason"] for t in xs])

    def test_open_sl_short_uses_o_not_high(self):
        ts = bars_n(6)
        ohlc = flat_ohlc(ts, 100.0)
        ohlc[ts[0]] = [100.0, 100.5, 99.5, 100.0]
        # short sl = 105. Open 110 hits gap SL. High 200 must not be the fill.
        ohlc[ts[1]] = [110.0, 200.0, 100.0, 120.0]
        raw = {INST_A: raw_inst(ts, ohlc)}
        sp = spec([short_leg()])
        cands = cands_at(ts[0], [(0, INST_A, 100.0, False)])
        ml = {INST_A: 10.0}
        off = run_h1_open_sim(raw, ts, sp, None, cands, ml, h1_mode="open_h1_off")
        xs = [t for t in self._trades_of(off) if t["xts"] == ts[1]]
        self.assertEqual(len(xs), 1)
        self.assertEqual(xs[0]["reason"], "sl_gap_open")
        self.assertTrue(xs[0].get("open_phase"))
        self.assertAlmostEqual(xs[0]["fill_px"], 110.0 * (1.0 + 0.0003), places=9)

    def test_intent_sort_li_inst_ets(self):
        ts = bars_n(55)
        ohlc_a = flat_ohlc(ts, 99.0)
        ohlc_b = flat_ohlc(ts, 99.0)
        ohlc_a[ts[0]] = [100.0, 101.0, 99.5, 100.0]
        ohlc_b[ts[0]] = [100.0, 101.0, 99.5, 100.0]
        ohlc_a[ts[48]] = [99.0, 99.0, 99.0, 99.0]
        ohlc_b[ts[48]] = [99.0, 99.0, 99.0, 99.0]
        ohlc_a[ts[49]] = [98.0, 98.0, 98.0, 98.0]
        ohlc_b[ts[49]] = [97.0, 97.0, 97.0, 97.0]
        raw = {INST_A: raw_inst(ts, ohlc_a), INST_B: raw_inst(ts, ohlc_b)}
        # li 1 before li 0 would be wrong; A is li 0, B is li 1
        sp = spec([long_leg(), long_leg()])
        cands = cands_at(ts[0], [(0, INST_A, 100.0, False), (1, INST_B, 100.0, False)])
        ml = {INST_A: 10.0, INST_B: 10.0}
        on = run_h1_open_sim(raw, ts, sp, None, cands, ml, h1_mode="open_h1_on")
        fills = [ev for ev in on["h1_events"] if ev["kind"] == "h1_fill_e_open" and ev["t30"] == ts[49]]
        self.assertEqual([(ev["li"], ev["inst"]) for ev in fills], [(0, INST_A), (1, INST_B)])

    def test_later_funding_not_moved_to_open_unconfirmed_ts_unverified(self):
        ts = bars_n(55)
        ohlc = flat_ohlc(ts, 99.0)
        ohlc[ts[0]] = [100.0, 101.0, 99.5, 100.0]
        ohlc[ts[48]] = [99.0, 99.0, 99.0, 99.0]
        e = ts[49]
        ohlc[e] = [98.0, 98.0, 98.0, 98.0]
        fmap = {e: 0.01}
        raw = {INST_A: raw_inst(ts, ohlc, fmap=fmap)}
        sp = spec([long_leg()])
        cands = cands_at(ts[0], [(0, INST_A, 100.0, False)])
        ml = {INST_A: 10.0}
        # overlay says event ts is after E open: must not apply at open; parent later path may still see it
        ov_late = {INST_A: {e: e + 1}}
        on_late = run_h1_open_sim(raw, ts, sp, ov_late, cands, ml, h1_mode="open_h1_on")
        self.assertTrue(on_late["h1_result_acceptable"])
        h1 = [t for t in self._trades_of(on_late) if t["reason"] == "h1_late_unrl_le0"][0]
        # overlay missing while fmap has rate: unverifiable, no zero, no last_c
        ov_miss = {INST_A: {}}
        on_miss = run_h1_open_sim(raw, ts, sp, ov_miss, cands, ml, h1_mode="open_h1_on")
        self.assertFalse(on_miss["h1_result_acceptable"])
        self.assertTrue(any(w.get("why") == "ts_unconfirmed" for ev in on_miss["h1_unverified"] for w in ev["why"]))
        self.assertFalse(any(t["xts"] == e for t in self._trades_of(on_miss)))
        # confirmed due at E: applied before S0 / intent. Compare fund on the H1 trade vs late overlay.
        ov_due = {INST_A: {e: e}}
        on_due = run_h1_open_sim(raw, ts, sp, ov_due, cands, ml, h1_mode="open_h1_on")
        h1_due = [t for t in self._trades_of(on_due) if t["reason"] == "h1_late_unrl_le0"][0]
        self.assertLess(h1_due["fund"], h1["fund"])  # long pays positive rate; due path booked it at open

    def test_released_slot_not_used_before_exit_batch(self):
        # H4 signal on E. Open H1 exit must happen before the new resting order uses the slot.
        # Signal only when t % H4 == 0. Choose fill bar and E both H4-aligned. M30*49 is not H4.
        # Use start so that E is H4. ets = 0 is H4. E = 49*M30 = 24.5h, 49 even? 49*M30 % H4 = M30 != 0.
        # So put a second signal at a later H4 after E, and also one AT E by shifting start.
        # E index 49, (start + 49*M30) % H4 == 0 => start % H4 == M30. start = M30 works? M30 % H4 = M30.
        # Fill at start must also be H4 for the first cand. Can't have both start and E H4-aligned if E is +49 bars.
        # Test the slot rule at a later H4 bar F after E, plus an H4 bar that equals E by using W-age
        # from a fill that is H4, and making D/E via... E = D+M30, D = ets+48*M30, ets H4 => E not H4.
        # Contract is "finish exit batch before later new orders". Parent signals are step 3 of the
        # remaining path, which is after the open batch. Test: max_slots=1, H1 exits at E, next H4
        # after E can place a new pend. A signal during E must not be blocked as if the slot were still held,
        # AND must not be placed before the exit. Since E is not H4, place signal at next H4 after E
        # and also inject a cand at E anyway (engine ignores non-H4). Then check next H4 gets the slot.
        ts = bars_n(60)
        ohlc = flat_ohlc(ts, 99.0)
        ohlc[ts[0]] = [100.0, 101.0, 99.5, 100.0]
        ohlc[ts[48]] = [99.0, 99.0, 99.0, 99.0]
        ohlc[ts[49]] = [98.0, 98.0, 98.0, 98.0]
        for tbar in ts[50:]:
            ohlc[tbar] = [97.0, 97.5, 96.5, 97.0]
        raw = {INST_A: raw_inst(ts, ohlc)}
        sp = spec([long_leg(max_slots=1)])
        e = ts[49]
        next_h4 = next(t for t in ts if t > e and t % H4 == 0)
        sl_bar = next_h4 + M30
        if sl_bar in ohlc:
            ohlc[sl_bar] = [90.0, 90.0, 90.0, 90.0]
            raw = {INST_A: raw_inst(ts, ohlc)}
        cands = {
            ts[0]: [(0, 0, INST_A, 100.0, False)],
            next_h4: [(0, 0, INST_A, 97.0, False)],
        }
        ml = {INST_A: 10.0}
        on = run_h1_open_sim(raw, ts, sp, None, cands, ml, h1_mode="open_h1_on")
        self.assertTrue(any(t["reason"] == "h1_late_unrl_le0" and t["xts"] == e for t in self._trades_of(on)))
        # After H1 released the only slot, the next H4 cand can rest/fill. Parent still holding would block it.
        off = run_h1_open_sim(raw, ts, sp, None, cands, ml, h1_mode="open_h1_off")
        on_entries_after = [t for t in self._trades_of(on) if t["ets"] >= next_h4]
        off_entries_after = [t for t in self._trades_of(off) if t["ets"] >= next_h4]
        self.assertTrue(on_entries_after)
        self.assertFalse(off_entries_after)


    def test_ov_omitted_fmap_key_is_time_assumption_not_acceptable(self):
        # ov_raw_ts omitted does not prove fmap[t30] is the real event time.
        # Keep the diagnostic; do not judge the run complete-acceptable.
        # Isolated from 8h known-due: only 3 bars, fmap at bar 1.
        ts = bars_n(3)
        ohlc = flat_ohlc(ts, 100.0)
        ohlc[ts[0]] = [100.0, 101.0, 99.5, 100.0]
        ohlc[ts[1]] = [100.0, 100.0, 100.0, 100.0]
        fmap = {ts[1]: 0.01}
        raw = {INST_A: raw_inst(ts, ohlc, fmap=fmap)}
        sp = spec([long_leg()])
        cands = cands_at(ts[0], [(0, INST_A, 100.0, False)])
        ml = {INST_A: 10.0}
        for mode in ("open_h1_off", "open_h1_on"):
            r = run_h1_open_sim(raw, ts, sp, None, cands, ml, h1_mode=mode)
            self.assertFalse(r["h1_result_acceptable"], mode)
            whys = [w.get("why") for ev in r["h1_unverified"] for w in ev["why"]]
            self.assertIn("event_ts_assumed_fmap_key", whys, (mode, r["h1_unverified"]))
            # Diagnostic booking must not flip acceptable back to True.
            self.assertTrue(r["h1_result_acceptable"] is False)
        b = run_h1_open_sim(raw, ts, sp, None, cands, ml, h1_mode="baseline")
        p = parent(raw, ts, sp, cands, ml)
        self.assertEqual(p["final_eq_u"], b["final_eq_u"])

    def test_known_due_missing_fmap_keeps_gap_not_acceptable(self):
        # Known-due 8h bar while held, fmap missing. Not adding 0 is not completeness.
        ts = bars_n(18)
        ohlc = flat_ohlc(ts, 100.0)
        ohlc[ts[0]] = [100.0, 101.0, 99.5, 100.0]
        h8 = next(t for t in ts if t > ts[0] and t % H8 == 0)
        raw = {INST_A: raw_inst(ts, ohlc, fmap={})}
        sp = spec([long_leg()])
        cands = cands_at(ts[0], [(0, INST_A, 100.0, False)])
        ml = {INST_A: 10.0}
        for ov in (None, {INST_A: {}}):
            for mode in ("open_h1_off", "open_h1_on"):
                r = run_h1_open_sim(raw, ts, sp, ov, cands, ml, h1_mode=mode)
                self.assertFalse(r["h1_result_acceptable"], (ov is None, mode))
                whys = [w.get("why") for ev in r["h1_unverified"] for w in ev["why"]]
                self.assertIn("known_due_fmap_missing", whys, (ov is None, mode, r["h1_unverified"]))
                self.assertGreaterEqual(r["f_ev_miss_8h"], 1)
                self.assertEqual(r["real_fund_u"], 0.0)
                self.assertFalse(any(t["xts"] == h8 for t in self._trades_of(r)))

    def test_confirmed_mapping_listed_separately_can_be_acceptable(self):
        # Confirmed ov_raw_ts for the fmap key, and no known-due 8h hole in this window.
        # Listed separately from the two gap cases and from the original 11.
        ts = bars_n(3)
        ohlc = flat_ohlc(ts, 100.0)
        ohlc[ts[0]] = [100.0, 101.0, 99.5, 100.0]
        ohlc[ts[1]] = [100.0, 100.0, 100.0, 100.0]
        fmap = {ts[1]: 0.01}
        raw = {INST_A: raw_inst(ts, ohlc, fmap=fmap)}
        sp = spec([long_leg()])
        cands = cands_at(ts[0], [(0, INST_A, 100.0, False)])
        ml = {INST_A: 10.0}
        ov = {INST_A: {ts[1]: ts[1]}}
        off = run_h1_open_sim(raw, ts, sp, ov, cands, ml, h1_mode="open_h1_off")
        on = run_h1_open_sim(raw, ts, sp, ov, cands, ml, h1_mode="open_h1_on")
        self.assertTrue(off["h1_result_acceptable"])
        self.assertTrue(on["h1_result_acceptable"])
        self.assertEqual(off["h1_unverified"], [])
        self.assertLess(off["real_fund_u"], 0.0)
        # Same bars, ov omitted, must not be this confirmed case.
        on_none = run_h1_open_sim(raw, ts, sp, None, cands, ml, h1_mode="open_h1_on")
        self.assertFalse(on_none["h1_result_acceptable"])

    def _trades_of(self, r):
        # frozen return has counts not the list. We need the list. Patch: run_h1 stores in out if we add it.
        return r.get("trade_list") or []

if __name__ == "__main__":
    unittest.main()
