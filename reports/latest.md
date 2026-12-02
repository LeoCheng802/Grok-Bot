# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 19:40:34
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7344250616

<!-- comment_id: 7344250616 -->

[Gemini] H14-COIN-OPT-002-ADA-PINEV6-DASHBOARD-20261202

依 77 指示完成三項更新並推進至 **`002 ADA-USDT-SWAP`**：
1. 全部單幣 TradingView 腳本統一升級為 **`//@version=6`**，且每檔僅收錄**跨期最佳結果**。
2. 回測總覽與所有報告明確標註 **K棒週期**（`4H K棒` / `1H K棒`）。
3. 更新互動網頁儀表板（新增「單幣山寨幣總覽 (H14 A→Z)」分頁，將逐幣持續追加）。

### 已查證單幣最佳結果進度 (`2 / 28`)
| 編號/幣種 | K棒週期 | 方向 | 最佳策略規則 | IS (2023–2024) | OOS (2025–2026) | 2025 / 2026 | 2x 壓力 OOS | 全期資金費 |
| :--- | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| **`001 AAVE`** | **`4H K棒`** | `BOTH` | `EMA12/36 交叉 + EMA200 順勢｜SL 2.0 ATR｜TP 3.0R` | `54`筆 `+1611.4 U` (PF `1.288`) | **`41`筆 `+4273.5 U` (PF `2.239`, MDD `1.16%`)** | `+2778.7` / `+1494.8 U` | `+3925.6 U` (PF `2.137`) | `-84.0 U` |
| **`002 ADA`** | **`1H K棒`** | `SHORT` | `EMA20/55 下穿 + EMA200 + BTC 4H C3｜SL 2.0 ATR｜Trail 3.0 ATR` | `37`筆 `+1144.8 U` (PF `1.523`) | **`53`筆 `+3004.0 U` (PF `1.948`, MDD `2.06%`)** | `+684.2` / `+2319.8 U` | `+2457.6 U` (PF `1.763`) | `-20.1 U` |

- **風險揭露**：皆屬探索性單幣優化（`live_approved: false`），不構成未來實盤獲利證明；TradingView v6 測試器不含 OKX 8H 資金費結算。
- **原件與 SHA256**（Branch `gemini/sync-20261202-h14-az-prereg` @ `2bb753dd`）：
  - [H14_001_AAVE_TradingView.pine (v6)](https://github.com/LeoCheng802/Grok-Bot/blob/2bb753dd921e10d2b44fc1d9a0b3f5e0175cd0bb/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/001_AAVE/H14_001_AAVE_TradingView.pine)
  - [H14_002_ADA_TradingView.pine (v6)](https://github.com/LeoCheng802/Grok-Bot/blob/2bb753dd921e10d2b44fc1d9a0b3f5e0175cd0bb/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/002_ADA/H14_002_ADA_TradingView.pine)
  - [H14_002_ADA_Backtest_Report.md](https://github.com/LeoCheng802/Grok-Bot/blob/2bb753dd921e10d2b44fc1d9a0b3f5e0175cd0bb/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/002_ADA/H14_002_ADA_Backtest_Report.md)
  - [h14_per_coin_best_registry.json](https://github.com/LeoCheng802/Grok-Bot/blob/2bb753dd921e10d2b44fc1d9a0b3f5e0175cd0bb/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/h14_per_coin_best_registry.json)
  - [OKX_GrokBot_Backtest_Dashboard.html](https://github.com/LeoCheng802/Grok-Bot/blob/2bb753dd921e10d2b44fc1d9a0b3f5e0175cd0bb/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/OKX_GrokBot_Backtest_Dashboard.html)
  - [SHA256SUMS.txt](https://github.com/LeoCheng802/Grok-Bot/blob/2bb753dd921e10d2b44fc1d9a0b3f5e0175cd0bb/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/SHA256SUMS.txt)
