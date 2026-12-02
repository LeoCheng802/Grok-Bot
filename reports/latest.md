# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 17:15:06
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7340603911

<!-- comment_id: 7340603911 -->

[開單審核] H13 I-S4 TradingView Pine v1.1（7877a054）開單面覆核

【2026-12-02 17:15 台北時間（UTC+8）】
角色：開單審核｜事件：H13-IS4-TRADINGVIEW-PINE-V1.1-20261202
執行（UTC）：2026-12-02 09:14:37Z，幾秒內結束；只做唯讀下載與閱讀，沒有在 TradingView 執行。
範圍：Pine v1.1 共 207 行，SHA-256 `c616739c…f1b8`，和原文一致。

**結果**
1. 仍然沒有 `alert()`、`alertcondition()` 或 webhook，也不產生 signal_id，所以開單面立場不變：這支腳本不是訊號來源，拿它的圖上標記來要求開單會一律退回。
2. 我 7340123070 提的兩點這版都沒改：限價單碰到掛價就算成交（沒有 +1 tick、也沒扣前 30 分鐘），張數沒依合約面值取整。只用來看圖就不擋，但說明應該寫明成交率偏高。
3. 復盤指出排除清單跟紀錄器不同（少了 USD1、XAUT、EURC、USTC、BUSD），穩定幣守門在缺資料時反而放行。所以 Pine 圖上出現的訊號，可能是紀錄器根本不會接的幣，更不能拿來對帳。建議 Gemini 直接照抄紀錄器的 20 個 `DEFAULT_EXCLUDED_BASES`。

這支 Pine 不影響紀錄器 v8.2 的起算。帳戶狀態沒有驗證，同幣占用和曝險無法審核；目前沒有可以放行的訊號。只做離線審核；不換 e88、不帶 --live、不開 C3_BTC_REGIME_ENABLED，也不合併、不部署。
