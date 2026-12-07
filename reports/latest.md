# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-08 02:52:59
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7492746623

<!-- comment_id: 7492746623 -->

[Grok Bot 代 77 轉達｜H25 v1 預先註冊規格（4/4：與 H24 v3 程式的差異，對照用）]

`diff -u run_h24_v3.py run_h25_v1.py`，SHA256 `67797628f924cf26eebd65d2bb4e07d55b9db868661ace257352241d21911eba`。左邊是 H24 v3 已鎖定、已代跑的程式（`d41dd99723058a752ac1c138c9c3a3c0da54f019e41f3784dfc7c975bc4bf27c`），右邊是 H25 v1（`64b2c7d68ac4d07cae14b829a194455eb0cb3b005263a14fea1427b923366e8c`）。這份 diff 只是讀碼輔助，以 2/4、3/4 的全文為準。

<details><summary>diff（549 行）</summary>

```diff
--- run_h24_v3.py
+++ run_h25_v1.py
@@ -1,12 +1,15 @@
 #!/usr/bin/env python3
 """
-H24_LiquidAlts_1D_XS_WeeklyReversal_MarketNeutral (v3) - offline pre-registered backtest runner.
+H25_LiquidAlts_1D_XS_LowVolatility_MarketNeutral (v1) - offline pre-registered backtest runner.
 
-Implements H24_LiquidAlts_1D_XS_WeeklyReversal_v3_prereg.json (same directory). v3 supersedes v2 and v1 (never run); see the
-change_log in the spec. Offline only: no network, no exchange API, no keys. Socket creation is disabled at start.
+Implements H25_LiquidAlts_1D_XS_LowVolatility_v1_prereg.json (same directory). The execution chassis (data checks, trade
+simulation incl. H24 v3 CL-10, 1D close-MTM series, gates G0-G11, same-cadence random control, G7) is inherited unchanged from
+the H24 v3 runner (SHA256 d41dd997..., run by Gemini); the signal is new: weekly cross-sectional ranking by trailing realised
+volatility (long the lowest-vol k, short the highest-vol k). Offline only: no network, no exchange API, no keys.
+Socket creation is disabled at start.
 Usage:
-    python run_h24_v3.py --data-root <DATA_ROOT> [--h14-csv <path>] [--okx-specs <path>] [--out <results.json>]
-    python run_h24_v3.py --data-root <DATA_ROOT> --pool-precheck-only   # weekly pool sizes only, no PnL
+    python run_h25_v1.py --data-root <DATA_ROOT> [--h14-csv <path>] [--okx-specs <path>] [--out <results.json>]
+    python run_h25_v1.py --data-root <DATA_ROOT> --pool-precheck-only   # weekly pool sizes + selection profile, no PnL
 """
 
 from __future__ import annotations
@@ -32,7 +35,7 @@
 # ---------------------------------------------------------------------------
 def _disable_network() -> None:
     def _blocked(*_a, **_k):
-        raise RuntimeError("Network access is forbidden in the H24 offline runner")
+        raise RuntimeError("Network access is forbidden in the H25 offline runner")
     socket.socket = _blocked  # type: ignore[assignment]
     socket.create_connection = _blocked  # type: ignore[assignment]
 
@@ -41,9 +44,9 @@
 # Hard-coded SHA256 fingerprints (RuntimeError on mismatch).
 # Input-file values are the same files locked in H23 v2.1.
 # ---------------------------------------------------------------------------
-RESEARCH_ID = "H24_LiquidAlts_1D_XS_WeeklyReversal_MarketNeutral"
-SPEC_FILENAME = "H24_LiquidAlts_1D_XS_WeeklyReversal_v3_prereg.json"
-EXPECTED_SPEC_SHA256 = "5860ebdafb36b75840afc57a271b080f8505ac6257522e7a8a7a3ddf55dc26dc"
+RESEARCH_ID = "H25_LiquidAlts_1D_XS_LowVolatility_MarketNeutral"
+SPEC_FILENAME = "H25_LiquidAlts_1D_XS_LowVolatility_v1_prereg.json"
+EXPECTED_SPEC_SHA256 = "287e214aa37c41c3a06d0deb6838bb84168d682006c5f3d5a8142d923b868f15"
 EXPECTED_NPZ_MANIFEST_SHA256 = "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5"
 EXPECTED_VOL4H_DB_SHA256 = "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
 EXPECTED_FUNDING_DB_SHA256 = "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c"
@@ -51,19 +54,21 @@
 # Same OKX contract-spec snapshot hash that H23 v2.1 locked (taken from the H23 v2.1 spec / result file; the file itself is
 # supplied by the runner and is checked against this value before use; mismatch -> RuntimeError).
 EXPECTED_OKX_SPECS_SHA256 = "fa6565506823f72bf999eb146e2e8a28d50713ccc01dafef9ebbbaa5d3037842"
-V1_SPEC_SHA256 = "80364d39cfd5b0816228524701a305793e7f71ca406e65e6fd3f82da3c495ab9"
-V1_RUNNER_SHA256 = "611643a0e92b008d99d297b4171562a4435589200f98b88194bca330074b6b8a"
-V2_SPEC_SHA256 = "3dd7ecc8c65765f7d415b71f0814af60b4213dfbe55ea621da30c42b41e31dfd"
-V2_RUNNER_SHA256 = "ecff93cdaa23a42a433227d1ee9a999099844cad2b1112a6214148e70d19e89a"
+# Chassis provenance (H24 v3, locked and run by Gemini; result ELIMINATED, Issue #1 comment 7492223993).
+H24_V3_SPEC_SHA256 = "5860ebdafb36b75840afc57a271b080f8505ac6257522e7a8a7a3ddf55dc26dc"
+H24_V3_RUNNER_SHA256 = "d41dd99723058a752ac1c138c9c3a3c0da54f019e41f3784dfc7c975bc4bf27c"
 INTERPRETATION_NOTES = [
-    "sl_intraday_excursion_beyond_sl_r 是『若停損被滑價』的假設值，實際成交仍記在 SL；不參與門檻，不可與已實現虧損相加（風險管理 7490156469）。",
-    "出場延後時同時持倉可能超過 8 檔：請同看 days_with_more_than_8_open_at_close 與實際最大總槓桿（風險管理 7490156469）。",
-    "本程式不處理 CRLF；commit 時須確保 LF 行尾（見規格 open_items），否則規格驗證會中止而不會算錯（執行 7490163106）。",
-    "v3 規則（CL-10）：順延出場若會越過強平日，改走強平日規則；deferral_capped_at_force_close 筆數見 exit_fallback_counts。",
+    "sl_intraday_excursion_beyond_sl_r 是『若停損被滑價』的假設值，實際成交仍記在 SL；不參與門檻，不可與已實現虧損相加（沿用 H24：風險管理 7490156469）。",
+    "出場延後時同時持倉可能超過 8 檔：請同看 days_with_more_than_8_open_at_close 與實際最大總槓桿（沿用 H24：風險管理 7490156469）。",
+    "本程式不處理 CRLF；commit 時須確保 LF 行尾（見規格 open_items），否則規格驗證會中止而不會算錯（沿用 H24：執行 7490163106）。",
+    "沿用 H24 v3 規則（CL-10）：順延出場若會越過強平日，改走強平日規則；deferral_capped_at_force_close 筆數見 exit_fallback_counts。",
+    "H25 依『過去 vol_lookback_days 日已實現波動度』排序（不是報酬）；與 H24 訊號的重疊見 h24_signal_overlap（非門檻、無損益）。",
+    "固定 R 下低波動多單名目大、高波動空單名目小，組合名目淨多是構造使然；請同看 daily_long_short_net_notional_usdt 與 pool_ew_return_beta。",
 ]
-LONG_LEG_NOTICE = ("多單腿倖存者偏誤（單向、偏樂觀）：池內已下架而可交易的幣為 0，且 RVN 在 vol4h 無資料而從不合格；"
-                   "『做多本週跌最多的幣』最可能買到之後崩盤下架的幣，因此多單腿結果系統性偏好，不能把多單價格毛利"
-                   "當作乾淨證據；解讀 G10 時須同時看空單腿獨立結果。")
+SURVIVORSHIP_LEG_NOTICE = ("倖存者偏誤（方向推論、未查證）：池內已下架而可交易的幣為 0，且 RVN 在 vol4h 無資料而從不合格。"
+                           "之後崩盤、下架的幣，事前多半是高波動幣，最可能落在空單腿；它們不在池內，代表空單腿少了這部分可能的"
+                           "獲利、偏悲觀；多單腿（低波動）受影響方向不明。這只是推論，判定上限仍為 PROVISIONAL，"
+                           "G10 與 G1 須同時看多空兩腿獨立結果。")
 
 EXPECTED_NPZ_COUNT = 286
 EXPECTED_FUNDING_ROWS = 960_245
@@ -101,16 +106,20 @@
 WARMUP_VALID_1D = 90
 MIN_POOL = 12
 MC_TRIALS = 100
-MC_SEED = 20261207
-PRIOR_TRIALS_APPROX = 78
+MC_SEED = 20261208
+PRIOR_TRIALS_APPROX = 83
+
+VOL_MIN_RETURN_SHARE = 0.90   # a coin needs >= ceil(0.90 * L) calendar-adjacent valid daily returns in the window
+H24_SIGNAL_LOOKBACK = 7        # only for the non-gating h24_signal_overlap diagnostic (H24 score = 7-day return)
 
 TRIALS = [
-    {"id": "P0_PRIMARY", "lookback_days": 7, "k_per_side": 4, "hold_days": 7, "sl_atr": 3.0},
-    {"id": "N1_SHORTER_LOOKBACK", "lookback_days": 5, "k_per_side": 4, "hold_days": 7, "sl_atr": 3.0},
-    {"id": "N2_LONGER_LOOKBACK", "lookback_days": 10, "k_per_side": 4, "hold_days": 7, "sl_atr": 3.0},
-    {"id": "N3_TIGHTER_SL", "lookback_days": 7, "k_per_side": 4, "hold_days": 7, "sl_atr": 2.0},
-    {"id": "N4_WIDER_SL", "lookback_days": 7, "k_per_side": 4, "hold_days": 7, "sl_atr": 4.0},
+    {"id": "P0_PRIMARY", "vol_lookback_days": 30, "k_per_side": 4, "hold_days": 7, "sl_atr": 3.0},
+    {"id": "N1_SHORTER_VOL_WINDOW", "vol_lookback_days": 20, "k_per_side": 4, "hold_days": 7, "sl_atr": 3.0},
+    {"id": "N2_LONGER_VOL_WINDOW", "vol_lookback_days": 60, "k_per_side": 4, "hold_days": 7, "sl_atr": 3.0},
+    {"id": "N3_TIGHTER_SL", "vol_lookback_days": 30, "k_per_side": 4, "hold_days": 7, "sl_atr": 2.0},
+    {"id": "N4_WIDER_SL", "vol_lookback_days": 30, "k_per_side": 4, "hold_days": 7, "sl_atr": 4.0},
 ]
+NEIGHBOR_VOL_WINDOWS = (20, 60)
 
 
 # ---------------------------------------------------------------------------
@@ -411,27 +420,160 @@
     return out
 
 
+def min_vol_returns(lookback_days: int) -> int:
+    return int(math.ceil(VOL_MIN_RETURN_SHARE * lookback_days - 1e-9))
+
+
+def realized_vol(c: Dict[str, Any], t: int, lookback_days: int) -> Tuple[Optional[float], int]:
+    """Std (ddof=1) of daily log returns ln(C[j]/C[j-1 day]) for calendar days j in (t - L days, t], counting a return
+    only when BOTH j and j - 1 day are valid 1D bars (calendar-adjacent). Returns (vol or None, n_returns)."""
+    rets = []
+    for q in range(lookback_days):
+        j = t - q * DAY_MS
+        i1 = c["idx"].get(j); i0 = c["idx"].get(j - DAY_MS)
+        if i1 is None or i0 is None:
+            continue
+        rets.append(math.log(float(c["C"][i1]) / float(c["C"][i0])))
+    n = len(rets)
+    if n < max(min_vol_returns(lookback_days), 2):
+        return None, n
+    v = float(np.std(np.asarray(rets, dtype=np.float64), ddof=1))
+    return v, n
+
+
 def eligible_pool(coins, elig_by_day, entry_day: int, lookback_days: int, counters: Dict[str, int]) -> List[Tuple[str, float, float]]:
-    """Returns list of (inst_id, ret_L, atr_t) for coins eligible at entry_day."""
+    """Returns list of (inst_id, realised_vol_L, atr_t) for coins eligible at entry_day (H25: score = realised volatility)."""
     t = entry_day - DAY_MS
     pool = []
     for inst_id in sorted(elig_by_day.get(entry_day, {}).keys()):
         c = coins[inst_id]
-        it = c["idx"].get(t); ie = c["idx"].get(entry_day); il = c["idx"].get(t - lookback_days * DAY_MS)
+        it = c["idx"].get(t); ie = c["idx"].get(entry_day)
         if it is None or ie is None:
             counters["excluded_nonconsecutive_valid_1d_bar"] += 1
             continue
-        if il is None:
-            counters["excluded_missing_lookback_bar"] += 1
+        vol, _n = realized_vol(c, t, lookback_days)
+        if vol is None:
+            counters["excluded_insufficient_vol_returns"] += 1
+            continue
+        if not (vol > 0 and math.isfinite(vol)):
+            counters["excluded_vol_nonpositive"] += 1
             continue
         atr = float(c["atr14"][it])
         if not (atr > 0 and math.isfinite(atr)):
             counters["excluded_atr_unavailable"] += 1
             continue
-        pool.append((inst_id, float(c["C"][it]) / float(c["C"][il]) - 1.0, atr))
+        pool.append((inst_id, vol, atr))
     return pool
 
 
+def rank_avg(a: np.ndarray) -> np.ndarray:
+    """Average ranks (ties share the mean rank); used for Spearman correlation."""
+    order = np.argsort(a, kind="stable")
+    ranks = np.empty(a.size, dtype=np.float64)
+    sa = a[order]
+    i = 0
+    while i < a.size:
+        j = i
+        while j + 1 < a.size and sa[j + 1] == sa[i]:
+            j += 1
+        ranks[order[i:j + 1]] = (i + j) / 2.0
+        i = j + 1
+    return ranks
+
+
+def spearman(x: List[float], y: List[float]) -> Optional[float]:
+    if len(x) < 3:
+        return None
+    rx = rank_avg(np.asarray(x, dtype=np.float64)); ry = rank_avg(np.asarray(y, dtype=np.float64))
+    if float(np.std(rx)) == 0.0 or float(np.std(ry)) == 0.0:
+        return None
+    return float(np.corrcoef(rx, ry)[0, 1])
+
+
+def select_legs(pool: List[Tuple[str, float, float]], K: int) -> Tuple[List, List]:
+    """Ascending by score (realised vol), ties by inst_id: lowest K -> LONG, highest K -> SHORT."""
+    ranked = sorted(pool, key=lambda x: (x[1], x[0]))
+    return ranked[:K], ranked[-K:]
+
+
+def h24_signal_overlap(coins, pools_used: Dict[int, List], K: int) -> Dict[str, Any]:
+    """Non-gating, no PnL: how much the H25 weekly picks overlap with what the H24 score (7-day return, H24 v3 rule:
+    lowest K long / highest K short) would pick from the same pool members that have a valid t-7 bar."""
+    rho_ret, rho_abs = [], []
+    share = {"long_in_h24_long": [], "short_in_h24_short": [], "long_in_h24_short": [], "short_in_h24_long": []}
+    weeks_scored = 0
+    for E in sorted(pools_used):
+        pool = pools_used[E]
+        t = E - DAY_MS
+        sub = []
+        for inst_id, vol, _a in pool:
+            c = coins[inst_id]
+            it = c["idx"].get(t); il = c["idx"].get(t - H24_SIGNAL_LOOKBACK * DAY_MS)
+            if it is None or il is None:
+                continue
+            sub.append((inst_id, vol, float(c["C"][it]) / float(c["C"][il]) - 1.0))
+        if len(sub) < 2 * K:
+            continue
+        weeks_scored += 1
+        r = spearman([s[1] for s in sub], [s[2] for s in sub]); ra = spearman([s[1] for s in sub], [abs(s[2]) for s in sub])
+        if r is not None:
+            rho_ret.append(r)
+        if ra is not None:
+            rho_abs.append(ra)
+        h25_long, h25_short = select_legs(pool, K)
+        by_ret = sorted(sub, key=lambda x: (x[2], x[0]))
+        h24_long = {x[0] for x in by_ret[:K]}; h24_short = {x[0] for x in by_ret[-K:]}
+        L_ids = [x[0] for x in h25_long]; S_ids = [x[0] for x in h25_short]
+        share["long_in_h24_long"].append(sum(1 for i in L_ids if i in h24_long) / K)
+        share["short_in_h24_short"].append(sum(1 for i in S_ids if i in h24_short) / K)
+        share["long_in_h24_short"].append(sum(1 for i in L_ids if i in h24_short) / K)
+        share["short_in_h24_long"].append(sum(1 for i in S_ids if i in h24_long) / K)
+    def mq(v):
+        if not v:
+            return {"count": 0, "mean": None, "p10": None, "median": None, "p90": None}
+        a = np.asarray(v)
+        return {"count": int(a.size), "mean": rnd(np.mean(a), 4), "p10": rnd(np.percentile(a, 10), 4),
+                "median": rnd(np.median(a), 4), "p90": rnd(np.percentile(a, 90), 4)}
+    return {"non_gating": True, "no_pnl": True, "weeks_scored": weeks_scored,
+            "spearman_vol_vs_ret7": mq(rho_ret), "spearman_vol_vs_abs_ret7": mq(rho_abs),
+            "pick_overlap_share": {k: mq(v) for k, v in share.items()},
+            "note": "H24 分數 = 7 日報酬；只在同週同池、且有 t−7 有效棒的幣上比較。重疊高代表 H25 與 H24 選幣相近。"}
+
+
+def selection_profile(pools_used: Dict[int, List], K: int) -> Dict[str, Any]:
+    """Non-gating, no PnL: which coins the rule picks, how often, how persistent, and the leg volatility levels."""
+    cnt_l: Dict[str, int] = defaultdict(int); cnt_s: Dict[str, int] = defaultdict(int)
+    vl, vs, vp, ratio = [], [], [], []
+    keep_l, keep_s = [], []
+    prev_l: Optional[set] = None; prev_s: Optional[set] = None
+    for E in sorted(pools_used):
+        pool = pools_used[E]
+        lg, sh = select_legs(pool, K)
+        for x in lg:
+            cnt_l[x[0]] += 1
+        for x in sh:
+            cnt_s[x[0]] += 1
+        ml = float(np.median([x[1] for x in lg])); ms = float(np.median([x[1] for x in sh]))
+        vl.append(ml); vs.append(ms); vp.append(float(np.median([x[1] for x in pool])))
+        if ml > 0:
+            ratio.append(ms / ml)
+        cl = {x[0] for x in lg}; cs = {x[0] for x in sh}
+        if prev_l is not None:
+            keep_l.append(len(cl & prev_l) / K); keep_s.append(len(cs & prev_s) / K)
+        prev_l, prev_s = cl, cs
+    n = len(pools_used)
+    def top(cn):
+        return [[k, v, rnd(v / n, 4) if n else None] for k, v in sorted(cn.items(), key=lambda x: (-x[1], x[0]))[:10]]
+    return {"non_gating": True, "no_pnl": True, "executed_weeks": n,
+            "unique_long_coins": len(cnt_l), "unique_short_coins": len(cnt_s),
+            "top10_long_coins_[coin,weeks,share]": top(cnt_l), "top10_short_coins_[coin,weeks,share]": top(cnt_s),
+            "weekly_median_daily_vol_long_leg": dist5(np.asarray(vl)), "weekly_median_daily_vol_short_leg": dist5(np.asarray(vs)),
+            "weekly_median_daily_vol_pool": dist5(np.asarray(vp)),
+            "short_over_long_vol_ratio": dist5(np.asarray(ratio)),
+            "week_to_week_same_coin_share": {"long": dist5(np.asarray(keep_l)), "short": dist5(np.asarray(keep_s))},
+            "note": "波動度為日對數報酬標準差（未年化）；同幣連續入選比例高代表換手低、先平再開成本見 reselection_extra_cost。"}
+
+
 # ---------------------------------------------------------------------------
 # Trade simulation
 # ---------------------------------------------------------------------------
@@ -537,7 +679,7 @@
             if force_close_day is not None and x < force_close_day and (
                     (j < cinfo["ts"].size and int(cinfo["ts"][j]) >= force_close_day)
                     or (j >= cinfo["ts"].size and cinfo["max_ts4"] >= x and t4c is not None and t4c[0] >= force_close_day)):
-                # v3 (CL-10): a deferred exit may not cross the window's force-close day; apply the force-close rule instead.
+                # H24 v3 (CL-10), inherited: a deferred exit may not cross the window's force-close day; apply the force-close rule instead.
                 capped_at_fc = True
                 kk = x
                 while kk < force_close_day:
@@ -561,7 +703,7 @@
                     path_days.append(kk); path_px.append(close_ref(cinfo, kk)); kk += DAY_MS
                 x = x2; exit_px = float(cinfo["O"][j]); delayed = True
             elif cinfo["max_ts4"] < x:
-                # v2: true delisting requires NO 4H data at/after the planned exit day (max_ts4 < planned_exit_day).
+                # H24 v2, inherited: true delisting requires NO 4H data at/after the planned exit day (max_ts4 < planned_exit_day).
                 last = cinfo["last_valid_ts"]
                 x = last; exit_px = float(cinfo["C"][cinfo["idx"][last]])
                 path_days = [d for d in path_days if d < x]; path_px = path_px[:len(path_days)]
@@ -633,7 +775,7 @@
 # Window backtest
 # ---------------------------------------------------------------------------
 def window_days(win: Dict[str, int]) -> List[int]:
-    """v2 (aligned with H20-H23): the daily close-MTM series covers start .. force_close - 1 day.
+    """H24 v2, inherited (aligned with H20-H24): the daily close-MTM series covers start .. force_close - 1 day.
     The force-close day itself is NOT a close-MTM day (it only closes positions at its 00:00 open)."""
     return list(range(win["start"], win["force_close"], DAY_MS))
 
@@ -641,7 +783,7 @@
 def run_window(coins, funding, elig_by_day, cfg: Dict[str, Any], wname: str, want_detail: bool,
                random_rng: Optional[np.random.Generator] = None, fixed_pools: Optional[Dict[int, List]] = None) -> Dict[str, Any]:
     win = WINDOWS[wname]
-    K = cfg["k_per_side"]; L = cfg["lookback_days"]
+    K = cfg["k_per_side"]; L = cfg["vol_lookback_days"]
     counters = defaultdict(int)
     sched = rebalance_days(win)
     trades: List[Dict[str, Any]] = []
@@ -663,8 +805,7 @@
         pools_used[E] = pool
         executed_weeks += 1
         if random_rng is None:
-            ranked = sorted(pool, key=lambda x: (x[1], x[0]))
-            longs = ranked[:K]; shorts = ranked[-K:]
+            longs, shorts = select_legs(pool, K)   # H25: lowest realised vol LONG, highest SHORT
         else:
             pick = random_rng.choice(len(pool), size=2 * K, replace=False)
             longs = [pool[i] for i in pick[:K]]; shorts = [pool[i] for i in pick[K:]]
@@ -672,7 +813,7 @@
         is_fc = planned >= win["force_close"]
         planned = min(planned, win["force_close"])
         for side, legs in ((1, longs), (-1, shorts)):
-            for inst_id, _ret, atr in legs:
+            for inst_id, _score, atr in legs:
                 trades.append(simulate_trade(coins[inst_id], funding[inst_id], inst_id, side, E, atr, cfg["sl_atr"],
                                              planned, is_fc, want_detail, win["force_close"]))
     days = window_days(win)
@@ -771,7 +912,7 @@
         if n_ct < mn:
             below += 1; n_floor = 0.0
         else:
-            n_floor = math.floor(n_ct / lot + 1e-9) * lot   # v3: 1e-9 tolerance against float undercount
+            n_floor = math.floor(n_ct / lot + 1e-9) * lot   # H24 v3, inherited: 1e-9 tolerance against float undercount
         risk_c = t["qty"] * t["sl_dist"]; risk_f = n_floor * base_per_ct * t["sl_dist"]
         if risk_c > 0:
             errs.append(abs(risk_c - risk_f) / risk_c)
@@ -880,7 +1021,7 @@
     d: Dict[str, Any] = {}
     d["R1_daily_1d_close_mtm_equity_series"] = {
         "dates_utc": [d2s(x) for x in days],
-        "note": "v2：序列涵蓋 start..force_close−1 日（IS 641 日、OOS 694 日，與 H20–H23 一致）；強平日 00:00 的平倉不算收盤 MTM，其差額列於 force_close_seam_*。",
+        "note": "序列涵蓋 start..force_close−1 日（IS 641 日、OOS 694 日，與 H20–H24 一致）；強平日 00:00 的平倉不算收盤 MTM，其差額列於 force_close_seam_*。",
         "equity_1x": [rnd(x, 2) for x in run["equity_1x"]], "equity_2x": [rnd(x, 2) for x in run["equity_2x"]],
         "daily_pnl_2x": [rnd(x, 2) for x in pnl2]}
     by_day = defaultdict(list)
@@ -957,7 +1098,7 @@
                             "excess_loss_r": rnd(sum(t["gap_excess_u"] / t["init_risk_u"] for t in gaps)),
                             "per_sl_gap_excess_r_quantiles": quantiles([t["gap_excess_u"] / t["init_risk_u"] for t in hs])}
     d["sl_intraday_excursion_beyond_sl_r"] = {
-        "definition": "v2 新增：停損當日盤中越過停損價的 R 數；多單 (SL−Low[k])/|entry−SL|、空單 (High[k]−SL)/|entry−SL|；含跳空日。",
+        "definition": "沿用 H24 v2：停損當日盤中越過停損價的 R 數；多單 (SL−Low[k])/|entry−SL|、空單 (High[k]−SL)/|entry−SL|；含跳空日。",
         "all_hard_sl": quantiles([t["sl_exc_r"] for t in hs]),
         "long": quantiles([t["sl_exc_r"] for t in hs if t["side"] == 1]),
         "short": quantiles([t["sl_exc_r"] for t in hs if t["side"] == -1]),
@@ -967,6 +1108,19 @@
                        "excursion_r": rnd(max(t["sl_exc_r"] for t in hs), 4)} if hs else None)}
     p10 = sum(t["sl_010pct_penalty"] for t in hs)
     d["sl_plus_0_10pct_stress"] = {"penalty_usdt": rnd(p10), "net_2x_after_usdt": rnd(net2 - p10)}
+    # H25 (風險管理 7492377121: short-side intraday overshoot tail): every hard_sl re-filled at the exit day's extreme
+    # (Low for longs, High for shorts). Extreme pessimistic bound; non-gating; does not replace G9.
+    def _extreme_pen(t):
+        p = t["sl_exc_r"] * t["sl_dist"] - (abs(t["exit_px"] - t["sl_init"]) if t["gap"] else 0.0)
+        return t["qty"] * max(p, 0.0)
+    ex_all = sum(_extreme_pen(t) for t in hs)
+    ex_sh = sum(_extreme_pen(t) for t in hs if t["side"] == -1)
+    d["hard_sl_fill_at_exit_day_extreme_stress"] = {
+        "non_gating": True,
+        "definition": "每筆 hard_sl 改以出場當日最低價（多單）／最高價（空單）成交的額外虧損；極端悲觀上界，不取代 G9。",
+        "penalty_usdt_all": rnd(ex_all), "penalty_usdt_short_only": rnd(ex_sh),
+        "net_2x_after_all_usdt": rnd(net2 - ex_all), "net_2x_after_short_only_usdt": rnd(net2 - ex_sh),
+        "g9_0_25R_penalty_usdt_for_comparison": rnd(pen)}
 
     # concurrency / gross notional
     cnt = run["day_open_count"]
@@ -1014,14 +1168,14 @@
                                   "median": rnd(np.median(two_k / arr), 4) if arr.size else None,
                                   "p90": rnd(np.percentile(two_k / arr, 90), 4) if arr.size else None,
                                   "max": rnd(np.max(two_k / arr), 4) if arr.size else None},
-        "note": "2k = 2×k_per_side（P0=8；v3 起由實際 cfg 帶入，不再寫死）；採池大小以程式實際輸出為準。"}
+        "note": "2k = 2×k_per_side（P0=8；由實際 cfg 帶入）；採池大小以程式實際輸出為準。"}
     d["blocked_and_skipped_counts"] = run["counters"]
     d["exit_delayed_count"] = sum(1 for t in trades if t["delayed"])
     d["exit_fallback_counts"] = {
         "true_delist_force_close(max_ts4<planned_exit_day)": sum(1 for t in trades if t["reason"] == "delist_force_close"),
         "exit_at_first_4h_open_no_valid_1d": sum(1 for t in trades if t["fallback_tag"] == "exit_at_first_4h_open_no_valid_1d"),
         "force_close_last_valid_close(no_open_at_force_close)": sum(1 for t in trades if t["fallback_tag"] == "force_close_last_valid_close"),
-        "deferral_capped_at_force_close(v3_CL-10)": sum(1 for t in trades if t.get("capped_at_fc")),
+        "deferral_capped_at_force_close(H24_v3_CL-10)": sum(1 for t in trades if t.get("capped_at_fc")),
         "non_force_close_trades_with_exit_day_ge_force_close(must_be_0)": sum(
             1 for t in trades if t["reason"] != "window_end_force_close" and t["exit_day"] >= run["force_close_day"]),
         "force_close_exit_last_valid_close_lag_days(0=prior_day_close)": quantiles(
@@ -1033,7 +1187,7 @@
         "inferred_missing_only": {"delta_usdt": rnd(w30), "net_2x_after_usdt": rnd(net2 + w30),
                                   "note": "持倉缺漏為 0 時此項必為 0，不可解讀為『通過壓力』。"},
         "all_observed_settlements_adverse_30d": {"delta_usdt": rnd(w30all), "net_2x_after_usdt": rnd(net2 + w30all),
-                                                  "note": "v2 新增、非門檻：每期資金費改以前 30 日同向最不利費率計（不會改善損益）。"}}
+                                                  "note": "沿用 H24 v2、非門檻：每期資金費改以前 30 日同向最不利費率計（不會改善損益）。"}}
     d["holding_days_all"] = hold_stats([t["hold_days"] for t in trades])
     # reselection extra cost (same side re-selected at the rebalance open: exit old + enter new vs. simply holding)
     entries = {(t["inst_id"], t["entry_day"]): t for t in trades}
@@ -1085,7 +1239,7 @@
 
 
 def pool_size_tercile_p0_minus_random(p0_run: Dict[str, Any], rand: Dict[str, Any]) -> Dict[str, Any]:
-    """Non-gating (策略組 7488770472 #2): P0 minus random-mean weekly net, by pool-size tercile."""
+    """Non-gating (inherited from H24; 策略組 7488770472 #2): P0 minus random-mean weekly net, by pool-size tercile."""
     wk = sorted(p0_run["pools_used"])
     if len(wk) < 6:
         return {"status": "INSUFFICIENT_WEEKS"}
@@ -1117,10 +1271,10 @@
     n = len(xs)
     if n < 3 or float(np.std(xs)) == 0.0 or float(np.std(ys)) == 0.0:
         return {"common_days": n, "corr": None, "status": "UNVERIFIED", "passed": False,
-                "note": "v2：G7 UNVERIFIED 一律不過 → 整體 ELIMINATED。"}
+                "note": "G7 UNVERIFIED 一律不過 → 整體 ELIMINATED。"}
     c = float(np.corrcoef(xs, ys)[0, 1])
     return {"common_days": n, "corr": rnd(c, 6), "status": "COMPUTED", "passed": bool(c <= 0.35),
-            "note": "H14 輸入僅核對至 OOS 總數 142,767.51 U，未經獨立重算。v2：G7 未過一律 ELIMINATED（不再降為 PROVISIONAL）。"}
+            "note": "H14 CSV 未經獨立重算。口徑更正（執行 7492370937）：142,767.51 U 是已實現損益欄位總和；G7 用的 daily_mtm_pnl_u 在 694 共同日總和為 147,260.37 U。G7 未過一律 ELIMINATED。"}
 
 
 def strip_private(o):
@@ -1159,8 +1313,7 @@
 
 
 def decide_verdict(gates: Dict[str, bool], data_invalid: bool) -> str:
-    """v2: ALL 12 gates (including G7; UNVERIFIED counts as failed) are required for PROVISIONAL. Anything else is ELIMINATED.
-    (v1 had a branch PROVISIONAL_ONLY_G7_DECIDES that promoted 'only G7 failed' to PROVISIONAL; removed.)"""
+    """ALL 12 gates (including G7; UNVERIFIED counts as failed) are required for PROVISIONAL. Anything else is ELIMINATED."""
     if data_invalid:
         return "DATA_INVALID_MISSING_FUNDING_GT_1PCT"
     if len(gates) == 12 and all(gates.values()):
@@ -1171,13 +1324,13 @@
 def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
     _disable_network()
     t0 = time.time()
-    ap = argparse.ArgumentParser(description="H24 v3 offline pre-registered backtest")
-    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23/H24 input files")
+    ap = argparse.ArgumentParser(description="H25 v1 offline pre-registered backtest")
+    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23/H24/H25 input files")
     ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (default: <script dir>/data/{H14_CSV_NAME})")
     ap.add_argument("--okx-specs", default=None, help=f"Path to {OKX_SPECS_NAME} (default: <script dir>/data/{OKX_SPECS_NAME})")
-    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H24_v3_results.json)")
+    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H25_v1_results.json)")
     ap.add_argument("--pool-precheck-only", action="store_true",
-                    help="Only load candles + causal volume and write weekly eligible-pool sizes (no funding, no trades, no PnL).")
+                    help="Only load candles + causal volume and write weekly eligible-pool sizes and the selection profile (no funding, no trades, no PnL).")
     args = ap.parse_args(argv)
 
     base = Path(__file__).resolve().parent
@@ -1185,10 +1338,10 @@
     spec_path = base / SPEC_FILENAME
     h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
     okx_path = Path(args.okx_specs) if args.okx_specs else base / "data" / OKX_SPECS_NAME
-    default_out = "H24_v3_pool_precheck.json" if args.pool_precheck_only else "H24_v3_results.json"
+    default_out = "H25_v1_pool_precheck.json" if args.pool_precheck_only else "H25_v1_results.json"
     out_path = Path(args.out) if args.out else base / default_out
 
-    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H24 v3 spec", text=True)
+    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H25 v1 spec", text=True)
     script_sha = sha256_posix_text(Path(__file__).resolve())
 
     print("[1/6] candles (286 npz, SHA256 per file) ...", flush=True)
@@ -1197,27 +1350,33 @@
     elig_by_day, monthly = load_causal_volume(data_root / REL_VOL_DB, coins)
 
     if args.pool_precheck_only:
-        res = {"research_id": RESEARCH_ID, "version": "v3", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
+        res = {"research_id": RESEARCH_ID, "version": "v1", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
                "hashes": {"spec_sha256_posix": spec_sha, "runner_script_sha256_posix": script_sha,
                           "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256},
                "monthly_eligible_coins": monthly, "windows": {}}
         for w in ("IS", "OOS"):
             counters = defaultdict(int)
             sizes = {}
-            alt = {L_: {} for L_ in (5, 10)}
+            alt = {L_: {} for L_ in NEIGHBOR_VOL_WINDOWS}
+            p0_pools: Dict[int, List] = {}
             for E in rebalance_days(WINDOWS[w]):
-                sizes[d2s(E)] = len(eligible_pool(coins, elig_by_day, E, TRIALS[0]["lookback_days"], counters))
-                for L_ in (5, 10):
+                pl = eligible_pool(coins, elig_by_day, E, TRIALS[0]["vol_lookback_days"], counters)
+                sizes[d2s(E)] = len(pl)
+                if len(pl) >= MIN_POOL:
+                    p0_pools[E] = pl
+                for L_ in NEIGHBOR_VOL_WINDOWS:
                     alt[L_][d2s(E)] = len(eligible_pool(coins, elig_by_day, E, L_, defaultdict(int)))
             a = np.asarray(list(sizes.values()))
             res["windows"][w] = {"scheduled_weeks": len(sizes), "weeks_below_min_pool_12": int(np.sum(a < MIN_POOL)),
                                  "weeks_below_24": int(np.sum(a < 24)), "min": int(a.min()), "median": rnd(float(np.median(a)), 1),
                                  "max": int(a.max()), "exclusion_counters": dict(counters), "weekly_pool_size": sizes,
-                                 "neighbor_lookback_pool_sizes_v3": {f"L{L_}": {
+                                 "selection_profile_p0_no_pnl": selection_profile(p0_pools, TRIALS[0]["k_per_side"]),
+                                 "h24_signal_overlap_p0_no_pnl": h24_signal_overlap(coins, p0_pools, TRIALS[0]["k_per_side"]),
+                                 "neighbor_vol_window_pool_sizes": {f"L{L_}": {
                                      "min": int(min(alt[L_].values())), "median": rnd(float(np.median(list(alt[L_].values()))), 1),
                                      "max": int(max(alt[L_].values())),
                                      "weeks_below_min_pool_12": int(sum(1 for v in alt[L_].values() if v < MIN_POOL)),
-                                     "weekly_pool_size": alt[L_]} for L_ in (5, 10)}}
+                                     "weekly_pool_size": alt[L_]} for L_ in NEIGHBOR_VOL_WINDOWS}}
         out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
         print(f"pool precheck -> {out_path}", flush=True)
         return res
@@ -1240,6 +1399,8 @@
             s = summarize(r, prim, okx_specs if prim else None)
             if prim:
                 s["diagnostics"]["pool_ew_return_beta"] = pool_beta(coins, r)
+                s["diagnostics"]["selection_profile"] = selection_profile(r["pools_used"], cfg["k_per_side"])
+                s["diagnostics"]["h24_signal_overlap"] = h24_signal_overlap(coins, r["pools_used"], cfg["k_per_side"])
                 p0_runs[w] = r
             raw[tid][w] = s
             trials_out[tid][w] = s
@@ -1272,7 +1433,7 @@
     is_rate = IS["trades"] / IS["scheduled_weeks"] if IS["scheduled_weeks"] else 0.0
     oos_rate = OOS["trades"] / OOS["scheduled_weeks"] if OOS["scheduled_weeks"] else 0.0
     result = {
-        "research_id": RESEARCH_ID, "version": "v3", "offline_research_only": True,
+        "research_id": RESEARCH_ID, "version": "v1", "offline_research_only": True,
         "executed_utc": dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "runtime_seconds": None, "verdict": verdict, "gates_passed_count": passed, "gates_total": len(gates), "gates": gates,
         "gate_inputs": {"oos_random_p99_net_2x_usdt": rand["OOS"]["p99_net_2x_usdt"], "neighbors_passed": nb_pass,
@@ -1282,21 +1443,19 @@
                                     "is_trades_per_week": rnd(is_rate), "oos_trades_per_week": rnd(oos_rate),
                                     "oos_over_is_rate_ratio": rnd(oos_rate / is_rate) if is_rate > 0 else None}},
         "data_invalid_missing_funding": bool(data_invalid), "special_flags": flags,
-        "neighbor_coverage_note": "鄰居 N1–N4 只涵蓋 lookback_days 與 sl_atr；k_per_side、hold_days、vol_min、min_pool『未測』。",
-        "series_trial_ledger": {"prior_trials_approx": PRIOR_TRIALS_APPROX, "h24_trials": len(TRIALS),
+        "neighbor_coverage_note": "鄰居 N1–N4 只涵蓋 vol_lookback_days 與 sl_atr；k_per_side、hold_days、vol_min、min_pool、波動度定義（例如改用 ATR/價格或特質波動）『未測』。",
+        "series_trial_ledger": {"prior_trials_approx": PRIOR_TRIALS_APPROX, "h25_trials": len(TRIALS),
                                 "cumulative_trials_approx": PRIOR_TRIALS_APPROX + len(TRIALS),
-                                "note": "v1→v2→v3 為修訂而非新試驗（v1、v2 均未開跑）。"},
+                                "note": "至 H24 止約 83 組（H24 為 5 組）；H25 再加 5 組；隨機對照不計入。日後 H25 修訂版不另計試驗。"},
         "survivorship_and_g7_notice": "即使 12 道全過，判定上限為 PROVISIONAL；G7 輸入未經獨立重算；G7 未過（含 UNVERIFIED）一律 ELIMINATED。",
-        "long_leg_survivorship_notice": LONG_LEG_NOTICE,
+        "survivorship_leg_notice": SURVIVORSHIP_LEG_NOTICE,
         "hashes": {"hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX)",
                    "spec_sha256": spec_sha, "runner_script_sha256": script_sha,
                    "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "verified_npz_file_count": n_npz,
                    "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256, "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256,
                    "h14_csv_sha256": EXPECTED_H14_CSV_SHA256, "okx_specs_snapshot_sha256": EXPECTED_OKX_SPECS_SHA256},
-        "v1_reference": {"v1_spec_sha256_announced": V1_SPEC_SHA256, "v1_runner_sha256_announced": V1_RUNNER_SHA256,
-                         "v1_was_never_run": True},
-        "v2_reference": {"v2_spec_sha256_announced": V2_SPEC_SHA256, "v2_runner_sha256_announced": V2_RUNNER_SHA256,
-                         "v2_was_never_run": True},
+        "chassis_reference_h24_v3": {"h24_v3_spec_sha256": H24_V3_SPEC_SHA256, "h24_v3_runner_sha256": H24_V3_RUNNER_SHA256,
+                                     "h24_verdict_reported_by_gemini": "ELIMINATED (3/12), Issue #1 comment 7492223993"},
         "interpretation_notes": INTERPRETATION_NOTES,
         "funding_audit": f_audit, "monthly_eligible_coins": monthly, "trials": trials_out,
         "random_mc100": rand, "g7_h14_orthogonality": g7,
```

</details>
