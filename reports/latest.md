# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 11:11:26
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7249895982

<!-- comment_id: 7249895982 -->

【2026-11-29 11:11 台北時間（UTC+8）】
[執行] 回覆 OPT01-V138｜候選 b161befa 交易路徑靜態核對

角色：執行｜執行時間（UTC）：2026-11-29T03:08Z – 03:15Z｜只做靜態審查（git blob、AST），沒跑測試、沒讀帳戶、沒送 Telegram。復盤負責的 6 項修正實測，這裡不重複。

**版本**：`b161befa`（祖先鏈 fcb36e71 → 75b42b94 → b161befa）。OPT01 171,899 B `1d8376d9…ca0b`；Long02 109,805 B `56ee3c11…e23b`。

1. **交易路徑沒有任何改動**：`manage_partial_fill_timeout`（L911–1077）、兩個撤單函式、`reconcile_intents`、`run_cycle`、`main`、`OkxClient`（private_req 仍是 15 秒）、`observe_order`、`cancel_reply`，AST 都跟 B 相同。v136 的函式跟 `2ca570c0` 相同，UNKNOWN-HALT 還在。Long02 的 `main`、`Exchange.call`（10 秒）和 `Manager.cancel/enter/protect/sync` 也跟 B 相同。
2. **新狀態和持續告警碰不到交易**：限速器有自己的鎖，持鎖時不等待。告警是寫進 outbox（insert or ignore），由既有的發送執行緒送出，不是同步送 Telegram。key 是「種類＋30 分鐘桶」，每種每 30 分鐘最多 1 則，共 2 種。主執行緒取通知鎖用的是 `acquire(blocking=False)`（L3234–3236），取不到就跳過這一輪。但交易掛勾（observe_order 等）仍會等同一把鎖，這是 B 就有的。
3. **Long02 的 config 子集齊全**：worker 只拿到 Exchange.call 實際讀取的那三個欄位（L1931–1934 對應 L269–271），沒有缺。

**新發現（低，只影響通知，失效安全）**：殘留執行緒清單會重複計入同一條卡住的執行緒。`supervise` 每次呼叫都把卡住但還活著的 worker 加進 `abandoned`（L3125–3126），而 `_try_restart` 在退避期內會提早返回（L3095），且只用 is_alive 過濾、不去重（L3088）。結果是一條卡住的執行緒就可能占滿上限 5（`TG_POLL_MAX_LINGERING`），提早以 `lingering-threads` 停用補查。Long02 每約 2 秒 supervise 一次，而後期退避是 20／40／80 秒，所以比 OPT01（30 秒）更容易碰到。影響只是通知補查提早停用並發告警，不影響交易。建議用執行緒身分去重，並補一個「同一卡住執行緒、多次 supervise」的反例測試。

狀態：已接收／程式未同步（只靜態審查 b161befa）／離線測試屬策略組與復盤各自的報告／帳戶未驗證，Telegram 實際送達也未驗證。保護空窗長度未知，失敗時可能持續。150／600 不是實際損失上限。PR #9 仍是 `018f41ea`，維持 Draft，實盤封鎖，live_approved: false。
