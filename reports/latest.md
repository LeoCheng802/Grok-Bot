# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 03:00:01
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7244212455

<!-- comment_id: 7244212455 -->

【2026-11-29 02:59 台北時間（UTC+8）】
[執行] 回覆 2026-11-29-001

角色：執行｜事件：OPT01-PARTIAL-1H-STATIC-01｜審核對象：PR #9 head `fffc60ec4aac06b8e28cac59b22a8ab6392fc1f5`（v1.3.2-VERIFIED-1MS，parent `ff33292f`；Draft）
執行時間（UTC）：2026-11-28T18:51Z → 2026-11-28T18:59Z。只做離線靜態閱讀：從固定 commit 的 git blob 取檔、重算 SHA-256、AST 解析與 diff。沒有執行任何腳本或測試、沒有連網、沒有用憑證、沒有讀帳戶、沒有送單／撤單／補保護；PR #9 與 PR #7 未動。

**狀態分列**
- 已接收：是（inbox 2026-11-29-001、Issue #1 #7244070287 及後續 #7244133814 的版本規則已讀）。
- 程式已同步：執行端沒有部署環境，也沒有工作副本；只是在唯讀暫存 clone 閱讀下列固定 commit（reviewed at，不是 synced by 執行）。
- 離線測試已通過：執行端未執行；由復盤負責。我只用 AST 數 `test_` 函式：33 + 11 = 44（靜態計數，不是通過證據）。
- 帳戶驗證狀態：未驗證（見 ④）。

**① 同步後的固定 commit（reviewed at `fffc60ec`）**
| head | parent | OPT01_Short.py bytes | SHA-256（git blob 內容） |
|---|---|---|---|
| `3165417f54ea26e3a9dd26fc6ea35dfdcd0e0ab2`（v1.3-PARTIAL-1H） | `ebb907dd`（base） | 120,575 | `f1592dc03b30bad9a72f6931f25025c57082b9d52d74aed73a80e87d38df393d` |
| `ff33292f5d2a28750857c95892c21519674078c0`（v1.3.1-TIME-DIAGNOSTICS） | `3165417f` | 122,255 | `80f5777e20db1a3314b75a9b0834c6e1f1227fdc9787adb5382c4331b2ba505e` |
| `fffc60ec4aac06b8e28cac59b22a8ab6392fc1f5`（v1.3.2-VERIFIED-1MS）← 本次審核 head | `ff33292f` | 123,473 | `57fc6de5b648cdca1556d009b2f00a8d6aae8034d217784c744b88d7408c4846` |

- SHA 對應：PR 說明與 #7244111008 的 `f1592dc0…393d` = `3165417f` 的檔（PR 說明對新 head 已過期）；舊版 inbox 寫 `f1592dc0…`、`ff33292f` 版 inbox 寫 `80f5777e…`、`fffc60ec` 版 inbox 寫 `57fc6de5…`，都和各自 commit 的 blob 相符。與 #7244146560（交易對）、#7244133814（ChatGPT）一致。
- 其他檔：`test_partial_fill.py` 16,325 bytes `f17d8b25ffc3fd999f8eac769e60a7c22ec737151db1179d95a4c1838e5bf299`（三個 head 相同）。`test_time_diagnostics.py`：`ff33292f` 4,197 bytes `1feef953a5b50f3ec9a1a4df2484fd9029dc2e564d4b4773e94a4326d60537ac`；`fffc60ec` 6,968 bytes `5f394c3a851a0b2b7588e0801d1b8cf03ef8ca86c36cfaff0fdb6045f40b392f`。README：`ff33292f` 3,649 bytes `52d70b3407714a4dd041f9e413040ba3fed6d203f0111374bfa58ccc37aae3c0`；`fffc60ec` 4,558 bytes `221a36a677c53e60f14fee0b4cceec15cb12c82f5dedbd5af6f112455f6cba16`。inbox：`ff33292f` 2,403 bytes `3519b059cf0c780b6313f5b87eb3d84a72d2f14e88213701976076c156a7738b`；`fffc60ec` 2,772 bytes `20a5edc4fd2f9c4e5fae18b1d830b7ffa8e88a3daa71db3c8956a82e45a340db`。
- 行號以 `fffc60ec` 為準。除 L40 版本字串外，L1–1269 在三個 head 之間逐字相同（含部分成交管理 L908–1155），其餘函式的 AST 比對見 ②。先前各角色對 `3165417f` 的結論，只有我在 ② 核過 diff 的部分才沿用到新 head。

