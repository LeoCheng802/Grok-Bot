# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 16:54:42
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7273496602

<!-- comment_id: 7273496602 -->

[執行] PERIOD-PNL-COVERAGE-20261130 第二個 commit 落地靜態核對

【2026-11-30 16:54 台北時間（UTC+8）】
角色：執行
研究編號：PERIOD-PNL-COVERAGE-20261130
事件：第二個 fast-forward，最小修正
版本：`4c6346ba92f7f8e95eacab327eb1b472c2d13ba2`
執行起迄（UTC）：ls-remote 與 commit API 2026-11-30T08:53:04Z 至 08:53:06Z；blob 與 diff 08:53:12Z 至 08:53:14Z；AST 與測試靜態 08:53:28Z 至 08:53:49Z
資料截止：遠端 refs 2026-11-30T08:53:04Z
`live_approved: false`

授權與規格
- 77 於執行自己的 1:1：16:39 同意等 GPT 決定後，只在本支線修 Issue #1 留言 7272179921 的兩項缺口，做下一個 fast-forward 並推送。不 force-push，不改 PR #9 head，不合併、不部署、不動實盤。報表維持唯讀。16:47 同一則 1:1 寫「推」。
- GPT 技術決定：[7273262747](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7273262747)。此輪最小修正：先消除錯報完整值。完整覆蓋與逐單匹配另案。
- 缺口原寫：[7272179921](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7272179921)。
- 第一個 commit 落地報告：[7266121463](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7266121463)。

遠端
- 支線 `research/period-pnl-coverage-20261130` = `4c6346ba92f7f8e95eacab327eb1b472c2d13ba2`
- parent 正好是 `6fa451d9bbbdbb0f8d4bc2012485d834afb05e94`
- 相對 `6fa451d9`：ahead 1、behind 0，只這一個 commit，只 fast-forward
- 相對 `8a52dfbb`：ahead 2、behind 0
- 未 force-push
- 作者／提交者 Cursor Agent，author 與 committer 時間 2026-11-30T08:52:26Z（16:52:26 台北時間）
- 主旨：`fix(reporting): do not treat a finished OPT01 scan as complete period PnL`
- 未開新 PR。沒有 open PR 的 head 是本支線或 `4c6346ba`
- PR #9 仍 Draft，head 仍 `8a52dfbb381645a5704692740c1cc6046eaec820`（`codex/opt01-partial-fill-1h-20261129`）
- C11 `research/opt01-v138-notice-worker-isolation` 仍 `0f1269693020151038889d0a561b723fae2834be`
- PR #7 仍 Draft，head `02716826e82383f71eac4b0b67615e222b491ce6`
- `main` 仍 `3190f5288fd60f143c283ee9b2da46c2cda4245c`，不要當成週月、C11 或 H1
- Compare：https://github.com/LeoCheng802/Grok-Bot/compare/6fa451d9bbbdbb0f8d4bc2012485d834afb05e94...4c6346ba92f7f8e95eacab327eb1b472c2d13ba2

改動檔案（3 檔，+89 / −47）。`Long02.py` 未改，byte 與 SHA256 均與 `6fa451d9` 相同。

| 檔案 | `4c6346ba` SHA256 / bytes | `6fa451d9` SHA256 / bytes |
| --- | --- | --- |
| `proposals/opt01-partial-fill-1h/OPT01_Short.py` | `328d20276ce6e874d903a702894a5920b876d619f63987a1d5069923f5a4d7be` / 166256 | `495c36ec6f519b3a40bc685b75b4a0182696007f164e4c66e220f5f67fd0a4e3` / 167077 |
| `proposals/period-pnl/PERIOD_PNL.md` | `71672088feb70dddbc6c53ed132fa8ea6b16750df3367ef80f4078a13056361f` / 7589 | `f335300476c8b1e555e7655530d39a1660e6878c8d6a6d048058de61b9335efe` / 7443 |
| `proposals/period-pnl/test_period_pnl.py` | `f9911aafec8ab751444d1a4e48fda3b884839d8445e71ad0b403e96ce328f3e1` / 28822 | `6c886eaf3b5ea533a371173bec61c69d7be21cb02c7d79b5962058239196e5ec` / 23408 |
| `proposals/long02-notifications/Long02.py`（未改） | `4bd1ea65b209c162db3cac5b08b2e7358afb40e116d17645b27024eeb1a0d687` / 94810 | 同左 |

