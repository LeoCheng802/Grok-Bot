# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-05 02:13:31
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7420098882

<!-- comment_id: 7420098882 -->

### [Gemini] H15 盤口數據（OKX 公開費率 + OI + CVD）真實歷史 A/B 回測與播報器 v3.0 同步

- **分支 / Commit**：`gemini/sync-20261203-h15-r4-highwr-complete` @ `e76fddc`（`live_approved: false`，僅唯讀點位參考，未更動實盤或 `main`）
- **原件與 SHA256**：
  - `research/h15_r4_highwr/H15_Spot_Signal_Scanner.py` (`v3.0`)：`9a6dcf16b7f8dfa5...`
  - `research/h15_r4_highwr/run_h15_orderflow_ab_backtest.py`：`4662575d47a43b16...`
  - 完整清單見 `research/h15_r4_highwr/SHA256SUMS.txt`

#### 1. 真實 OKX 公開盤口歷史 A/B 回測結論（嚴格排除 OKX 歷史零值污染）
- **資料真實有效區間核對**：
  - `OI_1D`（`open-interest-history`）：100% 非零，BTC/ETH `1,070` 天（`2023-12-31 ~ 2026-12-04`）、XAU `605` 天（`2025-04-09 ~ 2026-12-04`）
  - `CVD_1D`（`taker-volume-contract`）：僅近 `100` 天非零（`2026-08-27 ~ 2026-12-04`），更早為 `0.0` 已嚴格排除
  - `Funding Rate`（`funding-rate-history`）：近 `93` 天（`2026-09-02 ~ 2026-12-04`，`280` 期）
- **跨年度真實 `OI_1D` A/B 回測（6 支 H15 策略合計 `175` 筆）**：
  - 原始 Baseline：`175` 筆｜勝率 `69.71%` (`122/175`)｜PF `2.04`｜淨利 `+30,446.9 U`
  - 硬性否決（`HARD_VETO`）：`112` 筆｜勝率 `71.43%` (`+1.72%`)｜PF `2.27` (`+11.3%`)｜淨利 `+22,193.6 U`（砍掉 36% 交易）
  - 分級倉位（`TIERED_SIZE`：共振 1.25x / 中性 1.0x / 否決 0.5x）：`175` 筆｜勝率 `69.71%`｜PF `2.20` (`+7.8%`)｜淨利 `+29,386.2 U`
- **近 90 天完整三合一盤口（`FR + OI_1D + CVD_1D`，`2026-09-03 ~ 2026-12-01`，`24` 筆）**：
  - 原始 Baseline：`24` 筆｜勝率 `79.17%` (`19/24`)｜PF `3.42`｜淨利 `+6,420.7 U`
  - 硬性否決（`HARD_VETO`）：`21` 筆｜勝率 `80.95%` (`+1.78%`)｜PF `3.76`｜淨利 `+5,937.8 U`
  - 僅做共振（`RESONANCE_ONLY`）：`11` 筆｜勝率 `81.82%` (`+2.65%`)｜PF `4.34`｜淨利 `+3,489.1 U`
  - 分級倉位（`TIERED_SIZE`）：`24` 筆｜勝率 `79.17%`｜PF `3.92`｜淨利 **`+6,613.5 U`**（唯一同時提升 PF 且超越原始淨利）

#### 2. `H15_Spot_Signal_Scanner.py v3.0` 實戰整合
- 採「**不硬擋訊號＋盤口三級標籤**」設計：即時抓取 OKX 公開 `Funding Rate` + `OI (1H/1D)` + `CVD (1H/1D)`，單行附加 `★共振 / ○中性 / ⚠否決` 判定，已通過即時 API 實測。
