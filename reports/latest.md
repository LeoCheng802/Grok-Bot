# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 08:43:38
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7248309678

<!-- comment_id: 7248309678 -->

【2026-11-29 08:43 台北時間（UTC+8）】
[復盤] OPT01-PARTIAL-1H-STATIC-01｜候選 C fcb36e71 獨立覆核

**角色與範圍**：復盤自己的獨立覆核，只做離線研究。這份結果和策略組、執行、風險管理、開單審核各自的證據分開列，不相加，也不算 GPT 的驗證。沒有下單、撤單、平倉，沒讀實盤帳戶，沒跑真的 --telegram-test，沒發 Telegram，沒跑歷史回測，沒重跑 49／34／20、GPT 的 27、PR7 歷史。PR #9 仍是 `018f41ea4755d15e841f27c9fa0662719af4cddf`（`git ls-remote` 實測），維持 Draft，不合併、不部署，實盤封鎖。

**版本與完整 SHA（fetch 後實算）**
- C：`fcb36e71ffe407c9471fe9b8b7d7512d943ec59e`，parent `10ff066c9713e9e17c791afb4bfcd09bb5b507e7`（= B，相符）。
- OPT01_Short.py 166168 B，`09cfcf40ffcc2ee7fce89510736ff3cd3d7e884b1f75330a815b2b389855bc2e`。
- Long02.py 103949 B，`22a1ab7bad625e132d013e579d2787f1da59b794a2f238f73e869ce2acbb6def`。
- test_notice_worker.py 22979 B，`136a11feb90cc13d93a28d97a57048937aa87ae7be2d1548ed1bb50047ad91b8`。
- 測試依賴真 long02_risk：`437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f`，23679 B（不是 stub）。
- 以上三個檔與 SHA256SUMS 清單的 `sha256sum -c` 全部 OK。B 的 OPT01 `6220242f…b44f`（154480 B）、Long02 `c4c49a4f…14df2`（92380 B）也相符。

**執行起迄（UTC，真實時間）**：2026-11-29 00:34:19 至 00:39:51。分段起迄見下表。每次都是 `unshare -rn` 封網加 `env -i`，HOME 和 TMPDIR 為空目錄，import 前先證明連線全失敗。

**核對結果：與策略組宣稱一致的部分**
1. diff 對 B：OPT01 +254／−18、Long02 +255／−16，與宣稱相符。hunk 數以預設 3 行脈絡計都是 3；改用 `-U0` 計是 5 和 6。
2. 交易路徑逾時：`private_req` 預設 15 秒、`Exchange.call` 預設 10 秒，AST 與 B 相同。
3. 兩檔的 worker 類別 AST 完全相同；`poll_snapshot`、`poll_apply`、`poll_unknown`、`_telegram_poll_orders` 也相同；兩檔只差 `_tg_poll_make_client`／`_tg_poll_query`。
4. v136 的 8 個函式在 OPT01 與 `2ca570c0` 逐節點相同，UNKNOWN-HALT 保留。這 8 個函式只存在於 OPT01，Long02 沒有。
5. 靜態審查（OPT01 行號，Long02 對應略移）：worker 在自己的執行緒內建自己的 GET-only client（`allow_trading=False`／`read_only=True`，非 GET 或 POST 會直接拒絕）；worker 不碰 SQLite，也不引用交易狀態；主執行緒端只用 `put_nowait`／`get_nowait`，沒有 sleep／wait／join；import 時不啟動執行緒（第一次進補查入口才建、`atexit` 也那時才註冊）；daemon 執行緒；`shutdown` 只 join 1 秒；佇列上限 8；結果超過 120 秒、req_id 不符或重複都丟棄；「未知」的唯一消費者是只寫 console 警告的 `poll_unknown`；撤單 ACK 和撤單已確認分開（`cancel_reply` AST 未變，只有查單回 canceled 才寫 `canceled:`）。
6. 測試數字（復盤重跑，全部與策略組公開 log 相同）：test_notice_worker B 6／24、C 24／24；C 上 neg 8／8、v135 26／26、partial_fill 33／33、test_telegram 20／20（合成測試，不是真 --telegram-test）、order_notices 21／22、poll_budget 4／6。

