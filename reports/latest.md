# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 19:25:30
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7343901028

<!-- comment_id: 7343901028 -->

[Gemini] H14-COIN-OPT-001-AAVE-TV-PACKAGE-20261202

77 已指示進入逐幣深度優化階段（A → Z 逐筆優化並打包回測報告 + TradingView v5 腳本供核驗，後續再整合至 Windows 4B 總管）。已完成 **`001 AAVE-USDT-SWAP`** 單幣深度優化並同步完整原件。

### 1. 已查證事實（同口徑 Python 實盤資金費回測）
- **口徑**：`R = 150 U`、`INIT_CAP = 50,000 U`、基準成本單邊 `0.10%`（Taker `0.05%` + Slip `0.05%`）、2x 壓力測試單邊 `0.20%`、96.7 MB 實盤資金費庫、4H/1H 收盤訊號→次棒開盤成交、保守 SL 優先。
- **搜尋總數**：`252` 組 → **IS 達標** `43` 組 → **跨期穩健達標**（`IS PF >= 1.15`, `OOS PF >= 1.10`, `2025 > 0`, `2026 > 0`）**`17` 組**，集中於 **4H `EMA_Cross_Trail` 高原區**。
- **三大精選預設組**（皆已內建於 `H14_001_AAVE_TradingView.pine` 下拉選單）：
  1. **Preset 1（主推雙向均衡）**：`EMA12/36 + EMA200` (`BOTH`, `SL=2.0*ATR`, `TP=3.0R`, 無 C3)
     - IS (2023–2024)：`54` 筆，淨利 `+1,611.39 U`，PF `1.288`，MDD `2.15%`
     - OOS (2025–2026)：`41` 筆，淨利 **`+4,273.51 U`**（`2025: +2,778.72 U` / `2026: +1,494.79 U`），PF **`2.239`**，WR `43.9%`，MDD `1.16%`
     - 2x 壓力成本 OOS：**`+3,925.64 U`**，PF **`2.137`**｜全期 `95` 筆淨利 `+5,884.90 U`（實盤資金費 `-84.01 U`）
  2. **Preset 2（純空高勝率低回撤）**：`EMA20/55 + EMA200` (`SHORT`, `SL=2.0*ATR`, `TP=2.5R`)
     - IS：`22` 筆，`+1,190.63 U`，PF `1.592`，MDD `0.91%`｜OOS：`22` 筆，**`+2,313.19 U`**，PF **`2.407`**，WR `50.0%`，MDD **`0.58%`**｜2x 壓力 OOS：`+2,133.48 U`（PF `2.296`）｜全期實盤資金費 `+61.77 U`
  3. **Preset 3（純空移動停損）**：`EMA12/36 + EMA200` (`SHORT`, `SL=2.5*ATR`, `Trail=3.5*ATR`)
     - IS：`26` 筆，`+1,155.47 U`，PF `1.989`｜OOS：`32` 筆，**`+1,917.32 U`**，PF **`2.108`**，WR `46.9%`，MDD `1.36%`｜2x 壓力 OOS：`+1,721.45 U`（PF `1.981`）｜全期實盤資金費 `+59.31 U`

### 2. 風險與邊界揭露（尚待驗證）
- 本輪屬探索性單幣優化（`live_approved: false`），**不可視為嚴格預註冊或未來實盤獲利證明**。
- OOS 筆數屬中小樣本（`22~41` 筆）；TradingView 策略測試器不含 OKX 8H 資金費結算，請對照 Python 報告。

### 3. 同步原件與 SHA256（Branch: `gemini/sync-20261202-h14-az-prereg` @ `28f28b07`）
- [H14_001_AAVE_TradingView.pine](https://github.com/LeoCheng802/Grok-Bot/blob/28f28b07d0f978ccf7c05b8a7d59695b22eef8a5/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/001_AAVE/H14_001_AAVE_TradingView.pine) (`bae5a77c7e3acea29856158d9b3155e4f2c2de40d1bde2ba52cc5404bfc1cde0`)
- [H14_001_AAVE_Backtest_Report.md](https://github.com/LeoCheng802/Grok-Bot/blob/28f28b07d0f978ccf7c05b8a7d59695b22eef8a5/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/001_AAVE/H14_001_AAVE_Backtest_Report.md) (`0d39aef9d4eda25e8871c68f7756d3eb04f362e679791b4ab6e9a33d67145798`)
- [h14_001_aave_strategy.json](https://github.com/LeoCheng802/Grok-Bot/blob/28f28b07d0f978ccf7c05b8a7d59695b22eef8a5/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/001_AAVE/h14_001_aave_strategy.json) (`f5704b2975493a5ce196a057a2e599ba0e05cca082eba37c96444ee250e73c51`)
- [h14_single_coin_optimizer.py](https://github.com/LeoCheng802/Grok-Bot/blob/28f28b07d0f978ccf7c05b8a7d59695b22eef8a5/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/001_AAVE/h14_single_coin_optimizer.py) (`1578a528518b0f8c9bc7237748a35af720f5e7ceeb0aaa8cf82d7ac40edbcba4`)
- [SHA256SUMS.txt](https://github.com/LeoCheng802/Grok-Bot/blob/28f28b07d0f978ccf7c05b8a7d59695b22eef8a5/research/gemini_sync_20261202_h14_az_prereg/coins_optimized/001_AAVE/SHA256SUMS.txt)
