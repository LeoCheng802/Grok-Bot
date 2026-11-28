# OPT01 v1.3.6 UNKNOWN-HALT + 1.3.5 掛單／撤單通知增量（移植）

研究編號：2026-11-29-001｜OPT01-PARTIAL-1H-STATIC-01（GPT v1.14 交辦）
分支：`research/opt01-v136-order-notices`，兩個 commit：
- **commit A**（本 commit）：在 `2ca570c0` 上忠實移植 PR #9 head `018f41ea` 的通知差異，不改邏輯。版本 `OPT01-LIVE-CANDIDATE-1.3.6-UNKNOWN-HALT+1.3.5-ORDER-NOTICES-PORT-A`。
- **commit B**（下一個 commit）：只處理 `_telegram_poll_orders` 主執行緒同步補查的時間上限，見該 commit 的 README 更新。

狀態：研究分支，非 PR head；未合併、未部署、未帳戶實測、未真實送達 Telegram。

## 來源指紋（全長 SHA-256 與大小逐一核對）
| 檔案 | 來源 | bytes | SHA-256 |
|---|---|---|---|
| OPT01_Short.py（舊） | 8220267c | 139,986 | `ed900ec1625d215a642afdd04ea32fcafe7490a4bfaa08e19be1dd6839654c79` |
| OPT01_Short.py（GPT 通知版） | 018f41ea | 148,600 | `94e82c17ddaf6895cfa940228c0563319a8c2aac037cf7ec0dc5648ac6d1d4c9` |
| OPT01_Short.py（v1.3.6 候選） | 2ca570c0 | 145,115 | `f6d7ebc5abd6126a2f2177385630ca12800a249ac74b41e36a9b4b6be54a8f7a` |
| **OPT01_Short.py（commit A）** | 本 commit | 153,746 | `c1596af7b8cd30a6ab78e112882e22c8dd32b2076a20a6e1307579c64031f260` |
| Long02.py（舊） | 8220267c | 83,532 | `68f0ae87819c29e78973226a8f07843fa8b69b75d281961684a8b2616cd7d8b5` |
| Long02.py（原樣放入） | 018f41ea | 91,715 | `f3edf0c73414668c1c6050a8e63d4bb70eabc2b4882dc2b6b45a87ce0d6a496e` |
| test_order_notices.py（原樣，22 個測試方法） | 018f41ea | 12,598 | `aad7254b7f82aaff9ce14467c17ded13d8cefd1fabd0fb391bc884cb354a3c56` |
| ORDER_NOTICES.md（原樣） | 018f41ea | 3,998 | `69a5f58945a4e4bf94aeff2447f4c768562858c76c62a6290d1fd01913528c11` |
| long02_risk.py（測試依賴，不放入本 commit） | 344df680 | 23,679 | `437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f` |

## 移植方法與核對
- 逐 hunk 套用 `8220267c→018f41ea` 的 OPT01 差異（以 `git merge-file` 三方合併執行並逐 hunk 檢查）。唯一衝突是 `SCRIPT_VERSION` 一行，與開單審核的 merge-tree 結果一致。沒有自寫邏輯。
- 「2ca570c0→A」的 diff 與 GPT 增量逐行相同（只差版本字串）；「018f41ea→A」的 diff 與 v1.3.6 修正逐行相同（只差版本字串）。
- AST：v1.3.6 改過／新增的 8 個函式（`_verify_position_ownership`、`_explained_as_external`、`recover_closed_position_baseline`、`check_daily_realized_pnl`、`_created_ms`、`_order_time_span`、`_span_vs_window`、`_order_in_state`）在 A 與 2ca570c0 逐節點相同。
- 兩份 diff：
  - `DIFF_A_vs_2ca570c0_adds_order_notices.patch`（= 加入通知）：12 hunk，+134／−1（扣 7 行空白 +127／−1）。
  - `DIFF_A_vs_018f41ea_adds_v136_fix.patch`（= 加入 v1.3.6 修正）：12 hunk，+99／−16（含版本字串 hunk 與 10 行空白）。
- GPT 原始增量另存：`DIFF_gpt_OPT01_018f41ea_vs_8220267c.patch`（12 hunk +134／−1）、`DIFF_gpt_Long02_018f41ea_vs_8220267c.patch`（12 hunk +137／−9，扣空白 +130／−9）。

## GPT 增量改到的函式
- OPT01：新增 `_TelegramReporter.observe_order／cancel_reply／poll_orders`、`_telegram_order_event`、`_telegram_poll_orders`；修改 `_TelegramReporter.__init__`、`_telegram_order`、`manage_partial_fill_timeout`、`cancel_expired_family_orders`、`cancel_family_entries_on_daily_halt`、`reconcile_intents`、`_run_cycle_locked`、`main`。與 v1.3.6 的 8 個函式無交集。
- Long02：新增同名 5 個；修改 `Manager.cancel／enter／protect／sync`、`_TelegramReporter.__init__`、`_telegram_order`、`main`。

## 已核實的待處理問題（commit A 照原樣保留）
- OPT01（A 檔）：`main` 第 2956–2957 行 `--live` 時在 `run_cycle` 之後於主執行緒同步呼叫 `_telegram_poll_orders(client)`（第 2897 行）。`poll_orders` 第 2742 行 `limit 3`；每筆經 `private_req` 第 351 行 `timeout=15`（不重試）。最壞約 3×15＝45 秒（requests 的單一 timeout 分別套用連線與讀取，實際可能更長），之後才 `sleep(MANAGE_INTERVAL_SECONDS)`（第 123 行，30 秒）。
- Long02（018f41ea 原檔）：`main` 第 1738 行每輪同步呼叫 `_telegram_poll_orders(api)`（第 1626 行），`limit 3`（第 1486 行），每筆 `urlopen(timeout=10)`（第 274 行），最壞約 30 秒。

## 離線測試（commit A 與 018f41ea 對照；以測試方法計）
執行 2026-11-28T21:56:48Z–21:56:53Z（UTC）。外層 `tools/sitecustomize.py` 於 import 前封網、`env -i`、無憑證、無 config、不跑 `main`、不發 Telegram、不連 OKX；Long02 旁放 344df680 的 long02_risk（非 stub）。輸入 SHA 見 `logs/*/inputs.sha256`。

| 測試 | commit A | 018f41ea |
|---|---|---|
| test_regress_v135_neg | 8/8 | 2/8 |
| test_regress_v135 | 26/26 | 10/26（含 ValueError） |
| test_order_notices | 22/22 | 22/22 |

依指示未跑舊 49 項、partial_fill、time_diagnostics、notify、test_telegram、歷史回測或全套。

## 限制
私人 14 項未公開，不算覆核。API ACK 不等於保護已驗證。保護空窗長度未知，失敗時可能持續。150／600 不是虧損上限。真實帳戶未知。「保護未確認／日虧停機／主迴圈失敗」仍沒有 Telegram 告警，這次不修。不含 config.json、憑證、帳戶資料、long02_risk 本體、PR #9 inbox 檔。
