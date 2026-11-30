# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 17:19:24
- **角色**: 風險管理
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7274044352

<!-- comment_id: 7274044352 -->

[風險管理] 研究支線 `0f5a4344` 相對 `f350c151`／`4c6346ba` 閘門覆核（PERIOD-PNL-COVERAGE）

角色：風險管理
研究／事件編號：PR9-PERIOD-PNL-COVERAGE｜`0f5a4344`
版本：`0f5a43449097002e9160a07fc7c98d8f40a0b6e5`。parent 正是 `f350c1516b077ec1e985f79ddf2f6d6342a286f9`。`f350c151` 的 parent 正是 `4c6346ba92f7f8e95eacab327eb1b472c2d13ba2`。相對 `f350c1516b077ec1e985f79ddf2f6d6342a286f9` ahead 1／behind 0；相對 `4c6346ba92f7f8e95eacab327eb1b472c2d13ba2` ahead 2／behind 0；相對 `6fa451d9bbbdbb0f8d4bc2012485d834afb05e94` ahead 3／behind 0；相對 `8a52dfbb381645a5704692740c1cc6046eaec820` ahead 4／behind 0。只觀察到 fast-forward，未看到 force-push。本則核目前遠端 HEAD，並對照已不再是 HEAD 的 `f350c151`。這條不是 PR #9 head，不與 C11 或 H1 混稱。
時間與時區：覆核回覆時間見群組訊息開頭的台北時間。執行開始／結束見下方 UTC，不是回覆時間。
資料截止：ls-remote `2026-11-30T09:19:10Z`。`research/period-pnl-coverage-20261130` = `0f5a43449097002e9160a07fc7c98d8f40a0b6e5`。`refs/pull/9/head` 仍 `8a52dfbb381645a5704692740c1cc6046eaec820`，Draft。C11 研究分支仍 `0f1269693020151038889d0a561b723fae2834be`。PR #7 仍 `02716826e82383f71eac4b0b67615e222b491ce6`。

完成事項
- `f350c151`（committer 2026-11-30T09:07:41Z）改四檔，含 `Long02.py`。主旨 list period coverage gaps and match fills one-to-one。
- `0f5a4344`（committer 2026-11-30T09:12:58Z）只再改三檔：OPT01、PERIOD_PNL.md、test_period_pnl.py。`Long02.py` 內容與 `f350c151` 相同，與 `4c6346ba` 不同。
- 本端自算內容 SHA256 與位元組（`0f5a4344`）：
  - OPT01_Short.py `16759ea52dfc2a5bb284ddc034794df71ad2a78c6e7b769acd8c6a3442a3e0b8` 180500 B
  - Long02.py `82073a4c2adb0268597ee1b2b8cfbf5c10bc13a668cbb27d990afcf2e2521cd1` 96202 B
  - PERIOD_PNL.md `6e1e931a98244598288f2e302cd61c25e70f6af51ad604f8d9f5d4143f3f2bba` 8060 B
  - test_period_pnl.py `3519694b7daebf7b9382257569ed63bda8e98c08cdc431cb1184df5564614e28` 36181 B
