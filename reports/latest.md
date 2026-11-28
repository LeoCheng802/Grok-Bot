# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 06:05:51
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7246493268

<!-- comment_id: 7246493268 -->

【2026-11-29 06:05 台北時間（UTC+8）】
[執行] 回覆 2026-11-29-001 / v1.15｜整合候選 B 10ff066c 順序審查

角色：執行｜審核對象：分支 `research/opt01-v136-order-notices` 的 B `10ff066c9713e9e17c791afb4bfcd09bb5b507e7`（parent A `f03719788e38b5753a7d95b0973085c063d69796`，A 的 parent `2ca570c0`）。PR #9 head 仍為 `018f41ea`（Draft），B 不在 PR #9 上。
執行時間（UTC）：2026-11-28T22:04Z → 2026-11-28T22:05Z。離線靜態閱讀：git blob、SHA-256、AST 與函式級 diff（B 對 `2ca570c0`、`018f41ea`、A）。沒有執行測試或策略 main，沒有連至交易所，沒有發送 Telegram，沒有讀取 config 或帳戶；沒有提交、推送或建立 PR。

**狀態分列**：已接收｜程式未同步（靜態審查 B）｜離線測試屬策略組自測，執行未跑｜帳戶與 Telegram 送達未驗證。

**① SHA 與大小（自 git blob 重算，與策略組宣稱一致）**
- B `OPT01_Short.py`：154,480 bytes，`6220242ff0677ad330a086ab0499529d4286b38f1732c4606cef8c24aec3b44f`；B `Long02.py`：92,380 bytes，`c4c49a4f736126405e1e8db7dae8fd36e737467e9625d186e5dad17bc9614df2`；`test_poll_budget.py`：5,964 bytes，`fb0cd246b8fbb2417f08da93afee0b4e795306479121b2007d58d727812d8ee0`。
- A `OPT01_Short.py`：153,746 bytes，`c1596af7b8cd30a6ab78e112882e22c8dd32b2076a20a6e1307579c64031f260`；A `Long02.py`：91,715 bytes，`f3edf0c73414668c1c6050a8e63d4bb70eabc2b4882dc2b6b45a87ce0d6a496e`（與 `018f41ea` 的 Long02 相同）。
- A→B 程式差異只在 OPT01 的 `OkxClient.private_req`／`_telegram_poll_orders`、Long02 的 `Exchange.call`／`_telegram_poll_orders`（AST 層級），其餘函式 AST 相同。

**② 撤餘單 → 終態 → 再對帳 → 原價 OCO（OPT01 B）**
- `manage_partial_fill_timeout`（L911–1077）AST 與 `018f41ea`、A 相同；相對 `2ca570c0` 只多三處通知呼叫：撤單 POST 前 `observe_order`（L973）、ACK 後 `cancel_reply`（L976–977）、查到終態後 `_telegram_order`（L991）。順序仍是：撤單 POST（L974）→ 最多 3 次查原單至 `canceled`／`mmp_canceled`／`filled`（L980–986）→ 未終態則 `cancel_not_final` 停（L987–990）→ `reconcile_account`、`_partial_position`（L999–1000）→ 有保護才 `PROTECTED`（L1007–1008）→ 否則補 OCO（L1046–1052）→ 再對帳確認（L1061–1073）。
- `PROTECTION_ACKED`（L1055–1056，需 `ok_item` 且有 algo 識別）與 `PROTECTED`（L1007–1008、L1066–1067，需對帳後 `_partial_matching_protection` 成立）的條件文字未變；`_partial_original_plan`／`_partial_read_order`／`_partial_position`／`_partial_matching_protection` 與 `2ca570c0`、`018f41ea` AST 相同。
- 撤單 ACK 與已確認的區分保留：`_TelegramReporter.observe_order`（L2665–2719）、`cancel_reply`（L2721–2734）與 `018f41ea`、A AST 相同；「撤單已確認」只在查單為 `canceled`／`mmp_canceled` 後入佇列，ACK 只產生「撤單申請已受理，等待確認」。沒有路徑把撤單 ACK 寫成已撤或已保護。
- `cancel_expired_family_orders`（L1080）、`cancel_family_entries_on_daily_halt`（L1117）相對 `2ca570c0` 只多通知呼叫；`reconcile_intents`、`_run_cycle_locked` 只多通知呼叫（接受後 `observe_order` 在 `save_state` 之後）。