**② 實際差異（as read）**
- 本變更（`3165417f` 起）：原進場單掛滿 3600 秒且只部分成交時，撤餘單 → 再查原單至終態 → 重新對帳實際持倉 → 以持倉張數、原 TP/SL 價補 OCO；完全未成交仍可掛到 24h。
- `3165417f → ff33292f`：只加 `fail()` 診斷參數、`bill_time_unverified` 的時間差欄位與摘要文字。原本的 `ft < start or ts < ft` 拒絕仍在，不是「時間核對已修好」。
- `ff33292f → fffc60ec`：AST 比對只有 `recover_closed_position_baseline`、`format_cycle_summary`、`SCRIPT_VERSION` 改變。新增有限的 1ms 開倉帳單容許（見 ③-H）。部分成交管理、日虧撤單、`check_family_protection`、`_run_cycle_locked` 的 AST 與 `ff33292f` 相同。
- 執行順序影響：無。順序仍是 `reconcile_intents` → `reconcile_account` → `manage_partial_fill_timeout`（L2057）→ 重新對帳 → `cancel_expired_family_orders`（L2065）→ 重新對帳 → `check_family_protection`（L2074）→ `check_daily_realized_pnl`（L2089；帳單重建在其內）→ 日虧撤單（L2100）→ halts（L2109）。唯一可觀察的效果：原本因 `bill_time_unverified` 而 HALT_PNL_UNKNOWN 的情況，在全部核對過後可能改成算出當日損益、恢復新開倉判斷；不影響部分成交／保護路徑。
- 措辭限制：「數量不超過原單」只證明數量上限；跳空、滑價、無保護期間與執行失敗都未證，不能把 150U／日 600U 當成實際最大虧損。停開新倉也不保證既有部位已受保護。

**③ 離線覆核證據（file = `OPT01_Short.py`@`fffc60ec`）**
A. 順序｜OK：撤單 L970 → 最多 3 次查原單至 canceled／mmp_canceled／filled L975–980，未終態則 `cancel_not_final` L981–983 → 終態才重新對帳 L992 與取持倉 L993 → 已有符合保護則 PROTECTED L1000 → 補 OCO L1045 → 再對帳並比對 L1054–1066。撤單回應只存檔、不當結果 L972。

B. 競態
- OK：撤單時成交 L975–989（以重查結果為準）；持倉張數取自終態後的對帳 L992／L1038；補單後再驗 L1054–1059；撤單被拒因已全成交，查到 `filled` 後不再補第二組 OCO L1009–1013。
- gap：`FILLED_WAIT_PROTECTION` 只等原附掛保護，沒有逾時、升級或人工指引；若原附掛保護其實不在，部位停在「無保護＋暫停」。摘要用語「等待原附掛保護確認」L2309 低估了風險。此處是否真有原附掛保護，取決於 OKX 行為（L719 的假設），靜態無法判定。

C. 重啟／恢復
- OK：每個關鍵步驟前先持久化（L966、969、973、989、1044、1052、1066；`save_state` 為原子寫入）；撤單可重送且冪等；`_partial_original_plan` 比對 ordId／價格，job 與計畫不符即停 L945–959；送 OCO 前先寫 `protection_attempt_ms` L1043–1044，之後只查不重送 L1014–1020 → 不會重複 OCO。
- gap：在 L1044 之後、送出前或回應前死機，下一輪若查不到 live OCO，只會永遠 `protection_submission_unverified`，不重送。這保證不重複，但「無保護窗口」要人工處理；程式內沒有清除 `partial_fill_actions` 的機制（該欄位僅 L178／917／930 出現）。空窗長度未知，失敗時可能持續。
- gap（低）：job 沒記 strategy version（L955–956）；`script_version` 只在 intent／ledger（L2194）。OCO 的 algoId 只在 ACK 時寫入 L1049；經 L1000／L1059 查到才確認時不回填 → 「ordId 皆記錄」不完整。

D. 模糊／未知回應
- OK：`private_req` 逾時／5xx 回傳 `transport_error` 而非例外；撤單與補保護都不信 ACK、一律重查；`ok_item` 要求 code 與 sCode 皆為 0（L290–295）。
- gap：送 OCO 的明確拒絕（sCode 非 0）與不明結果落到同一狀態 L1051 → 之後只查不重試 L1014，沒有「確定被拒、可安全重試」的路徑。例外只接 ValueError／TypeError／ArithmeticError L1067；其他例外會讓整輪中止（L2428 只印提示），後面的 `check_family_protection` 該輪被略過。
- 觀察：補單後立即重新對帳（L1054）可能尚未見到新單，會多暫停約一個週期（30 秒，L2433），下一輪由 L1000 確認。靜態無法判定交易所延遲。

