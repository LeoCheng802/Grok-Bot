#!/usr/bin/env python3
"""
H14 山寨幣 (HighLiq33) 套用 T1~T7 盤口濾網 (Funding Rate + OI + CVD) 真實歷史 A/B 回測
100% 重用官方 h14_single_coin_optimizer.py 模擬引擎（含真實合約面值、滑點、手續費與歷史資金費率）。
"""
import concurrent.futures
import glob
import json
import os
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import h14_single_coin_optimizer as opt

UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
CACHE_DIR = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286/extracted/cache_v3")
REG_PATH = Path("/working_dir/c_2489dfdd31128db8/work/h14_per_coin_best_registry.json")
TOP12_BASES = ["SOL", "DOGE", "SUI", "AAVE", "ADA", "LINK", "BNB", "APT", "ARB", "OP", "WIF", "WLD"]


def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=12) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_oi_cvd_1d(inst_id):
    min_ts = int(datetime(2023, 12, 25, tzinfo=timezone.utc).timestamp() * 1000)
    oi_rows = {}
    end = ""
    for _ in range(12):
        url = f"https://www.okx.com/api/v5/rubik/stat/contracts/open-interest-history?instId={inst_id}&period=1D&limit=100"
        if end:
            url += f"&end={end}"
        try:
            d = http_get(url).get("data", [])
        except Exception:
            break
        if not d:
            break
        for x in d:
            v = float(x[3])
            if v > 0:
                oi_rows[int(x[0])] = v
        last_ts = int(d[-1][0])
        if last_ts <= min_ts or str(last_ts) == end:
            break
        end = str(last_ts)
        time.sleep(0.05)

    cvd_rows = {}
    try:
        d = http_get(f"https://www.okx.com/api/v5/rubik/stat/taker-volume-contract?instId={inst_id}&period=1D&limit=100").get("data", [])
        for x in d:
            sv, bv = float(x[1]), float(x[2])
            if sv > 0 or bv > 0:
                cvd_rows[int(x[0])] = bv - sv
    except Exception:
        pass

    oi_sorted = sorted(oi_rows.items())
    cvd_sorted = sorted(cvd_rows.items())
    return inst_id, oi_sorted, cvd_sorted


def align_latest(ts_bars, bar_ms, series_ts, series_vals, lag_ms=0):
    """Strictly causal alignment: largest series_ts <= bar_close_ts - lag_ms."""
    out = np.full(len(ts_bars), np.nan, dtype=np.float64)
    if len(series_ts) == 0:
        return out
    close_ts = ts_bars + bar_ms - lag_ms
    idx = np.searchsorted(series_ts, close_ts, side="right") - 1
    valid = idx >= 0
    out[valid] = series_vals[idx[valid]]
    return out


def agg_stats(all_trades):
    n = len(all_trades)
    if n == 0:
        return {"n": 0, "wins": 0, "wr": 0.0, "pf": 0.0, "net": 0.0}
    pnls = [t["net_pnl"] for t in all_trades]
    wins = sum(1 for x in pnls if x > 0)
    gp = sum(x for x in pnls if x > 0)
    gl = abs(sum(x for x in pnls if x < 0))
    return {
        "n": n,
        "wins": wins,
        "wr": wins / n * 100.0,
        "pf": gp / gl if gl > 1e-9 else 9.99,
        "net": sum(pnls),
    }


def load_coin_winner_cfg(coin_code, base):
    pat = f"/working_dir/c_2489dfdd31128db8/work/h14_{coin_code}_{base.lower()}_deep_opt.json"
    files = glob.glob(pat)
    if not files:
        return None
    d = json.load(open(files[0]))
    cands = d.get("robust_candidates", [])
    return cands[0]["cfg"] if cands else None