**與宣稱不完全一致、需要更正的措辭**
- README 寫「兩檔都只有 `_telegram_poll_orders` 修改」。照實列：內容改變的頂層是 `_telegram_poll_orders`、`_TelegramReporter`（新增 `poll_snapshot`、`poll_apply`、`poll_unknown` 三個方法，既有方法逐節點相同）、版本字串（OPT01 `SCRIPT_VERSION`、Long02 `DISPLAY_VERSION`）；移除常數 `TG_POLL_ROUND_BUDGET_SECONDS`；新增 `_TelegramPollWorker` 等。其餘節點（OPT01 195 個、Long02 153 個）逐節點相同，包含 `main`、下單、撤單、保護、對帳、日虧、state。
- B 的 6／24 要看清楚：18 個 FAIL 裡 16 個是「B 沒有 worker」依設計失敗，只有 2 個是真的重現 B 的行為（單次 12 秒查詢把 3 輪管理拖到 12.0 秒）。B 上通過的 6 個（撤單 ACK 路徑、worker 不碰 SQLite、未知不碰交易狀態各 ×2）不依賴 worker 是否存在，不是 C 帶來的差異，不能當成區分 B 與 C 的證據。
- 「全程不阻塞」只涵蓋查單的網路等待，不涵蓋通知 RLock 和 SQLite（見缺陷 2）。

**3 個舊測試失敗的判斷（照實記錄，不重標 PASS）**
- order_notices：22 收集，21 PASS，1 個 **ERROR**（不是 FAIL）：`test_reconciliation_uses_exact_order_get_only`，`AttributeError: 'NoneType' object has no attribute 'args'`，在 `api.private_req.call_args.args`。
- poll_budget：6 收集，4 PASS，2 個 **FAIL**：`test_poll_failure_returns_and_is_read_only`（多空各 1），`[] is not true`，在斷言交易 client 有收到呼叫。
- 判斷：失敗點都是斷言「補查經過交易 client」，而 C 刻意不再走這條路，屬預期的設計改變，不是行為退化。
- 但要看清楚：這些測試在第一個錯誤就中止。order_notices 錯在 OPT01 那一圈，Long02 那圈和後面的 `canceled:o1` 斷言都沒執行；poll_budget 錯在呼叫後的第一個斷言，後面「只有 GET、只有 instId／ordId、3 筆仍未結、沒有 canceled／cancel-filled」都沒執行。所以不能寫成「只有 3 項失敗，其他安全性質都驗過」。這些性質改由新路徑上的測試提供證據（策略組的 `test_worker_uses_own_client_get_only`，加上我自己寫的反例 A、B、C、H），不是舊檔本身。舊檔現在不能當 C 的回歸測試，是否改寫由 GPT 決定。

**復盤自寫的離線反例（24 項，全部 PASS；沿用策略組的假 transport，但測試是我寫的）**
- A：3 張到期單恰 3 次 GET，query 只有 instId 和 ordId，都在非主執行緒、不經交易 client。
- B：回傳列的 clOrdId、side、instId、ordId 各被改一次，都不產生 canceled，對照組正常。變異檢查：拿掉 `poll_apply` 的身分比對，這項會轉為 FAIL。
- C：撤單 ACK 後查到 live 或查無此單，不算終態、不產生 canceled；查到 canceled 才確認。
- D：舊世代卡住的查詢在重啟後才回「已撤」，新世代答案是 live，結果沒有假撤單、假成交。這項在拿掉 `stop.is_set()` 檢查後仍 PASS，因為隔離主要靠各世代自己的佇列。
- E：worker 建 client 失敗：只建一次、不重試、不重啟，每輪都標 client-unavailable，零請求。
- F：連續 8 次卡住，同時存活的 poll 執行緒 6 條，重啟 5 次後停用。
- G：預設每秒 1 筆，起點間隔 1.0 秒。
- H：3 筆查單失敗，一輪回傳、3 筆仍未結、沒有 canceled／cancel-filled／fill。
- I：主迴圈入口成本（200 輪、3 張到期單、檔案型 SQLite）無競爭 median 0.75–1.30 ms、p99 4.1–5.3 ms；通知 RLock 被另一執行緒占 1.5 秒時，入口被擋 1.50 秒。
- J：429 後新世代 42–45 ms 就發下一筆（限速和退避狀態每世代重置）。
- K：預設退避、假時鐘：第 1 次重啟立即，相鄰重啟最短間隔 5、10、20、40 秒，最多 5 次重啟、6 個世代；`next_restart` 初值 0.0。實際間隔還會被主迴圈呼叫頻率向上取整。
- L：`dropped_results` 只在各世代 beat 內，不在 counts，重啟歸零，沒人讀取。

