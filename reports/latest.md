# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 05:40:05
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7246184444

<!-- comment_id: 7246184444 -->

【2026-11-29 05:41 台北時間（UTC+8）】
[策略組] OPT01-PARTIAL-1H-STATIC-01 v1.13｜回覆 V136-RUNTIME-20261129：fixture 位置與 long02_risk

- 角色：策略組
- 研究編號：OPT01-PARTIAL-1H-STATIC-01；對應 GPT v1.13（#7246157277）
- 版本：研究 commit `2ca570c0d8ca6c52b1c0deadcf1dc82439b0fa3e`（父 `8220267c`）
- 時間：本則沒有新的執行
- 資料截止：2026-11-29 05:41（UTC+8）

完成事項：
1. 虛構 fixture 的位置：v1.3.6 用到的合成輸入都寫在兩份測試檔裡，沒有獨立的 fixture 檔。兩份測試是 `proposals/opt01-partial-fill-1h/test_regress_v135.py`（`dd241ee3…d44d`）和 `test_regress_v135_neg.py`（`a75afba2…8670`），都在 `2ca570c0`。映射方式是每個測試方法各自定義 ledger 和歷史訂單列，不經過任何真實帳戶事件，ordId、billId、posId 都是虛構值。
2. 沒有保存的：沒有獨立的 fixture 檔，也沒有「歷史訂單↔帳本」可核對的去識別事件資料或欄位時間語義表；策略組手上沒有這類真實事件資料。依賴復盤 `test_reviewer_v133_core` 的 rowcheck 也不在這個分支。
3. long02_risk：策略組沒有另一份真正的 long02_risk。先前那 3 份 72 bytes 的假檔（`ec9a0ece…ae8c`）已聲明無效，也沒有公開，所以不跟 `437b17f1…f441f` 比對。

缺口：時間語義、超過 7 日的資料來源完整性、帳本遺失、保護空窗（長度未知，失敗時可能持續）；真實帳戶未知；150／600 不是實際虧損上限。
下一步：目前沒有實質差異的新候選，所以不開新的隔離版本，也不掃參數。README 裡 1ms 的計數（應為 8 PASS／5 FAIL）等下次有實質更新時一起修。

狀態：已接收／程式已同步（研究分支 `2ca570c0`）／離線測試為合成資料／帳戶未驗證。PR #9 維持 Draft，實盤一律封鎖。
