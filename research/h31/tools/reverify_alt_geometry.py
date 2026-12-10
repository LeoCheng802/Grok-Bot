"""PnL-free geometry re-verification of the v1 G5 'alt' fill-bar stop bias. Counts only; no exits, no PnL are computed.
Usage: python3 reverify_alt_geometry.py <path to run_h31_v1.py or run_h31_v2.py> <data-root> <out.json>"""
import sys, json, importlib.util, statistics
from pathlib import Path
rp, root, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3])
sys.path.insert(0, str(rp.parent))
spec = importlib.util.spec_from_file_location("runner", rp); R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
data = Path(root)
coins, _ = R.load_candles(data / R.REL_MANIFEST, data / R.REL_NPZ_ROOT)
fine, _ = R.load_fine_bars(data / R.REL_NPZ_ROOT, coins)
ticks, _ = R.load_ticks(data / R.REL_TICK_MANIFEST, coins)
elig, _ = R.load_causal_volume(data / R.REL_VOL_DB, coins)
funding, _ = R.load_funding(data / R.REL_FUND_DB, coins)
p0 = R.TRIALS[0]; sl = p0["sl"]
res = {"runner": rp.name, "p0": p0, "note": "geometry counts only; no exit simulation, no PnL"}
for w in ("IS", "OOS"):
    r = R.run_window(coins, fine, ticks, funding, elig, p0, w, simulate=False, want_alt=False)
    fills = [o for o in r["orders"] if o.get("filled")]
    c = dict(orders=len(r["orders"]), fills=len(fills), alt_open_beyond_stop=0, alt_open_or_hl_beyond_stop=0, alt_hl_only=0,
             alt_open_beyond_stop_long_p0=0, alt_open_beyond_stop_short_p0=0,
             p0_open_beyond_limit_gap=0, p0_open_beyond_own_stop=0, band_pct=[], invalid_band=sum(1 for o in r["orders"] if o.get("invalid_band")),
             p0_longs=0, p0_shorts=0, alt_hl_only_possible_post_entry=0)
    for o in fills:
        f = fine[o["inst_id"]]; j = o["j"]; side = o["side"]; P = o["P"]
        oj, hj, lj = float(f["o"][j]), float(f["h"][j]), float(f["l"][j])
        c["p0_longs" if side > 0 else "p0_shorts"] += 1
        c["band_pct"].append(o["d"] / o["O_E"] * 100)
        altside = -side
        slpx = P * (1 - altside * sl)
        o_trig = (oj <= slpx) if altside > 0 else (oj >= slpx)
        hl_trig = (lj <= slpx) if altside > 0 else (hj >= slpx)
        c["alt_open_beyond_stop"] += o_trig
        c["alt_open_or_hl_beyond_stop"] += (o_trig or hl_trig)
        if hl_trig and not o_trig: c["alt_hl_only"] += 1
        if o_trig: c["alt_open_beyond_stop_long_p0" if side > 0 else "alt_open_beyond_stop_short_p0"] += 1
        c["p0_open_beyond_limit_gap"] += (oj < P) if side > 0 else (oj > P)
        pslpx = P * (1 - side * sl)
        c["p0_open_beyond_own_stop"] += (oj <= pslpx) if side > 0 else (oj >= pslpx)
    bp = c.pop("band_pct"); c["band_pct_median"] = round(statistics.median(bp), 4)
    c["band_pct_gt_stop_share"] = round(sum(1 for x in bp if x > sl * 100) / len(bp), 4)
    n = c["fills"]
    c["alt_open_beyond_stop_pct"] = round(100 * c["alt_open_beyond_stop"] / n, 2)
    c["alt_open_or_hl_beyond_stop_pct"] = round(100 * c["alt_open_or_hl_beyond_stop"] / n, 2)
    c.pop("alt_hl_only_possible_post_entry")
    res[w] = c
out.write_text(json.dumps(res, indent=1) + "\n")
print(json.dumps(res, indent=1))
