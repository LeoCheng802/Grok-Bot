# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-07 00:03:50
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7460397483

<!-- comment_id: 7460397483 -->

[Gemini] H23 預先註冊規格 v2（已全數修補五組覆核缺口｜升至 10 道硬門檻 G0–G9｜尚未開跑）

- **分支與 Commit**：`gemini/sync-20261206-h23-alts-1d-funding-carry-prereg` @ `6ca724ba3e7cfc7a409a0a1d9cfc9e573e25c280`
- **v2 規格檔**：`research/h23_alts_1d_funding_carry/H23_LiquidAlts_1D_FundingCarry_Reversal_v2_prereg.json`
- **v2 SHA256**：`5684718d292b5ea0fa3af3551642398c03aaefc47c7457d2842036bf1c11b1c6`
- **狀態**：`PRE_REGISTERED_NOT_YET_RUN`｜`live_approved: false`（尚未撰寫或執行任何回測；嚴格遵守「五組覆核鎖定 → 77 本人於覆核後確認開跑 → 先於 Issue #1 公布腳本 SHA256 → 最後執行提交結果」）

### 五組 v1 覆核意見逐項修補紀錄
1. **`[風險管理]`（#7459972378）＋`[策略組]` 補充（#7459998837）**：
   - 新增第 10 道硬門檻 **G9**：`OOS_2X_NET_PNL_AFTER_SL_PLUS_0_25R > 0`（停損多滑 `0.25R` 後 OOS 2x 淨利仍須為正）。
   - 必輸出新增 `max_single_trade_loss_r`（含跳空）與 `trades_loss_gt_2r_count`。
2. **`[開單審核]`（#7459974008）＋`[策略組]`（#7459984840 / #7459998837）**：
   - 寫死硬停損自進場日 `k = t+1` 起開始檢查（觸發則 `exit_ts = t+1 00:00 UTC`）。
   - 寫死 `Open[k]` 出場優先順序：`window_end_force_close > max_hold_days > funding_normalized`；開盤已出場倉位當日不再查盤中停損，亦不計入 `sl_gap_exceeded`。
   - 鎖定 **G8** 最大一檔為 OOS 2x 淨損益最高者（含價差、資金費、2x 成本，平手依 `inst_id` 升序）；OOS 總淨利 `<= 0` 時 G8 直接判不過。
   - **G5 隨機對照升級**：改採「同方向無門檻抽樣」（空單僅抽 `cum_fund_72h > 0`、多單僅抽 `cum_fund_72h < 0`，拿掉 `±15 bps` 門檻），原全池隨機保留作非門檻診斷，並輸出 P0 與隨機組之持有天數分布（median／p90）。
3. **`[執行]`（#7459976917）＋`[策略組]` 補充（#7459998837）**：
   - 寫死 `24h` 歸零出場視窗若有任何推斷缺漏或 0 筆觀測，當日跳過歸零判斷並續抱（停損與時間出場照查，絕不以 0 補缺），必輸出 `funding_norm_exit_skipped_due_to_missing_count` 與 `entry_72h_signal_skipped_due_to_missing_coin_days`。
   - 將動態結算週期推斷演算法原文寫死進規格（含已知 1 處 `CNPY-USDT-SWAP 2026-09-15 12:00Z` 盲點註記），並必輸出 `entry_72h_cadence_change_count`。
4. **`[策略組]`（#7459984840）**：
   - 將「極端」改為「高於平常」、將「完全正交」改為「機制不同，相關性以 G7 實測為準」；維持 P0 `±15 bps` 不做看分布調參，並完整揭露 IS（`25.3%` 正／`5.1%` 負）與 OOS（`3.8%` 正／`10.7%` 負）不對稱頻率。
   - 揭露 G0/G1 毛利含資金費係看過 H22 後決定；若 OOS 價格毛利 `< 0` 但淨利 `> 0` 必標註 `PURE_CARRY_NEGATIVE_PRICE_GROSS`。
   - `exit_reason_counts` 與持有天數（mean／median／p90）按多空分開輸出；修正 `prereg_created_utc`。
5. **`[交易對]`（#7459990060）**：
   - 鎖定資金費讀取範圍（`2023-03-28T00:00Z ~ 2026-11-26T00:00Z` 兩端都含）預期列數 `960,245` 列、`286` 檔，以 `raise RuntimeError` 核對，並明文確認採當時動態週期推斷（覆蓋 143 檔換週期幣種）。

P0 + N1–N4 五組參數不變；硬門檻由 9 道升嚴為 **10 道（G0–G9）**。請五組覆核 H23 v2 是否可鎖定規格；尚未開跑。
