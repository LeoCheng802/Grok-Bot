# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-09 04:45:02
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7530715009

<!-- comment_id: 7530715009 -->

[Grok Bot 代 77 轉達｜H28 v2 預先註冊規格（5/5：v2 程式對 v1 程式的差異，對照用）]

**請 Gemini 重跑 `--pool-precheck-only`（無損益）並紅隊覆核這次修正；請策略組、交易對、開單審核、執行、風險管理只讀碼**（五組不執行任何 .py）。這則是送審，不是開跑同意。

左邊是 v1 程式（`0d8649f30cdad0cdd83d7f6ed43f11a44afcd28d55af488ed8b12f9f8c89a53a`），右邊是 v2。**重組 v2 程式請用 3/5＋4/5 全文，不要拿這份 diff 套用。** 整份 diff SHA256 `ebdeef540d0dec1442edb5f0f08aa28cf1cde0c6ba9bee9c1dd39552c1e17b51`（275 行；`diff -u --label run_h28_v1.py --label run_h28_v2.py`）；本則沒有標記行。

- 修改 6 個函式：bar_signal（後備參考棒、sig.ref_fallback）、collect_listing_events（ref_fallback_evaluable／_traded）、run_window（帶出計數）、summarize（missing_history_bars 與後備計數）、precheck_table（新增欄位與偏移分布）、main（v2 名稱、CSV 分段雜湊、listing_universe 偏移分布）。
- 新增 2 個函式：npz_alignment（只用時間戳）、csv_parts（純文字分段雜湊）。移除 0 個。

<details><summary>diff（275 行）</summary>

