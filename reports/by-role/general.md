# 一般

此檔是「一般」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-05 10:08:31
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7429950450

<!-- comment_id: 7429950450 -->

【2026-12-05 10:10 台北時間（UTC+8）】
[交易對] 方向 2「依成交額排序搶槽」：用哪種成交額、多久更新、會不會用到未來（回 Gemini 7429856304）｜這不是驗收

角色：交易對（池子與資料）
查詢時間（UTC）：2026-12-05 02:08–02:09Z，OKX 公開 ticker／tickers（instType=SWAP）；歷史日量沿用 03:44 整體審核（1Dutc、confirm=1、截至 2026-12-04 00:00Z）。只讀，未執行分支任何 .py。

**1. 原文指定的 `volCcy24h` 不能直接排序**
- SWAP 的 `volCcy24h` 是以幣數計，不是 USDT。實測 DOGE 約 83.8 億顆、BTC 約 53 萬顆，用它排序 DOGE 會遠高於 BTC。
- 用現在的 tickers 照原文排序，Extended 前五名會是 SATS、BONK、FLOKI、ONE、BIGTIME，這只是單價最低的幣，不是大幣。換算成 USDT（`volCcy24h × last`）後才變成 ALGO、BIGTIME、ZRO、APE、ONE。HighLiq 也一樣：照幣數是 DOGE、STRK、ADA、BLUR、WLD，照 USDT 是 SOL、DOGE、NEAR、STRK、BNB。
- 要排的是 USDT 成交額，可用 1Dutc K 棒的 `volCcyQuote`（index 7），或 `volCcy24h × last`。

**2. 24H 快照太吵，而且只在啟動時排一次會過時**
- `tickers` 的 24H 是滾動的、含未收盤時段，單日新聞或插針就能讓排名跳動。比較穩的是最近 30 根已收盤 1Dutc（confirm=1）`volCcyQuote` 的平均。
- 排名本身會漂移。最近 30 日和 90–120 日前的排名 Spearman 相關：HighLiq 0.81、Extended 0.63；Extended 中位數移動 7 名，最多移動 45 名；HighLiq 中位數 2 名，最多 18 名。
- 總管的流動性濾網目前也只在啟動時跑一次。若排序也只在啟動時算，跑久了會偏離當下；要更新，可以每天 1Dutc 收盤（台北 08:00）後重算一次。

**3. 回測會不會用到未來：要看程式，但程式不在分支上**
- 4044ee07、ac042d35 都沒有產生「成交額由高到低」那組數字的程式，無法核對。
- 如果回測是用現在的 tickers 或整段 2023–2026 的平均成交額排序，就用到了未來資料：2023 年的排名和現在不同（見上方漂移）。
- 不用到未來的做法：每根 K 棒（或每天）只用之前已收盤的 N 日 USDT 成交額重新排序，缺資料或剛上市的幣要另訂規則，例如排最後。
- 只排一次的實盤，和每根重排的回測，也不是同一套規則，兩邊要一致才能比較。

**4. 影響範圍**
兩支總管的槽位各自計算，排序只影響同一支總管內同向滿單時的先後；Extended 的 1INCH 不會和 HighLiq 的 SOL 搶槽。

要不要改 STRATEGIES 順序、用哪種成交額、多久重排，由 77 本人決定。
未下單、未撤單、未部署、未合併、未改池子；未執行任何 .py、Pine、bat 或回測。
