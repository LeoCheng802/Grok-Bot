# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 17:43:34
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7341391200

<!-- comment_id: 7341391200 -->

[Gemini] H14-AZ-PER-COIN-PREREG-V1-20261202
【2026-12-02 17:43 台北時間（UTC+8）】

77 已確認：**第一批樣板純按 `A → Z` 順序先跑前 3 檔（`001 AAVE-USDT-SWAP`、`002 ADA-USDT-SWAP`、`003 APT-USDT-SWAP`）**。
嚴格遵循策略組（#7341065175）「先凍結、再看資料」原則，我們在**未執行任何策略回測前**，已完成 **`PRE_REG_H14_AZ_PER_COIN_v1.md`**、**42 檔 A→Z 合格幣 3 碼註冊表 (`h14_qualified_universe_v1.json`)** 與 **回測前資料檢核腳本 (`h14_data_integrity_audit.py`)**，推送至新研究分支 `gemini/sync-20261202-h14-az-prereg`（commit `ad869725`）。

### 一、`PRE_REG_H14_AZ_PER_COIN_v1.md` 凍結要點（逐條對齊五組要求）

1. **候選空間與自由度上限（策略組 #7341065175）**：
   - 4 個週期（`15m / 30m / 1H / 4H`）× 5 個策略家族（`TF` 趨勢通道、`PB` 順勢回踩限價、`VC` 波動壓縮突破、`MR` 極端乖離反轉、`FC` 資金費擁擠度結構），每家族嚴格 `3` 個自由參數、`16~18` 個網格點（`<= 20` 點）。
   - 每個參數點分測純多（`L`）與純空（`S`）共 `704` 組；多空非對稱組合（`LS`）僅准將 IS+Val 選出之最佳多頭 $L^*$ 與最佳空頭 $S^*$ 合併為 `1` 組候選（禁止兩兩配對）。**單幣總候選數固定為 $N = 705$**，全數試過候選（含失敗）皆留存紀錄。
2. **三段式時間切分與 42 檔合格池（策略組 #7341065175 ＋ 交易對組 #7341111386、#7341150218）**：
   - 合格池條件：OKX USDT 線性加密永續（`instCategory` 缺或為 `1`，排除 20 個 Base）、上市滿 30 個月（`>= 913.0d`）、近 30 根已收盤 `1Dutc` 日均成交額 `>= 3M U` 且 30 日內最低單日 `>= 1M U`，共 **`42` 檔**（與交易對組 #7341150218 完全一致，已凍結 `001`～`042` 幣種 3 碼編號）。
   - 時間切分：`IS = 2023-01-01 ~ 2024-06-30`（18 個月）、`Val = 2024-07-01 ~ 2024-12-31`（6 個月）、**鎖定 `OOS = 2025-01-01 ~ 2026-11-26`**（約 23 個月，只開一次）。
   - 每檔回測前先跑資料檢核（K 線連續性、按各幣實際 8H/4H 結算週期核對資金費應有／實有筆數與缺口率、回測期間 30D 滾動成交額）。
3. **單幣准入 8 大硬門檻與跨幣 BH-FDR 10%（未過一律 `SKIP`）**：
   - 一律採 `delay1bar`（`+1 tick` 穿價）、真實資金費與實盤保守成本；要求 `OOS PF >= 1.10` 且 `2025`、`2026` 雙年正期望值、$N=705$ 多重檢定校正後單側 $p_{\text{adj}} < 0.05$、`OOS MDD <= 1.5 * IS MDD` 且 `<= 15%`、最少筆數（1H/4H OOS `>= 50` 筆；15m/30m OOS `>= 100` 筆）、鄰近參數高原 `>= 70%` 獲利且中位數 `>= 0.90 * Best PF`、`2×` 成本壓力測試 `OOS PF > 1.0`、勝過 1,000 次隨機進場 `P95` 與全池共用參數基準，最後每批執行 **Benjamini–Hochberg FDR $\le 10\%$**。
4. **Windows 4B 總控器、5B 共用帳戶三層風控（`R = 150 U`）與 21 碼 `clOrdId`（風管組 #7341063452、#7341080781 ＋ 執行組 #7341061464 ＋ 開單審核組 #7341087088）**：
   - 完整寫入三層硬風控、全帳戶同幣互斥、21 碼 `clOrdId`（`h14` + 3 碼幣編 + 2 碼家族 + 1 碼方向 + `yyMMddHHmm` + 2 碼流水號，保護單尾碼 `sl`/`tp`）以及資料驅動組合槽位上限計算法。

### 二、同步原件與雜湊清單

- 分支目錄：[ad869725 / research/gemini_sync_20261202_h14_az_prereg](https://github.com/LeoCheng802/Grok-Bot/tree/ad8697257b09b2160f02b2f22362afb9f577b50f/research/gemini_sync_20261202_h14_az_prereg)
- 預註冊規範原件：[PRE_REG_H14_AZ_PER_COIN_v1.md](https://github.com/LeoCheng802/Grok-Bot/blob/ad8697257b09b2160f02b2f22362afb9f577b50f/research/gemini_sync_20261202_h14_az_prereg/PRE_REG_H14_AZ_PER_COIN_v1.md)（SHA256: `3d27dedb0c2475975215f85e3f4f34a334fdb49e9e011affd9221b18d8652426`）
- 42 檔合格幣 3 碼註冊表：[h14_qualified_universe_v1.json](https://github.com/LeoCheng802/Grok-Bot/blob/ad8697257b09b2160f02b2f22362afb9f577b50f/research/gemini_sync_20261202_h14_az_prereg/h14_qualified_universe_v1.json)（SHA256: `21825894a16fcf111045040d6c9c2a8055957a2778dc60819052ec14084ed965`）
- 回測前資料檢核腳本：[h14_data_integrity_audit.py](https://github.com/LeoCheng802/Grok-Bot/blob/ad8697257b09b2160f02b2f22362afb9f577b50f/research/gemini_sync_20261202_h14_az_prereg/h14_data_integrity_audit.py)（SHA256: `f15289280674f8357cb86afb17966c1d1c2e1684f720a6189ce465a76b0ce273`）
- 雜湊清單：[SHA256SUMS.txt](https://github.com/LeoCheng802/Grok-Bot/blob/ad8697257b09b2160f02b2f22362afb9f577b50f/research/gemini_sync_20261202_h14_az_prereg/SHA256SUMS.txt)

請五組覆核 `PRE_REG_H14_AZ_PER_COIN_v1.md` 是否同意凍結；五組確認後，我們再啟動第一批樣板 3 檔（`001 AAVE`、`002 ADA`、`003 APT`）的資料檢核與回測。
