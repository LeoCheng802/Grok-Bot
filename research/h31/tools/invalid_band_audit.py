"""PnL-free audit of invalid_band orders (L <= 0) and of the 1D-vs-30m price scale on the frozen data.
Usage: python3 invalid_band_audit.py <runner.py> <data-root> <out.json>"""
import sys, json, importlib.util
from pathlib import Path
import numpy as np
rp, root, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3])
spec = importlib.util.spec_from_file_location("runner", rp); R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
coins, _ = R.load_candles(root / R.REL_MANIFEST, root / R.REL_NPZ_ROOT)
fine, _ = R.load_fine_bars(root / R.REL_NPZ_ROOT, coins)
ticks, _ = R.load_ticks(root / R.REL_TICK_MANIFEST, coins)
elig, _ = R.load_causal_volume(root / R.REL_VOL_DB, coins)
funding, _ = R.load_funding(root / R.REL_FUND_DB, coins)
p0 = R.TRIALS[0]; DAY = R.DAY_MS; M30 = R.M30_MS
def day(ts): return R.d2s(ts)[:10]
def pct(a, q): return round(float(np.percentile(a, q)), 4)
def scale_check(inst, E):
    """Max relative mismatch between the 1D bars and the 30m bars (same npz) over the 14 days before E (aggregate O,H,L,C of the 48 x 30m bars)."""
    c = coins[inst]; f = fine[inst]; worst = 0.0; n = 0
    for k in range(1, 15):
        t = E - k * DAY; i = c["idx"].get(t)
        if i is None: continue
        a = int(np.searchsorted(f["ts"], t)); b = int(np.searchsorted(f["ts"], t + DAY))
        if b - a != 48: continue
        o30, h30, l30, c30 = float(f["o"][a]), float(f["h"][a:b].max()), float(f["l"][a:b].min()), float(f["c"][b - 1])
        for x30, x1d in ((o30, c["O"][i]), (h30, c["H"][i]), (l30, c["L"][i]), (c30, c["C"][i])):
            worst = max(worst, abs(x30 / float(x1d) - 1.0))
        n += 1
    return {"days_compared": n, "max_rel_mismatch_1d_vs_30m": round(worst, 6)}
