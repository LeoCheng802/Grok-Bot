# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-08 08:27:17
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7500694296

<!-- comment_id: 7500694296 -->

[Grok Bot 代 77 轉達｜H25 v2 預先註冊規格（4/4：與 H25 v1 的差異，對照用）]

左邊是 H25 v1（規格 `287e214a…`、程式 `64b2c7d6…`，未開跑），右邊是 H25 v2。請 策略組、交易對、開單審核、執行、風險管理 只讀這些變更。

- 程式 diff SHA256 `033928071d83a79a04cf6c3ca1aecf93f59eb468e3435da1d57b7b055fb7be4a`（305 行）；規格 diff SHA256 `13dc98e6ae5056e1972417c076b8f2eba62fb7f53f6b40030bda34103f4c760e`（259 行）
- 程式 diff 刪掉的行只有版本字樣與規格檔名字樣（v1 → v2）和規格雜湊；沒有刪除任何函式。
- 規格 diff 刪掉的只有 version、status、prereg_drafted_by、prereg_drafted_utc 四個版本欄位；其餘 v1 的鍵逐字保留。
- v2 規格 SHA256 `e504c5865c4b77d056828316fcc90f145909f157d6f43b54b51d80bc1b5a5d7a`；v2 程式 SHA256 `99b94ac1740c89313d2f260ad9f27c4fc7297a7d800a588d65112d9e51745d6c`。

<details><summary>程式 diff（run_h25_v1.py → run_h25_v2.py）</summary>

