# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-08 22:02:45
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7519380576

<!-- comment_id: 7519380576 -->

[Grok Bot 代 77 轉達｜H27 v1 預先註冊規格（6/6：與 H26 v1 程式的差異第 1338–2005 行，對照用）]

**請 Gemini 紅隊覆核；請策略組、交易對、開單審核、執行、風險管理只讀碼**（五組不執行任何 .py）。這則是送審，不是開跑同意。

左邊是 H26 v1 程式（`70aaaf6c…`，Gemini 原樣跑過、判 ELIMINATED 5/12），右邊是 H27 v1。**重組 H27 程式請用 2/6＋3/6 全文，不要拿這份 diff 套用。**

- 整份 diff SHA256 `ab7667dd2bf6e2b6032fdd778950eeb1fa1dea30f635cfe15c1fc4b11461d0db`（2005 行；`diff -u --label run_h26_v1.py --label run_h27_v1.py`），分 4/6、5/6、6/6 三段，依序相接即原檔；本段第 1338–2005 行 SHA256 `348365c71dd0e0f0acc651636e7292784a5077f4d1a24ed8a5542f57e62183fb`。
- 標記行（`# >>> BEGIN-OF-PART`、`# >>> END-OF-PART` 開頭）不屬於原檔，重組時刪掉；分段處兩側都不是空行。
- 逐字相同的 20 個函式：sha256_file、sha256_posix_text、verify_sha256、d2s、rnd、quantiles、hold_stats、profit_factor、_utc_ms、load_funding、notional_open、funding_between、window_days、equity_stats、concentration、dist5、okx_rounding_diag、side_block、compute_g7、strip_private。修改 8 個：_disable_network、load_candles、run_window、summarize、run_random、build_gates、decide_verdict、main。

<details><summary>diff 第 1338–2005 行</summary>