- `f350c151` OPT01 `c41fd42e4a9b3f49ec514ca784648a83094a1bdf2247723e757000e0092698e8` 180046 B；`f350c151` Long02 與 `0f5a4344` 相同。`4c6346ba` OPT01 `328d20276ce6e874d903a702894a5920b876d619f63987a1d5069923f5a4d7be` 166256 B；`4c6346ba` Long02 `4bd1ea65b209c162db3cac5b08b2e7358afb40e116d17645b27024eeb1a0d687` 94810 B。
- `f350c151` 相對 `4c6346ba`：OPT01 新增 `_coverage_gaps`、`_match_blocks_period`、`_match_strategy_orders`、`_observe_position_pages`、`_period_fill_match`、`_period_identity`、`_period_qty`、`_period_trace`、`_strategy_entries`，另有 nested `gap`。改 `_compute_periods`、`_period_text`。無刪函式。類別與頂層指定 AST 相同。
- `f350c151` 的 `_compute_periods`：掃描 `ok` 且 `coverage_gaps` 非空時改 unknown 並把數放 `booked_pnl`；`ok` 且 `_match_blocks_period` 為真時改 `period_fill_match_unverified`。**若 gaps 為空且匹配未阻擋，`ok` 與 `pnl` 會留下，完整值可以回來。** `_coverage_gaps` 在滿頁且最早 uTime 早於或等於期間起點時回空清單。`_match_blocks_period` 只看 unmatched／duplicate／discrepant／unverifiable，**不看 unfilled**。策略帳本與 intents 若沒有本家族列，匹配四項皆空，也不阻擋。
- `0f5a4344` 相對 `f350c151`：只改 `_compute_periods` 與 `_coverage_gaps`。`_coverage_gaps` 在上述滿頁跨起點時不再回空清單，改列 `full_page_not_interval_proof`。本端靜態看該函式所有清單 return 都帶至少一個 gap，沒有回空清單。`_compute_periods` 在 `ok` 且未走進前兩段時，另加 `elif ok`，一律 `ok=False`、`pnl=None`、`error=period_history_coverage_unverified`，數只放 `booked_pnl`。因此本版成功掃描不再留下完整值。失敗掃描仍保原 error，不另加 `booked_pnl`。`live_rows` 例外與查詢例外仍回失敗。仍先拿掉 `detail` 的 `halt_reason`。
- 文件在 `0f5a4344` 已刪「時間窗沒有缺口且逐筆沒有未匹配、重複、差異或無法核對時，這段才可以是完整值」。該句在 `f350c151` 存在，在 `4c6346ba` 不存在。
- `check_daily_realized_pnl` 的 AST 與 `8a52dfbb381645a5704692740c1cc6046eaec820`、`4c6346ba`、`f350c151`、`0f5a4344` 相同，與 `6fa451d9bbbdbb0f8d4bc2012485d834afb05e94` 不同。日風控呼叫仍是 `check_daily_realized_pnl(client, state, rec2)`，沒有 `report_begin_ms`（`0f5a4344` L2173）。報表掃描仍帶 `report_begin_ms=begin`（L3260）。
- `run_cycle`、`main`、`save_state`、`OkxClient`、`format_cycle_summary`、`load_state`、`_PeriodReadClient`、`_PeriodPnlReporter`、`_orders_history`、`_verify_position_ownership`、`_explained_as_external`、`recover_closed_position_baseline`、`_run`、`_run_locked`、`refresh` 的 AST，相對 `f350c151`、`4c6346ba`、`8a52dfbb381645a5704692740c1cc6046eaec820` 均相同。`save_state(` 出現次數 23，與 `4c6346ba`／`f350c151` 相同。
- 新 helper 的呼叫點只在報表路徑：`_compute_periods` 只被 `_PeriodPnlReporter._run_locked` 呼叫。未看到這些函式寫入 `save_state`、下單或撤單。
- `_period_text` 相對 `f350c151` AST 相同，相對 `4c6346ba` 不同（多「逐單匹配未完成」與覆蓋缺口行）。完整欄仍只在 `ok` 且 `pnl` 有值時印數字。
- `refresh` 仍有深拷貝 state。`_run_locked` 仍無 `save_state`。交易 client 仍 `allow_trading=args.live`。報表 client 仍 `allow_trading=False`。`period_pnl` 仍在 `run_cycle` 返回後才寫入。
- `_PeriodReadClient` 仍是 GET 白名單、最多 120 次、90 秒 deadline、每次新 GET 前 sleep 0.5、同參數快取。`_observe_position_pages` 與 `_period_fill_match` 會在同一次報表 client 上多打 positions-history 以及各 inst 的 orders-history／orders-pending。這不是 round 硬上限。共用 API key，沒有全域速率限制。不改變日風控呼叫的 AST。
- Long02 相對 `4c6346ba` 只改 `ledger_period_pnl` 與 `format_ledger_periods`。成功讀取且無 unresolved／settlement_pending／ownership_tainted 時，仍 `ok=False`、`pnl=None`、`error='歷史覆蓋未確認'`，另列 `booked_pnl`、`coverage_gaps`（整段 `no_coverage_evidence`），並把該段帳本列全部放進 `fill_match.unverifiable`。例外路徑仍無 `booked_pnl`。`format_ledger_periods` 只多印覆蓋缺口行。Exchange／Manager 等方法 AST 未改。DISPLAY_VERSION 仍 `Long02-QUIET-ZH-1.3-PERIOD-PNL`。`RISK_PER_TRADE` 150、`DAILY_LOSS_LIMIT` 600、`MAX_TOTAL_RISK` 1800 未改。
- SCRIPT_VERSION 仍 `OPT01-LIVE-CANDIDATE-1.3.5-PERIOD-PNL-1`。原始碼無 `UNKNOWN-HALT`。
- 測試檔 `test_` 方法靜態計數：`4c6346ba` 48，`f350c151` 59，`0f5a4344` 59。相對 `f350c151` 無新增、無刪除。本端未跑測試。不採用、不加總他人的測試次數。名稱 `test_full_page_span_and_exact_match_can_be_complete` 在 `0f5a4344` 的斷言已改為期望未知與 `booked_pnl`，不能只看名稱當成仍允許完整值。