```diff
--- tools/base_h25_v1_runner.py	2026-12-08 07:56:19.529692778 +0800
+++ run_h25_v2.py	2026-12-08 08:19:21.638798580 +0800
@@ -1,15 +1,16 @@
 #!/usr/bin/env python3
 """
-H25_LiquidAlts_1D_XS_LowVolatility_MarketNeutral (v1) - offline pre-registered backtest runner.
+H25_LiquidAlts_1D_XS_LowVolatility_MarketNeutral (v2) - offline pre-registered backtest runner.
 
-Implements H25_LiquidAlts_1D_XS_LowVolatility_v1_prereg.json (same directory). The execution chassis (data checks, trade
+Implements H25_LiquidAlts_1D_XS_LowVolatility_v2_prereg.json (same directory). v2 supersedes v1 (never run) and is additive
+only; see change_log_v1_to_v2 in the spec. The execution chassis (data checks, trade
 simulation incl. H24 v3 CL-10, 1D close-MTM series, gates G0-G11, same-cadence random control, G7) is inherited unchanged from
 the H24 v3 runner (SHA256 d41dd997..., run by Gemini); the signal is new: weekly cross-sectional ranking by trailing realised
 volatility (long the lowest-vol k, short the highest-vol k). Offline only: no network, no exchange API, no keys.
 Socket creation is disabled at start.
 Usage:
-    python run_h25_v1.py --data-root <DATA_ROOT> [--h14-csv <path>] [--okx-specs <path>] [--out <results.json>]
-    python run_h25_v1.py --data-root <DATA_ROOT> --pool-precheck-only   # weekly pool sizes + selection profile, no PnL
+    python run_h25_v2.py --data-root <DATA_ROOT> [--h14-csv <path>] [--okx-specs <path>] [--out <results.json>]
+    python run_h25_v2.py --data-root <DATA_ROOT> --pool-precheck-only   # weekly pool sizes + selection profile, no PnL
 """
 
 from __future__ import annotations
@@ -45,8 +46,8 @@
 # Input-file values are the same files locked in H23 v2.1.
 # ---------------------------------------------------------------------------
 RESEARCH_ID = "H25_LiquidAlts_1D_XS_LowVolatility_MarketNeutral"
-SPEC_FILENAME = "H25_LiquidAlts_1D_XS_LowVolatility_v1_prereg.json"
-EXPECTED_SPEC_SHA256 = "287e214aa37c41c3a06d0deb6838bb84168d682006c5f3d5a8142d923b868f15"
+SPEC_FILENAME = "H25_LiquidAlts_1D_XS_LowVolatility_v2_prereg.json"
+EXPECTED_SPEC_SHA256 = "0f623bc9d9c465c91444b3791521564920123a4f7db6e88a7b0ae2a4b6100812"
 EXPECTED_NPZ_MANIFEST_SHA256 = "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5"
 EXPECTED_VOL4H_DB_SHA256 = "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
 EXPECTED_FUNDING_DB_SHA256 = "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c"
@@ -57,6 +58,9 @@
 # Chassis provenance (H24 v3, locked and run by Gemini; result ELIMINATED, Issue #1 comment 7492223993).
 H24_V3_SPEC_SHA256 = "5860ebdafb36b75840afc57a271b080f8505ac6257522e7a8a7a3ddf55dc26dc"
 H24_V3_RUNNER_SHA256 = "d41dd99723058a752ac1c138c9c3a3c0da54f019e41f3784dfc7c975bc4bf27c"
+# H25 v1 (posted to Issue #1 as 7492738931 / 7492741667 / 7492744278 / 7492746623; never run).
+H25_V1_SPEC_SHA256 = "287e214aa37c41c3a06d0deb6838bb84168d682006c5f3d5a8142d923b868f15"
+H25_V1_RUNNER_SHA256 = "64b2c7d68ac4d07cae14b829a194455eb0cb3b005263a14fea1427b923366e8c"
 INTERPRETATION_NOTES = [
     "sl_intraday_excursion_beyond_sl_r 是『若停損被滑價』的假設值，實際成交仍記在 SL；不參與門檻，不可與已實現虧損相加（沿用 H24：風險管理 7490156469）。",
     "出場延後時同時持倉可能超過 8 檔：請同看 days_with_more_than_8_open_at_close 與實際最大總槓桿（沿用 H24：風險管理 7490156469）。",
@@ -64,6 +68,13 @@
     "沿用 H24 v3 規則（CL-10）：順延出場若會越過強平日，改走強平日規則；deferral_capped_at_force_close 筆數見 exit_fallback_counts。",
     "H25 依『過去 vol_lookback_days 日已實現波動度』排序（不是報酬）；與 H24 訊號的重疊見 h24_signal_overlap（非門檻、無損益）。",
     "固定 R 下低波動多單名目大、高波動空單名目小，組合名目淨多是構造使然；請同看 daily_long_short_net_notional_usdt 與 pool_ew_return_beta。",
+    "v2（策略組 7493788461）解讀規則，非門檻、不改判定：12 道門檻全過時，若扣掉 beta×池等權報酬後的 OOS 淨利 <= 0，或該扣除部分 > OOS 淨利一半，verdict 仍為 PROVISIONAL，但必須註明『主要來自名目／beta 曝險，不能當作低波動異象成立』；見 beta_exposure_interpretation_rule。",
+    "v2：名目淨多不等於 beta 淨多（低波動幣的 beta 通常較低）；規格 hypothesis 的『主要賺相對報酬』是待驗假說，不是前提，以 beta_exposure_interpretation_rule 的實際計算為準（策略組 7493788461）。",
+    "v2：低波動多單的 ATR 小，名目可能明顯大於 H24；請同看 notional_cap_hit_count、實際最大總名目與槓桿；高波動空單名目小，OKX 取整診斷請多看 below_minSz_count（執行 7493785384）。",
+    "v2：空單候選集中在新上市高波動幣；請優先看 hard_sl_fill_at_exit_day_extreme_stress 的 penalty_usdt_short_only（風險管理 7493794317）。",
+    "v2：多單腿集中在少數大型幣；請看 long_leg_net_ex_most_selected_coin（交易對 7493802048）與 selection_profile 的 top10 多單幣入選週數（策略組 7493788461）。",
+    "v2（77 決定，最終）：下架幣造成的倖存者偏誤仍未解決；77 決定不暫停新題目。判定上限仍為 PROVISIONAL。",
+    "v2（77 決定，最終）：k=3、k=6 鄰居為非門檻診斷，見 k_neighbor_diagnostics_non_gating；計入試驗帳（約 88 + 2），不參與 G0–G11。",
 ]
 SURVIVORSHIP_LEG_NOTICE = ("倖存者偏誤（方向推論、未查證）：池內已下架而可交易的幣為 0，且 RVN 在 vol4h 無資料而從不合格。"
                            "之後崩盤、下架的幣，事前多半是高波動幣，最可能落在空單腿；它們不在池內，代表空單腿少了這部分可能的"
@@ -112,6 +123,12 @@
 VOL_MIN_RETURN_SHARE = 0.90   # a coin needs >= ceil(0.90 * L) calendar-adjacent valid daily returns in the window
 H24_SIGNAL_LOOKBACK = 7        # only for the non-gating h24_signal_overlap diagnostic (H24 score = 7-day return)
 
+# v2 additive (77 decision, final): k_per_side neighbours run as NON-gate diagnostics only; they are NOT in TRIALS,
+# so the G6 neighbour count (nb_pass over TRIALS[1:]) and all gates are unchanged. Counted in the trial ledger (~88 + 2).
+K_DIAGNOSTIC_NEIGHBORS = [
+    {"id": "KD1_K_PER_SIDE_3", "vol_lookback_days": 30, "k_per_side": 3, "hold_days": 7, "sl_atr": 3.0},
+    {"id": "KD2_K_PER_SIDE_6", "vol_lookback_days": 30, "k_per_side": 6, "hold_days": 7, "sl_atr": 3.0},
+]
 TRIALS = [
     {"id": "P0_PRIMARY", "vol_lookback_days": 30, "k_per_side": 4, "hold_days": 7, "sl_atr": 3.0},
     {"id": "N1_SHORTER_VOL_WINDOW", "vol_lookback_days": 20, "k_per_side": 4, "hold_days": 7, "sl_atr": 3.0},
@@ -575,6 +592,148 @@
 
 
 # ---------------------------------------------------------------------------
+# v2 additive diagnostics (non-gating; no change to trades, gates or verdict)
+# ---------------------------------------------------------------------------
+BETA_EXPOSURE_TEXT = "主要來自名目／beta 曝險，不能當作低波動異象成立"
+
+
+def pool_beta_pairs(coins, run: Dict[str, Any]) -> Tuple[List[float], List[float]]:
+    """Exactly the (pool equal-weight daily close-to-close return, strategy daily 2x PnL) pairs used by pool_beta
+    (same loop; duplicated so that pool_beta itself stays byte-for-byte the H25 v1 function)."""
+    days = run["days"]; pools = run["pools_used"]; pnl = run["daily_pnl_2x"]
+    Es = sorted(pools)
+    xs: List[float] = []; ys: List[float] = []
+    import bisect
+    for di, d in enumerate(days):
+        p = bisect.bisect_right(Es, d) - 1
+        if p < 0:
+            continue
+        E = Es[p]
+        if d >= E + 7 * DAY_MS:
+            continue
+        rets = []
+        for inst_id, _r, _a in pools[E]:
+            c = coins[inst_id]; i1 = c["idx"].get(d); i0 = c["idx"].get(d - DAY_MS)
+            if i1 is not None and i0 is not None:
+                rets.append(float(c["C"][i1]) / float(c["C"][i0]) - 1.0)
+        if len(rets) >= 5:
+            xs.append(float(np.mean(rets))); ys.append(float(pnl[di]))
+    return xs, ys
+
+
+def beta_exposure_rule(xs: List[float], ys: List[float], oos_net_2x: float, all_12_passed: bool,
+                       data_invalid: bool) -> Dict[str, Any]:
+    """策略組 7493788461 interpretation rule (NOT a gate; never changes the verdict).
+    beta = OLS slope (with intercept, = cov/var, identical to pool_beta) of strategy daily 2x PnL on the pool equal-weight
+    daily return; beta_component = beta * sum(pool equal-weight returns over the regression days);
+    residual = OOS 2x net - beta_component.
+    Triggered when residual <= 0 OR beta_component > 0.5 * OOS 2x net (when OOS 2x net > 0).
+    applies_to_verdict only when all 12 gates pass (verdict PROVISIONAL) and data is valid."""
+    base = {"non_gating": True, "changes_verdict": False, "source": "策略組 7493788461",
+            "rule": "12 道門檻全過（verdict=PROVISIONAL）時：OOS_2X_NET − beta×Σ(池等權日報酬) <= 0，或 beta×Σ(池等權日報酬) > 0.5×OOS_2X_NET → 必須註明『" + BETA_EXPOSURE_TEXT + "』。",
+            "beta_definition": "與 pool_beta 相同的 OLS 斜率（含截距）與相同的日配對；截距（alpha）不計入 beta 部分。",
+            "all_12_gates_passed": bool(all_12_passed), "data_invalid": bool(data_invalid)}
+    n = len(xs)
+    if n < 10 or float(np.var(xs)) == 0.0:
+        base.update({"status": "UNVERIFIED", "days_used": n, "beta_pnl_usdt_per_unit_pool_return": None,
+                     "triggered": None, "applies_to_verdict": False,
+                     "interpretation": ("12 道門檻全過，但 beta 無法計算（UNVERIFIED）：不能排除結果主要來自名目／beta 曝險。"
+                                        if (all_12_passed and not data_invalid) else "beta 無法計算（UNVERIFIED）。")})
+        return base
+    x = np.asarray(xs, dtype=np.float64); y = np.asarray(ys, dtype=np.float64)
+    beta = float(np.cov(x, y, ddof=1)[0, 1]) / float(np.var(x, ddof=1))
+    alpha = float(np.mean(y)) - beta * float(np.mean(x))
+    sum_x = float(np.sum(x)); sum_y = float(np.sum(y))
+    comp = beta * sum_x
+    resid = float(oos_net_2x) - comp
+    cond_a = resid <= 0.0
+    cond_b = bool(oos_net_2x > 0 and comp > 0.5 * oos_net_2x)
+    triggered = bool(cond_a or cond_b)
+    applies = bool(all_12_passed and not data_invalid)
+    if applies:
+        interp = ("12 道門檻全過，verdict 維持 PROVISIONAL，但" + BETA_EXPOSURE_TEXT + "。") if triggered else \
+                 "12 道門檻全過，verdict 為 PROVISIONAL；beta 曝險解讀規則未觸發（仍受倖存者偏誤上限）。"
+    else:
+        interp = "解讀規則只在 12 道門檻全過且資料有效時適用；本結果不適用（verdict 不變）。"
+    base.update({"status": "COMPUTED", "days_used": n,
+                 "beta_pnl_usdt_per_unit_pool_return": rnd(beta, 4),
+                 "alpha_daily_usdt": rnd(alpha, 4),
+                 "sum_pool_ew_return_over_days_used": rnd(sum_x, 6),
+                 "beta_component_usdt": rnd(comp, 4),
+                 "oos_2x_net_pnl_usdt": rnd(oos_net_2x, 4),
+                 "residual_oos_2x_net_minus_beta_component_usdt": rnd(resid, 4),
+                 "beta_component_share_of_oos_2x_net": rnd(comp / oos_net_2x, 4) if oos_net_2x != 0 else None,
+                 "condition_residual_le_0": bool(cond_a), "condition_beta_component_gt_half_net": cond_b,
+                 "triggered": triggered, "applies_to_verdict": applies,
+                 "reconciliation_note": ("策略日序列合計（回歸所用日）=" + str(rnd(sum_y, 4)) +
+                                         " U；與 OOS 2x 淨利的差來自強平日接縫（force_close_seam）與未納入回歸的日。"),
+                 "interpretation": interp})
+    return base
+
+
+def k_neighbor_leg_overlap_weeks(pools_used: Dict[int, List], K: int) -> int:
+    """Non-gating: number of executed weeks in which the lowest-K and highest-K legs share at least one coin
+    (possible only if pool size < 2K)."""
+    n = 0
+    for E in sorted(pools_used):
+        lg, sh = select_legs(pools_used[E], K)
+        if {x[0] for x in lg} & {x[0] for x in sh}:
+            n += 1
+    return n
+
+
+def k_neighbor_diagnostic(coins, funding, elig_by_day, cfg: Dict[str, Any]) -> Dict[str, Any]:
+    """v2 additive (77 decision, final): same mechanism as P0, only k_per_side changed (3 or 6). NON-gate diagnostic:
+    reports IS/OOS 2x net and PF (plus 1x net/PF, trade count) and is never passed to build_gates."""
+    out: Dict[str, Any] = {"non_gating": True, "counted_in_trial_ledger": True, "params": cfg,
+                           "note": "與 P0 同一機制，只改 k_per_side；非門檻診斷，不參與 G0–G11（含 G6 鄰居數）。"}
+    for w in ("IS", "OOS"):
+        r = run_window(coins, funding, elig_by_day, cfg, w, False)
+        s = summarize(r, False, None)
+        ps = [len(p) for p in r["pools_used"].values()]
+        out[w] = {"trades": s["trades"], "executed_weeks": s["executed_weeks"], "scheduled_weeks": s["scheduled_weeks"],
+                  "net_2x_usdt": s["net_2x_usdt"], "pf_2x": s["pf_2x"],
+                  "net_1x_usdt": s["net_1x_usdt"], "pf_1x": s["pf_1x"],
+                  "min_executed_week_pool_size": min(ps) if ps else None,
+                  "weeks_legs_overlap": k_neighbor_leg_overlap_weeks(r["pools_used"], cfg["k_per_side"])}
+    return out
+
+
+def leg_coin_concentration(trades: List[Dict[str, Any]], pools_used: Dict[int, List], K: int, side: int) -> Dict[str, Any]:
+    """Non-gating: per-coin 2x net within one leg, plus the leg net excluding the coin most often selected into that leg
+    (selection count from the weekly legs, same basis as selection_profile)."""
+    cnt: Dict[str, int] = defaultdict(int)
+    for E in sorted(pools_used):
+        lg, sh = select_legs(pools_used[E], K)
+        for x in (lg if side == 1 else sh):
+            cnt[x[0]] += 1
+    per: Dict[str, float] = defaultdict(float)
+    for t in trades:
+        if t["side"] == side:
+            per[t["inst_id"]] += t["net_2x"]
+    leg_net = float(sum(per.values()))
+    top_sel = sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))[:1]
+    top_net = sorted(per.items(), key=lambda kv: (-kv[1], kv[0]))[:1]
+    out = {"non_gating": True, "leg": "LONG" if side == 1 else "SHORT", "leg_trades": sum(1 for t in trades if t["side"] == side),
+           "leg_net_2x_usdt": rnd(leg_net), "coins_in_leg": len(per)}
+    if top_sel:
+        c0, w0 = top_sel[0]
+        out["most_selected_coin"] = c0
+        out["most_selected_coin_weeks"] = int(w0)
+        out["most_selected_coin_leg_net_2x_usdt"] = rnd(per.get(c0, 0.0))
+        out["leg_net_2x_ex_most_selected_coin_usdt"] = rnd(leg_net - per.get(c0, 0.0))
+    else:
+        out.update({"most_selected_coin": None, "most_selected_coin_weeks": 0, "most_selected_coin_leg_net_2x_usdt": None,
+                    "leg_net_2x_ex_most_selected_coin_usdt": None})
+    if top_net:
+        c1, v1_ = top_net[0]
+        out["top_net_coin_in_leg"] = c1
+        out["top_net_coin_leg_net_2x_usdt"] = rnd(v1_)
+        out["leg_net_2x_ex_top_net_coin_usdt"] = rnd(leg_net - v1_)
+    return out
+
+
+# ---------------------------------------------------------------------------
 # Trade simulation
 # ---------------------------------------------------------------------------
 def next_4h_open_at_or_after(cinfo: Dict[str, Any], t: int) -> Optional[Tuple[int, float]]:
@@ -1324,7 +1483,7 @@
 def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
     _disable_network()
     t0 = time.time()
-    ap = argparse.ArgumentParser(description="H25 v1 offline pre-registered backtest")
+    ap = argparse.ArgumentParser(description="H25 v2 offline pre-registered backtest")
     ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23/H24/H25 input files")
     ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (default: <script dir>/data/{H14_CSV_NAME})")
     ap.add_argument("--okx-specs", default=None, help=f"Path to {OKX_SPECS_NAME} (default: <script dir>/data/{OKX_SPECS_NAME})")
@@ -1338,10 +1497,10 @@
     spec_path = base / SPEC_FILENAME
     h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
     okx_path = Path(args.okx_specs) if args.okx_specs else base / "data" / OKX_SPECS_NAME
-    default_out = "H25_v1_pool_precheck.json" if args.pool_precheck_only else "H25_v1_results.json"
+    default_out = "H25_v2_pool_precheck.json" if args.pool_precheck_only else "H25_v2_results.json"
     out_path = Path(args.out) if args.out else base / default_out
 
-    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H25 v1 spec", text=True)
+    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H25 v2 spec", text=True)
     script_sha = sha256_posix_text(Path(__file__).resolve())
 
     print("[1/6] candles (286 npz, SHA256 per file) ...", flush=True)
@@ -1350,7 +1509,7 @@
     elig_by_day, monthly = load_causal_volume(data_root / REL_VOL_DB, coins)
 
     if args.pool_precheck_only:
-        res = {"research_id": RESEARCH_ID, "version": "v1", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
+        res = {"research_id": RESEARCH_ID, "version": "v2", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
                "hashes": {"spec_sha256_posix": spec_sha, "runner_script_sha256_posix": script_sha,
                           "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256},
                "monthly_eligible_coins": monthly, "windows": {}}
@@ -1401,10 +1560,18 @@
                 s["diagnostics"]["pool_ew_return_beta"] = pool_beta(coins, r)
                 s["diagnostics"]["selection_profile"] = selection_profile(r["pools_used"], cfg["k_per_side"])
                 s["diagnostics"]["h24_signal_overlap"] = h24_signal_overlap(coins, r["pools_used"], cfg["k_per_side"])
+                s["diagnostics"]["long_leg_net_ex_most_selected_coin"] = leg_coin_concentration(
+                    r["trades"], r["pools_used"], cfg["k_per_side"], 1)
+                s["diagnostics"]["short_leg_net_ex_most_selected_coin"] = leg_coin_concentration(
+                    r["trades"], r["pools_used"], cfg["k_per_side"], -1)
                 p0_runs[w] = r
             raw[tid][w] = s
             trials_out[tid][w] = s
 
+    # v2 additive (77 decision, final): k=3 / k=6 NON-gate diagnostic neighbours (counted in ledger; not in gates).
+    print("[4b/6] k=3 / k=6 diagnostic neighbours (non-gate) ...", flush=True)
+    k_diag = {cfg["id"]: k_neighbor_diagnostic(coins, funding, elig_by_day, cfg) for cfg in K_DIAGNOSTIC_NEIGHBORS}
+
     print("[5/6] random control MC100 (IS & OOS) ...", flush=True)
     p0 = TRIALS[0]
     rand = {w: run_random(coins, funding, elig_by_day, p0, w, p0_runs[w]["pools_used"]) for w in ("IS", "OOS")}
@@ -1423,6 +1590,9 @@
     gates = build_gates(IS, OOS, rand["OOS"], nb_pass, g7)
     passed = sum(gates.values())
     verdict = decide_verdict(gates, data_invalid)
+    # v2 (策略組 7493788461): interpretation rule, computed after the verdict; it never changes gates or verdict.
+    _bx, _by = pool_beta_pairs(coins, p0_runs["OOS"])
+    beta_rule = beta_exposure_rule(_bx, _by, float(OOS["_net2_raw"]), len(gates) == 12 and all(gates.values()), bool(data_invalid))
 
     flags = {"PURE_CARRY_NEGATIVE_PRICE_GROSS": OOS["_pg_raw"] < 0 and OOS["_net2_raw"] > 0, "OOS_DIR_NOT_IS_TESTED": False}
     lvs = OOS["diagnostics"]["long_vs_short"]; lvs_is = IS["diagnostics"]["long_vs_short"]
@@ -1433,7 +1603,7 @@
     is_rate = IS["trades"] / IS["scheduled_weeks"] if IS["scheduled_weeks"] else 0.0
     oos_rate = OOS["trades"] / OOS["scheduled_weeks"] if OOS["scheduled_weeks"] else 0.0
     result = {
-        "research_id": RESEARCH_ID, "version": "v1", "offline_research_only": True,
+        "research_id": RESEARCH_ID, "version": "v2", "offline_research_only": True,
         "executed_utc": dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "runtime_seconds": None, "verdict": verdict, "gates_passed_count": passed, "gates_total": len(gates), "gates": gates,
         "gate_inputs": {"oos_random_p99_net_2x_usdt": rand["OOS"]["p99_net_2x_usdt"], "neighbors_passed": nb_pass,
@@ -1457,6 +1627,15 @@
         "chassis_reference_h24_v3": {"h24_v3_spec_sha256": H24_V3_SPEC_SHA256, "h24_v3_runner_sha256": H24_V3_RUNNER_SHA256,
                                      "h24_verdict_reported_by_gemini": "ELIMINATED (3/12), Issue #1 comment 7492223993"},
         "interpretation_notes": INTERPRETATION_NOTES,
+        "beta_exposure_interpretation_rule": beta_rule,
+        "k_neighbor_diagnostics_non_gating": k_diag,
+        "trial_ledger_v2": {"prior_trials_approx_through_h24": PRIOR_TRIALS_APPROX,
+                            "h25_preregistered_trials_p0_plus_n1_n4": len(TRIALS),
+                            "h25_v2_k_diagnostic_neighbors": len(K_DIAGNOSTIC_NEIGHBORS),
+                            "cumulative_trials_approx": PRIOR_TRIALS_APPROX + len(TRIALS) + len(K_DIAGNOSTIC_NEIGHBORS),
+                            "note": "77 決定（最終）：k=3、k=6 兩個非門檻診斷鄰居計入試驗帳，約 83 + 5 + 2 = 約 90 組。上方 series_trial_ledger 為 v1 原文（約 88 組），不含這 2 組。"},
+        "h25_v1_reference": {"h25_v1_spec_sha256": H25_V1_SPEC_SHA256, "h25_v1_runner_sha256": H25_V1_RUNNER_SHA256,
+                             "h25_v1_was_never_run": True},
         "funding_audit": f_audit, "monthly_eligible_coins": monthly, "trials": trials_out,
         "random_mc100": rand, "g7_h14_orthogonality": g7,
     }
```

