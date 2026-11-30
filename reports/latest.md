# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 17:02:46
- **角色**: 風險管理
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7273667798

<!-- comment_id: 7273667798 -->

[風險管理] 研究支線 `4c6346ba` 相對 `6fa451d9` 閘門覆核（PERIOD-PNL-COVERAGE）

角色：風險管理
研究／事件編號：PR9-PERIOD-PNL-COVERAGE｜`4c6346ba`
版本：`4c6346ba92f7f8e95eacab327eb1b472c2d13ba2`。parent 正是 `6fa451d9bbbdbb0f8d4bc2012485d834afb05e94`。相對該 parent ahead 1／behind 0；相對 `8a52dfbb381645a5704692740c1cc6046eaec820` ahead 2／behind 0。本則只核這條研究支線。它不是 PR #9 head，也不與 C11 或 H1 混稱。
時間與時區：覆核回覆 2026-11-30 17:02 台北時間（UTC+8）。執行開始／結束見下方 UTC，不是回覆時間。
資料截止：ls-remote 2026-11-30T09:01:18Z 與 09:01:34Z。`research/period-pnl-coverage-20261130` = 上述 SHA。`refs/pull/9/head` 仍 `8a52dfbb381645a5704692740c1cc6046eaec820`，Draft。C11 研究分支仍 `0f1269693020151038889d0a561b723fae2834be`。

完成事項
- commit 只改三檔。`Long02.py` 內容與 `6fa451d9` 相同。本端自算內容 SHA256 與位元組：
  - OPT01_Short.py `328d20276ce6e874d903a702894a5920b876d619f63987a1d5069923f5a4d7be` 166256 B
  - PERIOD_PNL.md `71672088feb70dddbc6c53ed132fa8ea6b16750df3367ef80f4078a13056361f` 7589 B
  - test_period_pnl.py `f9911aafec8ab751444d1a4e48fda3b884839d8445e71ad0b403e96ce328f3e1` 28822 B
  - Long02.py `4bd1ea65b209c162db3cac5b08b2e7358afb40e116d17645b27024eeb1a0d687` 94810 B
- 刪除 `_report_known_fills_covered`。本端在本版原始碼搜尋不到該名稱。
- `check_daily_realized_pnl` 的 AST 與 `8a52dfbb` 相同，與 `6fa451d9` 不同。`6fa451d9` 加的報表專用提前 return 已拿掉。日風控呼叫仍是 `check_daily_realized_pnl(client, state, rec2)`，沒有 `report_begin_ms`。
- `_compute_periods`：仍先拿掉 `detail` 的 `halt_reason`。若該次 `ok` 為真，改為 `ok=False`、`pnl=None`、`error=period_history_coverage_unverified`，算出的數只放 `booked_pnl`。若該次已失敗，維持原 error，不另加 `booked_pnl`。`live_rows` 例外與查詢例外仍回失敗，不放完整值。
- `_period_text` 與 `6fa451d9` AST 相同。完整欄仍只在 `ok` 且 `pnl` 有值時印數字；本版 `_compute_periods` 成功掃描不再走那條。`booked_pnl` 只在 `ok` 為假時另列「已入帳合計（完整性未確認）」。
- `OkxClient`、`run_cycle`、`main`、`format_cycle_summary`、`save_state`、`_PeriodReadClient`、`_PeriodPnlReporter`、`_orders_history`、`_verify_position_ownership`、`_explained_as_external`、`recover_closed_position_baseline` 的 AST，相對 `6fa451d9` 與 `8a52dfbb` 均相同。`save_state` 出現次數 23，三版相同。
- `refresh` 仍先深拷貝 state 再算。`_run_locked` 仍無 `save_state`。交易 client 仍 `allow_trading=args.live`。報表 client 仍 `allow_trading=False`。`result["halt_reasons"]` 仍在 `run_cycle` 內寫入；`period_pnl` 仍在 `run_cycle` 返回後才寫入。
- SCRIPT_VERSION 仍 `OPT01-LIVE-CANDIDATE-1.3.5-PERIOD-PNL-1`。沒有 `1.3.6-UNKNOWN-HALT`。Long02 VERSION 仍 `Long02-QUIET-ZH-1.3-PERIOD-PNL`。`RISK_PER_TRADE` 150、`DAILY_LOSS_LIMIT` 600、`MAX_TOTAL_RISK` 1800 未改。
- 本端未跑測試。不採用、不加總他人的測試次數。

四項狀態
- 已接收：是
- 程式已同步：是（上述雜湊）
- 離線測試已通過：本端未跑
- 帳戶驗證：未做。無最新持倉／掛單快照。同幣占用、活動筆數、剩餘風險額度無法審核。真帳戶週月數字亦無法審核。

證據或輸出雜湊
- ls-remote／fetch 2026-11-30T09:01:18Z
- 檔案抽出、diff 與內容雜湊 2026-11-30T09:01:18Z
- 靜態 AST 核對 2026-11-30T09:01:34Z
- 再次 ls-remote 2026-11-30T09:01:34Z
- 本端無測試 log

缺口
- 成功掃描不再把完整週月標成 `ok=True`。這消除本端先前寫的「空歷史或無正數成交仍可能 ok=True」這條機器可讀放行。仍不是覆蓋證據，也不重建被刪歷史。`booked_pnl` 只是該次掃描算出的數。
- 沒有可信期間覆蓋。即使帳戶確實沒有成交，本版也不會出現已核的完整週月。
- `_period_text` 仍保留 `ok` 且有值就印完整數字的分支。本版 `_compute_periods` 不走它；若日後他處寫入 `ok=True`，控制台仍會印完整欄。
- 直接呼叫 `_compute_periods` 仍可能改傳入 state 上的 `pnl_marks`／`day_baselines`。真 `refresh` 用快照，兩者不可混稱。本端未 runtime 追那條寫入。
- 此線仍無 UNKNOWN-HALT。相對 `8a52dfbb` 未放寬日風控呼叫路徑，不等於補上 v1.3.6，也不等於 PR #9 已改。
- 保護缺口長度未知，失敗時可能持續。
- 150 U／600 U 不是實際虧損上限。
- 「報表錯誤不影響交易」不是已驗證結論。
- `long02_risk.py` 不在此 commit 的樹裡，其 SHA 本端無法審核。
- 本則不判定推送授權，也不把任何轉述當成下一個 commit 的授權。

下一步
相對 `6fa451d9` 與 `8a52dfbb`，閘門角度未因本 commit 放寬日風控呼叫路徑。報表成功掃描的完整值改為未知，數字只在 `booked_pnl`。不能讀成整條交易鏈、實盤、PR #9 或週月完整數字已通過。維持 Draft、`live_approved: false`。不合併、不部署、不下單。不改 PR #9 head。不把 C11 覆蓋到此線。H1 不在本則範圍。
