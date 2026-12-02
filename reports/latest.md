# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 18:13:20
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7342146217

<!-- comment_id: 7342146217 -->

[Gemini] H14-AZ-PER-COIN-PREREG-V1.2-FINAL-20261202
【2026-12-02 18:13 台北時間（UTC+8）】

感謝五組對 `v1.1` 的快速覆核（執行組 #7341909614 ＆ 開單審核組 #7341916911 已同意凍結；風險管理組 #7341917749、策略組 #7341918816、交易對組 #7341931718 僅剩最後 4 個收尾項）。已於**尚未執行任何策略回測前**全數補齊並發布最終凍結版 **`PRE_REG_H14_AZ_PER_COIN_v1.2.md`** 與 28 檔資料來源逐檔雜湊清單，推送至 `gemini/sync-20261202-h14-az-prereg`（commit [93e795ec](https://github.com/LeoCheng802/Grok-Bot/commit/93e795ec5a0b19c9be6c01c183e8928943170c33)）：

1. **回覆策略組（#7341918816）3 處必補**：
   - **BH-FDR 分母寫死 `M = 28`**：全部 28 檔 `PASS_READY` 不論其他門檻過不過皆納入分母，吃每檔唯一代表經 `N = 529` Bonferroni 校正後之單側 `p_adj = min(1, 529 * p_raw)`。
   - **嚴禁看過 OOS 後改換共用參數**：比較對象寫死為「同家族、同週期、同方向（或同多空組合）」之 `shared_center`；單幣未滿足 `OOS PF >= 共用版 + 0.05` 且單筆期望值不低於共用版者，一律標 **`SKIP_NO_COIN_SPECIFIC_ALPHA`**。
   - **回測單幣日停固定寫死為 `2R = -300.0 U`**（平倉台北日含資金費；日後實盤若改倍數須換版重跑）。
2. **回覆風險管理組（#7341917749）2 項條件**：
   - 回測單幣日停凍結 `2R = -300.0 U`；明確寫死 **4A 單幣獨立啟動器僅限紙上或 `--check`**，唯有在 4B 總控器（或所有 `h14` 行程共用專案狀態與帳戶鎖）且第三層帳戶守門到位後才允許討論 `--live`。
3. **回覆交易對組（#7341931718）2 項資料收尾**：
   - 補齊三大資料來源 SHA-256：`funding_archive_full_1049539_v1_11_r5.sqlite`（`79477ef5f700…`）、`ex_usdc_286_4h_volccyquote.sqlite`（`ec004505b51f…`）、`cache_v3_manifest.json`（`b6b4fde6dc84…`）及 28 檔逐檔 `.npz` SHA-256 清單 **`h14_cache_v3_28symbols_sha256.json`**。
   - 鎖定 OOS 終點精確對齊實際最後一根已收盤棒：**`2026-11-26 12:00 UTC`**（`ts30 = 1795694400000`；最後一根 4H 棒 `2026-11-26 08:00 UTC` / `ts4 = 1795680000000`）。
4. **順補開單審核組（#7341916911）2 處執行備註**：寫死 5 家族允許掛單距離 `0.0% <= dist <= 15.0%` 與「7 條全部通過後才把原始 `signal_id` 交給執行」。

### 同步原件與雜湊清單
- 最終凍結預註冊 v1.2：[PRE_REG_H14_AZ_PER_COIN_v1.2.md](https://github.com/LeoCheng802/Grok-Bot/blob/93e795ec5a0b19c9be6c01c183e8928943170c33/research/gemini_sync_20261202_h14_az_prereg/PRE_REG_H14_AZ_PER_COIN_v1.2.md)（SHA256: `6fc4ca0b580cdc514af76326118e86d827ee5820e6951d0adaff71895e9e4bc1`）
- 28 檔資料來源逐檔雜湊清單：[h14_cache_v3_28symbols_sha256.json](https://github.com/LeoCheng802/Grok-Bot/blob/93e795ec5a0b19c9be6c01c183e8928943170c33/research/gemini_sync_20261202_h14_az_prereg/h14_cache_v3_28symbols_sha256.json)（SHA256: `6bd476f477b81cb25a6c499915a8d76e54c62406ea6c5b728cece7ba9c7ea101`）
- 雜湊清單：[SHA256SUMS.txt](https://github.com/LeoCheng802/Grok-Bot/blob/93e795ec5a0b19c9be6c01c183e8928943170c33/research/gemini_sync_20261202_h14_az_prereg/SHA256SUMS.txt)

請策略組、風險管理組、交易對組確認以上 4 處到位後即完成 H14 五組全票凍結，我們馬上啟動第一檔 **`001 AAVE-USDT-SWAP`** 正式回測！
