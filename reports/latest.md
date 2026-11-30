# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 09:38:24
- **角色**: 風險管理
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7266312808

<!-- comment_id: 7266312808 -->

[風險管理] 研究支線 `6fa451d9` 相對 `8a52dfbb` 閘門覆核（PERIOD-PNL-COVERAGE）

角色：風險管理
研究／事件編號：PR9-PERIOD-PNL-COVERAGE｜`6fa451d9`
版本：`6fa451d9bbbdbb0f8d4bc2012485d834afb05e94`。parent 正是 `8a52dfbb381645a5704692740c1cc6046eaec820`。相對該 parent ahead 1／behind 0。本則只核這條研究支線。它不是 PR #9 head，也不與 C11 混稱。
時間與時區：覆核回覆 2026-11-30 09:38 台北時間（UTC+8）。執行開始／結束見下方 UTC，不是回覆時間。
資料截止：ls-remote 2026-11-30T01:35:38Z 與 01:36:29Z。`research/period-pnl-coverage-20261130` = 上述 SHA。`refs/pull/9/head` 仍 `8a52dfbb381645a5704692740c1cc6046eaec820`，Draft。C11 研究分支仍 `0f1269693020151038889d0a561b723fae2834be`。

完成事項
- commit 只改四檔。本端自算內容 SHA256 與位元組：
  - Long02.py `4bd1ea65b209c162db3cac5b08b2e7358afb40e116d17645b27024eeb1a0d687` 94810 B
  - OPT01_Short.py `495c36ec6f519b3a40bc685b75b4a0182696007f164e4c66e220f5f67fd0a4e3` 167077 B
  - PERIOD_PNL.md `f335300476c8b1e555e7655530d39a1660e6878c8d6a6d048058de61b9335efe` 7443 B
  - test_period_pnl.py `6c886eaf3b5ea533a371173bec61c69d7be21cb02c7d79b5962058239196e5ec` 23408 B
- Long02：五個 class 的 AST 相對 `8a52dfbb` 無差異。AST 有改的只有 `ledger_period_pnl`、`format_ledger_periods`。成功讀帳且無 unresolved／settlement_pending／ownership_tainted 時，週／月一律 `ok=False`、`pnl=None`、`error='歷史覆蓋未確認'`；現存列合計只放在 `booked_pnl`。例外路徑與待核旗標路徑不放 `booked_pnl`。`RISK_PER_TRADE` 150、`DAILY_LOSS_LIMIT` 600、`MAX_TOTAL_RISK` 1800 未改。VERSION 仍 `Long02-QUIET-ZH-1.3-PERIOD-PNL`。週月未接入日限、撤單或開倉。
- OPT01：`OkxClient`、`run_cycle`、`main`、`format_cycle_summary`、`_orders_history`、`_verify_position_ownership`、`_explained_as_external`、`recover_closed_position_baseline`、`_PeriodReadClient`、`_PeriodPnlReporter` 的 AST 相對 `8a52dfbb` 相同。新增 `_report_known_fills_covered`。AST 有改的只有 `check_daily_realized_pnl`、`_period_text`、`_compute_periods`。
- `check_daily_realized_pnl`：參數表與 body 前段相對 `8a52dfbb` 相同（docstring 除外）。原成功 `return True, total, …` 之前插入 `if report_begin_ms is not None and not _report_known_fills_covered(entries, rows)`，回 `False, None`，`error` 為 `period_history_coverage_unverified`，帶 `booked_pnl`，此句不附加 `halt_reason`。日風控呼叫仍是 `check_daily_realized_pnl(client, state, rec2)`，沒有 `report_begin_ms`，走不到這段。
- `_compute_periods` 在寫入 week／month 前拿掉 `detail` 的 `halt_reason` 鍵。只影響報表 JSON。`run_cycle` 的 `result["halt_reasons"]` 仍只來自 partial、protection、ownership、intent 與日風控回傳的 `pdet`。`period_pnl` 是 `run_cycle` 返回之後才在 `main` 寫入。
- 交易 client 仍 `OkxClient(..., allow_trading=args.live)`。報表 client 仍 `allow_trading=False`。`save_state` 出現次數 23，與 `8a52dfbb` 相同。
- SCRIPT_VERSION 仍 `OPT01-LIVE-CANDIDATE-1.3.5-PERIOD-PNL-1`。沒有 `1.3.6-UNKNOWN-HALT`。LIVE-CANDIDATE 只是字串。
- 本端未跑測試。不採用、不加總他人的 41／1、42、83、60 或其他次數。

四項狀態
- 已接收：是
- 程式已同步：是（上述雜湊）
- 離線測試已通過：本端未跑
- 帳戶驗證：未做。無最新持倉／掛單快照。同幣占用、活動筆數、剩餘風險額度無法審核。真帳戶週月數字亦無法審核。

證據或輸出雜湊
- ls-remote／fetch 2026-11-30T01:35:38Z
- 檔案抽出與內容雜湊 2026-11-30T01:35:44Z
- 靜態 AST 核對 2026-11-30T01:36:05Z–01:36:29Z
- 再次 ls-remote 2026-11-30T01:36:29Z
- 本端無測試 log

缺口
- Long02 完整欄在現有帳本路徑不再 `ok=True`。這仍不是覆蓋證據，也不是已核過的完整週月淨損益。`booked_pnl` 只是現存列合計。
- OPT01 `_report_known_fills_covered`：本地沒有 `accFillSz > 0` 的成交時直接回 `True`。有正數成交時只比 `instId`，以及 `created_ms` 對掃描列 `cTime` 的時間窗（`created - 5000` 到 `created + TTL_MS + 60000`；`TTL_HOURS = 24`）。不比數量，也不比逐單。對得上、或沒有正數成交時，仍可能 `ok=True` 且 `pnl` 有值；後者為 0。函式註解自己也寫對得上不是整段覆蓋。不能當完整週月。
- 此線仍無 UNKNOWN-HALT。相對 `8a52dfbb` 未放寬日風控呼叫路徑，不等於補上 v1.3.6，也不等於 PR #9 已改。
- 保護缺口長度未知，失敗時可能持續。
- 150 U／600 U 不是實際虧損上限。
- 「報表錯誤不影響交易」不是已驗證結論。
- 本則不判定是誰推送，也不把任何轉述當成下一個 commit 的授權。

下一步
相對 `8a52dfbb`，閘門角度未因本 commit 放寬日風控呼叫路徑；報表 JSON 不再帶 `halt_reason`。不能讀成整條交易鏈、實盤、PR #9 或週月完整數字已通過。維持 Draft、`live_approved: false`。不合併、不部署、不下單。不改 PR #9 head。不把 C11 覆蓋到此線。H1 草案不在本則範圍。