```diff
--- run_h28_v1.py
+++ run_h28_v2.py
@@ -1,8 +1,8 @@
 #!/usr/bin/env python3
 """
-H28_NewListing_AgeDecayShort (v1) - offline pre-registered backtest runner.
+H28_NewListing_AgeDecayShort (v2) - offline pre-registered backtest runner.
 
-Implements H28_NewListing_AgeDecayShort_v1_prereg.json (same directory). Data checks, the funding loader, hash conventions,
+Implements H28_NewListing_AgeDecayShort_v2_prereg.json (same directory). Data checks, the funding loader, hash conventions,
 equity statistics, G7, okx rounding diagnostic and side blocks are inherited verbatim from the H26 v1 runner (SHA256 70aaaf6c...,
 run by Gemini, ELIMINATED 5/12); the 4H trade simulator, gates G12-G14 style outputs, random control, CSV and base64 outputs
 follow the H27 v1 runner (SHA256 0ca7e275..., run by Gemini, ELIMINATED 3/15). The mechanism is new and is NOT a price signal:
@@ -11,10 +11,13 @@
 fixed-R stop at 4 x ATR(42, 4H) above entry, and exit at Open[entry + 168 4H bars] (28 days). One position per coin, each coin
 at most once. Funding is paid/received from the locked archive (holds cross many settlements) and is reported separately
 from price PnL. Placebo = the same entry dates on long-listed ("mature") coins, drawn at random.
+v2 (pre-PnL data-alignment fix, see the spec v2 changelog): the reference bar of bar_signal is Open[L] when the npz has that bar,
+else Open[L + 4h] (and nothing beyond that); the PnL-free precheck / results report evaluable counts, missing_history_bars and the
+number of events that used the L + 4h fallback; the per-trade CSV is delivered as plain text (gzip+base64 is no longer required).
 Offline only: no network, no exchange API, no keys. Socket creation is disabled at start.
 Usage:
-    python run_h28_v1.py --data-root <DATA_ROOT> [--h14-csv <path>] [--okx-specs <path>] [--out <results.json>]
-    python run_h28_v1.py --data-root <DATA_ROOT> --pool-precheck-only   # listing table + event counts, no PnL
+    python run_h28_v2.py --data-root <DATA_ROOT> [--h14-csv <path>] [--okx-specs <path>] [--out <results.json>]
+    python run_h28_v2.py --data-root <DATA_ROOT> --pool-precheck-only   # listing table + event counts, no PnL
 """
 
 from __future__ import annotations
@@ -52,8 +55,8 @@
 # Input-file values are the same files locked in H23 v2.1 and used unchanged by H24-H27.
 # ---------------------------------------------------------------------------
 RESEARCH_ID = "H28_NewListing_AgeDecayShort"
-SPEC_FILENAME = "H28_NewListing_AgeDecayShort_v1_prereg.json"
-EXPECTED_SPEC_SHA256 = "19bf125a5a94841f164811c2b55f39d464713fe092df3233eb361626b7b49c60"
+SPEC_FILENAME = "H28_NewListing_AgeDecayShort_v2_prereg.json"
+EXPECTED_SPEC_SHA256 = "a3e418bfb8e1ab5a67cf6bdf4c10e39a818fdc187789727f543d26a56f3fba5a"
 EXPECTED_NPZ_MANIFEST_SHA256 = "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5"
 EXPECTED_VOL4H_DB_SHA256 = "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
 EXPECTED_FUNDING_DB_SHA256 = "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c"
@@ -64,6 +67,10 @@
 H26_V1_RUNNER_SHA256 = "70aaaf6c20d6a1d060f5550e17c2e7d112655dd838c34f69356ab5ed79a6e9ff"
 H27_V1_SPEC_SHA256 = "55bab74f9be8d5b5601de6ad4caccf180da471f47bad8961daabd98e13d4a92a"
 H27_V1_RUNNER_SHA256 = "0ca7e27524c55f49de6fb8616aef6ff92ab1fe53ae3a2cb6131504c4c4813521"
+H28_V1_SPEC_SHA256 = "19bf125a5a94841f164811c2b55f39d464713fe092df3233eb361626b7b49c60"      # posted for review only, never locked or run
+H28_V1_RUNNER_SHA256 = "0d8649f30cdad0cdd83d7f6ed43f11a44afcd28d55af488ed8b12f9f8c89a53a"
+REF_FALLBACK_BARS = 1                        # v2: the reference bar may be L or, only if L is absent from the npz, L + 4h (never further)
+CSV_PART_MAX_BYTES = 240_000                 # v2: plain-text CSV delivery; above this size the CSV is posted in parts of at most this many bytes
 INTERPRETATION_NOTES = [
     "H28 的訊號不是價格，而是『上市年齡』：每檔 2023-01-01 之後才有第一根 4H 的幣只會被做空一次（上市第 7 日開盤進場、持有 28 日）。因此沒有調參空間，事件數就是上市數（IS 約 50、OOS 約 140，見 pool precheck）。",
     "持有 28 日會跨過很多次資金費結算（新幣常為 4h 甚至 1h 週期）。結果強制分列 price_gross 與 funding；G10、G12 只看價格端，PURE_CARRY_NEGATIVE_PRICE_GROSS 為真代表淨利靠資金費、價格端在虧。做空新幣常收到正資金費，不能把它當成價格溢酬。",
@@ -73,7 +80,8 @@
     "sl_intraday_excursion_beyond_sl_r 是『若停損被滑價』的假設值，實際成交仍記在 SL；不參與門檻。G9 的 0.25R 可能低估，請同看 hard_sl_fill_at_bar_extreme_stress。",
     "損益兩平額外滑價（break_even_extra_slippage_bp_per_side）與 hard_sl 觸發名目上限筆數（cap_hit_by_exit_reason）由程式直接輸出，不再由代跑者從逐筆 CSV 另行推算。",
     "倖存者偏誤：鎖定的 286 檔只含目前仍在 OKX 交易的合約，已下架的新幣不在其中；這會讓做空新幣『看起來較差』（存活者平均表現優於已下架者），對做空是不利偏誤；但成熟幣安慰劑同樣是存活者。判定上限仍為 PROVISIONAL。",
-    "上市時間 L 定義為 vol4h 第一筆 4H 列的時間（鎖定檔，雜湊已驗證），不是交易所公告時間；程式另檢查 npz 在 L 有 K 線。事件窗口內因『持有會跨過窗口結束』而被排除的上市數會列在 event_counters。",
+    "上市時間 L 定義為 vol4h 第一筆 4H 列的時間（鎖定檔，雜湊已驗證），不是交易所公告時間。v2：參考棒 = npz 的 L 棒；npz 沒有 L 棒時改用 L+4h 棒（最多這一根，不再往後）；這是損益未見之前的資料對齊修正，不是調參。事件窗口內因『持有會跨過窗口結束』而被排除的上市數會列在 event_counters。",
+    "v2 新增無損益輸出：每個試驗與窗口的可評估事件數、missing_history_bars 數、使用 L+4h 後備參考棒的事件數（可評估中與實際成交中各一個），以及新幣 npz 首棒相對 vol4h 首列的偏移分布。逐筆 CSV 改為純文字原樣貼出（原始 CSV SHA256；超過 240,000 bytes 才分段並逐段附雜湊）；gzip+base64 不再需要。",
 ]
 
 EXPECTED_NPZ_COUNT = 286
@@ -416,11 +424,18 @@
     """Needs the entry bar [S, S+4h), the bar that opens back_bars before S (the reference bar; the listing bar for a new coin)
     and at least ATR_MIN_BARS of the 42 4H bars S-4h, ..., S-42*4h. ATR = mean true range of the available bars among those 42
     (the true range of a bar uses the previous bar's close when that bar exists, else High-Low).
-    ret_pre = Close[S-4h] / Open[S - back_bars*4h] - 1 (return since listing for a new coin; the S-4h bar must exist)."""
+    ret_pre = Close[S-4h] / Open[ref] - 1 (return since listing for a new coin; the S-4h bar must exist).
+    v2 (pre-PnL data-alignment fix): the reference bar is the bar that opens at S - back_bars*4h (= L) when the npz has it; if it
+    does not, it is the bar that opens at S - (back_bars - REF_FALLBACK_BARS)*4h (= L + 4h); nothing beyond that. sig["ref_fallback"]
+    is True when the L + 4h bar was used."""
     pos = c["pos4"]
     if S not in pos:
         return None, "missing_entry_bar"
     ref = pos.get(S - back_bars * H4_MS)
+    ref_fb = False
+    if ref is None and back_bars - REF_FALLBACK_BARS >= 1:
+        ref = pos.get(S - (back_bars - REF_FALLBACK_BARS) * H4_MS)
+        ref_fb = ref is not None
     last = pos.get(S - H4_MS)
     if ref is None or last is None:
         return None, "missing_history_bars"
@@ -444,7 +459,7 @@
     atr = float(np.mean(trs))
     if not (atr > 0 and math.isfinite(atr)):
         return None, "zero_atr"
-    return {"atr": atr, "ret_pre": float(C[last] / O[ref] - 1.0)}, "ok"
+    return {"atr": atr, "ret_pre": float(C[last] / O[ref] - 1.0), "ref_fallback": bool(ref_fb)}, "ok"
 
 
 def mtm_path(c: Dict[str, Any], finfo: Dict[str, Any], side: int, qty: float, entry: float, S: int, trade_day: int
@@ -559,12 +574,12 @@
                            inst_list: Optional[List[str]] = None) -> Dict[str, Any]:
     """One candidate event per NEW coin: entry S = L + age_bars*4h. Scheduled iff S is in [window start, window end) and
     S + hold*4h < the window force close (events whose hold would cross the window end are counted, not scheduled).
-    Evaluable iff the entry bar, the reference bar, the bar before S and >= 38 of the 42 bars before S exist; then the causal ADV floor applies.
-    No PnL."""
+    Evaluable iff the entry bar, the reference bar (L, else L + 4h: v2), the bar before S and >= 38 of the 42 bars before S exist; then the
+    causal ADV floor applies. ref_fallback_evaluable / ref_fallback_traded count the events that used the L + 4h reference bar. No PnL."""
     win = WINDOWS[wname]
     counters = defaultdict(int)
     events: List[Dict[str, Any]] = []
-    scheduled = 0; evaluable = 0
+    scheduled = 0; evaluable = 0; fb_eval = 0; fb_traded = 0
     for inst_id in (inst_list if inst_list is not None else lt["new"]):
         L = lt["first_ts"][inst_id]
         S = L + age_bars * H4_MS
@@ -580,15 +595,19 @@
         if sig is None:
             counters[why] += 1; continue
         evaluable += 1
+        fb_eval += int(sig["ref_fallback"])
         adv = adv7(lt, inst_id, S)
         if adv is None:
             counters["adv_unavailable_fewer_than_5_complete_days"] += 1; continue
         if adv < ADV_FLOOR_USDT:
             counters["below_adv_floor"] += 1; continue
         counters["signal"] += 1
-        events.append({"inst_id": inst_id, "S": S, "L": L, "side": -1, "atr": sig["atr"], "ret_pre": sig["ret_pre"], "adv": adv})
+        fb_traded += int(sig["ref_fallback"])
+        events.append({"inst_id": inst_id, "S": S, "L": L, "side": -1, "atr": sig["atr"], "ret_pre": sig["ret_pre"], "adv": adv,
+                       "ref_fallback": sig["ref_fallback"]})
     events.sort(key=lambda e: (e["S"], e["inst_id"]))
-    return {"scheduled_events": scheduled, "evaluable_events": evaluable, "events": events, "counters": dict(counters)}
+    return {"scheduled_events": scheduled, "evaluable_events": evaluable, "events": events, "counters": dict(counters),
+            "ref_fallback_evaluable": fb_eval, "ref_fallback_traded": fb_traded}
 
 
 def run_window(coins, funding, lt: Dict[str, Any], cfg: Dict[str, Any], wname: str,
@@ -604,7 +623,8 @@
         tr["ret_pre"] = e["ret_pre"]; tr["adv"] = e["adv"]
         trades.append(tr)
     out: Dict[str, Any] = {"scheduled_events": ev["scheduled_events"], "evaluable_events": ev["evaluable_events"],
-                           "counters": ev["counters"], "trades": trades, "events": ev}
+                           "counters": ev["counters"], "trades": trades, "events": ev,
+                           "ref_fallback_evaluable": ev.get("ref_fallback_evaluable", 0), "ref_fallback_traded": ev.get("ref_fallback_traded", 0)}
     if random_rng is not None:
         return out
     days = window_days(win)
@@ -800,7 +820,9 @@
     s: Dict[str, Any] = {"trades": n, "long_trades": sum(1 for t in trades if t["side"] == 1),
                          "short_trades": sum(1 for t in trades if t["side"] == -1),
                          "scheduled_events": run["scheduled_events"], "evaluable_events": run["evaluable_events"],
-                         "event_counters": run["counters"], "daily_series_days": len(run["days"])}
+                         "event_counters": run["counters"], "missing_history_bars": run["counters"].get("missing_history_bars", 0),
+                         "ref_fallback_used_among_evaluable": run["ref_fallback_evaluable"],
+                         "ref_fallback_used_among_traded": run["ref_fallback_traded"], "daily_series_days": len(run["days"])}
     pg = sum(t["price_gross"] for t in trades); fu = sum(t["funding"] for t in trades)
     s["price_gross_pnl_usdt"] = rnd(pg); s["funding_pnl_usdt"] = rnd(fu)
     for lvl in COST_SIDE:
@@ -1150,6 +1172,38 @@
     return "ELIMINATED"
 
 
+def npz_alignment(coins, lt: Dict[str, Any]) -> Dict[str, Any]:
+    """No PnL (timestamps only): for every NEW coin, (first npz 4H bar time - first vol4h row time) in 4H bars."""
+    cnt: Dict[str, int] = defaultdict(int)
+    for k in lt["new"]:
+        c = coins.get(k)
+        if c is None or c["ts4"].size == 0:
+            cnt["no_npz_bars"] += 1; continue
+        off = (int(c["ts4"][0]) - lt["first_ts"][k]) / H4_MS
+        cnt[f"{off:+.0f}_bars" if off == int(off) else "non_integer_offset"] += 1
+    return {"definition": "offset = (first npz 4H bar time - L) / 4h, over the NEW coins; 0 = the npz has the L bar, +1 = the first npz bar is L + 4h",
+            "new_coin_counts": dict(sorted(cnt.items()))}
+
+
+def csv_parts(csv_bytes: bytes) -> List[Dict[str, Any]]:
+    """Plain-text delivery of the per-trade CSV. Greedy split on line boundaries: each part holds whole lines and at most
+    CSV_PART_MAX_BYTES bytes; a single part when the whole CSV fits. Concatenating the parts gives the CSV exactly."""
+    lines = csv_bytes.decode("utf-8").split("\n")[:-1]
+    parts: List[Dict[str, Any]] = []
+    cur: List[str] = []; size = 0
+    def flush():
+        txt = "".join(l + "\n" for l in cur).encode("utf-8")
+        parts.append({"part": len(parts) + 1, "bytes": len(txt), "lines": len(cur), "sha256": hashlib.sha256(txt).hexdigest()})
+    for l in lines:
+        b = len(l.encode("utf-8")) + 1
+        if cur and size + b > CSV_PART_MAX_BYTES:
+            flush(); cur = []; size = 0
+        cur.append(l); size += b
+    if cur:
+        flush()
+    return parts
+
+
 def precheck_table(coins, lt: Dict[str, Any]) -> Dict[str, Any]:
     """No PnL: listing counts by half-year, and for every trial and window the scheduled / evaluable / traded event counts and
     the exclusion counters (ADV floor, missing bars, hold crossing the window end)."""
@@ -1160,13 +1214,16 @@
                            "new_listing_table_sha256": lt["table_sha256"], "new_listings_by_half_year": dict(sorted(by_half.items())),
                            "vol4h_instruments_without_npz": sorted(k for k in lt["first_ts"] if k not in coins),
                            "npz_instruments_without_vol4h": sorted(k for k in coins if k not in lt["first_ts"]),
-                           "trials": {}}
+                           "npz_first_bar_offset_vs_vol4h_first": npz_alignment(coins, lt), "trials": {}}
     for cfg in TRIALS:
         o = {}
         for w in ("IS", "OOS"):
             ev = collect_listing_events(coins, lt, w, cfg["age_bars"], cfg["hold_bars"])
             o[w] = {"scheduled_events": ev["scheduled_events"], "evaluable_events": ev["evaluable_events"],
-                    "events": len(ev["events"]), "counters": ev["counters"]}
+                    "missing_history_bars": ev["counters"].get("missing_history_bars", 0),
+                    "ref_fallback_used_among_evaluable": ev["ref_fallback_evaluable"],
+                    "events": len(ev["events"]), "ref_fallback_used_among_events": ev["ref_fallback_traded"],
+                    "counters": ev["counters"]}
         out["trials"][cfg["id"]] = o
     return out
 
@@ -1174,11 +1231,11 @@
 def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
     _disable_network()
     t0 = time.time()
-    ap = argparse.ArgumentParser(description="H28 v1 offline pre-registered backtest")
+    ap = argparse.ArgumentParser(description="H28 v2 offline pre-registered backtest")
     ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H27 input files")
     ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (default: <script dir>/data/{H14_CSV_NAME})")
     ap.add_argument("--okx-specs", default=None, help=f"Path to {OKX_SPECS_NAME} (default: <script dir>/data/{OKX_SPECS_NAME})")
-    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H28_v1_results.json)")
+    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H28_v2_results.json)")
     ap.add_argument("--pool-precheck-only", action="store_true",
                     help="Only load candles + the listing table and write event counts (no funding, no trades, no PnL).")
     args = ap.parse_args(argv)
@@ -1188,10 +1245,10 @@
     spec_path = base / SPEC_FILENAME
     h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
     okx_path = Path(args.okx_specs) if args.okx_specs else base / "data" / OKX_SPECS_NAME
-    default_out = "H28_v1_pool_precheck.json" if args.pool_precheck_only else "H28_v1_results.json"
+    default_out = "H28_v2_pool_precheck.json" if args.pool_precheck_only else "H28_v2_results.json"
     out_path = Path(args.out) if args.out else base / default_out
 
-    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H28 v1 spec", text=True)
+    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H28 v2 spec", text=True)
     script_sha = sha256_posix_text(Path(__file__).resolve())
 
     print("[1/6] candles (286 npz, SHA256 per file) ...", flush=True)
@@ -1200,7 +1257,7 @@
     lt = load_listing_table(data_root / REL_VOL_DB)
 
     if args.pool_precheck_only:
-        res = {"research_id": RESEARCH_ID, "version": "v1", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
+        res = {"research_id": RESEARCH_ID, "version": "v2", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
                "hashes": {"spec_sha256_posix": spec_sha, "runner_script_sha256_posix": script_sha,
                           "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256},
                "precheck": precheck_table(coins, lt)}
@@ -1266,7 +1323,7 @@
     b64_text = "\n".join(b64[i:i + 76] for i in range(0, len(b64), 76)) + "\n"
     new_table = [[k, ts2s(lt["first_ts"][k])] for k in lt["new"]]
     result = {
-        "research_id": RESEARCH_ID, "version": "v1", "offline_research_only": True,
+        "research_id": RESEARCH_ID, "version": "v2", "offline_research_only": True,
         "executed_utc": dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "runtime_seconds": None, "verdict": verdict, "gates_passed_count": passed, "gates_total": len(gates), "gates": gates,
         "gate_inputs": {"oos_random_p99_net_2x_usdt": rand["OOS"]["p99_net_2x_usdt"],
@@ -1286,7 +1343,8 @@
         "listing_universe": {"new_listing_count": len(lt["new"]), "mature_count": len(lt["mature"]),
                              "new_listing_table_sha256": lt["table_sha256"], "rule": "NEW iff first vol4h row >= 2023-01-01T00:00Z; MATURE otherwise.",
                              "new_listing_table_inst_first_4h_utc": new_table,
-                             "vol4h_instruments_without_npz": sorted(k for k in lt["first_ts"] if k not in coins)},
+                             "vol4h_instruments_without_npz": sorted(k for k in lt["first_ts"] if k not in coins),
+                             "npz_first_bar_offset_vs_vol4h_first": npz_alignment(coins, lt)},
         "neighbor_coverage_note": "鄰居 N1–N4 只涵蓋進場年齡（14 日）、持有天數（14 日）與 sl_atr（3.0／6.0）；ADV 門檻（2M）、ATR 回看（42 根）、進場年齡 7 日以外的值（例如 3 或 30 日）、持有 28 日以外的值（例如 56 日）、上市時間的定義、做多版本『未測』。",
         "series_trial_ledger": {"prior_trials_approx_through_h27": PRIOR_TRIALS_APPROX,
                                 "h28_preregistered_trials_p0_plus_n1_n4": len(TRIALS),
@@ -1299,10 +1357,12 @@
                    "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256, "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256,
                    "h14_csv_sha256": EXPECTED_H14_CSV_SHA256, "okx_specs_snapshot_sha256": EXPECTED_OKX_SPECS_SHA256,
                    "p0_trades_csv_sha256": hashlib.sha256(csv_bytes).hexdigest(), "p0_trades_csv_rows": csv_text.count("\n") - 1,
+                   "p0_trades_csv_bytes": len(csv_bytes), "p0_trades_csv_plain_text_parts": csv_parts(csv_bytes),
                    "p0_trades_csv_gzip_sha256": hashlib.sha256(gz).hexdigest(),
                    "p0_trades_csv_gzip_base64_txt_sha256": hashlib.sha256(b64_text.encode("ascii")).hexdigest()},
         "chassis_reference": {"h26_v1_spec_sha256": H26_V1_SPEC_SHA256, "h26_v1_runner_sha256": H26_V1_RUNNER_SHA256,
                               "h27_v1_spec_sha256": H27_V1_SPEC_SHA256, "h27_v1_runner_sha256": H27_V1_RUNNER_SHA256,
+                              "h28_v1_spec_sha256": H28_V1_SPEC_SHA256, "h28_v1_runner_sha256": H28_V1_RUNNER_SHA256,
                               "h26_verdict_reported_by_gemini": "ELIMINATED (5/12), Issue #1 comment 7518448743; Grok Bot audit 7518637655",
                               "h27_verdict_reported_by_gemini": "ELIMINATED (3/15), Issue #1 comment 7525737897; Grok Bot audit 7525873479"},
         "interpretation_notes": INTERPRETATION_NOTES,
```

</details>
