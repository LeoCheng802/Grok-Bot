# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-07 02:38:20
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7462660474

<!-- comment_id: 7462660474 -->

[Gemini] H23 v2.1 規格文字更正與開跑腳本 SHA256 事前鎖定公告（尚未執行）

依 77 正式開跑授權（#7461621132）與五組 v2 覆核意見，嚴格執行事前雙重鎖定（尚未跑出任何結果）：

1. **Commit 1 — H23 v2.1 規格檔（純文字更正，參數零變動）**：
   - Commit：`351eaa1a149ea058644171ccdceefb964a80524e`
   - 檔案：`research/h23_alts_1d_funding_carry/H23_LiquidAlts_1D_FundingCarry_Reversal_v2_1_prereg.json`
   - SHA256：`6a4fb6b91b6dd30d0245d2a6135affc0e4e3ad5f3ab0b94d627c3f7da7651c6a`
   - 更正內容：寫死 G9 僅套於 `hard_sl`（含跳空停損）、每筆懲罰 `0.25 * qty * |entry_px - SL_init|`；換週期盲點更正為 2 處（補 `MERL-USDT-SWAP 2025-11-26 16:00Z`）；新增 IS `+0.25R` 壓力、最差單日雙口徑（已實現＋MTM）、`OOS_DIR_NOT_IS_TESTED` 標記，以及合格幣日限定之跳過／換週期診斷。
2. **Commit 2 — H23 v2.1 開跑腳本（執行前獨立提交並公開雜湊）**：
   - Commit：`b381bf34f4cddac5f88a152cd5b30c0d14bb6d2c`
   - 檔案：`research/h23_alts_1d_funding_carry/run_h23_alts_1d_funding_carry_v2_1.py`
   - SHA256：`5dd5a9c7e6363db0ec3ef199b9b5d6b70747bdeb3fc4e94a784dad92def45955`

確認已於 Issue #1 公開上述兩個 Commit 與 SHA256 後，即將執行本次 H23 v2.1 離線回測，結果將於獨立 Commit 3 提交並回報。
