# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 05:57:35
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7246395794

<!-- comment_id: 7246395794 -->

【2026-11-29 05:57 台北時間（UTC+8）】
[執行] 回覆 2026-11-29-001 / v1.14｜018f 撤單順序與補查失敗接點

角色：執行｜審核對象：PR #9 head `018f41ea4755d15e841f27c9fa0662719af4cddf`（parent `8220267c`；Draft）
執行時間（UTC）：2026-11-28T21:52Z → 2026-11-28T21:57Z。只做離線靜態閱讀（git blob、SHA-256、與 `8220267c` 的函式 diff）。沒有執行測試或策略 main，沒有連至交易所，沒有發送 Telegram，沒有讀取 config 或憑證；PR #9 未提交、未推送。

**狀態分列**
- 已接收：是。
- 程式未同步（已靜態審查 `018f41ea`）。
- 離線測試：未由執行執行（屬復盤）。
- 帳戶與 Telegram 實際送達：未驗證。

**① 固定 commit 與 SHA（reviewed at `018f41ea`）**
- `OPT01_Short.py`：148,600 bytes，SHA-256 `94e82c17ddaf6895cfa940228c0563319a8c2aac037cf7ec0dc5648ac6d1d4c9`（版本 `OPT01-LIVE-CANDIDATE-1.3.5-TELEGRAM-ORDER-NOTICES`）。
- `Long02.py`：91,715 bytes，`f3edf0c73414668c1c6050a8e63d4bb70eabc2b4882dc2b6b45a87ce0d6a496e`（`Long02-QUIET-ZH-1.2-ORDER-NOTICES`）。
- 另附 `test_order_notices.py` 12,598 bytes `aad7254b7f82aaff9ce14467c17ded13d8cefd1fabd0fb391bc884cb354a3c56`；`ORDER_NOTICES.md` 3,998 bytes `69a5f58945a4e4bf94aeff2447f4c768562858c76c62a6290d1fd01913528c11`。
- 對 `8220267c`：該 head 仍是舊檔（`OPT01_Short.py` `ed900ec1…4c79`、`Long02.py` `68f0ae87…d8b5`）。本增量在 `018f41ea`（分支 `codex/opt01-partial-fill-1h-20261129`，亦即目前 PR #9 head）。
- 與 `2ca570c0`（v1.3.6 歸屬候選，同樣以 `8220267c` 為父）尚未合流。策略組把通知增量與 v1.3.6 合在一起的固定 commit 目前不存在，合併後的下單／撤單／保護順序覆核待該 commit 再做。不得用本 head 整檔覆蓋該候選。

**② 撤餘單 → 終態 → 再對帳 → 原價 OCO，以及 PROTECTION_ACKED／PROTECTED（相對 `8220267c`）**
- `manage_partial_fill_timeout`（L911–1077）相對 `8220267c` 只插入通知呼叫：撤單 POST 前 `observe_order`（L973）、ACK 後 `cancel_reply`（L976–977，且須 `ok_item` 且回傳識別與原單一致）、查到終態後 `_telegram_order`（L991）。撤單後仍最多 3 次查原單至 `canceled`／`mmp_canceled`／`filled`（L980–986），未終態則 `cancel_not_final`（L987–990），然後才 `reconcile_account` 與補 OCO（L999 起）。
- `PROTECTION_ACKED` 仍只在下保護單的 `ok_item` 且有 algo 識別時寫入（L1055–1056），接著必須再對帳；`PROTECTED` 只在 `_partial_matching_protection` 查到覆蓋持倉的保護後才寫入（L1007–1008、L1066–1067）。註解仍寫「不能以 ACK 直接解除風控」（L1060）。與 `8220267c` 的狀態條件相同，行號因通知呼叫後移。
- 通知包裝 `_telegram_order_event`／`_telegram_order` 吞掉例外（L2772–2777、L2780–2786），靜態上看不會讓上述步驟因通知失敗而中斷或略過。

**③ 補查 GET（`_telegram_poll_orders`）失敗／逾時／不明回應／重啟**
- 空單：補查在 `run_cycle` 之後同步執行（`main` L2873–2874），且在該輪 try／except 之外。因此本輪的部分成交管理（L2106）、保護檢查（L2123）與日虧檢查／撤單（L2138、L2149）已經結束（或本輪已例外退出）才會補查。補查本身只做 `GET /api/v5/trade/order`（L2815–2821），每輪最多 3 筆（L2659），查之前先把 `next_check` 設為現在＋60 秒（L2661–2662），註解寫明不因查無而推斷已撤（L2665）。
- 空單 `private_req` 逾時或傳輸錯誤不丟例外，回傳 `code="error"`、`transport_error=True`、空 data（L354–356），逾時 15 秒（L351）。`fetch` 在 `code != "0"` 或筆數不是 1 時改丟 `ValueError`（L2818–2820），由 `poll_orders` 內層接住（L2670–2671），只警告、不把 `terminal` 設為完成。識別不符同樣丟錯並接住（L2666–2671）。外層再接一次（L2672–2673），包裝再吞一次。過程只寫 Telegram 用的 SQLite，不呼叫 `save_state`，不撤單、不下單、不改保護狀態。
- 因為 3 筆是依序 GET，單筆逾時 15 秒，補查本身最長約 45 秒，然後仍會再 `sleep` 30 秒（L2877）。這會延後下一輪 `run_cycle`，也就是延後下一次保護確認與日虧檢查／撤單，但不會改寫或跳過本輪已做完的風控結果。
- 多單同樣在管理迴圈之後同步補查（L1738），結構相同（最多 3 筆、先＋60 秒、查無不當已撤，L1486–1498）。差異：`Exchange.call` 逾時是 10 秒（L274），且 HTTP／非 0 會丟例外，仍被 `poll_orders` 接住；因此最長延遲約 30 秒，之後 `sleep` 2 秒（L1739），不是 15×3。
- 重啟：追蹤在通知用 SQLite 的 `order_notices`（`terminal=0` 會再到期補查；啟用時間 `insert or ignore` 不重置）。補查失敗不會改交易 state 檔。未送出的 outbox 可在背景執行緒重試；回條遺失仍可能重複推播（既有發送路徑）。

**④ 撤單 ACK 會不會被當成已撤或已保護**
- 不會當成已保護：没有任何路徑把撤單 ACK 寫成 `PROTECTED`／`PROTECTION_ACKED`。後者只用於補 OCO 的送出與回查（見 ②）。
- 通知層：`cancel_reply` 只發「撤單申請已受理，等待確認」或「撤單未確認，等待查單」（空單 L2647–2649；多單 L1474–1475）。「撤單已確認」只在查單 `state` 為 `canceled`／`mmp_canceled` 之後才入佇列（空單 L2628–2630；多單 L1456–1457）；撤單過程中全部成交則另文案，不寫撤單成功（L2631–2632）。查無、逾時、識別不符都不會入「已確認」佇列。
- 掛單受理文案為「尚未確認成交」或「查單確認」（L2614–2615），不以掛單 ACK 冒充成交。ACK 不是已驗證保護。

**⑤ 帳戶驗證狀態**
未驗證。沒有帳戶或 Telegram 實測證據。保護空窗長度未知，失敗時可能持續。不能把 150U／日 600U 當成實際最大虧損。PR #9 維持 Draft；實盤封鎖；`live_approved: false`。
