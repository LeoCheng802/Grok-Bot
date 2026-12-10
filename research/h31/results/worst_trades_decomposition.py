"""Decompose the worst P0 trades from the archived orders CSV (stdlib only). Costs: maker 2x = 4 bp/side, taker 2x = 16 bp/side (tp exits are maker, stops/timeouts taker).
Reproduces the OOS 2x net exactly (sum check at the end)."""
import csv, sys
from pathlib import Path
rows = [r for r in csv.DictReader(open(Path(__file__).with_name("H31_v3_results_p0_orders.csv"))) if r["filled"] == "1"]
res = []
for r in rows:
    q, e, x = float(r["qty"]), float(r["entry_px"]), float(r["exit_px"]); s = 1 if r["side"] == "LONG" else -1
    pg = s * (x - e) * q; fu = float(r["funding"]); cost = q * e * 4e-4 + q * x * (4 if r["reason"] == "tp" else 16) * 1e-4
    res.append((pg + fu - cost, pg, fu, cost, r))
print("OOS worst 4 (net_2x, price_gross, funding, cost_2x):")
for n, pg, fu, c, r in sorted([t for t in res if t[4]["window"] == "OOS"], key=lambda t: t[0])[:4]:
    print(r["event_utc"], r["inst_id"], r["side"], r["reason"], round(n, 2), round(pg, 2), round(fu, 2), round(c, 2), "fill", r["fill_bar_utc"], "exit", r["exit_utc"])
print("OOS fills with band_d/open > 30%:")
for n, pg, fu, c, r in res:
    mid = (float(r["buy_limit"]) + float(r["sell_limit"])) / 2
    if float(r["band_d"]) / mid > 0.30: print(r["window"], r["event_utc"], r["inst_id"], r["side"], r["reason"], round(n, 2), round(pg, 2), round(fu, 2), round(c, 2))
for w in ("IS", "OOS"): print(w, "sum net_2x", round(sum(t[0] for t in res if t[4]["window"] == w), 4))
