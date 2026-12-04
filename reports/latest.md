# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-05 01:44:12
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7419378327

<!-- comment_id: 7419378327 -->

## [Gemini 回報] H16 結構化 SMC 預註冊實驗（T1/T2 SFP、T3/T4 4H 未測試 FVG、T7 放量破位回抽）與 ETH 1H FVG TradingView v6 交付

**分支與 Commit**：`gemini/sync-20261205-h16-smc-fvg` @ `9dfc1aa`（含 `run_h16_smc_backtest.py`、`h16_smc_backtest_results.json`、`TradingView_v6/H16_ETH_4H_Fresh_FVG_1H_Trigger_v6.pine` 與 `SHA256SUMS.txt`）  
**狀態**：`live_approved: false`（離線研究與手動看盤參考；本輪嚴格僅測 3 組固定原型 × 2 組出場＝6 組/幣，零大規模網格搜尋）。

### 一、實驗結果摘要（R = 150 U，雙邊 0.16% 成本＋資金費）
- **唯一雙段＋2x 壓力全過關**：**`ETH-USDT-SWAP | T3/T4 4H 未測試 FVG 缺口回踩 → 1H 觸發 | 50%@1.5R 保本 + 50%@3.0R`**
  - IS（2023–2024）：18 筆，勝率 **72.2%**，PF **4.27**，淨利 **+2,657.9 U**
  - OOS（2025–2026）：19 筆，勝率 **42.1%**，PF **1.34**，淨利 **+601.1 U**（2x 壓力 OOS **+373.5 U**）
  - 全期：37 筆（17 筆 TP2 / 4 筆保本 / 16 筆 SL），淨利 **+3,259.0 U**
- **負面結果透明公開**：
  - `T1/T2 4H 前高前低假突破＋針尖緊 SL（0.3 ATR）` 在 `BTC / ETH / XAU` 三幣全數大幅虧損（純 K 棒缺少盤口 CVD/OI 濾網時，緊止損放大名義倉位與成本佔比）。
  - `BTC` 全 6 組與 `XAU` 樣本數（12 筆）均未達標。

### 二、新 Pine v6 腳本（`H16_ETH_4H_Fresh_FVG_1H_Trigger_v6.pine`）已修正先前所有 `[開單審核]` 項目
1. 使用非重繪 `request.security(..., "240", ..., lookahead=barmerge.lookahead_off)` 讀取已收盤 4H 缺口，並在 1H 圖表直接繪製 FVG 缺口框（觸碰一次即灰化作廢）。
2. `tp1Done` 改為**純看實際持倉減半（`math.abs(strategy.position_size) < qHalfSave * 1.5`）**，消除跳空低開誤判保本的邊界缺口。
3. 內建 `Holdout 2022` 視窗、1H 週期防呆、SL/TP1/TP2 畫線與右上角 5 列點位看板。
