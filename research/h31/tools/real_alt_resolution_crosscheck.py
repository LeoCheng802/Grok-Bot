"""Real-data cross-check (counts only, nothing else is printed or stored): the v3 runner's alt fill-bar exits must equal the geometry counts A / B / A_and_B
of tools/alt_fillbar_geometry.py. Only exit-reason counts are read; no PnL value is printed."""
import sys, json, importlib.util
from pathlib import Path
rp, root = Path(sys.argv[1]).resolve(), Path(sys.argv[2]); geo = json.loads(Path(sys.argv[3]).read_text()); out = Path(sys.argv[4])
spec = importlib.util.spec_from_file_location("runner", rp); R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
coins, _ = R.load_candles(root / R.REL_MANIFEST, root / R.REL_NPZ_ROOT); fine, _ = R.load_fine_bars(root / R.REL_NPZ_ROOT, coins)
ticks, _ = R.load_ticks(root / R.REL_TICK_MANIFEST, coins); elig, _ = R.load_causal_volume(root / R.REL_VOL_DB, coins); funding, _ = R.load_funding(root / R.REL_FUND_DB, coins)
res = {}; ok = True
for w in ("IS", "OOS"):
    r = R.run_window(coins, fine, ticks, funding, elig, R.TRIALS[0], w, True, want_alt=True)
    alts = [o["alt"] for o in r["orders"] if o.get("alt")]
    inb = lambda t: t["exit_ts"] == t["fill_bar_ts"] + R.M30_MS
    c = {"alts": len(alts), "tp_in_fill_bar": sum(1 for t in alts if t["reason"] == "tp" and inb(t)),
         "tp_in_fill_bar_and_close_beyond_stop": sum(1 for t in alts if t["reason"] == "tp" and inb(t) and t["same_bar_tp_sl"]),
         "sl_fill_bar_close_beyond_stop": sum(1 for t in alts if t["reason"] == "sl_fill_bar"),
         "sl_gap_at_next_open": sum(1 for t in alts if t["reason"] == "sl_gap" and inb(t))}
    g = geo[w]["TOTAL"]
    c["geometry_match"] = (c["alts"] == g["fills"] and c["tp_in_fill_bar"] == g["A_post_fill_extreme_reaches_alt_tp"] and c["tp_in_fill_bar_and_close_beyond_stop"] == g["A_and_B"]
                           and c["sl_fill_bar_close_beyond_stop"] == g["B_only"])
    ok &= c["geometry_match"]; res[w] = c
res["all_match"] = ok
out.write_text(json.dumps(res, indent=1) + "\n"); print(json.dumps(res, indent=1)); sys.exit(0 if ok else 1)
