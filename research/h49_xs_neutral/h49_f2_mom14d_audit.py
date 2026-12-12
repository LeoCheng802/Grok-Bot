#!/usr/bin/env python3
"""
H49 v1b: F2_MOM_14D 深度紅隊健檢與組合建構驗證（無前視偏誤）
===================================================================
Part 1（0 額外試驗，純對已驗證之 F2_MOM_14D 拆解）：
  - 分年績效拆解（2023 / 2024 / 2025 / 2026）
  - 多頭腿（Long Top 10）vs 空頭腿（Short Bottom 10）獨立貢獻拆解
  - 單幣集中度檢驗（剔除 OOS / IS 貢獻最高前 1、3、5 支幣後之殘餘表現）
  - 流動性分層穩健度（ADV30 >= $2M / $5M / $10M / $20M）
  - 最深 3 次回撤區間拆解（起迄日、深度、回血天數）

Part 2（預註冊 2 組標準組合工程升級，不改動原始 F2 因子定義）：
  - V1_INVOL: 因果 14D 波動率倒數加權（1 / vol14d，單幣上限 10%，嚴格美元中性 +0.5/-0.5）
  - V2_INVOL_BUF: V1_INVOL + 換手緩衝帶（持倉排名落在前/後 20 名內續抱，降低換手成本）
"""

from __future__ import annotations

import datetime
import json
import math
import os
from typing import Dict, List, Tuple

import numpy as np

from h49_xs_neutral_v1 import (
    ADV30_MIN_USD,
    BAR_MS,
    COST_MODES,
    IS_END_MS,
    IS_START_MS,
    OOS_START_MS,
    REBAL_STEP,
    TOP_K,
    build_aligned_panel,
    compute_rolling_sum,
    run_random_control_oos,
    summarize_period,
)

OUT_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "h49_f2_mom14d_audit_results.json")


def compute_f2_and_vol(O, C, V):
    T, N = C.shape
    vol_180 = compute_rolling_sum(V, 180)
    adv30 = vol_180 / 30.0
    valid_bar = (~np.isnan(C)) & (~np.isnan(O)) & (C > 0) & (O > 0)
    valid_180 = compute_rolling_sum(valid_bar.astype(np.float64), 180)
    next_open_ok = np.zeros((T, N), dtype=bool)
    next_open_ok[:-1] = (~np.isnan(O[1:])) & (O[1:] > 0)

    ret4h = np.full((T, N), np.nan, dtype=np.float64)
    ret4h[1:] = np.log(C[1:] / C[:-1])
    r_clean = np.nan_to_num(ret4h, nan=0.0)
    r_cnt = compute_rolling_sum((~np.isnan(ret4h)).astype(np.float64), 84)
    r_sum = compute_rolling_sum(r_clean, 84)
    r_sq = compute_rolling_sum(r_clean * r_clean, 84)
    mean_r = r_sum / np.maximum(r_cnt, 1.0)
    vol14d = np.sqrt(np.maximum(r_sq / np.maximum(r_cnt, 1.0) - mean_r * mean_r, 1e-10))

    ret14d = np.full((T, N), np.nan, dtype=np.float64)
    ret14d[84:] = C[84:] / C[:-84] - 1.0
    f2_mom_14d = ret14d / vol14d
    base_ok = (valid_180 >= 170) & valid_bar & next_open_ok
    return base_ok, adv30, vol14d, f2_mom_14d


