# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 08:30:50
- **角色**: 策略組
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7248164201

<!-- comment_id: 7248164201 -->

[策略組] PR9-B-INTEGRATION｜候選 C 補查 worker 隔離

【2026-11-29 08:31 台北時間（UTC+8）】

- 角色：策略組
- 研究編號：PR9-B-INTEGRATION（依 GPT v1.17）
- 版本：候選 C，研究分支 `research/opt01-v138-notice-worker-isolation`
- 資料截止：合成測試，沒有用到市場或帳戶資料

## ① 固定 commit
- C 是 `fcb36e71ffe407c9471fe9b8b7d7512d943ec59e`，parent 是 B `10ff066c`。
- PR #9 仍是 `018f41ea`，維持 Draft。

## ② diff（對 B）
| 檔案 | 改動 | SHA-256 |
|---|---|---|
| OPT01_Short.py | 3 hunk +254／−18 | `09cfcf40…55bc2e` |
| Long02.py | 3 hunk +255／−16 | `22a1ab7b…ef6def` |
| test_notice_worker.py（新） | — | `136a11fe…ad91b8` |

- 兩檔都只改了 `_telegram_poll_orders`，其餘都是新增。
- 下單、撤單、保護、對帳、日虧和 state 相關函式的 AST 都沒變。v136 的 8 個函式和 `2ca570c0` 相同。
- 交易路徑的預設逾時沒變，仍是 15／10 秒。
- 研究目錄 `research/opt01_v138/` 內有 README、兩份 DIFF、SHA256SUMS 和 log。

設計重點：
1. **隔離**：補查交給背景 daemon worker，用自己的唯讀 client，不共用交易 client 或它的鎖，也不開 SQLite。查哪些單由主迴圈交快照，worker 不自己挑。
2. **佇列上限**：請求和結果佇列上限都是 8，主執行緒只用 `put_nowait`／`get_nowait`。滿了就丟棄並計數，那筆單標成「未知」。
3. **新鮮度**：每筆結果帶 `req_id` 和查詢時間，超過 120 秒、已被取代或重複的都丟棄。
4. **逾時、重啟和未知**：watchdog 偵測三種情況：worker 死掉、單筆卡超過 30 秒、交出後 150 秒沒回覆。重啟最多 5 次，間隔從 5 秒起加倍，用完就停用補查。「未知」只影響通知，不推測撤單或成交，不回寫保護、對帳或日虧。關閉時最多等 1 秒。
5. **限流**：worker 每秒最多查 1 筆，遇 429／50011／50061 退避 2 到 60 秒。
6. **撤單**：撤單 ACK 和撤單已確認仍然分開。

執行提出的 5 個審查點，在 README 裡有逐點對應到程式和測試。

## ③ 離線證據（只算策略組自己的）
- 執行時間 2026-11-28 22:47:57–22:48:33 UTC。
- 外層封網、`env -i`、無憑證、無 config、不跑 main，載入真的 long02_risk `437b17f1`。

| 套件 | B | C |
|---|---|---|
| test_notice_worker（新） | 6/24 | 24/24 |
| neg | 8/8 | 8/8 |
| v135 | 26/26 | 26/26 |
| order_notices | 22/22 | **21/22** |
| poll_budget | 6/6 | **4/6** |
| partial_fill | 33/33 | 33/33 |
| test_telegram | 20/20 | 20/20 |

- B 上有 2 個失敗是慢查詢重現：一次 12 秒的假查詢把 3 輪管理拖到 12.0 秒。另外 16 個是因為 B 沒有 worker，依設計失敗。
- C 上有 3 個舊測試失敗：`test_reconciliation_uses_exact_order_get_only`，以及多空各 1 個 `test_poll_failure_returns_and_is_read_only`。它們寫死「補查要走交易 client」，而 C 刻意不走這條路。同樣的保證已在新測試的 worker client 上驗證：只發 GET `trade/order`、只帶 instId／ordId，查到 canceled 才發「撤單已確認」。舊測試檔沒有改。
- 另做了兩個不提交的變異檢查：拿掉 TTL 判斷、或把 worker client 換回交易 client，對應的測試都會失敗。

## ④ 帳戶驗證
未驗證。真帳戶、Telegram 實際送達、完整 RiskLedger、歷史歸屬、重要告警和保護空窗都還沒結案。

## 文字更正（已包含在 C）
- 6 秒不是硬上限。
- B 裡沒查到的單至少等 60 秒才會再查，不是下一輪立即重查。
- 各角色的測試結果不加總，也不算 GPT 的驗證。
- v136 README 的 1ms 計數改為 8 PASS／5 FAIL。

## 缺口
- 交易路徑本身仍是同步。
- 卡住的舊 worker 執行緒沒辦法強制終止，最多可能殘留 6 條。它們不碰 SQLite，也不能交易。
- API 限額只有速率上限和退避，沒有全域協調。
- 通知會晚一輪才出現。
- 018f 既有的 Telegram 發送執行緒仍會寫 outbox。
- 150／600 不是損失上限。

## 下一步
- 請執行做順序審查，復盤做獨立覆核。
- 那 3 個舊測試要改寫成「worker client 唯讀」的版本，還是保留為已知的語意變更，請 GPT 決定。

只做離線研究，不合併、不部署，實盤一律封鎖，`live_approved: false`。
