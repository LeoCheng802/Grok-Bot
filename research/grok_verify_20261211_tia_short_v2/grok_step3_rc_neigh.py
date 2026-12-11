# Grok Bot 步驟3：公平隨機對照（2x 成本、各 100 次）＋小鄰域敏感度（只報告，不據此挑參數）
import os, sys, json, time
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grok_common as G
r3, v2 = G.r3, G.v2
HERE = G.HERE; S = r3.SPLITS
t0 = time.time()
symbols, btc_regime = r3.load_dataset()
gates = v2.load_btc_4h_gates()
CFG = G.CFG_V2B
# 不加 BTC 濾網（btc_mode 用 Gemini 程式不認得的字串 → 不過濾）、保留 ADV7>=5M 與資金費否決
P0F = v2.generate_opt01_v2_signals(symbols, btc_regime, gates, {**CFG, "btc_mode": "NONE_GROK"})
V2B = v2.generate_opt01_v2_signals(symbols, btc_regime, gates, CFG)
def ok_real(ts):
    bi = btc_regime.get(ts); return bi is not None and bi[0] != "TREND_UP"
filt = [s for s in P0F if ok_real(s["signal_ts"])]
kf = lambda s: (s["symbol"], s["signal_ts"], s["limit_px"])
assert sorted(map(kf, filt)) == sorted(map(kf, V2B)), "P0F+真實遮罩 != V2_B"
ts_axis = sorted(k for k in btc_regime if S["IS"][0] <= k < S["FWD"][1])
mask = np.array([btc_regime[k][0] != "TREND_UP" for k in ts_axis])
pos = {k: i for i, k in enumerate(ts_axis)}
N = len(ts_axis)
def summ(sigs):
    s, _ = r3.run_strict_30m_replay(symbols, sigs, CFG)
    return {"all2x": s["splits"]["ALL"]["net_2x"], "is2x": s["splits"]["IS"]["net_2x"], "oos2x": s["splits"]["OOS"]["net_2x"],
            "fwd2x": s["splits"]["FWD"]["net_2x"], "mdd2x": s["mdd_2x_30m"], "n": s["splits"]["ALL"]["n"], "nsig": len(sigs)}
def job_shift(off):
    m = np.roll(mask, int(off))
    return summ([s for s in P0F if s["signal_ts"] in pos and m[pos[s["signal_ts"]]]])
def job_sub(seed):
    rng = np.random.default_rng(seed)
    pick = rng.choice(len(P0F), size=len(V2B), replace=False)
    return summ([P0F[j] for j in sorted(pick)])
if __name__ == "__main__":
    out = {"n_P0F": len(P0F), "n_V2B": len(V2B), "n_4h_axis": N, "frac_not_trend_up": round(float(mask.mean()), 4)}
    rng = np.random.default_rng(20261211)
    offs = rng.integers(180, N - 180, size=100)
    seeds = [20261211 + i for i in range(100)]
    with Pool(4) as pool:
        cand = summ(V2B); base = summ(P0F)
        out["candidate"] = cand; out["P0F_no_btc_filter"] = base
        print("cand", cand, "base", base, time.time() - t0, flush=True)
        rcA = pool.map(job_shift, list(offs)); print("rcA done", time.time() - t0, flush=True)
        rcB = pool.map(job_sub, seeds); print("rcB done", time.time() - t0, flush=True)
    def stat(rc, key, higher_better=True):
        arr = np.array([r[key] for r in rc]); c = cand[key]
        pct = float((arr <= c).mean() * 100) if higher_better else float((arr >= c).mean() * 100)
        return {"min": round(float(arr.min()), 2), "median": round(float(np.median(arr)), 2), "p95": round(float(np.percentile(arr, 95)), 2),
                "p99": round(float(np.percentile(arr, 99)), 2), "p1": round(float(np.percentile(arr, 1)), 2), "max": round(float(arr.max()), 2),
                "cand": c, "cand_percentile": round(pct, 1)}
    for nm, rc in (("RC_A_circular_shift_mask", rcA), ("RC_B_matched_count_subsample", rcB)):
        out[nm] = {k: stat(rc, k, k != "mdd2x") for k in ("all2x", "oos2x", "fwd2x", "is2x", "mdd2x")}
        out[nm]["offsets_or_seeds"] = [int(x) for x in (offs if nm.startswith("RC_A") else seeds)]
        out[nm]["n_trades_median"] = float(np.median([r["n"] for r in rc]))
    json.dump(out, open(os.path.join(HERE, "grok_rc_results.json"), "w"), indent=1, ensure_ascii=False)
    # 鄰域
    neigh = {}
    variants = {"adv7_3M": {"min_adv7": 3e6}, "adv7_4M": {"min_adv7": 4e6}, "adv7_6M": {"min_adv7": 6e6}, "adv7_7M": {"min_adv7": 7e6},
                "fr_-0.0001": {"min_fr": -0.0001}, "fr_-0.0003": {"min_fr": -0.0003}, "fr_-0.0005": {"min_fr": -0.0005}, "no_fund_veto": {"fund_veto": False},
                "ttl_12h": {"ttl_h": 12}, "ttl_36h": {"ttl_h": 36}, "tstop_96h": {"time_stop_h": 96}, "tstop_240h": {"time_stop_h": 240},
                "sl4_tp6": {"sl_pct": 0.04}, "sl6_tp6": {"sl_pct": 0.06}, "sl5_tp5": {"tp_pct": 0.05}, "sl5_tp7": {"tp_pct": 0.07},
                "slots_10": {"max_slots": 10}, "slots_14": {"max_slots": 14}}
    for nm, ch in variants.items():
        c = {**CFG, **ch}; sg = v2.generate_opt01_v2_signals(symbols, btc_regime, gates, c)
        s, _ = r3.run_strict_30m_replay(symbols, sg, c)
        neigh[nm] = {"nsig": len(sg), "n": s["splits"]["ALL"]["n"], "is2x": s["splits"]["IS"]["net_2x"], "oos2x": s["splits"]["OOS"]["net_2x"],
                     "fwd2x": s["splits"]["FWD"]["net_2x"], "all2x": s["splits"]["ALL"]["net_2x"], "mdd2x": s["mdd_2x_30m"]}
        print(nm, neigh[nm], flush=True)
    out["neighbourhood_report_only"] = neigh
    json.dump(out, open(os.path.join(HERE, "grok_rc_results.json"), "w"), indent=1, ensure_ascii=False)
    print("ALL DONE", time.time() - t0)
