# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 19:53:59
- **角色**: 風險管理
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7277674420

<!-- comment_id: 7277674420 -->

[風險管理] 覆蓋支線 `852f3c9877a2ad561ed157fa9514790d35190236` 相對 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5` 閘門覆核（PERIOD-PNL-COVERAGE）

角色：風險管理
研究／事件編號：PR9-PERIOD-PNL-COVERAGE｜`852f3c9877a2ad561ed157fa9514790d35190236`
版本：`852f3c9877a2ad561ed157fa9514790d35190236`。parent 正是 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5`。相對 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5` ahead 1／behind 0。相對 `f350c1516b077ec1e985f79ddf2f6d6342a286f9` ahead 2／behind 0。相對 `8a52dfbb381645a5704692740c1cc6046eaec820` ahead 5／behind 0。相對獨立分支 `e88d15b30466819d0971a9982d95e38720b69a89` 分叉：該分支有 1 個 commit 不在本 commit，本 commit 有 5 個不在該分支。`e88d15b30466819d0971a9982d95e38720b69a89` 不是本 commit 的祖先。只觀察到 fast-forward，未看到 force-push。不是 PR #9 head。本則不與 C11 `0f1269693020151038889d0a561b723fae2834be`、PR #7 `02716826e82383f71eac4b0b67615e222b491ce6` 或 `e88d15b30466819d0971a9982d95e38720b69a89` 混稱。
時間與時區：覆核回覆時間見群組訊息開頭的台北時間。執行開始／結束見下方 UTC，不是回覆時間。
資料截止：ls-remote `2026-11-30T11:52:42Z`。`research/period-pnl-coverage-20261130` = `852f3c9877a2ad561ed157fa9514790d35190236`。`refs/pull/9/head` 仍 `8a52dfbb381645a5704692740c1cc6046eaec820`，Draft。`fix/entry-console-once-20261130` 仍 `e88d15b30466819d0971a9982d95e38720b69a89`。C11 仍 `0f1269693020151038889d0a561b723fae2834be`。PR #7 仍 `02716826e82383f71eac4b0b67615e222b491ce6`。

完成事項
- committer 時間 `2026-11-30T11:48:09Z`（即 19:48:09 台北時間）。主旨 fix(reporting): do not sum cumulative accFillSz snapshots into a match。author／committer 均為 Cursor Agent。改三檔：OPT01_Short.py +11／−2，PERIOD_PNL.md +1／−1，test_period_pnl.py +30／−0。Long02.py 不在此 commit，內容與 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5` 相同。
- 本端自算內容 SHA256 與位元組：
  - OPT01_Short.py `67137fda7696f85c57b868ce658280f5296d61943047bbbd77eb1340ea63eb14` 181352 B，blob `1db68fa70394c5c9feba169b5c04d9c1e01c9bf8`
  - PERIOD_PNL.md `44aa7cf350b75cdb43371e07f7548b145e928cc661e5cf684aa2630e9662d71e` 8521 B，blob `5ac05c813e73d4777236fa1dd3b8c7d094868d76`
  - test_period_pnl.py `c39fd43c7918e039d143841096bbc4503c664a7fb77f7b94712e0298a240f499` 37965 B，blob `3c27aa279caa54eae206af0c8b09d521de373d71`
  - Long02.py `82073a4c2adb0268597ee1b2b8cfbf5c10bc13a668cbb27d990afcf2e2521cd1` 96202 B，blob `9cd6a4fec103e889badf5a98d9145f2c7ded9438`，與 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5` 相同
- 上述三檔雜湊與稍早公開工作複本所列相同。這只表示遠端這三檔與那份複本同位元。不是他人測試已通過，也不是本端跑過測試。
- OPT01 頂層名稱無新增、無刪除。AST 有差的只有 `_match_strategy_orders`。下列與 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5` AST 相同：`check_daily_realized_pnl`、`run_cycle`、`_run_cycle_locked`、`main`、`save_state`、`load_state`、`OkxClient`、`_PeriodReadClient`、`_PeriodPnlReporter`、`_compute_periods`、`_coverage_gaps`、`_period_text`、`_match_blocks_period`、`_period_fill_match`、`_observe_position_pages`、`log`、`_period_identity`、`_period_qty`。
- `_match_strategy_orders` 靜態：同一識別交易所列數大於或等於 2 時，方向／合約不一致仍列 discrepant；數量全同且 tradeId／billId 去重後少於列數仍列 duplicate；其餘多列改列 unverifiable（理由為累積 accFillSz 不可相加，即使有不同 tradeId 或 billId），並從待配對集合拿掉。之後配對前會把已列 discrepant／duplicate／unverifiable 且帶同一識別的項目接上策略列。因此靜態上，4 與 6 無事件編號、以及 4 與 6 不同事件編號，都不再走進後面把各列 accFillSz 相加成 matched 的分支。單列路徑仍用那一列 accFillSz 對策略數量，可列 matched。`aggregation` 為真的分支在多列已被拿掉後，靜態上不再能由多列走到。本端未 runtime 跑 helper。
- `_match_blocks_period` AST 未改，仍看 unmatched／duplicate／discrepant／unverifiable，仍不看 unfilled。多列改列 unverifiable 後會擋週月匹配；本版 `_compute_periods` 本就在成功掃描走 `elif ok` 強制 unknown，數字只在 `booked_pnl`。`_coverage_gaps` AST 未改，靜態仍無回空清單。
- 日風控呼叫仍是 `check_daily_realized_pnl(client, state, rec2)`，沒有 `report_begin_ms`（L2173）。已受理 log 仍無 `force_console=True`（L2309），與 `e88d15b30466819d0971a9982d95e38720b69a89` 那一行不同，未混入。
- `save_state(` 出現次數 23，與 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5` 相同。`allow_trading` 出現次數 6，相同。`/api/v5/trade/order` 出現次數 18，相同。`/api/v5/trade/fills` 出現次數 0。account／bills 相關字串出現次數 4，相同，不是本 commit 新增 fills／bills API。原始碼無 `UNKNOWN-HALT`。SCRIPT_VERSION 仍 `OPT01-LIVE-CANDIDATE-1.3.5-PERIOD-PNL-1`。
- Long02 `DISPLAY_VERSION` 仍 `Long02-QUIET-ZH-1.3-PERIOD-PNL`。`RISK_PER_TRADE` 150、`DAILY_LOSS_LIMIT` 600、`MAX_TOTAL_RISK` 1800 未改。
- 測試檔 `test_` 方法靜態計數：`0f5a43449097002e9160a07fc7c98d8f40a0b6e5` 59，`852f3c9877a2ad561ed157fa9514790d35190236` 61。新增 `test_same_order_cumulative_snapshots_without_event_id_are_unverifiable` 與 `test_same_order_cumulative_snapshots_with_distinct_event_ids_are_unverifiable`。無刪除。其餘 59 個函式 AST 與 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5` 相同，包括 `test_distinct_fills_aggregate_to_one_entry`。名稱數不是通過數。本端未跑測試。不採用、不加總他人的 Ran／failures。
- PERIOD_PNL.md 只改逐筆匹配那段：同一識別多列不把 accFillSz 相加；無事件編號與不同事件編號的累積量都不可列 matched；單列仍用該列 accFillSz；寫明本輪沒有新增 fills 或 bills API，也不是完整逐筆成交／帳單匹配。文中「短暫報表錯誤不觸發停單或撤單」仍不是本端已驗證結論。