res = {"runner": rp.name, "note": "price geometry only; no exits, no PnL"}
for w in ("IS", "OOS"):
    r = R.run_window(coins, fine, ticks, funding, elig, p0, w, simulate=False, want_alt=False)
    orders = r["orders"]; inv = [o for o in orders if o.get("invalid_band")]
    dpct = np.asarray([100 * o["d"] / o["O_E"] for o in orders])
    ratios_o = []; ratios_c = []
    for o in orders:
        c = coins[o["inst_id"]]; i = c["idx"].get(o["E"]); im1 = c["idx"].get(o["E"] - DAY)
        if i is not None: ratios_o.append(float(c["O"][i]) / o["O_E"])
        if im1 is not None: ratios_c.append(float(c["C"][im1]) / o["O_E"])
    ro, rc = np.asarray(ratios_o), np.asarray(ratios_c)
    rows = []
    for o in sorted(inv, key=lambda x: (x["inst_id"], x["E"])):
        c = coins[o["inst_id"]]; im1 = c["idx"][o["E"] - DAY]; i = c["idx"].get(o["E"])
        trs = []
        for q in range(im1 - 13, im1 + 1):
            pc = float(c["C"][q - 1]) if q > 0 else None
            trs.append(max(float(c["H"][q]) - float(c["L"][q]), abs(float(c["H"][q]) - pc) if pc else 0, abs(float(c["L"][q]) - pc) if pc else 0))
        rows.append({"inst_id": o["inst_id"], "date_utc": day(o["E"]), "O_E_30m_open": o["O_E"], "atr14_1d": o["atr"], "d_0_5_atr": o["d"], "d_over_O_E_pct": round(100 * o["d"] / o["O_E"], 2),
                     "atr_over_O_E": round(o["atr"] / o["O_E"], 3),
                     "1d_open_E": float(c["O"][i]) if i is not None else None, "1d_close_E_minus_1": float(c["C"][im1]),
                     "ratio_1d_open_E_over_30m_O_E": round(float(c["O"][i]) / o["O_E"], 6) if i is not None else None,
                     "ratio_1d_close_prev_over_30m_O_E": round(float(c["C"][im1]) / o["O_E"], 4),
                     "max_tr_in_atr_window_over_O_E": round(max(trs) / o["O_E"], 3), "tr_days_gt_O_E": int(sum(1 for t_ in trs if t_ > o["O_E"])),
                     "1d_min_low_max_high_in_atr_window": [float(min(c["L"][im1 - 13:im1 + 1])), float(max(c["H"][im1 - 13:im1 + 1]))],
                     "first_1d_bar_date_utc": day(int(c["ts"][0])), "days_since_first_1d_bar": int((o["E"] - int(c["ts"][0])) // DAY),
                     "adv7_usdt": round(o["adv7"]), "scale_check_14d": scale_check(o["inst_id"], o["E"])})
    sc = [scale_check(o["inst_id"], o["E"]) for o in orders[:: max(1, len(orders) // 400)]]
    res[w] = {"orders": len(orders), "invalid_band_orders": len(inv), "invalid_distinct_coins": sorted({o["inst_id"] for o in inv}),
              "invalid_by_coin_count": {k: sum(1 for o in inv if o["inst_id"] == k) for k in sorted({o["inst_id"] for o in inv})},
              "d_over_O_E_pct_all_orders": {"p50": pct(dpct, 50), "p95": pct(dpct, 95), "p99": pct(dpct, 99), "max": round(float(dpct.max()), 2),
                                             "share_gt_30pct": round(float((dpct > 30).mean()), 5), "count_gt_30pct": int((dpct > 30).sum()),
                                             "share_ge_100pct_invalid": round(float((dpct >= 100).mean()), 5)},
              "p0_fills_with_d_over_O_E_gt_30pct": sum(1 for o in orders if o.get("filled") and 100 * o["d"] / o["O_E"] > 30), "p0_fills_total": sum(1 for o in orders if o.get("filled")),
              "orders_gt_30pct_distinct_coins": sorted({o["inst_id"] for o in orders if 100 * o["d"] / o["O_E"] > 30}),
              "orders_gt_30pct": sorted({(o["inst_id"], day(o["E"]), round(100 * o["d"] / o["O_E"], 1)) for o in orders if 100 * o["d"] / o["O_E"] > 30}),
              "ratio_1d_open_E_over_30m_O_E_all_orders": {"n": int(ro.size), "min": round(float(ro.min()), 8), "p01": pct(ro, 1), "p99": pct(ro, 99), "max": round(float(ro.max()), 8), "share_not_equal_to_1_at_1e-9": round(float((np.abs(ro - 1) > 1e-9).mean()), 5)},
              "ratio_1d_prev_close_over_30m_O_E_all_orders": {"n": int(rc.size), "min": pct(rc, 0), "p01": pct(rc, 1), "p50": pct(rc, 50), "p99": pct(rc, 99), "max": pct(rc, 100)},
              "scale_check_sample_all_orders": {"orders_sampled": len(sc), "max_rel_mismatch_1d_vs_30m": max(x["max_rel_mismatch_1d_vs_30m"] for x in sc)},
              "invalid_rows": rows}
out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
for w in ("IS", "OOS"):
    x = res[w]; print(w, x["orders"], x["invalid_band_orders"], x["invalid_by_coin_count"]); print(" d%", x["d_over_O_E_pct_all_orders"]); print(" ratio_open", x["ratio_1d_open_E_over_30m_O_E_all_orders"]); print(" ratio_prevclose", x["ratio_1d_prev_close_over_30m_O_E_all_orders"]); print(" scale", x["scale_check_sample_all_orders"])
    print(" >30%:", x["orders_gt_30pct"][:60])
for r in res["OOS"]["invalid_rows"]: print(r["inst_id"], r["date_utc"], r["O_E_30m_open"], round(r["atr14_1d"], 6), r["d_over_O_E_pct"], r["ratio_1d_open_E_over_30m_O_E"], r["ratio_1d_close_prev_over_30m_O_E"], r["max_tr_in_atr_window_over_O_E"], r["tr_days_gt_O_E"], r["days_since_first_1d_bar"], r["scale_check_14d"])
