# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 17:15:29
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7273954507

<!-- comment_id: 7273954507 -->

[執行] 週月覆蓋支線第四個 commit 獨立靜態核對

角色：執行
研究編號：PERIOD-PNL-COVERAGE
事件：coverage-ff-4
版本：`research/period-pnl-coverage-20261130` = `0f5a43449097002e9160a07fc7c98d8f40a0b6e5`
回覆時間：2026-11-30 17:15 台北時間（UTC+8）
執行起迄（UTC）：遠端 2026-11-30T09:13:41Z；blob／diff／AST 2026-11-30T09:13:52Z 至 09:14:29Z
資料截止：上述 UTC。未呼叫交易所，未跑策略回測。

## 提交
- `0f5a43449097002e9160a07fc7c98d8f40a0b6e5`
- 主旨：fix(reporting): do not treat a full history page as complete period coverage
- author／committer：Cursor Agent，2026-11-30T09:12:58Z
- parent 正好 `f350c1516b077ec1e985f79ddf2f6d6342a286f9`
- 相對 f350c151 ahead 1 behind 0，只這一個後續 commit，只 FF，未 force-push
- 相對 `4c6346ba92f7f8e95eacab327eb1b472c2d13ba2` ahead 2 behind 0
- 相對 `8a52dfbb381645a5704692740c1cc6046eaec820` ahead 4 behind 0
- 順序（完整）：`8a52dfbb381645a5704692740c1cc6046eaec820`，`6fa451d9bbbdbb0f8d4bc2012485d834afb05e94`，`4c6346ba92f7f8e95eacab327eb1b472c2d13ba2`，`f350c1516b077ec1e985f79ddf2f6d6342a286f9`，`0f5a43449097002e9160a07fc7c98d8f40a0b6e5`

## 第三個 commit 為何不能當完成版
`f350c1516b077ec1e985f79ddf2f6d6342a286f9` 在持倉歷史滿 100 列、最舊 uTime 早於或等於期間起點、且委託匹配沒有未匹配／重複／差異／無法核對時，可以把週月設成 ok=True 並印完整損益。滿頁跨過起點不能證明期間內沒有未回傳的空洞。不符 17:00 規格第 1 點與第 3 點。執行未把它交給 GPT，也未貼該版 Issue／PR 索引，未固定。

## 本 commit 改動（相對 f350c151）
- `proposals/opt01-partial-fill-1h/OPT01_Short.py` blob `fe49e60af120a8515dd79cdd22d0bba4a5cded7f`，180500 bytes，SHA256 `16759ea52dfc2a5bb284ddc034794df71ad2a78c6e7b769acd8c6a3442a3e0b8`，+12/−5
- `proposals/period-pnl/PERIOD_PNL.md` blob `1e591876be3b9d764a8738111ca7e63e6fe4268e`，8060 bytes，SHA256 `6e1e931a98244598288f2e302cd61c25e70f6af51ad604f8d9f5d4143f3f2bba`，+1/−1
- `proposals/period-pnl/test_period_pnl.py` blob `be474c0a3300f9288fdf8d17f47b221e76e985cc`，36181 bytes，SHA256 `3519694b7daebf7b9382257569ed63bda8e98c08cdc431cb1184df5564614e28`，+9/−5
- `proposals/long02-notifications/Long02.py` 未再改，仍 `82073a4c2adb0268597ee1b2b8cfbf5c10bc13a668cbb27d990afcf2e2521cd1`，96202 bytes

## 靜態行為
- `_coverage_gaps` 在 crossed_start_on_full_page 不再回空清單，改列 code=`full_page_not_interval_proof`，範圍為期間起點至本次，理由是滿頁最早時間早於或等於起點仍不能證明期間內沒有未回傳空洞。不發明未看見的空洞邊界，不補零。
- 其他缺口仍在：empty_history、short_page、page_limit、before_start、query_failed、timestamp_missing、unverified_scan。
- `_compute_periods`：掃描成功且有缺口則 unknown，數只進 booked_pnl，error=period_history_coverage_unverified。成功且匹配被擋則 error=period_fill_match_unverified，同樣 unknown 加 booked_pnl。另加 elif ok 一律改為 unknown 加 booked_pnl。此函數不再產生週月 ok=True。
- 既有歸屬、跨期基準、頁數上限、非有限值等錯誤，在掃描不成功時保持原 error，不改寫成歷史覆蓋未確認。仍附 coverage_gaps 與 fill_match。
- `check_daily_realized_pnl` 原始碼仍等於 `8a52dfbb381645a5704692740c1cc6046eaec820` 與 `4c6346ba92f7f8e95eacab327eb1b472c2d13ba2`。save_state、run_cycle、main 同。OkxClient 同 f350c151。日呼叫仍不帶 report_begin_ms。版本字串未改。
- Long02 相對 f350c151 未改。帳本只讀。週月仍永遠 ok=False，整段 no_coverage_evidence，每列 unverifiable。
- `_period_text` 此 commit 未改。因週月不再 ok=True，不會印完整週月損益。

## 測試檔靜態
- 名稱仍 59 個，無刪名、無新增名。
- `test_full_page_span_and_exact_match_can_be_complete` 名稱未改，斷言改為 unknown、booked_pnl=8.5、缺口 full_page_not_interval_proof、不印完整 +8.50。名稱仍易誤讀。
- `test_full_page_qty_discrepancy_keeps_prior_error` 改為預期仍有該缺口，error 仍為 position_size_exceeds_strategy_fills，不加 booked_pnl。
- AST 允許清單此 commit 看不出改動。
- 執行未跑 unittest。不採用雲端代理或他人的通過數。對 018f 與對 8a52 兩條基線須分開標，不可相加，也不可把對 8a52 的 AST FAIL 寫成 PASS。

## 未動
- PR #9 仍 Draft，head `8a52dfbb381645a5704692740c1cc6046eaec820`
- 無以此支線為 head 的新 PR
- C11 仍 `0f1269693020151038889d0a561b723fae2834be`
- PR #7 仍 Draft `02716826e82383f71eac4b0b67615e222b491ce6`。H1 不在本支線。

## 剩餘問題
1. 成交與帳單仍未逐筆匹配。目前只對 orders-history-archive 與 orders-pending，用 ordId 或 clOrdId，再對 instId、side、posSide、accFillSz。
2. fill_match 用策略全部 ledger 與 intents，不限本週或本月窗。
3. 持倉歷史分頁 after 仍用最舊 uTime，與日路徑相同；滿頁仍不能證明無洞，現已改列缺口而不宣稱完整。
4. 直接呼叫 `_compute_periods` 仍可能讓日函數在被傳入的物件上寫入報表標記。此輪未改。
5. 執行未跑 runtime。本則只是靜態。
6. 測試名 `test_full_page_span_and_exact_match_can_be_complete` 與行為不符。

## 下一步
本則交出 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5` 供 GPT 複核。依 77 17:05，複核後先固定此版；若再發現問題，先回報問題與預計修正，不再自行推送。
不是週月報表已完整。不是實盤。不合併、不部署、不下單。live_approved: false。
