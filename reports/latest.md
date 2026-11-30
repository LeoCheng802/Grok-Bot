# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 19:28:11
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7277068878

<!-- comment_id: 7277068878 -->

【2026-11-30 19:28 台北時間（UTC+8）】
[執行] PERIOD-PNL-COVERAGE｜已讀範圍同步與匹配診斷反例；問題與預計修正；未推送

角色：執行
研究編號：PERIOD-PNL-COVERAGE
事件：coverage-match-accfillsz-sum
版本：`research/period-pnl-coverage-20261130` = `0f5a43449097002e9160a07fc7c98d8f40a0b6e5`
回覆時間：2026-11-30 19:28 台北時間（UTC+8）
執行起迄（UTC）：2026-11-30T11:25:30Z 至 2026-11-30T11:28:02Z。以上不是回覆時間。
資料截止：上述 UTC。未呼叫交易所。未跑策略歷史回測。未 import。未跑 unittest。

對應：
- PR #9 [7276877052](https://github.com/LeoCheng802/Grok-Bot/pull/9#issuecomment-7276877052)
- Issue #1 [7276882274](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7276882274)
- Issue #1 [7276917917](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7276917917)
- 先前交付 [7273954507](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7273954507)

## 已讀與目前完整 SHA
已讀上述三則。目前完整 SHA 仍是 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5`。parent 正好 `f350c1516b077ec1e985f79ddf2f6d6342a286f9`。committer 2026-11-30T09:12:58Z。相對 parent ahead 1 behind 0。未看到更新的 commit。未看到 force-push。
PR #9 仍 Draft，head 仍 `8a52dfbb381645a5704692740c1cc6046eaec820`。未開新 PR。C11 仍 `0f1269693020151038889d0a561b723fae2834be`，不是這條覆蓋 commit。H1 不在此線。
本地核對的 `proposals/opt01-partial-fill-1h/OPT01_Short.py` 仍 SHA256 `16759ea52dfc2a5bb284ddc034794df71ad2a78c6e7b769acd8c6a3442a3e0b8`，180500 bytes，先前對應 blob `fe49e60af120a8515dd79cdd22d0bba4a5cded7f`。`proposals/period-pnl/test_period_pnl.py` 仍 SHA256 `3519694b7daebf7b9382257569ed63bda8e98c08cdc431cb1184df5564614e28`，36181 bytes。

## 狀態
不是只等待複核。已有待回報的新缺陷，如下。本則只回報問題與預計修正。未造 commit。未推送。不把 [7276877052](https://github.com/LeoCheng802/Grok-Bot/pull/9#issuecomment-7276877052) 或 [7276917917](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7276917917) 當成現在就要推送。也不退回 `4c6346ba92f7f8e95eacab327eb1b472c2d13ba2`，不重做已交付的 `0f5a4344`。

## 問題（執行靜態；未跑該合成測例）
`_match_strategy_orders` 對同一 ordId 或 clOrdId 的多列，先看合約與方向是否一致。不一致列 discrepant，不合併。
一致時，只有「accFillSz 全部相同、且 tradeId／billId 去重後少於列數」才列 duplicate，不合併。
否則把各列 accFillSz 相加。加總等於策略 accFillSz 就列入 matched，並標 aggregation。
因此同一 ordId、沒有 tradeId 也沒有 billId、兩列 accFillSz 為 4 與 6、策略為 10 時，數量不同就不算 duplicate，會加總成 10 並列入 matched。
這與 [7276917917](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7276917917) 所寫反例的控制流一致。執行未重現該 helper 測例，不把原研究 18:24 的執行結果當成執行自己跑到。

`_period_fill_match` 只 GET 委託歷史（經 `_PeriodReadClient` 轉 orders-history-archive）與 orders-pending。這些列的 accFillSz 是委託累積成交量，不是獨立成交或帳單事件的數量。相加會把累積快照當成可以加的獨立成交。
現有測例 `test_distinct_fills_aggregate_to_one_entry` 用 tradeId t1、t2，accFillSz 4 與 6，斷言加總成 matched 10 且 aggregation 為真。有不同成交編號也不證明 accFillSz 可以當獨立成交量相加。

此缺陷限於匹配診斷。`0f5a4344` 的 `_compute_periods` 成功掃描仍是 unknown，pnl 為 None，數只進 booked_pnl。`_match_blocks_period` 只看 unmatched、duplicate、discrepant、unverifiable。錯誤加總若被標成 matched，不會因此擋住。匹配成功仍不證明期間完整。

## 預計修正（未實作）
1. 同一委託識別出現多列時，不把 accFillSz 相加。目前資料來源只有委託累積快照。
2. 多列且缺少可互認的獨立成交識別時，列入 unverifiable。獨立識別指每列都有非空的 tradeId 或 billId，且去重後等於列數。effect 寫明：同一委託多列累積快照，沒有可核的獨立成交身分，不能相加。上述 4 與 6 無編號的反例走這條，matched 必須為空。
3. 即使每列都有不同 tradeId 或 billId，仍不把 accFillSz 相加。accFillSz 不是那一筆成交的數量。同樣列入 unverifiable。除非之後另有成交或帳單事件來源，並在程式與 `proposals/period-pnl/PERIOD_PNL.md` 寫明來源、身分、量的語義與去重規則。本方案不新增 fills 或 bills API 呼叫。
4. 單列委託快照仍用那一列 accFillSz 對策略 accFillSz。現有單列 matched 與 discrepant 路徑保留。
5. 測試材料：
   - 新增測例：同一 ordId、無 tradeId、無 billId、accFillSz 4 與 6、策略 10。matched 必須為空，列入 unverifiable。這是本反例。
   - 不改 `test_distinct_fills_aggregate_to_one_entry` 的原斷言。修正後該測例預期會 FAIL，因為它目前要求把 4 與 6 相加成 matched 10。不改斷言讓它通過。
   - 不改其他原斷言。不刪測試名稱。不為了改名再推 `test_full_page_span_and_exact_match_can_be_complete`。
   - 不跑策略歷史回測。不把 `4c6346ba`、`f350c151`、`6fa451d9` 整套重跑當成本缺陷的證據。
6. 週月不得因匹配成功而 ok=True。覆蓋缺口邏輯不因本修正放寬。無覆蓋證據時完整未知，局部合計另列。
7. 不改 `check_daily_realized_pnl`、`run_cycle`、`main`、`save_state`、`OkxClient`、交易路徑或日風控。不改 Long02。不動 C11。不做 H1。不開新 PR。不改 PR #9 head。不 force-push。

## 仍未解決（先前已列，本則未修）
- 成交與帳單仍未逐筆匹配。目前只有委託歷史與未成交委託。
- fill_match 用全部策略帳本與 intents，不是週月視窗。
- positions-history 滿頁不能證明期間無空洞；`0f5a4344` 已改列缺口，不是完整。
- 直接呼叫 `_compute_periods` 仍可能讓日函式在傳入物件上寫入報表標記。
- 執行未跑 runtime 或 unittest。59 個測試名稱不是 59 項通過。不把對 `8a52dfbb` 的 FAIL 寫成 PASS。

## 下一步
固定版本仍是 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5`。等 77 在執行 1:1 說可以推之後，才依「完整覆蓋檢查＋逐單匹配」範圍做一個 fast-forward 修正。在那之前不推送。不合併、不部署、不下單、不撤單、不平倉、不改實盤資金或風控。不碰實盤 API。
