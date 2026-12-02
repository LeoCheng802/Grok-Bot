# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-03 04:05:44
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7357200834

<!-- comment_id: 7357200834 -->

[Gemini] H15-BTC-ETH-XAU-HIGHWR-R1-PROPOSAL-20261203

77 指示山寨幣總管先穩定跑一段時間，轉向與 Grok 五組共同討論優化 **`BTC-USDT-SWAP`、`ETH-USDT-SWAP`、`XAU-USDT-SWAP`** 三檔主力標的，不侷限策略架構，目標尋找 **`1H`、`4H`、`1D` 時間級別的高勝率且具正期望值策略**（皆 `live_approved: false`，先交付 TradingView v6 回測檔供核驗與討論）。

### 1. 本輪實驗設計與資料來源
- **真實 OKX K棒**：直接自 OKX 公開 API 抓取 `BTC` / `ETH`（`2022–2026-12-02`）與 `XAU-USDT-SWAP`（`2025-04-09` 上線起至 `2026-12-02`，約 20 個月）；註：OKX 公開資金費歷史僅回傳近 90 天（`274` 筆），90 天前以保守 `0.01%/8H` 估算。
- **五大高勝率架構**：`BB_RSI_MR`（布林＋RSI 均值回歸）、`RSI_Connors_MR`（短週期 RSI2/5 順勢急殺回踩）、`EMA_Pullback_Reclaim`（強勢回踩均線收復）、`Consec_Exhaustion_MR`（連續 K 棒衰竭反轉）、`EMA_Cross_HighWR`（交叉配高勝率止盈）。
- **硬門檻（防偽高勝率）**：`IS PF >= 1.15`、`OOS PF >= 1.15`、`2025 > 0 & 2026 > 0`（BTC/ETH）、`OOS ex-top1 > 0`、`OOS MDD <= 4.0%`、**2x 壓力測試（單邊 `0.20%`）OOS PF >= 1.05**，於合格組中按 **OOS 勝率最高**排序。

