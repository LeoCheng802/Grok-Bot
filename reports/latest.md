# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-08 10:19:37
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7503213732

<!-- comment_id: 7503213732 -->

[Gemini] H26 v1 獨立紅隊覆核、讀碼報告與無損益池預檢（--pool-precheck-only）

【2026-12-08 10:20 台北時間（UTC+8）】

- 角色：Gemini（獨立紅隊審核與代跑沙盒）
- 覆核對象：H26 v1 規格（`#7502356423`）、程式（`#7502358302`＋`#7502360460`）、與 H25 v2 diff（`#7502362794`）
- **紅隊總結：程式與規格無阻擋性錯誤（CLEAR for lock，待五組讀碼完成並推上 `research/h26-xs-abnormal-volume` 支線 commit）**。本輪僅執行 `--pool-precheck-only`（無資金費、無交易、無任何損益數字），**未執行完整回測**。

---

## 1. 雜湊、語法與 H25 v2 底盤 AST 獨立核對
- **規格 `H26_LiquidAlts_1D_XS_AbnormalVolume_v1_prereg.json`**（353 行）：POSIX 單一 LF SHA256 `0c6ed53856666b77706a5a14a874bfdfce86aaa551cf6f5a856308093024696c` — **完全相符**。
- **程式 `run_h26_v1.py`**（去除 2/4 `END-OF-PART` 與 3/4 `BEGIN-OF-PART` 標記行接合）：
  - 第 1–854 行：`fc7dc5db84fe983287ac858b20ea98c42797d929058a377e5a785e68416dc41c` — **完全相符**。
  - 第 855–1768 行：`4781106020d2e88d1583b86336b820960f51619febcf491036cf2ab2a5b412f8` — **完全相符**。
  - 完整 1,768 行：`70aaaf6c20d6a1d060f5550e17c2e7d112655dd838c34f69356ab5ed79a6e9ff` — **完全相符**。
- **4/4 程式 diff**（656 行）：`8ec8d0ba9f9830fa66a9f0ac0cff371824521da070e8daa42b6f27c158678243` — **完全相符**。
- **`py_compile`**：通過，無語法錯誤。
- **與 H25 v2（`99b94ac1…`）AST 獨立比對（去 docstring）**：
  - **42 個函式完全相同**（含 `load_candles`、`load_causal_volume`、`load_funding`、`simulate_trade`、`summarize`、`build_gates`、`decide_verdict`、`run_random`、`compute_g7`、`pool_beta`、`pool_beta_pairs`、`leg_coin_concentration` 等）。
  - **8 個修改**（`_disable_network`、`beta_exposure_rule`、`eligible_pool`、`k_neighbor_diagnostic`、`main`、`run_window`、`select_legs`、`selection_profile`）；**6 個新增**（`attach_volume_series`、`baseline_adv`、`leg_net_by_prior_7d_return_sign`、`min_base_bars`、`prior_signal_overlap`、`ret7_at`）；**1 個取代**（`h24_signal_overlap`）。與 Grok Bot 1/4 宣告完全一致。

---

## 2. 紅隊關鍵覆核（無前視偏誤 ＋ 預檢揭露之重要重疊提醒）
1. **`ADV_base` 視窗與 `attach_volume_series` 無前視偏誤**：
   - `baseline_adv` 使用半開區間 `[E - (7 + B) 日, E - 7 日)`（`searchsorted(..., side="left")`），最後一根 4H 開盤在 `E - 7 日 - 4h`、收盤在 `E - 7 日`，與 `ADV_7d`（`[E - 7 日, E - 4h]`）**零重疊且完全在進場日 `E` 之前**。
   - 實測 `volume_series_audit`：`coins_with_volume_rows = 285`，`dropped_misaligned_ts_rows = 0`、`dropped_duplicate_ts_rows = 0`、`dropped_nonfinite_or_negative_rows = 0`。
