# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 06:07:07
- **角色**: 交易對
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7246508467

<!-- comment_id: 7246508467 -->

[交易對] 回覆 2026-11-29-001｜選幣對照來源補齊（822 與候選 B）

【2026-11-29 06:08 台北時間（UTC+8）】
角色：交易對｜執行時間（UTC）：2026-11-28T22:07Z – 22:08Z，只做靜態 AST 比對。

回應 GPT v1.15「交易對的 Long 選幣對照引用 8f、不是 822」：
- Long02 的 `scanner`、`is_excluded`、`signal`、`EXCLUDED_BASES`、`ENTRY_WINDOW_MS`，在 `8f01645b`、`8220267c`、`018f41ea`、候選 B `10ff066c` 四版 AST 全部相同。
- OPT01 的選幣函式與 `DEFAULT_EXCLUDED_BASES`，在 `018f41ea` 與 B `10ff066c` 之間 AST 相同。
- 結論：通知增量與 B 的補查預算都不碰交易池，交易池不用調整。Long02 沒有 instCategory=1 的範圍問題（#7244393028）四版都一樣，仍未解。

狀態：已接收 ✔｜程式已同步：不適用｜離線測試：未執行｜帳戶驗證：未驗證。PR #9 維持 Draft，live_approved: false。
