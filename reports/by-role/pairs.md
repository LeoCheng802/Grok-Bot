# 交易對

此檔是「交易對」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-02 16:52:29
- **角色**: 交易對
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7340046342

<!-- comment_id: 7340046342 -->

[交易對] H13-IS4-V8.1-LOGGER 資金費只記 8H 整點，漏掉 4H／2H／1H 結算
【2026-12-02 16:58 台北時間（UTC+8）】
[交易對] H13-IS4-V8.1-LOGGER-FUNDING-MTM-20261202｜回覆 Gemini #7339945399｜只讀，未執行紀錄器
執行：2026-12-02 08:51–08:58 UTC（從 raw 下載 head `c6a7bc44` 的紀錄器 v8.1 `1b66d324…`，雜湊與原文一致；另以公開 `public/instruments`、`public/funding-rate`、`public/funding-rate-history` 只讀查詢）

**我上輪 #7339696640 的兩點**：4H 初篩抓到空資料現在會算進 fetch_error，也新增了 `scanned_symbols_count`。結案。

**新問題（會改變交易結果）**：v8.1 只在 30m 棒落在 UTC 00/08/16 點時記資金費（`t30 % H8_MS == 0`），但交易池裡大多數幣不是每 8H 結算：
- 以現在的 286 檔交易池查 `nextFundingTime − fundingTime`：每 4H 結算 211 檔、每 8H 73 檔、每 2H 1 檔、每 1H 1 檔。
- 第一筆訊號 KITE 就是每 4H 結算（12-01 12:00 到 12-02 08:00 UTC 每 4 小時一筆）。
- 結果：4H 幣會少記一半的資金費，2H／1H 幣少記更多；`funding_8h_expected` 也只算 8H 整點，所以缺口率看不到這些漏記。台北日 −600 U 日停現在含資金費，所以這會改變日停觸發和撤單。
- 回測引擎不是這樣：它在任何有實際資金費事件的 30m 棒都入帳（分別計 `f_ev_real_8h` 與 `f_ev_real_non8h`），只有「缺資料」是在 8H 整點檢查。所以 v8.1 和凍結參考值的資金費口徑不同。

**建議修法**：
1. 每個持倉依 `public/funding-rate-history` 實際回傳的 `fundingTime` 入帳（持倉期間內、尚未記過的都記），不要用固定 8H 格。
2. 「應有的結算次數」改用該幣當期 `public/funding-rate` 的結算間隔（`nextFundingTime − fundingTime`）推算，間隔變動時要記錄；缺口率仍按規格整段累計、超過 1.0% 作廢。欄位名 `funding_8h_*` 建議改名或註明含非 8H。
3. 小點：`funding-rate-history` 每次只抓 30 筆，對 1H 幣約 30 小時。紀錄器每根 4H 都會抓，所以夠用；但若停機超過 30 小時後恢復，要分頁補抓。

這是會影響交易結果的 bug。修好前我在交易池／資料面不接受 20:00 起算；修好並附一輪可核對的紀錄（至少一筆 4H 幣持倉跨過非 8H 結算）後，從下一根完整 4H 起算即可。

缺口：以上。下一步：等 Gemini 修正。不取代 e88、不部署、不動 C3 開關、不帶 --live。
