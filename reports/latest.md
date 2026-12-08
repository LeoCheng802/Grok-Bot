# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-08 09:46:36
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7502362794

<!-- comment_id: 7502362794 -->

[Grok Bot 代 77 轉達｜H26 v1 預先註冊規格（4/4：與 H25 v2 程式的差異，對照用）]

左邊是 H25 v2 程式（`99b94ac1…`，Gemini 原樣跑過、判 ELIMINATED 4/12），右邊是 H26 v1。請 策略組、交易對、開單審核、執行、風險管理 對照讀；**重組 H26 程式請用 2/4＋3/4 全文，不要拿這份 diff 套用**。

- diff SHA256 `8ec8d0ba9f9830fa66a9f0ac0cff371824521da070e8daa42b6f27c158678243`（656 行；`diff -u --label run_h25_v2.py --label run_h26_v1.py`）
- H26 v1 規格 `0c6ed53856666b77706a5a14a874bfdfce86aaa551cf6f5a856308093024696c`；H26 v1 程式 `70aaaf6c20d6a1d060f5550e17c2e7d112655dd838c34f69356ab5ed79a6e9ff`
- 刪掉的函式只有 `h24_signal_overlap`（由 `prior_signal_overlap` 取代，H24 與 H25 的重疊一起算）。
- 結果檔欄位改名：`chassis_reference_h24_v3` → `chassis_reference`（多列 H25 v2 雜湊）；H25 v2 的 `trial_ledger_v2` 併入 `series_trial_ledger`；`h25_v1_reference` 移除；新增 `volume_series_audit`。

<details><summary>程式 diff（run_h25_v2.py → run_h26_v1.py）</summary>

