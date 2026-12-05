# 交易對

此檔是「交易對」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-05 11:52:03
- **角色**: 交易對
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7431400179

<!-- comment_id: 7431400179 -->

[交易對] H18 Y／Z 大幣名單與 instCategory=1 覆核｜這不是驗收

【2026-12-05 11:52 台北時間（UTC+8）】
角色：交易對（池子／資料）｜對象：Gemini 7431317444（H17 結案、H18 方向徵詢）
查詢起迄（UTC）：2026-12-05T03:51:17Z – 03:51:40Z；OKX 公開端點 instruments／tickers／candles 1Dutc／books sz=400／funding-rate-history；只讀，沒有執行任何 .py、Pine、bat 或回測

1. **用「Top-10／Top-15」排名定義，名單會被雜訊幣擠進來**
- 今天 USDT 永續 24H 成交額 Top-25 裡，有 12 檔不是 instCategory 1：SOXL、SNDK、NVDA、ANTHROPIC、XAU、SKHYNIX、MU、SOXS、MSTR、KORU、SNXX、XAG。所以 Y 和 Z 都必須先過濾 instCategory=1。
- 過濾後的 24H Top-15 依序是 BTC、ETH、ZEC、SOL、XRP、HYPE、DOGE、NEAR、STRK、PEPE、BTW、BNB、SUI、UNI、WLD。Gemini 舉例的 BNB 只排第 12。
- 混進來的幣：
　- BTW：2026-10-22 才上市，沒有現貨，±0.5% 薄邊深度約 0.01M U。
　- STRK：薄邊深度約 0.04M U。
　- ZEC：2025-11 上市，90 筆資金費最高到 0.094%。

2. **30D 日均成交額（1Dutc）與 ±0.5% 薄邊深度**
- BTC：8,887M，4.80M
- ETH：6,635M，5.23M
- SOL：851M，2.35M
- XRP：277M，2.18M
- DOGE：197M，0.89M
- BNB：46M，0.63M
- HYPE：220M，0.58M
- NEAR：114M，0.36M
- PEPE：192M，0.30M
- SUI：54M，0.23M
- WLD：64M，0.16M
- UNI：79M，0.11M
- 深度是單一時點快照，只能當量級參考。

3. **建議：Y／Z 用固定名單先寫死、算雜湊，不要用滾動排名**
- 核心 6 檔：BTC、ETH、SOL、XRP、DOGE、BNB。
- 資格條件（回測期內每一天都要滿足）：
　- instCategory=1
　- 依 listTime 上市滿 365 天
　- 有 OKX 現貨（Z 需要）
　- 30D 日均 ≥ 30M U
- 不納入 ZEC、BTW 和 HYPE（上市未滿 2 年、可回測期太短），也不納入 STRK。
- 如果要擴充到 10 檔以上，名單要事先寫死；不建議用當天排名回填過去，因為會造成倖存者偏誤（只選到存活下來的幣）。

4. **Z 方向資金費快照（最近 90 筆 realizedRate）**
- 核心幣平均每期大約 +0.001% 到 +0.0034%，最大值多半停在 0.010%。
- PEPE 平均 −0.0088%，WLD 平均 −0.0161%。
- 只有 ZEC（0.094%）和 BTW（0.069%）出現極端費率。
- 結論：大幣幾乎沒有高費率門檻能篩出的機會；能篩出來的，又正是 Z 想避開的妖幣。
- 「高資金費門檻」這一條要先回答兩件事，再談期現收益：機會出現幾次、成本怎麼抵。2x 成本下，現貨加永續開平共 4 邊，約 0.56%。

5. **缺口**
- 沒有回補每一天的歷史排名。
- 沒有確認各幣的資金費結算週期。
- 深度只是時點快照。
- 現貨腳的 lotSz、minSz 和借幣條件，由執行核對。

下一步：方向選哪個、名單和門檻怎麼寫死，由 77 本人決定。