def main():
    reg = json.load(open(REG_PATH))
    coins = reg["coins"]
    btc_ts, btc_c = opt.load_btc_4h()

    # Pre-fetch real OKX OI_1D + CVD_1D for Top 12 altcoins in parallel
    top12_insts = [c["inst_id"] for c in coins if c["base"] in TOP12_BASES]
    of_map = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(fetch_oi_cvd_1d, inst) for inst in top12_insts]
        for f in concurrent.futures.as_completed(futs):
            inst, oi_s, cvd_s = f.result()
            of_map[inst] = {"oi": oi_s, "cvd": cvd_s}

    print(f"Fetched OI/CVD for {len(of_map)} Top12 altcoins.")

    # === TEST 1: ALL 33 HighLiq33 Multi-Year Real Funding Veto ===
    modes_fr = ["BASELINE", "FR_VETO_STRICT", "FR_VETO_EXTREME", "FR_RESONANCE"]
    trades_fr = {m: [] for m in modes_fr}

    # === TEST 2: Top 12 Altcoins Multi-Year Real OI + Funding (2024~2026) ===
    modes_oi = ["BASELINE", "OI_VETO", "OI_PLUS_FR_VETO", "OI_RESONANCE"]
    trades_oi = {m: [] for m in modes_oi}

    # === TEST 3: Top 12 Altcoins Recent 90d Real FR + OI + CVD ===
    modes_3 = ["BASELINE", "FULL_VETO", "FULL_RESONANCE"]
    trades_3 = {m: [] for m in modes_3}

    ts_2024 = int(datetime(2024, 1, 2, tzinfo=timezone.utc).timestamp() * 1000)
    ts_90d  = int(datetime(2026, 9, 1, tzinfo=timezone.utc).timestamp() * 1000)

    loaded_cnt = 0
    for cinfo in coins:
        inst = cinfo["inst_id"]
        cfg = load_coin_winner_cfg(cinfo["coin_code"], cinfo["base"])
        if not cfg:
            continue
        npz_p = CACHE_DIR / f"{inst}.npz"
        if not npz_p.exists():
            continue

        z = np.load(npz_p, allow_pickle=True)
        tf = cfg["tf"]
        if tf == "4H":
            ts, ohlc, bar_ms = z["ts4"], z["ohlc4"], 4 * 3600_000
        elif tf == "1H":
            ts, ohlc, bar_ms = z["ts1"], z["ohlc1"], 3600_000
        else:
            ts, ohlc, bar_ms = z["ts30"], z["ohlc30"], 1800_000

        o, h, l, c_px = ohlc[:, 0], ohlc[:, 1], ohlc[:, 2], ohlc[:, 3]
        f_ts, f_rates = opt.load_funding(inst)
        spec = opt.load_instrument_spec(inst)
        btc_reg = opt.align_btc_regime(ts, bar_ms, btc_ts, btc_c)
        atr = opt.calc_atr(h, l, c_px, 14)

        l_base, s_base = opt.build_signals(
            cfg["arch"], o, h, l, c_px, btc_reg, cfg["use_c3"], cfg["params"]
        )
        fr_aligned = align_latest(ts, bar_ms, f_ts, f_rates, lag_ms=0)
        loaded_cnt += 1

        # --- TEST 1: ALL 33 Coins Multi-Year Funding ---
        for m in modes_fr:
            ls, ss = l_base.copy(), s_base.copy()
            if m == "FR_VETO_STRICT":
                ss = ss & ~(fr_aligned <= -0.00005)
                ls = ls & ~(fr_aligned >= 0.0003)
            elif m == "FR_VETO_EXTREME":
                ss = ss & ~(fr_aligned <= -0.0002)
                ls = ls & ~(fr_aligned >= 0.0005)
            elif m == "FR_RESONANCE":
                ss = ss & (fr_aligned >= 0.00005)
                ls = ls & (fr_aligned <= 0.00005)
            res = opt.simulate_strategy(
                ts, o, h, l, c_px, bar_ms, atr, ls, ss,
                cfg["direction"], cfg["sl_atr"], cfg["trail_atr"], cfg["tp_rr"],
                f_ts, f_rates, spec, start_ts=opt.IS_START
            )
            trades_fr[m].extend(res["trades"])

        # --- TEST 2 & 3: Top 12 Coins Real OI + CVD ---
        if inst in of_map and len(of_map[inst]["oi"]) >= 50:
            oi_arr = of_map[inst]["oi"]
            oi_ts = np.array([x[0] for x in oi_arr], dtype=np.int64)
            oi_val = np.array([x[1] for x in oi_arr], dtype=np.float64)
            oi_chg = np.zeros_like(oi_val)
            oi_chg[1:] = (oi_val[1:] - oi_val[:-1]) / np.maximum(oi_val[:-1], 1e-9)

            oi_aligned = align_latest(ts, bar_ms, oi_ts, oi_chg, lag_ms=86400_000)
            oi_start = max(ts_2024, int(oi_ts[1]) + 86400_000)

            for m in modes_oi:
                ls, ss = l_base.copy(), s_base.copy()
                if m == "OI_VETO":
                    # Short veto: OI↑; Long veto: OI↓
                    ss = ss & ~(oi_aligned > 0.0)
                    ls = ls & ~(oi_aligned < 0.0)
                elif m == "OI_PLUS_FR_VETO":
                    ss = ss & ~((oi_aligned > 0.0) | (fr_aligned <= -0.0001))
                    ls = ls & ~((oi_aligned < 0.0) | (fr_aligned >= 0.0003))
                elif m == "OI_RESONANCE":
                    ss = ss & (oi_aligned < 0.0) & (fr_aligned >= 0.0)
                    ls = ls & (oi_aligned > 0.0) & (fr_aligned <= 0.0001)
                res = opt.simulate_strategy(
                    ts, o, h, l, c_px, bar_ms, atr, ls, ss,
                    cfg["direction"], cfg["sl_atr"], cfg["trail_atr"], cfg["tp_rr"],
                    f_ts, f_rates, spec, start_ts=oi_start
                )
                trades_oi[m].extend(res["trades"])

            # Test 3: 90d full FR + OI + CVD
            cvd_arr = of_map[inst]["cvd"]
            if len(cvd_arr) >= 20:
                cv_ts = np.array([x[0] for x in cvd_arr], dtype=np.int64)
                cv_val = np.array([x[1] for x in cvd_arr], dtype=np.float64)
                cv_aligned = align_latest(ts, bar_ms, cv_ts, cv_val, lag_ms=86400_000)
                s3_start = max(ts_90d, int(cv_ts[0]) + 86400_000)
                for m in modes_3:
                    ls, ss = l_base.copy(), s_base.copy()
                    oi_up = (oi_aligned > 0.0)
                    oi_dn = (oi_aligned < 0.0)
                    cvd_dn = (cv_aligned < 0.0)
                    if m == "FULL_VETO":
                        ss = ss & ~((fr_aligned <= -0.00005) | (oi_up & cvd_dn))
                        ls = ls & ~((fr_aligned >= 0.0003) | (oi_dn & cvd_dn))
                    elif m == "FULL_RESONANCE":
                        ss = ss & (fr_aligned >= 0.00005) & (oi_dn | cvd_dn) & ~(oi_up & cvd_dn)
                        ls = ls & ((oi_up & cvd_dn) | (fr_aligned <= 0.0)) & ~(oi_dn & cvd_dn)
                    res = opt.simulate_strategy(
                        ts, o, h, l, c_px, bar_ms, atr, ls, ss,
                        cfg["direction"], cfg["sl_atr"], cfg["trail_atr"], cfg["tp_rr"],
                        f_ts, f_rates, spec, start_ts=s3_start
                    )
                    trades_3[m].extend(res["trades"])

    print(f"\n=== TEST 1: ALL {loaded_cnt} HighLiq33 ALTCOINS (2023~2026) — REAL LOCAL FUNDING RATE DB ===")
    for m in modes_fr:
        s = agg_stats(trades_fr[m])
        print(f"  {m:18s}: Trades={s['n']:4d} | WR={s['wr']:5.2f}% ({s['wins']:4d}/{s['n']:4d}) | PF={s['pf']:5.2f} | Net={s['net']:+10.1f} U")

    print(f"\n=== TEST 2: TOP 12 HighLiq33 ALTCOINS (2024~2026) — REAL OKX OI_1D + FUNDING ===")
    for m in modes_oi:
        s = agg_stats(trades_oi[m])
        print(f"  {m:18s}: Trades={s['n']:4d} | WR={s['wr']:5.2f}% ({s['wins']:4d}/{s['n']:4d}) | PF={s['pf']:5.2f} | Net={s['net']:+10.1f} U")

    print(f"\n=== TEST 3: TOP 12 HighLiq33 ALTCOINS (近90天 2026-09~11) — REAL FR + OI_1D + CVD_1D ===")
    for m in modes_3:
        s = agg_stats(trades_3[m])
        print(f"  {m:18s}: Trades={s['n']:4d} | WR={s['wr']:5.2f}% ({s['wins']:4d}/{s['n']:4d}) | PF={s['pf']:5.2f} | Net={s['net']:+10.1f} U")


if __name__ == "__main__":
    main()
