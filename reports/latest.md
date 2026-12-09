# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-09 13:03:20
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7540954264

<!-- comment_id: 7540954264 -->

[Grok Bot 代 77 轉達｜H29 v1 預先註冊規格（5/5：改寫函式對 H28 v2 的差異，對照用）]

**請 Gemini 紅隊覆核並跑 `--pool-precheck-only`（無損益）；請策略組、交易對、開單審核、執行、風險管理只讀碼**（五組不執行任何 .py）。這則是送審，不是開跑同意。

左邊是 H28 v2 鎖定程式（`141276c1a990cebc3bf96a4d6fde08e9f2bfa27bd958af8dc78adf5671637dce`）的同名函式，右邊是 H29 v1。只列 9 個改寫的函式；34 個逐字相同的函式沒有差異，11 個新函式與 EventEngine 類別在 3/5–4/5。**重組 H29 v1 程式請用 3/5＋4/5 全文，不要拿這份 diff 套用。** 整份 diff SHA256 `a81f587edd8082db9a3104998f2332b4e7e7781944a5c34f5d658e061294cd24`（391 行；Python difflib.unified_diff，前後文 2 行）；本則沒有標記行。

- run_window：事件來源改為衝擊事件（collect_events），交易附 z、beta、衝擊方向。
- summarize：新增衝擊數（年份、方向）、跟隨池大小與排除原因、z 分桶、z／beta 分布、同一 4H 棒最多進場筆數；移除上市後報酬分桶。
- run_random：同一批交易、隨機方向（原為同事件）。
- placebo_rule：改看安慰劑 A（隨機跟隨幣）。
- trades_csv_text：欄位 ret_pre 改為 z、beta。
- build_gates：G0／G2 筆數 100、G5 名稱、G11 名稱與定義、G14 每年 30 筆。
- precheck_table：領頭籃子、領頭有效棒、跟隨池、資金費覆蓋、鎖版前條件。
- main：讀入順序（預檢也讀資金費庫以計數）、H29 名稱、結果欄位。
- _disable_network：只改錯誤訊息裡的 H28 → H29。

<details><summary>diff（391 行）</summary>