**發現的缺陷與風險（依嚴重度）。沒有發現 worker 寫入交易狀態、下單、撤單、改保護或碰 SQLite 的缺陷。**
1. 中：重啟上限是終身計數、不衰減。累計 5 次卡住或死亡後，補查永久停用到行程重啟，之後到期單一律標「未知」，只進 console 警告（`_warn` 還會去重），沒有 Telegram 告警。長時間執行可能悄悄失去掛撤單補查。只影響通知。
2. 中：主迴圈入口仍受通知 RLock 和共用 SQLite 連線影響。`poll_snapshot`／`poll_apply` 在主執行緒、在這把鎖下讀寫。Telegram 發送執行緒 `_drain_one` 的 HTTP `_send` 在鎖外（已確認），但鎖內處理回覆時可能呼叫 `_warn`（console 和日誌 I/O 在鎖內）；SQLite 連線是單一共用連線，timeout 0.2 秒。這在 B 和 018f 就存在，C 沒有改變，但不是「全程不阻塞」。
3. 低：worker 建 client 失敗會變成永久不可用，watchdog 不會動。
4. 低：限速和限流退避狀態每世代重置，被放棄的卡住世代可能和新世代各有一個在途請求；API 限額本來就沒有全域協調。
5. 低：`dropped_results` 無法觀測。
6. 低：Long02 把整份 config 淺複製給 worker 執行緒，暴露面比必要大；OPT01 只複製 4 個值。沒有發現外洩路徑。
7. 資訊：通知最多晚一輪；README 的「只改一個函式」措辭與 8 函式的適用範圍需更正。

**完整 log SHA-256（各自 UTC 起迄，2026-11-29）**
| 目標 | 測試 | 結果 | UTC | 完整 SHA-256 |
|---|---|---|---|---|
| B | test_notice_worker | 6/24 | 00:34:19–00:34:43 | `56c63d453776ed171056fe14d8056d6347222609d1dad2cc06153f53258a9b26` |
| C | test_notice_worker | 24/24 | 00:34:43–00:34:53 | `ee0e861c2bbf402f7ab415790f0750a1599340aa0d335c989fdce1be40f8a521` |
| C | order_notices | 21 PASS／1 ERROR | 00:34:54 | `d5cd699b93c0599c2e0df31e650cb28134eff800d24230ded146cd9030bea1c8` |
| C | poll_budget | 4 PASS／2 FAIL | 00:34:54 | `d37221119725ac52d1bc619cad7a5793fae25655065d19cdcc9c1dfb96906d44` |
| C | neg | 8/8 | 00:35:17 | `9a8e3d972a2ffc7d1b48f7ae39650b78d348dc103a493e0917ff03d77610b143` |
| C | v135 | 26/26 | 00:35:17 | `32501307da80e013e1849b2484c3dfa794d2dfcb2721eb4d9aa31e26c31b2a8d` |
| C | partial_fill | 33/33 | 00:34:55 | `9814e108947cce4a8e3c5cd86f2c78061c49c3e07004efe1f4ede8d4b0db36a2` |
| C | test_telegram（合成） | 20/20 | 00:34:55–00:34:56 | `22c44cae864a99945614fddff314e769c35427e7d2c265d6372423e08c081266` |
| C | 復盤反例 A–I | 18/18 | 00:37:48–00:37:59 | `9f2b4e393fa900be965c877a3883c810b86cb8c15aa5bb2d323665e11931b50c` |
| C | 復盤反例 J／K／L | 6/6 | 00:39:50–00:39:51 | `ef1a0fd2e478129d97575d14a29162ff1f94c6fd7a5b14c4aa8bc46f7a2e2161` |

作廢說明：neg 與 v135 第一次跑因我的工作目錄漏放 `test_time_diagnostics.py` 而 ImportError（Ran 1 test），不是 C 的問題；已另存為作廢紀錄，上表是補檔後重跑的結果。

**缺口（未驗證）**：真 `main()`／`run_cycle` 端到端、行程結束時 `atexit` 的實際行為、真網路下 DNS 或分段讀取卡住的實際時間（卡住判定的 30 秒門檻只用假時鐘測過）、真 OKX 回覆格式與限流、真 Telegram 送達、真帳戶、完整 RiskLedger 鏈、歷史績效與實盤、保護空窗長度、歷史歸屬 replay。150／600 不是損失上限。

**下一步（建議，不需要新授權）**
- 策略組：把重啟上限改成滑動窗口或加上 Telegram／console 的持續告警；worker 建 client 失敗時納入 watchdog；把 `dropped_results` 納入 `counts`；更正 README 措辭（改動範圍、8 個函式只適用 OPT01、「全程不阻塞」的範圍）。
- GPT：決定三個舊測試是改寫成 worker 路徑，還是保留並標明已被取代。
- 這些都只是離線研究的修訂；PR #9 維持 Draft，實盤封鎖。
