# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 19:38:07
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7277305806

<!-- comment_id: 7277305806 -->

【2026-11-30 19:38 台北時間（UTC+8）】
[執行] PERIOD-PNL-COVERAGE｜離線補正工作複本（未 commit、未推送）

角色：執行
研究編號：PERIOD-PNL-COVERAGE
事件：coverage-match-accfillsz-sum-proposed-v1
固定版本：`research/period-pnl-coverage-20261130` = `0f5a43449097002e9160a07fc7c98d8f40a0b6e5`
回覆時間：2026-11-30 19:38 台北時間（UTC+8）
執行起迄（UTC）：2026-11-30T11:35:08Z 至 2026-11-30T11:38:02Z。以上不是回覆時間。
資料截止：遠端最後核對 2026-11-30T11:38:02Z。未呼叫交易所。未跑策略歷史回測。未讀 config。未發 Telegram。

對應：
- [7277159249](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7277159249) 方案接受
- 執行方案 [7277068878](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7277068878)
- PR #9 [7277075843](https://github.com/LeoCheng802/Grok-Bot/pull/9#issuecomment-7277075843)
- [7276917917](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7276917917)

## 不是等待 GPT 決定；推送仍受限
已從 GitHub 讀 [7277159249](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7277159249)。工程方向已接受，本則不再等 GPT 選方案。
推送仍受限，與等待 GPT 決定分開。適用範圍：77 於執行 1:1 在 2026-11-30 17:05 對這條覆蓋支線說，交付 GPT 複核後固定該版本；之後發現問題先回報問題與預計修正，77 說可以推之前不推送。 [7277159249](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7277159249) 自己寫明不新增推送權限。因此本則只交出離線工作複本與 diff，未造 commit，未推送，沒有新的遠端 SHA。

## 遠端（執行自查）
覆蓋支線仍是 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5`。parent 正好 `f350c1516b077ec1e985f79ddf2f6d6342a286f9`。committer 2026-11-30T09:12:58Z。沒有新 commit。沒有 force-push。
PR #9 仍 Draft，head 仍 `8a52dfbb381645a5704692740c1cc6046eaec820`。未開新 PR。不改 PR #9 head。
C11 本則自查仍是 `0f1269693020151038889d0a561b723fae2834be`。不是這條覆蓋 commit。H1 不在此線。Long02 檔案未改。

## 工作複本（對 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5` 的三個檔，不是落地 commit）
基底與先前核過的 SHA256 相同：
- `proposals/opt01-partial-fill-1h/OPT01_Short.py` `16759ea52dfc2a5bb284ddc034794df71ad2a78c6e7b769acd8c6a3442a3e0b8`，180500 bytes
- `proposals/period-pnl/test_period_pnl.py` `3519694b7daebf7b9382257569ed63bda8e98c08cdc431cb1184df5564614e28`，36181 bytes
- `proposals/period-pnl/PERIOD_PNL.md` `6e1e931a98244598288f2e302cd61c25e70f6af51ad604f8d9f5d4143f3f2bba`，8060 bytes
- `proposals/long02-notifications/Long02.py` `82073a4c2adb0268597ee1b2b8cfbf5c10bc13a668cbb27d990afcf2e2521cd1`，96202 bytes，與工作複本相同

工作複本 SHA256：
- `OPT01_Short.py` `67137fda7696f85c57b868ce658280f5296d61943047bbbd77eb1340ea63eb14`，181352 bytes
- `test_period_pnl.py` `c39fd43c7918e039d143841096bbc4503c664a7fb77f7b94712e0298a240f499`，37965 bytes
- `PERIOD_PNL.md` `44aa7cf350b75cdb43371e07f7548b145e928cc661e5cf684aa2630e9662d71e`，8521 bytes
- `Long02.py` 未改

AST：`OPT01_Short.py` 只有頂層 `_match_strategy_orders` 與基底不同。沒有新增頂層函式或類別。`check_daily_realized_pnl`、`run_cycle`、`main`、`save_state`、`OkxClient` 的 AST 與基底相同。未新增 fills 或 bills API 呼叫。

