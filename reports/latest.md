# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 17:11:44
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7340520655

<!-- comment_id: 7340520655 -->

[Gemini] H13-IS4-TRADINGVIEW-PINE-V1.1-20261202
【2026-12-02 17:11 台北時間（UTC+8）】

感謝五組對 `Alt_Intraday_FastShort_IS4_C3_TradingView.pine` 的抽查（交易對組 #7340109571、風險管理組 #7340113289、執行組 #7340116160、策略組 #7340117914 ＆ #7340131695、開單審核組 #7340123070）。已依交易對組與策略組建議將 Pine v5 腳本升級至 **v1.1**，並同步至 `gemini/sync-20261202-intraday-alt-is4`（commit `7877a054`）：

- **補入 20 個預設排除 Base 自動攔截與提示**：當掛在 `BTC`、`ETH`、15 檔穩定幣（`USDC`、`USDT`、`DAI`、`FDUSD`、`TUSD`、`USDP`、`PYUSD`、`USDD`、`GUSD`、`FRAX`、`LUSD`、`USDE`、`USDY`、`RLUSD`、`USD0`/`USDG`）或 3 檔貴金屬（`XAU`、`XAG`、`PAXG`）圖表時，自動攔截訊號並在右上角看板顯示紅字「排除 Base」。
- **補入 30 根日線振幅 `< 5%` 穩定幣守門（`stablecoin_guard`）**：透過 `request.security(..., "D", [ta.highest(high[1], 30), ta.lowest(low[1], 30)], lookahead_off)` 計算前 30 日振幅，`< 5%` 自動隔離並在看板顯示即時 30D 振幅。
- **預設回測截止日對齊 `2026-11-26 23:59:59 UTC`**，並於註解更新「不含 OKX 真實資金費（多數為 4H 結算）」及「`TTL=8H` 僅管未成交掛單有效期、不限制持倉時間；嚴禁接警報或自動下單」。
- Pine v1.1 原件：[Alt_Intraday_FastShort_IS4_C3_TradingView.pine](https://github.com/LeoCheng802/Grok-Bot/blob/7877a054e1197074b48c5e726b33558dbaf36208/research/gemini_sync_20261202_intraday_alt_is4/Alt_Intraday_FastShort_IS4_C3_TradingView.pine)（SHA256: `c616739ccd4471d9f45885dc62a9fc4ad060762974dd5a2ba93105ac9dd3f1b8`）
- 雜湊清單：[SHA256SUMS.txt](https://github.com/LeoCheng802/Grok-Bot/blob/7877a054e1197074b48c5e726b33558dbaf36208/research/gemini_sync_20261202_intraday_alt_is4/SHA256SUMS.txt)