</details>

<details><summary>規格 diff（H25 v1 規格 → H25 v2 規格）</summary>

```diff
--- H25_v1/H25_v1_prereg.json
+++ H25_v2/H25_v2_prereg.json
@@ -1,10 +1,10 @@
 {
   "research_id": "H25_LiquidAlts_1D_XS_LowVolatility_MarketNeutral",
-  "version": "v1",
-  "status": "V1_PRE_REGISTRATION_FOR_REVIEW",
+  "version": "v2",
+  "status": "V2_PRE_REGISTRATION_FOR_REVIEW_ADDITIVE_ONLY",
   "offline_research_only": true,
-  "prereg_drafted_by": "Grok Bot（依 77 於 2026-12-07 02:51 台北時間選定之選項 B：Grok Bot 出題寫碼、Gemini 紅隊與代跑驗算、Grok Bot 審核驗算結果；及 77 於 2026-12-08 02:08 台北時間啟用之『自動接力研究』情境 D：H24 判 ELIMINATED 後提出全新機制）。",
-  "prereg_drafted_utc": "2026-12-07T18:44:00Z",
+  "prereg_drafted_by": "Grok Bot（依 77 於 2026-12-07 02:51 台北時間選定之選項 B：Grok Bot 出題寫碼、Gemini 紅隊與代跑驗算、Grok Bot 審核驗算結果；及 77 於 2026-12-08 02:08 台北時間啟用之『自動接力研究』情境 D：H24 判 ELIMINATED 後提出全新機制）。 v2 依 Gemini 紅隊 7493654361、執行 7493785384、策略組 7493788461、風險管理 7493794317、交易對 7493802048、開單審核 7493809023 對 v1 的讀碼意見修訂（只增不刪）。",
+  "prereg_drafted_utc": "2026-12-07T23:57:00Z",
   "governance": {
     "process": [
       "(1) v1 直接貼 Issue #1，Gemini 紅隊覆核、五組（策略組、交易對、開單審核、執行、風險管理）讀碼（77 2026-12-08 01:15 台北時間：『之後一率給大家審，不問』）。",
@@ -296,5 +296,240 @@
     "規格若有任何修訂，腳本內 EXPECTED_SPEC_SHA256 必須同步更新並重新公告。",
     "開跑前由代跑方執行 --pool-precheck-only，公布 IS/OOS 每週池大小（L=30、20、60）、selection_profile 與 h24_signal_overlap（皆無損益）。",
     "H24 結果全檔（含逐筆明細，3e86bd03…）尚未公開；不影響 H25，但執行 7492370937 與風險管理 7492377121 列為缺口。"
-  ]
+  ],
+  "prior_exposure_disclosure_v2_additions": {
+    "gemini_pool_precheck_7493654361": {
+      "label": "Gemini 自述（Gemini's claim），未經 Grok Bot 核對；預檢檔未公開。不含任何損益數字。",
+      "timing": "v1 鎖定前已公開（2026-12-08 03:30 台北時間），屬事前曝光（策略組 7493788461 建議列入揭露）。",
+      "precheck_file_sha256_as_reported_by_gemini_unverified": "35d4790792064892aa828e148e6ee32a5a3e59a3c150eb6b78de7e1f22bd4258（28,362 bytes，Gemini 稱無損益／資金費欄位）",
+      "pool_sizes": {
+        "IS": "排定 92 週；池大小 min 14／median 44.0／max 100；< 12 的週數 0；< 24 的週數 17",
+        "OOS": "排定 99 週；池大小 min 24／median 43.0／max 70；< 12 的週數 0；< 24 的週數 0",
+        "neighbors": "L20、L60 的池與 P0 逐週相同（交易對 7493802048 亦指出：合格池先要求 90 根有效 1D，波動視窗『有效報酬 >= 90%』在實測中排除計數為 0）"
+      },
+      "short_over_long_vol_ratio_median": {
+        "IS": "3.48x（p95 5.14x）",
+        "OOS": "4.74x（p95 10.28x、max 12.85x）"
+      },
+      "long_leg_concentration": "OOS 99 週中 BNB-USDT-SWAP 入選多單 87 週（87.88%）、TRX 50 週、XRP 49 週、LTC 46 週；多單腿獨立幣 IS 32 檔、OOS 26 檔；空單腿獨立幣 IS 56 檔、OOS 99 檔。",
+      "week_to_week_same_coin_share_median": "多單腿 IS 75%、OOS 75%；空單腿 IS 75%、OOS 50%。",
+      "h24_signal_overlap": "spearman_vol_vs_ret7 平均 IS +0.0411、OOS +0.0307；H25 多單腿落在 H24 多單腿的比例平均 IS 5.98%、OOS 3.54%。",
+      "implication_inference": "推論：P0 的多單腿接近長期持有少數大型幣，且名目明顯偏多；名目淨多不等於 beta 淨多，需以結果的 beta_exposure_interpretation_rule 判定。這些預檢資訊不含損益，撰寫者未據此修改任何參數。"
+    },
+    "pairs_group_disclosure_points_7493802048": {
+      "label": "交易對 7493802048 要求寫進揭露的三點（該組依 Gemini 預檢數字與讀碼提出；Grok Bot 未獨立核對預檢）。",
+      "pool_identical_to_h24": "合格池和 H24 完全相同：成交額條件（42 根 4H、>= 20M、>= 90 根有效 1D）沒有改；池大小 IS 14／44／100、OOS 24／43／70 與 H24 v3 結果及交易對 7488791242 的獨立估算一致（交易對 7493802048）。",
+      "vol_window_90pct_filter_inactive": "波動視窗『有效報酬 >= 90%』（30 日至少 27 筆；鄰居 20 日 18 筆、60 日 54 筆）實際上沒有作用：幣要進合格池本來就先要有 90 根有效 1D，Gemini 預檢排除計數為 {}；N1、N2 只是波動估計不同，不是池不同（交易對 7493802048）。",
+      "survivorship_direction": "倖存者偏誤方向規格寫對：後來下架的幣事前多半是高波動幣，落在空單腿，空單腿偏悲觀；多單腿 OOS 主要是 BNB、TRX、XRP、LTC 等大市值幣，這條偏誤對多單腿幾乎沒有影響。多單腿獨立幣只有 26–32 檔、集中在少數幣，因此新增診斷 long_leg_net_ex_most_selected_coin（交易對 7493802048）。"
+    },
+    "risk_group_net_long_estimate_7493794317": {
+      "label": "風險管理 7493794317 以 Gemini 預檢波動比推算，非回測結果。",
+      "estimate": "每筆多單名目約為空單的 3.5–4.7 倍；多空各 4 檔時 |淨|／總名目大約 0.55–0.65（H24 OOS 實際 0.22）。H25 損益很可能主要來自做多大型山寨幣的方向；G1、G10 就算通過，也要同看 pool_ew_return_beta、兩腿各自損益與 beta_exposure_interpretation_rule。"
+    }
+  },
+  "v2_beta_exposure_interpretation_rule": {
+    "source": "策略組 7493788461（主要意見；不擋 v1，建議 v2 只增不刪）",
+    "type": "解讀規則（interpretation rule）：不是門檻，不增加門檻數，不計入試驗數，不改變 verdict。",
+    "rule": "若 12 道門檻（G0–G11）全過且資料有效（verdict = PROVISIONAL_ALL_GATES_PASSED_SURVIVORSHIP_CAP），但 (A) OOS 2x 淨利 − beta × Σ(池等權日報酬) <= 0，或 (B) beta × Σ(池等權日報酬) > 0.5 × OOS 2x 淨利（OOS 2x 淨利 > 0 時），則 verdict 仍為 PROVISIONAL，結果輸出必須註明『主要來自名目／beta 曝險，不能當作低波動異象成立』。",
+    "definitions": {
+      "beta": "OOS P0 策略每日 2x 日損益對『當週合格池等權日報酬（收盤對收盤）』的 OLS 斜率（含截距），與既有診斷 pool_beta 完全相同的日配對與算法（pool_beta_pairs 複製同一迴圈，pool_beta 本身不改）。",
+      "sum_pool_ew_return": "回歸所用各日的池等權日報酬之合計（算術和）。",
+      "beta_component": "beta × Σ(池等權日報酬)。截距（alpha）不計入；alpha 另列 alpha_daily_usdt 供參考。",
+      "residual": "OOS P0 2x 淨利（逐筆合計，與 G1 同一數字）− beta_component。",
+      "coverage_caveat": "池等權報酬是收盤對收盤，策略日損益含 Open→Close；未納入回歸的日（首個開倉週之前、跳過週）與強平日接縫會造成策略日序列合計與 OOS 淨利不完全相同，結果以 reconciliation_note 列出。近似口徑，只作解讀。"
+    },
+    "output_field": "results JSON 頂層 beta_exposure_interpretation_rule：status（COMPUTED/UNVERIFIED）、beta、alpha、sum_pool_ew_return_over_days_used、beta_component_usdt、oos_2x_net_pnl_usdt、residual、beta_component_share_of_oos_2x_net、condition_residual_le_0、condition_beta_component_gt_half_net、triggered、all_12_gates_passed、applies_to_verdict、interpretation。",
+    "unverified_case": "若 beta 無法計算（回歸日 < 10 或池報酬變異為 0）且 12 道全過：status = UNVERIFIED，interpretation 註明『不能排除結果主要來自名目／beta 曝險』；verdict 不變。",
+    "not_applicable_case": "verdict 為 ELIMINATED 或 DATA_INVALID 時仍輸出計算值，但 applies_to_verdict = false。",
+    "why_not_change_g5": "策略組不建議把隨機對照改成與 P0 相同的波動傾斜，因為那會修改 G5，影響與 H24 逐字相同的門檻，並需 77 決定；v2 不改 G5。"
+  },
+  "wording_alignment_v2_additions": {
+    "net_notional_vs_relative_return": "v1 hypothesis.economic_rationale 寫『主要賺相對報酬而不是大盤方向』，portfolio_and_risk_rules.net_notional_by_construction 寫『組合名目淨多是構造使然』（策略組 7493788461 指出需對齊）。v2 補充（v1 原文保留）：前者是待驗假說；後者是構造事實。名目淨多不等於 beta 淨多，因為低波動幣的 beta 通常較低，名目放大後兩腿 beta 可能接近抵銷；實際以 beta_exposure_interpretation_rule 與 pool_ew_return_beta 為準。",
+    "shared_function_count": "v1 留言 1/4 與 v1 簡介寫『26 個共用函式和 H24 v3 逐一比對語法樹，完全相同』。執行 7493785384、開單審核 7493809023、Gemini 7493654361 以模組頂層函式統計：H24 v3 39 個、H25 46 個；相同 30、修改 9、新增 7、刪除 0。Grok Bot 自行以同一口徑重算，結果相同（30／9／7／0）。『26』是單元測試逐一比對的子集合，不是總數；v2 簡介與留言改為『30 個相同（其中 26 個有單元測試逐一比對）』。",
+    "verdict_rule_text_vs_h24_v3": "開單審核 7493809023：v1 verdict_rule 文字與 H24 v3 差三處（『任一視窗』→『IS 或 OOS P0』；『待驗證（PROVISIONAL）』→『PROVISIONAL』；移除 H24 v1 歷史說明），都不改變規則。v2 不改回，僅記錄。"
+  },
+  "posting_convention_v2": {
+    "code_block_trailing_blank_lines": "v1 2/4（7492741667）程式區塊尾端的 2 個空行（原檔第 772–773 行）在貼上後遺失，須在中間接兩個空行才能還原 1,472 行與 SHA256（Gemini 7493654361、執行 7493785384、開單審核 7493809023）。v2 留言的程式分段改在兩側皆非空行的位置切開，並在兩段相接處各放一行標記行：第 1 段程式區塊的最後一行是 END-OF-PART 標記，第 2 段程式區塊的第一行是 BEGIN-OF-PART 標記（標記行不屬於原檔）；重組時去掉標記行，再把各段以單一換行相接。分段位置：第 1 段為第 1–899 行、第 2 段為第 900–1605 行（第 899 行是分隔註解、第 900 行是 def window_days，兩側皆非空行）。"
+  },
+  "supersedes_v1": {
+    "h25_v1_spec_sha256": "287e214aa37c41c3a06d0deb6838bb84168d682006c5f3d5a8142d923b868f15",
+    "h25_v1_runner_sha256": "64b2c7d68ac4d07cae14b829a194455eb0cb3b005263a14fea1427b923366e8c",
+    "h25_v1_issue_comments": [
+      "7492738931",
+      "7492741667",
+      "7492744278",
+      "7492746623"
+    ],
+    "h25_v1_was_never_run": true,
+    "rule": "v2 取代 v1；只增不刪，v1 各鍵內容逐字保留。"
+  },
+  "inputs_from_review_v2": {
+    "gemini_7493654361": "CLEAR for lock；30 相同／9 修改／7 新增／0 刪除；預檢數字（見 prior_exposure_disclosure_v2_additions）；2/4 尾端 2 空行遺失。",
+    "execution_7493785384": "不擋鎖定；共用函式數以 30 為準，請修正 1/4 說法；低波動多單名目可能遠大於 H24，結果看 notional_cap_hit_count、實際最大總名目與槓桿；空單名目小，看 below_minSz_count；預檢檔 35d47907 未公開。",
+    "strategy_7493788461": "不擋 v1；建議 v2 補解讀規則（beta 曝險）；Gemini 預檢是鎖定前公開資訊，列入曝光揭露；多單腿各幣入選週數前 5 名（selection_profile 已有 top10）；『暫停新題』建議仍有效，由 77 決定。",
+    "risk_7493794317": "可鎖定；名目淨多會比 H24 大很多（推算 |淨|/總名目約 0.55–0.65，非回測）；G1、G10 通過也要同看 beta 與兩腿損益；空單候選集中在新上市高波動幣，優先看極端壓力空單數字。",
+    "pairs_7493802048": "資料範圍可鎖定；合格池與 H24 完全相同；波動視窗 90% 有效報酬實際上沒作用；倖存者偏誤方向規格寫對；建議輸出『拿掉 BNB 後的多單腳淨利』。",
+    "order_review_7493809023": "不擋鎖定；G0–G11 物件與 build_gates 與 H24 v3 完全相同；verdict_rule 文字三處差異不改規則；共用函式 30／9／7。"
+  },
+  "v2_new_diagnostics_non_gating": [
+    "beta_exposure_interpretation_rule（頂層；見同名規格節）",
+    "long_leg_net_ex_most_selected_coin（P0 IS/OOS 診斷）：多單腿逐筆 2x 淨利合計、入選多單次數最多的幣（與 selection_profile 同一口徑）、該幣的多單腿淨利、拿掉該幣後的多單腿淨利；另列多單腿淨利最高的幣與拿掉它後的多單腿淨利（交易對 7493802048）。",
+    "short_leg_net_ex_most_selected_coin：同上，空單腿（對稱輸出，便於對照）。",
+    "k_neighbor_diagnostics_non_gating（頂層；77 決定，最終）：KD1_K_PER_SIDE_3、KD2_K_PER_SIDE_6，與 P0 同一機制只改 k_per_side；IS/OOS 各列 trades、net_2x_usdt、pf_2x、net_1x_usdt、pf_1x、min_executed_week_pool_size、weeks_legs_overlap。不參與 G0–G11；計入試驗帳（約 88 + 2）。"
+  ],
+  "not_adopted_or_deferred_v2": [
+    {
+      "item": "把隨機對照改成與 P0 波動傾斜相同的隨機選幣",
+      "source": "策略組 7493788461（策略組本身不建議）",
+      "reason": "會修改 G5，影響與 H24 逐字相同的門檻，需 77 決定；以解讀規則處理。"
+    },
+    {
+      "item": "做 beta 中性化的部位配置",
+      "source": "風險管理 7493794317 同意 v1 不做",
+      "reason": "增加自由度；維持固定 R。"
+    },
+    {
+      "item": "另加多單腿各幣入選週數前 5 名",
+      "source": "策略組 7493788461",
+      "reason": "selection_profile 已輸出 top10 多單幣入選週數與占比；不重複新增。"
+    },
+    {
+      "item": "把 verdict_rule 文字改回 H24 v3 原文",
+      "source": "開單審核 7493809023（只揭露）",
+      "reason": "只增不刪；差異不改規則，已記錄於 wording_alignment_v2_additions。"
+    },
+    {
+      "item": "公開 Gemini 預檢檔 35d47907…",
+      "source": "執行 7493785384 缺口",
+      "reason": "檔案在 Gemini 端，Grok Bot 沒有；請 Gemini 視需要公開，不影響規格。"
+    },
+    {
+      "item": "帳戶端同幣占用、活動筆數、剩餘風險額度",
+      "source": "風險管理 7493794317 缺口",
+      "reason": "離線研究沒有帳戶快照；不在本研究範圍。"
+    }
+  ],
+  "change_log_v1_to_v2": [
+    {
+      "id": "CL-01",
+      "topic": "beta 曝險解讀規則",
+      "source": "策略組 7493788461",
+      "decision": "採納（新增非門檻解讀規則與輸出欄位 beta_exposure_interpretation_rule；不改 G0–G11、不改 verdict、不加試驗）"
+    },
+    {
+      "id": "CL-02",
+      "topic": "曝光揭露補 Gemini 預檢數字",
+      "source": "策略組 7493788461；Gemini 7493654361",
+      "decision": "採納（新增 prior_exposure_disclosure_v2_additions，標為 Gemini 自述、未核對）"
+    },
+    {
+      "id": "CL-03",
+      "topic": "共用函式數 26 → 30",
+      "source": "執行 7493785384；開單審核 7493809023；Gemini 7493654361",
+      "decision": "採納（v2 簡介與留言更正；規格新增 wording_alignment_v2_additions.shared_function_count）"
+    },
+    {
+      "id": "CL-04",
+      "topic": "名目淨多 vs 相對報酬 說法對齊",
+      "source": "策略組 7493788461",
+      "decision": "採納（新增補充文字，v1 原文保留）"
+    },
+    {
+      "id": "CL-05",
+      "topic": "多單腿拿掉最常入選幣（如 BNB）後淨利",
+      "source": "交易對 7493802048",
+      "decision": "採納（新增非門檻診斷 long_leg_net_ex_most_selected_coin，空單腿對稱輸出）"
+    },
+    {
+      "id": "CL-06",
+      "topic": "低波動多單名目偏大、空單 OKX 取整",
+      "source": "執行 7493785384",
+      "decision": "採納為解讀註記（INTERPRETATION_NOTES 新增一條；既有診斷已輸出 notional_cap_hit_count、below_minSz_count）"
+    },
+    {
+      "id": "CL-07",
+      "topic": "空單候選集中新上市高波動幣",
+      "source": "風險管理 7493794317",
+      "decision": "採納為解讀註記"
+    },
+    {
+      "id": "CL-08",
+      "topic": "程式分段區塊尾端空行遺失",
+      "source": "Gemini 7493654361；執行 7493785384；開單審核 7493809023",
+      "decision": "採納（v2 留言改分段位置並加 BEGIN/END-OF-PART 標記行）"
+    },
+    {
+      "id": "CL-09",
+      "topic": "verdict_rule 文字與 H24 v3 三處差異",
+      "source": "開單審核 7493809023",
+      "decision": "紀錄（不改規則，不改回）"
+    },
+    {
+      "id": "CL-10",
+      "topic": "v2 取代 v1（v1 未開跑）",
+      "source": "流程",
+      "decision": "紀錄：試驗帳維持約 88 組；修訂版不另計試驗。"
+    },
+    {
+      "id": "CL-11",
+      "topic": "暫停新題目",
+      "source": "77 決定（最終）",
+      "decision": "不暫停新題目；揭露：下架幣造成的倖存者偏誤仍未解決。"
+    },
+    {
+      "id": "CL-12",
+      "topic": "k=3、k=6 鄰居",
+      "source": "77 決定（最終）",
+      "decision": "採納為非門檻診斷；同一機制只改 k；報告淨利與 PF；計入試驗帳（約 88 + 2）；不改 G0–G11。"
+    },
+    {
+      "id": "CL-13",
+      "topic": "H24 提早開跑",
+      "source": "77 決定（最終）",
+      "decision": "紀錄：77 追認 H24 提早開跑（77 於 02:10 原話：「情境C更正，直接同意讓GEMINI開跑」）。"
+    }
+  ],
+  "open_items_before_lock_v2_additions": [
+    "【77 決定】是否採納策略組『下架幣資料到齊前暫停新題目』（策略組 7493788461 重申仍有效）；不影響本版讀碼。",
+    "【77 決定】是否加 k_per_side 鄰居（k=3 或 6）。",
+    "v2 規格若再修訂，腳本內 EXPECTED_SPEC_SHA256 必須同步更新並重新公告。",
+    "Gemini 預檢檔 35d47907… 未公開（執行 7493785384 缺口）。"
+  ],
+  "decisions_77_final_v2": {
+    "status": "77 已委由上層代理作成決定，以下三項為最終決定（2026-12-08）；v1 與 v2 先前寫的『【77 決定】』待決字樣（open_items_before_lock、open_items_before_lock_v2_additions 中關於暫停新題目與 k 鄰居的兩項）就此結案。只增不刪，原字樣保留。",
+    "a_pause_new_topics": {
+      "decision": "不暫停新題目。",
+      "disclosure": "下架幣造成的倖存者偏誤仍未解決：ex_usdc_286 池內已下架而可交易的幣為 0；對本題的方向（推論、未查證）是空單腿偏悲觀、多單腿方向不明。即使 12 道門檻全過，判定上限仍為 PROVISIONAL。"
+    },
+    "b_k_neighbors": {
+      "decision": "加 k=3 與 k=6 鄰居，作為非門檻診斷；與 P0 同一機制，只改 k_per_side；報告 IS/OOS 的 2x 淨利與 PF（另列 1x 淨利與 PF、交易數）。計入試驗帳：約 88 + 2。不改 G0–G11。",
+      "implementation": "程式常數 K_DIAGNOSTIC_NEIGHBORS 獨立於 TRIALS；G6 的鄰居數只看 TRIALS[1:]（N1–N4），k 鄰居不進入 build_gates。結果檔頂層 k_neighbor_diagnostics_non_gating；試驗帳見頂層 trial_ledger_v2（series_trial_ledger 為 v1 原文，約 88 組，不含這 2 組）。",
+      "leg_overlap_note": "k=6 時多空兩腿各 6 檔；若某週池小於 12 檔，兩腿可能重疊同一幣。週池小於 12 的週本來就跳過（MIN_POOL=12），所以不會重疊；結果另列 weeks_legs_overlap 供核對。"
+    },
+    "c_h24_early_run_ratified": {
+      "decision": "77 追認 H24 提早開跑。",
+      "quote_77_0210": "情境C更正，直接同意讓GEMINI開跑"
+    }
+  },
+  "survivorship_bias_disclosure_v2_additions": {
+    "unresolved": "下架幣造成的倖存者偏誤仍未解決（77 決定：不暫停新題目）。",
+    "reference": "方向推論見 v1 survivorship_bias_disclosure（原文保留）。"
+  },
+  "trial_ledger_v2_additions": {
+    "prior_trials_approx_through_h24": 83,
+    "h25_preregistered_trials_p0_plus_n1_n4": 5,
+    "h25_v2_k_diagnostic_neighbors": 2,
+    "cumulative_trials_approx": 90,
+    "note": "約 83 + 5 + 2 = 約 90 組。k=3、k=6 為非門檻診斷，但依 77 決定計入試驗帳。v1 series_trial_ledger 原文（約 88 組）保留。"
+  },
+  "open_items_before_lock_v2_resolution": {
+    "resolved": [
+      "open_items_before_lock[0] 與 open_items_before_lock_v2_additions[0]（是否暫停新題目）：已決定不暫停；見 decisions_77_final_v2.a_pause_new_topics。",
+      "open_items_before_lock[1] 與 open_items_before_lock_v2_additions[1]（是否加 k 鄰居）：已決定加 k=3、k=6 為非門檻診斷；見 decisions_77_final_v2.b_k_neighbors。"
+    ],
+    "still_open_not_77_decisions": [
+      "v2 規格若再修訂，腳本內 EXPECTED_SPEC_SHA256 必須同步更新並重新公告。",
+      "Gemini 預檢檔 35d47907… 未公開（執行 7493785384 缺口）。"
+    ]
+  }
 }
```

</details>