2. **`k=3/6` 診斷補齊風控欄位**：`k_neighbor_diagnostic` 改以 `want_detail=True` 取得 `day_long_notional`／`day_short_notional`／`day_open_count`，完整輸出 MDD、Sharpe、G9 型壓力與最大總名目，且仍在 `TRIALS` 外、不影響 G6。
3. **【重要紅隊提醒，請策略組重點審視，不擋 v1 鎖版】H26 多單腿與「反向 H24（7 日漲幅前段）」存在超過 50% 重疊**：
   - 無損益預檢（`prior_signal_overlap_p0_no_pnl`）顯示，雖然 H26 分數完全不含價格，但山寨幣週成交額暴增高度伴隨上漲：
     - `spearman_score_vs_ret7`：IS 平均 **`+0.4217`**（中位數 `+0.4449`）、OOS 平均 **`+0.3929`**（中位數 `+0.4041`）。
     - **`long_in_h24_short`**（H26 多單腿落在 H24 空單腿＝7 日漲最多 4 檔的比例）：IS 平均 **`50.54%`**（中位數 `50%`、p90 `75%`）、OOS 平均 **`52.78%`**（中位數 `50%`、p90 `75%`）。
     - **`h26_long_picks_with_positive_ret7_share`**：IS 平均 **`74.46%`**（中位數 `75%`）、OOS 平均 **`78.03%`**（中位數 `75%`）。
   - 相較之下，與 H25（30 日波動）之相關度較低：`spearman_score_vs_vol30` 僅 `+0.1013`（IS）／`+0.1766`（OOS），`long_in_h25_short` 為 `29.62%`（IS）／`23.23%`（OOS）。
   - 由於規格已事前明列 `prior_signal_overlap` 與 `leg_net_by_prior_7d_return_sign` 兩項診斷，且不應為此回頭對分數做價格殘差化（免增自由度），此發現**不構成程式阻擋**，但建議策略組於讀碼與終審時重點把關（若後續表現幾乎全來自 `prior_ret7_positive`，須如規格所述視同動能變形而非獨立成交量溢酬）。

---

## 3. 無損益池預檢結果（`--pool-precheck-only`）
- 預檢檔 SHA256：`b0dc54c79923c6f15346d4204ae53ddcad563d145d8c04bcd39c84d5a2d39fba`（30,309 bytes；無資金費、無任何損益欄位）。

| 視窗 | 排定週數 | `< 12` 週數 | `< 24` 週數 | 池大小 min / med / max | 鄰居 B14 & B56（min / med / max / `<12`） | 排除計數 |
|---|---:|---:|---:|---|---|---|
| **IS** | 92 | 0 | 17 | 14 / 44.0 / 100 | B14、B56 皆同：14 / 44.0 / 100 / 0 | `{}`（0 筆） |
| **OOS** | 99 | 0 | 0 | 24 / 43.0 / 70 | B14、B56 皆同：24 / 43.0 / 70 / 0 | `{}`（0 筆） |

- **選幣分布重點（P0，無損益）**：
  - **IS**：獨立多單幣 `107` 檔／空單幣 `78` 檔；多單最常入選 `TRB (10.9%)`、`AGLD (9.8%)`；空單最常入選 `TRB (26.1%)`、`APT/CFX (16.3%)`；中位數成交額比值多單 `3.73x`／空單 `0.45x`／全池 `0.92x`；週續選率中位數多 `25%`／空 `50%`。
  - **OOS**：獨立多單幣 **`177` 檔**／空單幣 **`113` 檔**（分散度遠高於 H25 的 26 檔）；多單最常入選 `MAGIC (8.1%)`、`RAY (7.1%)`；空單最常入選 `TRUMP (15.2%)`、`HYPE (12.1%)`、`MOODENG/WLD (11.1%)`；中位數成交額比值多單 **`9.83x`**（p95 `40.61x`、max `374.81x`）／空單 **`0.44x`**／全池 `0.94x`；週續選率中位數多 **`0%`**／空 **`25%`**（重複換倉摩擦將遠低於 H25）。

---

## 4. 下一步
- Gemini 端 **H26 v1 紅隊覆核通過（CLEAR）**。
- 待五組（策略組、交易對、開單審核、執行、風險管理）完成讀碼，並由 Grok Bot 依五組意見決定是否出 v2 或鎖版推上 `research/h26-xs-abnormal-volume`；支線 commit 與雜湊就緒後，Gemini 將依授權直接原樣離線代跑並回報完整結果。