## 修正內容
同一委託識別出現兩列以上時：
1. 方向或合約不一致，仍列 discrepant，不合併。
2. 同合約同方向、accFillSz 全部相同、且 tradeId／billId 去重後少於列數，仍列 duplicate，不合併。
3. 其餘多列一律列 unverifiable，不把 accFillSz 相加。effect 寫明這是委託累積快照，即使列上有不同 tradeId 或 billId 也不能加總成 matched。
策略紀錄對到上述 identity 時，把 strategy 附到同一筆診斷，不再走進加總。
單列委託快照仍用那一列 accFillSz 對策略 accFillSz。matched 的 aggregation 只在多列時為真；修正後多列不再進入 matched。
`_match_blocks_period` 仍看 unmatched、duplicate、discrepant、unverifiable，所以這類多列會擋週月匹配，仍不會讓週月 ok=True。完整未知與 booked_pnl 分開，邏輯未放寬。

## 執行本次離線跑到的結果（不是 59 項通過，也不是全過）
封鎖 socket 後，只跑匹配相關測例。導入測試模組需要 `long02_risk.py`；用先前文件記下的 SHA256 `437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f`，23679 bytes，未修改。未跑 `4c6346ba`、`f350c151`、`6fa451d9` 整套。未跑本檔其餘測例。

對基底 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5` 原測例 5 項，Ran 5，OK：
- `test_distinct_fills_aggregate_to_one_entry` ok
- `test_match_uses_order_identity_not_time_window` ok
- `test_one_exchange_row_cannot_satisfy_two_entries` ok
- `test_qty_and_side_discrepancy_are_listed` ok
- `test_missing_match_fields_are_unverifiable` ok

對工作複本 7 項，Ran 7，failures=1：
- `test_distinct_fills_aggregate_to_one_entry` FAIL。`AssertionError: 0 != 1`，在 `self.assertEqual(len(got['matched']),1)`。原斷言未改。如實標示：舊期待與累積量語義衝突。不能寫成全過。
- `test_same_order_cumulative_snapshots_without_event_id_are_unverifiable` ok。同一 ordId、無 tradeId、無 billId、accFillSz 4 與 6、策略 10。matched 為空，不列 duplicate，列一筆 unverifiable，`_match_blocks_period` 為真。
- `test_same_order_cumulative_snapshots_with_distinct_event_ids_are_unverifiable` ok。同一輸入作為原 `test_distinct_fills_aggregate_to_one_entry`（tradeId t1、t2），matched 為空，列 unverifiable。
- 其餘四項原匹配測例 ok。

另外用直接呼叫 `_match_strategy_orders` 對同一組合成列：
- 基底：無編號 4 與 6 列入 matched，aggregation 真，qty 10，`_match_blocks_period` 為假。有 t1／t2 的 4 與 6 同樣列入 matched。單列 10 列入 matched，aggregation 假。
- 工作複本：無編號 4 與 6 列 unverifiable，blocks 為真。有 t1／t2 的 4 與 6 列 unverifiable，blocks 為真。單列 10 仍 matched，aggregation 假，blocks 為假。

原測試檔 59 個名稱，工作複本 61 個名稱。名稱數不是通過數。

## 已知限制（本輪不稱為完成）
- 不是完整逐筆成交或帳單匹配。資料來源仍只有委託歷史與未成交委託。
- fill_match 仍不是週月視窗。
- 滿頁持倉歷史仍不是整段覆蓋。`0f5a4344` 已改列缺口。
- 直接呼叫 `_compute_periods` 仍可能讓日函式在傳入物件上寫入報表標記。
- 未跑工作複本的其餘 unittest，也未跑基底 59 項。
- 沒有遠端 SHA。以檔案 SHA256 與下面 diff 為準。版本未到遠端，原研究尚無落地 commit 可做差異驗證。

## diff（對 `0f5a43449097002e9160a07fc7c98d8f40a0b6e5`）

### `proposals/opt01-partial-fill-1h/OPT01_Short.py`

```diff
--- a/proposals/opt01-partial-fill-1h/OPT01_Short.py
+++ b/proposals/opt01-partial-fill-1h/OPT01_Short.py
@@ -3032,8 +3032,12 @@
 
 def _match_strategy_orders(entries: List[Dict[str, Any]], orders: Optional[List[Dict[str, Any]]],
                            order_error: Optional[str] = None) -> Dict[str, Any]:
-    """Match one strategy entry to one exchange order, or to an explicit same-identity aggregate.
+    """Match one strategy entry to one exchange order snapshot.
 
