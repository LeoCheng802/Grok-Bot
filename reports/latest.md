# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-09 16:18:43
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7544871759

<!-- comment_id: 7544871759 -->

[Grok Bot 代 77 轉達｜H29 v3 預先註冊規格（7/7：程式對 v2 的差異，對照用）]

**請 Gemini 依 v3 重跑 `--pool-precheck-only`（無損益）並紅隊覆核；請策略組、交易對、開單審核、執行、風險管理只讀碼**（五組不執行任何 .py）。這則是送審，不是開跑同意。

左邊是 H29 v2 程式（`e52d3d4b4fb7a9bed00f2997104bf77179e6c42fea0aff6fc15b72e26b1d75f7`，已送審、Gemini 預檢 CLEAR，從未鎖定），右邊是 H29 v3（`0727f5c527a09f3c75b412775886f74ee31168e056df198914e86b5a66c3ef86`）。**重組 v3 程式請用 4/7＋5/7＋6/7 全文，不要拿這份 diff 套用。** 整份 diff SHA256 `2011a75514f4c867e4b4d365fac6ae42c6db0c9ddbc9f9d0beec50a40de0974c`（306 行；Python difflib.unified_diff，前後文 2 行）；本則內 diff 區塊的文字就是原檔。

- 常數：新增 `MC_EVENT_SEED`（20261212）、`ADV_SPLIT_BOUNDARY_USDT`（20,000,000）、v2 的 SHA256 常數；`H29_VERSION_ADDITIONS` 2。
- `run_window`：新增 `event_level` 旗標（同一事件共用一次硬幣）；`run_random_event`（新）：逐事件 MC100，種子 20261212。
- `build_gates`：G5 兩個 p99 都要贏（fail closed），鍵名更新。
- `run_placebos`：安慰劑 A 標 `non_gating = false`、`hard_gate = G15`；`main`：結果區塊改名 `placebos`。
- `collect_events`、`summarize`、`precheck_table`：no_vol4h 逐年計數、各 ADV 組每年選出筆數（預檢，無損益）；`adv_group_of`、`adv_group_counts`、`adv_split_disclosure`（新）。
- `trades_csv_text`：末尾新增 `adv7` 欄。
- `main`：`adv7_split_disclosure_non_gating`、`follower_vol4h_missing_disclosure`、`random_mc100.per_event`、試驗帳 114、v3 名稱。

<details><summary>diff（306 行）</summary>

