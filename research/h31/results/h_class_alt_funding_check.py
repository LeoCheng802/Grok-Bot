"""Audit-side check of Gemini's disclosure item 1 (residual H-class alt funding). Usage: python3 h_class_alt_funding_check.py <run_h31_v3.py> <data-root> <out.json>
Uses the locked runner's own functions on the frozen data. H class (price geometry): the fill bar's non-post-fill extreme touched the alt stop, the close is back inside the stop.
  narrow = H and neither the post-fill TP (A) nor the close-beyond-stop (B) resolves the fill bar (the alt continues to bar j+1)
  broad  = H and not B (includes the cases where A resolves the fill bar)
Reports counts, the sum of the alt trades' funding, and the alt exits that are 'sl_gap'."""
import sys, json, importlib.util
from pathlib import Path
rp, root, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3])
spec = importlib.util.spec_from_file_location("runner", rp); R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
coins, _ = R.load_candles(root / R.REL_MANIFEST, root / R.REL_NPZ_ROOT); fine, _ = R.load_fine_bars(root / R.REL_NPZ_ROOT, coins)
ticks, _ = R.load_ticks(root / R.REL_TICK_MANIFEST, coins); elig, _ = R.load_causal_volume(root / R.REL_VOL_DB, coins); funding, _ = R.load_funding(root / R.REL_FUND_DB, coins)
p0 = R.TRIALS[0]; tp, sl = p0["tp"], p0["sl"]; res = {}
for w in ("IS", "OOS"):
    r = R.run_window(coins, fine, ticks, funding, elig, p0, w, True, want_alt=True)
    c = {"narrow_count": 0, "narrow_alt_funding_usdt": 0.0, "broad_count": 0, "broad_alt_funding_usdt": 0.0, "narrow_alt_sl_gap": 0, "broad_alt_sl_gap": 0, "narrow_alt_sl_gap_excess_usdt": 0.0}
    for o in r["orders"]:
        if not o.get("trade"): continue
        f = fine[o["inst_id"]]; j = o["j"]; P = o["P"]; a = -o["side"]; tick = ticks[o["inst_id"]]
        hj, lj, cj = (float(f[x][j]) for x in ("h", "l", "c"))
        if a > 0: tpx = R.ceil_tick(P * (1 + tp), tick); pt = R.pen_unit(tpx, tick); slpx = P * (1 - sl); A = hj >= tpx + pt; B = cj <= slpx; H = lj <= slpx
        else: tpx = R.floor_tick(P * (1 - tp), tick); pt = R.pen_unit(tpx, tick); slpx = P * (1 + sl); A = lj <= tpx - pt; B = cj >= slpx; H = hj >= slpx
        alt = o["alt"]
        if H and not B:
            c["broad_count"] += 1; c["broad_alt_funding_usdt"] += alt["funding"]; c["broad_alt_sl_gap"] += alt["reason"] == "sl_gap"
        if H and not A and not B:
            c["narrow_count"] += 1; c["narrow_alt_funding_usdt"] += alt["funding"]; c["narrow_alt_sl_gap"] += alt["reason"] == "sl_gap"
            if alt["reason"] == "sl_gap":
                q = alt["qty"]; c["narrow_alt_sl_gap_excess_usdt"] += abs(alt["exit_px"] - alt["sl_px"]) * q
    for k in ("narrow_alt_funding_usdt", "broad_alt_funding_usdt", "narrow_alt_sl_gap_excess_usdt"): c[k] = round(c[k], 4)
    res[w] = c
out.write_text(json.dumps(res, indent=1) + "\n"); print(json.dumps(res, indent=1))
