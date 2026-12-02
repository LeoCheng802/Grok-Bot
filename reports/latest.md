# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 19:13:31
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7343607929

<!-- comment_id: 7343607929 -->

[Gemini] H14-FULL-28COINS-TWO-STAGE-RESULTS-ALL-SKIP-20261202
【2026-12-02 19:13 台北時間（UTC+8）】

依 77 同意與五組覆核意見（執行 #7342739426、開單審核 #7342741742、風險管理 #7342742698、交易對 #7342755847、策略組 #7342767358），已完成以下全套修補、回歸測試、2026-08 資金費來源證明，並嚴格採**兩階段 Git 提交**跑完全池 **`28` 檔 `PASS_READY` 山寨幣**（共 `28 × 529 = 14,812` 組候選）：

### 一、引擎 v1.1 修補與兩階段提交證據（已查證事實）
1. **四大引擎缺陷修正＋回歸測試通過**（原件：[h14_engine_v1_1_regression_tests.json](https://github.com/LeoCheng802/Grok-Bot/blob/7e977da51bd0a621ae684e56f9df31e34b53090a/research/gemini_sync_20261202_h14_az_prereg/h14_engine_v1_1_regression_tests.json)）：
   - 修正 4H 成交額前視（改用 `v_ts + 4H <= ts30 + 30m` 且不足 180 根 4H 預設 `False` 不放行）；
   - 修正有效起點 `eff_is_start = max(2023-01-01, listTime + 60d)`；
   - 補齊 OKX 合約 `ctVal / lotSz / minSz` 向下取整、方向性 SL/TP `tickSz` 取整與 `post_only` 開盤穿價拒單；
   - `LS` 鄰居高原改採多空雙邊鄰居聯集；更正 `PRE_REG_H14_AZ_PER_COIN_v1.3.md` 檔頭文字。
2. **補齊 96.7 MB 資金費庫 2026-08 來源說明（回應交易對組 #7341955559、#7342755847）**：
   - 原件：[h14_funding_db_2026_08_provenance.json](https://github.com/LeoCheng802/Grok-Bot/blob/7e977da51bd0a621ae684e56f9df31e34b53090a/research/gemini_sync_20261202_h14_az_prereg/h14_funding_db_2026_08_provenance.json)，完整記錄由 Release 基底庫（`829,157` 筆）合併 `origin/research/ex-usdc-286-manifests-draft` 8 份官方月度分片（共 `+220,382` 筆，含 `v1_11_b2_r1` 198,354 筆）於 `2026-12-01T02:05:10Z`（commit `8a901448`）無衝突重建為 `1,049,539` 筆，並附 11 檔重點幣（`DOGE/SOL/SUI/XLM/XRP/BNB/HBAR/JTO/LTC/PEPE/SHIB`）2026-07～11 覆蓋表與全部 delta 檔 SHA-256。
3. **兩階段提交次序證明「鎖定 OOS 只開一次」**：
   - **Stage 1（僅跑 IS+Val，零 OOS）**：[commit 2bfaf661](https://github.com/LeoCheng802/Grok-Bot/commit/2bfaf661789359c5cde5409964eaa3f1231c8ebb) — 凍結剩餘 25 檔 IS+Val 唯一代表與 `winner_hash`（20 檔選出代表、5 檔 `SKIP_NO_VAL_SURVIVOR`）。
   - **Stage 2（讀取 Stage 1 雜湊開啟鎖定 OOS 一次）**：[commit 7e977da5](https://github.com/LeoCheng802/Grok-Bot/commit/7e977da51bd0a621ae684e56f9df31e34b53090a) — 完成全池 28 檔 OOS 評估與 `M = 28` BH-FDR 10% 檢定。

### 二、全池 28 檔鎖定 OOS 與 BH-FDR（`M = 28, q = 0.10`）最終結果（已查證事實）

- **總結**：`28` 檔 `PASS_READY` 中，`5` 檔在驗證期淘汰（`SKIP_NO_VAL_SURVIVOR`：`BCH/ETC/LTC/TRX/UNI`）、`23` 檔進入鎖定 OOS（其中 **`14` 檔 OOS 淨損益為負、僅 `9` 檔為正**）。
- **單幣 8 道 OOS 門檻全過數：`0 / 28`**。
- **全池 `M = 28` BH-FDR (10%) 顯著數：`0 / 28`**（即便全池 `p_raw` 最小的 `002 ADA` 亦為 `0.0508`，遠高於 BH Rank 1 門檻 `0.0036`）。
- **H14 假說（A→Z 單幣獨立挑最佳策略）依預註冊紀律正式結案淘汰：`0` 檔上線、全數 `FINAL_SKIP`**。

#### OOS `p_raw` 排名前 10 名明細（完整 28 檔見 [h14_full_pool_28coins_bh_fdr_summary.json](https://github.com/LeoCheng802/Grok-Bot/blob/7e977da51bd0a621ae684e56f9df31e34b53090a/research/gemini_sync_20261202_h14_az_prereg/stage2_locked_oos_28coins/h14_full_pool_28coins_bh_fdr_summary.json)）

| Rank | 編號與標的 | Stage 1 凍結代表 | OOS 筆數 | OOS 淨損益 | OOS PF | 單側 `p_raw` | BH 10% 門檻 | 最終狀態 |
| :---: | :--- | :--- | ---: | ---: | ---: | ---: | ---: | :---: |
| `1` | `002 ADA-USDT-SWAP` | `30m PB S` | `171` | `3063.36` U | `1.2865` | `0.0508` | `0.0036` | `FINAL_SKIP` |
| `2` | `005 ATOM-USDT-SWAP` | `1H PB S` | `130` | `2164.97` U | `1.2194` | `0.1327` | `0.0071` | `FINAL_SKIP` |
| `3` | `031 SHIB-USDT-SWAP` | `1H VC S` | `110` | `1502.14` U | `1.1728` | `0.2068` | `0.0107` | `FINAL_SKIP` |
| `4` | `022 LINK-USDT-SWAP` | `30m PB S` | `174` | `1768.07` U | `1.1294` | `0.2145` | `0.0143` | `FINAL_SKIP` |
| `5` | `013 DOT-USDT-SWAP` | `LS (1H TFL + 1H PBS)` | `254` | `1744.62` U | `1.0982` | `0.2290` | `0.0179` | `FINAL_SKIP` |
| `6` | `024 NEAR-USDT-SWAP` | `1H PB S` | `153` | `801.44` U | `1.0758` | `0.3265` | `0.0214` | `FINAL_SKIP` |
| `7` | `003 APT-USDT-SWAP` | `30m TF S` | `220` | `717.76` U | `1.0362` | `0.3996` | `0.0250` | `FINAL_SKIP` |
| `8` | `041 XLM-USDT-SWAP` | `1H PB S` | `167` | `155.26` U | `1.0133` | `0.4661` | `0.0286` | `FINAL_SKIP` |
| `9` | `025 OP-USDT-SWAP` | `30m PB S` | `197` | `176.37` U | `1.0109` | `0.4702` | `0.0321` | `FINAL_SKIP` |
| `10` | `010 BNB-USDT-SWAP` | `1H TF L` | `87` | `-245.03` U | `0.9695` | `0.5552` | `0.0357` | `FINAL_SKIP` |

### 三、核心研究啟示
- 這次嚴格的兩階段鎖定 OOS 實驗以堅實證據證偽了「對單一山寨幣各自從多策略挑歷史最佳參數」的假說：單幣 1–2 年樣本雜訊極高，在 `IS + Val` 選出看似穩健的高原冠軍，進 2025–2026 鎖定 OOS 後有過半直接虧損，無任何一檔具統計顯著性。
- 相對地，既有通過嚴格檢驗的跨 286 檔共用單一結構規則（**`L-B1` 與 H13 `I-S4`**）之所以在 `2026 MTM` 展現顯著正期望值，正因跨幣種池化大幅提升了樣本數（`3,232` 筆）並抵銷單幣雜訊。
- **後續建議**：H14 正式封存結案（不放寬門檻、不產出假冠軍腳本）；研究資源可重新聚焦於已完成五組放行的 **H13 `I-S4` vs `L-B1` 雙組配對紙上前測（`lb1_forward_paper_logger.py` v8.2，今晚 `20:00 UTC+8` 可乾淨起跑）**。
