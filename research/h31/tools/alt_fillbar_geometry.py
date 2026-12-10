"""PnL-free geometry counts for the G5 'alt' (direction control) position inside its fill bar j, for P0 fills on the frozen data.
No exit is simulated and no PnL is computed: only price levels of the fill bar are compared with the alt take-profit / stop levels.
Usage: python3 alt_fillbar_geometry.py <runner.py> <data-root> <out.json>
Post-fill facts used (P0 fill at limit price P; fill moment = first time price trades through the limit by one penetration unit):
  P0 long (alt short): low[j] and close[j] are certainly after the fill; high[j] may be before it.
  P0 short (alt long): high[j] and close[j] are certainly after the fill; low[j] may be before it."""
import sys, json, importlib.util, statistics
from pathlib import Path
rp, root, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3])
spec = importlib.util.spec_from_file_location("runner", rp); R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
coins, _ = R.load_candles(root / R.REL_MANIFEST, root / R.REL_NPZ_ROOT)
fine, _ = R.load_fine_bars(root / R.REL_NPZ_ROOT, coins)
ticks, _ = R.load_ticks(root / R.REL_TICK_MANIFEST, coins)
elig, _ = R.load_causal_volume(root / R.REL_VOL_DB, coins)
funding, _ = R.load_funding(root / R.REL_FUND_DB, coins)
p0 = R.TRIALS[0]; tp, sl = p0["tp"], p0["sl"]
KEYS = ["fills", "A_post_fill_extreme_reaches_alt_tp", "B_close_beyond_alt_stop", "A_and_B", "A_only", "B_only", "neither",
        "H_adverse_extreme_touches_stop_but_close_inside_unresolvable", "open_already_beyond_alt_stop_pre_fill_proof",
        "v1_stop_in_fill_bar_(hl)", "v1_false_stop_(hl_touch_but_close_inside)",
        "v2_B_next_open_worse_than_stop_price", "v2_B_next_open_equal_stop_price", "v2_B_next_open_back_inside_stop_not_taken_at_open", "v2_B_no_next_bar",
        "v2_A_only_take_profit_skipped"]
def new(): return {k: 0 for k in KEYS}
res = {"runner": rp.name, "p0": p0, "note": "geometry counts only; no exit simulation, no PnL", "gap_excess_pct_of_price_samples": {}}
for w in ("IS", "OOS"):
    r = R.run_window(coins, fine, ticks, funding, elig, p0, w, simulate=False, want_alt=False)
    cnt = {"P0_LONG_alt_short": new(), "P0_SHORT_alt_long": new()}; excess = []
    for o in r["orders"]:
        if not o.get("filled"): continue
        f = fine[o["inst_id"]]; j = o["j"]; s = o["side"]; P = o["P"]; tick = ticks[o["inst_id"]]
        i0 = int(R.np.searchsorted(f["ts"], o["E"], side="left")); i_end = int(R.np.searchsorted(f["ts"], o["E"] + R.DAY_MS, side="left"))
        oj, hj, lj, cj = (float(f[k][j]) for k in ("o", "h", "l", "c"))
        a = -s
        if a > 0:   # alt long (P0 short): TP above, stop below; post-fill extreme = high
            tp_px = R.ceil_tick(P * (1 + tp), tick); pt = R.pen_unit(tp_px, tick); slpx = P * (1 - sl)
            A = hj >= tp_px + pt; B = cj <= slpx; Hh = lj <= slpx; Oo = oj <= slpx
        else:       # alt short (P0 long): TP below, stop above; post-fill extreme = low
            tp_px = R.floor_tick(P * (1 - tp), tick); pt = R.pen_unit(tp_px, tick); slpx = P * (1 + sl)
            A = lj <= tp_px - pt; B = cj >= slpx; Hh = hj >= slpx; Oo = oj >= slpx
        c = cnt["P0_LONG_alt_short" if s > 0 else "P0_SHORT_alt_long"]
        c["fills"] += 1; c["A_post_fill_extreme_reaches_alt_tp"] += A; c["B_close_beyond_alt_stop"] += B
        c["A_and_B"] += (A and B); c["A_only"] += (A and not B); c["B_only"] += (B and not A); c["neither"] += (not A and not B)
        c["H_adverse_extreme_touches_stop_but_close_inside_unresolvable"] += (Hh and not B)
        c["open_already_beyond_alt_stop_pre_fill_proof"] += Oo
        c["v1_stop_in_fill_bar_(hl)"] += Hh; c["v1_false_stop_(hl_touch_but_close_inside)"] += (Hh and not B)
        c["v2_A_only_take_profit_skipped"] += (A and not B)
        if B:
            if j + 1 >= i_end: c["v2_B_no_next_bar"] += 1
            else:
                on = float(f["o"][j + 1])
                worse = on > slpx if a < 0 else on < slpx
                eq = on == slpx
                inside = on < slpx if a < 0 else on > slpx
                c["v2_B_next_open_worse_than_stop_price"] += worse; c["v2_B_next_open_equal_stop_price"] += eq
                c["v2_B_next_open_back_inside_stop_not_taken_at_open"] += inside
                if worse: excess.append(abs(on - slpx) / P * 100)
    tot = new()
    for c in cnt.values():
        for k in KEYS: tot[k] += c[k]
    cnt["TOTAL"] = tot
    for c in cnt.values():
        n = c["fills"]
        c["pct_of_fills"] = {k: round(100 * c[k] / n, 2) if n else None for k in KEYS if k != "fills"}
    res[w] = cnt
    res["gap_excess_pct_of_price_samples"][w] = ({"n": len(excess), "median": round(statistics.median(excess), 3), "p90": round(sorted(excess)[int(0.9 * (len(excess) - 1))], 3), "max": round(max(excess), 3)} if excess else {"n": 0})
out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
for w in ("IS", "OOS"):
    for k, c in res[w].items():
        print(w, k, {kk: c[kk] for kk in KEYS})
print(res["gap_excess_pct_of_price_samples"])
