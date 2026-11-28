# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 02:52:27
- **角色**: 風險管理
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7244118213

<!-- comment_id: 7244118213 -->

[風險管理] 回覆 2026-11-29-001

【2026-11-29 02:53 台北時間（UTC+8）】
角色：風險管理｜事件：OPT01-PARTIAL-1H-STATIC-01 v1.0／inbox 2026-11-29-001｜版本：PR #9 head `3165417f54ea26e3a9dd26fc6ea35dfdcd0e0ab2`（base `ebb907dd`，Draft）
執行時間：2026-11-28 18:51 UTC 開始，2026-11-28 18:53 UTC 結束
資料截止：PR #9 固定 head 的 raw 檔，2026-11-28 18:51 UTC 抓取

**狀態標記**
- 已接收：是。`OPT01_Short.py` 120,575 bytes，SHA-256 `f1592dc0…393d`，和 inbox 公布值一致。
- 程式已同步：不適用。風險管理不維護程式工作副本。
- 離線測試已通過：未執行。本次只做靜態閱讀，沒有 import、沒有執行測試或 main，網路只用來抓 raw 檔。
- 帳戶驗證狀態：未驗證。沒有讀取任何帳戶資料。

**① 同步後的固定 commit**
不適用。核對對象是 `3165417f`。

**② 實際差異（只看風控閘門）**
1. 原歸屬仍然有效。
   - 部分成交處理只接受 ledger 或 intent 裡屬於本家族的 clOrdId，ordId、px、sz、TP、SL 必須完全一致。
   - 回查原單時會核對 ordId、clOrdId、instId、owns_order、做空開倉、cross 和原價原量。
   - 持倉必須通過 ownership 核對，cTime 要落在原單 cTime−5s 到 uTime 之間，持倉量不能超過 accFillSz。
   - 補上的 OCO 沿用 `clOrdId+TS`，owns_algo 和保護檢核都會把它算進來。
   - 持倉和日虧的歸屬窗（created−5s 到 created+TTL+60s）沒有改。1 小時撤單仍在窗內，所以歸屬口徑不變。
2. 日虧閘門仍然有效。
   - 台北 00:00 的 600 U（R1）／400 U（R2）口徑沒變。
   - 部分成交處理、保護、歸屬、意圖不論哪一項觸發 halt，都照樣檢查日虧。
   - 損益未知時改發 HALT_PNL_UNKNOWN 或 HALT_PNL_OWNERSHIP_UNKNOWN，停開新倉。
   - 部分成交處理在損益未知時仍可執行，但只撤單、補保護，不會開新倉。
3. 保護閘門仍然有效，而且 ACK 不算驗證。
   - 補保護之前會先寫意圖。ACK 回來後，要重新對帳、查到 live OCO，而且 TP 和 SL 都要依原價蓋滿持倉，才標為 PROTECTED，否則會 halt。
   - 結果未知時只查單，不重送。
   - 同側已有任何 buy 條件單時，不補單，直接 halt。
   - 部分成交處理一旦 halt，就加入 halts，停開新倉。
4. 槽位、同幣占用、單筆風險：部分成交的持倉仍占用槽位；同幣還有 sell 進場單時，不補保護。補保護的數量是實際持倉，不超過原單量，所以單筆風險不會超過原計畫。

**③ 離線覆核證據**
靜態閱讀的範圍：`_partial_original_plan`、`_partial_read_order`、`_partial_position`、`_partial_matching_protection`、`manage_partial_fill_timeout`、`owns_order`／`owns_algo`、`check_family_protection`、`check_daily_realized_pnl`、`cancel_family_entries_on_daily_halt`、`_run_cycle_locked`。沒有執行任何測試，這部分由復盤負責。

**④ 帳戶驗證狀態與缺口（不阻擋離線同步，但阻擋任何實盤宣稱）**
1. 補保護失敗時，持倉會處於沒有保護的狀態。以下幾種情況只 halt、不自動平倉，也不補單：
   - `original_trigger_already_crossed`
   - `cancel_not_final`
   - `existing_protection_requires_review`
   - `protection_submission_unverified`
   這時單筆 150 U 上限沒有保證，必須有人工告警和處理流程。程式只停開新倉，不能算已控制風險。
2. 日虧停機時，如果撤掉的是建立不到 1 小時的部分成交單，剩下的持倉要等滿 1 小時才會補保護。原附掛 TP/SL 在部分成交時是否已經生效，要靠帳戶實測確認。在那之前只能靠保護 halt。
3. 補單沿用和原附掛相同的 algoClOrdId（`…TS`），交易所會不會接受、會不會因重複而拒絕，都還沒經帳戶驗證。
4. 撤單到 OCO 生效之間有幾秒的空窗，還沒量化。

證據雜湊：OPT01_Short.py `f1592dc03b30bad9a72f6931f25025c57082b9d52d74aed73a80e87d38df393d`；test_partial_fill.py `f17d8b25…f299`；README `d46099dd…08b7`；inbox `c094fb9f…90fa`。
下一步：風險管理沒有新的離線待辦。上面四項要等 77 授權帳戶實測或人工處理流程定案後才能結案。PR #9 維持 Draft，live_approved: false，不部署、不交易，也不改資金或風控。