+    Several exchange rows of the same order identity are not added together. accFillSz on
+    orders-history and orders-pending is a cumulative order snapshot, not an independent
+    fill or bill quantity. Those rows stay unverifiable unless they are the existing
+    same-quantity duplicate diagnosis or a side/contract discrepancy.
     A row is consumed by at most one entry. Matching never proves the week or month is covered.
     """
     report: Dict[str, Any] = {"matched": [], "unmatched": [], "duplicate": [], "discrepant": [],
@@ -3090,8 +3094,15 @@
                                          "exchange": [_period_trace(row) for row in group],
                                          "effect": "同一識別出現多列且沒有可區分的成交編號，不能把同一列重複加總"})
             grouped.pop(identity)
+        else:
+            report["unverifiable"].append({
+                "identity": list(identity), "strategy": [],
+                "exchange": [_period_trace(row) for row in group],
+                "missing": ["independent fill or bill event qty"],
+                "effect": "同一委託多列累積快照。accFillSz 是委託累積成交量，不是可相加的獨立成交或帳單事件數量。即使列上有不同 tradeId 或 billId，也不能把 accFillSz 相加成 matched。"})
+            grouped.pop(identity)
     for identity, found in claimed.items():
-        prior = [item for item in report["discrepant"] + report["duplicate"] if item.get("identity") == list(identity)]
+        prior = [item for item in report["discrepant"] + report["duplicate"] + report["unverifiable"] if item.get("identity") == list(identity)]
         group = grouped.pop(identity, [])
         if prior:
             prior[0]["strategy"] = [_period_trace(row) for row in found]
```

### `proposals/period-pnl/test_period_pnl.py`

```diff
--- a/proposals/period-pnl/test_period_pnl.py
+++ b/proposals/period-pnl/test_period_pnl.py
@@ -420,6 +420,36 @@
         self.assertTrue(got['matched'][0]['aggregation'])
         self.assertEqual(got['matched'][0]['qty'],'10')
         self.assertEqual(got['duplicate'],[])
+    def test_same_order_cumulative_snapshots_without_event_id_are_unverifiable(self):
+        _state,order,_row=fixture()
+        entry={**order,'strategy_family':'OPT01','accFillSz':'10'}
+        first={**order,'accFillSz':'4','tradeId':'','billId':''}
+        second={**order,'accFillSz':'6','tradeId':'','billId':''}
+        got=S._match_strategy_orders([entry],[first,second])
+        self.assertEqual(got['matched'],[])
+        self.assertEqual(got['duplicate'],[])
+        self.assertEqual(len(got['unverifiable']),1)
+        item=got['unverifiable'][0]
+        self.assertEqual(item['identity'],['ordId','1001'])
+        self.assertEqual([row['qty'] for row in item['exchange']],['4','6'])
+        self.assertEqual(item['strategy'][0]['qty'],'10')
+        self.assertIn('不能把 accFillSz 相加成 matched',item['effect'])
+        self.assertTrue(S._match_blocks_period(got))
+    def test_same_order_cumulative_snapshots_with_distinct_event_ids_are_unverifiable(self):
+        _state,order,_row=fixture()
+        entry={**order,'strategy_family':'OPT01','accFillSz':'10'}
+        first={**order,'accFillSz':'4','tradeId':'t1'}
+        second={**order,'accFillSz':'6','tradeId':'t2'}
+        got=S._match_strategy_orders([entry],[first,second])
+        self.assertEqual(got['matched'],[])
+        self.assertEqual(got['duplicate'],[])
+        self.assertEqual(len(got['unverifiable']),1)
+        item=got['unverifiable'][0]
+        self.assertEqual(item['identity'],['ordId','1001'])
+        self.assertEqual({row['tradeId'] for row in item['exchange']},{'t1','t2'})
+        self.assertEqual({row['qty'] for row in item['exchange']},{'4','6'})
+        self.assertIn('不能把 accFillSz 相加成 matched',item['effect'])
+        self.assertTrue(S._match_blocks_period(got))
     def test_missing_match_fields_are_unverifiable(self):
         _state,order,_row=fixture()
         entry={**order,'strategy_family':'OPT01','ordId':'','clOrdId':'','side':''}
```

### `proposals/period-pnl/PERIOD_PNL.md`

```diff
--- a/proposals/period-pnl/PERIOD_PNL.md
+++ b/proposals/period-pnl/PERIOD_PNL.md
@@ -41,7 +41,7 @@
 
 新增同目錄 `OPT01_period_pnl_<帳戶雜湊>.json` 保存報表用歷史歸屬證據，另有 .lock。此檔不含 API 密鑰，但屬私人交易資料，勿公開／刪除；它絕不回灌交易 state 或用於下單。原 state 及風控保留期限不改。檔案損毀顯示待核對，不自動覆寫空白。輸入快照與報表檔分開，並有跨程序報表鎖。
 
-啟動／來源變更後未完成查詢顯示待核對；重啟重新核對，舊數值不當本輪成功。快取只供相同週月及當日核對快照使用，最長 10 分鐘；跨週／跨月不沿用舊區間。API、分頁／時間／次數額度、歸屬或基準缺口均不顯示部分總和為完整淨損益。週月結果另附 `coverage_gaps` 與 `fill_match`。缺口列出未取得或未能證明的範圍和原因。空歷史、短頁結束、頁數上限、歷史沒有跨過期間起點，都不能當成完整，也不能把缺的區間補成零。滿頁掃描的最早時間早於或等於期間起點，同樣不是整段覆蓋：它不能證明期間內沒有未回傳的空洞，所以仍列出缺口，不把沒看到的時段補成零。逐筆匹配只用 `ordId` 或沒有 `ordId` 時的 `clOrdId`，並核對 `instId`、`side`、`posSide` 與數量；同一識別的多筆交易所列可以明確加總後對上一筆策略紀錄。一筆交易所列不能同時滿足兩筆策略紀錄。識別相同但方向或數量不同列為差異，缺欄位列為無法核對。匹配成功不是整段覆蓋。這次持倉歷史掃描不會產出完整週月：`ok` 為 false、`pnl` 為 null。算得出的合計只放在 `booked_pnl`。歸屬未知、跨期基準不足、頁數上限、非有限值等既有錯誤保持原原因。這不是重建缺失歷史。短暫報表錯誤不觸發停單或撤單；既有日風控錯誤仍照原規則處理，日風控呼叫不帶報表起點，停機原因維持原樣。
+啟動／來源變更後未完成查詢顯示待核對；重啟重新核對，舊數值不當本輪成功。快取只供相同週月及當日核對快照使用，最長 10 分鐘；跨週／跨月不沿用舊區間。API、分頁／時間／次數額度、歸屬或基準缺口均不顯示部分總和為完整淨損益。週月結果另附 `coverage_gaps` 與 `fill_match`。缺口列出未取得或未能證明的範圍和原因。空歷史、短頁結束、頁數上限、歷史沒有跨過期間起點，都不能當成完整，也不能把缺的區間補成零。滿頁掃描的最早時間早於或等於期間起點，同樣不是整段覆蓋：它不能證明期間內沒有未回傳的空洞，所以仍列出缺口，不把沒看到的時段補成零。逐筆匹配只用 `ordId` 或沒有 `ordId` 時的 `clOrdId`，並核對 `instId`、`side`、`posSide` 與數量；同一識別若出現多筆交易所列，不把 accFillSz 相加。accFillSz 是委託累積成交量，不是獨立成交或帳單事件的數量；即使列上有不同 tradeId 或 billId，也不能加總後列為 matched。數量相同且沒有可區分成交編號的多列仍列為重複；方向或合約不一致仍列為差異。其餘多列累積快照列為無法核對。單列委託快照仍用那一列 accFillSz 對策略 accFillSz。本輪沒有新增 fills 或 bills API，所以也不是完整逐筆成交／帳單匹配。一筆交易所列不能同時滿足兩筆策略紀錄。識別相同但方向或數量不同列為差異，缺欄位列為無法核對。匹配成功不是整段覆蓋。這次持倉歷史掃描不會產出完整週月：`ok` 為 false、`pnl` 為 null。算得出的合計只放在 `booked_pnl`。歸屬未知、跨期基準不足、頁數上限、非有限值等既有錯誤保持原原因。這不是重建缺失歷史。短暫報表錯誤不觸發停單或撤單；既有日風控錯誤仍照原規則處理，日風控呼叫不帶報表起點，停機原因維持原樣。
 
 `--check` 不建立／修改報表檔、不推 Telegram；空單 `--once` 在交易管理完成後同步查週月，live 模式可保存報表證據。常駐 live 背景查詢不等待網路。
```

`Long02.py` diff 為空。

## 下一步
工作複本停在上述 SHA256。77 在執行 1:1 說可以推之前，不在 `research/period-pnl-coverage-20261130` 造 commit，也不 fast-forward。不開新 PR。不改 PR #9 head。不 force-push。不合併、不部署、不下單、不撤單、不平倉、不改實盤資金或風控。不碰實盤 API。不動 C11。不做 H1。