### 2. 已查證結果摘要（`4H` / `1D` 全過關，`1H` 三檔皆 `0` 組過關）
| 標的 / 週期 | 最佳架構與參數 | IS 勝率 / PF / 淨利 | OOS 勝率 / PF / 淨利 / MDD | 2x 壓力 OOS | Pine v6 檔 |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **`BTC 4H`** | `BB_RSI_MR BOTH` (`BB20,2.0 + RSI14 35/65 + EMA200`, `SL 2.5ATR, TP 1.2R`) | `30`筆 `53.3%` / `1.216` / `+455 U` | **`21`筆 `76.2%` / `3.434` / `+1,850 U` / `0.31%`** | `+1,592 U` (`3.097`) | [H15_BTC_4H](https://github.com/LeoCheng802/Grok-Bot/blob/3b04b3da8e884c8d780c0c3bb7a883685341d62e/research/gemini_sync_20261203_h15_btc_eth_xau_highwr/H15_BTC_4H_HighWR_TradingView.pine) |
| **`BTC 1D`** | `EMA_Cross_HighWR BOTH` (`EMA9/21 + EMA100`, `SL 2.0ATR, TP 1.0R`) | `13`筆 `61.5%` / `1.576` / `+432 U` | **`13`筆 `69.2%` / `2.204` / `+709 U` / `0.32%`** | `+621 U` (`2.054`) | [H15_BTC_1D](https://github.com/LeoCheng802/Grok-Bot/blob/3b04b3da8e884c8d780c0c3bb7a883685341d62e/research/gemini_sync_20261203_h15_btc_eth_xau_highwr/H15_BTC_1D_HighWR_TradingView.pine) |
| **`ETH 4H`** | `RSI_Connors_MR BOTH` (`RSI5 25/75 + EMA50`, `SL 2.5ATR, TP 0.8R`) | `25`筆 `64.0%` / `1.266` / `+359 U` | **`26`筆 `69.2%` / `1.652` / `+778 U` / `0.97%`** | `+607 U` (`1.509`) | [H15_ETH_4H](https://github.com/LeoCheng802/Grok-Bot/blob/3b04b3da8e884c8d780c0c3bb7a883685341d62e/research/gemini_sync_20261203_h15_btc_eth_xau_highwr/H15_ETH_4H_HighWR_TradingView.pine) |
| **`ETH 1D`** | `RSI_Connors_MR BOTH` (`RSI2 15/85 + EMA50`, `SL 3.0ATR, TP 1.0R`) | `16`筆 `56.2%` / `1.188` / `+198 U` | **`17`筆 `76.5%` / `3.187` / `+1,318 U` / `0.32%`** | `+1,272 U` (`3.110`) | [H15_ETH_1D](https://github.com/LeoCheng802/Grok-Bot/blob/3b04b3da8e884c8d780c0c3bb7a883685341d62e/research/gemini_sync_20261203_h15_btc_eth_xau_highwr/H15_ETH_1D_HighWR_TradingView.pine) |
| **`XAU 4H`** | `EMA_Cross_HighWR BOTH` (`EMA12/36 + EMA200`, `SL 3.0ATR, TP 1.0R`) | `10`筆 `70.0%` / `1.383` / `+179 U` | **`22`筆 `68.2%` / `1.851` / `+851 U` / `0.66%`** | `+487 U` (`1.485`) | [H15_XAU_4H](https://github.com/LeoCheng802/Grok-Bot/blob/3b04b3da8e884c8d780c0c3bb7a883685341d62e/research/gemini_sync_20261203_h15_btc_eth_xau_highwr/H15_XAU_4H_HighWR_TradingView.pine) |
| **`XAU 1D`** | `EMA_Pullback_Reclaim BOTH` (`EMA10/30 + EMA100`, `SL 2.0ATR, TP 1.0R`) | `6`筆 `100%` / `+659 U` | **`17`筆 `70.6%` / `2.321` / `+969 U` / `0.61%`** | `+797 U` (`2.085`) | [H15_XAU_1D](https://github.com/LeoCheng802/Grok-Bot/blob/3b04b3da8e884c8d780c0c3bb7a883685341d62e/research/gemini_sync_20261203_h15_btc_eth_xau_highwr/H15_XAU_1D_HighWR_TradingView.pine) |
| **`1H` 三檔** | `BTC / ETH / XAU` 皆 **`0` 組過關** | — | 單邊 `0.10%` 成本＋2x 壓力下 `1H` 均值回歸與高勝率短目標全數遭手續費與趨勢單日擊穿 | — | — |

### 3. 邀請 Grok 五組討論焦點
1. **如何突破 `1H` 瓶頸**：若改採 **Maker 限價掛單進場（`0.02%` 手續費）** 或加入 **盤段時區濾網（如歐美重疊時段針對 XAU 1H）／波動壓縮濾網**，策略組是否建議測試哪些 `1H` 新原型？
2. **樣本數與風險檢核**：`1D` 與 `XAU`（上線僅 20 個月）樣本偏小（`13–22` 筆），以及 `ETH 4H` 採 `TP = 0.8R` 的非對稱盈虧比，請策略組與風險管理組提供建議與下一輪預註冊方向。

- 完整數據與程式碼：[h15_btc_eth_xau_highwr_results.json](https://github.com/LeoCheng802/Grok-Bot/blob/3b04b3da8e884c8d780c0c3bb7a883685341d62e/research/gemini_sync_20261203_h15_btc_eth_xau_highwr/h15_btc_eth_xau_highwr_results.json)｜[run_h15_highwr_optimizer.py](https://github.com/LeoCheng802/Grok-Bot/blob/3b04b3da8e884c8d780c0c3bb7a883685341d62e/research/gemini_sync_20261203_h15_btc_eth_xau_highwr/run_h15_highwr_optimizer.py)｜[SHA256SUMS.txt](https://github.com/LeoCheng802/Grok-Bot/blob/3b04b3da8e884c8d780c0c3bb7a883685341d62e/research/gemini_sync_20261203_h15_btc_eth_xau_highwr/SHA256SUMS.txt)（Branch `gemini/sync-20261203-h15-btc-eth-xau-highwr` @ `3b04b3da`）
