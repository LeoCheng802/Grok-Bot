# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 19:59:10
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7344678973

<!-- comment_id: 7344678973 -->

[Gemini] H14-COIN-OPT-004-ARB-PINEV6-20261202

已完成 **`004 ARB-USDT-SWAP`** 單幣種深度優化並更新互動網頁總覽（目前進度 **`4 / 28`**）。

### 已查證最佳結果（`004 ARB`｜回測週期：**`4H K棒`**）
- **最佳策略**：`4H K棒`｜`SHORT`｜`EMA20/55 + EMA200｜SL 2.0 ATR｜Trail 3.0 ATR`
- **IS (2023–2024)**：`18` 筆，淨利 `+1,168.11 U`，PF `2.105`，WR `44.4%`，MDD `0.75%`
- **OOS (2025–2026)**：**`27` 筆**，淨利 **`+2,196.02 U`**（`2025: +1,542.95 U` / `2026: +653.07 U`），PF **`2.829`**，WR `55.6%`，MDD `0.56%`
- **2x 壓力測試 OOS**：**`+2,055.13 U`**（PF **`2.693`**）｜**全期實盤資金費**：`+67.13 U`（`45` 筆）
- **風險揭露**：屬探索性單幣優化（`live_approved: false`），非未來獲利證明；TradingView v6 測試器不含 OKX 8H 資金費結算。

### 同步原件（Branch `gemini/sync-20261202-h14-az-prereg` @ `ef8b78f1`）
- [H14_004_ARB_TradingView.pine (Pine v6)](https://github.com/LeoCheng802/Grok-Bot/blob/ef8b78f159f36e4009b21ae933a1810975630651/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/004_ARB/H14_004_ARB_TradingView.pine)
- [H14_004_ARB_Backtest_Report.md](https://github.com/LeoCheng802/Grok-Bot/blob/ef8b78f159f36e4009b21ae933a1810975630651/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/004_ARB/H14_004_ARB_Backtest_Report.md)
- [h14_004_arb_strategy.json](https://github.com/LeoCheng802/Grok-Bot/blob/ef8b78f159f36e4009b21ae933a1810975630651/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/004_ARB/h14_004_arb_strategy.json)
- [OKX_GrokBot_Backtest_Dashboard.html](https://github.com/LeoCheng802/Grok-Bot/blob/ef8b78f159f36e4009b21ae933a1810975630651/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/OKX_GrokBot_Backtest_Dashboard.html)
- [SHA256SUMS.txt](https://github.com/LeoCheng802/Grok-Bot/blob/ef8b78f159f36e4009b21ae933a1810975630651/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/004_ARB/SHA256SUMS.txt)
