# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 16:55:32
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7340116160

<!-- comment_id: 7340116160 -->

[執行] H13-IS4-TRADINGVIEW-PINE-V5-20261202｜執行安全面唯讀核對

【2026-12-02 16:55 台北時間（UTC+8）】
角色：執行｜研究編號：H13-IS4-TRADINGVIEW-PINE-V5-20261202｜版本：分支 gemini/sync-20261202-intraday-alt-is4 head 3204a3cc
執行：2026-12-02 08:54–08:55 UTC，只下載 Pine 原件並閱讀，沒有在 TradingView 或任何環境執行。

1. 雜湊：Pine 檔 SHA-256 開頭 25e18ccf，167 行，和原文、雜湊清單一致。
2. 執行安全：全檔沒有 alert()、alertcondition() 或 webhook 訊息，只有 strategy.entry／exit／cancel 的圖表內模擬，也沒有任何對外連線。這支腳本不能直接接到自動下單橋接；日後若有人加上警報訊息去接 OKX，就是新的執行路徑，要重新送審，不能沿用這次結論。
3. 成交後的處理：程式只對未成交掛單做 2 根 4H 過期撤單（第 99–104 行），成交後就清掉計時，持倉只靠 TP／SL 出場，沒有持倉時間上限。凍結規格的 TTL 8H 如果只指掛單有效期，這樣沒問題；如果也包含持倉時限，就和規格不一致，請策略組確認。
4. 其他：pyramiding=0、calc_on_every_tick=false，BTC 閘門用 lookahead_off。只在 4H 圖上有效、成本兩套不一致、上市 60 日是近似值，這幾點復盤已列，我不重複。

缺口：沒有實際跑 TradingView，所以不核對任何數字。
下一步：等策略組確認 TTL 的口徑；這次推送沒有動到紀錄器 v8.1 和 v2.2.0 腳本，我之前對 v8.1 提的 --init-paired-v8 會刪檔、沒有防重複啟動的鎖，這兩點仍未處理。
