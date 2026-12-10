"""Zero-PnL geometry / exit-reason counts for the H31 v3 lock addendum (response to execution 7570537556 and order review 7570532752).
Only exit reasons, bar indices and same-bar flags are read. No PnL value is computed, printed or stored.
For every P0 fill (frozen data, IS / OOS) the exit of the P0 position and of the hypothetical opposite-direction 'alt' position
is simulated with the v3 runner's own sim_exit (P0: default; alt: alt_post_fill_only=True). Counts (from bar j+1 onward):
  same_bar_tp_and_sl_resolved_as_stop : exit reason 'sl' in a bar k >= j+1 whose bar also reached the TP (stop-first rule)
  sl_gap_at_j1_open                  : exit reason 'sl_gap' at the open of bar j+1
  sl_gap_any_from_j1                 : exit reason 'sl_gap' in any bar k >= j+1
Also the residual class H (fill bar: the other extreme touched the alt stop but the close is back inside, and the fill bar did not
resolve the alt by A/B) and, among H, the ones that exit at the j+1 open with sl_gap.
Usage: python3 later_bar_same_bar_tpsl_counts.py <runner.py> <data-root> <out.json>"""
import sys, json, importlib.util
from pathlib import Path
rp, root, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3])
spec = importlib.util.spec_from_file_location("runner", rp); R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
coins, _ = R.load_candles(root / R.REL_MANIFEST, root / R.REL_NPZ_ROOT)
fine, _ = R.load_fine_bars(root / R.REL_NPZ_ROOT, coins)
ticks, _ = R.load_ticks(root / R.REL_TICK_MANIFEST, coins)
elig, _ = R.load_causal_volume(root / R.REL_VOL_DB, coins)
funding, _ = R.load_funding(root / R.REL_FUND_DB, coins)
p0 = R.TRIALS[0]; tp, sl = p0["tp"], p0["sl"]

def classify(f, j, ex, i_end):
    """category of one simulated position, using only reason / bar index / same-bar flag"""
    k = ex["exit_bar"]; later = k > j
    return {"exit_in_fill_bar": not later,
            "same_bar_tp_and_sl_resolved_as_stop": bool(later and ex["reason"] == "sl" and ex["same_bar_tp_sl"]),
            "stop_only_same_bar": bool(later and ex["reason"] == "sl" and not ex["same_bar_tp_sl"]),
            "sl_gap_at_j1_open": bool(ex["reason"] == "sl_gap" and k == j + 1),
            "sl_gap_any_from_j1": bool(later and ex["reason"] == "sl_gap"),
            "tp_from_j1": bool(later and ex["reason"] == "tp"),
            "timeout_or_data_end": bool(ex["reason"] in ("timeout", "data_end"))}

KEYS = ["fills", "exit_in_fill_bar", "reached_j1", "same_bar_tp_and_sl_resolved_as_stop", "stop_only_same_bar", "sl_gap_at_j1_open",
        "sl_gap_any_from_j1", "tp_from_j1", "timeout_or_data_end"]
def new(): return {k: 0 for k in KEYS}
def add(c, cl):
    c["fills"] += 1
    for k in KEYS[1:]:
        if k == "reached_j1": continue
        c[k] += cl[k]
    c["reached_j1"] += (not cl["exit_in_fill_bar"])

res = {"runner": rp.name, "note": "exit-reason / geometry counts only; no PnL computed, printed or stored", "windows": {}}
for w in ("IS", "OOS"):
    r = R.run_window(coins, fine, ticks, funding, elig, p0, w, simulate=False, want_alt=False)
    grp = {g: {"P0": new(), "alt": new()} for g in ("TOTAL", "P0_LONG_alt_short", "P0_SHORT_alt_long")}
    pair = {"same_alt_only": 0, "same_p0_only": 0, "same_both": 0, "same_neither": 0}
    H = {"H_touch_but_close_inside": 0, "H_class_fills": 0, "H_alt_continues_after_fill_bar": 0, "H_alt_sl_gap_at_j1_open": 0, "H_alt_sl_gap_any_from_j1": 0}
    for o in r["orders"]:
        if not o.get("filled"): continue
        f = fine[o["inst_id"]]; j = o["j"]; s = o["side"]; P = o["P"]; tick = ticks[o["inst_id"]]
        i_end = int(R.np.searchsorted(f["ts"], o["E"] + R.DAY_MS, side="left"))
        ex_p0 = R.sim_exit(f, j, s, P, tp, sl, tick, i_end, o["E"] + R.DAY_MS)
        ex_alt = R.sim_exit(f, j, -s, P, tp, sl, tick, i_end, o["E"] + R.DAY_MS, alt_post_fill_only=True)
        cp, ca = classify(f, j, ex_p0, i_end), classify(f, j, ex_alt, i_end)
        g = "P0_LONG_alt_short" if s > 0 else "P0_SHORT_alt_long"
        for gg in ("TOTAL", g):
            add(grp[gg]["P0"], cp); add(grp[gg]["alt"], ca)
        a_, b_ = ca["same_bar_tp_and_sl_resolved_as_stop"], cp["same_bar_tp_and_sl_resolved_as_stop"]
        pair["same_both" if (a_ and b_) else "same_alt_only" if a_ else "same_p0_only" if b_ else "same_neither"] += 1
        # residual class H on the alt side (fill bar only, price levels)
        a = -s
        hj, lj, cj = (float(f[x][j]) for x in ("h", "l", "c"))
        if a > 0:   # alt long
            tpx = R.ceil_tick(P * (1 + tp), tick); pt = R.pen_unit(tpx, tick); slpx = P * (1 - sl)
            A = hj >= tpx + pt; B = cj <= slpx; Hx = lj <= slpx
        else:       # alt short
            tpx = R.floor_tick(P * (1 - tp), tick); pt = R.pen_unit(tpx, tick); slpx = P * (1 + sl)
            A = lj <= tpx - pt; B = cj >= slpx; Hx = hj >= slpx
        if Hx and not B:
            H["H_touch_but_close_inside"] += 1
        if Hx and not A and not B:
            H["H_class_fills"] += 1
            H["H_alt_continues_after_fill_bar"] += (not ca["exit_in_fill_bar"])
            H["H_alt_sl_gap_at_j1_open"] += ca["sl_gap_at_j1_open"]
            H["H_alt_sl_gap_any_from_j1"] += ca["sl_gap_any_from_j1"]
    res["windows"][w] = {"groups": grp, "same_bar_tp_and_sl_pairing_of_the_same_fill": pair, "residual_H_class_alt": H}
out.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
print(json.dumps({w: {"P0": res["windows"][w]["groups"]["TOTAL"]["P0"], "alt": res["windows"][w]["groups"]["TOTAL"]["alt"],
                      "pair": res["windows"][w]["same_bar_tp_and_sl_pairing_of_the_same_fill"], "H": res["windows"][w]["residual_H_class_alt"]}
                  for w in ("IS", "OOS")}, indent=1))
