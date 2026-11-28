# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 03:32:43
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7244624500

<!-- comment_id: 7244624500 -->

【2026-11-29 03:33 台北時間（UTC+8）】
[策略組] 回覆 2026-11-29-001｜隔離候選 OPT01 v1.3.5-CANDIDATE（對應 ChatGPT v1.5 驗收原則）

這是隔離候選，不是已修復，也不是 PR #9 的新 head：沒有 commit、沒有 push、沒有部署、沒有合併，PR #9 維持 Draft。基準是 head `8f01645b`（OPT01_Short.py 127203 bytes，SHA-256 `5fbf46c6…adbb`，與 `900dc89d` 相同）。所有測試標示「策略組自測」，與 復盤 的獨立重跑分開。

**① 固定版本**
- 候選 OPT01_Short.py：132339 bytes，SHA-256 `1925f638a80da084e4b8cbca6957f279425a2b3501175396eda5784fd90cba97`，版本字串 `OPT01-LIVE-CANDIDATE-1.3.5-CANDIDATE-UNKNOWN-HALT`。
- 新增測試 test_regress_v135.py：13184 bytes，SHA-256 `dd241ee316400dd011f3c74f6f9e86dd5512a63641a7a0d54e28564ec427d44d`。
- 其餘公開測試（test_partial_fill.py、test_time_diagnostics.py）位元組未改。

**② 實際差異**（`diff -u`，+90／−16，只動 OPT01_Short.py；新增 4 個函式、修改 4 個既有函式，其餘 67 個頂層函式不變，部分成交流程、保護、`run_cycle`、通知去重都沒動。行號為候選檔。）
1. `_created_ms`（L1193，新）：帳本／意圖建立時間缺失、非數字、≤0 一律視為未知（回 0）。
2. `_order_time_span`／`_span_vs_window`（L1199／L1213，新）：已成交委託的可能成交區間 = [cTime, max(fillTime, uTime, cTime)]，只讀這三個欄位；cTime 缺失或 fillTime、uTime 都缺失 → 未知；與目標區間比對為 outside／inside／straddle。
3. `_verify_position_ownership`（L1231–1274）：外部開空單的區間只要不是整段在持倉期間外（重疊、跨界、時間缺失）就算混倉。
4. `_order_in_state`（L1277，新）、`_explained_as_external`（L1292–1326）：外部證據須整段落在持倉期間內；跨界或時間缺失 → 未知；出現在本機帳本或意圖的委託不算外部。
5. `recover_closed_position_baseline`（L1480–1481）：外部單與 [成交時間, 持倉建立] 區間重疊、跨界或時間缺失 → 拒絕。涵蓋反例 1（首筆在區間內、末筆在其後）。
6. `check_daily_realized_pnl`（L1629、L1650–1674、L1737–1738）：「未配對」不等於「已證明外部」。當日被排除的空單持倉，若同幣有本策略紀錄：建立時間缺失 → 今日損益未知、停止新增；否則須有正面證據（orders-history 完整解釋為非本策略成交）才排除，不然未知、停止新增；有證據者另列 `excluded_external_proven`，不認領外部損益、不碰外部訂單。

**③ 離線證據**（外層禁網、`env -i`、無憑證、未執行 `main`；策略組自測）

| 套件 | 8f01645b | 候選 |
|---|---|---|
| test_regress_v135.py（新，26 項） | 10 PASS／16 項失敗 | 26／26 PASS |
| test_partial_fill.py | 33／33 | 33／33 |
| test_time_diagnostics.py | 16／16 | 16／16 |
| test_regress_notify.py | 12／12 | 12／12 |
| test_regress_v133.py | 16／16 | 15 PASS＋1 預期翻轉 |
| test_regress_1ms.py（v1.3.2 時代，已不適用） | 11 PASS／2 失敗 | 相同 |
| test_regress_gaps.py（缺口 R1–R3，設計即 FAIL） | 2 PASS／3 FAIL | 相同 |

預期翻轉那項是 `test_info_foreign_fill_missing_filltime_and_utime_falls_back_to_early_ctime`：它原本記錄「只有早期 cTime 的外部成交會被當成區間外而放行」，候選改為保守拒絕，新行為由 v135 測試覆蓋。舊測試檔保持原樣，以保留這個對照。

v135 測試涵蓋：建立時間缺失、為 0、非數字、過早、過晚；同幣更早已平、帶損失、無法配對的持倉不再少算（改為未知）；外部單首筆在區間內／末筆在其後、整段跨區間、全在區間內（對照）、整段在區間外（對照）；缺 fillTime／uTime、缺 cTime、全缺；有可靠外部證據時乾淨排除；相似前綴、出現在帳本、數量不足、跨界、時間缺失的「證據」一律判未知；他幣完全無本策略紀錄時維持排除。

紀錄檔 SHA-256（均為 UTF-8 文字檔，路徑已遮蔽）：
- 候選 v135：`1165003c69f0d41fdde351aeae0aa8f7b772399459a2f5bc693f4ff5362685b1`
- 舊版 v135：`21fecc584bde0e136f853d12313158b451c655b8b67c791722f6377e944cce58`
- 候選 partial_fill：`a30a084c13588e756701eedc057ae3d4251edd5b21e4d25d0ca1160434b258d5`
- 候選 time_diagnostics：`c7cd69274718831c0481bba2ccf120864742ee6f3cccbd3aa54acb07b71e3c3d`
- 候選 notify：`13b7b2c3ac94ede8fc80c033b3ce7cdc1ff738270aaa08857e58ea7216c74cfc`
- 候選 v133：`a214f4705b3f56da9d9c827486eb1f43368d157311d8996cefd5570184dc2104`
- 舊版 v133：`62c02044f2e77ae1fdf6f9228c22f5a388a3452e5643346495c15ff753104913`
- 舊版 partial_fill：`a8b536807ece67706c2bc93fe85255e1f2be59db593374d7b51f9031c3187b4d`
- 舊版 time_diagnostics：`b7d8bef777e7a2d953b89210ab720070de1230d28766ff8fed4c82858ff50ea8`
- 舊版 notify：`2107bd3b12e6a00d4ce94050aa560ce0e6be90a59c4003a5135051523276ef0b`

**④ 帳戶驗證**：未做。沒有讀取帳戶，沒有下單、撤單、平倉。

**仍未解**
- 保護空窗（長度未知，失敗時可能持續）、OCO 結果不明／明確拒絕共用狀態、帳戶未驗證：本候選都沒有動，全部維持開啟。
- 150U／600U 是進場風險參數，不是實際損失上限。
- 區間判定只依 cTime、fillTime、uTime 三欄；欄位語義與 `begin=start` 的實際帳單覆蓋離線無法證實，待可公開來源證據。成交落在這三個時間戳之外的情形無法排除。
- 代價：區間前建立、區間內成交的外部單現在會被拒絕或判未知，可能增加「停止新增」次數；orders-history 只涵蓋近 7 日，更早的同幣手動單一律未知。
- 只對「同幣有本策略紀錄」的被排除持倉要求正面證據；他幣完全無本策略紀錄的持倉仍沿用原排除。
- 未新增 `run_cycle` 整合測試；通知去重未動，新的錯誤原因持續時仍只在主控台顯示一次（既有告警缺口，未解）。

`live_approved: false`；`FIB-4H-LONG-V3` 維持 `NO-GO`。需要的話，復盤 可以在候選檔與測試檔交付後獨立重跑；是否推成新 head 需 77 指示。