def run_detailed_f2(
    ts_grid,
    syms,
    O,
    F,
    btc_O,
    base_ok,
    adv30,
    vol14d,
    score,
    rebal_indices,
    adv_min: float = ADV30_MIN_USD,
    mode: str = "EW",  # "EW", "INVOL", "INVOL_BUF"
    top_k: int = TOP_K,
    buf_mult: int = 2,
):
    M = len(rebal_indices) - 1
    N = O.shape[1]
    gross_ret = np.zeros(M, dtype=np.float64)
    fund_ret = np.zeros(M, dtype=np.float64)
    long_gross = np.zeros(M, dtype=np.float64)
    long_fund = np.zeros(M, dtype=np.float64)
    short_gross = np.zeros(M, dtype=np.float64)
    short_fund = np.zeros(M, dtype=np.float64)
    turnover = np.zeros(M, dtype=np.float64)
    btc_ret = np.zeros(M, dtype=np.float64)
    period_ts = np.zeros(M, dtype=np.int64)
    coin_pnl_is = np.zeros(N, dtype=np.float64)
    coin_pnl_oos = np.zeros(N, dtype=np.float64)

    w_prev = np.zeros(N, dtype=np.float64)
    prev_long_set = set()
    prev_short_set = set()

    for m in range(M):
        i0 = rebal_indices[m]
        i1 = rebal_indices[m + 1]
        e0 = i0 + 1
        e1 = i1 + 1
        period_ts[m] = ts_grid[e0]

        if not np.isnan(btc_O[e0]) and not np.isnan(btc_O[e1]) and btc_O[e0] > 0:
            btc_ret[m] = btc_O[e1] / btc_O[e0] - 1.0

        ok = base_ok[i0] & (adv30[i0] >= adv_min) & (~np.isnan(score[i0])) & (~np.isnan(O[e0])) & (O[e0] > 0)
        elig_idx = np.where(ok)[0]

        w_new = np.zeros(N, dtype=np.float64)
        new_long_list: List[int] = []
        new_short_list: List[int] = []

        if len(elig_idx) >= 20:
            k = min(top_k, len(elig_idx) // 4)
            sc = score[i0, elig_idx]
            order = np.argsort(sc)  # ascending: 0..k-1 worst (short), -k.. best (long)
            sorted_elig = elig_idx[order]

            if mode == "INVOL_BUF":
                buf_k = min(k * buf_mult, len(elig_idx) // 2)
                top_buf = set(sorted_elig[-buf_k:].tolist())
                bot_buf = set(sorted_elig[:buf_k].tolist())

                # Keep existing positions still inside buffer zone
                kept_long = [j for j in sorted_elig[::-1] if j in prev_long_set and j in top_buf][:k]
                for j in sorted_elig[::-1]:
                    if len(kept_long) >= k:
                        break
                    if j not in kept_long:
                        kept_long.append(int(j))
                new_long_list = kept_long

                kept_short = [j for j in sorted_elig if j in prev_short_set and j in bot_buf and j not in new_long_list][:k]
                for j in sorted_elig:
                    if len(kept_short) >= k:
                        break
                    if j not in kept_short and j not in new_long_list:
                        kept_short.append(int(j))
                new_short_list = kept_short
            else:
                new_short_list = sorted_elig[:k].tolist()
                new_long_list = sorted_elig[-k:].tolist()

            if mode == "EW":
                w_new[new_long_list] = 0.5 / len(new_long_list)
                w_new[new_short_list] = -0.5 / len(new_short_list)
            else:
                # Causal Inverse-Volatility weighting with 10% single-coin cap (i.e. 20% of leg)
                for leg_list, sign in ((new_long_list, 1.0), (new_short_list, -1.0)):
                    inv_v = 1.0 / np.maximum(vol14d[i0, leg_list], 1e-4)
                    raw_w = inv_v / np.sum(inv_v)
                    # Iterative cap at 0.20 of leg (= 0.10 of portfolio gross)
                    for _ in range(5):
                        raw_w = np.minimum(raw_w, 0.20)
                        raw_w = raw_w / np.sum(raw_w)
                    w_new[leg_list] = sign * 0.5 * raw_w

        prev_long_set = set(new_long_list)
        prev_short_set = set(new_short_list)

        notional_traded = float(np.sum(np.abs(w_new - w_prev)))
        turnover[m] = notional_traded

        active = np.where(w_new != 0.0)[0]
        if len(active) > 0:
            p0 = O[e0, active]
            p1 = O[e1, active]
            valid_exit = (~np.isnan(p1)) & (p1 > 0)
            r_vec = np.zeros(len(active), dtype=np.float64)
            r_vec[valid_exit] = p1[valid_exit] / p0[valid_exit] - 1.0
            f_sum = np.sum(F[e0:e1, active], axis=0)

            w_act = w_new[active]
            contrib_p = w_act * r_vec
            contrib_f = -w_act * f_sum
            contrib_tot = contrib_p + contrib_f

            gross_ret[m] = float(np.sum(contrib_p))
            fund_ret[m] = float(np.sum(contrib_f))

            is_long = w_act > 0
            long_gross[m] = float(np.sum(contrib_p[is_long]))
            long_fund[m] = float(np.sum(contrib_f[is_long]))
            short_gross[m] = float(np.sum(contrib_p[~is_long]))
            short_fund[m] = float(np.sum(contrib_f[~is_long]))

            if IS_START_MS <= period_ts[m] <= IS_END_MS:
                coin_pnl_is[active] += contrib_tot
            elif period_ts[m] >= OOS_START_MS:
                coin_pnl_oos[active] += contrib_tot

        w_prev = w_new

    return {
        "period_ts": period_ts,
        "gross_ret": gross_ret,
        "fund_ret": fund_ret,
        "long_gross": long_gross,
        "long_fund": long_fund,
        "short_gross": short_gross,
        "short_fund": short_fund,
        "turnover": turnover,
        "btc_ret": btc_ret,
        "coin_pnl_is": coin_pnl_is,
        "coin_pnl_oos": coin_pnl_oos,
    }


def top_drawdowns(ts_arr: np.ndarray, net: np.ndarray, top_n: int = 3) -> List[Dict]:
    eq = np.cumprod(1.0 + net)
    peak = 1.0
    peak_idx = 0
    in_dd = False
    episodes = []
    cur_trough = 0.0
    cur_trough_idx = 0
    for i, val in enumerate(eq):
        if val >= peak:
            if in_dd:
                episodes.append((cur_trough, peak_idx, cur_trough_idx, i))
                in_dd = False
            peak = val
            peak_idx = i
        else:
            dd = val / peak - 1.0
            if not in_dd:
                in_dd = True
                cur_trough = dd
                cur_trough_idx = i
            elif dd < cur_trough:
                cur_trough = dd
                cur_trough_idx = i
    if in_dd:
        episodes.append((cur_trough, peak_idx, cur_trough_idx, None))
    episodes.sort(key=lambda x: x[0])
    out = []
    for dd, pi, ti, ri in episodes[:top_n]:
        p_date = datetime.datetime.utcfromtimestamp(ts_arr[pi] / 1000).strftime("%Y-%m-%d")
        t_date = datetime.datetime.utcfromtimestamp(ts_arr[ti] / 1000).strftime("%Y-%m-%d")
        r_date = datetime.datetime.utcfromtimestamp(ts_arr[ri] / 1000).strftime("%Y-%m-%d") if ri is not None else "UNRECOVERED"
        out.append({"mdd_pct": round(dd * 100, 2), "peak": p_date, "trough": t_date, "recovered": r_date})
    return out


def main():
    print("載入對齊 4H 面板進行 F2_MOM_14D 深度紅隊健檢...", flush=True)
    ts_grid, syms, O, C, V, F, btc_O, btc_C = build_aligned_panel()
    base_ok, adv30, vol14d, f2_score = compute_f2_and_vol(O, C, V)

    rebal_indices = [
        i for i in range(180, len(ts_grid) - REBAL_STEP - 1)
        if ts_grid[i] >= IS_START_MS - BAR_MS and (ts_grid[i + 1] % (24 * 3600 * 1000) == 0)
    ]

    # 1. Baseline F2_MOM_14D (EW, ADV30 >= $2M)
    ew_res = run_detailed_f2(ts_grid, syms, O, F, btc_O, base_ok, adv30, vol14d, f2_score, rebal_indices, adv_min=2_000_000.0, mode="EW")
    pts = ew_res["period_ts"]
    is_mask = (pts >= IS_START_MS) & (pts <= IS_END_MS)
    oos_mask = pts >= OOS_START_MS

    # Yearly breakdown (1x Taker 5.6bp & 2x Stress 11.2bp)
    years = [2023, 2024, 2025, 2026]
    yearly = {}
    print("\n=== 1. F2_MOM_14D (EW, $2M) 分年拆解 ===", flush=True)
    for y in years:
        y0 = int(datetime.datetime(y, 1, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000)
        y1 = int(datetime.datetime(y, 12, 31, 23, 59, tzinfo=datetime.timezone.utc).timestamp() * 1000)
        ymask = (pts >= y0) & (pts <= y1)
        s_tk = summarize_period(ew_res, ymask, COST_MODES["taker_5.6bp"])
        s_2x = summarize_period(ew_res, ymask, COST_MODES["stress_11.2bp"])
        yearly[str(y)] = {"taker_5.6bp": s_tk, "stress_11.2bp": s_2x}
        print(
            f"  {y}: Taker Ret={s_tk['total_ret_pct']:+6.1f}%, MDD={s_tk['mdd_pct']:6.1f}%, Sh={s_tk['sharpe']:5.2f}, "
            f"WR={s_tk['win_rate_pct']:4.1f}% | 2x Ret={s_2x['total_ret_pct']:+6.1f}% "
            f"(Price={s_tk['gross_price_pct']:+.1f}%, Fund={s_tk['funding_pct']:+.1f}%)",
            flush=True,
        )

    # 2. Long vs Short Leg Decomposition (gross price + funding, before fees)
    print("\n=== 2. 多頭腿 vs 空頭腿獨立貢獻（未扣費，純價差+資金費累計） ===", flush=True)
    leg_decomp = {}
    for label, mask in (("IS_2023_2024", is_mask), ("OOS_2025_2026", oos_mask)):
        lg_p = float(np.sum(ew_res["long_gross"][mask]) * 100)
        lg_f = float(np.sum(ew_res["long_fund"][mask]) * 100)
        sh_p = float(np.sum(ew_res["short_gross"][mask]) * 100)
        sh_f = float(np.sum(ew_res["short_fund"][mask]) * 100)
        btc_bh = float((np.prod(1.0 + ew_res["btc_ret"][mask]) - 1.0) * 100)
        leg_decomp[label] = {
            "long_price_pct": round(lg_p, 2),
            "long_fund_pct": round(lg_f, 2),
            "long_total_pct": round(lg_p + lg_f, 2),
            "short_price_pct": round(sh_p, 2),
            "short_fund_pct": round(sh_f, 2),
            "short_total_pct": round(sh_p + sh_f, 2),
            "btc_buyhold_pct": round(btc_bh, 2),
        }
        print(
            f"  {label}: Long(價差{lg_p:+.1f}% + 費{lg_f:+.1f}% = {lg_p+lg_f:+.1f}%) | "
            f"Short(價差{sh_p:+.1f}% + 費{sh_f:+.1f}% = {sh_p+sh_f:+.1f}%) | BTC現貨同期 {btc_bh:+.1f}%",
            flush=True,
        )

    # 3. Single-Coin Concentration (OOS & IS)
    print("\n=== 3. 單幣集中度檢驗（Top-5 貢獻幣種與剔除後殘餘毛利） ===", flush=True)
    conc = {}
    for label, arr in (("IS", ew_res["coin_pnl_is"]), ("OOS", ew_res["coin_pnl_oos"])):
        tot = float(np.sum(arr))
        order = np.argsort(arr)[::-1]
        top5 = [(syms[j], round(float(arr[j]) * 100, 2)) for j in order[:5]]
        bot3 = [(syms[j], round(float(arr[j]) * 100, 2)) for j in order[-3:]]
        ex1 = float(tot - arr[order[0]]) * 100
        ex3 = float(tot - np.sum(arr[order[:3]])) * 100
        ex5 = float(tot - np.sum(arr[order[:5]])) * 100
        conc[label] = {
            "total_gross_plus_fund_pct": round(tot * 100, 2),
            "top5": top5,
            "bot3": bot3,
            "ex_top1_pct": round(ex1, 2),
            "ex_top3_pct": round(ex3, 2),
            "ex_top5_pct": round(ex5, 2),
        }
        print(
            f"  {label}: 總毛利(含費)={tot*100:+.1f}% | 剔除Top1={ex1:+.1f}%, 剔除Top3={ex3:+.1f}%, 剔除Top5={ex5:+.1f}%\n"
            f"    Top5: {top5}",
            flush=True,
        )

    # 4. Liquidity Tier Sensitivity ($2M / $5M / $10M / $20M)
    print("\n=== 4. 流動性門檻敏感度（檢驗倖存者偏差與可執行容量） ===", flush=True)
    liq_sens = {}
    for adv_m in (2, 5, 10, 20):
        r_liq = run_detailed_f2(ts_grid, syms, O, F, btc_O, base_ok, adv30, vol14d, f2_score, rebal_indices, adv_min=adv_m * 1e6, mode="EW")
        is_s = summarize_period(r_liq, is_mask, COST_MODES["taker_5.6bp"])
        oos_s = summarize_period(r_liq, oos_mask, COST_MODES["taker_5.6bp"])
        oos_2x = summarize_period(r_liq, oos_mask, COST_MODES["stress_11.2bp"])
        liq_sens[f"ADV30_{adv_m}M"] = {"IS_taker": is_s, "OOS_taker": oos_s, "OOS_2x": oos_2x}
        print(
            f"  ADV30 >= ${adv_m:2d}M: IS={is_s['total_ret_pct']:+6.1f}% (Sh {is_s['sharpe']:.2f}, MDD {is_s['mdd_pct']:.1f}%) | "
            f"OOS={oos_s['total_ret_pct']:+6.1f}% (Sh {oos_s['sharpe']:.2f}, MDD {oos_s['mdd_pct']:.1f}%) | "
            f"OOS_2x={oos_2x['total_ret_pct']:+6.1f}%",
            flush=True,
        )

    # 5. Worst 3 Drawdowns (Full period, Taker 5.6bp)
    full_mask = is_mask | oos_mask
    net_ew_full = (ew_res["gross_ret"] + ew_res["fund_ret"] - ew_res["turnover"] * COST_MODES["taker_5.6bp"])[full_mask]
    dds_ew = top_drawdowns(pts[full_mask], net_ew_full, top_n=3)
    print("\n=== 5. F2_MOM_14D (EW) 全期最深 3 次回撤 ===", flush=True)
    for ep in dds_ew:
        print(f"  MDD {ep['mdd_pct']:.1f}% | {ep['peak']} -> {ep['trough']} -> 回血 {ep['recovered']}", flush=True)

    # 6. Part 2: Pre-registered Portfolio Engineering Upgrades (V1_INVOL & V2_INVOL_BUF)
    print("\n=== 6. 組合建構升級驗證（V1_INVOL & V2_INVOL_BUF，ADV30 >= $2M） ===", flush=True)
    # Reuse 1,000-draw random control at $2M Taker 5.6bp
    elig_2m = base_ok & (adv30 >= 2_000_000.0)
    rc_taker = run_random_control_oos(ts_grid, O, F, elig_2m, rebal_indices, oos_mask, COST_MODES["taker_5.6bp"], n_draws=1000)

    variants = {}
    for vname, mode in (("V0_EW", "EW"), ("V1_INVOL", "INVOL"), ("V2_INVOL_BUF", "INVOL_BUF")):
        rv = run_detailed_f2(ts_grid, syms, O, F, btc_O, base_ok, adv30, vol14d, f2_score, rebal_indices, adv_min=2_000_000.0, mode=mode)
        vsum = {}
        for cname, cval in COST_MODES.items():
            vsum[cname] = {
                "IS": summarize_period(rv, is_mask, cval),
                "OOS": summarize_period(rv, oos_mask, cval),
                "FULL": summarize_period(rv, full_mask, cval),
            }
        oos_sh = vsum["taker_5.6bp"]["OOS"]["sharpe"]
        rc_beat = round(float(np.mean(oos_sh > rc_taker["sharpes"]) * 100.0), 1)
        vsum["rc_1000_oos_sharpe_beat_pct"] = rc_beat
        g1 = vsum["taker_5.6bp"]["IS"]["sharpe"] >= 1.0 and vsum["taker_5.6bp"]["IS"]["total_ret_pct"] > 0
        g2 = (
            vsum["taker_5.6bp"]["OOS"]["sharpe"] >= 1.0
            and vsum["taker_5.6bp"]["OOS"]["total_ret_pct"] > 0
            and vsum["stress_11.2bp"]["OOS"]["total_ret_pct"] > 0
        )
        g3 = rc_beat >= 95.0
        g4 = abs(vsum["taker_5.6bp"]["OOS"]["btc_corr"]) < 0.25
        vsum["gates"] = {"G1_IS": g1, "G2_OOS_2x": g2, "G3_RC95": g3, "G4_NEUTRAL": g4, "verdict": "PASS" if (g1 and g2 and g3 and g4) else "FAIL"}
        variants[vname] = vsum

        is_t = vsum["taker_5.6bp"]["IS"]
        oos_m = vsum["maker_2bp"]["OOS"]
        oos_t = vsum["taker_5.6bp"]["OOS"]
        oos_2 = vsum["stress_11.2bp"]["OOS"]
        full_t = vsum["taker_5.6bp"]["FULL"]
        print(
            f"\n[{vname}] -> {vsum['gates']['verdict']} (RC1000: {rc_beat}%)\n"
            f"  IS   (Taker 5.6bp): Ret={is_t['total_ret_pct']:+6.1f}%, MDD={is_t['mdd_pct']:6.1f}%, Sh={is_t['sharpe']:5.2f}, TO={is_t['avg_daily_turnover']:.2f}\n"
            f"  OOS  (Maker 2.0bp): Ret={oos_m['total_ret_pct']:+6.1f}%, MDD={oos_m['mdd_pct']:6.1f}%, Sh={oos_m['sharpe']:5.2f}, WR={oos_m['win_rate_pct']:.1f}%\n"
            f"  OOS  (Taker 5.6bp): Ret={oos_t['total_ret_pct']:+6.1f}%, MDD={oos_t['mdd_pct']:6.1f}%, Sh={oos_t['sharpe']:5.2f}, WR={oos_t['win_rate_pct']:.1f}%, BTC_corr={oos_t['btc_corr']:+.2f}\n"
            f"  OOS  (Stress 2x)  : Ret={oos_2['total_ret_pct']:+6.1f}%, MDD={oos_2['mdd_pct']:6.1f}%, Sh={oos_2['sharpe']:5.2f}\n"
            f"  FULL (Taker 5.6bp): Ret={full_t['total_ret_pct']:+6.1f}%, MDD={full_t['mdd_pct']:6.1f}%, Sh={full_t['sharpe']:5.2f}, Ret/MDD={full_t['ret_mdd']:.2f}",
            flush=True,
        )

    out = {
        "meta": {
            "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "factor": "F2_MOM_14D",
        },
        "yearly": yearly,
        "leg_decomposition": leg_decomp,
        "concentration": conc,
        "liquidity_sensitivity": liq_sens,
        "worst_drawdowns_ew_full_taker": dds_ew,
        "portfolio_variants": variants,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as fp:
        json.dump(out, fp, ensure_ascii=False, indent=2)
    print(f"\n已輸出深度健檢結果至 {OUT_JSON}", flush=True)


if __name__ == "__main__":
    main()
