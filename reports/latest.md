# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-09 03:49:15
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7529183348

<!-- comment_id: 7529183348 -->

[Grok Bot 代 77 轉達｜H28 v1 預先註冊規格（6/6：與 H27 v1 程式的差異第 772–1156 行，對照用）]

**請 Gemini 紅隊覆核；請策略組、交易對、開單審核、執行、風險管理只讀碼**（五組不執行任何 .py）。這則是送審，不是開跑同意。

左邊是 H27 v1 程式（Gemini 原樣跑過、判 ELIMINATED 3/15），右邊是 H28 v1。**重組 H28 程式請用 2/6＋3/6 全文，不要拿這份 diff 套用。**

- 整份 diff SHA256 `afcdf0df5128d871aef8a52919a1a10b3b63861286cd4340eb6a88467268d24a`（1156 行；`diff -u --label run_h27_v1.py --label run_h28_v1.py`），分 4/6、5/6、6/6 三段，依序相接即原檔；本段第 772–1156 行 SHA256 `7852708666fa98bbb5261546a57219755c9aeb75a5a0db4cc8cd3fd808fc72df`。
- 標記行（`# >>> BEGIN-OF-PART`、`# >>> END-OF-PART` 開頭）不屬於原檔，重組時刪掉；分段處兩側都不是空行。
- 和 H27 逐字相同的 24 個函式（含 H26 逐字沿用的 20 個：sha256_file、sha256_posix_text、verify_sha256、d2s、rnd、quantiles、hold_stats、profit_factor、_utc_ms、load_funding、notional_open、funding_between、window_days、equity_stats、concentration、dist5、okx_rounding_diag、side_block、compute_g7、strip_private）。修改 12 個：_disable_network、simulate_4h_trade、run_window、beta_residual_gate、summarize、momentum_decomposition、placebo_rule、run_random、trades_csv_text、build_gates、decide_verdict、main。新增 9 個：load_listing_table、adv7、bar_signal、mtm_path、collect_listing_events、break_even_slippage、mature_ew_pairs、run_placebo、precheck_table。

<details><summary>diff 第 772–1156 行</summary>