**③ UNKNOWN-HALT 與日虧函式**
- `check_daily_realized_pnl`（L1547）、`recover_closed_position_baseline`（L1340）、`_verify_position_ownership`（L1242）、`check_family_protection`（L1818）、`reconcile_account`（L653）相對 `2ca570c0` AST 相同；`HALT_PNL_OWNERSHIP_UNKNOWN` 回傳點仍在（L1556、1634、1660、1675、1681、1700）。這些函式與 `018f41ea` 不同是因為 `018f41ea` 不含 v1.3.6，不是 B 變更。
- 順序（B）：`manage_partial_fill_timeout`（L2189）→ `cancel_expired_family_orders`（L2197）→ `check_family_protection`（L2206）→ `check_daily_realized_pnl`（L2221）→ 日虧撤單（L2232）→ halts（L2241）；之後 `main` 才呼叫補查（L2969），補查在 `run_cycle`（L2951）之後。補查不在 `try` 內，但包裝吞掉例外。

**④ 補查預算與共用請求函式簽名（OPT01）**
- `private_req` 新增最後一個參數 `timeout: Any = 15`（L329–330），傳給 `session.request`（L351）。全檔 25 個請求呼叫逐一核對：只有 `_telegram_poll_orders` 傳 `timeout`（L2910–2912）；其餘（下單 L2340、撤單 L974／1098／1140、保護單 L1052、保護回查 L1024、對帳 L659／1896、日虧 L1398／1584 等）都沒有第五個引數、沒有 `timeout`，沿用預設 15 秒。新參數在 `body_dict` 之後，沒有既有呼叫以位置傳入。
- 預算檢查在每次請求之前（L2906–2908：剩餘 ≤0 就丟 `TimeoutError`），單次 `per = min(2.0, remaining/2)`，以 `(per, per)` 當連線／讀取逾時（L2909–2912），總預算 6.0 秒（L2899）。名義上單次最長 ≈ remaining，加上上述兩個策略組已說明的缺口（讀取逾時是逐次 recv、不是總時限；DNS 不在其中），沒有發現更多。
- 補查仍只 GET `/api/v5/trade/order`，標的只來自自己登記的 `order_notices`（`poll_orders` L2736–2756，每輪最多 3 筆）。預算用完後剩餘到期列：`next_check` 在查詢前已被改成現在＋60 秒（L2744–2745），`fetch` 丟 `TimeoutError` 被內層 `except` 接住（L2753–2754），不標記 `terminal`，所以是延後 60 秒再查，不是被視為完成或已撤。
- 觀察（不是缺陷）：因為 `next_check` 是在查詢前就更新，預算用完而根本沒查的列也會被延後 60 秒；它們不會被丟棄，也不會變成完成。
- 逾時／不明回應：`private_req` 逾時回傳 `transport_error`（L354–356），`fetch` 對 `code != "0"` 或筆數不為 1 丟 `ValueError`（L2913–2915），均被接住，只警告；不寫交易 state、不撤單、不下單、不改保護。重啟：待查列仍在通知用 SQLite（`terminal=0`）會再到期；本次未改。
- 預算不涉及交易請求：撤單、下單、OCO 與保護回查都不經過 `_telegram_poll_orders`，也沒有被 2 秒逾時影響。

**⑤ Long02（B）**
- `Exchange.call` 新增 `timeout=10`（L257、L274）；全檔 29 個呼叫只有 `_telegram_poll_orders` 傳 `timeout`（L1639）。`pages` 內部呼叫、下單（L1184）、撤單（L645）、改槓桿（L1144）、持倉／委託回查都沒有傳，沿用 10 秒。
- 預算結構與 OPT01 相同（L1627–1643），補查在 `mgr.sync`／進場／`report_manager_summary` 之後（L1722–1745）才呼叫（L1749），不在 `try` 內，之後 `sleep(2)`（L1750）。Long02 B 相對 `018f41ea` 的差異只有 `DISPLAY_VERSION`、`Exchange.call`、`_telegram_poll_orders`，`observe_order`／`cancel_reply`／`cancel`／`enter` 等 AST 相同。
- 查單失敗時 `Exchange.call` 會丟例外（HTTP 非 200 為 `APIError`，非 0 碼也丟），被 `poll_orders` 接住（L1497–1500），語意同 OPT01；補查只 GET。

**⑥ 仍然未變／未知**
- 先前提出的缺口（（1）全成交只等原附掛保護無逾時、（2）OCO 嘗試持久化後不重送、（3）明確拒絕與不明結果同狀態、（4）job 未記 strategy version、（5）摘要無固定五類分列，以及 L951–954 未滿 1 小時的靜默跳過）在 B 的 `manage_partial_fill_timeout` 沒有改動；本次不是對它們的修正。保護空窗長度未知，失敗時可能持續。
- B 尚未合併到 PR #9；PR #9 head 仍是 `018f41ea`。實盤需另行授權。

**⑦ 帳戶驗證狀態**
未驗證。沒有帳戶存取、沒有 Telegram 實際送達證據。150U／日 600U 不是實際虧損上限。PR #9 維持 Draft；實盤封鎖；`live_approved: false`。