```diff
--- run_h29_v2.py
+++ run_h29_v3.py
@@ -1,7 +1,7 @@
 #!/usr/bin/env python3
 """
-H29_LiquidAlts_4H_LeaderShock_LaggardCatchUp (v2) - offline pre-registered backtest runner.
-
-Implements H29_LeaderShock_LaggardCatchUp_v2_prereg.json (same directory). Data checks, the funding loader, hash conventions,
+H29_LiquidAlts_4H_LeaderShock_LaggardCatchUp (v3) - offline pre-registered backtest runner.
+
+Implements H29_LeaderShock_LaggardCatchUp_v3_prereg.json (same directory). Data checks, the funding loader, hash conventions,
 the 4H trade simulator, daily close mark-to-market, equity statistics, G7, G13 (mature-pool beta residual), side blocks,
 okx rounding diagnostic and the plain-text CSV parts are inherited VERBATIM from the locked H28 v2 runner (SHA256 141276c1...,
@@ -19,8 +19,13 @@
 disclosure; placebo A (random followers) is a hard gate (G15, 16 gates); CSV / JSON delivered in parts of <= 55,000 bytes with the
 concatenated SHA256. Conclusion scope: the 2023Q1 top-10 liquid long-listed alt basket, NOT BTC.
+v3 (after the five-group read of v2; tightening / disclosure only, no PnL seen): G5 must be beaten by BOTH the per-trade coin-flip MC100 p99
+and a per-EVENT coin-flip MC100 p99 (all trades of one shock share one coin flip; own pre-registered seed); placebo A has no per-trade
+direction randomness (its randomness is the per-event follower draw), so it needs no event-level variant; non-gating ADV7 split
+(10-20M vs >= 20M) of the P0 trades by window and calendar year (disclosure only, no subsetting); the follower coin(s) with no vol4h rows
+are named with per-year counts; the per-trade CSV gets a trailing adv7 column.
 Offline only: no network, no exchange API, no keys. Socket creation is disabled at start.
 Usage:
-    python run_h29_v2.py --data-root <DATA_ROOT> [--h14-csv <path>] [--okx-specs <path>] [--out <results.json>]
-    python run_h29_v2.py --data-root <DATA_ROOT> --pool-precheck-only   # leader basket + event / pool / funding-coverage counts, no PnL
+    python run_h29_v3.py --data-root <DATA_ROOT> [--h14-csv <path>] [--okx-specs <path>] [--out <results.json>]
+    python run_h29_v3.py --data-root <DATA_ROOT> --pool-precheck-only   # leader basket + event / pool / funding-coverage counts, no PnL
 """
 
@@ -60,6 +65,6 @@
 # ---------------------------------------------------------------------------
 RESEARCH_ID = "H29_LiquidAlts_4H_LeaderShock_LaggardCatchUp"
-SPEC_FILENAME = "H29_LeaderShock_LaggardCatchUp_v2_prereg.json"
-EXPECTED_SPEC_SHA256 = "1a2a146e78a23986c3924cd553f68fd441345960ebccd3067e73dba2702e1004"
+SPEC_FILENAME = "H29_LeaderShock_LaggardCatchUp_v3_prereg.json"
+EXPECTED_SPEC_SHA256 = "2f33decf921be47f20c4cfcec725d63c690f0c5d1f0acc289201008ca244c8cb"
 EXPECTED_NPZ_MANIFEST_SHA256 = "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5"
 EXPECTED_VOL4H_DB_SHA256 = "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
@@ -70,4 +75,6 @@
 H29_V1_SPEC_SHA256 = "199cf297c8fe9a4cb982dabd8605e2100e5fc53d8d18d9a85ada214d7f54a6f5"   # posted for review only (BLOCK by Gemini), never locked or run
 H29_V1_RUNNER_SHA256 = "ab7b59405fc035cd575c9ba7cceab40e6a9d417fd1a85e5feda73726fb4b392c"
+H29_V2_SPEC_SHA256 = "1a2a146e78a23986c3924cd553f68fd441345960ebccd3067e73dba2702e1004"   # posted for review only (five-group read), never locked or run
+H29_V2_RUNNER_SHA256 = "e52d3d4b4fb7a9bed00f2997104bf77179e6c42fea0aff6fc15b72e26b1d75f7"
 H28_V2_SPEC_SHA256 = "a3e418bfb8e1ab5a67cf6bdf4c10e39a818fdc187789727f543d26a56f3fba5a"
 H28_V2_RUNNER_SHA256 = "141276c1a990cebc3bf96a4d6fde08e9f2bfa27bd958af8dc78adf5671637dce"
@@ -86,4 +93,9 @@
     "倖存者偏誤：鎖定的 286 檔只含目前仍在 OKX 交易的合約；已下架的幣不在跟隨池內。判定上限仍為 PROVISIONAL。",
     "無損益預檢（--pool-precheck-only）輸出：領頭籃子名單、excluded_counts 與覆蓋檢查影響、領頭報酬有效棒比例、各試驗各窗口的衝擊數／可評估數／流動性跳過／資料不足／成交數與排除計數、G11a 比率與流動性跳過占比、各季事件計數、跟隨池大小分布，以及 P0 選出交易在計畫持有期內的資金費結算覆蓋（只數筆數，不看費率、不算損益）。結果與預檢 JSON 另寫出 *_json_parts_manifest.json（<= 55,000 bytes 分段與串接 SHA256）。",
+    "G5（v3 收緊）：必須同時贏過兩個隨機對照的 MC100 p99（扣 2x 成本、IS／OOS 分列輸出、OOS 判定）：(a) 逐筆擲硬幣（種子 20261210，v1／v2 原版）；(b) 逐事件擲硬幣（種子 20261212）：同一衝擊事件的所有 P0 交易共用一次硬幣，同方向、同反方向。原因：同一事件 4–5 筆同一根 4H 同方向、高度相關，逐筆擲硬幣會讓同事件多空互相抵銷，分佈偏窄，p99 偏低；事件版沒有這個問題，通常 p99 較高。兩個都要贏才算過，判定規則已預先寫死，結果出來後沒有解讀空間。",
+    "安慰劑 A 沒有逐筆擲硬幣：方向固定為該事件的衝擊方向，隨機的只有『每個事件從 beta >= 0.5 的候選中不放回抽 n_e 檔跟隨幣』，本來就是事件層級的抽樣，所以不需要另加事件版；G15 沿用 v2 的定義。結果 JSON 的 placebos 區塊把 A 標為硬門檻（hard_gate = G15）、B 標為非門檻。",
+    "ADV7 拆分揭露（v3，只揭露、不設門檻、不影響任何判定）：P0 的 IS 與 OOS 交易依進場時 ADV7 分成『10M–20M（v2 新放進跟隨池的幣）』與『>= 20M（v1 就在池內的幣）』兩組，各自列出筆數、2x 淨損益、價格淨利、價格毛利、資金費，並逐日曆年拆開。規格明文禁止事後依這個拆分挑子集、換 ADV 下限或改任何規則；它只用來判斷收益是否來自 10M 的放寬。",
+    "缺 vol4h 的幣（v3）：鎖定的 286 檔 npz 中沒有 vol4h 列的跟隨幣，會在結果與預檢列出名稱（Gemini 對 v1 的預檢指出是 RVN-USDT-SWAP），並逐年列出每次排程衝擊都因此少一檔的計數；這一檔永遠進不了跟隨池，影響只是池少一檔。",
+    "2023 年（v3 判讀提醒）：10M 下 IS 選出交易有相當比例落在 2023 年（流動性較薄、倖存者偏誤較大、樣本較少），結果判讀須按日曆年分開看，不得把 2023 當成和 2024 同分量的有效年；若 PROVISIONAL，結論要註明『2023 低流動性期間交易樣本較少』，並並列 G11a 與 v1 定義的總可評估率。"
 ]
 
@@ -125,5 +137,7 @@
 PLACEBO_SEED = 20261211
 PRIOR_TRIALS_APPROX = 107
-H29_VERSION_ADDITIONS = 1                    # v2 counts as one extra version in the trial ledger (107 + 5 + 1 = 113)
+H29_VERSION_ADDITIONS = 2                    # v2 and v3 each count as one extra version in the trial ledger (107 + 5 + 2 = 114)
+MC_EVENT_SEED = 20261212                     # v3: per-EVENT coin-flip control (own stream; per-trade control keeps MC_SEED)
+ADV_SPLIT_BOUNDARY_USDT = 20_000_000.0       # v3: non-gating disclosure split of the P0 trades: ADV7 in [floor, 20M) vs >= 20M (the v1 floor)
 
 # Inherited constants used by the verbatim H28 functions (bar_signal ATR, adv7, load_listing_table, mature_ew_pairs).
@@ -809,4 +823,35 @@
 
 
+def adv_group_of(adv: float) -> str:
+    return "adv7_10M_to_20M" if adv < ADV_SPLIT_BOUNDARY_USDT else "adv7_ge_20M"
+
+
+def adv_group_counts(events: List[Dict[str, Any]]) -> Dict[str, Dict[str, int]]:
+    """PnL-free: number of selected trades per ADV7 group and entry calendar year."""
+    out: Dict[str, Dict[str, int]] = {"adv7_10M_to_20M": {}, "adv7_ge_20M": {}}
+    for e in events:
+        y = d2s(e["S"])[:4]
+        g = out[adv_group_of(e["adv"])]
+        g[y] = g.get(y, 0) + 1
+    return {k: dict(sorted(v.items())) for k, v in out.items()}
+
+
+def adv_split_disclosure(trades: List[Dict[str, Any]]) -> Dict[str, Any]:
+    """v3, NON-GATING, disclosure only (never a subset selector, never a rule change): P0 trades of one window split by ADV7 at entry
+    into [floor, 20M) and >= 20M, with trades / net / price net / price gross / funding, in total and per entry calendar year."""
+    out: Dict[str, Any] = {"non_gating": True, "changes_verdict": False, "boundary_usdt": ADV_SPLIT_BOUNDARY_USDT,
+                           "forbidden": "no post-hoc subset selection, ADV floor change or rule change based on this split"}
+    for name in ("adv7_10M_to_20M", "adv7_ge_20M"):
+        tt = [t for t in trades if adv_group_of(t["adv"]) == name]
+        byy = defaultdict(list)
+        for t in tt:
+            byy[d2s(t["entry_ts"])[:4]].append(t)
+        blk = group_block(tt)
+        blk["trade_share"] = rnd(len(tt) / len(trades), 6) if trades else None
+        blk["by_entry_calendar_year"] = {y: group_block(v) for y, v in sorted(byy.items())}
+        out[name] = blk
+    return out
+
+
 def collect_events(eng: EventEngine, cfg: Dict[str, Any], wname: str) -> Dict[str, Any]:
     """P0 / neighbour trade list. For every scheduled shock: evaluable iff the pool has >= 20 followers; a shock with < 20 followers is a
@@ -822,4 +867,5 @@
     pool_ex: Dict[str, int] = defaultdict(int)
     liq_skip = 0; data_unev = 0
+    nv_year: Dict[str, int] = defaultdict(int)
     qc: Dict[str, Dict[str, int]] = defaultdict(lambda: {"scheduled": 0, "liquidity_skipped": 0, "data_unevaluable": 0, "evaluable": 0})
     for k, T, d in sh:
@@ -830,4 +876,6 @@
         for ck, cv in p["counters"].items():
             pool_ex[ck] += cv
+        if p["counters"].get("no_vol4h_rows"):
+            nv_year[d2s(T)[:4]] += p["counters"]["no_vol4h_rows"]
         if len(p["items"]) < POOL_MIN:
             cnt["pool_lt_20"] += 1
@@ -861,15 +909,25 @@
             "liquidity_skipped_events": liq_skip, "data_unevaluable_events": data_unev,
             "by_entry_quarter_event_counts": {q: dict(v) for q, v in sorted(qc.items())},
-            "by_entry_year_event_counts": year_event_counts(qc)}
+            "by_entry_year_event_counts": year_event_counts(qc),
+            "no_vol4h_rows_follower_exclusions_by_entry_year": dict(sorted(nv_year.items()))}
 
 
 def run_window(coins, funding, eng: EventEngine, cfg: Dict[str, Any], wname: str,
                random_rng: Optional[np.random.Generator] = None,
-               fixed_events: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
+               fixed_events: Optional[Dict[str, Any]] = None, event_level: bool = False) -> Dict[str, Any]:
     win = WINDOWS[wname]
     ev = fixed_events if fixed_events is not None else collect_events(eng, cfg, wname)
     trades: List[Dict[str, Any]] = []
+    ev_flip: Dict[Tuple[int, int], int] = {}
     for e in ev["events"]:
-        side = e["side"] if random_rng is None else (1 if random_rng.random() < 0.5 else -1)
+        if random_rng is None:
+            side = e["side"]
+        elif event_level:
+            key = (e["slot"], e["S"])           # v3: one fair coin per shock event, shared by every trade of that event
+            if key not in ev_flip:
+                ev_flip[key] = 1 if random_rng.random() < 0.5 else -1
+            side = ev_flip[key]
+        else:
+            side = 1 if random_rng.random() < 0.5 else -1
         tr = simulate_4h_trade(coins[e["inst_id"]], funding[e["inst_id"]], e["inst_id"], side, e["S"], e["atr"],
                                cfg["sl_atr"], cfg["hold_bars"], want_path=random_rng is None)
@@ -1080,4 +1138,5 @@
                          "by_entry_quarter_event_counts": ev.get("by_entry_quarter_event_counts"),
                          "by_entry_year_event_counts": ev.get("by_entry_year_event_counts"),
+                         "no_vol4h_rows_follower_exclusions_by_entry_year": ev.get("no_vol4h_rows_follower_exclusions_by_entry_year"),
                          "pool_size_per_evaluable_event": dist5(np.asarray(ev.get("pool_sizes", []), dtype=float)),
                          "daily_series_days": len(run["days"])}
@@ -1305,5 +1364,5 @@
                                           want_path=False))
     A = _placebo_block(draws_a); B = _placebo_block([tr_b])
-    A.update({"non_gating": True, "mode": "SAME_EVENTS_SAME_DIRECTION_RANDOM_FOLLOWERS_BETA_GE_0_5", "draws": PLACEBO_DRAWS,
+    A.update({"non_gating": False, "hard_gate": "G15", "mode": "SAME_EVENTS_SAME_DIRECTION_RANDOM_FOLLOWERS_BETA_GE_0_5", "draws": PLACEBO_DRAWS,
               "seed": PLACEBO_SEED, "p0_events_with_trades": len(keys)})
     B.update({"non_gating": True, "mode": "SAME_EVENTS_SAME_DIRECTION_SMALLEST_Z_FOLLOWERS", "draws": 1,
@@ -1374,10 +1433,30 @@
 
 
+def run_random_event(coins, funding, eng: EventEngine, p0_cfg: Dict[str, Any], wname: str,
+                     p0_events: Dict[str, Any]) -> Dict[str, Any]:
+    """G5 control, v3 per-EVENT version: the SAME P0 trades, but ONE fair coin per shock event (all trades of that event share the
+    direction), MC100, seed 20261212 (own stream). Reports the net (gate) and the price-gross p99."""
+    nets = []; pgs = []
+    for j in range(MC_TRIALS):
+        rng = np.random.default_rng([MC_EVENT_SEED, j, 0 if wname == "IS" else 1])
+        r = run_window(coins, funding, eng, p0_cfg, wname, random_rng=rng, fixed_events=p0_events, event_level=True)
+        nets.append(sum(t["net_2x"] for t in r["trades"])); pgs.append(sum(t["price_gross"] for t in r["trades"]))
+    a = np.asarray(nets)
+    n_ev = len({(e["slot"], e["S"]) for e in p0_events["events"]})
+    return {"mode": "SAME_TRADES_ONE_COIN_FLIP_PER_EVENT", "trials_requested": MC_TRIALS, "valid_trials": MC_TRIALS,
+            "all_valid": n_ev > 0, "seed": MC_EVENT_SEED, "events_per_trial": n_ev, "trades_per_trial": len(p0_events["events"]),
+            "median_net_2x_usdt": rnd(np.median(a)), "p95_net_2x_usdt": rnd(np.percentile(a, 95)),
+            "p99_net_2x_usdt": rnd(np.percentile(a, 99)), "max_net_2x_usdt": rnd(np.max(a)),
+            "median_price_gross_usdt": rnd(np.median(pgs)), "p99_price_gross_usdt": rnd(np.percentile(pgs, 99)),
+            "_p99_raw": float(np.percentile(a, 99)), "_p99_pg_raw": float(np.percentile(pgs, 99))}
+
+
 def trades_csv_text(p0_runs: Dict[str, Dict[str, Any]]) -> str:
     """Deterministic compact per-trade CSV for P0 (IS then OOS, in event order); LF line endings, one trailing LF.
     reason: T = time exit, S = hard SL. exit_utc = Open[entry + 3 bars] time for T, the end of the 4H bar in which the stop was
     hit for S. z = gap z at selection, beta = trailing 180-bar beta to the leader basket. price_gross = side*qty*(exit_px-entry_px);
-    cost_2x = qty*(entry_px+exit_px)*0.0016; net_2x = price_gross + funding - cost_2x (recomputable from the columns)."""
-    cols = ["window", "inst_id", "entry_utc", "exit_utc", "side", "z", "beta", "entry_px", "exit_px", "sl_init", "qty", "reason", "funding"]
+    cost_2x = qty*(entry_px+exit_px)*0.0016; net_2x = price_gross + funding - cost_2x (recomputable from the columns). adv7 (v3, last column) = causal 7-day median daily quote turnover
+    (USDT) of the coin at entry, the value the ADV floor was tested on."""
+    cols = ["window", "inst_id", "entry_utc", "exit_utc", "side", "z", "beta", "entry_px", "exit_px", "sl_init", "qty", "reason", "funding", "adv7"]
     code = {"time_exit": "T", "hard_sl": "S"}
     lines = [",".join(cols)]
@@ -1387,5 +1466,5 @@
             lines.append(",".join([w, t["inst_id"].replace("-USDT-SWAP", ""), ts2s(t["entry_ts"]), ts2s(ex), str(t["side"]),
                                    f"{t['z']:.3f}", f"{t['beta']:.3f}", f"{t['entry_px']:.8g}", f"{t['exit_px']:.8g}",
-                                   f"{t['sl_init']:.8g}", f"{t['qty']:.8g}", code[t["reason"]], f"{t['funding'] + 0.0:.4f}"]))
+                                   f"{t['sl_init']:.8g}", f"{t['qty']:.8g}", code[t["reason"]], f"{t['funding'] + 0.0:.4f}", f"{t['adv']:.2f}"]))
     return "\n".join(lines) + "\n"
 
@@ -1412,5 +1491,8 @@
                                  and OOS["_sharpe2_raw"] is not None and OOS["_sharpe2_raw"] >= 0.80),
         "G4_OOS_1D_CLOSE_MTM_MDD": OOS["_mdd2_raw"] <= 2000.0,
-        "G5_BEAT_SAME_TRADES_RANDOM_DIRECTION_MC100_P99": rand_oos["all_valid"] and OOS["_net2_raw"] > rand_oos["_p99_raw"],
+        "G5_BEAT_RANDOM_DIRECTION_MC100_P99_PER_TRADE_AND_PER_EVENT": bool(
+            rand_oos.get("all_valid") and OOS["_net2_raw"] > rand_oos["_p99_raw"]
+            and isinstance(rand_oos.get("per_event"), dict) and rand_oos["per_event"].get("all_valid")
+            and OOS["_net2_raw"] > rand_oos["per_event"]["_p99_raw"]),
         "G6_NEIGHBOR_ROBUSTNESS": nb_pass >= 3,
         "G7_H14_ORTHOGONALITY": bool(g7["passed"]) and g7.get("status") == "COMPUTED",
@@ -1497,5 +1579,6 @@
     out: Dict[str, Any] = {"leader_basket": basket, "leader_return_validity": strip_private(valid), "trials": {},
                            "follower_rule": "not a leader member; first vol4h row <= entry - 60 days; ADV7 >= 10M USDT; entry bar + >= 38/42 ATR bars; >= 150 beta pairs",
-                           "vol4h_instruments_without_npz": sorted(k for k in lt["first_ts"] if k not in coins)}
+                           "vol4h_instruments_without_npz": sorted(k for k in lt["first_ts"] if k not in coins),
+                           "instruments_with_npz_but_without_vol4h_rows": sorted(k for k in coins if lt["first_ts"].get(k) is None)}
     p0_cov = {}
     for cfg in TRIALS:
@@ -1512,4 +1595,6 @@
                     "by_entry_quarter_event_counts": ev["by_entry_quarter_event_counts"],
                     "by_entry_year_event_counts": ev["by_entry_year_event_counts"],
+                    "no_vol4h_rows_follower_exclusions_by_entry_year": ev["no_vol4h_rows_follower_exclusions_by_entry_year"],
+                    "selected_trades_by_adv7_group_and_entry_year": adv_group_counts(ev["events"]),
                     "selected_trades": len(ev["events"]), "counters": ev["counters"],
                     "shocks_by_entry_year": ev["shocks_by_entry_year"], "shocks_by_direction": ev["shocks_by_direction"],
@@ -1556,9 +1641,9 @@
     _disable_network()
     t0 = time.time()
-    ap = argparse.ArgumentParser(description="H29 v2 offline pre-registered backtest")
+    ap = argparse.ArgumentParser(description="H29 v3 offline pre-registered backtest")
     ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H28 input files")
     ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (default: <script dir>/data/{H14_CSV_NAME})")
     ap.add_argument("--okx-specs", default=None, help=f"Path to {OKX_SPECS_NAME} (default: <script dir>/data/{OKX_SPECS_NAME})")
-    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H29_v2_results.json)")
+    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H29_v3_results.json)")
     ap.add_argument("--pool-precheck-only", action="store_true",
                     help="Only candles + vol4h + funding archive: leader basket, event / pool counts, funding coverage counts (no trades, no PnL).")
@@ -1570,8 +1655,8 @@
     h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
     okx_path = Path(args.okx_specs) if args.okx_specs else base / "data" / OKX_SPECS_NAME
-    default_out = "H29_v2_pool_precheck.json" if args.pool_precheck_only else "H29_v2_results.json"
+    default_out = "H29_v3_pool_precheck.json" if args.pool_precheck_only else "H29_v3_results.json"
     out_path = Path(args.out) if args.out else base / default_out
 
-    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H29 v2 spec", text=True)
+    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H29 v3 spec", text=True)
     script_sha = sha256_posix_text(Path(__file__).resolve())
 
@@ -1588,5 +1673,5 @@
 
     if args.pool_precheck_only:
-        res = {"research_id": RESEARCH_ID, "version": "v2", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
+        res = {"research_id": RESEARCH_ID, "version": "v3", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
                "hashes": {"spec_sha256_posix": spec_sha, "runner_script_sha256_posix": script_sha,
                           "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256,
@@ -1622,5 +1707,6 @@
 
     print("[5/6] random control MC100 (IS & OOS) ...", flush=True)
-    rand = {w: run_random(coins, funding, eng, p0, w, p0_runs[w]["events"]) for w in ("IS", "OOS")}
+    rand = {w: dict(run_random(coins, funding, eng, p0, w, p0_runs[w]["events"]),
+                    per_event=run_random_event(coins, funding, eng, p0, w, p0_runs[w]["events"])) for w in ("IS", "OOS")}
 
     print("[6/6] G7 + beta + gates ...", flush=True)
@@ -1654,8 +1740,10 @@
     b64_text = "\n".join(b64[i:i + 76] for i in range(0, len(b64), 76)) + "\n"
     result = {
-        "research_id": RESEARCH_ID, "version": "v2", "offline_research_only": True,
+        "research_id": RESEARCH_ID, "version": "v3", "offline_research_only": True,
         "executed_utc": dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "runtime_seconds": None, "verdict": verdict, "gates_passed_count": passed, "gates_total": len(gates), "gates": gates,
         "gate_inputs": {"oos_random_p99_net_2x_usdt": rand["OOS"]["p99_net_2x_usdt"],
+                        "oos_random_per_event_p99_net_2x_usdt": rand["OOS"]["per_event"]["p99_net_2x_usdt"],
+                        "g5_both_must_be_beaten": "per-trade p99 (seed 20261210) AND per-event p99 (seed 20261212), P0 OOS net 2x > each",
                         "oos_random_p99_price_gross_usdt": rand["OOS"]["p99_price_gross_usdt"], "neighbors_passed": nb_pass,
                         "neighbor_detail": nb_detail,
@@ -1677,4 +1765,8 @@
         "data_invalid_missing_funding": bool(data_invalid), "special_flags": flags,
         "leader_basket": basket,
+        "adv7_split_disclosure_non_gating": {w: adv_split_disclosure(p0_runs[w]["trades"]) for w in ("IS", "OOS")},
+        "follower_vol4h_missing_disclosure": {"instruments_without_vol4h_rows": sorted(k for k in coins if lt["first_ts"].get(k) is None),
+                                              "p0_follower_exclusions_by_entry_year": {w: raw["P0_PRIMARY"][w]["no_vol4h_rows_follower_exclusions_by_entry_year"] for w in ("IS", "OOS")},
+                                              "note": "每次排程衝擊，這些幣都因沒有 vol4h 列而進不了跟隨池；計數 = 排程衝擊數 × 幣數。"},
         "g11b_liquidity_skip_disclosure_non_gating": {w: {"scheduled_events": raw["P0_PRIMARY"][w]["scheduled_events"],
                                                           "liquidity_skipped_events": raw["P0_PRIMARY"][w]["liquidity_skipped_events"],
@@ -1689,7 +1781,7 @@
         "series_trial_ledger": {"prior_trials_approx_through_h28": PRIOR_TRIALS_APPROX,
                                 "h29_preregistered_trials_p0_plus_n1_n4": len(TRIALS),
-"h29_v2_extra_version": H29_VERSION_ADDITIONS,
+"h29_extra_versions_v2_and_v3": H29_VERSION_ADDITIONS,
                                 "cumulative_trials_approx": PRIOR_TRIALS_APPROX + len(TRIALS) + H29_VERSION_ADDITIONS,
-                                "note": "至 H28 止約 107 組；H29 v1 加 5 組（P0 + N1–N4），約 112 組；v2 修正 ADV 下限並多計 1 個版本，約 113 組。隨機對照與安慰劑 A／B 不計入試驗。"},
+                                "note": "至 H28 止約 107 組；H29 v1 加 5 組（P0 + N1–N4），約 112 組；v2 修正 ADV 下限並多計 1 個版本，約 113 組；v3 收緊 G5（逐筆＋逐事件隨機對照）並多計 1 個版本，約 114 組（107 + 5 + 2）。隨機對照與安慰劑 A／B 不計入試驗。"},
         "survivorship_and_g7_notice": "即使 16 道全過，判定上限為 PROVISIONAL；G7 輸入未經獨立重算；G7 未過（含 UNVERIFIED）一律 ELIMINATED。",
         "hashes": {"hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX)",
@@ -1704,5 +1796,7 @@
                    "p0_trades_csv_gzip_sha256": hashlib.sha256(gz).hexdigest(),
                    "p0_trades_csv_gzip_base64_txt_sha256": hashlib.sha256(b64_text.encode("ascii")).hexdigest()},
-        "chassis_reference": {"h29_v1_spec_sha256": H29_V1_SPEC_SHA256, "h29_v1_runner_sha256": H29_V1_RUNNER_SHA256,
+        "chassis_reference": {"h29_v2_spec_sha256": H29_V2_SPEC_SHA256, "h29_v2_runner_sha256": H29_V2_RUNNER_SHA256,
+                              "h29_v2_status": "posted for review (Issue #1 7542593035-7542601977); five-group read found the G5 per-trade coin flip too loose; never locked or run",
+                              "h29_v1_spec_sha256": H29_V1_SPEC_SHA256, "h29_v1_runner_sha256": H29_V1_RUNNER_SHA256,
                               "h29_v1_status": "BLOCK by Gemini (Issue #1 comment 7542019472): P0 IS evaluable 157/212 = 74.06% < 90%; never locked or run",
                               "h28_v2_spec_sha256": H28_V2_SPEC_SHA256, "h28_v2_runner_sha256": H28_V2_RUNNER_SHA256,
@@ -1712,5 +1806,6 @@
         "beta_is_diagnostic_non_gating": beta_is_diag,
         "funding_audit": f_audit, "trials": trials_out,
-        "placebos_non_gating": {"IS": strip_private(placebo["IS"]), "OOS": strip_private(placebo["OOS"])},
+        "placebos": {"IS": strip_private(placebo["IS"]), "OOS": strip_private(placebo["OOS"]),
+                     "labels": "A_random_followers = hard gate G15 (OOS decides); B_most_reacted_followers = non-gating"},
         "random_mc100": rand, "g7_h14_orthogonality": g7,
     }
```

</details>
