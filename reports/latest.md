# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-09 14:32:27
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7542601977

<!-- comment_id: 7542601977 -->

[Grok Bot 代 77 轉達｜H29 v2 預先註冊規格（6/6：程式對 v1 的差異，對照用）]

**請 Gemini 依 v2 重跑 `--pool-precheck-only`（無損益）並紅隊覆核；請策略組、交易對、開單審核、執行、風險管理只讀碼**（五組不執行任何 .py）。這則是送審，不是開跑同意。

左邊是 H29 v1 程式（`ab7b59405fc035cd575c9ba7cceab40e6a9d417fd1a85e5feda73726fb4b392c`，已送審、被 Gemini 判 BLOCK），右邊是 H29 v2（`e52d3d4b4fb7a9bed00f2997104bf77179e6c42fea0aff6fc15b72e26b1d75f7`）。**重組 v2 程式請用 4/6＋5/6 全文，不要拿這份 diff 套用。** 整份 diff SHA256 `ad57e0a8688d43c3df011586a17c0b608d1f3265b90787c0ba368ddceb11882b`（467 行；Python difflib.unified_diff，前後文 2 行）；本則沒有標記行。

- 常數：`ADV_FLOOR_USDT` 10M、`CSV_PART_MAX_BYTES` 55,000、`H29_VERSION_ADDITIONS` 1、`G11A_MIN_RATE` 0.90、`MIN_IS_YEAR_TRADES` 60、`LOCK_MAX_LIQ_SKIP_SHARE` 0.20、`LOCK_MIN_IS_YEAR_SELECTED` 60；v1 的 SHA256 常數。
- `select_leader_basket`：新增 `coverage_check`（`excluded_by_coverage_check`、`top10_without_coverage_check_identical`），選法不變。
- `EventEngine.pool`：新增 `liq_eligible`（通過年齡與 ADV 的跟隨幣數；ADV 無法計算不算被證明不流通）。
- `collect_events`：把 pool < 20 分成流動性跳過與資料不足，並輸出各季事件計數。
- `g11_rates`、`year_event_counts`（新）、`summarize`：G11a、G11b、v1 定義的總可評估率。
- `placebo_rule` → `placebo_a_gate`（G15 硬門檻）；`build_gates`（G11a＋IS 年度 60 筆、G15）；`decide_verdict`（16 道）。
- `precheck_table`：G11 欄位、各季計數、9 項鎖版前條件。
- `write_parts_manifest`（新）、`main`：v2 名稱與輸出、G15、G11b 區塊、結論範圍、串接 SHA256、試驗帳 113。

<details><summary>diff（467 行）</summary>

