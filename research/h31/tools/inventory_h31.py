"""H31 v1 data inventory (PnL-free): which bar sizes exist in the frozen H24-H30 inputs, coverage per coin and window,
30m gaps, tick metadata, trades/order-book availability. Reads only; computes no returns and no PnL."""
import json, sys, hashlib, sqlite3, datetime as dt
from collections import Counter
from pathlib import Path
import numpy as np
npz_root = Path(sys.argv[1]); man = Path(sys.argv[2]); cache_man = Path(sys.argv[3]); vol_db = Path(sys.argv[4]); out = Path(sys.argv[5])
ms = lambda y, m, d: int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp() * 1000)
W = {"IS": (ms(2023, 4, 1), ms(2025, 1, 1)), "OOS": (ms(2025, 1, 1), ms(2026, 11, 26))}
M30 = 1_800_000
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
m = json.loads(man.read_text()); cm = json.loads(cache_man.read_text())
keys = Counter(); per = {}; tick_align = []
for f in m["files"]:
    z = np.load(npz_root / f["filename"]); inst = f["filename"][:-4]
    keys.update(z.files)
    ts = z["ts30"].astype(np.int64); o = z["ohlc30"]
    rec = {"n30_total": int(ts.size), "first30": int(ts[0]) if ts.size else None, "last30": int(ts[-1]) if ts.size else None,
           "n1h_total": int(z["ts1"].size), "n4h_total": int(z["ts4"].size)}
    tick = float(cm["symbols"].get(inst, {}).get("spec", {}).get("tickSz", "nan"))
    rec["tickSz_current"] = tick
    for w, (a, b) in W.items():
        sel = (ts >= a) & (ts < b); t = ts[sel]
        if t.size == 0:
            rec[w] = {"bars": 0}; continue
        span = int((t[-1] - t[0]) // M30) + 1
        gaps = np.diff(t) // M30 - 1
        rec[w] = {"bars": int(t.size), "first": int(t[0]), "last": int(t[-1]), "expected_bars_first_to_last": span,
                  "missing_bars": int(span - t.size), "coverage": round(t.size / span, 6),
                  "gap_events": int(np.sum(gaps > 0)), "max_gap_bars": int(gaps.max()) if gaps.size else 0,
                  "flat_bars_h_eq_l": int(np.sum(o[sel][:, 1] == o[sel][:, 2]))}
        if tick > 0 and t.size:
            px = o[sel][:, 3]; q = px / tick
            tick_align.append((inst, w, float(np.mean(np.abs(q - np.round(q)) < 1e-6))))
    per[inst] = rec
def agg(w):
    rows = [r[w] for r in per.values() if r[w].get("bars")]
    cov = [r["coverage"] for r in rows]
    return {"coins_with_30m_bars": len(rows), "total_bars": sum(r["bars"] for r in rows),
            "total_missing_bars_inside_span": sum(r["missing_bars"] for r in rows),
            "coverage_min": min(cov), "coverage_p05": float(np.percentile(cov, 5)), "coverage_median": float(np.median(cov)),
            "coins_coverage_lt_0_99": sorted(k for k, r in per.items() if r[w].get("bars") and r[w]["coverage"] < 0.99),
            "coins_max_gap_ge_4_bars": sorted(k for k, r in per.items() if r[w].get("bars") and r[w]["max_gap_bars"] >= 4),
            "flat_bars_share": sum(r["flat_bars_h_eq_l"] for r in rows) / max(1, sum(r["bars"] for r in rows))}
ta = {w: [x[2] for x in tick_align if x[1] == w] for w in W}
res = {"schema": "h31_v1_data_inventory", "pnl_free": True,
       "inputs_sha256": {"npz_manifest": sha(man), "cache_v3_manifest": sha(cache_man), "vol4h_db": sha(vol_db)},
       "npz_array_keys_seen": dict(keys),
       "bar_sizes_available": {"30m": "ts30/ohlc30 (OHLC, no volume)", "1H": "ts1/ohlc1 (OHLC, no volume)", "4H": "ts4/ohlc4 (OHLC)",
                               "1D": "built from 4H (H26 load_candles)", "4H quote turnover": "vol4h sqlite (vol_ccy_quote)"},
       "bar_sizes_absent": ["1m", "5m", "15m"], "trades_or_orderbook_in_frozen_inputs": False,
       "cache_v3_manifest_meta": {k: cm[k] for k in ("version", "built_at_taipei", "source_cutoff_taipei", "symbol_count", "total_30m_bars", "total_4h_bars")},
       "window_summary": {w: agg(w) for w in W},
       "tick_alignment_of_30m_closes_to_current_tickSz": {w: {"coins": len(v), "median_share_aligned": float(np.median(v)) if v else None,
                                                             "p05_share_aligned": float(np.percentile(v, 5)) if v else None,
                                                             "coins_share_lt_0_9": sorted(x[0] for x in tick_align if x[1] == w and x[2] < 0.9)} for w, v in ta.items()},
       "per_coin": per}
out.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
s = res["window_summary"]; print(json.dumps({w: {k: v for k, v in s[w].items() if not isinstance(v, list)} | {"n_lt099": len(s[w]["coins_coverage_lt_0_99"]), "n_gap4": len(s[w]["coins_max_gap_ge_4_bars"])} for w in s}, indent=1))
print(json.dumps(res["tick_alignment_of_30m_closes_to_current_tickSz"]["IS"] | {"coins_share_lt_0_9": len(res["tick_alignment_of_30m_closes_to_current_tickSz"]["IS"]["coins_share_lt_0_9"])}))
print(json.dumps(res["tick_alignment_of_30m_closes_to_current_tickSz"]["OOS"] | {"coins_share_lt_0_9": len(res["tick_alignment_of_30m_closes_to_current_tickSz"]["OOS"]["coins_share_lt_0_9"])}))
print(res["npz_array_keys_seen"])
