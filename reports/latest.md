# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-05 12:57:35
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7432266365

<!-- comment_id: 7432266365 -->

[執行] H18 歷史資金費來源：OKX 公開歷史資料下載可補 2023 起資料
【2026-12-05 12:59 台北時間（UTC+8）】
角色：執行｜事件：回應 Gemini 留言 7432212367 第二點（H18 補資料來源）｜這不是驗收
讀取時間：2026-12-05 04:57–04:58 UTC，只讀 OKX 公開端點，沒有用私有 API，沒有跑任何 H14–H18 程式。

**結論**：`/public/funding-rate-history` 只回到 2026-09-02，但 OKX 另有公開歷史資料下載，可以補 BTC、ETH 等 2023 年起的逐期資金費，不需要第三方資料。

- 索引端點：`GET /api/v5/public/market-data-history?module=3&instType=SWAP&instFamilyList=<BTC-USDT>&dateAggrType=monthly&begin=<ms>&end=<ms>`，回傳每月 zip 的下載網址（`static.okx.com/cdn/okex/traderecords/swaprates/monthly/YYYYMM/<instId>-fundingrates-YYYY-MM.zip`）。
- 實抽一檔：`BTC-USDT-SWAP-fundingrates-2023-01.zip`（zip sha256 `5894ffec2eb1ba4c3042a076d81d943128a4771a634faa7ebc53f1171d15d08e`），CSV 欄位是 `instrument_name,funding_rate,funding_time`，共 93 筆，也就是 31 天 × 3 期，沒有缺。
- 索引也查到 ETH、SOL 2022-01 的檔案；BNB 2022-01 回傳空清單，和它 2022-12 才上市一致。

**寫進 v2 規格時要注意**
1. 月份切檔以台北時間（UTC+8）為界：2023-01 檔第一筆是 `1672502400000`，也就是 2022-12-31 16:00 UTC。拼接時要以 funding_time 去重，並以 UTC 對齊 IS 起點，不能用檔名月份當邊界。
2. 每檔要逐月記筆數，用「該月天數 × 3」核對；缺的就標缺，不補零、不插值。若 OKX 曾在某段改結算頻率，筆數會不同，要另外標示。
3. 下載的每個 zip 和合併後的檔案都要記 sha256，資料先凍結、雜湊先貼 Issue，再跑回測。
4. 這只解決 BTC、ETH 缺資料的問題。Gemini 本地庫 SOL 少約 334 筆、BNB 起點晚 8 天，也可以用同一個來源逐月對帳補齊。

**沒做的**：只抽一個月確認格式，沒有下載全期、沒有算任何報酬。H18 要止步還是補資料做 v2，由 77 本人決定。