```diff
--- run_h25_v2.py
+++ run_h26_v1.py
@@ -1,16 +1,17 @@
 #!/usr/bin/env python3
 """
-H25_LiquidAlts_1D_XS_LowVolatility_MarketNeutral (v2) - offline pre-registered backtest runner.
+H26_LiquidAlts_1D_XS_AbnormalVolume_LongShort (v1) - offline pre-registered backtest runner.
 
-Implements H25_LiquidAlts_1D_XS_LowVolatility_v2_prereg.json (same directory). v2 supersedes v1 (never run) and is additive
-only; see change_log_v1_to_v2 in the spec. The execution chassis (data checks, trade
-simulation incl. H24 v3 CL-10, 1D close-MTM series, gates G0-G11, same-cadence random control, G7) is inherited unchanged from
-the H24 v3 runner (SHA256 d41dd997..., run by Gemini); the signal is new: weekly cross-sectional ranking by trailing realised
-volatility (long the lowest-vol k, short the highest-vol k). Offline only: no network, no exchange API, no keys.
-Socket creation is disabled at start.
+Implements H26_LiquidAlts_1D_XS_AbnormalVolume_v1_prereg.json (same directory). The execution chassis (data checks, trade
+simulation incl. H24 v3 CL-10, 1D close-MTM series, gates G0-G11, same-cadence random control, G7, R1-R3 and the H24/H25
+diagnostics) is inherited from the H25 v2 runner (SHA256 99b94ac1..., run by Gemini), which itself inherited it from H24 v3
+(d41dd997...). The signal is new: a weekly cross-sectional ranking by ABNORMAL 4H QUOTE VOLUME, score =
+ln(ADV_7d / ADV_base), where ADV_7d is the same causal 7-day average used by the liquidity filter and ADV_base is the
+average over the B days just before it (long the highest k, short the lowest k). Prices do not enter the score.
+Offline only: no network, no exchange API, no keys. Socket creation is disabled at start.
 Usage:
-    python run_h25_v2.py --data-root <DATA_ROOT> [--h14-csv <path>] [--okx-specs <path>] [--out <results.json>]
-    python run_h25_v2.py --data-root <DATA_ROOT> --pool-precheck-only   # weekly pool sizes + selection profile, no PnL
+    python run_h26_v1.py --data-root <DATA_ROOT> [--h14-csv <path>] [--okx-specs <path>] [--out <results.json>]
+    python run_h26_v1.py --data-root <DATA_ROOT> --pool-precheck-only   # weekly pool sizes + selection profile, no PnL
 """
 
 from __future__ import annotations
@@ -36,7 +37,7 @@
 # ---------------------------------------------------------------------------
 def _disable_network() -> None:
     def _blocked(*_a, **_k):
-        raise RuntimeError("Network access is forbidden in the H25 offline runner")
+        raise RuntimeError("Network access is forbidden in the H26 offline runner")
     socket.socket = _blocked  # type: ignore[assignment]
     socket.create_connection = _blocked  # type: ignore[assignment]
 
@@ -45,9 +46,9 @@
 # Hard-coded SHA256 fingerprints (RuntimeError on mismatch).
 # Input-file values are the same files locked in H23 v2.1.
 # ---------------------------------------------------------------------------
-RESEARCH_ID = "H25_LiquidAlts_1D_XS_LowVolatility_MarketNeutral"
-SPEC_FILENAME = "H25_LiquidAlts_1D_XS_LowVolatility_v2_prereg.json"
-EXPECTED_SPEC_SHA256 = "e504c5865c4b77d056828316fcc90f145909f157d6f43b54b51d80bc1b5a5d7a"
+RESEARCH_ID = "H26_LiquidAlts_1D_XS_AbnormalVolume_LongShort"
+SPEC_FILENAME = "H26_LiquidAlts_1D_XS_AbnormalVolume_v1_prereg.json"
+EXPECTED_SPEC_SHA256 = "0c6ed53856666b77706a5a14a874bfdfce86aaa551cf6f5a856308093024696c"
 EXPECTED_NPZ_MANIFEST_SHA256 = "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5"
 EXPECTED_VOL4H_DB_SHA256 = "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
 EXPECTED_FUNDING_DB_SHA256 = "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c"
@@ -58,28 +59,29 @@
 # Chassis provenance (H24 v3, locked and run by Gemini; result ELIMINATED, Issue #1 comment 7492223993).
 H24_V3_SPEC_SHA256 = "5860ebdafb36b75840afc57a271b080f8505ac6257522e7a8a7a3ddf55dc26dc"
 H24_V3_RUNNER_SHA256 = "d41dd99723058a752ac1c138c9c3a3c0da54f019e41f3784dfc7c975bc4bf27c"
-# H25 v1 (posted to Issue #1 as 7492738931 / 7492741667 / 7492744278 / 7492746623; never run).
-H25_V1_SPEC_SHA256 = "287e214aa37c41c3a06d0deb6838bb84168d682006c5f3d5a8142d923b868f15"
-H25_V1_RUNNER_SHA256 = "64b2c7d68ac4d07cae14b829a194455eb0cb3b005263a14fea1427b923366e8c"
+# H25 v2 (direct chassis parent; posted to Issue #1 as 7500687893 / 7500690098 / 7500691834 / 7500694296; run unchanged by
+# Gemini, result ELIMINATED 4/12, Issue #1 comment 7501837141).
+H25_V2_SPEC_SHA256 = "e504c5865c4b77d056828316fcc90f145909f157d6f43b54b51d80bc1b5a5d7a"
+H25_V2_RUNNER_SHA256 = "99b94ac1740c89313d2f260ad9f27c4fc7297a7d800a588d65112d9e51745d6c"
 INTERPRETATION_NOTES = [
     "sl_intraday_excursion_beyond_sl_r 是『若停損被滑價』的假設值，實際成交仍記在 SL；不參與門檻，不可與已實現虧損相加（沿用 H24：風險管理 7490156469）。",
     "出場延後時同時持倉可能超過 8 檔：請同看 days_with_more_than_8_open_at_close 與實際最大總槓桿（沿用 H24：風險管理 7490156469）。",
-    "本程式不處理 CRLF；commit 時須確保 LF 行尾（見規格 open_items），否則規格驗證會中止而不會算錯（沿用 H24：執行 7490163106）。",
+    "本程式不處理 CRLF；commit 時須確保 LF 行尾（見規格 governance.line_endings），否則規格驗證會中止而不會算錯（沿用 H24：執行 7490163106）。",
     "沿用 H24 v3 規則（CL-10）：順延出場若會越過強平日，改走強平日規則；deferral_capped_at_force_close 筆數見 exit_fallback_counts。",
-    "H25 依『過去 vol_lookback_days 日已實現波動度』排序（不是報酬）；與 H24 訊號的重疊見 h24_signal_overlap（非門檻、無損益）。",
-    "固定 R 下低波動多單名目大、高波動空單名目小，組合名目淨多是構造使然；請同看 daily_long_short_net_notional_usdt 與 pool_ew_return_beta。",
-    "v2（策略組 7493788461）解讀規則，非門檻、不改判定：12 道門檻全過時，若扣掉 beta×池等權報酬後的 OOS 淨利 <= 0，或該扣除部分 > OOS 淨利一半，verdict 仍為 PROVISIONAL，但必須註明『主要來自名目／beta 曝險，不能當作低波動異象成立』；見 beta_exposure_interpretation_rule。",
-    "v2：名目淨多不等於 beta 淨多（低波動幣的 beta 通常較低）；規格 hypothesis 的『主要賺相對報酬』是待驗假說，不是前提，以 beta_exposure_interpretation_rule 的實際計算為準（策略組 7493788461）。",
-    "v2：低波動多單的 ATR 小，名目可能明顯大於 H24；請同看 notional_cap_hit_count、實際最大總名目與槓桿；高波動空單名目小，OKX 取整診斷請多看 below_minSz_count（執行 7493785384）。",
-    "v2：空單候選集中在新上市高波動幣；請優先看 hard_sl_fill_at_exit_day_extreme_stress 的 penalty_usdt_short_only（風險管理 7493794317）。",
-    "v2：多單腿集中在少數大型幣；請看 long_leg_net_ex_most_selected_coin（交易對 7493802048）與 selection_profile 的 top10 多單幣入選週數（策略組 7493788461）。",
-    "v2（77 決定，最終）：下架幣造成的倖存者偏誤仍未解決；77 決定不暫停新題目。判定上限仍為 PROVISIONAL。",
-    "v2（77 決定，最終）：k=3、k=6 鄰居為非門檻診斷，見 k_neighbor_diagnostics_non_gating；計入試驗帳（約 88 + 2），不參與 G0–G11。",
+    "H26 依『異常成交額』排序：score = ln(ADV_7d / ADV_base)。ADV_7d 與流動性過濾同一個因果 7 日平均（[E−7 日, E−4h] 42 根 4H）；ADV_base 只用其前 base_window_days 日（不重疊、完全在 E 之前）。分數不含任何價格。",
+    "與 H24（7 日報酬）、H25（30 日波動）的重疊見 prior_signal_overlap（非門檻、無損益）：score 與『7 日報酬絕對值』或與『30 日波動』的相關若很高，代表 H26 可能只是 H24／H25 的變形。",
+    "成交量暴增常伴隨大漲或大跌：請看 leg_net_by_prior_7d_return_sign；若多單腿淨利幾乎全部來自 7 日報酬為正（或為負）的那一半，H26 實質上接近 H17 動能（或 H24 反轉），不能當作成交量異常溢酬成立。",
+    "固定 R 下，成交量暴增幣 ATR 通常較大 → 多單名目較小；成交量萎縮幣 ATR 較小 → 空單名目較大；組合可能名目淨空（推論、未查證）。請同看 daily_long_short_net_notional_usdt、pool_ew_return_beta 與 beta_exposure_interpretation_rule。",
+    "沿用 H25 v2 解讀規則（策略組 7493788461；非門檻、不改判定）：12 道門檻全過時，若扣掉 beta×池等權報酬後的 OOS 淨利 <= 0，或該扣除部分 > OOS 淨利一半，verdict 仍為 PROVISIONAL，但必須註明『主要來自名目／beta 曝險，不能當作成交量異常溢酬成立』；見 beta_exposure_interpretation_rule。",
+    "空單腿是成交量萎縮幣，多單腿是成交量暴增幣；請看 long_leg_net_ex_most_selected_coin、short_leg_net_ex_most_selected_coin 與 selection_profile 的 top10 入選週數（沿用 H25 v2：交易對 7493802048）。",
+    "多單腿可能集中在事件驅動暴漲幣（妖幣）：請優先看 hard_sl_fill_at_exit_day_extreme_stress（全體與只算空單）、sl_intraday_excursion_beyond_sl_r 與 net_2x_ex_top10_best_days_usdt（沿用 H25 v2：風險管理 7493794317）。",
+    "k=3、k=6 鄰居為非門檻診斷（沿用 H25 v2 的 77 決定），計入試驗帳；H26 另列 MDD、Sharpe、G9 型壓力、最大總名目與同時持倉（回應風險管理 7501562849）。k 鄰居結果再好也不能當候選參數，要用須另行預先註冊。",
+    "下架幣造成的倖存者偏誤仍未解決；判定上限仍為 PROVISIONAL。",
 ]
 SURVIVORSHIP_LEG_NOTICE = ("倖存者偏誤（方向推論、未查證）：池內已下架而可交易的幣為 0，且 RVN 在 vol4h 無資料而從不合格。"
-                           "之後崩盤、下架的幣，事前多半是高波動幣，最可能落在空單腿；它們不在池內，代表空單腿少了這部分可能的"
-                           "獲利、偏悲觀；多單腿（低波動）受影響方向不明。這只是推論，判定上限仍為 PROVISIONAL，"
-                           "G10 與 G1 須同時看多空兩腿獨立結果。")
+                           "之後下架的幣，事前常見成交量持續萎縮（會落在空單腿：空單腿少了這部分可能的獲利、偏悲觀），"
+                           "但崩盤前後也常見成交量暴增（會落在多單腿：多單腿少了這部分可能的虧損、偏樂觀）。兩個方向相反，"
+                           "淨影響不明。這只是推論，判定上限仍為 PROVISIONAL，G10 與 G1 須同時看多空兩腿獨立結果。")
 
 EXPECTED_NPZ_COUNT = 286
 EXPECTED_FUNDING_ROWS = 960_245
@@ -117,26 +119,29 @@
 WARMUP_VALID_1D = 90
 MIN_POOL = 12
 MC_TRIALS = 100
-MC_SEED = 20261208
-PRIOR_TRIALS_APPROX = 83
+MC_SEED = 20261209
+PRIOR_TRIALS_APPROX = 90
 
-VOL_MIN_RETURN_SHARE = 0.90   # a coin needs >= ceil(0.90 * L) calendar-adjacent valid daily returns in the window
-H24_SIGNAL_LOOKBACK = 7        # only for the non-gating h24_signal_overlap diagnostic (H24 score = 7-day return)
+RECENT_WINDOW_DAYS = 7          # numerator window = the causal 7-day liquidity window [E-7d, E-4h] (42 4H bars), fixed
+BASE_MIN_BAR_SHARE = 0.90       # baseline window needs >= ceil(0.90 * 6 * B) 4H volume bars
+VOL_MIN_RETURN_SHARE = 0.90     # only for the non-gating prior_signal_overlap diagnostic (H25 score coverage rule)
+H24_SIGNAL_LOOKBACK = 7         # only for non-gating diagnostics (H24 score = 7-day return)
+H25_SIGNAL_LOOKBACK = 30        # only for the non-gating prior_signal_overlap diagnostic (H25 score = 30-day realised vol)
 
-# v2 additive (77 decision, final): k_per_side neighbours run as NON-gate diagnostics only; they are NOT in TRIALS,
-# so the G6 neighbour count (nb_pass over TRIALS[1:]) and all gates are unchanged. Counted in the trial ledger (~88 + 2).
+# Inherited from H25 v2 (77 decision, final): k_per_side neighbours run as NON-gate diagnostics only; they are NOT in TRIALS,
+# so the G6 neighbour count (nb_pass over TRIALS[1:]) and all gates are unchanged. Counted in the trial ledger (~90 + 7).
 K_DIAGNOSTIC_NEIGHBORS = [
-    {"id": "KD1_K_PER_SIDE_3", "vol_lookback_days": 30, "k_per_side": 3, "hold_days": 7, "sl_atr": 3.0},
-    {"id": "KD2_K_PER_SIDE_6", "vol_lookback_days": 30, "k_per_side": 6, "hold_days": 7, "sl_atr": 3.0},
+    {"id": "KD1_K_PER_SIDE_3", "base_window_days": 28, "k_per_side": 3, "hold_days": 7, "sl_atr": 3.0},
+    {"id": "KD2_K_PER_SIDE_6", "base_window_days": 28, "k_per_side": 6, "hold_days": 7, "sl_atr": 3.0},
 ]
 TRIALS = [
-    {"id": "P0_PRIMARY", "vol_lookback_days": 30, "k_per_side": 4, "hold_days": 7, "sl_atr": 3.0},
-    {"id": "N1_SHORTER_VOL_WINDOW", "vol_lookback_days": 20, "k_per_side": 4, "hold_days": 7, "sl_atr": 3.0},
-    {"id": "N2_LONGER_VOL_WINDOW", "vol_lookback_days": 60, "k_per_side": 4, "hold_days": 7, "sl_atr": 3.0},
-    {"id": "N3_TIGHTER_SL", "vol_lookback_days": 30, "k_per_side": 4, "hold_days": 7, "sl_atr": 2.0},
-    {"id": "N4_WIDER_SL", "vol_lookback_days": 30, "k_per_side": 4, "hold_days": 7, "sl_atr": 4.0},
+    {"id": "P0_PRIMARY", "base_window_days": 28, "k_per_side": 4, "hold_days": 7, "sl_atr": 3.0},
+    {"id": "N1_SHORTER_BASE_WINDOW", "base_window_days": 14, "k_per_side": 4, "hold_days": 7, "sl_atr": 3.0},
+    {"id": "N2_LONGER_BASE_WINDOW", "base_window_days": 56, "k_per_side": 4, "hold_days": 7, "sl_atr": 3.0},
+    {"id": "N3_TIGHTER_SL", "base_window_days": 28, "k_per_side": 4, "hold_days": 7, "sl_atr": 2.0},
+    {"id": "N4_WIDER_SL", "base_window_days": 28, "k_per_side": 4, "hold_days": 7, "sl_atr": 4.0},
 ]
-NEIGHBOR_VOL_WINDOWS = (20, 60)
+NEIGHBOR_BASE_WINDOWS = (14, 56)
 
 
 # ---------------------------------------------------------------------------
@@ -300,6 +305,41 @@
     return elig, monthly
 
 
+def attach_volume_series(vol_db: Path, coins: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
+    """H26: per-coin 4H quote-volume series for the abnormal-volume baseline. Same locked file and hash as the liquidity
+    filter (read-only; load_causal_volume itself is unchanged). Keeps 4H-aligned timestamps only, drops an exact duplicate
+    timestamp (first row kept) and drops non-finite or negative values; stores sorted open times in coins[i]['v4_ts'] and
+    a leading-zero cumulative sum in coins[i]['v4_cum']. Returns an audit dict (counts only)."""
+    verify_sha256(vol_db, EXPECTED_VOL4H_DB_SHA256, "vol4h sqlite (abnormal-volume series)")
+    con = sqlite3.connect(f"file:{vol_db}?mode=ro", uri=True)
+    rows = con.execute("SELECT inst_id, ts, vol_ccy_quote FROM vol4h ORDER BY inst_id, ts").fetchall()
+    con.close()
+    by_coin: Dict[str, Tuple[List[int], List[float]]] = defaultdict(lambda: ([], []))
+    misaligned = 0; dup = 0; bad = 0
+    for inst_id, ts, vq in rows:
+        if inst_id not in coins:
+            continue
+        t = int(ts)
+        if t % H4_MS != 0:
+            misaligned += 1
+            continue
+        tl, vl = by_coin[inst_id]
+        if tl and tl[-1] == t:
+            dup += 1
+            continue
+        v = float(vq) if vq is not None else float("nan")
+        if not (math.isfinite(v) and v >= 0.0):
+            bad += 1
+            continue
+        tl.append(t); vl.append(v)
+    for inst_id, c in coins.items():
+        tl, vl = by_coin.get(inst_id, ([], []))
+        c["v4_ts"] = np.asarray(tl, dtype=np.int64)
+        c["v4_cum"] = np.concatenate(([0.0], np.cumsum(np.asarray(vl, dtype=np.float64))))
+    return {"coins_with_volume_rows": len(by_coin), "dropped_misaligned_ts_rows": misaligned,
+            "dropped_duplicate_ts_rows": dup, "dropped_nonfinite_or_negative_rows": bad}
+
+
 def load_funding(fund_db: Path, coins: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Any]]:
     verify_sha256(fund_db, EXPECTED_FUNDING_DB_SHA256, "funding sqlite")
     con = sqlite3.connect(f"file:{fund_db}?mode=ro", uri=True)
@@ -425,7 +465,7 @@
 
 
 # ---------------------------------------------------------------------------
-# Signal: weekly cross-sectional ranking
+# Signal: weekly cross-sectional ranking (H26: abnormal 4H quote volume)
 # ---------------------------------------------------------------------------
 def rebalance_days(win: Dict[str, int]) -> List[int]:
     out = []
@@ -458,28 +498,56 @@
     return v, n
 
 
-def eligible_pool(coins, elig_by_day, entry_day: int, lookback_days: int, counters: Dict[str, int]) -> List[Tuple[str, float, float]]:
-    """Returns list of (inst_id, realised_vol_L, atr_t) for coins eligible at entry_day (H25: score = realised volatility)."""
+def min_base_bars(base_days: int) -> int:
+    return int(math.ceil(BASE_MIN_BAR_SHARE * 6 * base_days - 1e-9))
+
+
+def baseline_adv(c: Dict[str, Any], entry_day: int, base_days: int) -> Tuple[Optional[float], int]:
+    """Mean daily quote volume over the 4H bars whose open time is in [E - (7 + B) d, E - 7 d): the B days immediately
+    before the 7-day liquidity window (no overlap; entirely before E). adv = (sum of bar volumes / bars found) x 6.
+    Returns (adv or None, bars_found); None when bars_found < ceil(0.90 x 6B) or adv is not finite and > 0."""
+    ts = c["v4_ts"]; cum = c["v4_cum"]
+    lo = entry_day - (RECENT_WINDOW_DAYS + base_days) * DAY_MS
+    hi = entry_day - RECENT_WINDOW_DAYS * DAY_MS
+    i0 = int(np.searchsorted(ts, lo, side="left")); i1 = int(np.searchsorted(ts, hi, side="left"))
+    n = i1 - i0
+    if n < min_base_bars(base_days) or n <= 0:
+        return None, n
+    adv = float(cum[i1] - cum[i0]) / n * 6.0
+    if not (adv > 0 and math.isfinite(adv)):
+        return None, n
+    return adv, n
+
+
+def eligible_pool(coins, elig_by_day, entry_day: int, base_days: int, counters: Dict[str, int]) -> List[Tuple[str, float, float]]:
+    """Returns list of (inst_id, abnormal_volume_score, atr_t) for coins eligible at entry_day.
+    H26: score = ln(ADV_7d / ADV_base); ADV_7d is the causal liquidity-filter value elig_by_day[E][inst_id]."""
     t = entry_day - DAY_MS
     pool = []
-    for inst_id in sorted(elig_by_day.get(entry_day, {}).keys()):
+    day_elig = elig_by_day.get(entry_day, {})
+    for inst_id in sorted(day_elig.keys()):
         c = coins[inst_id]
         it = c["idx"].get(t); ie = c["idx"].get(entry_day)
         if it is None or ie is None:
             counters["excluded_nonconsecutive_valid_1d_bar"] += 1
             continue
-        vol, _n = realized_vol(c, t, lookback_days)
-        if vol is None:
-            counters["excluded_insufficient_vol_returns"] += 1
+        base, n_bars = baseline_adv(c, entry_day, base_days)
+        if base is None:
+            if n_bars < min_base_bars(base_days) or n_bars <= 0:
+                counters["excluded_insufficient_baseline_volume_bars"] += 1
+            else:
+                counters["excluded_baseline_volume_nonpositive"] += 1
             continue
-        if not (vol > 0 and math.isfinite(vol)):
-            counters["excluded_vol_nonpositive"] += 1
+        adv7 = float(day_elig[inst_id])
+        score = math.log(adv7 / base) if adv7 > 0 else float("nan")
+        if not math.isfinite(score):
+            counters["excluded_score_nonfinite"] += 1
             continue
         atr = float(c["atr14"][it])
         if not (atr > 0 and math.isfinite(atr)):
             counters["excluded_atr_unavailable"] += 1
             continue
-        pool.append((inst_id, vol, atr))
+        pool.append((inst_id, score, atr))
     return pool
 
 
@@ -508,43 +576,65 @@
 
 
 def select_legs(pool: List[Tuple[str, float, float]], K: int) -> Tuple[List, List]:
-    """Ascending by score (realised vol), ties by inst_id: lowest K -> LONG, highest K -> SHORT."""
+    """H26: ascending by score (abnormal volume), ties by inst_id: highest K -> LONG, lowest K -> SHORT.
+    Returns (longs, shorts)."""
     ranked = sorted(pool, key=lambda x: (x[1], x[0]))
-    return ranked[:K], ranked[-K:]
+    return ranked[-K:], ranked[:K]
+
 
+def ret7_at(c: Dict[str, Any], t: int) -> Optional[float]:
+    """7-day close-to-close return at signal day t (C[t] / C[t - 7 d] - 1); None unless both are valid 1D bars."""
+    i1 = c["idx"].get(t); i0 = c["idx"].get(t - H24_SIGNAL_LOOKBACK * DAY_MS)
+    if i1 is None or i0 is None:
+        return None
+    return float(c["C"][i1]) / float(c["C"][i0]) - 1.0
 
-def h24_signal_overlap(coins, pools_used: Dict[int, List], K: int) -> Dict[str, Any]:
-    """Non-gating, no PnL: how much the H25 weekly picks overlap with what the H24 score (7-day return, H24 v3 rule:
-    lowest K long / highest K short) would pick from the same pool members that have a valid t-7 bar."""
-    rho_ret, rho_abs = [], []
-    share = {"long_in_h24_long": [], "short_in_h24_short": [], "long_in_h24_short": [], "short_in_h24_long": []}
+
+def prior_signal_overlap(coins, pools_used: Dict[int, List], K: int) -> Dict[str, Any]:
+    """Non-gating, no PnL: how much the H26 weekly picks overlap with what the H24 score (7-day return; lowest K long /
+    highest K short) and the H25 score (30-day realised vol; lowest K long / highest K short) would pick from the same
+    pool members that have a valid 7-day return AND a valid H25 volatility. Also Spearman correlations of the H26 score
+    with ret7, |ret7| and vol30, and the share of H26 long / short picks whose 7-day return was positive."""
+    rho = {"vs_ret7": [], "vs_abs_ret7": [], "vs_vol30": []}
+    keys = ["long_in_h24_long", "short_in_h24_short", "long_in_h24_short", "short_in_h24_long",
+            "long_in_h25_long", "short_in_h25_short", "long_in_h25_short", "short_in_h25_long"]
+    share: Dict[str, List[float]] = {k: [] for k in keys}
+    pos_l: List[float] = []; pos_s: List[float] = []
     weeks_scored = 0
     for E in sorted(pools_used):
         pool = pools_used[E]
         t = E - DAY_MS
         sub = []
-        for inst_id, vol, _a in pool:
+        for inst_id, sc, _a in pool:
             c = coins[inst_id]
-            it = c["idx"].get(t); il = c["idx"].get(t - H24_SIGNAL_LOOKBACK * DAY_MS)
-            if it is None or il is None:
+            r7 = ret7_at(c, t)
+            v30, _n = realized_vol(c, t, H25_SIGNAL_LOOKBACK)
+            if r7 is None or v30 is None:
                 continue
-            sub.append((inst_id, vol, float(c["C"][it]) / float(c["C"][il]) - 1.0))
+            sub.append((inst_id, sc, r7, v30))
+        h26_long, h26_short = select_legs(pool, K)
+        L_ids = [x[0] for x in h26_long]; S_ids = [x[0] for x in h26_short]
+        r7_map = {x[0]: x[2] for x in sub}
+        lk = [r7_map[i] for i in L_ids if i in r7_map]; sk = [r7_map[i] for i in S_ids if i in r7_map]
+        if lk:
+            pos_l.append(sum(1 for v in lk if v > 0) / len(lk))
+        if sk:
+            pos_s.append(sum(1 for v in sk if v > 0) / len(sk))
         if len(sub) < 2 * K:
             continue
         weeks_scored += 1
-        r = spearman([s[1] for s in sub], [s[2] for s in sub]); ra = spearman([s[1] for s in sub], [abs(s[2]) for s in sub])
-        if r is not None:
-            rho_ret.append(r)
-        if ra is not None:
-            rho_abs.append(ra)
-        h25_long, h25_short = select_legs(pool, K)
-        by_ret = sorted(sub, key=lambda x: (x[2], x[0]))
-        h24_long = {x[0] for x in by_ret[:K]}; h24_short = {x[0] for x in by_ret[-K:]}
-        L_ids = [x[0] for x in h25_long]; S_ids = [x[0] for x in h25_short]
-        share["long_in_h24_long"].append(sum(1 for i in L_ids if i in h24_long) / K)
-        share["short_in_h24_short"].append(sum(1 for i in S_ids if i in h24_short) / K)
-        share["long_in_h24_short"].append(sum(1 for i in L_ids if i in h24_short) / K)
-        share["short_in_h24_long"].append(sum(1 for i in S_ids if i in h24_long) / K)
+        for nm, j, f in (("vs_ret7", 2, None), ("vs_abs_ret7", 2, abs), ("vs_vol30", 3, None)):
+            r = spearman([s[1] for s in sub], [(f(s[j]) if f else s[j]) for s in sub])
+            if r is not None:
+                rho[nm].append(r)
+        by_ret = sorted(sub, key=lambda x: (x[2], x[0])); by_vol = sorted(sub, key=lambda x: (x[3], x[0]))
+        h24_l = {x[0] for x in by_ret[:K]}; h24_s = {x[0] for x in by_ret[-K:]}
+        h25_l = {x[0] for x in by_vol[:K]}; h25_s = {x[0] for x in by_vol[-K:]}
+        for tag, pl, ps in (("h24", h24_l, h24_s), ("h25", h25_l, h25_s)):
+            share[f"long_in_{tag}_long"].append(sum(1 for i in L_ids if i in pl) / K)
+            share[f"short_in_{tag}_short"].append(sum(1 for i in S_ids if i in ps) / K)
+            share[f"long_in_{tag}_short"].append(sum(1 for i in L_ids if i in ps) / K)
+            share[f"short_in_{tag}_long"].append(sum(1 for i in S_ids if i in pl) / K)
     def mq(v):
         if not v:
             return {"count": 0, "mean": None, "p10": None, "median": None, "p90": None}
@@ -552,15 +642,17 @@
         return {"count": int(a.size), "mean": rnd(np.mean(a), 4), "p10": rnd(np.percentile(a, 10), 4),
                 "median": rnd(np.median(a), 4), "p90": rnd(np.percentile(a, 90), 4)}
     return {"non_gating": True, "no_pnl": True, "weeks_scored": weeks_scored,
-            "spearman_vol_vs_ret7": mq(rho_ret), "spearman_vol_vs_abs_ret7": mq(rho_abs),
+            "spearman_score_vs_ret7": mq(rho["vs_ret7"]), "spearman_score_vs_abs_ret7": mq(rho["vs_abs_ret7"]),
+            "spearman_score_vs_vol30": mq(rho["vs_vol30"]),
             "pick_overlap_share": {k: mq(v) for k, v in share.items()},
-            "note": "H24 分數 = 7 日報酬；只在同週同池、且有 t−7 有效棒的幣上比較。重疊高代表 H25 與 H24 選幣相近。"}
+            "h26_long_picks_with_positive_ret7_share": mq(pos_l), "h26_short_picks_with_positive_ret7_share": mq(pos_s),
+            "note": "H24 分數 = 7 日報酬、H25 分數 = 30 日已實現波動；只在同週同池、且兩者都算得出來的幣上比較（H26 腿取自全池）。重疊或相關高代表 H26 與 H24／H25 選幣相近。"}
 
 
 def selection_profile(pools_used: Dict[int, List], K: int) -> Dict[str, Any]:
-    """Non-gating, no PnL: which coins the rule picks, how often, how persistent, and the leg volatility levels."""
+    """Non-gating, no PnL: which coins the rule picks, how often, how persistent, and the leg volume-ratio levels."""
     cnt_l: Dict[str, int] = defaultdict(int); cnt_s: Dict[str, int] = defaultdict(int)
-    vl, vs, vp, ratio = [], [], [], []
+    rl, rs, rp = [], [], []
     keep_l, keep_s = [], []
     prev_l: Optional[set] = None; prev_s: Optional[set] = None
     for E in sorted(pools_used):
@@ -570,10 +662,8 @@
             cnt_l[x[0]] += 1
         for x in sh:
             cnt_s[x[0]] += 1
-        ml = float(np.median([x[1] for x in lg])); ms = float(np.median([x[1] for x in sh]))
-        vl.append(ml); vs.append(ms); vp.append(float(np.median([x[1] for x in pool])))
-        if ml > 0:
-            ratio.append(ms / ml)
+        rl.append(float(np.median([math.exp(x[1]) for x in lg]))); rs.append(float(np.median([math.exp(x[1]) for x in sh])))
+        rp.append(float(np.median([math.exp(x[1]) for x in pool])))
         cl = {x[0] for x in lg}; cs = {x[0] for x in sh}
         if prev_l is not None:
             keep_l.append(len(cl & prev_l) / K); keep_s.append(len(cs & prev_s) / K)
@@ -584,17 +674,16 @@
     return {"non_gating": True, "no_pnl": True, "executed_weeks": n,
             "unique_long_coins": len(cnt_l), "unique_short_coins": len(cnt_s),
             "top10_long_coins_[coin,weeks,share]": top(cnt_l), "top10_short_coins_[coin,weeks,share]": top(cnt_s),
-            "weekly_median_daily_vol_long_leg": dist5(np.asarray(vl)), "weekly_median_daily_vol_short_leg": dist5(np.asarray(vs)),
-            "weekly_median_daily_vol_pool": dist5(np.asarray(vp)),
-            "short_over_long_vol_ratio": dist5(np.asarray(ratio)),
+            "weekly_median_volume_ratio_long_leg": dist5(np.asarray(rl)), "weekly_median_volume_ratio_short_leg": dist5(np.asarray(rs)),
+            "weekly_median_volume_ratio_pool": dist5(np.asarray(rp)),
             "week_to_week_same_coin_share": {"long": dist5(np.asarray(keep_l)), "short": dist5(np.asarray(keep_s))},
-            "note": "波動度為日對數報酬標準差（未年化）；同幣連續入選比例高代表換手低、先平再開成本見 reselection_extra_cost。"}
+            "note": "volume ratio = ADV_7d / ADV_base（= exp(score)，未取對數）；同幣連續入選比例高代表換手低、先平再開成本見 reselection_extra_cost。"}
 
 
 # ---------------------------------------------------------------------------
-# v2 additive diagnostics (non-gating; no change to trades, gates or verdict)
+# Diagnostics inherited from H25 v2 (non-gating; no change to trades, gates or verdict)
 # ---------------------------------------------------------------------------
-BETA_EXPOSURE_TEXT = "主要來自名目／beta 曝險，不能當作低波動異象成立"
+BETA_EXPOSURE_TEXT = "主要來自名目／beta 曝險，不能當作成交量異常溢酬成立"
 
 
 def pool_beta_pairs(coins, run: Dict[str, Any]) -> Tuple[List[float], List[float]]:
@@ -623,13 +712,13 @@
 
 def beta_exposure_rule(xs: List[float], ys: List[float], oos_net_2x: float, all_12_passed: bool,
                        data_invalid: bool) -> Dict[str, Any]:
-    """策略組 7493788461 interpretation rule (NOT a gate; never changes the verdict).
+    """Inherited from H25 v2 (策略組 7493788461): interpretation rule (NOT a gate; never changes the verdict).
     beta = OLS slope (with intercept, = cov/var, identical to pool_beta) of strategy daily 2x PnL on the pool equal-weight
     daily return; beta_component = beta * sum(pool equal-weight returns over the regression days);
     residual = OOS 2x net - beta_component.
     Triggered when residual <= 0 OR beta_component > 0.5 * OOS 2x net (when OOS 2x net > 0).
     applies_to_verdict only when all 12 gates pass (verdict PROVISIONAL) and data is valid."""
-    base = {"non_gating": True, "changes_verdict": False, "source": "策略組 7493788461",
+    base = {"non_gating": True, "changes_verdict": False, "source": "沿用 H25 v2（策略組 7493788461）",
             "rule": "12 道門檻全過（verdict=PROVISIONAL）時：OOS_2X_NET − beta×Σ(池等權日報酬) <= 0，或 beta×Σ(池等權日報酬) > 0.5×OOS_2X_NET → 必須註明『" + BETA_EXPOSURE_TEXT + "』。",
             "beta_definition": "與 pool_beta 相同的 OLS 斜率（含截距）與相同的日配對；截距（alpha）不計入 beta 部分。",
             "all_12_gates_passed": bool(all_12_passed), "data_invalid": bool(data_invalid)}
@@ -683,17 +772,26 @@
 
 
 def k_neighbor_diagnostic(coins, funding, elig_by_day, cfg: Dict[str, Any]) -> Dict[str, Any]:
-    """v2 additive (77 decision, final): same mechanism as P0, only k_per_side changed (3 or 6). NON-gate diagnostic:
-    reports IS/OOS 2x net and PF (plus 1x net/PF, trade count) and is never passed to build_gates."""
+    """Inherited from H25 v2 (77 decision, final): same mechanism as P0, only k_per_side changed (3 or 6). NON-gate
+    diagnostic, never passed to build_gates. H26 adds MDD, Sharpe, the G9-style stress, max gross notional / leverage and
+    max concurrent positions (風險管理 7501562849)."""
     out: Dict[str, Any] = {"non_gating": True, "counted_in_trial_ledger": True, "params": cfg,
-                           "note": "與 P0 同一機制，只改 k_per_side；非門檻診斷，不參與 G0–G11（含 G6 鄰居數）。"}
+                           "note": "與 P0 同一機制，只改 k_per_side；非門檻診斷，不參與 G0–G11（含 G6 鄰居數）；結果再好也不能當候選參數。"}
     for w in ("IS", "OOS"):
-        r = run_window(coins, funding, elig_by_day, cfg, w, False)
+        r = run_window(coins, funding, elig_by_day, cfg, w, True)
         s = summarize(r, False, None)
         ps = [len(p) for p in r["pools_used"].values()]
+        gross = r["day_long_notional"] + r["day_short_notional"]
+        mx = float(np.max(gross)) if gross.size else 0.0
         out[w] = {"trades": s["trades"], "executed_weeks": s["executed_weeks"], "scheduled_weeks": s["scheduled_weeks"],
                   "net_2x_usdt": s["net_2x_usdt"], "pf_2x": s["pf_2x"],
                   "net_1x_usdt": s["net_1x_usdt"], "pf_1x": s["pf_1x"],
+                  "annualized_daily_sharpe_2x": s["annualized_daily_sharpe_2x"],
+                  "mdd_1d_close_mtm_2x_usdt": s["mdd_1d_close_mtm_2x_usdt"],
+                  "hard_sl_count": s["hard_sl_penalty_count"],
+                  "net_2x_after_sl_plus_0_25R_usdt": s["net_2x_after_sl_plus_0_25R_usdt"],
+                  "actual_max_gross_notional_usdt_at_close": rnd(mx), "actual_max_gross_leverage_at_close": rnd(mx / E0),
+                  "max_open_at_close": int(np.max(r["day_open_count"])) if r["day_open_count"].size else 0,
                   "min_executed_week_pool_size": min(ps) if ps else None,
                   "weeks_legs_overlap": k_neighbor_leg_overlap_weeks(r["pools_used"], cfg["k_per_side"])}
     return out
@@ -733,6 +831,24 @@
     return out
 
 
+def leg_net_by_prior_7d_return_sign(coins, trades: List[Dict[str, Any]]) -> Dict[str, Any]:
+    """Non-gating (H26): per leg, 2x net split by the sign of the coin's 7-day return at the signal day t = E - 1 d
+    (ret7_at; 'unknown' when either bar is not a valid 1D bar). Checks whether the abnormal-volume legs are in effect a
+    momentum (H17) or reversal (H24) bet."""
+    out: Dict[str, Any] = {"non_gating": True}
+    for side, nm in ((1, "LONG"), (-1, "SHORT")):
+        b = {"prior_ret7_positive": [0, 0.0], "prior_ret7_non_positive": [0, 0.0], "prior_ret7_unknown": [0, 0.0]}
+        for t in trades:
+            if t["side"] != side:
+                continue
+            r7 = ret7_at(coins[t["inst_id"]], t["entry_day"] - DAY_MS)
+            k = "prior_ret7_unknown" if r7 is None else ("prior_ret7_positive" if r7 > 0 else "prior_ret7_non_positive")
+            b[k][0] += 1; b[k][1] += t["net_2x"]
+        out[nm] = {k: {"trades": v[0], "net_2x_usdt": rnd(v[1])} for k, v in b.items()}
+    out["note"] = "依訊號日 t = E − 1 日的 7 日報酬正負拆開各腿 2x 淨利；若某腿淨利幾乎全來自同一號誌，H26 可能只是動能或反轉的變形。"
+    return out
+
+
 # ---------------------------------------------------------------------------
 # Trade simulation
 # ---------------------------------------------------------------------------
@@ -942,7 +1058,7 @@
 def run_window(coins, funding, elig_by_day, cfg: Dict[str, Any], wname: str, want_detail: bool,
                random_rng: Optional[np.random.Generator] = None, fixed_pools: Optional[Dict[int, List]] = None) -> Dict[str, Any]:
     win = WINDOWS[wname]
-    K = cfg["k_per_side"]; L = cfg["vol_lookback_days"]
+    K = cfg["k_per_side"]; Bw = cfg["base_window_days"]
     counters = defaultdict(int)
     sched = rebalance_days(win)
     trades: List[Dict[str, Any]] = []
@@ -956,7 +1072,7 @@
                 counters["rebalance_skipped_small_pool"] += 1
                 continue
         else:
-            pool = eligible_pool(coins, elig_by_day, E, L, counters)
+            pool = eligible_pool(coins, elig_by_day, E, Bw, counters)
         pool_sizes.append(len(pool))
         if len(pool) < MIN_POOL:
             counters["rebalance_skipped_small_pool"] += 1
@@ -964,7 +1080,7 @@
         pools_used[E] = pool
         executed_weeks += 1
         if random_rng is None:
-            longs, shorts = select_legs(pool, K)   # H25: lowest realised vol LONG, highest SHORT
+            longs, shorts = select_legs(pool, K)   # H26: highest abnormal volume LONG, lowest SHORT
         else:
             pick = random_rng.choice(len(pool), size=2 * K, replace=False)
             longs = [pool[i] for i in pick[:K]]; shorts = [pool[i] for i in pick[K:]]
@@ -1483,11 +1599,11 @@
 def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
     _disable_network()
     t0 = time.time()
-    ap = argparse.ArgumentParser(description="H25 v2 offline pre-registered backtest")
-    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23/H24/H25 input files")
+    ap = argparse.ArgumentParser(description="H26 v1 offline pre-registered backtest")
+    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H26 input files")
     ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (default: <script dir>/data/{H14_CSV_NAME})")
     ap.add_argument("--okx-specs", default=None, help=f"Path to {OKX_SPECS_NAME} (default: <script dir>/data/{OKX_SPECS_NAME})")
-    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H25_v1_results.json)")
+    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H26_v1_results.json)")
     ap.add_argument("--pool-precheck-only", action="store_true",
                     help="Only load candles + causal volume and write weekly eligible-pool sizes and the selection profile (no funding, no trades, no PnL).")
     args = ap.parse_args(argv)
@@ -1497,45 +1613,47 @@
     spec_path = base / SPEC_FILENAME
     h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
     okx_path = Path(args.okx_specs) if args.okx_specs else base / "data" / OKX_SPECS_NAME
-    default_out = "H25_v2_pool_precheck.json" if args.pool_precheck_only else "H25_v2_results.json"
+    default_out = "H26_v1_pool_precheck.json" if args.pool_precheck_only else "H26_v1_results.json"
     out_path = Path(args.out) if args.out else base / default_out
 
-    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H25 v2 spec", text=True)
+    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H26 v1 spec", text=True)
     script_sha = sha256_posix_text(Path(__file__).resolve())
 
     print("[1/6] candles (286 npz, SHA256 per file) ...", flush=True)
     coins, n_npz = load_candles(data_root / REL_MANIFEST, data_root / REL_NPZ_ROOT)
     print("[2/6] causal 4H volume ...", flush=True)
     elig_by_day, monthly = load_causal_volume(data_root / REL_VOL_DB, coins)
+    print("[2b/6] 4H volume series for the abnormal-volume baseline ...", flush=True)
+    v_audit = attach_volume_series(data_root / REL_VOL_DB, coins)
 
     if args.pool_precheck_only:
-        res = {"research_id": RESEARCH_ID, "version": "v2", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
+        res = {"research_id": RESEARCH_ID, "version": "v1", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
                "hashes": {"spec_sha256_posix": spec_sha, "runner_script_sha256_posix": script_sha,
                           "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256},
-               "monthly_eligible_coins": monthly, "windows": {}}
+               "monthly_eligible_coins": monthly, "volume_series_audit": v_audit, "windows": {}}
         for w in ("IS", "OOS"):
             counters = defaultdict(int)
             sizes = {}
-            alt = {L_: {} for L_ in NEIGHBOR_VOL_WINDOWS}
+            alt = {L_: {} for L_ in NEIGHBOR_BASE_WINDOWS}
             p0_pools: Dict[int, List] = {}
             for E in rebalance_days(WINDOWS[w]):
-                pl = eligible_pool(coins, elig_by_day, E, TRIALS[0]["vol_lookback_days"], counters)
+                pl = eligible_pool(coins, elig_by_day, E, TRIALS[0]["base_window_days"], counters)
                 sizes[d2s(E)] = len(pl)
                 if len(pl) >= MIN_POOL:
                     p0_pools[E] = pl
-                for L_ in NEIGHBOR_VOL_WINDOWS:
+                for L_ in NEIGHBOR_BASE_WINDOWS:
                     alt[L_][d2s(E)] = len(eligible_pool(coins, elig_by_day, E, L_, defaultdict(int)))
             a = np.asarray(list(sizes.values()))
             res["windows"][w] = {"scheduled_weeks": len(sizes), "weeks_below_min_pool_12": int(np.sum(a < MIN_POOL)),
                                  "weeks_below_24": int(np.sum(a < 24)), "min": int(a.min()), "median": rnd(float(np.median(a)), 1),
                                  "max": int(a.max()), "exclusion_counters": dict(counters), "weekly_pool_size": sizes,
                                  "selection_profile_p0_no_pnl": selection_profile(p0_pools, TRIALS[0]["k_per_side"]),
-                                 "h24_signal_overlap_p0_no_pnl": h24_signal_overlap(coins, p0_pools, TRIALS[0]["k_per_side"]),
-                                 "neighbor_vol_window_pool_sizes": {f"L{L_}": {
+                                 "prior_signal_overlap_p0_no_pnl": prior_signal_overlap(coins, p0_pools, TRIALS[0]["k_per_side"]),
+                                 "neighbor_base_window_pool_sizes": {f"B{L_}": {
                                      "min": int(min(alt[L_].values())), "median": rnd(float(np.median(list(alt[L_].values()))), 1),
                                      "max": int(max(alt[L_].values())),
                                      "weeks_below_min_pool_12": int(sum(1 for v in alt[L_].values() if v < MIN_POOL)),
-                                     "weekly_pool_size": alt[L_]} for L_ in NEIGHBOR_VOL_WINDOWS}}
+                                     "weekly_pool_size": alt[L_]} for L_ in NEIGHBOR_BASE_WINDOWS}}
         out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
         print(f"pool precheck -> {out_path}", flush=True)
         return res
@@ -1559,7 +1677,8 @@
             if prim:
                 s["diagnostics"]["pool_ew_return_beta"] = pool_beta(coins, r)
                 s["diagnostics"]["selection_profile"] = selection_profile(r["pools_used"], cfg["k_per_side"])
-                s["diagnostics"]["h24_signal_overlap"] = h24_signal_overlap(coins, r["pools_used"], cfg["k_per_side"])
+                s["diagnostics"]["prior_signal_overlap"] = prior_signal_overlap(coins, r["pools_used"], cfg["k_per_side"])
+                s["diagnostics"]["leg_net_by_prior_7d_return_sign"] = leg_net_by_prior_7d_return_sign(coins, r["trades"])
                 s["diagnostics"]["long_leg_net_ex_most_selected_coin"] = leg_coin_concentration(
                     r["trades"], r["pools_used"], cfg["k_per_side"], 1)
                 s["diagnostics"]["short_leg_net_ex_most_selected_coin"] = leg_coin_concentration(
@@ -1568,7 +1687,7 @@
             raw[tid][w] = s
             trials_out[tid][w] = s
 
-    # v2 additive (77 decision, final): k=3 / k=6 NON-gate diagnostic neighbours (counted in ledger; not in gates).
+    # Inherited from H25 v2 (77 decision, final): k=3 / k=6 NON-gate diagnostic neighbours (counted in ledger; not in gates).
     print("[4b/6] k=3 / k=6 diagnostic neighbours (non-gate) ...", flush=True)
     k_diag = {cfg["id"]: k_neighbor_diagnostic(coins, funding, elig_by_day, cfg) for cfg in K_DIAGNOSTIC_NEIGHBORS}
 
@@ -1590,7 +1709,7 @@
     gates = build_gates(IS, OOS, rand["OOS"], nb_pass, g7)
     passed = sum(gates.values())
     verdict = decide_verdict(gates, data_invalid)
-    # v2 (策略組 7493788461): interpretation rule, computed after the verdict; it never changes gates or verdict.
+    # Inherited from H25 v2 (策略組 7493788461): interpretation rule, computed after the verdict; never changes gates or verdict.
     _bx, _by = pool_beta_pairs(coins, p0_runs["OOS"])
     beta_rule = beta_exposure_rule(_bx, _by, float(OOS["_net2_raw"]), len(gates) == 12 and all(gates.values()), bool(data_invalid))
 
@@ -1603,7 +1722,7 @@
     is_rate = IS["trades"] / IS["scheduled_weeks"] if IS["scheduled_weeks"] else 0.0
     oos_rate = OOS["trades"] / OOS["scheduled_weeks"] if OOS["scheduled_weeks"] else 0.0
     result = {
-        "research_id": RESEARCH_ID, "version": "v2", "offline_research_only": True,
+        "research_id": RESEARCH_ID, "version": "v1", "offline_research_only": True,
         "executed_utc": dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "runtime_seconds": None, "verdict": verdict, "gates_passed_count": passed, "gates_total": len(gates), "gates": gates,
         "gate_inputs": {"oos_random_p99_net_2x_usdt": rand["OOS"]["p99_net_2x_usdt"], "neighbors_passed": nb_pass,
@@ -1613,10 +1732,12 @@
                                     "is_trades_per_week": rnd(is_rate), "oos_trades_per_week": rnd(oos_rate),
                                     "oos_over_is_rate_ratio": rnd(oos_rate / is_rate) if is_rate > 0 else None}},
         "data_invalid_missing_funding": bool(data_invalid), "special_flags": flags,
-        "neighbor_coverage_note": "鄰居 N1–N4 只涵蓋 vol_lookback_days 與 sl_atr；k_per_side、hold_days、vol_min、min_pool、波動度定義（例如改用 ATR/價格或特質波動）『未測』。",
-        "series_trial_ledger": {"prior_trials_approx": PRIOR_TRIALS_APPROX, "h25_trials": len(TRIALS),
-                                "cumulative_trials_approx": PRIOR_TRIALS_APPROX + len(TRIALS),
-                                "note": "至 H24 止約 83 組（H24 為 5 組）；H25 再加 5 組；隨機對照不計入。日後 H25 修訂版不另計試驗。"},
+        "neighbor_coverage_note": "鄰居 N1–N4 只涵蓋 base_window_days（14／56）與 sl_atr（2／4）；近期視窗長度（固定 7 日，與流動性過濾同窗）、k_per_side（k=3／6 只做非門檻診斷）、hold_days、vol_min、min_pool、base_min_bar_share、成交額定義（例如扣除價格變動、用成交筆數或未平倉量）『未測』。",
+        "series_trial_ledger": {"prior_trials_approx_through_h25": PRIOR_TRIALS_APPROX,
+                                "h26_preregistered_trials_p0_plus_n1_n4": len(TRIALS),
+                                "h26_k_diagnostic_neighbors": len(K_DIAGNOSTIC_NEIGHBORS),
+                                "cumulative_trials_approx": PRIOR_TRIALS_APPROX + len(TRIALS) + len(K_DIAGNOSTIC_NEIGHBORS),
+                                "note": "至 H25 止約 90 組（H25 為 5 組加 k=3／6 兩組診斷）；H26 再加 5 組加 2 組非門檻 k 診斷，約 97 組；隨機對照不計入。H26 開跑前的修訂版不另計試驗。"},
         "survivorship_and_g7_notice": "即使 12 道全過，判定上限為 PROVISIONAL；G7 輸入未經獨立重算；G7 未過（含 UNVERIFIED）一律 ELIMINATED。",
         "survivorship_leg_notice": SURVIVORSHIP_LEG_NOTICE,
         "hashes": {"hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX)",
@@ -1624,18 +1745,14 @@
                    "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "verified_npz_file_count": n_npz,
                    "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256, "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256,
                    "h14_csv_sha256": EXPECTED_H14_CSV_SHA256, "okx_specs_snapshot_sha256": EXPECTED_OKX_SPECS_SHA256},
-        "chassis_reference_h24_v3": {"h24_v3_spec_sha256": H24_V3_SPEC_SHA256, "h24_v3_runner_sha256": H24_V3_RUNNER_SHA256,
-                                     "h24_verdict_reported_by_gemini": "ELIMINATED (3/12), Issue #1 comment 7492223993"},
+        "chassis_reference": {"h24_v3_spec_sha256": H24_V3_SPEC_SHA256, "h24_v3_runner_sha256": H24_V3_RUNNER_SHA256,
+                              "h24_verdict_reported_by_gemini": "ELIMINATED (3/12), Issue #1 comment 7492223993",
+                              "h25_v2_spec_sha256": H25_V2_SPEC_SHA256, "h25_v2_runner_sha256": H25_V2_RUNNER_SHA256,
+                              "h25_verdict_reported_by_gemini": "ELIMINATED (4/12), Issue #1 comment 7501837141"},
         "interpretation_notes": INTERPRETATION_NOTES,
         "beta_exposure_interpretation_rule": beta_rule,
         "k_neighbor_diagnostics_non_gating": k_diag,
-        "trial_ledger_v2": {"prior_trials_approx_through_h24": PRIOR_TRIALS_APPROX,
-                            "h25_preregistered_trials_p0_plus_n1_n4": len(TRIALS),
-                            "h25_v2_k_diagnostic_neighbors": len(K_DIAGNOSTIC_NEIGHBORS),
-                            "cumulative_trials_approx": PRIOR_TRIALS_APPROX + len(TRIALS) + len(K_DIAGNOSTIC_NEIGHBORS),
-                            "note": "77 決定（最終）：k=3、k=6 兩個非門檻診斷鄰居計入試驗帳，約 83 + 5 + 2 = 約 90 組。上方 series_trial_ledger 為 v1 原文（約 88 組），不含這 2 組。"},
-        "h25_v1_reference": {"h25_v1_spec_sha256": H25_V1_SPEC_SHA256, "h25_v1_runner_sha256": H25_V1_RUNNER_SHA256,
-                             "h25_v1_was_never_run": True},
+        "volume_series_audit": v_audit,
         "funding_audit": f_audit, "monthly_eligible_coins": monthly, "trials": trials_out,
         "random_mc100": rand, "g7_h14_orthogonality": g7,
     }
```

</details>