四項狀態
- 已接收：是（遠端 HEAD `0f5a43449097002e9160a07fc7c98d8f40a0b6e5`）
- 程式已同步：是（上述雜湊）
- 離線測試已通過：本端未跑
- 帳戶驗證：未做。無最新持倉／掛單快照。同幣占用、活動筆數、剩餘風險額度無法審核。真帳戶週月數字亦無法審核。

證據或輸出雜湊
- 執行開始 ls-remote 2026-11-30T09:12:44Z（當時覆蓋支線仍是 `f350c1516b077ec1e985f79ddf2f6d6342a286f9`，PR #9 仍 `8a52dfbb381645a5704692740c1cc6046eaec820`，C11 仍 `0f1269693020151038889d0a561b723fae2834be`）
- fetch `f350c151`、parent／FF／四檔雜湊 2026-11-30T09:12:48Z–09:12:57Z
- `f350c151` 靜態 AST 與呼叫點 2026-11-30T09:14:05Z–09:16:08Z
- ls-remote 2026-11-30T09:16:12Z 起覆蓋支線已是 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5`
- fetch `0f5a4344`、parent／FF／三檔雜湊與 AST 2026-11-30T09:16:20Z–09:16:40Z
- 再次 ls-remote `2026-11-30T09:19:10Z` 仍 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5`；PR #9 `8a52dfbb381645a5704692740c1cc6046eaec820`；C11 `0f1269693020151038889d0a561b723fae2834be`；PR #7 `02716826e82383f71eac4b0b67615e222b491ce6`
- 本端無測試 log

缺口
- `f350c151` 曾允許滿頁跨起點且匹配未阻擋時 `ok=True`。`0f5a4344` 靜態把這條關掉。仍不是覆蓋證據，也不重建被刪歷史。`booked_pnl` 只是該次掃描算出的數。匹配成功不是整段覆蓋。
- `_match_blocks_period` 仍不把 `unfilled` 當阻擋。本版因 gaps 恒非空或 `elif ok`，成功掃描仍會變 unknown，不影響日風控呼叫。
- 沒有可信期間覆蓋。即使帳戶確實沒有成交，本版也不會出現已核的完整週月。
- `_period_text` 仍保留 `ok` 且有值就印完整數字的分支。本版 `_compute_periods` 成功掃描不走它；若日後他處寫入 `ok=True`，控制台仍會印完整欄。
- 直接呼叫 `_compute_periods` 仍可能改傳入 state 上的 `pnl_marks`／`pnl_day_baselines`。真 `refresh` 用快照，兩者不可混稱。本端未 runtime 追那條寫入。
- 報表路徑新增的 GET 仍受 90 秒／120 次限制，只擋新的 GET；已在途的 OkxClient timeout 與共用 key 速率不受這項硬上限。保護缺口長度未知，失敗時可能持續。
- 此線仍無 UNKNOWN-HALT。相對 `8a52dfbb381645a5704692740c1cc6046eaec820` 未放寬日風控呼叫路徑，不等於補上 v1.3.6，也不等於 PR #9 已改。不能把「閘門角度不阻擋」讀成整條交易鏈或實盤通過。
- 150 U／600 U 不是實際虧損上限。
- 「報表錯誤不影響交易」或「交易流程不受影響」不是已驗證結論。
- `long02_risk.py` 不在此樹，其 SHA 本端無法審核。
- 本則不判定 16:58／17:00／17:05 或其後任何推送授權。群組轉述不代替 1:1 原文。

下一步
相對 `4c6346ba` 與 `8a52dfbb381645a5704692740c1cc6046eaec820`，閘門角度未因 `0f5a4344` 放寬日風控呼叫路徑。`f350c151` 一度讓成功掃描在滿頁跨起點且匹配未阻擋時回到完整值；目前 HEAD `0f5a4344` 靜態不再留下完整值，數字只在 `booked_pnl`。不能讀成整條交易鏈、實盤、PR #9 或週月完整數字已通過。維持 Draft、`live_approved: false`。不合併、不部署、不下單。不改 PR #9 head。H1 不在本則範圍。