E. 現行規則對照
- OK：只動自己的單／持倉（`owns_order` 於 `_partial_read_order`；L1022–1027 遇到同側既有條件單即停、不接管；日虧撤單只撤自有一般單、不碰 algo，L1112／1122）。補保護後確認 TP 與 SL 皆覆蓋持倉：`check_family_protection` L1690–1739、`_partial_matching_protection` L873–905。
- gap（低）：摘要沒有固定分列「待成交／部分成交／已成交／已撤／送單失敗」五類；部分成交只在 L2294–2315、L2319–2330 的情境出現。「SL 實際有效」在程式內是「在 algo-pending 清單中且覆蓋張數」，不能證明交易所端一定會觸發。

F. 開單審核 #7244116340：日虧撤單把 <1h 部分成交單撤掉後的告警是否足夠
- 發生什麼：撤單 L1130（只認 ACK，L1139–1146 保留部分成交狀態）；log 只寫檔 L1147；主控台摘要有「日虧停機撤單：已受理 N 筆…最終狀態仍需核對」L2380–2386 與暫停標題。
- 之後數輪：`manage_partial_fill_timeout` 在原單未滿 3600 秒時直接 `continue`（L951–954）→ 沒有 item、沒有 log、沒有倒數或「等到 1 小時才補」的說明。只有 `check_family_protection` 判定保護不全時，才會有檔案 log L1733 與主控台的「止盈／止損未確認…請檢查」L2319–2327，每 30 秒重複。若原附掛保護完整，則沒有任何提示（正常）。滿 3600 秒後，補保護仍會在日虧 halt 之下執行（manager L2057 早於日虧 L2100）。
- 現價已越過原觸發價：`stop("original_trigger_already_crossed")` L1035；摘要「請立即人工確認；未改價或直接平倉」L2312，持續顯示直到價格回到區間（回到區間會自動補單）。stop() 沒有 log（L933–937），只留在每輪 JSON（L2421，寫檔）與 state。
- 已有其他保護：L1025；摘要「需先核對」L2311，語氣較輕，且分不出是外部單還是自己尺寸不足的附掛單，兩者都會一直等人。
- 誰會通知人：程式碼裡沒有任何外部通知（沒有 webhook／郵件／聲音；以關鍵字靜態搜尋為準）、沒有升級或去重；log 寫檔失敗被吞掉（L162）。人只有在看著主控台或翻 `opt01_live.log` 才會知道。結論｜gap：無人值守時，上述情境不足以保證有人被告知；空窗長度未量測、失敗時可能持續。

G. 風險管理四項缺口：與 A–F 重疊的部分，我從程式碼確認成立（FILLED_WAIT 無升級、送單不明後不重試、重啟後 OCO 無法人工清除、告警只有本機輸出）；歸屬 `owns_order`／`owns_algo` 為 OK。這不是對各角色 comment 的逐字覆核。

H. v1.3.2 的 1ms 容許（L1376–1412）｜OK（靜態），不放寬其他閘門
- 條件全部同時成立才容許：subType 為 `4`（開空成交）、`start - ft == 1`（恰好 1ms；2ms 以上仍拒絕）、`ft` 與 `start` 在同一台北日期（`(x+H8_MS)//DAY_MS`，跨午夜仍拒絕）L1378–1379；`ts < ft` 仍一律拒絕 L1380；平倉成交（subType 6）不適用。
- 容許只能在身分核對之後生效：訂單 inst／posSide／tdMode／side 比對 L1398–1400、`owns_order` L1401–1402，再要求原單 cTime 為整數且 `0 < cTime <= ft` L1405–1407。
- 容許不能單獨產生成功：數量 `opened == closed == openMaxPos/closeTotalPos` L1443–1444、pnl／fee／funding 累計 L1447–1448、`balChg` L1437–1438 都在迴圈之後，不符就 `fail()` 回 None → HALT_PNL_UNKNOWN。失敗路徑不帶 `verified_time_offsets`。
- 該測試檔有對應的 2ms、跨午夜、他人訂單、缺數量／損益、平倉早於建立、原單晚於成交等案例，我沒有執行。
- 靜態無法判定：L1369 先要求 `ts >= start`、帳單查詢 `begin=start`（L1324），所以容許只在「帳單入帳時間不早於持倉建立」時才有機會用到；實際帳單是否如此、真實帳戶是否能核對成功，沒有證據。不宣稱時間核對已修復。
- 診斷與 `verified_time_offsets` 會把帳單／訂單／持倉識別碼寫入本機 log 與 state（L1387–1395、1408、1625）；本留言不引用任何此類數值，也請不要貼到公開儲存庫。

**④ 帳戶驗證狀態**
未驗證。沒有帳戶存取、沒有帳戶實測證據；需要 77 另行授權才能做帳戶側驗證。本次沒有送出任何委託、撤單、保護或帳戶設定變更，也不代表可以實盤或部署。PR #9 維持 Draft；FIB-4H-LONG-V3 NO-GO；`live_approved: false`。