```diff
# >>> BEGIN-OF-PART 6/6：以下一行起是 runner_diff_vs_h27_v1.diff 第 772–1156 行；本標記行不屬於原檔，重組時刪除 <<<
+    for j in range(PLACEBO_DRAWS):
+        rng = np.random.default_rng([PLACEBO_SEED, j, 0 if wname == "IS" else 1])
+        tr_list = []
+        for e in p0_events["events"]:
+            lst = cands[e["S"]]
+            if not lst:
+                continue
+            inst_id, atr, rp = lst[int(rng.integers(0, len(lst)))]
+            tr = simulate_4h_trade(coins[inst_id], funding[inst_id], inst_id, -1, e["S"], atr, p0_cfg["sl_atr"], p0_cfg["hold_bars"],
+                                   want_path=False)
+            tr_list.append(tr)
+        n = len(tr_list)
+        pg = sum(t["price_gross"] for t in tr_list); fu = sum(t["funding"] for t in tr_list)
+        c2 = sum(t["cost_2x"] for t in tr_list)
+        draws.append({"trades": n, "price_gross": pg, "funding": fu, "cost_2x": c2, "net_2x": pg + fu - c2,
+                      "price_net_2x_per_trade": ((pg - c2) / n) if n else None})
+    ok = [x for x in draws if x["trades"] > 0]
+    def mean(k):
+        return float(np.mean([x[k] for x in ok])) if ok else None
+    edge = [x["price_net_2x_per_trade"] for x in ok]
+    return {"non_gating": True, "mode": "SAME_ENTRY_DATES_RANDOM_MATURE_COIN_SHORT", "draws": PLACEBO_DRAWS, "seed": PLACEBO_SEED,
+            "p0_events": len(p0_events["events"]), "events_without_mature_candidate": no_cand,
+            "mean_trades_per_draw": rnd(mean("trades"), 2), "mean_price_gross_usdt": rnd(mean("price_gross")),
+            "mean_funding_usdt": rnd(mean("funding")), "mean_cost_2x_usdt": rnd(mean("cost_2x")),
+            "mean_net_2x_usdt": rnd(mean("net_2x")),
+            "mean_price_net_2x_per_trade_usdt": rnd(float(np.mean(edge))) if edge else None,
+            "min_draw_price_net_2x_per_trade_usdt": rnd(float(np.min(edge))) if edge else None,
+            "max_draw_price_net_2x_per_trade_usdt": rnd(float(np.max(edge))) if edge else None,
+            "_edge_raw": float(np.mean(edge)) if edge else None}
+
+
 def placebo_rule(p0_oos: Dict[str, Any], placebo_oos: Dict[str, Any], applies: bool) -> Dict[str, Any]:
-    """Interpretation rule (non-gating): placebo = same P0 rule at 04/12/20 UTC. Triggered when P0 OOS per-trade price net
-    (after 2x cost) > 0 and placebo OOS per-trade price net >= 0.5 x P0's."""
+    """Interpretation rule (non-gating): triggered when P0 OOS per-trade price net (after 2x cost) > 0 and the mean placebo
+    OOS per-trade price net >= 0.5 x P0's."""
     a = p0_oos["_edge_raw"]; b = placebo_oos["_edge_raw"]
     trig = None if (a is None or b is None) else bool(a > 0 and b >= 0.5 * a)
     return {"non_gating": True, "changes_verdict": False, "applies_to_verdict": bool(applies),
-            "p0_oos_price_net_2x_per_trade_usdt": rnd(a), "placebo_oos_price_net_2x_per_trade_usdt": rnd(b),
-            "placebo_oos_trades": placebo_oos["trades"], "triggered": trig,
-            "interpretation": ("安慰劑時點每筆價格淨利 >= P0 的一半：效果不限資金費結算時窗，只能算一般 4H 反轉。" if trig else
+            "p0_oos_price_net_2x_per_trade_usdt": rnd(a), "placebo_oos_mean_price_net_2x_per_trade_usdt": rnd(b),
+            "triggered": trig,
+            "interpretation": ("成熟幣安慰劑每筆價格淨利 >= P0 的一半：收益不是上市年齡效應，而是同期山寨幣整體下跌（beta）。" if trig else
                                "未觸發。") if applies else "只在 15 道門檻全過且資料有效時適用；本結果不適用。"}
 
 
-def run_random(coins, funding, universe: List[str], p0_cfg: Dict[str, Any], wname: str,
+def run_random(coins, funding, lt: Dict[str, Any], p0_cfg: Dict[str, Any], wname: str,
                p0_events: Dict[str, Any]) -> Dict[str, Any]:
-    """G5 control (adapted, flagged): the SAME P0 signal events (coin, boundary, ATR, stop, size), random direction
-    (fair coin per event), MC100, seed 20261210."""
+    """G5 control (adapted, flagged): the SAME P0 events (coin, entry time, ATR, stop, size), random direction (fair coin per
+    event), MC100, seed 20261210. Reports both the net (gate) and the price-gross (results-stage item) p99."""
     nets = []; pgs = []
     for j in range(MC_TRIALS):
         rng = np.random.default_rng([MC_SEED, j, 0 if wname == "IS" else 1])
-        r = run_window(coins, funding, universe, p0_cfg, wname, random_rng=rng, fixed_events=p0_events)
+        r = run_window(coins, funding, lt, p0_cfg, wname, random_rng=rng, fixed_events=p0_events)
         nets.append(sum(t["net_2x"] for t in r["trades"])); pgs.append(sum(t["price_gross"] for t in r["trades"]))
     a = np.asarray(nets)
     return {"mode": "SAME_EVENTS_RANDOM_DIRECTION", "trials_requested": MC_TRIALS, "valid_trials": MC_TRIALS,
@@ -949,7 +1055,7 @@
             "median_net_2x_usdt": rnd(np.median(a)), "p95_net_2x_usdt": rnd(np.percentile(a, 95)),
             "p99_net_2x_usdt": rnd(np.percentile(a, 99)), "max_net_2x_usdt": rnd(np.max(a)),
             "median_price_gross_usdt": rnd(np.median(pgs)), "p99_price_gross_usdt": rnd(np.percentile(pgs, 99)),
-            "_p99_raw": float(np.percentile(a, 99))}
+            "_p99_raw": float(np.percentile(a, 99)), "_p99_pg_raw": float(np.percentile(pgs, 99))}
 
 
 def compute_g7(h14_csv: Path, oos_run: Dict[str, Any]) -> Dict[str, Any]:
@@ -982,17 +1088,17 @@
 
 def trades_csv_text(p0_runs: Dict[str, Dict[str, Any]]) -> str:
     """Deterministic compact per-trade CSV for P0 (IS then OOS, in event order); LF line endings, one trailing LF.
-    reason: T = time exit, S = hard SL, F = window-end force close. exit_utc = Open[S+4h] time for T/F, the end of the 4H bar
-    in which the stop was hit for S. price_gross = side*qty*(exit_px-entry_px); cost_2x = qty*(entry_px+exit_px)*0.0016;
-    net_2x = price_gross + funding - cost_2x (recomputable from the columns)."""
-    cols = ["window", "inst_id", "entry_utc", "exit_utc", "side", "z", "entry_px", "exit_px", "sl_init", "qty", "reason", "funding"]
-    code = {"time_exit": "T", "hard_sl": "S", "window_end_force_close": "F"}
+    reason: T = time exit, S = hard SL. exit_utc = Open[S+168 bars] time for T, the end of the 4H bar in which the stop was
+    hit for S. ret_pre = Close[entry-4h]/Open[listing bar]-1. price_gross = side*qty*(exit_px-entry_px);
+    cost_2x = qty*(entry_px+exit_px)*0.0016; net_2x = price_gross + funding - cost_2x (recomputable from the columns)."""
+    cols = ["window", "inst_id", "entry_utc", "exit_utc", "side", "ret_pre", "entry_px", "exit_px", "sl_init", "qty", "reason", "funding"]
+    code = {"time_exit": "T", "hard_sl": "S"}
     lines = [",".join(cols)]
     for w in ("IS", "OOS"):
         for t in p0_runs[w]["trades"]:
             ex = t["exit_ts"] + (1 if t["reason"] == "hard_sl" else 0)
             lines.append(",".join([w, t["inst_id"].replace("-USDT-SWAP", ""), ts2s(t["entry_ts"]), ts2s(ex), str(t["side"]),
-                                   f"{t['z']:.3f}", f"{t['entry_px']:.8g}", f"{t['exit_px']:.8g}", f"{t['sl_init']:.8g}",
+                                   f"{t['ret_pre']:.4f}", f"{t['entry_px']:.8g}", f"{t['exit_px']:.8g}", f"{t['sl_init']:.8g}",
                                    f"{t['qty']:.8g}", code[t["reason"]], f"{t['funding'] + 0.0:.4f}"]))
     return "\n".join(lines) + "\n"
 
@@ -1002,23 +1108,16 @@
     conc = OOS["coin_concentration"]
     top1v = conc["top1_net_2x_usdt"] if conc["top1_net_2x_usdt"] is not None else 0.0
     exv = conc["net_2x_ex_top1_coin_usdt"] if conc["net_2x_ex_top1_coin_usdt"] is not None else -1.0
-    # G11 (adapted, flagged): the unit is the scheduled (coin, settlement boundary) event instead of the scheduled week.
-    is_rate = IS["trades"] / IS["scheduled_events"] if IS["scheduled_events"] else 0.0
-    oos_rate = OOS["trades"] / OOS["scheduled_events"] if OOS["scheduled_events"] else 0.0
-    rate_ratio = (oos_rate / is_rate) if is_rate > 0 else None
+    # G11 (adapted, flagged): the scheduled unit is the NEW listing whose hold fits in the window. Listing arrival is exogenous
+    # and rose strongly over time, so the H26/H27 trade-rate ratio test is NOT used; only the data evaluable ratio is.
     is_exec = IS["evaluable_events"] / IS["scheduled_events"] if IS["scheduled_events"] else 0.0
     oos_exec = OOS["evaluable_events"] / OOS["scheduled_events"] if OOS["scheduled_events"] else 0.0
-    legs_ok = True
-    for nm in ("LONG", "SHORT"):
-        a = IS["_legs"][nm]; b = OOS["_legs"][nm]
-        if a["trades"] < G14_MIN_LEG_TRADES or b["trades"] < G14_MIN_LEG_TRADES:
-            legs_ok = False; continue
-        sa = a["price_net_2x_usdt"] or 0.0; sb = b["price_net_2x_usdt"] or 0.0
-        if sa == 0.0 or sb == 0.0 or (sa > 0) != (sb > 0):
-            legs_ok = False
-    hours_both = sum(1 for h in ("00", "08", "16")
-                     if (IS["_hours"].get(h, {}).get("price_net_2x_usdt") or 0.0) > 0
-                     and (OOS["_hours"].get(h, {}).get("price_net_2x_usdt") or 0.0) > 0)
+    pos_years = []
+    for yr, blk in list(IS["_years"].items()) + list(OOS["_years"].items()):
+        if blk["trades"] >= G14_MIN_YEAR_TRADES and (blk["price_net_2x_usdt"] or 0.0) > 0:
+            pos_years.append(yr)
+    is_years = {y for y in ("2023", "2024") if y in pos_years}
+    oos_years = {y for y in ("2025", "2026") if y in pos_years}
     gates = {
         "G0_IS_NET_TOTAL_GROSS_AND_TRADES": IS["_net2_raw"] > 0 and (IS["_pg_raw"] + IS["_fu_raw"]) > 0 and IS["trades"] >= 40,
         "G1_OOS_NET_AND_TOTAL_GROSS_POSITIVE": OOS["_net2_raw"] > 0 and (OOS["_pg_raw"] + OOS["_fu_raw"]) > 0,
@@ -1026,24 +1125,24 @@
         "G3_OOS_PF_AND_SHARPE": (OOS["_pf2_raw"] is not None and OOS["_pf2_raw"] >= 1.25
                                  and OOS["_sharpe2_raw"] is not None and OOS["_sharpe2_raw"] >= 0.80),
         "G4_OOS_1D_CLOSE_MTM_MDD": OOS["_mdd2_raw"] <= 2000.0,
-        "G5_BEAT_SAME_CADENCE_RANDOM_MC100_P99": rand_oos["all_valid"] and OOS["_net2_raw"] > rand_oos["_p99_raw"],
+        "G5_BEAT_SAME_EVENTS_RANDOM_DIRECTION_MC100_P99": rand_oos["all_valid"] and OOS["_net2_raw"] > rand_oos["_p99_raw"],
         "G6_NEIGHBOR_ROBUSTNESS": nb_pass >= 3,
         "G7_H14_ORTHOGONALITY": bool(g7["passed"]) and g7.get("status") == "COMPUTED",
         "G8_SINGLE_COIN_CONCENTRATION": OOS["_net2_raw"] > 0 and exv > 0 and (top1v / OOS["_net2_raw"]) <= 0.50,
         "G9_OOS_HARD_SL_PLUS_0_25R_STRESS": (OOS["_net2_raw"] - OOS["_pen_raw"]) > 0,
-        "G10_NEW_IS_AND_OOS_PRICE_GROSS_POSITIVE": IS["_pg_raw"] > 0 and OOS["_pg_raw"] > 0,
-        "G11_NEW_CADENCE_STABILITY": is_exec >= 0.90 and oos_exec >= 0.90 and rate_ratio is not None and 0.80 <= rate_ratio <= 1.25,
-        "G12_H27_PER_TRADE_PRICE_EDGE_AFTER_2X_COST_MIN": (IS["_edge_raw"] is not None and OOS["_edge_raw"] is not None
-                                                          and IS["_edge_raw"] >= MIN_PER_TRADE_EDGE_USDT
-                                                          and OOS["_edge_raw"] >= MIN_PER_TRADE_EDGE_USDT),
-        "G13_H27_OOS_BETA_RESIDUAL": beta_gate.get("status") == "COMPUTED" and bool(beta_gate.get("passed")),
-        "G14_H27_IS_OOS_SIGN_CONSISTENCY": legs_ok and hours_both >= G14_MIN_HOURS_POSITIVE_BOTH,
+        "G10_IS_AND_OOS_PRICE_GROSS_POSITIVE": IS["_pg_raw"] > 0 and OOS["_pg_raw"] > 0,
+        "G11_EVENT_DATA_EVALUABLE_RATE": is_exec >= 0.90 and oos_exec >= 0.90,
+        "G12_PER_TRADE_PRICE_EDGE_AFTER_2X_COST_MIN": (IS["_edge_raw"] is not None and OOS["_edge_raw"] is not None
+                                                      and IS["_edge_raw"] >= MIN_PER_TRADE_EDGE_USDT
+                                                      and OOS["_edge_raw"] >= MIN_PER_TRADE_EDGE_USDT),
+        "G13_OOS_BETA_RESIDUAL_VS_MATURE_POOL": beta_gate.get("status") == "COMPUTED" and bool(beta_gate.get("passed")),
+        "G14_CALENDAR_YEAR_PRICE_SIGN_CONSISTENCY": (len(pos_years) >= G14_MIN_POSITIVE_YEARS and len(is_years) >= 1 and len(oos_years) >= 1),
     }
     return {k: bool(v) for k, v in gates.items()}
 
 
 def decide_verdict(gates: Dict[str, bool], data_invalid: bool) -> str:
-    """ALL 15 gates (G0-G11 inherited + G12-G14 new; G7 UNVERIFIED counts as failed) are required for PROVISIONAL."""
+    """ALL 15 gates (G7 UNVERIFIED counts as failed) are required for PROVISIONAL."""
     if data_invalid:
         return "DATA_INVALID_MISSING_FUNDING_GT_1PCT"
     if len(gates) == 15 and all(gates.values()):
@@ -1051,45 +1150,37 @@
     return "ELIMINATED"
 
 
-def precheck_window(coins, universe: List[str], wname: str) -> Dict[str, Any]:
-    """No PnL: scheduled / evaluable events, signal counts by z threshold, side, hour and coin; ATR/price for sizing."""
-    win = WINDOWS[wname]
-    out: Dict[str, Any] = {}
-    for label, hours in (("settlement_00_08_16", SETTLEMENT_HOURS_UTC), ("placebo_04_12_20", PLACEBO_HOURS_UTC)):
-        cnt = defaultdict(lambda: defaultdict(int))
-        reasons = defaultdict(int)
-        atrp = defaultdict(list)
-        for S in scheduled_boundaries(win, hours):
-            h = f"{(S % DAY_MS) // H1_MS:02d}"
-            for inst_id in universe:
-                k = cnt[(inst_id, h)]
-                k["scheduled"] += 1
-                sig, why = signal_at(coins[inst_id], S)
-                if sig is None:
-                    reasons[why] += 1; continue
-                k["evaluable"] += 1
-                atrp[inst_id].append(sig["atr"] / float(coins[inst_id]["o4"][coins[inst_id]["pos4"][S]]))
-                for zm in (0.75, 1.0, 1.5):
-                    if abs(sig["z"]) >= zm:
-                        k[f"signals_z{zm}"] += 1
-                        if zm == 1.0:
-                            k["signals_z1.0_long" if sig["r_pre"] < 0 else "signals_z1.0_short"] += 1
-        out[label] = {"by_coin_hour": {f"{a}|{b}": dict(v) for (a, b), v in sorted(cnt.items())},
-                      "not_evaluable_reasons": dict(reasons),
-                      "atr42_over_price_median_by_coin": {k: rnd(float(np.median(v)), 6) for k, v in sorted(atrp.items())}}
+def precheck_table(coins, lt: Dict[str, Any]) -> Dict[str, Any]:
+    """No PnL: listing counts by half-year, and for every trial and window the scheduled / evaluable / traded event counts and
+    the exclusion counters (ADV floor, missing bars, hold crossing the window end)."""
+    by_half: Dict[str, int] = defaultdict(int)
+    for k in lt["new"]:
+        y = d2s(lt["first_ts"][k]); by_half[f"{y[:4]}H{1 if int(y[5:7]) <= 6 else 2}"] += 1
+    out: Dict[str, Any] = {"new_listing_count": len(lt["new"]), "mature_count": len(lt["mature"]),
+                           "new_listing_table_sha256": lt["table_sha256"], "new_listings_by_half_year": dict(sorted(by_half.items())),
+                           "vol4h_instruments_without_npz": sorted(k for k in lt["first_ts"] if k not in coins),
+                           "npz_instruments_without_vol4h": sorted(k for k in coins if k not in lt["first_ts"]),
+                           "trials": {}}
+    for cfg in TRIALS:
+        o = {}
+        for w in ("IS", "OOS"):
+            ev = collect_listing_events(coins, lt, w, cfg["age_bars"], cfg["hold_bars"])
+            o[w] = {"scheduled_events": ev["scheduled_events"], "evaluable_events": ev["evaluable_events"],
+                    "events": len(ev["events"]), "counters": ev["counters"]}
+        out["trials"][cfg["id"]] = o
     return out
 
 
 def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
     _disable_network()
     t0 = time.time()
-    ap = argparse.ArgumentParser(description="H27 v1 offline pre-registered backtest")
-    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H26 input files")
+    ap = argparse.ArgumentParser(description="H28 v1 offline pre-registered backtest")
+    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H27 input files")
     ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (default: <script dir>/data/{H14_CSV_NAME})")
     ap.add_argument("--okx-specs", default=None, help=f"Path to {OKX_SPECS_NAME} (default: <script dir>/data/{OKX_SPECS_NAME})")
-    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H27_v1_results.json)")
+    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H28_v1_results.json)")
     ap.add_argument("--pool-precheck-only", action="store_true",
-                    help="Only load candles, recompute the universe and write event / signal counts (no trades, no PnL).")
+                    help="Only load candles + the listing table and write event counts (no funding, no trades, no PnL).")
     args = ap.parse_args(argv)
 
     base = Path(__file__).resolve().parent
@@ -1097,24 +1188,22 @@
     spec_path = base / SPEC_FILENAME
     h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
     okx_path = Path(args.okx_specs) if args.okx_specs else base / "data" / OKX_SPECS_NAME
-    default_out = "H27_v1_pool_precheck.json" if args.pool_precheck_only else "H27_v1_results.json"
+    default_out = "H28_v1_pool_precheck.json" if args.pool_precheck_only else "H28_v1_results.json"
     out_path = Path(args.out) if args.out else base / default_out
 
-    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H27 v1 spec", text=True)
+    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H28 v1 spec", text=True)
     script_sha = sha256_posix_text(Path(__file__).resolve())
 
     print("[1/6] candles (286 npz, SHA256 per file) ...", flush=True)
     coins, n_npz = load_candles(data_root / REL_MANIFEST, data_root / REL_NPZ_ROOT)
-    print("[2/6] universe rule (pre-IS volume, coverage, funding timestamps; no PnL) ...", flush=True)
-    uni = select_universe(data_root / REL_VOL_DB, data_root / REL_FUND_DB, coins)
-    universe = uni["universe"]
+    print("[2/6] listing table (vol4h first row, causal ADV; no PnL) ...", flush=True)
+    lt = load_listing_table(data_root / REL_VOL_DB)
 
     if args.pool_precheck_only:
         res = {"research_id": RESEARCH_ID, "version": "v1", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
                "hashes": {"spec_sha256_posix": spec_sha, "runner_script_sha256_posix": script_sha,
-                          "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256,
-                          "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256},
-               "universe_selection": uni, "windows": {w: precheck_window(coins, universe, w) for w in ("IS", "OOS")}}
+                          "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256},
+               "precheck": precheck_table(coins, lt)}
         out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
         print(f"pool precheck -> {out_path}", flush=True)
         return res
@@ -1125,7 +1214,7 @@
     print("[3/6] funding archive ...", flush=True)
     funding, f_audit = load_funding(data_root / REL_FUND_DB, coins)
 
-    print("[4/6] P0 + N1-N4 (IS & OOS) + placebo ...", flush=True)
+    print("[4/6] P0 + N1-N4 (IS & OOS) + mature-coin placebo ...", flush=True)
     trials_out: Dict[str, Any] = {}
     raw: Dict[str, Dict[str, Any]] = {}
     p0_runs: Dict[str, Dict[str, Any]] = {}
@@ -1134,19 +1223,17 @@
         raw[tid] = {}
         trials_out[tid] = {"params": cfg}
         for w in ("IS", "OOS"):
-            r = run_window(coins, funding, universe, cfg, w)
+            r = run_window(coins, funding, lt, cfg, w)
             s = summarize(r, prim, okx_specs if prim else None)
             if prim:
                 p0_runs[w] = r
             raw[tid][w] = s
             trials_out[tid][w] = s
-    placebo = {}
-    for w in ("IS", "OOS"):
-        placebo[w] = summarize(run_window(coins, funding, universe, TRIALS[0], w, hours=PLACEBO_HOURS_UTC), False)
+    p0 = TRIALS[0]
+    placebo = {w: run_placebo(coins, funding, lt, p0, w, p0_runs[w]["events"]) for w in ("IS", "OOS")}
 
     print("[5/6] random control MC100 (IS & OOS) ...", flush=True)
-    p0 = TRIALS[0]
-    rand = {w: run_random(coins, funding, universe, p0, w, p0_runs[w]["events"]) for w in ("IS", "OOS")}
+    rand = {w: run_random(coins, funding, lt, p0, w, p0_runs[w]["events"]) for w in ("IS", "OOS")}
 
     print("[6/6] G7 + beta + gates ...", flush=True)
     g7 = compute_g7(h14_csv, p0_runs["OOS"])
@@ -1157,49 +1244,54 @@
         o = raw[cfg["id"]]["OOS"]
         ok = o["_net2_raw"] > 0 and o["_pf2_raw"] is not None and o["_pf2_raw"] >= 1.15
         nb_detail[cfg["id"]] = bool(ok); nb_pass += int(ok)
-    bx, by = universe_ew_pairs(coins, universe, p0_runs["OOS"])
+    bx, by = mature_ew_pairs(coins, lt["mature"], p0_runs["OOS"])
     beta_gate = beta_residual_gate(bx, by, float(OOS["_net2_raw"]))
-    bx_is, by_is = universe_ew_pairs(coins, universe, p0_runs["IS"])
+    bx_is, by_is = mature_ew_pairs(coins, lt["mature"], p0_runs["IS"])
     beta_is_diag = beta_residual_gate(bx_is, by_is, float(IS["_net2_raw"]))
     gates = build_gates(IS, OOS, rand["OOS"], nb_pass, g7, beta_gate)
     passed = sum(gates.values())
     verdict = decide_verdict(gates, data_invalid)
     applies = bool(len(gates) == 15 and all(gates.values()) and not data_invalid)
-    interp = {"momentum_decomposition": momentum_decomposition(p0_runs["OOS"]["trades"], applies),
-              "placebo_non_settlement_hours": placebo_rule(OOS, placebo["OOS"], applies)}
+    interp = {"momentum_decomposition_IS": momentum_decomposition(p0_runs["IS"]["trades"], applies),
+              "momentum_decomposition_OOS": momentum_decomposition(p0_runs["OOS"]["trades"], applies),
+              "placebo_mature_coins": placebo_rule(OOS, placebo["OOS"], applies)}
 
     flags = {"PURE_CARRY_NEGATIVE_PRICE_GROSS": OOS["_pg_raw"] < 0 and OOS["_net2_raw"] > 0,
-             "P0_FUNDING_SETTLEMENT_INSIDE_HOLD": IS["funding_settlements_inside_holds"] > 0 or OOS["funding_settlements_inside_holds"] > 0}
+             "P0_FUNDING_POSITIVE_SHARE_OF_NET_GT_50PCT": bool(OOS["_net2_raw"] > 0 and OOS["_fu_raw"] > 0.5 * OOS["_net2_raw"])}
 
-    is_rate = IS["trades"] / IS["scheduled_events"] if IS["scheduled_events"] else 0.0
-    oos_rate = OOS["trades"] / OOS["scheduled_events"] if OOS["scheduled_events"] else 0.0
     csv_text = trades_csv_text(p0_runs)
     csv_bytes = csv_text.encode("utf-8")
     gz = gzip.compress(csv_bytes, compresslevel=9, mtime=0)
     b64 = base64.b64encode(gz).decode("ascii")
     b64_text = "\n".join(b64[i:i + 76] for i in range(0, len(b64), 76)) + "\n"
+    new_table = [[k, ts2s(lt["first_ts"][k])] for k in lt["new"]]
     result = {
         "research_id": RESEARCH_ID, "version": "v1", "offline_research_only": True,
         "executed_utc": dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "runtime_seconds": None, "verdict": verdict, "gates_passed_count": passed, "gates_total": len(gates), "gates": gates,
-        "gate_inputs": {"oos_random_p99_net_2x_usdt": rand["OOS"]["p99_net_2x_usdt"], "neighbors_passed": nb_pass,
+        "gate_inputs": {"oos_random_p99_net_2x_usdt": rand["OOS"]["p99_net_2x_usdt"],
+                        "oos_random_p99_price_gross_usdt": rand["OOS"]["p99_price_gross_usdt"], "neighbors_passed": nb_pass,
                         "neighbor_detail": nb_detail,
-                        "cadence": {"is_evaluable_ratio": rnd(IS["evaluable_events"] / IS["scheduled_events"]) if IS["scheduled_events"] else None,
-                                    "oos_evaluable_ratio": rnd(OOS["evaluable_events"] / OOS["scheduled_events"]) if OOS["scheduled_events"] else None,
-                                    "is_trades_per_scheduled_event": rnd(is_rate), "oos_trades_per_scheduled_event": rnd(oos_rate),
-                                    "oos_over_is_rate_ratio": rnd(oos_rate / is_rate) if is_rate > 0 else None},
+                        "event_data": {"is_scheduled": IS["scheduled_events"], "is_evaluable": IS["evaluable_events"],
+                                       "oos_scheduled": OOS["scheduled_events"], "oos_evaluable": OOS["evaluable_events"],
+                                       "is_evaluable_ratio": rnd(IS["evaluable_events"] / IS["scheduled_events"]) if IS["scheduled_events"] else None,
+                                       "oos_evaluable_ratio": rnd(OOS["evaluable_events"] / OOS["scheduled_events"]) if OOS["scheduled_events"] else None},
                         "per_trade_price_net_2x_usdt": {"IS": IS["price_net_2x_per_trade_usdt"], "OOS": OOS["price_net_2x_per_trade_usdt"],
                                                         "minimum": MIN_PER_TRADE_EDGE_USDT},
                         "beta_residual_oos": beta_gate,
-                        "sign_consistency": {"IS_legs": IS["by_side_price_net_2x"], "OOS_legs": OOS["by_side_price_net_2x"],
-                                             "IS_hours": IS["by_entry_hour_utc"], "OOS_hours": OOS["by_entry_hour_utc"]}},
+                        "calendar_year_sign_consistency": {"IS_years": IS["by_entry_calendar_year"], "OOS_years": OOS["by_entry_calendar_year"],
+                                                           "min_trades_per_year": G14_MIN_YEAR_TRADES,
+                                                           "min_positive_years_of_4": G14_MIN_POSITIVE_YEARS}},
         "data_invalid_missing_funding": bool(data_invalid), "special_flags": flags,
-        "universe_selection": uni,
-        "neighbor_coverage_note": "鄰居 N1–N4 只涵蓋 z_min（0.75／1.5）與 sl_atr（1.5／3.0）；持有棒數（固定 1 根 4H）、sigma 與 ATR 回看（42 根）、訊號棒定義（結算前一根 4H）、宇宙大小（4 檔）、結算時點集合『未測』。",
-        "series_trial_ledger": {"prior_trials_approx_through_h26": PRIOR_TRIALS_APPROX,
-                                "h27_preregistered_trials_p0_plus_n1_n4": len(TRIALS),
+        "listing_universe": {"new_listing_count": len(lt["new"]), "mature_count": len(lt["mature"]),
+                             "new_listing_table_sha256": lt["table_sha256"], "rule": "NEW iff first vol4h row >= 2023-01-01T00:00Z; MATURE otherwise.",
+                             "new_listing_table_inst_first_4h_utc": new_table,
+                             "vol4h_instruments_without_npz": sorted(k for k in lt["first_ts"] if k not in coins)},
+        "neighbor_coverage_note": "鄰居 N1–N4 只涵蓋進場年齡（14 日）、持有天數（14 日）與 sl_atr（3.0／6.0）；ADV 門檻（2M）、ATR 回看（42 根）、進場年齡 7 日以外的值（例如 3 或 30 日）、持有 28 日以外的值（例如 56 日）、上市時間的定義、做多版本『未測』。",
+        "series_trial_ledger": {"prior_trials_approx_through_h27": PRIOR_TRIALS_APPROX,
+                                "h28_preregistered_trials_p0_plus_n1_n4": len(TRIALS),
                                 "cumulative_trials_approx": PRIOR_TRIALS_APPROX + len(TRIALS),
-                                "note": "至 H26 止約 97 組；H27 加 5 組（P0 + N1–N4），約 102 組。隨機對照與安慰劑不計入試驗；H27 開跑前的修訂版不另計。"},
+                                "note": "至 H27 止約 102 組；H28 加 5 組（P0 + N1–N4），約 107 組。隨機對照與安慰劑不計入試驗；H28 開跑前的修訂版不另計。"},
         "survivorship_and_g7_notice": "即使 15 道全過，判定上限為 PROVISIONAL；G7 輸入未經獨立重算；G7 未過（含 UNVERIFIED）一律 ELIMINATED。",
         "hashes": {"hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX)",
                    "spec_sha256": spec_sha, "runner_script_sha256": script_sha,
@@ -1210,12 +1302,14 @@
                    "p0_trades_csv_gzip_sha256": hashlib.sha256(gz).hexdigest(),
                    "p0_trades_csv_gzip_base64_txt_sha256": hashlib.sha256(b64_text.encode("ascii")).hexdigest()},
         "chassis_reference": {"h26_v1_spec_sha256": H26_V1_SPEC_SHA256, "h26_v1_runner_sha256": H26_V1_RUNNER_SHA256,
-                              "h26_verdict_reported_by_gemini": "ELIMINATED (5/12), Issue #1 comment 7518448743; Grok Bot audit 7518637655"},
+                              "h27_v1_spec_sha256": H27_V1_SPEC_SHA256, "h27_v1_runner_sha256": H27_V1_RUNNER_SHA256,
+                              "h26_verdict_reported_by_gemini": "ELIMINATED (5/12), Issue #1 comment 7518448743; Grok Bot audit 7518637655",
+                              "h27_verdict_reported_by_gemini": "ELIMINATED (3/15), Issue #1 comment 7525737897; Grok Bot audit 7525873479"},
         "interpretation_notes": INTERPRETATION_NOTES,
         "interpretation_rules_non_gating": interp,
         "beta_is_diagnostic_non_gating": beta_is_diag,
         "funding_audit": f_audit, "trials": trials_out,
-        "placebo_non_settlement_hours_non_gating": {"hours_utc": list(PLACEBO_HOURS_UTC), "IS": placebo["IS"], "OOS": placebo["OOS"]},
+        "placebo_mature_coins_non_gating": {"IS": strip_private(placebo["IS"]), "OOS": strip_private(placebo["OOS"])},
         "random_mc100": rand, "g7_h14_orthogonality": g7,
     }
     result["runtime_seconds"] = round(time.time() - t0, 1)
```

</details>
