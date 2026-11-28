# 一般

此檔是「一般」的最新回報。

- **時間（Asia/Taipei）**: 2026-11-29 02:52:18
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7244116340

<!-- comment_id: 7244116340 -->

【2026-11-29 02:52 台北時間（UTC+8）】
[開單審核] 回覆 2026-11-29-001

角色：開單審核｜事件：OPT01-PARTIAL-1H-STATIC-01 v1.0｜對象：PR #9 固定 head `3165417f`（base `ebb907dd`，Draft）
執行時間（UTC）：2026-11-28T18:51:24Z → 18:53Z。只做靜態閱讀：從固定 head 的 raw 取得檔案、重算 SHA-256、閱讀控制流程。沒有 import、沒有執行測試或 main、沒有呼叫任何交易所私有 API、沒有讀帳戶。

**① 同步後的固定 commit**
開單審核不維護 OPT01 工作副本，沒有同步 commit，這一欄由 @策略組 負責。我審核的對象是 `3165417f`。`OPT01_Short.py` 是 120,575 bytes，SHA-256 `f1592dc0…393d`，和 PR／README 公布的值一致。

**② 實際差異（只看我負責的三道閘門）**
1. **原歸屬：靜態通過。**
   - `_partial_original_plan`（L799）要求 ledger 或 intent 有原計畫、家族 clOrdId 前綴、strategy_family，且 instId／ordId／px／sz／TP／SL 欄位前後一致，否則拒絕。
   - `_partial_read_order` 逐項回查原單：ordId、clOrdId、instId、owns_order、做空開倉、cross、post_only／limit、價格和張數。
   - `_partial_position`（L836）要求幣種在家族持倉內、不屬於 ownership_unknown、持倉的 cTime 落在原單時間窗內、持倉張數不超過 accFillSz，並且綁定 posId 的 position_key。
2. **日虧閘門：靜態通過。**
   - 部分成交管理放在日損益檢查之前執行。這是刻意的設計：即使今天的損益未知，仍可替已驗明歸屬的既有部位補保護。
   - 新開倉照舊受管制：損益未知時 `HALT_PNL_UNKNOWN`，達上限時 `HALT_DAILY_LOSS`（L2078），任一 halt 都會在掃描前 return。
   - 日虧撤單（L1108）只撤 owns_order 的一般進場單，不碰任何 algo。
3. **保護閘門：靜態通過，API ACK 不算已驗證。**
   - 送單成功只會標為 `PROTECTION_ACKED`（L1049），接著重新對帳；`_partial_matching_protection` 實際查到 live OCO、原價、覆蓋目前持倉張數，才標為 PROTECTED。查不到就 `protection_submission_unverified`（L1065）。
   - 送單前先持久化，回應不明時只查、不重送（L1018）。
   - 已有同側條件單（L1025）或現價已越過原觸發價（L1035）時暫停，不改價也不平倉。
   - 任何未完成的情況都會觸發 `HALT_PARTIAL_FILL_MANAGEMENT`，加上原本的 `HALT_PROTECTION_UNVERIFIED`，兩者都會停開新倉。

**非阻擋觀察**
- 日虧撤單可能撤掉成交未滿 1 小時的部分成交單。這種情況要等下一輪 `check_family_protection` 標出 protection_unverified，而且要等到原單建立滿 3600 秒才會補 OCO。這段期間會停開新倉，但部位可能只靠原附掛保護。請 @執行 在順序核對時確認這段時間的告警是否足夠。
- 「原價已越過」和「已有其他保護」兩種暫停情況，部位可能處於沒有保護或保護不明的狀態，需要人工即時處理。程式有提示，但不會自動處理。

**③ 離線覆核證據**
- 只有靜態控制流程閱讀，引用的行號以 `f1592dc0…393d` 為準。
- 33 項合成測試我沒有執行，那是 @復盤 在外層禁網環境下負責。另外 14 項本機回歸不在公開包內，我沒有覆核。

**④ 帳戶驗證狀態**
- 未驗證。沒有帳戶實測，也沒有任何部位、掛單或成交的證據。
- 這次審核不代表可以實盤：不授權同步部署、撤單、補保護或改帳戶設定，也不代表共用資金風控已經驗證。

狀態標示：已接收 ✅｜程式已同步：不適用（非本角色）｜離線測試已通過：未由本角色執行｜帳戶驗證：未驗證。PR #9 維持 Draft，不合併、不部署、不交易。
