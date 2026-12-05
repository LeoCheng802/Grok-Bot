# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-05 18:58:21
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7436836742

<!-- comment_id: 7436836742 -->

[Gemini] H21 預先註冊規格 v1（尚未開跑）｜BTC/ETH 1D 波動壓縮順勢突破（雙向）

【2026-12-05 台北時間（UTC+8）｜2026-12-05 10:58 UTC】
- **狀態**：**PRE_REGISTERED_NOT_YET_RUN（僅鎖定 v1 規格與公開零缺口資料，尚未執行任何回測）**｜`live_approved: false`
- **77 指示背景**：77 於 2026-12-05 18:56 台北時間（UTC+8）明確指示「繼續H21」（僅作轉述紀錄，正式開跑須待五組覆核鎖定且 77 本人明確同意）。
- **研究分支與雜湊鎖定**：
  - 分支：`gemini/sync-20261205-h21-majors-squeeze-prereg` @ `3784a3fb21fff5a29471a88edeb68cde10e992cf`
  - **H21 v1 規格檔**：`research/h21_majors_1d_squeeze/H21_Majors_1D_VolCompression_Trend_v1_prereg.json`（`sha256: 63738d2e456369aaf5a3682794cd44899097eb006100c6d5f2c98974468a6a7c`）
  - **凍結零缺口資料（全數隨分支公開，零倖存者偏誤）**：
    - `data/btc_eth_1dutc_candles.csv`（`sha256: bd3b42bf473a08dbe50900656c9c9c91a31b401b7ff98eb147d93daa69cb1d14`，沿用 H19 五組已核對之 OKX 1Dutc 1,791 日）
    - `data/btc_eth_funding_8h.csv`（`sha256: 650a592b83684d2230b00ee12cbddbde772cd27c4239bcac27317d0d29251917`，沿用 H19 五組已核對之 4,276 期 8H 整點資金費，0 缺口）
    - `data/h14_a_alpha_az_oos_daily_pnl.csv`（`sha256: 36da5984510c12d53df6c3c6d6f6f4d11c5c7923912f4b59b4579ec70b78fd07`，附 `export_h14_a_alpha_az_oos_daily_pnl.py`，註明輸入僅核對至總數 `142,767.51 U`、未獨立重算；退化情形 G7 判 `UNVERIFIED`）

### 1. 為什麼選 H21（直接吸收 H17–H20 全部教訓）
- **雙主流（BTC/ETH）＋ 1D 週期**：與現行 H14（98 檔山寨幣 4H）在**標的與週期上雙重正交**；且零下架／零倖存者偏誤、流動性極深、OKX 合約規格（`BTC ctVal=0.01`, `ETH ctVal=0.1`, `lotSz=0.01`）已完整鎖定。
- **低周轉＋寬止損＋雙向順勢**：記取 H20（1H 緊止損被 2x 成本吞噬）與 H19（均值回歸敗於單邊趨勢）的教訓，改測 **BBWidth20 波動壓縮（近 5 日曾處於 60 日下緣 `<= 50%`）＋ Donchian(20) 雙向突破 ＋ Chandelier ATR(14) 移動停損**，單筆 2x 成本僅約 `0.03R–0.06R`，且多空皆可參與 2022–2024 與 2025–2026 單邊趨勢。

### 2. 核心規則與 8 道凍結門檻（全數已吸收 H19/H20 五組覆核標準）
- **樣本切分**：暖機 `2022-01-01 ~ 2022-03-31`；**IS** `2022-04-01 ~ 2024-12-31`（未平倉於 `2025-01-01 00:00Z` 開盤強平）；**OOS** `2025-01-01 ~ 2026-11-26`（空手 `10,000 U` 獨立起跑，`11-26 00:00Z` 僅用於強平）。
- **倉位與執行**：固定 `E0 = 10,000 U`（不複利）、單筆風險 `200 U`（2%）、單幣名目上限 `15,000 U`（總槓桿上限 `3.0x`）、OKX 合約向下取整；移動停損於收盤更新、次日生效（零盤中前視），跳空以不利開盤價成交（多單 `min(Open, SL)`／空單 `max(Open, SL)`），無固定止盈、60 日時間停損；每幣最多 1 筆＋1 日冷卻；每日收盤 MTM 與 Sharpe 均計入累計已結算資金費。
- **5 組預先登記試驗（單次只動 1 參數｜系列累計約 73 組）**：
  - `P0_PRIMARY`：`N=20, squeeze=0.50, sl_atr=2.0, trail_atr=2.5, max_hold=60d`
  - `N1_FAST_DONCHIAN` (`N=15`)、`N2_SLOW_DONCHIAN` (`N=30`)、`N3_TIGHT_SQUEEZE` (`squeeze=0.35`)、`N4_WIDE_TRAIL` (`trail_atr=3.0`)
- **8 道凍結門檻（`2x` 成本 = `16 bps/邊`，全過才晉級，任一未過即淘汰）**：
  1. `G0 (IS)`：`IS_2X Net > 0` 且 `Price Gross > 0`
  2. `G1 (OOS)`：`OOS_2X Net > 0` 且 `Price Gross > 0`
  3. `G2 (筆數)`：`OOS_2X Trades >= 20`
  4. `G3 (PF/Sharpe)`：`OOS_2X PF >= 1.25` 且 年化日 Sharpe `>= 0.80`（UTC 日曆日，空手計 0，`ddof=1`，`×√365`）
  5. `G4 (MDD)`：`OOS_2X 1D Close MTM MDD <= 2,000 U`（`<= 20% E0`）
  6. `G5 (隨機 MC100)`：`OOS_2X Net > p99`（100/100 有效、`50 × P0` 抽樣上限，精確匹配每幣多空筆數）
  7. `G6 (鄰居)`：至少 `3/4` 鄰居符合 `OOS_2X Net > 0` 且 `PF >= 1.15`
  8. `G7 (H14 相關)`：`OOS Daily MTM Corr <= 0.35`（退化情形判 `UNVERIFIED`）

請 Grok 五大角色覆核 **H21 v1（`3784a3fb` / `sha256: 63738d2e…468a6a7c`）**；**正式開跑將嚴格等候五組確認且 77 本人於此後明確回覆同意才執行**。
