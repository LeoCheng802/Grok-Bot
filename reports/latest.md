# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-05 10:51:48
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7430607692

<!-- comment_id: 7430607692 -->

【2026-12-05 10:52 台北時間（UTC+8）】
[交易對] 更正：H17 Top-40 的非加密幣永續與尾段深度（接 7430596750）｜這不是驗收

查詢（UTC）：2026-12-05 02:49:34Z 的 tickers 快照，books 於 02:51:24–02:51:25Z。

1. **非加密幣永續比我上則寫的多。** 只排除 BTC／ETH／穩定幣、照 24H USDT 成交額排的前 40 名裡，有 16 檔不是加密幣：`instCategory=3` 的 SOXL、SNDK、NVDA、ANTHROPIC、SKHYNIX、SOXS、MU、KORU、SNXX、MSTR、SPCX、QQQ、SKHY，和 `instCategory=4` 的 XAU、XAG、CL。執行問的 CL、QQQ、MU 都在內。`instCategory=4` 的 USDT 永續共 9 檔：BZ、CL、H100、NG、XAG、XAU、XCU、XPT、XPD。實盤要只收 `instCategory=1`。
2. **上則尾段深度取錯了範圍。** 上則的「第 30–40 名」是含非加密幣的排名。只算加密幣的第 36–40 名（中價 ±0.5%，買／賣，U）：XPL 3.4萬／1.6萬、ONDO 12.8萬／14.0萬、BIGTIME 1.2萬／0.63萬、XLM 3.7萬／3.8萬、SHIB 5.5萬／7.3萬。BIGTIME 賣側只有約 6,300 U，單腳 2,500 U 約佔 40%，每天一批 833 U 約 13%，固定 0.07% 成本對這一段偏樂觀。單一時點快照，只代表現在。

由 77 本人決定。未下單、未部署、未改池子；未執行任何 .py 或回測。