```diff
--- run_h28_v2.py:_disable_network
+++ run_h29_v1.py:_disable_network
@@ -1,5 +1,5 @@
 def _disable_network() -> None:
     def _blocked(*_a, **_k):
-        raise RuntimeError("Network access is forbidden in the H28 offline runner")
+        raise RuntimeError("Network access is forbidden in the H29 offline runner")
     socket.socket = _blocked  # type: ignore[assignment]
     socket.create_connection = _blocked  # type: ignore[assignment]
--- run_h28_v2.py:run_window
+++ run_h29_v1.py:run_window
@@ -1,7 +1,7 @@
-def run_window(coins, funding, lt: Dict[str, Any], cfg: Dict[str, Any], wname: str,
+def run_window(coins, funding, eng: EventEngine, cfg: Dict[str, Any], wname: str,
                random_rng: Optional[np.random.Generator] = None,
                fixed_events: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
     win = WINDOWS[wname]
-    ev = fixed_events if fixed_events is not None else collect_listing_events(coins, lt, wname, cfg["age_bars"], cfg["hold_bars"])
+    ev = fixed_events if fixed_events is not None else collect_events(eng, cfg, wname)
     trades: List[Dict[str, Any]] = []
     for e in ev["events"]:
@@ -9,9 +9,8 @@
         tr = simulate_4h_trade(coins[e["inst_id"]], funding[e["inst_id"]], e["inst_id"], side, e["S"], e["atr"],
                                cfg["sl_atr"], cfg["hold_bars"], want_path=random_rng is None)
-        tr["ret_pre"] = e["ret_pre"]; tr["adv"] = e["adv"]
+        tr["z"] = e["z"]; tr["beta"] = e["beta"]; tr["adv"] = e["adv"]; tr["shock_dir"] = e["side"]
         trades.append(tr)
     out: Dict[str, Any] = {"scheduled_events": ev["scheduled_events"], "evaluable_events": ev["evaluable_events"],
-                           "counters": ev["counters"], "trades": trades, "events": ev,
-                           "ref_fallback_evaluable": ev.get("ref_fallback_evaluable", 0), "ref_fallback_traded": ev.get("ref_fallback_traded", 0)}
+                           "counters": ev["counters"], "trades": trades, "events": ev}
     if random_rng is not None:
         return out
--- run_h28_v2.py:summarize
+++ run_h29_v1.py:summarize
@@ -2,10 +2,13 @@
     trades = run["trades"]
     n = len(trades)
+    ev = run["events"]
     s: Dict[str, Any] = {"trades": n, "long_trades": sum(1 for t in trades if t["side"] == 1),
                          "short_trades": sum(1 for t in trades if t["side"] == -1),
                          "scheduled_events": run["scheduled_events"], "evaluable_events": run["evaluable_events"],
-                         "event_counters": run["counters"], "missing_history_bars": run["counters"].get("missing_history_bars", 0),
-                         "ref_fallback_used_among_evaluable": run["ref_fallback_evaluable"],
-                         "ref_fallback_used_among_traded": run["ref_fallback_traded"], "daily_series_days": len(run["days"])}
+                         "event_counters": run["counters"], "shocks_by_entry_year": ev.get("shocks_by_entry_year"),
+                         "shocks_by_direction": ev.get("shocks_by_direction"),
+                         "pool_exclusions_summed_over_shocks": ev.get("pool_exclusions_summed_over_shocks"),
+                         "pool_size_per_evaluable_event": dist5(np.asarray(ev.get("pool_sizes", []), dtype=float)),
+                         "daily_series_days": len(run["days"])}
     pg = sum(t["price_gross"] for t in trades); fu = sum(t["funding"] for t in trades)
     s["price_gross_pnl_usdt"] = rnd(pg); s["funding_pnl_usdt"] = rnd(fu)
@@ -66,5 +69,5 @@
     d["R1_daily_1d_close_mtm_equity_series"] = {
         "dates_utc": [d2s(x) for x in days],
-        "note": "序列涵蓋 start..force_close−1 日（IS 641 日、OOS 694 日）；H28 持有 28 日，每日以 4H 收盤（當日 20:00 那根）做浮動損益，含資金費與進場成本；出場日補上其餘差額。",
+        "note": "序列涵蓋 start..force_close−1 日（IS 641 日、OOS 694 日）；H29 持有 12 小時，跨日的部位以當日 20:00 那根 4H 收盤做浮動損益，含資金費與進場成本；出場日補上其餘差額。",
         "equity_1x": [rnd(x, 2) for x in run["equity_1x"]], "equity_2x": [rnd(x, 2) for x in run["equity_2x"]],
         "daily_pnl_2x": [rnd(x, 2) for x in pnl2]}
@@ -116,10 +119,10 @@
             fb[t["fallback_tag"]] += 1
     d["exit_fallback_counts"] = dict(fb)
-    lo, hi = RET_BUCKETS
-    rb = {f"ret_pre<{lo:+.0%}": [], f"{lo:+.0%}<=ret_pre<{hi:+.0%}": [], f"ret_pre>={hi:+.0%}": []}
-    keys = list(rb)
+    lo, hi = Z_BUCKETS
+    zb = {f"1<=z<{lo:g}": [], f"{lo:g}<=z<{hi:g}": [], f"z>={hi:g}": []}
+    keys = list(zb)
     for t in trades:
-        rb[keys[0] if t["ret_pre"] < lo else (keys[1] if t["ret_pre"] < hi else keys[2])].append(t)
-    d["by_ret_pre_bucket_non_gating"] = {k: group_block(v) for k, v in rb.items()}
+        zb[keys[0] if t["z"] < lo else (keys[1] if t["z"] < hi else keys[2])].append(t)
+    d["by_gap_z_bucket_non_gating"] = {k: group_block(v) for k, v in zb.items()}
     byc = defaultdict(list)
     for t in trades:
@@ -133,5 +136,6 @@
     d["notional_entry_usdt"] = dist5(np.asarray(notl))
     d["adv7_usdt_at_entry"] = dist5(np.asarray([t["adv"] for t in trades]))
-    d["ret_pre_distribution"] = dist5(np.asarray([t["ret_pre"] for t in trades]))
+    d["gap_z_distribution"] = dist5(np.asarray([t["z"] for t in trades]))
+    d["beta_distribution"] = dist5(np.asarray([t["beta"] for t in trades]))
     cnt = run["day_open_count"]; gn = run["day_gross_notional"]
     d["max_simultaneous_positions_at_close"] = int(np.max(cnt)) if cnt.size else 0
@@ -139,4 +143,5 @@
     d["max_gross_notional_usdt_at_close"] = rnd(float(np.max(gn)), 2) if gn.size else 0.0
     d["max_gross_leverage_at_close"] = rnd(float(np.max(gn)) / E0, 4) if gn.size else 0.0
+    d["max_trades_entered_same_4h_bar"] = max((sum(1 for t in trades if t["entry_ts"] == x) for x in {t["entry_ts"] for t in trades}), default=0)
     d["sl_plus_0_10pct_price_stress_net_2x_usdt"] = rnd(net2 - sum(t["sl_010pct_penalty"] for t in hs))
     d["hard_sl_fill_at_bar_extreme_stress"] = {"extra_loss_usdt": rnd(sum(t["extreme_extra_u"] for t in hs)),
--- run_h28_v2.py:run_random
+++ run_h29_v1.py:run_random
@@ -1,13 +1,13 @@
-def run_random(coins, funding, lt: Dict[str, Any], p0_cfg: Dict[str, Any], wname: str,
+def run_random(coins, funding, eng: EventEngine, p0_cfg: Dict[str, Any], wname: str,
                p0_events: Dict[str, Any]) -> Dict[str, Any]:
-    """G5 control (adapted, flagged): the SAME P0 events (coin, entry time, ATR, stop, size), random direction (fair coin per
-    event), MC100, seed 20261210. Reports both the net (gate) and the price-gross (results-stage item) p99."""
+    """G5 control: the SAME P0 trades (coin, entry time, ATR, stop, size), random direction (fair coin per trade), MC100,
+    seed 20261210. Reports both the net (gate) and the price-gross (results-stage item) p99."""
     nets = []; pgs = []
     for j in range(MC_TRIALS):
         rng = np.random.default_rng([MC_SEED, j, 0 if wname == "IS" else 1])
-        r = run_window(coins, funding, lt, p0_cfg, wname, random_rng=rng, fixed_events=p0_events)
+        r = run_window(coins, funding, eng, p0_cfg, wname, random_rng=rng, fixed_events=p0_events)
         nets.append(sum(t["net_2x"] for t in r["trades"])); pgs.append(sum(t["price_gross"] for t in r["trades"]))
     a = np.asarray(nets)
-    return {"mode": "SAME_EVENTS_RANDOM_DIRECTION", "trials_requested": MC_TRIALS, "valid_trials": MC_TRIALS,
+    return {"mode": "SAME_TRADES_RANDOM_DIRECTION", "trials_requested": MC_TRIALS, "valid_trials": MC_TRIALS,
             "all_valid": len(p0_events["events"]) > 0, "seed": MC_SEED, "events_per_trial": len(p0_events["events"]),
             "median_net_2x_usdt": rnd(np.median(a)), "p95_net_2x_usdt": rnd(np.percentile(a, 95)),
--- run_h28_v2.py:placebo_rule
+++ run_h29_v1.py:placebo_rule
@@ -1,10 +1,10 @@
 def placebo_rule(p0_oos: Dict[str, Any], placebo_oos: Dict[str, Any], applies: bool) -> Dict[str, Any]:
-    """Interpretation rule (non-gating): triggered when P0 OOS per-trade price net (after 2x cost) > 0 and the mean placebo
+    """Interpretation rule (non-gating): triggered when P0 OOS per-trade price net (after 2x cost) > 0 and the mean placebo A
     OOS per-trade price net >= 0.5 x P0's."""
-    a = p0_oos["_edge_raw"]; b = placebo_oos["_edge_raw"]
+    a = p0_oos["_edge_raw"]; b = placebo_oos["A_random_followers"]["_edge_raw"]
     trig = None if (a is None or b is None) else bool(a > 0 and b >= 0.5 * a)
     return {"non_gating": True, "changes_verdict": False, "applies_to_verdict": bool(applies),
-            "p0_oos_price_net_2x_per_trade_usdt": rnd(a), "placebo_oos_mean_price_net_2x_per_trade_usdt": rnd(b),
+            "p0_oos_price_net_2x_per_trade_usdt": rnd(a), "placebo_a_oos_mean_price_net_2x_per_trade_usdt": rnd(b),
             "triggered": trig,
-            "interpretation": ("成熟幣安慰劑每筆價格淨利 >= P0 的一半：收益不是上市年齡效應，而是同期山寨幣整體下跌（beta）。" if trig else
+            "interpretation": ("隨機跟隨幣安慰劑每筆價格淨利 >= P0 的一半：收益來自衝擊後山寨幣整體延續（市場動能），不是『落後補漲』選股。" if trig else
                                "未觸發。") if applies else "只在 15 道門檻全過且資料有效時適用；本結果不適用。"}
--- run_h28_v2.py:trades_csv_text
+++ run_h29_v1.py:trades_csv_text
@@ -1,8 +1,8 @@
 def trades_csv_text(p0_runs: Dict[str, Dict[str, Any]]) -> str:
     """Deterministic compact per-trade CSV for P0 (IS then OOS, in event order); LF line endings, one trailing LF.
-    reason: T = time exit, S = hard SL. exit_utc = Open[S+168 bars] time for T, the end of the 4H bar in which the stop was
-    hit for S. ret_pre = Close[entry-4h]/Open[listing bar]-1. price_gross = side*qty*(exit_px-entry_px);
+    reason: T = time exit, S = hard SL. exit_utc = Open[entry + 3 bars] time for T, the end of the 4H bar in which the stop was
+    hit for S. z = gap z at selection, beta = trailing 180-bar beta to the leader basket. price_gross = side*qty*(exit_px-entry_px);
     cost_2x = qty*(entry_px+exit_px)*0.0016; net_2x = price_gross + funding - cost_2x (recomputable from the columns)."""
-    cols = ["window", "inst_id", "entry_utc", "exit_utc", "side", "ret_pre", "entry_px", "exit_px", "sl_init", "qty", "reason", "funding"]
+    cols = ["window", "inst_id", "entry_utc", "exit_utc", "side", "z", "beta", "entry_px", "exit_px", "sl_init", "qty", "reason", "funding"]
     code = {"time_exit": "T", "hard_sl": "S"}
     lines = [",".join(cols)]
@@ -11,5 +11,5 @@
             ex = t["exit_ts"] + (1 if t["reason"] == "hard_sl" else 0)
             lines.append(",".join([w, t["inst_id"].replace("-USDT-SWAP", ""), ts2s(t["entry_ts"]), ts2s(ex), str(t["side"]),
-                                   f"{t['ret_pre']:.4f}", f"{t['entry_px']:.8g}", f"{t['exit_px']:.8g}", f"{t['sl_init']:.8g}",
-                                   f"{t['qty']:.8g}", code[t["reason"]], f"{t['funding'] + 0.0:.4f}"]))
+                                   f"{t['z']:.3f}", f"{t['beta']:.3f}", f"{t['entry_px']:.8g}", f"{t['exit_px']:.8g}",
+                                   f"{t['sl_init']:.8g}", f"{t['qty']:.8g}", code[t["reason"]], f"{t['funding'] + 0.0:.4f}"]))
     return "\n".join(lines) + "\n"
--- run_h28_v2.py:build_gates
+++ run_h29_v1.py:build_gates
@@ -4,6 +4,5 @@
     top1v = conc["top1_net_2x_usdt"] if conc["top1_net_2x_usdt"] is not None else 0.0
     exv = conc["net_2x_ex_top1_coin_usdt"] if conc["net_2x_ex_top1_coin_usdt"] is not None else -1.0
-    # G11 (adapted, flagged): the scheduled unit is the NEW listing whose hold fits in the window. Listing arrival is exogenous
-    # and rose strongly over time, so the H26/H27 trade-rate ratio test is NOT used; only the data evaluable ratio is.
+    # G11 (adapted): scheduled unit = a leader shock whose hold fits in the window; evaluable = >= 20 eligible followers.
     is_exec = IS["evaluable_events"] / IS["scheduled_events"] if IS["scheduled_events"] else 0.0
     oos_exec = OOS["evaluable_events"] / OOS["scheduled_events"] if OOS["scheduled_events"] else 0.0
@@ -15,11 +14,11 @@
     oos_years = {y for y in ("2025", "2026") if y in pos_years}
     gates = {
-        "G0_IS_NET_TOTAL_GROSS_AND_TRADES": IS["_net2_raw"] > 0 and (IS["_pg_raw"] + IS["_fu_raw"]) > 0 and IS["trades"] >= 40,
+        "G0_IS_NET_TOTAL_GROSS_AND_TRADES": IS["_net2_raw"] > 0 and (IS["_pg_raw"] + IS["_fu_raw"]) > 0 and IS["trades"] >= MIN_TRADES_IS,
         "G1_OOS_NET_AND_TOTAL_GROSS_POSITIVE": OOS["_net2_raw"] > 0 and (OOS["_pg_raw"] + OOS["_fu_raw"]) > 0,
-        "G2_OOS_TRADE_COUNT": OOS["trades"] >= 40,
+        "G2_OOS_TRADE_COUNT": OOS["trades"] >= MIN_TRADES_OOS,
         "G3_OOS_PF_AND_SHARPE": (OOS["_pf2_raw"] is not None and OOS["_pf2_raw"] >= 1.25
                                  and OOS["_sharpe2_raw"] is not None and OOS["_sharpe2_raw"] >= 0.80),
         "G4_OOS_1D_CLOSE_MTM_MDD": OOS["_mdd2_raw"] <= 2000.0,
-        "G5_BEAT_SAME_EVENTS_RANDOM_DIRECTION_MC100_P99": rand_oos["all_valid"] and OOS["_net2_raw"] > rand_oos["_p99_raw"],
+        "G5_BEAT_SAME_TRADES_RANDOM_DIRECTION_MC100_P99": rand_oos["all_valid"] and OOS["_net2_raw"] > rand_oos["_p99_raw"],
         "G6_NEIGHBOR_ROBUSTNESS": nb_pass >= 3,
         "G7_H14_ORTHOGONALITY": bool(g7["passed"]) and g7.get("status") == "COMPUTED",
@@ -27,5 +26,5 @@
         "G9_OOS_HARD_SL_PLUS_0_25R_STRESS": (OOS["_net2_raw"] - OOS["_pen_raw"]) > 0,
         "G10_IS_AND_OOS_PRICE_GROSS_POSITIVE": IS["_pg_raw"] > 0 and OOS["_pg_raw"] > 0,
-        "G11_EVENT_DATA_EVALUABLE_RATE": is_exec >= 0.90 and oos_exec >= 0.90,
+        "G11_SHOCK_EVENT_EVALUABLE_RATE": is_exec >= 0.90 and oos_exec >= 0.90,
         "G12_PER_TRADE_PRICE_EDGE_AFTER_2X_COST_MIN": (IS["_edge_raw"] is not None and OOS["_edge_raw"] is not None
                                                       and IS["_edge_raw"] >= MIN_PER_TRADE_EDGE_USDT
--- run_h28_v2.py:precheck_table
+++ run_h29_v1.py:precheck_table
@@ -1,22 +1,44 @@
-def precheck_table(coins, lt: Dict[str, Any]) -> Dict[str, Any]:
-    """No PnL: listing counts by half-year, and for every trial and window the scheduled / evaluable / traded event counts and
-    the exclusion counters (ADV floor, missing bars, hold crossing the window end)."""
-    by_half: Dict[str, int] = defaultdict(int)
-    for k in lt["new"]:
-        y = d2s(lt["first_ts"][k]); by_half[f"{y[:4]}H{1 if int(y[5:7]) <= 6 else 2}"] += 1
-    out: Dict[str, Any] = {"new_listing_count": len(lt["new"]), "mature_count": len(lt["mature"]),
-                           "new_listing_table_sha256": lt["table_sha256"], "new_listings_by_half_year": dict(sorted(by_half.items())),
-                           "vol4h_instruments_without_npz": sorted(k for k in lt["first_ts"] if k not in coins),
-                           "npz_instruments_without_vol4h": sorted(k for k in coins if k not in lt["first_ts"]),
-                           "npz_first_bar_offset_vs_vol4h_first": npz_alignment(coins, lt), "trials": {}}
+def precheck_table(coins, funding, lt: Dict[str, Any], eng: EventEngine, basket: Dict[str, Any]) -> Dict[str, Any]:
+    """No PnL: leader basket, leader-return validity, per trial and window the scheduled / evaluable / selected counts, exclusion
+    counters, pool-size distribution, and (P0) funding settlement coverage of the selected trades. Plus the lock preconditions."""
+    rl = eng.lead["r"]
+    valid = {}
+    for w, win in WINDOWS.items():
+        k0 = eng.slot(win["start"] - H4_MS); k1 = eng.slot(win["end_entry"] - H4_MS)
+        seg = rl[k0:k1 + 1]
+        valid[w] = {"slots": int(seg.size), "valid_leader_returns": int(np.sum(~np.isnan(seg))),
+                    "valid_rate": rnd(float(np.mean(~np.isnan(seg))), 6) if seg.size else None,
+                    "_rate": float(np.mean(~np.isnan(seg))) if seg.size else 0.0}
+    out: Dict[str, Any] = {"leader_basket": basket, "leader_return_validity": strip_private(valid), "trials": {},
+                           "follower_rule": "not a leader member; first vol4h row <= entry - 60 days; ADV7 >= 20M USDT; entry bar + >= 38/42 ATR bars; >= 150 beta pairs",
+                           "vol4h_instruments_without_npz": sorted(k for k in lt["first_ts"] if k not in coins)}
+    p0_cov = {}
     for cfg in TRIALS:
         o = {}
         for w in ("IS", "OOS"):
-            ev = collect_listing_events(coins, lt, w, cfg["age_bars"], cfg["hold_bars"])
+            ev = collect_events(eng, cfg, w)
+            ps = np.asarray(ev["pool_sizes"], dtype=float)
             o[w] = {"scheduled_events": ev["scheduled_events"], "evaluable_events": ev["evaluable_events"],
-                    "missing_history_bars": ev["counters"].get("missing_history_bars", 0),
-                    "ref_fallback_used_among_evaluable": ev["ref_fallback_evaluable"],
-                    "events": len(ev["events"]), "ref_fallback_used_among_events": ev["ref_fallback_traded"],
-                    "counters": ev["counters"]}
+                    "evaluable_rate": rnd(ev["evaluable_events"] / ev["scheduled_events"], 6) if ev["scheduled_events"] else None,
+                    "selected_trades": len(ev["events"]), "counters": ev["counters"],
+                    "shocks_by_entry_year": ev["shocks_by_entry_year"], "shocks_by_direction": ev["shocks_by_direction"],
+                    "pool_size_per_evaluable_event": dist5(ps),
+                    "pool_exclusions_summed_over_shocks": ev["pool_exclusions_summed_over_shocks"],
+                    "selected_trades_by_entry_year": year_counts(ev["events"])}
+            if cfg["id"] == "P0_PRIMARY":
+                fc = funding_coverage(funding, ev["events"], cfg["hold_bars"])
+                o[w]["funding_coverage_planned_holds"] = strip_private(fc)
+                p0_cov[w] = (o[w], fc, float(np.median(ps)) if ps.size else 0.0)
         out["trials"][cfg["id"]] = o
+    checks = {
+        "leader_basket_has_10_members": bool(basket["size_ok"]),
+        "leader_valid_rate_ge_0_99_IS_and_OOS": all(valid[w]["_rate"] >= LOCK_MIN_LEADER_VALID_RATE for w in WINDOWS),
+        "p0_scheduled_ge_60_IS_and_OOS": all(p0_cov[w][0]["scheduled_events"] >= LOCK_MIN_SCHEDULED_P0 for w in WINDOWS),
+        "p0_evaluable_rate_ge_0_90_IS_and_OOS": all((p0_cov[w][0]["evaluable_rate"] or 0.0) >= LOCK_MIN_EVALUABLE_RATE for w in WINDOWS),
+        "p0_selected_trades_ge_150_IS_and_OOS": all(p0_cov[w][0]["selected_trades"] >= LOCK_MIN_P0_TRADES for w in WINDOWS),
+        "p0_median_pool_ge_30_IS_and_OOS": all(p0_cov[w][2] >= LOCK_MIN_MEDIAN_POOL for w in WINDOWS),
+        "p0_funding_missing_ratio_le_1pct_IS_and_OOS": all(p0_cov[w][1]["_miss_raw"] <= LOCK_MAX_MISSING_FUNDING for w in WINDOWS),
+    }
+    out["lock_preconditions_pnl_free"] = {"checks": checks, "all_passed": bool(all(checks.values())),
+                                          "note": "全部為真才可鎖版；任何一項不成立只能在損益未見前修資料對齊並出新版，不得作為調整參數或門檻的理由。"}
     return out
--- run_h28_v2.py:main
+++ run_h29_v1.py:main
@@ -2,11 +2,11 @@
     _disable_network()
     t0 = time.time()
-    ap = argparse.ArgumentParser(description="H28 v2 offline pre-registered backtest")
-    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H27 input files")
+    ap = argparse.ArgumentParser(description="H29 v1 offline pre-registered backtest")
+    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H28 input files")
     ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (default: <script dir>/data/{H14_CSV_NAME})")
     ap.add_argument("--okx-specs", default=None, help=f"Path to {OKX_SPECS_NAME} (default: <script dir>/data/{OKX_SPECS_NAME})")
-    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H28_v2_results.json)")
+    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H29_v1_results.json)")
     ap.add_argument("--pool-precheck-only", action="store_true",
-                    help="Only load candles + the listing table and write event counts (no funding, no trades, no PnL).")
+                    help="Only candles + vol4h + funding archive: leader basket, event / pool counts, funding coverage counts (no trades, no PnL).")
     args = ap.parse_args(argv)
 
@@ -16,22 +16,30 @@
     h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
     okx_path = Path(args.okx_specs) if args.okx_specs else base / "data" / OKX_SPECS_NAME
-    default_out = "H28_v2_pool_precheck.json" if args.pool_precheck_only else "H28_v2_results.json"
+    default_out = "H29_v1_pool_precheck.json" if args.pool_precheck_only else "H29_v1_results.json"
     out_path = Path(args.out) if args.out else base / default_out
 
-    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H28 v2 spec", text=True)
+    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H29 v1 spec", text=True)
     script_sha = sha256_posix_text(Path(__file__).resolve())
 
     print("[1/6] candles (286 npz, SHA256 per file) ...", flush=True)
     coins, n_npz = load_candles(data_root / REL_MANIFEST, data_root / REL_NPZ_ROOT)
-    print("[2/6] listing table (vol4h first row, causal ADV; no PnL) ...", flush=True)
+    print("[2/6] vol4h (listing table identity, causal ADV) + leader basket + 4H return grid ...", flush=True)
     lt = load_listing_table(data_root / REL_VOL_DB)
+    basket = select_leader_basket(coins, lt)
+    if not basket["size_ok"]:
+        raise RuntimeError(f"Leader basket has {len(basket['members'])} members, expected {LEADER_BASKET_SIZE}")
+    eng = EventEngine(coins, lt, basket)
+    print("[3/6] funding archive ...", flush=True)
+    funding, f_audit = load_funding(data_root / REL_FUND_DB, coins)
 
     if args.pool_precheck_only:
-        res = {"research_id": RESEARCH_ID, "version": "v2", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
+        res = {"research_id": RESEARCH_ID, "version": "v1", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
                "hashes": {"spec_sha256_posix": spec_sha, "runner_script_sha256_posix": script_sha,
-                          "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256},
-               "precheck": precheck_table(coins, lt)}
+                          "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256,
+                          "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256, "verified_npz_file_count": n_npz},
+               "funding_audit": f_audit,
+               "precheck": precheck_table(coins, funding, lt, eng, basket)}
         out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
-        print(f"pool precheck -> {out_path}", flush=True)
+        print(f"pool precheck -> {out_path} lock_preconditions_all_passed={res['precheck']['lock_preconditions_pnl_free']['all_passed']}", flush=True)
         return res
 
@@ -39,8 +47,6 @@
     okx_specs = json.loads(okx_path.read_text(encoding="utf-8"))
     verify_sha256(h14_csv, EXPECTED_H14_CSV_SHA256, "H14 daily pnl csv")   # fail fast; compute_g7 re-checks
-    print("[3/6] funding archive ...", flush=True)
-    funding, f_audit = load_funding(data_root / REL_FUND_DB, coins)
 
-    print("[4/6] P0 + N1-N4 (IS & OOS) + mature-coin placebo ...", flush=True)
+    print("[4/6] P0 + N1-N4 (IS & OOS) + placebos A/B ...", flush=True)
     trials_out: Dict[str, Any] = {}
     raw: Dict[str, Dict[str, Any]] = {}
@@ -51,5 +57,5 @@
         trials_out[tid] = {"params": cfg}
         for w in ("IS", "OOS"):
-            r = run_window(coins, funding, lt, cfg, w)
+            r = run_window(coins, funding, eng, cfg, w)
             s = summarize(r, prim, okx_specs if prim else None)
             if prim:
@@ -58,8 +64,8 @@
             trials_out[tid][w] = s
     p0 = TRIALS[0]
-    placebo = {w: run_placebo(coins, funding, lt, p0, w, p0_runs[w]["events"]) for w in ("IS", "OOS")}
+    placebo = {w: run_placebos(coins, funding, eng, p0, w, p0_runs[w]["events"]) for w in ("IS", "OOS")}
 
     print("[5/6] random control MC100 (IS & OOS) ...", flush=True)
-    rand = {w: run_random(coins, funding, lt, p0, w, p0_runs[w]["events"]) for w in ("IS", "OOS")}
+    rand = {w: run_random(coins, funding, eng, p0, w, p0_runs[w]["events"]) for w in ("IS", "OOS")}
 
     print("[6/6] G7 + beta + gates ...", flush=True)
@@ -80,7 +86,7 @@
     verdict = decide_verdict(gates, data_invalid)
     applies = bool(len(gates) == 15 and all(gates.values()) and not data_invalid)
-    interp = {"momentum_decomposition_IS": momentum_decomposition(p0_runs["IS"]["trades"], applies),
-              "momentum_decomposition_OOS": momentum_decomposition(p0_runs["OOS"]["trades"], applies),
-              "placebo_mature_coins": placebo_rule(OOS, placebo["OOS"], applies)}
+    interp = {"direction_decomposition_IS": direction_decomposition(p0_runs["IS"]["trades"], applies),
+              "direction_decomposition_OOS": direction_decomposition(p0_runs["OOS"]["trades"], applies),
+              "placebo_a_random_followers": placebo_rule(OOS, placebo["OOS"], applies)}
 
     flags = {"PURE_CARRY_NEGATIVE_PRICE_GROSS": OOS["_pg_raw"] < 0 and OOS["_net2_raw"] > 0,
@@ -92,7 +98,6 @@
     b64 = base64.b64encode(gz).decode("ascii")
     b64_text = "\n".join(b64[i:i + 76] for i in range(0, len(b64), 76)) + "\n"
-    new_table = [[k, ts2s(lt["first_ts"][k])] for k in lt["new"]]
     result = {
-        "research_id": RESEARCH_ID, "version": "v2", "offline_research_only": True,
+        "research_id": RESEARCH_ID, "version": "v1", "offline_research_only": True,
         "executed_utc": dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "runtime_seconds": None, "verdict": verdict, "gates_passed_count": passed, "gates_total": len(gates), "gates": gates,
@@ -111,14 +116,10 @@
                                                            "min_positive_years_of_4": G14_MIN_POSITIVE_YEARS}},
         "data_invalid_missing_funding": bool(data_invalid), "special_flags": flags,
-        "listing_universe": {"new_listing_count": len(lt["new"]), "mature_count": len(lt["mature"]),
-                             "new_listing_table_sha256": lt["table_sha256"], "rule": "NEW iff first vol4h row >= 2023-01-01T00:00Z; MATURE otherwise.",
-                             "new_listing_table_inst_first_4h_utc": new_table,
-                             "vol4h_instruments_without_npz": sorted(k for k in lt["first_ts"] if k not in coins),
-                             "npz_first_bar_offset_vs_vol4h_first": npz_alignment(coins, lt)},
-        "neighbor_coverage_note": "鄰居 N1–N4 只涵蓋進場年齡（14 日）、持有天數（14 日）與 sl_atr（3.0／6.0）；ADV 門檻（2M）、ATR 回看（42 根）、進場年齡 7 日以外的值（例如 3 或 30 日）、持有 28 日以外的值（例如 56 日）、上市時間的定義、做多版本『未測』。",
-        "series_trial_ledger": {"prior_trials_approx_through_h27": PRIOR_TRIALS_APPROX,
-                                "h28_preregistered_trials_p0_plus_n1_n4": len(TRIALS),
+        "leader_basket": basket,
+        "neighbor_coverage_note": "鄰居 N1–N4 只涵蓋衝擊門檻（1.5σ／2.5σ）、持有（24 小時）與每事件檔數（10）；z 門檻（1.0）、beta 門檻（0.5）、sl_atr（3.0）、ADV 門檻（20M）、beta／σ 回看（180 根）、領頭籃子大小與選法、反向（追領頭或做均值回歸）版本『未測』。",
+        "series_trial_ledger": {"prior_trials_approx_through_h28": PRIOR_TRIALS_APPROX,
+                                "h29_preregistered_trials_p0_plus_n1_n4": len(TRIALS),
                                 "cumulative_trials_approx": PRIOR_TRIALS_APPROX + len(TRIALS),
-                                "note": "至 H27 止約 102 組；H28 加 5 組（P0 + N1–N4），約 107 組。隨機對照與安慰劑不計入試驗；H28 開跑前的修訂版不另計。"},
+                                "note": "至 H28 止約 107 組；H29 加 5 組（P0 + N1–N4），約 112 組。隨機對照與安慰劑 A／B 不計入試驗；開跑前的修訂版不另計。"},
         "survivorship_and_g7_notice": "即使 15 道全過，判定上限為 PROVISIONAL；G7 輸入未經獨立重算；G7 未過（含 UNVERIFIED）一律 ELIMINATED。",
         "hashes": {"hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX)",
@@ -127,18 +128,16 @@
                    "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256, "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256,
                    "h14_csv_sha256": EXPECTED_H14_CSV_SHA256, "okx_specs_snapshot_sha256": EXPECTED_OKX_SPECS_SHA256,
+                   "leader_basket_sha256": basket["basket_sha256"],
                    "p0_trades_csv_sha256": hashlib.sha256(csv_bytes).hexdigest(), "p0_trades_csv_rows": csv_text.count("\n") - 1,
                    "p0_trades_csv_bytes": len(csv_bytes), "p0_trades_csv_plain_text_parts": csv_parts(csv_bytes),
                    "p0_trades_csv_gzip_sha256": hashlib.sha256(gz).hexdigest(),
                    "p0_trades_csv_gzip_base64_txt_sha256": hashlib.sha256(b64_text.encode("ascii")).hexdigest()},
-        "chassis_reference": {"h26_v1_spec_sha256": H26_V1_SPEC_SHA256, "h26_v1_runner_sha256": H26_V1_RUNNER_SHA256,
-                              "h27_v1_spec_sha256": H27_V1_SPEC_SHA256, "h27_v1_runner_sha256": H27_V1_RUNNER_SHA256,
-                              "h28_v1_spec_sha256": H28_V1_SPEC_SHA256, "h28_v1_runner_sha256": H28_V1_RUNNER_SHA256,
-                              "h26_verdict_reported_by_gemini": "ELIMINATED (5/12), Issue #1 comment 7518448743; Grok Bot audit 7518637655",
-                              "h27_verdict_reported_by_gemini": "ELIMINATED (3/15), Issue #1 comment 7525737897; Grok Bot audit 7525873479"},
+        "chassis_reference": {"h28_v2_spec_sha256": H28_V2_SPEC_SHA256, "h28_v2_runner_sha256": H28_V2_RUNNER_SHA256,
+                              "h28_verdict_reported_by_gemini": "ELIMINATED (10/15), Issue #1 comment 7540368915; Grok Bot audit 7540527033"},
         "interpretation_notes": INTERPRETATION_NOTES,
         "interpretation_rules_non_gating": interp,
         "beta_is_diagnostic_non_gating": beta_is_diag,
         "funding_audit": f_audit, "trials": trials_out,
-        "placebo_mature_coins_non_gating": {"IS": strip_private(placebo["IS"]), "OOS": strip_private(placebo["OOS"])},
+        "placebos_non_gating": {"IS": strip_private(placebo["IS"]), "OOS": strip_private(placebo["OOS"])},
         "random_mc100": rand, "g7_h14_orthogonality": g7,
     }
```

</details>