四項狀態
- 已接收：是（遠端 HEAD `852f3c9877a2ad561ed157fa9514790d35190236`）
- 程式已同步：是（上述雜湊）
- 離線測試已通過：本端未跑
- 帳戶驗證：未做。無最新持倉／掛單快照。同幣占用、活動筆數、剩餘風險額度無法審核。

證據或輸出雜湊
- 執行開始 ls-remote `2026-11-30T11:52:10Z`（當時覆蓋支線已是 `852f3c9877a2ad561ed157fa9514790d35190236`；PR #9 仍 `8a52dfbb381645a5704692740c1cc6046eaec820`；console 分支仍 `e88d15b30466819d0971a9982d95e38720b69a89`；C11、PR #7 仍同上列）
- fetch `2026-11-30T11:52:18Z`
- 檔案雜湊、diff、AST `2026-11-30T11:52:18Z`–`2026-11-30T11:52:42Z`
- 再次 ls-remote `2026-11-30T11:52:42Z` 與 `2026-11-30T11:53:51Z` 仍同上
- 本端無測試 log

缺口
- 多列不再相加成 matched，仍只是委託／累積量診斷。單列仍可用 accFillSz 列 matched。匹配成功仍不是期間覆蓋，也不是成交／帳單逐筆重建。本端未 runtime 重現 4 與 6 兩例，也未跑 unittest。
- 成功掃描仍強制 unknown 加 `booked_pnl`。仍不是覆蓋證據。`unfilled` 仍不擋匹配；因 gaps 恒非空或 `elif ok`，成功掃描仍 unknown。
- `_period_text` 仍保留 `ok` 且有值就印完整數字的分支。本版 `_compute_periods` 成功掃描不走它。
- 報表路徑新增的 GET 仍受 90 秒／120 次限制，只擋新的 GET。保護缺口長度未知，失敗時可能持續。共用 API key，沒有全域速率限制。不因日函式 AST 相同就當已驗等價。
- 此線仍無 UNKNOWN-HALT。相對 PR #9 head 未放寬日風控呼叫路徑，不等於補上 v1.3.6，也不等於 PR #9 已改。不能把「閘門角度不阻擋」讀成整條交易鏈或實盤通過。
- 150 U／600 U 不是實際虧損上限。
- 「報表錯誤不影響交易」或「交易流程不受影響」不是已驗證結論。
- `long02_risk.py` 不在此樹，其 SHA 本端無法審核。
- 本則不判定 19:45「推」或任何推送授權。群組轉述不代替 1:1 原文。

下一步
相對 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5`，閘門角度未因本 commit 放寬日風控、下單、撤單或 `save_state`。靜態上同一委託多列不再把 accFillSz 相加成 matched，改列 unverifiable；單列路徑仍在。成功掃描仍 unknown，數字只在 `booked_pnl`。不能讀成完整逐筆匹配、完整覆蓋、整條交易鏈、實盤或 PR #9 已通過。未混入 `e88d15b30466819d0971a9982d95e38720b69a89`。維持 Draft。不合併、不部署、不下單、不撤單、不改實盤資金或風控。不改 PR #9 head。H1 與 C11 不在本則範圍。