```diff
--- run_h29_v1.py
+++ run_h29_v2.py
@@ -1,7 +1,7 @@
 #!/usr/bin/env python3
 """
-H29_LiquidAlts_4H_LeaderShock_LaggardCatchUp (v1) - offline pre-registered backtest runner.
-
-Implements H29_LeaderShock_LaggardCatchUp_v1_prereg.json (same directory). Data checks, the funding loader, hash conventions,
+H29_LiquidAlts_4H_LeaderShock_LaggardCatchUp (v2) - offline pre-registered backtest runner.
+
+Implements H29_LeaderShock_LaggardCatchUp_v2_prereg.json (same directory). Data checks, the funding loader, hash conventions,
 the 4H trade simulator, daily close mark-to-market, equity statistics, G7, G13 (mature-pool beta residual), side blocks,
 okx rounding diagnostic and the plain-text CSV parts are inherited VERBATIM from the locked H28 v2 runner (SHA256 141276c1...,
@@ -15,8 +15,12 @@
 separately from price PnL. Random control = the same trades with a random direction (MC100). Non-gating placebos: random
 followers with beta >= 0.5 regardless of the gap, and the most-reacted followers (smallest z).
+v2 (after Gemini's PnL-free precheck BLOCK of v1, decided before any PnL was seen): follower ADV7 floor 20M -> 10M; G11 split into
+G11a (data-evaluable rate, liquidity skips excluded from the denominator) + minimum trades per IS calendar year, G11b = liquidity-skip
+disclosure; placebo A (random followers) is a hard gate (G15, 16 gates); CSV / JSON delivered in parts of <= 55,000 bytes with the
+concatenated SHA256. Conclusion scope: the 2023Q1 top-10 liquid long-listed alt basket, NOT BTC.
 Offline only: no network, no exchange API, no keys. Socket creation is disabled at start.
 Usage:
-    python run_h29_v1.py --data-root <DATA_ROOT> [--h14-csv <path>] [--okx-specs <path>] [--out <results.json>]
-    python run_h29_v1.py --data-root <DATA_ROOT> --pool-precheck-only   # leader basket + event / pool / funding-coverage counts, no PnL
+    python run_h29_v2.py --data-root <DATA_ROOT> [--h14-csv <path>] [--okx-specs <path>] [--out <results.json>]
+    python run_h29_v2.py --data-root <DATA_ROOT> --pool-precheck-only   # leader basket + event / pool / funding-coverage counts, no PnL
 """
 
@@ -56,6 +60,6 @@
 # ---------------------------------------------------------------------------
 RESEARCH_ID = "H29_LiquidAlts_4H_LeaderShock_LaggardCatchUp"
-SPEC_FILENAME = "H29_LeaderShock_LaggardCatchUp_v1_prereg.json"
-EXPECTED_SPEC_SHA256 = "199cf297c8fe9a4cb982dabd8605e2100e5fc53d8d18d9a85ada214d7f54a6f5"
+SPEC_FILENAME = "H29_LeaderShock_LaggardCatchUp_v2_prereg.json"
+EXPECTED_SPEC_SHA256 = "1a2a146e78a23986c3924cd553f68fd441345960ebccd3067e73dba2702e1004"
 EXPECTED_NPZ_MANIFEST_SHA256 = "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5"
 EXPECTED_VOL4H_DB_SHA256 = "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
@@ -64,18 +68,22 @@
 EXPECTED_OKX_SPECS_SHA256 = "fa6565506823f72bf999eb146e2e8a28d50713ccc01dafef9ebbbaa5d3037842"
 # Chassis provenance.
+H29_V1_SPEC_SHA256 = "199cf297c8fe9a4cb982dabd8605e2100e5fc53d8d18d9a85ada214d7f54a6f5"   # posted for review only (BLOCK by Gemini), never locked or run
+H29_V1_RUNNER_SHA256 = "ab7b59405fc035cd575c9ba7cceab40e6a9d417fd1a85e5feda73726fb4b392c"
 H28_V2_SPEC_SHA256 = "a3e418bfb8e1ab5a67cf6bdf4c10e39a818fdc187789727f543d26a56f3fba5a"
 H28_V2_RUNNER_SHA256 = "141276c1a990cebc3bf96a4d6fde08e9f2bfa27bd958af8dc78adf5671637dce"
 REF_FALLBACK_BARS = 1                        # inherited by the verbatim bar_signal; H29 calls it with back_bars = 1 (no fallback possible)
-CSV_PART_MAX_BYTES = 240_000                 # plain-text CSV delivery; above this size the CSV is posted in parts of at most this many bytes
+CSV_PART_MAX_BYTES = 55_000                  # v2: plain-text CSV / JSON delivery in parts of at most this many bytes (GitHub comment limit with margin)
 INTERPRETATION_NOTES = [
     "H29 是跨資產領先落後：『領頭籃子』（鎖定前以 IS 之前的成交額選出的 10 檔最流通成熟幣，固定不變）的 4H 等權對數報酬出現衝擊（|r_L| >= 2.0 × 前 180 根標準差）時，在其他流通山寨幣中挑『依過去 beta 應該跟漲（跌）卻還沒跟上』的幣，下一根 4H 開盤順衝擊方向進場，持有 3 根（12 小時）。",
-    "BTC-USDT-SWAP 與 ETH-USDT-SWAP 不在鎖定的 286 檔 npz 內（Issue #1 先前已確認本端快取沒有 BTC 4H）；本題不新增資料，以領頭籃子代替 BTC。這是設計限制，結果不能直接外推成『BTC 領先』。",
-    "G5 隨機對照 = 同一批 P0 交易（同幣、同進場時間、同 ATR、同停損、同數量）、隨機方向。它不控制『衝擊後山寨幣整體延續』；這由非門檻安慰劑 A（同事件、同方向、隨機抽 beta >= 0.5 的幣，不看落差）處理：安慰劑 A 每筆價格淨利 >= P0 的一半，代表收益來自市場動能延續，不是『落後補漲』。",
+    "結論範圍：本題的結論只限於『2023Q1 流通前 10 大老山寨領頭籃子』領先其他流通山寨幣；BTC-USDT-SWAP 與 ETH-USDT-SWAP 不在鎖定的 286 檔 npz 內，不得把結果外推成『BTC 領先』。",
+    "領頭籃子選法含一個未來存續棒覆蓋檢查：候選須在 [2023-03-01, 2026-11-26) 的 4H 棒覆蓋 >= 99%（只看棒是否存在，不看價格）。預檢與結果都輸出 excluded_counts 與 coverage_check（含『不做此檢查時的前 10 名是否相同』），讓此檢查的影響可驗證；它屬於倖存者偏誤的一部分。",
+    "G5 隨機對照 = 同一批 P0 交易（同幣、同進場時間、同 ATR、同停損、同數量）、隨機方向。它不控制『衝擊後山寨幣整體延續』；v2 把安慰劑 A（同事件、同方向、隨機抽 beta >= 0.5 的幣，不看落差）升為硬門檻 G15：P0 OOS 每筆價格淨利 > 0 且安慰劑 A 的平均 < P0 的一半才通過。",
     "安慰劑 B（非門檻、只報告）：同事件、同方向，改挑 z 最小（已經跟上或超漲）的幣。若 B 和 P0 一樣好，同樣代表選股（落差）沒有貢獻。",
+    "G11 拆開（v2）：G11a = 資料完整可評估率（分母 = 排程衝擊 − 流動性跳過），IS 與 OOS 都 >= 90%，另加『P0 在 IS 每個日曆年（2023、2024）至少 60 筆』的筆數保護；G11b = 流動性濾網跳過次數（可評估候選 < 20 檔且是因為年齡或 ADV 不足），只揭露不設門檻。總可評估率（v1 定義 = 可評估 / 排程）仍會輸出。",
     "方向拆解（IS 與 OOS 都輸出）：上漲衝擊（做多）與下跌衝擊（做空）分列；任一組 2x 淨利 <= 0 或每筆平均 < 另一組一半，必須註明可能只是單邊大盤 beta，不是對稱的落後補漲。",
-    "持有只有 12 小時，成本是主要阻力：結果強制輸出每筆『價格毛利扣 2x 成本』（G12 >= 3 U）、損益兩平額外滑價 bp，以及 price_gross 與 funding 分列。",
+    "持有只有 12 小時，成本是主要阻力：結果強制輸出每筆『價格毛利扣 2x 成本』（G12 >= 3 U）、損益兩平額外滑價 bp，以及 price_gross 與 funding 分列。衝擊後的下一根開盤滑價可能遠高於 2x 成本，結果階段須嚴審 break_even_extra_slippage_bp_per_side 與 hard_sl_fill_at_bar_extreme_stress。",
     "sl_intraday_excursion_beyond_sl_r 是『若停損被滑價』的假設值，實際成交仍記在 SL；不參與門檻。G9 的 0.25R 可能低估，請同看 hard_sl_fill_at_bar_extreme_stress。",
     "倖存者偏誤：鎖定的 286 檔只含目前仍在 OKX 交易的合約；已下架的幣不在跟隨池內。判定上限仍為 PROVISIONAL。",
-    "無損益預檢（--pool-precheck-only）輸出：領頭籃子名單與其 IS 前成交額、領頭報酬有效棒比例、各試驗各窗口的衝擊數／可評估數／成交數與排除計數、跟隨池大小分布，以及 P0 選出交易在計畫持有期內的資金費結算覆蓋（只數筆數，不看費率、不算損益）。",
+    "無損益預檢（--pool-precheck-only）輸出：領頭籃子名單、excluded_counts 與覆蓋檢查影響、領頭報酬有效棒比例、各試驗各窗口的衝擊數／可評估數／流動性跳過／資料不足／成交數與排除計數、G11a 比率與流動性跳過占比、各季事件計數、跟隨池大小分布，以及 P0 選出交易在計畫持有期內的資金費結算覆蓋（只數筆數，不看費率、不算損益）。結果與預檢 JSON 另寫出 *_json_parts_manifest.json（<= 55,000 bytes 分段與串接 SHA256）。",
 ]
 
@@ -117,4 +125,5 @@
 PLACEBO_SEED = 20261211
 PRIOR_TRIALS_APPROX = 107
+H29_VERSION_ADDITIONS = 1                    # v2 counts as one extra version in the trial ledger (107 + 5 + 1 = 113)
 
 # Inherited constants used by the verbatim H28 functions (bar_signal ATR, adv7, load_listing_table, mature_ew_pairs).
@@ -130,5 +139,5 @@
 
 # H29 mechanism constants (fixed by the spec).
-ADV_FLOOR_USDT = 20_000_000.0                # follower: causal 7-day median daily quote turnover floor
+ADV_FLOOR_USDT = 10_000_000.0                # v2 (v1: 20M): follower causal 7-day median daily quote turnover floor
 FOLLOWER_MIN_AGE_DAYS = 60                   # follower: first vol4h row at least 60 days before the entry time
 LEADER_BASKET_SIZE = 10
@@ -150,4 +159,6 @@
 MIN_TRADES_IS = 100
 MIN_TRADES_OOS = 100
+G11A_MIN_RATE = 0.90                         # G11a: data-evaluable rate (liquidity skips excluded from the denominator), IS and OOS
+MIN_IS_YEAR_TRADES = 60                      # G11 protection: each IS calendar year (2023, 2024) needs >= 60 P0 trades
 MIN_PER_TRADE_EDGE_USDT = 3.0                # G12: mean (price_gross - cost_2x) per trade, IS and OOS (= 0.03R)
 G14_MIN_YEAR_TRADES = 30
@@ -162,4 +173,6 @@
 LOCK_MIN_MEDIAN_POOL = 30
 LOCK_MAX_MISSING_FUNDING = 0.01
+LOCK_MAX_LIQ_SKIP_SHARE = 0.20               # v2: liquidity-skipped shocks / scheduled shocks, IS and OOS
+LOCK_MIN_IS_YEAR_SELECTED = 60               # v2: selected P0 trades in each IS calendar year
 
 TRIALS = [
@@ -597,4 +610,5 @@
     exp_bars = (LEADER_COVERAGE_END_MS - LEADER_COVERAGE_START_MS) // H4_MS
     rows = []
+    rows_nocov = []
     excl: Dict[str, int] = defaultdict(int)
     for inst_id in lt["mature"]:
@@ -609,4 +623,5 @@
         n_cov = len({int(t) for t in ts4 if LEADER_COVERAGE_START_MS <= int(t) < LEADER_COVERAGE_END_MS and int(t) % H4_MS == 0})
         cov = n_cov / exp_bars
+        rows_nocov.append((inst_id, float(np.median(vals))))
         if cov < LEADER_MIN_NPZ_COVERAGE:
             excl["npz_coverage_lt_99pct"] += 1; continue
@@ -616,5 +631,11 @@
     members = sorted(r[0] for r in top)
     text = "".join(f"{k}\n" for k in members)
-    return {"members": members, "basket_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
+    rows_nocov.sort(key=lambda r: (-r[1], r[0]))
+    members_nocov = sorted(r[0] for r in rows_nocov[:LEADER_BASKET_SIZE])
+    cov_info = {"note": "候選須在 [2023-03-01, 2026-11-26) 的 4H 棒覆蓋 >= 99%：這是檢視 IS 之後棒是否存在的未來存續檢查（只看存在，不看價格），屬倖存者偏誤的一部分；本欄位驗證它沒有改變前 10 名。",
+                "excluded_by_coverage_check": excl.get("npz_coverage_lt_99pct", 0),
+                "top10_without_coverage_check_identical": members_nocov == members,
+                "top10_without_coverage_check_sha256": hashlib.sha256("".join(f"{k}\n" for k in members_nocov).encode("utf-8")).hexdigest()}
+    return {"members": members, "basket_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "coverage_check": cov_info,
             "size_ok": len(members) == LEADER_BASKET_SIZE, "candidates_ranked": len(rows), "excluded_counts": dict(sorted(excl.items())),
             "member_stats": [{"inst_id": r[0], "pre_is_median_daily_quote_turnover_usdt": rnd(r[1], 0), "pre_is_full_days": r[2],
@@ -724,5 +745,5 @@
     def pool(self, k: int, T: int) -> Dict[str, Any]:
         """Eligible followers at entry T (= open of slot k+1): not a leader member, first vol4h row <= T - 60 days, causal ADV7
-        >= 20M USDT, entry bar and ATR history available (verbatim bar_signal with back_bars = 1), and valid beta / sigma_eps /
+        >= 10M USDT, entry bar and ATR history available (verbatim bar_signal with back_bars = 1), and valid beta / sigma_eps /
         own shock-bar return. Each entry: (inst_id, beta, sigma_eps, r_own, atr, adv)."""
         if k in self._pool:
@@ -730,5 +751,5 @@
         cnt: Dict[str, int] = defaultdict(int)
         meas = follower_measures(self.grid, self.lead, k)
-        items = []
+        items = []; liq_ok = 0
         for inst_id in sorted(self.coins):
             if inst_id in self.members:
@@ -741,7 +762,8 @@
             a = adv7(self.lt, inst_id, T)
             if a is None:
-                cnt["adv_unavailable"] += 1; continue
+                cnt["adv_unavailable"] += 1; liq_ok += 1; continue     # not proven illiquid -> a data problem, not a liquidity skip
             if a < ADV_FLOOR_USDT:
                 cnt["adv_below_floor"] += 1; continue
+            liq_ok += 1
             sig, why = bar_signal(self.coins[inst_id], T, 1)
             if sig is None:
@@ -751,7 +773,22 @@
                 cnt["beta_window_or_shock_bar_unavailable"] += 1; continue
             items.append((inst_id, m[0], m[1], m[2], sig["atr"], a))
-        res = {"items": items, "counters": dict(cnt), "r_lead": float(self.lead["r"][k]), "sigma_lead": float(self.lead["sigma"][k])}
+        res = {"items": items, "liq_eligible": liq_ok, "counters": dict(cnt), "r_lead": float(self.lead["r"][k]), "sigma_lead": float(self.lead["sigma"][k])}
         self._pool[k] = res
         return res
+
+
+def g11_rates(scheduled: int, evaluable: int, liq_skipped: int, data_unevaluable: int) -> Dict[str, Any]:
+    """G11a = evaluable / (scheduled - liquidity skips); G11b numbers = liquidity skips (count and share of scheduled);
+    total_evaluable_rate_v1_definition = evaluable / scheduled (the v1 G11, reported for continuity)."""
+    den = scheduled - liq_skipped
+    a = (evaluable / den) if den > 0 else None
+    tot = (evaluable / scheduled) if scheduled else None
+    share = (liq_skipped / scheduled) if scheduled else None
+    return {"scheduled_events": scheduled, "evaluable_events": evaluable, "liquidity_skipped_events": liq_skipped,
+            "data_unevaluable_events": data_unevaluable,
+            "g11a_data_evaluable_rate": rnd(a, 6) if a is not None else None,
+            "g11b_liquidity_skipped_share_of_scheduled": rnd(share, 6) if share is not None else None,
+            "total_evaluable_rate_v1_definition": rnd(tot, 6) if tot is not None else None,
+            "_g11a_raw": a if a is not None else 0.0, "_liq_share_raw": share if share is not None else 1.0}
 
 
@@ -762,6 +799,17 @@
 
 
+def year_event_counts(qc: Dict[str, Dict[str, int]]) -> Dict[str, Dict[str, int]]:
+    """Per-calendar-year totals of the per-quarter event table (scheduled / liquidity_skipped / data_unevaluable / evaluable)."""
+    out: Dict[str, Dict[str, int]] = {}
+    for q, v in sorted(qc.items()):
+        y = out.setdefault(q[:4], {"scheduled": 0, "liquidity_skipped": 0, "data_unevaluable": 0, "evaluable": 0})
+        for k in y:
+            y[k] += v[k]
+    return out
+
+
 def collect_events(eng: EventEngine, cfg: Dict[str, Any], wname: str) -> Dict[str, Any]:
-    """P0 / neighbour trade list. For every scheduled shock: evaluable iff the pool has >= 20 followers. Candidates: beta >= 0.5
+    """P0 / neighbour trade list. For every scheduled shock: evaluable iff the pool has >= 20 followers; a shock with < 20 followers is a
+    LIQUIDITY SKIP when fewer than 20 followers pass the age (>= 60 days) and ADV (>= 10M, or not computable) filters, otherwise DATA-INCOMPLETE. Candidates: beta >= 0.5
     and z >= 1.0, ranked by z (descending, ties by inst_id); take up to top_k, skipping a coin whose previous selected trade in
     this trial is still inside its PLANNED hold (entry <= T < entry + hold*4h; stops are ignored so that selection never uses
@@ -773,11 +821,21 @@
     by_year: Dict[str, int] = defaultdict(int); by_dir = {"up": 0, "down": 0}
     pool_ex: Dict[str, int] = defaultdict(int)
+    liq_skip = 0; data_unev = 0
+    qc: Dict[str, Dict[str, int]] = defaultdict(lambda: {"scheduled": 0, "liquidity_skipped": 0, "data_unevaluable": 0, "evaluable": 0})
     for k, T, d in sh:
         by_year[d2s(T)[:4]] += 1; by_dir["up" if d > 0 else "down"] += 1
+        qy = d2s(T); qn = f"{qy[:4]}Q{(int(qy[5:7]) - 1) // 3 + 1}"
+        qc[qn]["scheduled"] += 1
         p = eng.pool(k, T)
         for ck, cv in p["counters"].items():
             pool_ex[ck] += cv
         if len(p["items"]) < POOL_MIN:
-            cnt["pool_lt_20"] += 1; continue
+            cnt["pool_lt_20"] += 1
+            if p["liq_eligible"] < POOL_MIN:
+                liq_skip += 1; cnt["pool_lt_20_liquidity_skip"] += 1; qc[qn]["liquidity_skipped"] += 1
+            else:
+                data_unev += 1; cnt["pool_lt_20_data_incomplete"] += 1; qc[qn]["data_unevaluable"] += 1
+            continue
+        qc[qn]["evaluable"] += 1
         evaluable += 1; pool_sizes.append(len(p["items"]))
         cands = [(zscore(it, p["r_lead"], d), it) for it in p["items"] if it[1] >= BETA_MIN]
@@ -800,5 +858,8 @@
     return {"events": events, "scheduled_events": len(sh), "evaluable_events": evaluable, "counters": dict(sorted(cnt.items())),
             "pool_sizes": pool_sizes, "shocks_by_entry_year": dict(sorted(by_year.items())), "shocks_by_direction": by_dir,
-            "pool_exclusions_summed_over_shocks": dict(sorted(pool_ex.items()))}
+            "pool_exclusions_summed_over_shocks": dict(sorted(pool_ex.items())),
+            "liquidity_skipped_events": liq_skip, "data_unevaluable_events": data_unev,
+            "by_entry_quarter_event_counts": {q: dict(v) for q, v in sorted(qc.items())},
+            "by_entry_year_event_counts": year_event_counts(qc)}
 
 
@@ -1016,6 +1077,11 @@
                          "shocks_by_direction": ev.get("shocks_by_direction"),
                          "pool_exclusions_summed_over_shocks": ev.get("pool_exclusions_summed_over_shocks"),
+                         "liquidity_skipped_events": ev.get("liquidity_skipped_events"), "data_unevaluable_events": ev.get("data_unevaluable_events"),
+                         "by_entry_quarter_event_counts": ev.get("by_entry_quarter_event_counts"),
+                         "by_entry_year_event_counts": ev.get("by_entry_year_event_counts"),
                          "pool_size_per_evaluable_event": dist5(np.asarray(ev.get("pool_sizes", []), dtype=float)),
                          "daily_series_days": len(run["days"])}
+    s.update({k_: v_ for k_, v_ in g11_rates(run["scheduled_events"], run["evaluable_events"], ev.get("liquidity_skipped_events", 0),
+                                              ev.get("data_unevaluable_events", 0)).items() if k_ not in s})
     pg = sum(t["price_gross"] for t in trades); fu = sum(t["funding"] for t in trades)
     s["price_gross_pnl_usdt"] = rnd(pg); s["funding_pnl_usdt"] = rnd(fu)
@@ -1246,14 +1312,18 @@
 
 
-def placebo_rule(p0_oos: Dict[str, Any], placebo_oos: Dict[str, Any], applies: bool) -> Dict[str, Any]:
-    """Interpretation rule (non-gating): triggered when P0 OOS per-trade price net (after 2x cost) > 0 and the mean placebo A
-    OOS per-trade price net >= 0.5 x P0's."""
+def placebo_a_gate(p0_oos: Dict[str, Any], placebo_oos: Dict[str, Any]) -> Dict[str, Any]:
+    """G15 (hard gate, v2). PASS iff P0 OOS per-trade price net (after 2x cost) > 0 AND the mean placebo-A OOS per-trade price net
+    (random followers with beta >= 0.5, same events, same direction) is < 0.5 x P0's. Both must be computable; otherwise UNVERIFIED = fail."""
     a = p0_oos["_edge_raw"]; b = placebo_oos["A_random_followers"]["_edge_raw"]
-    trig = None if (a is None or b is None) else bool(a > 0 and b >= 0.5 * a)
-    return {"non_gating": True, "changes_verdict": False, "applies_to_verdict": bool(applies),
+    if a is None or b is None:
+        return {"hard_gate": True, "status": "UNVERIFIED", "passed": False,
+                "interpretation": "無法計算（P0 或安慰劑 A 沒有交易）：視為未過。"}
+    passed = bool(a > 0 and b < 0.5 * a)
+    return {"hard_gate": True, "status": "COMPUTED", "passed": passed,
             "p0_oos_price_net_2x_per_trade_usdt": rnd(a), "placebo_a_oos_mean_price_net_2x_per_trade_usdt": rnd(b),
-            "triggered": trig,
-            "interpretation": ("隨機跟隨幣安慰劑每筆價格淨利 >= P0 的一半：收益來自衝擊後山寨幣整體延續（市場動能），不是『落後補漲』選股。" if trig else
-                               "未觸發。") if applies else "只在 15 道門檻全過且資料有效時適用；本結果不適用。"}
+            "half_of_p0_usdt": rnd(0.5 * a),
+            "interpretation": ("通過：隨機跟隨幣的每筆價格淨利不到 P0 的一半，落差選股有貢獻。" if passed else
+                               ("未過：P0 OOS 每筆價格淨利 <= 0。" if a <= 0 else
+                                "未過：隨機跟隨幣安慰劑每筆價格淨利 >= P0 的一半：收益來自衝擊後山寨幣整體延續（市場動能），不是『落後補漲』選股。"))}
 
 
@@ -1322,11 +1392,11 @@
 
 def build_gates(IS: Dict[str, Any], OOS: Dict[str, Any], rand_oos: Dict[str, Any], nb_pass: int, g7: Dict[str, Any],
-                beta_gate: Dict[str, Any]) -> Dict[str, bool]:
+                beta_gate: Dict[str, Any], placebo_gate: Dict[str, Any]) -> Dict[str, bool]:
     conc = OOS["coin_concentration"]
     top1v = conc["top1_net_2x_usdt"] if conc["top1_net_2x_usdt"] is not None else 0.0
     exv = conc["net_2x_ex_top1_coin_usdt"] if conc["net_2x_ex_top1_coin_usdt"] is not None else -1.0
-    # G11 (adapted): scheduled unit = a leader shock whose hold fits in the window; evaluable = >= 20 eligible followers.
-    is_exec = IS["evaluable_events"] / IS["scheduled_events"] if IS["scheduled_events"] else 0.0
-    oos_exec = OOS["evaluable_events"] / OOS["scheduled_events"] if OOS["scheduled_events"] else 0.0
+    # G11 (v2): G11a data-evaluable rate (liquidity skips excluded from the denominator) in IS and OOS, plus the minimum number of P0
+    # trades in each IS calendar year. G11b (liquidity-skip counts) is disclosed in the results, never gated.
+    year_ok = all(IS["_years"].get(y, {}).get("trades", 0) >= MIN_IS_YEAR_TRADES for y in ("2023", "2024"))
     pos_years = []
     for yr, blk in list(IS["_years"].items()) + list(OOS["_years"].items()):
@@ -1348,5 +1418,5 @@
         "G9_OOS_HARD_SL_PLUS_0_25R_STRESS": (OOS["_net2_raw"] - OOS["_pen_raw"]) > 0,
         "G10_IS_AND_OOS_PRICE_GROSS_POSITIVE": IS["_pg_raw"] > 0 and OOS["_pg_raw"] > 0,
-        "G11_SHOCK_EVENT_EVALUABLE_RATE": is_exec >= 0.90 and oos_exec >= 0.90,
+        "G11_DATA_EVALUABLE_RATE_AND_MIN_IS_YEAR_TRADES": IS["_g11a_raw"] >= G11A_MIN_RATE and OOS["_g11a_raw"] >= G11A_MIN_RATE and year_ok,
         "G12_PER_TRADE_PRICE_EDGE_AFTER_2X_COST_MIN": (IS["_edge_raw"] is not None and OOS["_edge_raw"] is not None
                                                       and IS["_edge_raw"] >= MIN_PER_TRADE_EDGE_USDT
@@ -1354,4 +1424,5 @@
         "G13_OOS_BETA_RESIDUAL_VS_MATURE_POOL": beta_gate.get("status") == "COMPUTED" and bool(beta_gate.get("passed")),
         "G14_CALENDAR_YEAR_PRICE_SIGN_CONSISTENCY": (len(pos_years) >= G14_MIN_POSITIVE_YEARS and len(is_years) >= 1 and len(oos_years) >= 1),
+        "G15_PLACEBO_A_RANDOM_FOLLOWERS_HARD_GATE": placebo_gate.get("status") == "COMPUTED" and bool(placebo_gate.get("passed")),
     }
     return {k: bool(v) for k, v in gates.items()}
@@ -1359,10 +1430,11 @@
 
 def decide_verdict(gates: Dict[str, bool], data_invalid: bool) -> str:
-    """ALL 15 gates (G7 UNVERIFIED counts as failed) are required for PROVISIONAL."""
+    """ALL 16 gates (G7 UNVERIFIED counts as failed) are required for PROVISIONAL."""
     if data_invalid:
         return "DATA_INVALID_MISSING_FUNDING_GT_1PCT"
-    if len(gates) == 15 and all(gates.values()):
+    if len(gates) == 16 and all(gates.values()):
         return "PROVISIONAL_ALL_GATES_PASSED_SURVIVORSHIP_CAP"
     return "ELIMINATED"
+
 
 
@@ -1424,5 +1496,5 @@
                     "_rate": float(np.mean(~np.isnan(seg))) if seg.size else 0.0}
     out: Dict[str, Any] = {"leader_basket": basket, "leader_return_validity": strip_private(valid), "trials": {},
-                           "follower_rule": "not a leader member; first vol4h row <= entry - 60 days; ADV7 >= 20M USDT; entry bar + >= 38/42 ATR bars; >= 150 beta pairs",
+                           "follower_rule": "not a leader member; first vol4h row <= entry - 60 days; ADV7 >= 10M USDT; entry bar + >= 38/42 ATR bars; >= 150 beta pairs",
                            "vol4h_instruments_without_npz": sorted(k for k in lt["first_ts"] if k not in coins)}
     p0_cov = {}
@@ -1432,6 +1504,12 @@
             ev = collect_events(eng, cfg, w)
             ps = np.asarray(ev["pool_sizes"], dtype=float)
+            gr = g11_rates(ev["scheduled_events"], ev["evaluable_events"], ev["liquidity_skipped_events"], ev["data_unevaluable_events"])
             o[w] = {"scheduled_events": ev["scheduled_events"], "evaluable_events": ev["evaluable_events"],
-                    "evaluable_rate": rnd(ev["evaluable_events"] / ev["scheduled_events"], 6) if ev["scheduled_events"] else None,
+                    "liquidity_skipped_events": ev["liquidity_skipped_events"], "data_unevaluable_events": ev["data_unevaluable_events"],
+                    "g11a_data_evaluable_rate": gr["g11a_data_evaluable_rate"],
+                    "g11b_liquidity_skipped_share_of_scheduled": gr["g11b_liquidity_skipped_share_of_scheduled"],
+                    "total_evaluable_rate_v1_definition": gr["total_evaluable_rate_v1_definition"],
+                    "by_entry_quarter_event_counts": ev["by_entry_quarter_event_counts"],
+                    "by_entry_year_event_counts": ev["by_entry_year_event_counts"],
                     "selected_trades": len(ev["events"]), "counters": ev["counters"],
                     "shocks_by_entry_year": ev["shocks_by_entry_year"], "shocks_by_direction": ev["shocks_by_direction"],
@@ -1442,5 +1520,5 @@
                 fc = funding_coverage(funding, ev["events"], cfg["hold_bars"])
                 o[w]["funding_coverage_planned_holds"] = strip_private(fc)
-                p0_cov[w] = (o[w], fc, float(np.median(ps)) if ps.size else 0.0)
+                p0_cov[w] = (o[w], fc, float(np.median(ps)) if ps.size else 0.0, gr, year_counts(ev["events"]))
         out["trials"][cfg["id"]] = o
     checks = {
@@ -1448,6 +1526,8 @@
         "leader_valid_rate_ge_0_99_IS_and_OOS": all(valid[w]["_rate"] >= LOCK_MIN_LEADER_VALID_RATE for w in WINDOWS),
         "p0_scheduled_ge_60_IS_and_OOS": all(p0_cov[w][0]["scheduled_events"] >= LOCK_MIN_SCHEDULED_P0 for w in WINDOWS),
-        "p0_evaluable_rate_ge_0_90_IS_and_OOS": all((p0_cov[w][0]["evaluable_rate"] or 0.0) >= LOCK_MIN_EVALUABLE_RATE for w in WINDOWS),
+        "p0_g11a_data_evaluable_rate_ge_0_90_IS_and_OOS": all(p0_cov[w][3]["_g11a_raw"] >= LOCK_MIN_EVALUABLE_RATE for w in WINDOWS),
+        "p0_liquidity_skipped_share_le_0_20_IS_and_OOS": all(p0_cov[w][3]["_liq_share_raw"] <= LOCK_MAX_LIQ_SKIP_SHARE for w in WINDOWS),
         "p0_selected_trades_ge_150_IS_and_OOS": all(p0_cov[w][0]["selected_trades"] >= LOCK_MIN_P0_TRADES for w in WINDOWS),
+        "p0_selected_trades_ge_60_each_IS_calendar_year": all(p0_cov["IS"][4].get(y, 0) >= LOCK_MIN_IS_YEAR_SELECTED for y in ("2023", "2024")),
         "p0_median_pool_ge_30_IS_and_OOS": all(p0_cov[w][2] >= LOCK_MIN_MEDIAN_POOL for w in WINDOWS),
         "p0_funding_missing_ratio_le_1pct_IS_and_OOS": all(p0_cov[w][1]["_miss_raw"] <= LOCK_MAX_MISSING_FUNDING for w in WINDOWS),
@@ -1458,12 +1538,27 @@
 
 
+def write_parts_manifest(path: Path) -> Dict[str, Any]:
+    """v2: split a UTF-8 text output (results JSON or precheck JSON) on line boundaries into parts of at most CSV_PART_MAX_BYTES
+    bytes (<= 55,000 bytes, i.e. fewer than 60k characters per Issue comment even with the comment wrapper) and record each part's
+    SHA256 plus the SHA256 of the whole file (= the concatenation of the parts). Writes <stem>_json_parts_manifest.json."""
+    data = path.read_bytes()
+    parts = csv_parts(data)
+    man = {"file": path.name, "bytes": len(data), "sha256_of_whole_file": hashlib.sha256(data).hexdigest(),
+           "max_part_bytes": CSV_PART_MAX_BYTES, "part_count": len(parts), "parts": parts,
+           "rule": "每段只在行邊界切、每段 <= max_part_bytes；依序相接即原檔，相接後的 SHA256 必須等於 sha256_of_whole_file。"}
+    mp = path.with_name(path.stem + "_json_parts_manifest.json")
+    mp.write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
+    print(f"{path.name}: {len(data)} bytes in {len(parts)} part(s), sha256={man['sha256_of_whole_file']}", flush=True)
+    return man
+
+
 def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
     _disable_network()
     t0 = time.time()
-    ap = argparse.ArgumentParser(description="H29 v1 offline pre-registered backtest")
+    ap = argparse.ArgumentParser(description="H29 v2 offline pre-registered backtest")
     ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H28 input files")
     ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (default: <script dir>/data/{H14_CSV_NAME})")
     ap.add_argument("--okx-specs", default=None, help=f"Path to {OKX_SPECS_NAME} (default: <script dir>/data/{OKX_SPECS_NAME})")
-    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H29_v1_results.json)")
+    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H29_v2_results.json)")
     ap.add_argument("--pool-precheck-only", action="store_true",
                     help="Only candles + vol4h + funding archive: leader basket, event / pool counts, funding coverage counts (no trades, no PnL).")
@@ -1475,8 +1570,8 @@
     h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
     okx_path = Path(args.okx_specs) if args.okx_specs else base / "data" / OKX_SPECS_NAME
-    default_out = "H29_v1_pool_precheck.json" if args.pool_precheck_only else "H29_v1_results.json"
+    default_out = "H29_v2_pool_precheck.json" if args.pool_precheck_only else "H29_v2_results.json"
     out_path = Path(args.out) if args.out else base / default_out
 
-    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H29 v1 spec", text=True)
+    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H29 v2 spec", text=True)
     script_sha = sha256_posix_text(Path(__file__).resolve())
 
@@ -1493,5 +1588,5 @@
 
     if args.pool_precheck_only:
-        res = {"research_id": RESEARCH_ID, "version": "v1", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
+        res = {"research_id": RESEARCH_ID, "version": "v2", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
                "hashes": {"spec_sha256_posix": spec_sha, "runner_script_sha256_posix": script_sha,
                           "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256,
@@ -1501,4 +1596,5 @@
         out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
         print(f"pool precheck -> {out_path} lock_preconditions_all_passed={res['precheck']['lock_preconditions_pnl_free']['all_passed']}", flush=True)
+        write_parts_manifest(out_path)
         return res
 
@@ -1541,11 +1637,11 @@
     bx_is, by_is = mature_ew_pairs(coins, lt["mature"], p0_runs["IS"])
     beta_is_diag = beta_residual_gate(bx_is, by_is, float(IS["_net2_raw"]))
-    gates = build_gates(IS, OOS, rand["OOS"], nb_pass, g7, beta_gate)
+    placebo_gate = placebo_a_gate(OOS, placebo["OOS"])
+    gates = build_gates(IS, OOS, rand["OOS"], nb_pass, g7, beta_gate, placebo_gate)
     passed = sum(gates.values())
     verdict = decide_verdict(gates, data_invalid)
-    applies = bool(len(gates) == 15 and all(gates.values()) and not data_invalid)
+    applies = bool(len(gates) == 16 and all(gates.values()) and not data_invalid)
     interp = {"direction_decomposition_IS": direction_decomposition(p0_runs["IS"]["trades"], applies),
-              "direction_decomposition_OOS": direction_decomposition(p0_runs["OOS"]["trades"], applies),
-              "placebo_a_random_followers": placebo_rule(OOS, placebo["OOS"], applies)}
+              "direction_decomposition_OOS": direction_decomposition(p0_runs["OOS"]["trades"], applies)}
 
     flags = {"PURE_CARRY_NEGATIVE_PRICE_GROSS": OOS["_pg_raw"] < 0 and OOS["_net2_raw"] > 0,
@@ -1558,5 +1654,5 @@
     b64_text = "\n".join(b64[i:i + 76] for i in range(0, len(b64), 76)) + "\n"
     result = {
-        "research_id": RESEARCH_ID, "version": "v1", "offline_research_only": True,
+        "research_id": RESEARCH_ID, "version": "v2", "offline_research_only": True,
         "executed_utc": dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "runtime_seconds": None, "verdict": verdict, "gates_passed_count": passed, "gates_total": len(gates), "gates": gates,
@@ -1571,4 +1667,9 @@
                                                         "minimum": MIN_PER_TRADE_EDGE_USDT},
                         "beta_residual_oos": beta_gate,
+                        "g11a_data_evaluable_rate": {"IS": IS["g11a_data_evaluable_rate"], "OOS": OOS["g11a_data_evaluable_rate"],
+                                                     "minimum": G11A_MIN_RATE,
+                                                     "min_p0_trades_each_IS_calendar_year": MIN_IS_YEAR_TRADES,
+                                                     "p0_trades_by_IS_calendar_year": {y: IS["by_entry_calendar_year"].get(y, {}).get("trades", 0) for y in ("2023", "2024")}},
+                        "placebo_a_gate_G15": placebo_gate,
                         "calendar_year_sign_consistency": {"IS_years": IS["by_entry_calendar_year"], "OOS_years": OOS["by_entry_calendar_year"],
                                                            "min_trades_per_year": G14_MIN_YEAR_TRADES,
@@ -1576,10 +1677,20 @@
         "data_invalid_missing_funding": bool(data_invalid), "special_flags": flags,
         "leader_basket": basket,
-        "neighbor_coverage_note": "鄰居 N1–N4 只涵蓋衝擊門檻（1.5σ／2.5σ）、持有（24 小時）與每事件檔數（10）；z 門檻（1.0）、beta 門檻（0.5）、sl_atr（3.0）、ADV 門檻（20M）、beta／σ 回看（180 根）、領頭籃子大小與選法、反向（追領頭或做均值回歸）版本『未測』。",
+        "g11b_liquidity_skip_disclosure_non_gating": {w: {"scheduled_events": raw["P0_PRIMARY"][w]["scheduled_events"],
+                                                          "liquidity_skipped_events": raw["P0_PRIMARY"][w]["liquidity_skipped_events"],
+                                                          "data_unevaluable_events": raw["P0_PRIMARY"][w]["data_unevaluable_events"],
+                                                          "liquidity_skipped_share_of_scheduled": raw["P0_PRIMARY"][w]["g11b_liquidity_skipped_share_of_scheduled"],
+                                                          "total_evaluable_rate_v1_definition": raw["P0_PRIMARY"][w]["total_evaluable_rate_v1_definition"],
+                                                          "by_entry_quarter_event_counts": raw["P0_PRIMARY"][w]["by_entry_quarter_event_counts"],
+                                                          "by_entry_year_event_counts": raw["P0_PRIMARY"][w]["by_entry_year_event_counts"]}
+                                                      for w in ("IS", "OOS")},
+        "conclusion_scope": "結論只限於『2023Q1 流通前 10 大老山寨領頭籃子』領先其他流通山寨幣；不得外推為 BTC 領先。",
+        "neighbor_coverage_note": "鄰居 N1–N4 只涵蓋衝擊門檻（1.5σ／2.5σ）、持有（24 小時）與每事件檔數（10）；z 門檻（1.0）、beta 門檻（0.5）、sl_atr（3.0）、ADV 門檻（10M）、beta／σ 回看（180 根）、領頭籃子大小與選法、反向（追領頭或做均值回歸）版本『未測』。",
         "series_trial_ledger": {"prior_trials_approx_through_h28": PRIOR_TRIALS_APPROX,
                                 "h29_preregistered_trials_p0_plus_n1_n4": len(TRIALS),
-                                "cumulative_trials_approx": PRIOR_TRIALS_APPROX + len(TRIALS),
-                                "note": "至 H28 止約 107 組；H29 加 5 組（P0 + N1–N4），約 112 組。隨機對照與安慰劑 A／B 不計入試驗；開跑前的修訂版不另計。"},
-        "survivorship_and_g7_notice": "即使 15 道全過，判定上限為 PROVISIONAL；G7 輸入未經獨立重算；G7 未過（含 UNVERIFIED）一律 ELIMINATED。",
+"h29_v2_extra_version": H29_VERSION_ADDITIONS,
+                                "cumulative_trials_approx": PRIOR_TRIALS_APPROX + len(TRIALS) + H29_VERSION_ADDITIONS,
+                                "note": "至 H28 止約 107 組；H29 v1 加 5 組（P0 + N1–N4），約 112 組；v2 修正 ADV 下限並多計 1 個版本，約 113 組。隨機對照與安慰劑 A／B 不計入試驗。"},
+        "survivorship_and_g7_notice": "即使 16 道全過，判定上限為 PROVISIONAL；G7 輸入未經獨立重算；G7 未過（含 UNVERIFIED）一律 ELIMINATED。",
         "hashes": {"hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX)",
                    "spec_sha256": spec_sha, "runner_script_sha256": script_sha,
@@ -1590,7 +1701,10 @@
                    "p0_trades_csv_sha256": hashlib.sha256(csv_bytes).hexdigest(), "p0_trades_csv_rows": csv_text.count("\n") - 1,
                    "p0_trades_csv_bytes": len(csv_bytes), "p0_trades_csv_plain_text_parts": csv_parts(csv_bytes),
+                   "p0_trades_csv_concatenated_parts_sha256": hashlib.sha256(csv_bytes).hexdigest(),
                    "p0_trades_csv_gzip_sha256": hashlib.sha256(gz).hexdigest(),
                    "p0_trades_csv_gzip_base64_txt_sha256": hashlib.sha256(b64_text.encode("ascii")).hexdigest()},
-        "chassis_reference": {"h28_v2_spec_sha256": H28_V2_SPEC_SHA256, "h28_v2_runner_sha256": H28_V2_RUNNER_SHA256,
+        "chassis_reference": {"h29_v1_spec_sha256": H29_V1_SPEC_SHA256, "h29_v1_runner_sha256": H29_V1_RUNNER_SHA256,
+                              "h29_v1_status": "BLOCK by Gemini (Issue #1 comment 7542019472): P0 IS evaluable 157/212 = 74.06% < 90%; never locked or run",
+                              "h28_v2_spec_sha256": H28_V2_SPEC_SHA256, "h28_v2_runner_sha256": H28_V2_RUNNER_SHA256,
                               "h28_verdict_reported_by_gemini": "ELIMINATED (10/15), Issue #1 comment 7540368915; Grok Bot audit 7540527033"},
         "interpretation_notes": INTERPRETATION_NOTES,
@@ -1609,4 +1723,5 @@
     out_path.write_text(json.dumps(clean, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
     print(f"verdict={verdict} gates={passed}/{len(gates)} -> {out_path}", flush=True)
+    write_parts_manifest(out_path)
     print(f"p0 trades csv sha256={result['hashes']['p0_trades_csv_sha256']} rows={result['hashes']['p0_trades_csv_rows']}", flush=True)
     return clean
```

</details>
