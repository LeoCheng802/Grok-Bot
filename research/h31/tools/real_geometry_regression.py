"""PnL-free regression on the frozen real data: v1 and v2 must produce identical P0/N1-N6 order lists (simulate=False: fill geometry only)."""
import sys, importlib.util, json
from pathlib import Path
root = Path(sys.argv[1]); v1p = Path(sys.argv[2]); v2p = Path(sys.argv[3])
def load(p):
    s = importlib.util.spec_from_file_location("m_" + p.stem, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
res = {}
worlds = []
for p in (v1p, v2p):
    m = load(p)
    coins, _ = m.load_candles(root / m.REL_MANIFEST, root / m.REL_NPZ_ROOT)
    fine, _ = m.load_fine_bars(root / m.REL_NPZ_ROOT, coins); ticks, _ = m.load_ticks(root / m.REL_TICK_MANIFEST, coins)
    elig, _ = m.load_causal_volume(root / m.REL_VOL_DB, coins); fnd, _ = m.load_funding(root / m.REL_FUND_DB, coins)
    worlds.append((m, coins, fine, ticks, elig, fnd))
ok = True; n = 0
for cfg in worlds[0][0].TRIALS:
    for w in ("IS", "OOS"):
        rs = [m.run_window(c, f, t, fd, e, cfg, w, False, want_alt=False) for (m, c, f, t, e, fd) in worlds]
        same = rs[0]["orders"] == rs[1]["orders"] and rs[0]["days"] == rs[1]["days"]
        ok &= same; n += len(rs[0]["orders"])
        res[f"{cfg['id']}_{w}"] = {"orders": len(rs[0]["orders"]), "identical": same}
res["all_identical"] = ok; res["orders_compared"] = n
print(json.dumps(res, indent=1))
sys.exit(0 if ok else 1)
