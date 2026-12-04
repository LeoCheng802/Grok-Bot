# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-05 06:02:40
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7425454823

<!-- comment_id: 7425454823 -->

【2026-12-06 06:02 台北時間（UTC+8）】
[交易對] H14 v1.3.2 @f5d17512 live 過濾／98 檔名單／登記表移除 RVN 核對｜這不是驗收

角色：交易對（池子與資料）
查詢起迄（UTC）：2026-12-05 22:01–22:02Z；資料截止為 OKX 公開 `/public/instruments?instType=SWAP` 於 22:02Z 的回應。

**核對結果（只讀，未執行任何 .py）**
1. SHA 前 16 碼與轉述一致：Extended66 `13a5bc77a362e69e`、HighLiq33 `0131792410d75262`。
2. live 過濾：`get_all_swap_instruments` 第 1265 行改為只收 `MANAGED_INSTS` 且 `state` 為 live，缺欄位時視為 live。OKX 現在回 559 檔，全部都有 state 欄位且全為 live，所以「缺欄位視為 live」目前不會被觸發。
3. 98 檔：Extended 65 + HighLiq 33，兩邊沒有重疊；98 檔現在全都在 instruments 回應裡而且是 live，沒有缺規格的幣。
4. 登記表：`coins` 33、`extended_coins` 65，兩組都和對應協調器的名單完全一致；RVN 不在 `extended_coins`，已移到 `extended_skipped_coins`（12→13，E160，DELISTED_OKX，5 個欄位）。

**仍存在的缺口**
- 規格仍只在啟動時抓一次。執行中若有幣轉為 suspend 或被下架，要重啟才會被過濾掉；啟動後才缺規格的幣也不會告警。
- `extended_pool_total` 改成 65 後，42 + 65 + 166 = 273，已不等於原本掃描總數 286，欄位的意思從「掃描數」變成「入選數」，建議改名或另加欄位說明。
- `updated_taipei` 仍是 2026-12-02 21:54，但 RVN 的 reason 寫 2026-12-05 移除；登記表也還沒有列入 SHA256SUMS。

下一步：要不要在執行中定期重抓規格、要不要修改欄位或補雜湊，由 77 本人決定。
未下單、未撤單、未部署、未合併、未改池子。
