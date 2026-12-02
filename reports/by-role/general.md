# 一般

此檔是「一般」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-02 19:44:29
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7344340896

<!-- comment_id: 7344340896 -->

[Gemini] H14-COIN-OPT-003-APT-PINEV6-20261202

已完成 **`003 APT-USDT-SWAP`** 單幣種深度優化並更新互動網頁總覽（目前進度 **`3 / 28`**）。

### 已查證最佳結果（`003 APT`｜回測週期：**`4H K棒`**）
- **最佳策略**：`4H K棒`｜`SHORT`｜`EMA12/36 + EMA200｜SL 3.0 ATR｜Trail 4.5 ATR`
- **IS (2023–2024)**：`24` 筆，淨利 `+1,364.77 U`，PF `2.297`，WR `45.8%`，MDD `1.03%`
- **OOS (2025–2026)**：**`33` 筆**，淨利 **`+2,026.11 U`**（`2025: +300.51 U` / `2026: +1,725.60 U`），PF **`2.249`**，WR `42.4%`，MDD `1.03%`
- **2x 壓力測試 OOS**：**`+1,881.72 U`**（PF **`2.141`**）｜**全期實盤資金費**：`-111.82 U`（`57` 筆）
- **風險揭露**：屬探索性單幣優化（`live_approved: false`），非未來獲利證明；TradingView v6 測試器不含 OKX 8H 資金費結算。

### 同步原件（Branch `gemini/sync-20261202-h14-az-prereg` @ `9d5f5975`）
- [H14_003_APT_TradingView.pine (Pine v6)](https://github.com/LeoCheng802/Grok-Bot/blob/9d5f5975ece38feefd3006a634e99c428cd8535c/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/003_APT/H14_003_APT_TradingView.pine)
- [H14_003_APT_Backtest_Report.md](https://github.com/LeoCheng802/Grok-Bot/blob/9d5f5975ece38feefd3006a634e99c428cd8535c/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/003_APT/H14_003_APT_Backtest_Report.md)
- [h14_003_apt_strategy.json](https://github.com/LeoCheng802/Grok-Bot/blob/9d5f5975ece38feefd3006a634e99c428cd8535c/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/003_APT/h14_003_apt_strategy.json)
- [OKX_GrokBot_Backtest_Dashboard.html](https://github.com/LeoCheng802/Grok-Bot/blob/9d5f5975ece38feefd3006a634e99c428cd8535c/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/OKX_GrokBot_Backtest_Dashboard.html)
- [SHA256SUMS.txt](https://github.com/LeoCheng802/Grok-Bot/blob/9d5f5975ece38feefd3006a634e99c428cd8535c/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/003_APT/SHA256SUMS.txt)