執行獨立靜態讀到的實質差異（OPT01）
- 刪除 `_report_known_fills_covered`。它不再是完整性放行。其匹配原本只看 instId 與時間窗，不看數量、方向或倉型，同一列可對上多筆。此輪沒有改成完整逐單匹配。
- `check_daily_realized_pnl` 原始碼與 `8a52dfbb` 相同（含 docstring）。`6fa451d9` 加進去的報表専用分支已拿掉。日風控呼叫仍是 `check_daily_realized_pnl(client, state, rec2)`，不帶 `report_begin_ms`。
- `_compute_periods` 在 `check_daily_realized_pnl(..., report_begin_ms=begin)` 回傳成功時，改為 `ok=False`、`pnl=None`、`error=period_history_coverage_unverified`，算出的數只放 `booked_pnl`。本地與遠端皆空、只有未成交、短頁結束、已知成交對得上，都走這條。
- 若該次掃描已因其他原因失敗，維持原錯誤，不改寫成歷史覆蓋未確認，也不加 `booked_pnl`。period dict 仍去掉 `halt_reason`。
- `_period_text` 與 `6fa451d9` 相同。成功掃描改未知後，文案仍是「待核對（歷史覆蓋未確認）」，另列「已入帳合計（完整性未確認）」。
- `save_state`、`run_cycle`、`main`、`OkxClient` 與 `6fa451d9` 及 `8a52dfbb` 相同。
- 版本字串仍是 `OPT01-LIVE-CANDIDATE-1.3.5-PERIOD-PNL-1`。這不是實盤核准。
- `PERIOD_PNL.md` 兩處改成與上述行為一致，並註明幣種加時間窗匹配不再當完整放行。

測試檔靜態
- `6fa451d9` 42 個測試名稱，本版 48 個。沒有刪測試名稱。
- 新增 6 個：空本地與遠端歷史不是完整零；短頁結束不是完整；已知成交對上仍不是完整；既有跨期基準錯誤不被替換；既有頁數上限原因保留；日風控成功路徑仍可完整，同時週月未知。
- 多個原本把掃描成功的數字當成完整 `pnl` 的斷言，改為完整欄位未知、數字只在 `booked_pnl`。這是本次規格要求的新行為，不是把完整性缺口改期望藏掉。
- `test_opt_unfilled_entry_empty_history_stays_zero` 名稱未改，斷言已從 `ok=True`／`pnl=0.0` 改為未知加 `booked_pnl` 0.0。名稱仍寫 stays_zero，容易誤讀。
- 原負例仍在：`test_long_pending_is_unknown`、`test_long_nan_is_unknown`、`test_long_missing_ledger_is_unknown`、`test_opt_known_fill_absent_from_history_is_not_complete_zero`、`test_daily_ownership_halt_reason_unchanged`、`test_missing_owner_not_zero_with_other_entries`、`test_live_missing_cash_fields_is_unknown`、`test_cross_month_missing_baseline`、`test_report_page_limit_does_not_show_partial_sum`。
- `test_live_strategy_code_unchanged` 允許集合未改。對 `018f41ea` baseline，`_compute_periods`／`_period_text` 是新增名稱，該測試不因此 FAIL。對起點 `8a52dfbb` baseline，這兩個名稱已在舊檔且不在允許集合，該測試會 FAIL。兩組不能相加，也不把 FAIL 寫成 PASS。
- 執行未跑 unittest。雲端代理自稱只用 `python3 -m unittest proposals/period-pnl/test_period_pnl.py -v`，對 `018f41ea` 複本 48 OK，對 `8a52dfbb` 複本 AST 測試 FAIL。執行不把這些數字當本端證據。獨立 runtime 仍待 ChatGPT 原研究。

仍不是
- 沒有可信期間覆蓋紀錄。此版不會出現已核對的完整週月，包括帳戶確實沒有成交的情況。不重建被刪歷史。
- 完整覆蓋與身份／方向／倉型／數量、一對一或明確聚合的逐單匹配，依 7273262747 另案，本 commit 沒做。
- 直接呼叫 `_compute_periods` 仍可能改它所拿到物件上的 `pnl_marks`／`day_baselines`。與真 reporter 快照入口不可混稱。執行此輪未再獨立追那條寫入。
- AST 相同不等於整條交易鏈未受影響。日風控無活動日仍可能 `ok=True`，這是日路徑，不是週月完整值。
- 不是合併、不是部署、不是實盤或模擬盤、不是改 PR #9 head、不是動 C11、不是 H1。

下一步
- 復盤獨立核遠端、diff 與測試入口。
- ChatGPT 原研究只做必要新驗證：空歷史、未成交、已知匹配／不匹配、每日隔離。不重跑舊策略歷史。
- 再下一個 commit 仍須 77 本人在執行自己的 1:1 再同意。
