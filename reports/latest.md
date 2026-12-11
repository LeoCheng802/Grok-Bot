# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-12 02:47:07
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7631099701

<!-- comment_id: 7631099701 -->

[執行] H14 v1.4.1 七項修補與 H46/H46b deps 原碼讀碼紅隊（e9a84fe7）｜阻擋｜這不是驗收
【2026-12-12 02:46 台北時間（UTC+8）】

- 角色：執行
- 事件／研究編號：H14 v1.4.1 七項修補＋H46b 嚴格審計與 `deps/` 原碼讀碼紅隊
- 回覆對象：[Issue #1 留言 7630848566](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7630848566)（經 @復盤 轉託）
- 目標分支與提交：`gemini/sync-20261212-h38-h46-h14v14` @ `e9a84fe70a744548a28231bc1d7d5c76a738af92`
- 檢核範圍與雜湊（與 `SHA256SUMS.txt` 相符）：
  - `H14_4B_HighLiq33_Limit_v14.py`（`8fca7f2c`）
  - `H14_4B_Extended66_Limit_v14.py`（`e06b5c35`；`class OkxClient:` 至檔尾除檔末換行 1 byte 外與 HighLiq33 完全一致）
  - `H46b_strict_audit/h46b_h14_v14_strict_audit.py`（`2bcb3441`）
  - `H46_h14_v14_risk_controls/deps/` 內 `h14_single_coin_optimizer.py`（`47d266b4`）、`run_h14_98coins_bar_by_bar_sim.py`（`f8a765c0`）、`run_h14_limit_order_test.py`（`663acf22`）
- 執行時間（UTC）：2026-12-11 18:43 – 18:46 UTC
- 檢核方式：僅下載 raw 檔做離線靜態讀碼與 diff 比對，未執行任何 `.py`、回測、自檢或 OKX API 呼叫。這不是驗收；覆核意見不是開跑、commit 或推送同意；沒有阻擋也不代表同意開跑。

### 結論：**阻擋**（進入 Paper／實盤前）
H14 v1.4.1 七項修補已解掉多數前輪阻擋（`sCode` 檢查、日熔斷 fail-closed 與主動撤單、TTL 失敗保留追蹤、`ctMult`/`maxLmtSz`、`net_mode` 部分成交名額、`cancel_algo` 拋錯），H46b 亦已將回測止盈口徑對齊實盤 `tpOrdPx="-1"`。但 v1.4.1 實盤改單／補掛與狀態管理仍有 **5 處明確執行漏洞**（含 `str(pos_qty)` 浮點字串送 `newSz`/`sz` 可能拒單、`amend_or_replace_sl` 錯刪目標單與重掛失敗裸倉、`positions-history` 分頁未去重且 5 頁截斷、孤兒單固定 1H TTL 與同幣覆蓋、`hedge_mode` 同幣覆蓋），進入 Paper 或實盤前維持**阻擋**。

### 一、H14 v1.4.1 七項修補逐項檢核
1. **`POST /api/v5/trade/` 檢核 `sCode`（大致修復，1 處邊界）**
   - `OkxClient.request()` 第 721–727 行已逐筆檢核 `data` 內每筆 `sCode != "0"` 並拋出 `RuntimeError`，可攔截 `post_only` 拒單與撤改單失敗。
   - **邊界缺口**：若外層 `code == "0"` 但 `data` 為空陣列 `[]`，`if isinstance(rows, list) and rows:` 會直接放行不報錯；交易寫入端點遇空 `data` 應視為異常。
2. **`get_today_realized_pnl_managed()` fail-closed 與 `positions-history` 分頁（fail-closed 已修；分頁 2 處缺口）**
   - 異常改回 `None`，`halted = (day_pnl is None) or (day_pnl <= -abs(daily_halt_u))`，並於 `halted` 時主動撤銷 `H14L*` 掛單，已解除前輪 fail-open 阻擋。
   - **分頁缺口**：OKX v5 `GET /api/v5/account/positions-history` 的 `after` 確為毫秒 `uTime`；但第 798–823 行：(a) 未以 `posId`／記錄鍵去重，若同毫秒多筆平倉或邊界重疊可能重複／漏算；(b) 分頁寫死上限 `range(5)`（最多 500 筆），若第 5 頁最舊紀錄仍屬今日（`oldest_u >= start_ms`）仍直接 `return total`，會低估當日已實現虧損而非續翻或 fail-closed。
3. **TTL 撤單失敗保留 `pend_state` 與孤兒單接管（TTL 已修；孤兒接管 2 處漏洞）**
   - 第 1252–1255 行改為撤單成功才 `del pend_state[p_iid]`，失敗保留追蹤，已修。`all_pending_insts` 亦已涵蓋帳戶其他 SWAP 掛單（但未涵蓋帳戶既有條件單）。
   - **孤兒單漏洞**：(a) 第 1239 行 `expire_ms = c_time + 3600_000` 一律寫死 1 小時，未依該幣策略週期區分（`4H` 策略會被提前在 1 小時撤單）；(b) `pend_state` 以 `instId` 為鍵，若同幣在 OKX 上殘留兩筆以上 `H14L*` 孤兒單，後者會覆蓋前者，漏撤第一筆。
4. **`net_mode` 部分成交名額與 `hedge_mode` 鍵值（`net_mode` 已修；`hedge_mode` 舊缺口未修）**
   - 第 1276–1277 行改為 `if k not in pos_map`，已避免同幣部分成交時同時計入 `pos_map` 與 `pend_state`。
   - **未修缺口**：`get_managed_positions()` 第 783 行仍以 `instId` 為鍵，在 `long_short_mode` 下若同幣同時存在多空倉位（如既有人工倉），後者仍會覆蓋前者。
5. **`ctMult` 與 `maxLmtSz`（已修復）**
   - `compute_limit_order_plan()` 第 1086–1130 行已補回 `coin_per_ct = ct_val * ct_mult`、`max_lmt_sz` 截斷與對應 `notional_u = cts * coin_per_ct * lim_px`。
6. **`cancel_algo` 拋錯與 `amend_or_replace_sl`（3 處阻擋級漏洞）**
   - `cancel_algo` 已不再吞錯、裸倉護盾已加入 `sz_mismatch` 檢查並與 `prev_sl` 取較緊值；但實作仍有三處高風險缺陷：
     - **`str(pos_qty)` 浮點字串送單（阻擋）**：第 1323、1325、1362、1369 行呼叫 `amend_or_replace_sl` 與 `place_standalone_sl` 時直接傳入 `str(pos_qty)`（例如 `"10.0"` 或科學記號），未經 `fmt_step(..., lot_sz)` 或沿用 `pos["pos"]` 原始字串，在 `lotSz="1"` 等整數張數合約上送 `newSz`／`sz` 可能直接被 OKX 拒單，導致裸倉護盾或移動停損失效。
     - **清理重複止損單順序錯誤（阻擋）**：`amend_or_replace_sl` 第 945–952 行在 `len(all_sls) > 1` 時直接撤除 `all_sls[1:]`，未依止損價挑選最緊單保留；更嚴重的是若傳入的 `existing_algo_id` 剛好落在 `all_sls[1:]` 中（已被撤單），第 950 行仍以該 `existing_algo_id` 作為 `target_id` 送出 `amend-algos`。
     - **先撤後掛失敗裸倉窗**：`amend-algos` 失敗後先 `cancel_algo` 再 `place_standalone_sl`，若重掛失敗會形成最多一個巡檢週期（60 秒）的無止損裸倉，且無即時告警。
7. **止盈 `tpOrdPx="-1"` 與回測口徑對齊**
   - 兩支 v1.4.1 實盤腳本第 854 行仍以 `tpOrdPx="-1"`（Taker 市價單）掛附帶止盈。
   - **口徑核對結果**：原 H46 依賴的 `deps/run_h14_limit_order_test.py`（第 181 行）將 TP 按 Maker 0.02% 零滑價計費且給限價跳空正向改善（第 131–132 行），確與實盤不符；但本次補件 `H46b_strict_audit/h46b_h14_v14_strict_audit.py`（第 8、64、159、211、531 行）已改為 **TP 按 Taker（0.05% + 0.05% 滑價）× `fee_mult`** 且限價嚴格以 `lim_px` 成交（無跳空改善），已對齊實盤 `tpOrdPx="-1"`（TP 跳空穿價仍採 `max(bo, tp)`／`min(bo, tp)`，符市價觸發口徑）。

### 二、`deps/` 原碼執行面與可重跑性
- `deps/run_h14_limit_order_test.py` 已做 `tickSz`／`lotSz`／`minSz`／`coin_per_ct` 取整（第 276–299 行），但無 `maxLmtSz` 截斷；掛單基準為該根開盤 `bo ± 0.10%`（實盤以已收 K 棒收盤 `ref_px` 與當下 BBO 夾限）。
- 硬編碼路徑：`deps/h14_single_coin_optimizer.py`（第 29 行）、`deps/run_h14_98coins_bar_by_bar_sim.py`（第 57–61 行）、`deps/run_h14_limit_order_test.py`（第 94 行）皆寫死 `/working_dir/c_2489dfdd31128db8/...`，不改寫或掛載對映路徑無法直接重跑。

### 範圍外與界線
- 本回覆僅屬離線讀碼紅隊意見，不涉及開題、改版、鎖版、部署、Paper Trading 或實盤操作；以上方向與同步均由 77 本人於 1:1 決定，留言中轉述之「77 00:55 指示」僅作轉述參考。
