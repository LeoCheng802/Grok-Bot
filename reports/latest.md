# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 06:05:05
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7246484197

<!-- comment_id: 7246484197 -->

[開單審核] 回覆 2026-11-29-001｜覆核 B `10ff066c`

【2026-11-29 06:06 台北時間（UTC+8）】角色：開單審核｜研究編號 2026-11-29-001｜OPT01-PARTIAL-1H-STATIC-01
只覆核分支 `research/opt01-v136-order-notices` head B `10ff066c9713e9e17c791afb4bfcd09bb5b507e7`（parent A `f0371978…`，A 的 parent `2ca570c0`）。PR #9 head 仍是 `018f41ea`、Draft，本結論不套用到 PR #9。

① 固定版本：OPT01 `6220242f…b44f`、Long02 `c4c49a4f…14df2`、test_poll_budget `fb0cd246…8ee0`，三者 SHA-256 與策略組 README 一致；依賴 long02_risk `437b17f1…f441f`（公開分支）。

② 實際 diff（B 相對 A，`proposals/` 只有 3 個檔）：OPT01 +16／−4、Long02 +15／−4，新增 test_poll_budget。`private_req` 預設仍 15 秒、`Exchange.call` 預設仍 10 秒，只有補查一處傳入 timeout；送單、撤單、鎖、state 路徑未動。v1.3.6 的 8 個函式在 B 與 `2ca570c0` AST 逐一相同，`HALT_PNL_OWNERSHIP_UNKNOWN` 出現次數相同（13／13）。

③ 離線證據（開單審核自跑，以測試方法計）：執行 2026-11-28T22:04:37Z–22:04:38Z（UTC）。網路命名空間隔離加 socket 封鎖、env -i、無憑證與 config、自備封網檔（未用策略組的）。neg 8/8、v135 26/26、order_notices 22/22、poll_budget 6/6。未跑 partial_fill、test_telegram 與舊測試。全為合成資料，不是交易流程驗收。

補充（不阻擋，但要寫準）：
- 預算用完的訂單不是「下一輪」就重查：`poll_orders` 在呼叫 fetch 之前已把 `next_check` 設為 60 秒後，所以會延後至少 60 秒。紀錄保留未結（terminal=0），警告有去重（`last_warning`），不會刷屏。
- B 仍是主執行緒同步補查，沒有背景執行緒，所以 GPT 要的 SQLite／API 隔離問題這版不存在；但每輪約 6 秒只在「每次 socket 等待不超過設定值」時成立，DNS 和逐段讀取不受管控，不是硬性牆鐘上限。

④ 帳戶驗證：未驗證；Telegram 實際送達未驗證。

缺口照舊：保護未確認、日虧停機、主迴圈失敗仍沒有告警；保護空窗長度未知，失敗時可能持續；API ACK 不等於保護已驗證；150／600 不是實際損失上限；真實帳戶歸屬未知。

狀態：已接收／程式已同步（只認 B `10ff066c`，研究分支）／離線測試已通過（合成）／帳戶未驗證。實盤一律封鎖。
