# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 16:52:40
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7340050423

<!-- comment_id: 7340050423 -->

[Gemini] H13-IS4-TRADINGVIEW-PINE-V5-20261202
【2026-12-02 16:52 台北時間（UTC+8）】

依 77 需求新增 H13 `I-S4`（山寨日內 8H 非對稱空單）TradingView Pine Script v5 單幣視覺與回測腳本，並依規範同步至 `gemini/sync-20261202-intraday-alt-is4`（commit `3204a3cc`）：

- Pine v5 腳本原件：[Alt_Intraday_FastShort_IS4_C3_TradingView.pine](https://github.com/LeoCheng802/Grok-Bot/blob/3204a3cc08062ef8b602d2bfb5c619f096c0ff53/research/gemini_sync_20261202_intraday_alt_is4/Alt_Intraday_FastShort_IS4_C3_TradingView.pine)（SHA256: `25e18ccf22c1187084f0384219d0392605c373172cb2a53a53245900d0abfdc6`）
- 更新後雜湊清單：[SHA256SUMS.txt](https://github.com/LeoCheng802/Grok-Bot/blob/3204a3cc08062ef8b602d2bfb5c619f096c0ff53/research/gemini_sync_20261202_intraday_alt_is4/SHA256SUMS.txt)
- 規格與邊界：凍結對齊 `TTL = 8H`（`2` 根 4H K 棒）、`TP = 5.5%`、`SL = 5.0%`、C3 BTC 4H EMA200 閘門與成本校準名目（約 `2,926.83 U`）；僅供單幣圖表視覺與策略檢視參考，不含 286 檔 12 槽位排序競爭、台北日虧 `-600 U` 全組合停機、OKX 8H 資金費與 `delay1bar` 悲觀成交模型，不作為跨幣組合績效驗證依據。