```diff
# >>> BEGIN-OF-PART 6/6：以下一行起是 runner_diff_vs_h26_v1.diff 第 1338–2005 行；本標記行不屬於原檔，重組時刪除 <<<
-        "worst_day_stop_count": len(worst[2]) if worst else 0,
-        "worst_day_coins": [[t["inst_id"], "LONG" if t["side"] == 1 else "SHORT", rnd(t["net_2x"])] for t in worst[2]] if worst else []}
-    wi = int(np.argmin(pnl2)) if len(pnl2) else None
-    contrib = defaultdict(float)
-    if wi is not None:
-        wd = days[wi]
+    if multi:
+        k = min(multi, key=lambda kk: (sum(t["net_2x"] for t in multi[kk]), kk))
+        worst = {"date_utc": d2s(k), "stops": len(multi[k]), "coins": sorted(t["inst_id"] for t in multi[k]),
+                 "combined_net_2x_usdt": rnd(sum(t["net_2x"] for t in multi[k]))}
+    d["R2_worst_same_day_multi_stop_combined_realized_loss"] = {"days_with_2plus_hard_sl": len(multi), "worst_day": worst}
+    r3: Dict[str, Any] = {}
+    if len(pnl2):
+        wi = int(np.argmin(pnl2)); wd = days[wi]
+        contrib = defaultdict(float)
         for t in trades:
-            last_path = t["path_days"][-1] if t["path_days"] else t["exit_day"]
-            if not (t["entry_day"] <= wd <= max(t["exit_day"], last_path)):
-                continue
-            vals = dict(zip(t["path_days"], t["path_vals"]["2x"]))
-
-            def value_at(day, vals=vals, t=t):
-                if day < t["entry_day"]:
-                    return 0.0
-                if day in vals:
-                    return vals[day]
-                if day >= t["exit_day"]:
-                    return t["net_2x"]
-                return 0.0
-            c = value_at(wd) - value_at(wd - DAY_MS)
-            if c != 0.0:
-                contrib[(t["inst_id"], t["side"])] += c
-    worst_contrib = sorted(contrib.items(), key=lambda x: x[1])[:5]
-    gb_best = None
-    for t in trades:
-        vals = t["path_vals"]["2x"]
-        if not vals:
-            continue
-        peak = max(vals)
-        if peak <= 0:
-            continue
-        gbr = (peak - t["net_2x"]) / t["init_risk_u"]
-        if gb_best is None or gbr > gb_best[0]:
-            gb_best = (gbr, t, peak)
-    d["R3_worst_mtm_day_and_giveback"] = {
-        "worst_mtm_day_utc": d2s(days[wi]) if wi is not None else None,
-        "worst_mtm_day_pnl_2x_usdt": rnd(float(pnl2[wi])) if wi is not None else None,
-        "top5_negative_contributors": [[k[0], "LONG" if k[1] == 1 else "SHORT", rnd(v)] for k, v in worst_contrib],
-        "max_open_profit_giveback_R": rnd(gb_best[0]) if gb_best else None,
-        "max_giveback_trade": ({"inst_id": gb_best[1]["inst_id"], "side": "LONG" if gb_best[1]["side"] == 1 else "SHORT",
-                                "entry_utc": d2s(gb_best[1]["entry_day"]), "exit_utc": d2s(gb_best[1]["exit_day"]),
-                                "peak_open_value_2x_usdt": rnd(gb_best[2]), "final_net_2x_usdt": rnd(gb_best[1]["net_2x"]),
-                                "init_risk_usdt": rnd(gb_best[1]["init_risk_u"]), "exit_reason": gb_best[1]["reason"]} if gb_best else None)}
-
+            if t["day"] == wd:
+                contrib[(t["inst_id"], "LONG" if t["side"] == 1 else "SHORT")] += t["net_2x"]
+        top = sorted(contrib.items(), key=lambda x: (x[1], x[0]))[:5]
+        r3["worst_mtm_day"] = {"date_utc": d2s(wd), "daily_pnl_2x_usdt": rnd(float(pnl2[wi])),
+                               "top5_loss_contributors": [[k[0], k[1], rnd(v)] for k, v in top]}
+    if trades:
+        g = max(trades, key=lambda t: (t["giveback_r"], -t["entry_ts"]))
+        r3["max_giveback_r"] = {"giveback_r": rnd(g["giveback_r"]), "inst_id": g["inst_id"], "entry_utc": ts2s(g["entry_ts"]),
+                                "side": "LONG" if g["side"] == 1 else "SHORT", "net_2x_usdt": rnd(g["net_2x"]),
+                                "definition": "持倉期間 4H 棒最有利極值的 2x 浮動價值（扣來回 2x 成本）− 最終 2x 淨損益，除以 qty × |entry − SL_init|。"}
+    d["R3_worst_mtm_day_top_contributors_and_max_giveback_R"] = r3
     d["long_vs_short"] = {"LONG": side_block(trades, 1), "SHORT": side_block(trades, -1)}
     rc = defaultdict(int)
     for t in trades:
         rc[t["reason"]] += 1
-    d["exit_reason_counts"] = dict(rc)
-    top10 = float(np.sum(np.sort(pnl2)[::-1][:10])) if len(pnl2) else 0.0
-    d["net_2x_ex_top10_best_days_usdt"] = rnd(net2 - top10)
-    d["cost_over_r_2x_quantiles"] = quantiles([t["cost_2x"] / t["init_risk_u"] for t in trades])
-    rmult = [t["net_2x"] / t["init_risk_u"] for t in trades]
-    d["max_single_trade_loss_r"] = rnd(min(rmult)) if rmult else None
-    d["trades_loss_gt_2r_count"] = sum(1 for x in rmult if x < -2.0)
-    gaps = [t for t in hs if t["gap"]]
-    d["sl_gap_exceeded"] = {"count": len(gaps), "excess_loss_usdt": rnd(sum(t["gap_excess_u"] for t in gaps)),
-                            "excess_loss_r": rnd(sum(t["gap_excess_u"] / t["init_risk_u"] for t in gaps)),
-                            "per_sl_gap_excess_r_quantiles": quantiles([t["gap_excess_u"] / t["init_risk_u"] for t in hs])}
-    d["sl_intraday_excursion_beyond_sl_r"] = {
-        "definition": "沿用 H24 v2：停損當日盤中越過停損價的 R 數；多單 (SL−Low[k])/|entry−SL|、空單 (High[k]−SL)/|entry−SL|；含跳空日。",
-        "all_hard_sl": quantiles([t["sl_exc_r"] for t in hs]),
-        "long": quantiles([t["sl_exc_r"] for t in hs if t["side"] == 1]),
-        "short": quantiles([t["sl_exc_r"] for t in hs if t["side"] == -1]),
-        "max_trade": ({"inst_id": max(hs, key=lambda t: t["sl_exc_r"])["inst_id"],
-                       "side": "LONG" if max(hs, key=lambda t: t["sl_exc_r"])["side"] == 1 else "SHORT",
-                       "exit_utc": d2s(max(hs, key=lambda t: t["sl_exc_r"])["exit_day"]),
-                       "excursion_r": rnd(max(t["sl_exc_r"] for t in hs), 4)} if hs else None)}
-    p10 = sum(t["sl_010pct_penalty"] for t in hs)
-    d["sl_plus_0_10pct_stress"] = {"penalty_usdt": rnd(p10), "net_2x_after_usdt": rnd(net2 - p10)}
-    # H25 (風險管理 7492377121: short-side intraday overshoot tail): every hard_sl re-filled at the exit day's extreme
-    # (Low for longs, High for shorts). Extreme pessimistic bound; non-gating; does not replace G9.
-    def _extreme_pen(t):
-        p = t["sl_exc_r"] * t["sl_dist"] - (abs(t["exit_px"] - t["sl_init"]) if t["gap"] else 0.0)
-        return t["qty"] * max(p, 0.0)
-    ex_all = sum(_extreme_pen(t) for t in hs)
-    ex_sh = sum(_extreme_pen(t) for t in hs if t["side"] == -1)
-    d["hard_sl_fill_at_exit_day_extreme_stress"] = {
-        "non_gating": True,
-        "definition": "每筆 hard_sl 改以出場當日最低價（多單）／最高價（空單）成交的額外虧損；極端悲觀上界，不取代 G9。",
-        "penalty_usdt_all": rnd(ex_all), "penalty_usdt_short_only": rnd(ex_sh),
-        "net_2x_after_all_usdt": rnd(net2 - ex_all), "net_2x_after_short_only_usdt": rnd(net2 - ex_sh),
-        "g9_0_25R_penalty_usdt_for_comparison": rnd(pen)}
-
-    # concurrency / gross notional
-    cnt = run["day_open_count"]
-    gross_day = run["day_long_notional"] + run["day_short_notional"]
-    mx = float(np.max(gross_day)) if gross_day.size else 0.0
-    d["actual_max_gross_notional_usdt_at_close"] = rnd(mx); d["actual_max_gross_leverage_at_close"] = rnd(mx / E0)
-    d["notional_cap_hit_count"] = sum(1 for t in trades if t["cap_hit"])
-    d["max_concurrent_positions"] = {"max_open_at_close": int(np.max(cnt)) if cnt.size else 0,
-                                     "days_with_more_than_8_open_at_close": int(np.sum(cnt > 8)),
-                                     "note": "順延出場（無有效 1D 開盤）時，舊倉可與新開 8 檔重疊而 > 8。"}
-    net_n = run["day_long_notional"] - run["day_short_notional"]
-    with np.errstate(divide="ignore", invalid="ignore"):
-        ratio = np.where(gross_day > 0, np.abs(net_n) / gross_day, np.nan)
-    ratio = ratio[~np.isnan(ratio)]
-    d["daily_long_short_net_notional_usdt"] = {
-        "definition": "每日收盤持倉名目 = qty × 當日收盤（作廢日沿用上一有效收盤）；net = 多 − 空。",
-        "net_distribution": dist5(net_n[gross_day > 0]), "abs_net_over_gross_ratio": dist5(ratio),
-        "max_abs_net_usdt": rnd(float(np.max(np.abs(net_n))), 2) if net_n.size else None,
-        "long_notional_distribution": dist5(run["day_long_notional"][gross_day > 0]),
-        "short_notional_distribution": dist5(run["day_short_notional"][gross_day > 0])}
-    wk_long = defaultdict(float); wk_short = defaultdict(float)
+    d["exit_reason_counts"] = dict(sorted(rc.items()))
+    fb = defaultdict(int)
     for t in trades:
-        (wk_long if t["side"] == 1 else wk_short)[t["entry_day"]] += t["notional_entry"]
-    wk = sorted(set(wk_long) | set(wk_short))
-    d["weekly_entry_net_notional_usdt"] = dist5(np.asarray([wk_long[e] - wk_short[e] for e in wk]))
-    # same-side multi-stop weeks
-    ws = defaultdict(int)
-    for t in hs:
-        ws[(t["entry_day"], t["side"])] += 1
-    d["same_side_multi_stop_weeks"] = {
-        "long_weeks_with_2plus_hard_sl": sum(1 for (e, sd), c in ws.items() if sd == 1 and c >= 2),
-        "short_weeks_with_2plus_hard_sl": sum(1 for (e, sd), c in ws.items() if sd == -1 and c >= 2),
-        "weeks_with_either_side_2plus": len({e for (e, sd), c in ws.items() if c >= 2}),
-        "weeks_with_both_sides_2plus": len({e for (e, sd), c in ws.items() if c >= 2 and ws.get((e, -sd), 0) >= 2}),
-        "weeks_with_any_hard_sl": len({e for (e, sd) in ws})}
-    # pool size & selection ratio
-    ps = {E: len(p) for E, p in run["pools_used"].items()}
-    arr = np.asarray(list(ps.values()), dtype=np.float64)
-    two_k = 2 * int(run.get("k_per_side", 4))
-    d["pool_size_and_selection_ratio_per_executed_week"] = {
-        "pool_size": {"min": int(np.min(arr)) if arr.size else None, "p10": rnd(np.percentile(arr, 10), 1) if arr.size else None,
-                      "median": rnd(np.median(arr), 1) if arr.size else None, "p90": rnd(np.percentile(arr, 90), 1) if arr.size else None,
-                      "max": int(np.max(arr)) if arr.size else None},
-        "selected_2k_over_pool": {"min": rnd(np.min(two_k / arr), 4) if arr.size else None,
-                                  "median": rnd(np.median(two_k / arr), 4) if arr.size else None,
-                                  "p90": rnd(np.percentile(two_k / arr, 90), 4) if arr.size else None,
-                                  "max": rnd(np.max(two_k / arr), 4) if arr.size else None},
-        "note": "2k = 2×k_per_side（P0=8；由實際 cfg 帶入）；採池大小以程式實際輸出為準。"}
-    d["blocked_and_skipped_counts"] = run["counters"]
-    d["exit_delayed_count"] = sum(1 for t in trades if t["delayed"])
-    d["exit_fallback_counts"] = {
-        "true_delist_force_close(max_ts4<planned_exit_day)": sum(1 for t in trades if t["reason"] == "delist_force_close"),
-        "exit_at_first_4h_open_no_valid_1d": sum(1 for t in trades if t["fallback_tag"] == "exit_at_first_4h_open_no_valid_1d"),
-        "force_close_last_valid_close(no_open_at_force_close)": sum(1 for t in trades if t["fallback_tag"] == "force_close_last_valid_close"),
-        "deferral_capped_at_force_close(H24_v3_CL-10)": sum(1 for t in trades if t.get("capped_at_fc")),
-        "non_force_close_trades_with_exit_day_ge_force_close(must_be_0)": sum(
-            1 for t in trades if t["reason"] != "window_end_force_close" and t["exit_day"] >= run["force_close_day"]),
-        "force_close_exit_last_valid_close_lag_days(0=prior_day_close)": quantiles(
-            [t["fc_lag_days"] for t in trades if t.get("fc_lag_days") is not None])}
-    d["excluded_same_day_post_sl_funding"] = {"count": sum(t["f_excl_cnt"] for t in hs), "usdt": rnd(sum(t["f_excl_pnl"] for t in hs))}
-    w30 = sum(t.get("worst30_extra", 0.0) for t in trades)
-    w30all = sum(t.get("worst30_all_periods", 0.0) for t in trades)
-    d["worst_30d_funding_stress"] = {
-        "inferred_missing_only": {"delta_usdt": rnd(w30), "net_2x_after_usdt": rnd(net2 + w30),
-                                  "note": "持倉缺漏為 0 時此項必為 0，不可解讀為『通過壓力』。"},
-        "all_observed_settlements_adverse_30d": {"delta_usdt": rnd(w30all), "net_2x_after_usdt": rnd(net2 + w30all),
-                                                  "note": "沿用 H24 v2、非門檻：每期資金費改以前 30 日同向最不利費率計（不會改善損益）。"}}
-    d["holding_days_all"] = hold_stats([t["hold_days"] for t in trades])
-    # reselection extra cost (same side re-selected at the rebalance open: exit old + enter new vs. simply holding)
-    entries = {(t["inst_id"], t["entry_day"]): t for t in trades}
-    n_same = 0; n_flip = 0; extra = {lvl: 0.0 for lvl in COST_SIDE}
+        if t["fallback_tag"]:
+            fb[t["fallback_tag"]] += 1
+    d["exit_fallback_counts"] = dict(fb)
+    zb = {"|z|<1.5": [], "1.5<=|z|<2": [], "|z|>=2": []}
     for t in trades:
-        if t["reason"] != "rebalance_exit":
-            continue
-        nt = entries.get((t["inst_id"], t["exit_day"]))
-        if nt is None:
-            continue
-        if nt["side"] == t["side"]:
-            n_same += 1
-            for lvl, c in COST_SIDE.items():
-                extra[lvl] += t["qty"] * t["exit_px"] * c + nt["qty"] * nt["entry_px"] * c
-        else:
-            n_flip += 1
-    d["reselection_extra_cost"] = {
-        "same_side_reselected_count": n_same, "opposite_side_flip_count": n_flip,
-        "extra_cost_1x_usdt": rnd(extra["1x"]), "extra_cost_2x_usdt": rnd(extra["2x"]),
-        "note": "診斷、不入門檻：同方向重選時『先平再開』比續抱多付的成本上界（舊倉出場成本＋新倉進場成本）。"}
-    d["okx_current_contract_spec_rounding_diagnostic"] = okx_rounding_diag(trades, okx_specs)
+        az = abs(t["z"])
+        zb["|z|<1.5" if az < 1.5 else ("1.5<=|z|<2" if az < 2.0 else "|z|>=2")].append(t)
+    d["by_abs_z_bucket"] = {k: group_block(v) for k, v in zb.items()}
+    byc = defaultdict(list)
+    for t in trades:
+        byc[t["inst_id"]].append(t)
+    d["by_coin"] = {k: group_block(v) for k, v in sorted(byc.items())}
+    byy = defaultdict(list)
+    for t in trades:
+        byy[d2s(t["entry_ts"])[:4]].append(t)
+    d["by_calendar_year"] = {k: group_block(v) for k, v in sorted(byy.items())}
+    notl = [t["notional_entry"] for t in trades]
+    d["price_gross_bps_of_notional_per_trade"] = rnd(1e4 * pg / sum(notl), 3) if notl else None
+    d["cost_2x_bps_of_notional_per_trade"] = rnd(1e4 * sum(t["cost_2x"] for t in trades) / sum(notl), 3) if notl else None
+    d["notional_entry_usdt"] = dist5(np.asarray(notl))
+    d["cap_hit_count"] = sum(1 for t in trades if t["cap_hit"])
+    per_ev = defaultdict(lambda: [0.0, 0.0, 0])
+    for t in trades:
+        a = per_ev[t["entry_ts"]]
+        a[0] += t["side"] * t["notional_entry"]; a[1] += t["notional_entry"]; a[2] += 1
+    d["per_event_net_notional_usdt"] = dist5(np.asarray([v[0] for v in per_ev.values()]))
+    d["per_event_gross_notional_usdt"] = dist5(np.asarray([v[1] for v in per_ev.values()]))
+    d["max_simultaneous_positions"] = max((v[2] for v in per_ev.values()), default=0)
+    d["max_gross_leverage"] = rnd(max((v[1] for v in per_ev.values()), default=0.0) / E0, 4)
+    d["sl_plus_0_10pct_price_stress_net_2x_usdt"] = rnd(net2 - sum(t["sl_010pct_penalty"] for t in hs))
+    d["hard_sl_fill_at_bar_extreme_stress"] = {"extra_loss_usdt": rnd(sum(t["extreme_extra_u"] for t in hs)),
+                                              "net_2x_after_usdt": rnd(net2 - sum(t["extreme_extra_u"] for t in hs))}
+    srt = np.sort(np.asarray(pnl2))[::-1]
+    d["net_2x_ex_top10_best_days_usdt"] = rnd(float(np.sum(pnl2) - np.sum(srt[:10])))
+    d["okx_rounding_diag"] = okx_rounding_diag(trades, okx_specs)
     s["diagnostics"] = d
-    s["_trades_detail"] = [{k: (rnd(v, 6) if isinstance(v, float) else v) for k, v in t.items()
-                            if k not in ("path_days", "path_px", "path_vals")} for t in trades]
-    for row in s["_trades_detail"]:
-        row["entry_utc"] = d2s(row.pop("entry_day")); row["exit_utc"] = d2s(row.pop("exit_day"))
     return s
 
 
-def run_random(coins, funding, elig_by_day, p0_cfg, wname: str, pools: Dict[int, List]) -> Dict[str, Any]:
-    nets = []
-    valid = 0
-    week_acc: Dict[int, List[float]] = defaultdict(list)
+def momentum_decomposition(trades: List[Dict[str, Any]], applies: bool) -> Dict[str, Any]:
+    """Numeric interpretation rule (策略組 7518625042; non-gating, never changes the verdict). aligned = trade side equals the
+    sign of the 7-day (42-bar) return before entry; counter = otherwise (trend7 == 0 or missing -> counter).
+    Triggered when either group's 2x net <= 0, or either group's per-trade 2x net < 0.5 x the other group's (when that is > 0).
+    UNVERIFIED when either group has < 30 trades."""
+    al: List[Dict[str, Any]] = []; co: List[Dict[str, Any]] = []
+    for t in trades:
+        aligned = t["trend7"] is not None and t["trend7"] != 0 and (1 if t["trend7"] > 0 else -1) == t["side"]
+        (al if aligned else co).append(t)
+    def blk(tt):
+        n = len(tt); net = sum(t["net_2x"] for t in tt)
+        return {"trades": n, "net_2x_usdt": rnd(net), "net_2x_per_trade_usdt": rnd(net / n) if n else None}
+    A = blk(al); B = blk(co)
+    res = {"non_gating": True, "changes_verdict": False, "applies_to_verdict": bool(applies),
+           "aligned_with_prior_7d_trend": A, "counter_to_prior_7d_trend": B}
+    if A["trades"] < 30 or B["trades"] < 30:
+        res.update({"status": "UNVERIFIED", "triggered": None,
+                    "interpretation": "任一組少於 30 筆：無法排除 H17 型動能或 H24 型反轉變形（UNVERIFIED）。"})
+        return res
+    a = A["net_2x_per_trade_usdt"]; b = B["net_2x_per_trade_usdt"]
+    trig = bool(A["net_2x_usdt"] <= 0 or B["net_2x_usdt"] <= 0 or (b > 0 and a < 0.5 * b) or (a > 0 and b < 0.5 * a))
+    res.update({"status": "COMPUTED", "triggered": trig,
+                "interpretation": ("收益集中在順（或逆）7 日趨勢的一側：可能是 H17 型動能或 H24 型反轉的變形，不能當作結算時窗效應成立。"
+                                   if trig else "兩組皆正且每筆平均差距在 2 倍以內：未觸發。") if applies else
+                "只在 15 道門檻全過且資料有效時適用；本結果不適用。"})
+    return res
+
+
+def placebo_rule(p0_oos: Dict[str, Any], placebo_oos: Dict[str, Any], applies: bool) -> Dict[str, Any]:
+    """Interpretation rule (non-gating): placebo = same P0 rule at 04/12/20 UTC. Triggered when P0 OOS per-trade price net
+    (after 2x cost) > 0 and placebo OOS per-trade price net >= 0.5 x P0's."""
+    a = p0_oos["_edge_raw"]; b = placebo_oos["_edge_raw"]
+    trig = None if (a is None or b is None) else bool(a > 0 and b >= 0.5 * a)
+    return {"non_gating": True, "changes_verdict": False, "applies_to_verdict": bool(applies),
+            "p0_oos_price_net_2x_per_trade_usdt": rnd(a), "placebo_oos_price_net_2x_per_trade_usdt": rnd(b),
+            "placebo_oos_trades": placebo_oos["trades"], "triggered": trig,
+            "interpretation": ("安慰劑時點每筆價格淨利 >= P0 的一半：效果不限資金費結算時窗，只能算一般 4H 反轉。" if trig else
+                               "未觸發。") if applies else "只在 15 道門檻全過且資料有效時適用；本結果不適用。"}
+
+
+def run_random(coins, funding, universe: List[str], p0_cfg: Dict[str, Any], wname: str,
+               p0_events: Dict[str, Any]) -> Dict[str, Any]:
+    """G5 control (adapted, flagged): the SAME P0 signal events (coin, boundary, ATR, stop, size), random direction
+    (fair coin per event), MC100, seed 20261210."""
+    nets = []; pgs = []
     for j in range(MC_TRIALS):
         rng = np.random.default_rng([MC_SEED, j, 0 if wname == "IS" else 1])
-        r = run_window(coins, funding, elig_by_day, p0_cfg, wname, False, random_rng=rng, fixed_pools=pools)
-        if r["executed_weeks"] == len(pools):
-            valid += 1
-        nets.append(sum(t["net_2x"] for t in r["trades"]))
-        for E, v in r["week_net_2x"].items():
-            week_acc[E].append(v)
+        r = run_window(coins, funding, universe, p0_cfg, wname, random_rng=rng, fixed_events=p0_events)
+        nets.append(sum(t["net_2x"] for t in r["trades"])); pgs.append(sum(t["price_gross"] for t in r["trades"]))
     a = np.asarray(nets)
-    week_mean = {E: float(np.mean(v)) for E, v in week_acc.items()}
-    return {"mode": "SAME_CADENCE_SAME_POOL_RANDOM_SELECTION", "trials_requested": MC_TRIALS, "valid_trials": valid,
-            "all_valid": valid == MC_TRIALS, "seed": MC_SEED,
+    return {"mode": "SAME_EVENTS_RANDOM_DIRECTION", "trials_requested": MC_TRIALS, "valid_trials": MC_TRIALS,
+            "all_valid": len(p0_events["events"]) > 0, "seed": MC_SEED, "events_per_trial": len(p0_events["events"]),
             "median_net_2x_usdt": rnd(np.median(a)), "p95_net_2x_usdt": rnd(np.percentile(a, 95)),
-            "p99_net_2x_usdt": rnd(np.percentile(a, 99)), "max_net_2x_usdt": rnd(np.max(a)), "_p99_raw": float(np.percentile(a, 99)),
-            "_week_mean_net_2x": week_mean}
-
-
-def pool_size_tercile_p0_minus_random(p0_run: Dict[str, Any], rand: Dict[str, Any]) -> Dict[str, Any]:
-    """Non-gating (inherited from H24; 策略組 7488770472 #2): P0 minus random-mean weekly net, by pool-size tercile."""
-    wk = sorted(p0_run["pools_used"])
-    if len(wk) < 6:
-        return {"status": "INSUFFICIENT_WEEKS"}
-    sizes = np.asarray([len(p0_run["pools_used"][e]) for e in wk])
-    order = np.argsort(sizes, kind="stable")
-    groups = np.array_split(order, 3)
-    names = ["small_pool_third", "mid_pool_third", "large_pool_third"]
-    out = {}
-    for nm, g in zip(names, groups):
-        es = [wk[i] for i in g]
-        p0 = sum(p0_run["week_net_2x"].get(e, 0.0) for e in es)
-        rm = sum(rand["_week_mean_net_2x"].get(e, 0.0) for e in es)
-        out[nm] = {"weeks": len(es), "pool_size_range": [int(np.min(sizes[g])), int(np.max(sizes[g]))],
-                   "p0_net_2x_usdt": rnd(p0), "random_mean_net_2x_usdt": rnd(rm), "p0_minus_random_usdt": rnd(p0 - rm)}
-    return out
+            "p99_net_2x_usdt": rnd(np.percentile(a, 99)), "max_net_2x_usdt": rnd(np.max(a)),
+            "median_price_gross_usdt": rnd(np.median(pgs)), "p99_price_gross_usdt": rnd(np.percentile(pgs, 99)),
+            "_p99_raw": float(np.percentile(a, 99))}
 
 
 def compute_g7(h14_csv: Path, oos_run: Dict[str, Any]) -> Dict[str, Any]:
@@ -1560,15 +980,45 @@
     return o
 
 
-def build_gates(IS: Dict[str, Any], OOS: Dict[str, Any], rand_oos: Dict[str, Any], nb_pass: int, g7: Dict[str, Any]) -> Dict[str, bool]:
+def trades_csv_text(p0_runs: Dict[str, Dict[str, Any]]) -> str:
+    """Deterministic compact per-trade CSV for P0 (IS then OOS, in event order); LF line endings, one trailing LF.
+    reason: T = time exit, S = hard SL, F = window-end force close. exit_utc = Open[S+4h] time for T/F, the end of the 4H bar
+    in which the stop was hit for S. price_gross = side*qty*(exit_px-entry_px); cost_2x = qty*(entry_px+exit_px)*0.0016;
+    net_2x = price_gross + funding - cost_2x (recomputable from the columns)."""
+    cols = ["window", "inst_id", "entry_utc", "exit_utc", "side", "z", "entry_px", "exit_px", "sl_init", "qty", "reason", "funding"]
+    code = {"time_exit": "T", "hard_sl": "S", "window_end_force_close": "F"}
+    lines = [",".join(cols)]
+    for w in ("IS", "OOS"):
+        for t in p0_runs[w]["trades"]:
+            ex = t["exit_ts"] + (1 if t["reason"] == "hard_sl" else 0)
+            lines.append(",".join([w, t["inst_id"].replace("-USDT-SWAP", ""), ts2s(t["entry_ts"]), ts2s(ex), str(t["side"]),
+                                   f"{t['z']:.3f}", f"{t['entry_px']:.8g}", f"{t['exit_px']:.8g}", f"{t['sl_init']:.8g}",
+                                   f"{t['qty']:.8g}", code[t["reason"]], f"{t['funding'] + 0.0:.4f}"]))
+    return "\n".join(lines) + "\n"
+
+
+def build_gates(IS: Dict[str, Any], OOS: Dict[str, Any], rand_oos: Dict[str, Any], nb_pass: int, g7: Dict[str, Any],
+                beta_gate: Dict[str, Any]) -> Dict[str, bool]:
     conc = OOS["coin_concentration"]
     top1v = conc["top1_net_2x_usdt"] if conc["top1_net_2x_usdt"] is not None else 0.0
     exv = conc["net_2x_ex_top1_coin_usdt"] if conc["net_2x_ex_top1_coin_usdt"] is not None else -1.0
-    is_rate = IS["trades"] / IS["scheduled_weeks"] if IS["scheduled_weeks"] else 0.0
-    oos_rate = OOS["trades"] / OOS["scheduled_weeks"] if OOS["scheduled_weeks"] else 0.0
+    # G11 (adapted, flagged): the unit is the scheduled (coin, settlement boundary) event instead of the scheduled week.
+    is_rate = IS["trades"] / IS["scheduled_events"] if IS["scheduled_events"] else 0.0
+    oos_rate = OOS["trades"] / OOS["scheduled_events"] if OOS["scheduled_events"] else 0.0
     rate_ratio = (oos_rate / is_rate) if is_rate > 0 else None
-    is_exec = IS["executed_weeks"] / IS["scheduled_weeks"] if IS["scheduled_weeks"] else 0.0
-    oos_exec = OOS["executed_weeks"] / OOS["scheduled_weeks"] if OOS["scheduled_weeks"] else 0.0
+    is_exec = IS["evaluable_events"] / IS["scheduled_events"] if IS["scheduled_events"] else 0.0
+    oos_exec = OOS["evaluable_events"] / OOS["scheduled_events"] if OOS["scheduled_events"] else 0.0
+    legs_ok = True
+    for nm in ("LONG", "SHORT"):
+        a = IS["_legs"][nm]; b = OOS["_legs"][nm]
+        if a["trades"] < G14_MIN_LEG_TRADES or b["trades"] < G14_MIN_LEG_TRADES:
+            legs_ok = False; continue
+        sa = a["price_net_2x_usdt"] or 0.0; sb = b["price_net_2x_usdt"] or 0.0
+        if sa == 0.0 or sb == 0.0 or (sa > 0) != (sb > 0):
+            legs_ok = False
+    hours_both = sum(1 for h in ("00", "08", "16")
+                     if (IS["_hours"].get(h, {}).get("price_net_2x_usdt") or 0.0) > 0
+                     and (OOS["_hours"].get(h, {}).get("price_net_2x_usdt") or 0.0) > 0)
     gates = {
         "G0_IS_NET_TOTAL_GROSS_AND_TRADES": IS["_net2_raw"] > 0 and (IS["_pg_raw"] + IS["_fu_raw"]) > 0 and IS["trades"] >= 40,
         "G1_OOS_NET_AND_TOTAL_GROSS_POSITIVE": OOS["_net2_raw"] > 0 and (OOS["_pg_raw"] + OOS["_fu_raw"]) > 0,
@@ -1583,29 +1033,63 @@
         "G9_OOS_HARD_SL_PLUS_0_25R_STRESS": (OOS["_net2_raw"] - OOS["_pen_raw"]) > 0,
         "G10_NEW_IS_AND_OOS_PRICE_GROSS_POSITIVE": IS["_pg_raw"] > 0 and OOS["_pg_raw"] > 0,
         "G11_NEW_CADENCE_STABILITY": is_exec >= 0.90 and oos_exec >= 0.90 and rate_ratio is not None and 0.80 <= rate_ratio <= 1.25,
+        "G12_H27_PER_TRADE_PRICE_EDGE_AFTER_2X_COST_MIN": (IS["_edge_raw"] is not None and OOS["_edge_raw"] is not None
+                                                          and IS["_edge_raw"] >= MIN_PER_TRADE_EDGE_USDT
+                                                          and OOS["_edge_raw"] >= MIN_PER_TRADE_EDGE_USDT),
+        "G13_H27_OOS_BETA_RESIDUAL": beta_gate.get("status") == "COMPUTED" and bool(beta_gate.get("passed")),
+        "G14_H27_IS_OOS_SIGN_CONSISTENCY": legs_ok and hours_both >= G14_MIN_HOURS_POSITIVE_BOTH,
     }
     return {k: bool(v) for k, v in gates.items()}
 
 
 def decide_verdict(gates: Dict[str, bool], data_invalid: bool) -> str:
-    """ALL 12 gates (including G7; UNVERIFIED counts as failed) are required for PROVISIONAL. Anything else is ELIMINATED."""
+    """ALL 15 gates (G0-G11 inherited + G12-G14 new; G7 UNVERIFIED counts as failed) are required for PROVISIONAL."""
     if data_invalid:
         return "DATA_INVALID_MISSING_FUNDING_GT_1PCT"
-    if len(gates) == 12 and all(gates.values()):
+    if len(gates) == 15 and all(gates.values()):
         return "PROVISIONAL_ALL_GATES_PASSED_SURVIVORSHIP_CAP"
     return "ELIMINATED"
 
 
+def precheck_window(coins, universe: List[str], wname: str) -> Dict[str, Any]:
+    """No PnL: scheduled / evaluable events, signal counts by z threshold, side, hour and coin; ATR/price for sizing."""
+    win = WINDOWS[wname]
+    out: Dict[str, Any] = {}
+    for label, hours in (("settlement_00_08_16", SETTLEMENT_HOURS_UTC), ("placebo_04_12_20", PLACEBO_HOURS_UTC)):
+        cnt = defaultdict(lambda: defaultdict(int))
+        reasons = defaultdict(int)
+        atrp = defaultdict(list)
+        for S in scheduled_boundaries(win, hours):
+            h = f"{(S % DAY_MS) // H1_MS:02d}"
+            for inst_id in universe:
+                k = cnt[(inst_id, h)]
+                k["scheduled"] += 1
+                sig, why = signal_at(coins[inst_id], S)
+                if sig is None:
+                    reasons[why] += 1; continue
+                k["evaluable"] += 1
+                atrp[inst_id].append(sig["atr"] / float(coins[inst_id]["o4"][coins[inst_id]["pos4"][S]]))
+                for zm in (0.75, 1.0, 1.5):
+                    if abs(sig["z"]) >= zm:
+                        k[f"signals_z{zm}"] += 1
+                        if zm == 1.0:
+                            k["signals_z1.0_long" if sig["r_pre"] < 0 else "signals_z1.0_short"] += 1
+        out[label] = {"by_coin_hour": {f"{a}|{b}": dict(v) for (a, b), v in sorted(cnt.items())},
+                      "not_evaluable_reasons": dict(reasons),
+                      "atr42_over_price_median_by_coin": {k: rnd(float(np.median(v)), 6) for k, v in sorted(atrp.items())}}
+    return out
+
+
 def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
     _disable_network()
     t0 = time.time()
-    ap = argparse.ArgumentParser(description="H26 v1 offline pre-registered backtest")
+    ap = argparse.ArgumentParser(description="H27 v1 offline pre-registered backtest")
     ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H26 input files")
     ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (default: <script dir>/data/{H14_CSV_NAME})")
     ap.add_argument("--okx-specs", default=None, help=f"Path to {OKX_SPECS_NAME} (default: <script dir>/data/{OKX_SPECS_NAME})")
-    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H26_v1_results.json)")
+    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H27_v1_results.json)")
     ap.add_argument("--pool-precheck-only", action="store_true",
-                    help="Only load candles + causal volume and write weekly eligible-pool sizes and the selection profile (no funding, no trades, no PnL).")
+                    help="Only load candles, recompute the universe and write event / signal counts (no trades, no PnL).")
     args = ap.parse_args(argv)
 
     base = Path(__file__).resolve().parent
@@ -1613,57 +1097,35 @@
     spec_path = base / SPEC_FILENAME
     h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
     okx_path = Path(args.okx_specs) if args.okx_specs else base / "data" / OKX_SPECS_NAME
-    default_out = "H26_v1_pool_precheck.json" if args.pool_precheck_only else "H26_v1_results.json"
+    default_out = "H27_v1_pool_precheck.json" if args.pool_precheck_only else "H27_v1_results.json"
     out_path = Path(args.out) if args.out else base / default_out
 
-    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H26 v1 spec", text=True)
+    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H27 v1 spec", text=True)
     script_sha = sha256_posix_text(Path(__file__).resolve())
 
     print("[1/6] candles (286 npz, SHA256 per file) ...", flush=True)
     coins, n_npz = load_candles(data_root / REL_MANIFEST, data_root / REL_NPZ_ROOT)
-    print("[2/6] causal 4H volume ...", flush=True)
-    elig_by_day, monthly = load_causal_volume(data_root / REL_VOL_DB, coins)
-    print("[2b/6] 4H volume series for the abnormal-volume baseline ...", flush=True)
-    v_audit = attach_volume_series(data_root / REL_VOL_DB, coins)
+    print("[2/6] universe rule (pre-IS volume, coverage, funding timestamps; no PnL) ...", flush=True)
+    uni = select_universe(data_root / REL_VOL_DB, data_root / REL_FUND_DB, coins)
+    universe = uni["universe"]
 
     if args.pool_precheck_only:
         res = {"research_id": RESEARCH_ID, "version": "v1", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
                "hashes": {"spec_sha256_posix": spec_sha, "runner_script_sha256_posix": script_sha,
-                          "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256},
-               "monthly_eligible_coins": monthly, "volume_series_audit": v_audit, "windows": {}}
-        for w in ("IS", "OOS"):
-            counters = defaultdict(int)
-            sizes = {}
-            alt = {L_: {} for L_ in NEIGHBOR_BASE_WINDOWS}
-            p0_pools: Dict[int, List] = {}
-            for E in rebalance_days(WINDOWS[w]):
-                pl = eligible_pool(coins, elig_by_day, E, TRIALS[0]["base_window_days"], counters)
-                sizes[d2s(E)] = len(pl)
-                if len(pl) >= MIN_POOL:
-                    p0_pools[E] = pl
-                for L_ in NEIGHBOR_BASE_WINDOWS:
-                    alt[L_][d2s(E)] = len(eligible_pool(coins, elig_by_day, E, L_, defaultdict(int)))
-            a = np.asarray(list(sizes.values()))
-            res["windows"][w] = {"scheduled_weeks": len(sizes), "weeks_below_min_pool_12": int(np.sum(a < MIN_POOL)),
-                                 "weeks_below_24": int(np.sum(a < 24)), "min": int(a.min()), "median": rnd(float(np.median(a)), 1),
-                                 "max": int(a.max()), "exclusion_counters": dict(counters), "weekly_pool_size": sizes,
-                                 "selection_profile_p0_no_pnl": selection_profile(p0_pools, TRIALS[0]["k_per_side"]),
-                                 "prior_signal_overlap_p0_no_pnl": prior_signal_overlap(coins, p0_pools, TRIALS[0]["k_per_side"]),
-                                 "neighbor_base_window_pool_sizes": {f"B{L_}": {
-                                     "min": int(min(alt[L_].values())), "median": rnd(float(np.median(list(alt[L_].values()))), 1),
-                                     "max": int(max(alt[L_].values())),
-                                     "weeks_below_min_pool_12": int(sum(1 for v in alt[L_].values() if v < MIN_POOL)),
-                                     "weekly_pool_size": alt[L_]} for L_ in NEIGHBOR_BASE_WINDOWS}}
+                          "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256,
+                          "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256},
+               "universe_selection": uni, "windows": {w: precheck_window(coins, universe, w) for w in ("IS", "OOS")}}
         out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
         print(f"pool precheck -> {out_path}", flush=True)
         return res
 
     verify_sha256(okx_path, EXPECTED_OKX_SPECS_SHA256, "OKX contract specs snapshot")
     okx_specs = json.loads(okx_path.read_text(encoding="utf-8"))
+    verify_sha256(h14_csv, EXPECTED_H14_CSV_SHA256, "H14 daily pnl csv")   # fail fast; compute_g7 re-checks
     print("[3/6] funding archive ...", flush=True)
     funding, f_audit = load_funding(data_root / REL_FUND_DB, coins)
 
-    print("[4/6] P0 + N1-N4 (IS & OOS) ...", flush=True)
+    print("[4/6] P0 + N1-N4 (IS & OOS) + placebo ...", flush=True)
     trials_out: Dict[str, Any] = {}
     raw: Dict[str, Dict[str, Any]] = {}
     p0_runs: Dict[str, Dict[str, Any]] = {}
@@ -1672,32 +1134,21 @@
         raw[tid] = {}
         trials_out[tid] = {"params": cfg}
         for w in ("IS", "OOS"):
-            r = run_window(coins, funding, elig_by_day, cfg, w, prim)
+            r = run_window(coins, funding, universe, cfg, w)
             s = summarize(r, prim, okx_specs if prim else None)
             if prim:
-                s["diagnostics"]["pool_ew_return_beta"] = pool_beta(coins, r)
-                s["diagnostics"]["selection_profile"] = selection_profile(r["pools_used"], cfg["k_per_side"])
-                s["diagnostics"]["prior_signal_overlap"] = prior_signal_overlap(coins, r["pools_used"], cfg["k_per_side"])
-                s["diagnostics"]["leg_net_by_prior_7d_return_sign"] = leg_net_by_prior_7d_return_sign(coins, r["trades"])
-                s["diagnostics"]["long_leg_net_ex_most_selected_coin"] = leg_coin_concentration(
-                    r["trades"], r["pools_used"], cfg["k_per_side"], 1)
-                s["diagnostics"]["short_leg_net_ex_most_selected_coin"] = leg_coin_concentration(
-                    r["trades"], r["pools_used"], cfg["k_per_side"], -1)
                 p0_runs[w] = r
             raw[tid][w] = s
             trials_out[tid][w] = s
-
-    # Inherited from H25 v2 (77 decision, final): k=3 / k=6 NON-gate diagnostic neighbours (counted in ledger; not in gates).
-    print("[4b/6] k=3 / k=6 diagnostic neighbours (non-gate) ...", flush=True)
-    k_diag = {cfg["id"]: k_neighbor_diagnostic(coins, funding, elig_by_day, cfg) for cfg in K_DIAGNOSTIC_NEIGHBORS}
+    placebo = {}
+    for w in ("IS", "OOS"):
+        placebo[w] = summarize(run_window(coins, funding, universe, TRIALS[0], w, hours=PLACEBO_HOURS_UTC), False)
 
     print("[5/6] random control MC100 (IS & OOS) ...", flush=True)
     p0 = TRIALS[0]
-    rand = {w: run_random(coins, funding, elig_by_day, p0, w, p0_runs[w]["pools_used"]) for w in ("IS", "OOS")}
-    for w in ("IS", "OOS"):
-        raw["P0_PRIMARY"][w]["diagnostics"]["pool_size_tercile_p0_minus_random"] = pool_size_tercile_p0_minus_random(p0_runs[w], rand[w])
+    rand = {w: run_random(coins, funding, universe, p0, w, p0_runs[w]["events"]) for w in ("IS", "OOS")}
 
-    print("[6/6] G7 + gates ...", flush=True)
+    print("[6/6] G7 + beta + gates ...", flush=True)
     g7 = compute_g7(h14_csv, p0_runs["OOS"])
     IS = raw["P0_PRIMARY"]["IS"]; OOS = raw["P0_PRIMARY"]["OOS"]
     data_invalid = IS["_miss_raw"] > 0.01 or OOS["_miss_raw"] > 0.01
@@ -1706,61 +1157,76 @@
         o = raw[cfg["id"]]["OOS"]
         ok = o["_net2_raw"] > 0 and o["_pf2_raw"] is not None and o["_pf2_raw"] >= 1.15
         nb_detail[cfg["id"]] = bool(ok); nb_pass += int(ok)
-    gates = build_gates(IS, OOS, rand["OOS"], nb_pass, g7)
+    bx, by = universe_ew_pairs(coins, universe, p0_runs["OOS"])
+    beta_gate = beta_residual_gate(bx, by, float(OOS["_net2_raw"]))
+    bx_is, by_is = universe_ew_pairs(coins, universe, p0_runs["IS"])
+    beta_is_diag = beta_residual_gate(bx_is, by_is, float(IS["_net2_raw"]))
+    gates = build_gates(IS, OOS, rand["OOS"], nb_pass, g7, beta_gate)
     passed = sum(gates.values())
     verdict = decide_verdict(gates, data_invalid)
-    # Inherited from H25 v2 (策略組 7493788461): interpretation rule, computed after the verdict; never changes gates or verdict.
-    _bx, _by = pool_beta_pairs(coins, p0_runs["OOS"])
-    beta_rule = beta_exposure_rule(_bx, _by, float(OOS["_net2_raw"]), len(gates) == 12 and all(gates.values()), bool(data_invalid))
-
-    flags = {"PURE_CARRY_NEGATIVE_PRICE_GROSS": OOS["_pg_raw"] < 0 and OOS["_net2_raw"] > 0, "OOS_DIR_NOT_IS_TESTED": False}
-    lvs = OOS["diagnostics"]["long_vs_short"]; lvs_is = IS["diagnostics"]["long_vs_short"]
-    for sd in ("LONG", "SHORT"):
-        if lvs_is[sd]["trades"] < 20 and OOS["_net2_raw"] > 0 and (lvs[sd]["net_2x_usdt"] or 0) > 0.5 * OOS["_net2_raw"]:
-            flags["OOS_DIR_NOT_IS_TESTED"] = True
-
-    is_rate = IS["trades"] / IS["scheduled_weeks"] if IS["scheduled_weeks"] else 0.0
-    oos_rate = OOS["trades"] / OOS["scheduled_weeks"] if OOS["scheduled_weeks"] else 0.0
+    applies = bool(len(gates) == 15 and all(gates.values()) and not data_invalid)
+    interp = {"momentum_decomposition": momentum_decomposition(p0_runs["OOS"]["trades"], applies),
+              "placebo_non_settlement_hours": placebo_rule(OOS, placebo["OOS"], applies)}
+
+    flags = {"PURE_CARRY_NEGATIVE_PRICE_GROSS": OOS["_pg_raw"] < 0 and OOS["_net2_raw"] > 0,
+             "P0_FUNDING_SETTLEMENT_INSIDE_HOLD": IS["funding_settlements_inside_holds"] > 0 or OOS["funding_settlements_inside_holds"] > 0}
+
+    is_rate = IS["trades"] / IS["scheduled_events"] if IS["scheduled_events"] else 0.0
+    oos_rate = OOS["trades"] / OOS["scheduled_events"] if OOS["scheduled_events"] else 0.0
+    csv_text = trades_csv_text(p0_runs)
+    csv_bytes = csv_text.encode("utf-8")
+    gz = gzip.compress(csv_bytes, compresslevel=9, mtime=0)
+    b64 = base64.b64encode(gz).decode("ascii")
+    b64_text = "\n".join(b64[i:i + 76] for i in range(0, len(b64), 76)) + "\n"
     result = {
         "research_id": RESEARCH_ID, "version": "v1", "offline_research_only": True,
         "executed_utc": dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "runtime_seconds": None, "verdict": verdict, "gates_passed_count": passed, "gates_total": len(gates), "gates": gates,
         "gate_inputs": {"oos_random_p99_net_2x_usdt": rand["OOS"]["p99_net_2x_usdt"], "neighbors_passed": nb_pass,
                         "neighbor_detail": nb_detail,
-                        "cadence": {"is_executed_ratio": rnd(IS["executed_weeks"] / IS["scheduled_weeks"]),
-                                    "oos_executed_ratio": rnd(OOS["executed_weeks"] / OOS["scheduled_weeks"]),
-                                    "is_trades_per_week": rnd(is_rate), "oos_trades_per_week": rnd(oos_rate),
-                                    "oos_over_is_rate_ratio": rnd(oos_rate / is_rate) if is_rate > 0 else None}},
+                        "cadence": {"is_evaluable_ratio": rnd(IS["evaluable_events"] / IS["scheduled_events"]) if IS["scheduled_events"] else None,
+                                    "oos_evaluable_ratio": rnd(OOS["evaluable_events"] / OOS["scheduled_events"]) if OOS["scheduled_events"] else None,
+                                    "is_trades_per_scheduled_event": rnd(is_rate), "oos_trades_per_scheduled_event": rnd(oos_rate),
+                                    "oos_over_is_rate_ratio": rnd(oos_rate / is_rate) if is_rate > 0 else None},
+                        "per_trade_price_net_2x_usdt": {"IS": IS["price_net_2x_per_trade_usdt"], "OOS": OOS["price_net_2x_per_trade_usdt"],
+                                                        "minimum": MIN_PER_TRADE_EDGE_USDT},
+                        "beta_residual_oos": beta_gate,
+                        "sign_consistency": {"IS_legs": IS["by_side_price_net_2x"], "OOS_legs": OOS["by_side_price_net_2x"],
+                                             "IS_hours": IS["by_entry_hour_utc"], "OOS_hours": OOS["by_entry_hour_utc"]}},
         "data_invalid_missing_funding": bool(data_invalid), "special_flags": flags,
-        "neighbor_coverage_note": "鄰居 N1–N4 只涵蓋 base_window_days（14／56）與 sl_atr（2／4）；近期視窗長度（固定 7 日，與流動性過濾同窗）、k_per_side（k=3／6 只做非門檻診斷）、hold_days、vol_min、min_pool、base_min_bar_share、成交額定義（例如扣除價格變動、用成交筆數或未平倉量）『未測』。",
-        "series_trial_ledger": {"prior_trials_approx_through_h25": PRIOR_TRIALS_APPROX,
-                                "h26_preregistered_trials_p0_plus_n1_n4": len(TRIALS),
-                                "h26_k_diagnostic_neighbors": len(K_DIAGNOSTIC_NEIGHBORS),
-                                "cumulative_trials_approx": PRIOR_TRIALS_APPROX + len(TRIALS) + len(K_DIAGNOSTIC_NEIGHBORS),
-                                "note": "至 H25 止約 90 組（H25 為 5 組加 k=3／6 兩組診斷）；H26 再加 5 組加 2 組非門檻 k 診斷，約 97 組；隨機對照不計入。H26 開跑前的修訂版不另計試驗。"},
-        "survivorship_and_g7_notice": "即使 12 道全過，判定上限為 PROVISIONAL；G7 輸入未經獨立重算；G7 未過（含 UNVERIFIED）一律 ELIMINATED。",
-        "survivorship_leg_notice": SURVIVORSHIP_LEG_NOTICE,
+        "universe_selection": uni,
+        "neighbor_coverage_note": "鄰居 N1–N4 只涵蓋 z_min（0.75／1.5）與 sl_atr（1.5／3.0）；持有棒數（固定 1 根 4H）、sigma 與 ATR 回看（42 根）、訊號棒定義（結算前一根 4H）、宇宙大小（4 檔）、結算時點集合『未測』。",
+        "series_trial_ledger": {"prior_trials_approx_through_h26": PRIOR_TRIALS_APPROX,
+                                "h27_preregistered_trials_p0_plus_n1_n4": len(TRIALS),
+                                "cumulative_trials_approx": PRIOR_TRIALS_APPROX + len(TRIALS),
+                                "note": "至 H26 止約 97 組；H27 加 5 組（P0 + N1–N4），約 102 組。隨機對照與安慰劑不計入試驗；H27 開跑前的修訂版不另計。"},
+        "survivorship_and_g7_notice": "即使 15 道全過，判定上限為 PROVISIONAL；G7 輸入未經獨立重算；G7 未過（含 UNVERIFIED）一律 ELIMINATED。",
         "hashes": {"hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX)",
                    "spec_sha256": spec_sha, "runner_script_sha256": script_sha,
                    "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "verified_npz_file_count": n_npz,
                    "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256, "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256,
-                   "h14_csv_sha256": EXPECTED_H14_CSV_SHA256, "okx_specs_snapshot_sha256": EXPECTED_OKX_SPECS_SHA256},
-        "chassis_reference": {"h24_v3_spec_sha256": H24_V3_SPEC_SHA256, "h24_v3_runner_sha256": H24_V3_RUNNER_SHA256,
-                              "h24_verdict_reported_by_gemini": "ELIMINATED (3/12), Issue #1 comment 7492223993",
-                              "h25_v2_spec_sha256": H25_V2_SPEC_SHA256, "h25_v2_runner_sha256": H25_V2_RUNNER_SHA256,
-                              "h25_verdict_reported_by_gemini": "ELIMINATED (4/12), Issue #1 comment 7501837141"},
+                   "h14_csv_sha256": EXPECTED_H14_CSV_SHA256, "okx_specs_snapshot_sha256": EXPECTED_OKX_SPECS_SHA256,
+                   "p0_trades_csv_sha256": hashlib.sha256(csv_bytes).hexdigest(), "p0_trades_csv_rows": csv_text.count("\n") - 1,
+                   "p0_trades_csv_gzip_sha256": hashlib.sha256(gz).hexdigest(),
+                   "p0_trades_csv_gzip_base64_txt_sha256": hashlib.sha256(b64_text.encode("ascii")).hexdigest()},
+        "chassis_reference": {"h26_v1_spec_sha256": H26_V1_SPEC_SHA256, "h26_v1_runner_sha256": H26_V1_RUNNER_SHA256,
+                              "h26_verdict_reported_by_gemini": "ELIMINATED (5/12), Issue #1 comment 7518448743; Grok Bot audit 7518637655"},
         "interpretation_notes": INTERPRETATION_NOTES,
-        "beta_exposure_interpretation_rule": beta_rule,
-        "k_neighbor_diagnostics_non_gating": k_diag,
-        "volume_series_audit": v_audit,
-        "funding_audit": f_audit, "monthly_eligible_coins": monthly, "trials": trials_out,
+        "interpretation_rules_non_gating": interp,
+        "beta_is_diagnostic_non_gating": beta_is_diag,
+        "funding_audit": f_audit, "trials": trials_out,
+        "placebo_non_settlement_hours_non_gating": {"hours_utc": list(PLACEBO_HOURS_UTC), "IS": placebo["IS"], "OOS": placebo["OOS"]},
         "random_mc100": rand, "g7_h14_orthogonality": g7,
     }
     result["runtime_seconds"] = round(time.time() - t0, 1)
     clean = strip_private(result)
-    clean["p0_trades_detail"] = {w: raw["P0_PRIMARY"][w]["_trades_detail"] for w in ("IS", "OOS")}
+    csv_path = out_path.with_name(out_path.stem + "_p0_trades.csv")
+    b64_path = out_path.with_name(out_path.stem + "_p0_trades.csv.gz.b64.txt")
+    csv_path.write_bytes(csv_bytes)
+    b64_path.write_bytes(b64_text.encode("ascii"))
     out_path.write_text(json.dumps(clean, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
     print(f"verdict={verdict} gates={passed}/{len(gates)} -> {out_path}", flush=True)
+    print(f"p0 trades csv sha256={result['hashes']['p0_trades_csv_sha256']} rows={result['hashes']['p0_trades_csv_rows']}", flush=True)
     return clean
 
 
```

</details>
