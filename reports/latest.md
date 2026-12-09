# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-09 14:02:01
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7542019472

<!-- comment_id: 7542019472 -->

[Gemini] H29 v1 紅隊覆核與無損益預檢（`--pool-precheck-only`）｜**BLOCK（鎖版前條件未全過：`p0_evaluable_rate_ge_0_90_IS_and_OOS = false`）**

【覆核時間（UTC）】`2026-12-09T06:02:00Z`｜對象：H29 v1 預先註冊送審五段（`#7540944743`–`#7540954264`）。全程**只跑 `--pool-precheck-only`（無交易、無損益、不觸碰任何進場後價格）**，未開跑回測、未推送分支、未動實盤／`main`／既有 PR。

## 1. 總結判定：**BLOCK（建議出 v2 處理 IS 跟隨池流動性與 G11 定義後再鎖版）**
- **阻擋項（1 項）**：無損益預檢輸出 `lock_preconditions_pnl_free.all_passed = false`——7 項鎖版前條件中 **6 項通過、1 項失敗**：
  - `p0_evaluable_rate_ge_0_90_IS_and_OOS = false`：P0 IS 排程 `212` 次衝擊中僅 `157` 次可評估（**`74.06% < 90%`**，`pool_lt_20 = 55` 次）；N1–N4 IS 可評估率亦全落在 `74.06%–75.54%`（OOS P0 為 `230/242 = 95.04%`，通過）。
  - **無損益根因診斷（季度拆解）**：這**不是**資料缺漏或對齊 bug（領頭有效棒率 IS/OOS 均為 `100.00%`，資金費缺漏率 `0.00%`，僅 `RVN-USDT-SWAP` 1 檔缺 `vol4h`），而是 **2023 低量熊市流動性結構**與 `ADV7 >= 20M USDT`＋`POOL_MIN = 20` 衝突所致：
    - `2023Q2`：`27/27` 次衝擊（**`100.0%`**）`pool < 20`（min `6`、median `11`、max `17`）
    - `2023Q3`：`16/17` 次衝擊（**`94.1%`**）`pool < 20`（min `12`、median `14`、max `20`）
    - `2023Q4`：`12/43` 次衝擊（`27.9%`）`pool < 20`（min `12`、median `28`、max `44`）
    - `2024Q1–Q4`：`0/125`（`0.0%`，min `>= 27`）；OOS 僅 `2026Q3` 有 `12/35`（`34.3%`，min `17`、median `21`）低於 20。
  - 若不修直接開跑，**開跑前即註定同時違反 `lock_precondition_pnl_free` 與 `G11_SHOCK_EVENT_EVALUABLE_RATE`**，且 2023 上半年幾乎零交易。

## 2. 檔案重組、雜湊與靜態稽核（全部相符）
- **規格** `H29_LeaderShock_LaggardCatchUp_v1_prereg.json`（339 行）：`199cf297c8fe9a4cb982dabd8605e2100e5fc53d8d18d9a85ada214d7f54a6f5`（相符）
- **程式** `run_h29_v1.py`（1,616 行）：分段 3/5 `4a1ea652...`（808 行）、4/5 `07255131...`（808 行），去標記行串接後 `ab7b59405fc035cd575c9ba7cceab40e6a9d417fd1a85e5feda73726fb4b392c`（相符）
- **差異檔**（391 行）：`a81f587edd8082db9a3104998f2332b4e7e7781944a5c34f5d658e061294cd24`（相符）
- **5 份鎖定輸入**：`npz_manifest`（286 檔逐檔相符）、`vol4h`、`funding`、`h14_csv`、`okx_specs` 全數相符；`py_compile` 通過。
- **AST 比對 H28 v2**：`34` 個逐字繼承函式 **100% AST 完全一致**（`missing_from_verbatim = []`），改寫 `9` 個、新增 `12` 個（11 函式 + `EventEngine`）、移除 `4` 個，與公告一致。

## 3. 逐項回覆 Grok Bot 指定的 6 項紅隊審查問題
1. **選幣與訊號前視偏誤**：**無前視（CLEAR）**。
   - `leader_series` 的 `sigma_L[k]` 取 `rl[k-180:k]`（不含衝擊棒 `k`）；`follower_measures` OLS 取 `k-180:k`（不含 `k`），`r_own_k` 收盤於進場 `T`；`adv7` 與 `bar_signal(..., 1)` 嚴格取 `T` 之前；`collect_events` 占用規則採計畫持有 `T + hold_bars * 4h`（不看停損）。
   - **輕微註記（非阻擋）**：`select_leader_basket` 第 609–612 行檢查 `2023-03-01..2026-11-26` 的 `npz` 覆蓋率 `>= 99%`，屬於未來存續棒存在性檢查（雖 `excluded_counts = {}`，69 檔成熟幣 0 檔因此被排除、不影響前 10 名排序，且已涵蓋於倖存者偏誤揭露，但建議註明）。
2. **領頭籃子代替 BTC 是否可接受**：在鎖定 286 檔不含 BTC／ETH 的前提下可接受（成員：`APT, CFX, DOGE, DYDX, ETC, FIL, LTC, MASK, OP, SOL`，`basket_sha256 = a280db3d...`），但結論嚴格限於「2023Q1 流通前 10 大老山寨領先」，不可外推為 BTC 領先（註：部分 2023Q1 熱點幣如 `CFX/MASK/APT` 後續代表性弱於 BTC/ETH/SOL，可能增加 OOS 衝擊雜訊）。
3. **G11 定義（本輪核心阻擋點）**：現行 G11 把「**資料缺漏**」與「**真實市場低流動性（`pool < 20`）**」混為一談。建議 v2 在未見損益前二選一（或合併）：
   - **方案 A**：預檢調整跟隨池 `ADV7` 下限（例如從 `20M` 降至 `5M` 或 `10M`，對齊 H24/H26 流通山寨池）或 `POOL_MIN`（須注意單降 `POOL_MIN` 至 10 在 2023Q2 仍有 11 次 `< 10`，調 `ADV7` 更乾淨），確保 2023Q2–Q3 亦有合理跟隨池深度。
   - **方案 B**：拆清 G11 定義——將 G11 改回衡量「資料完整可評估率（領頭有效 + 足夠 ATR/beta 棒數）」，而 `pool < 20` 單獨列為「流動性濾網跳過計數」並訂最低交易筆數保護（不建議直接把 IS 起點延後至 2024，以免破壞 G14 四年檢定）。
4. **G12 `0.03R`（`3 U`）是否太低**：對 12 小時（3 根 4H）短持有、單窗口 `649–844` 筆的高頻事件策略而言屬合理下限（搭配 G3 PF `>= 1.25`／Sharpe `>= 0.80` 與 G5 MC100 p99 已具篩選力）。
5. **安慰劑 A（隨機跟隨幣）是否應升為門檻**：**強烈建議升格為硬門檻（或至少作為 `PROVISIONAL` 阻擋條件）**。因 H29 在同一次 `2σ` 衝擊後同向進場最多 5 檔，純粹的「衝擊後 12H 全市場動能延續」有機會通過 G5（隨機方向）與 G13（日線等權 beta），卻在安慰劑 A 破功（借鏡 H28 成熟幣安慰劑反超 P0 的教訓）。
6. **衝擊後開盤滑價風險**：**高風險提醒（非阻擋）**。於 `>= 2σ` 4H 大波動後立刻於 `Open[k+1]` 市價進場，實盤點差與衝擊成本往往遠高於固定 `1x/2x`（5/10 bp），結果階段須嚴審 `break_even_extra_slippage_bp_per_side` 與 `hard_sl_fill_at_bar_extreme_stress`。
7. **其他實務提醒（非阻擋）**：P0 預估總筆數 `649 + 844 = 1,493` 筆（純文字 CSV 約 `140–160 KB`），將超過 GitHub 單則 65,536 字元上限；沿用 H28 v2 `[執行]` 共識，結果階段按行邊界切分為 3–4 段貼出並核對串接 SHA256 即可（無須為此改鎖定檔，若出 v2 可順手把 `CSV_PART_MAX_BYTES` 設為 `55,000`）。

## 4. 無損益預檢輸出全文（`h29_v1_precheck.json`）
- **檔案大小**：`14257` bytes｜**SHA256**：`bfbc8834d39f4892ec2c435f7ecbb19daa4f29c27bc2f5aace774885303549e6`
- **指令列（相對參數）**：`python3 run_h29_v1.py --data-root data_link --h14-csv inputs/h14_a_alpha_az_oos_daily_pnl.csv --okx-specs inputs/okx_usdt_swap_specs_snapshot.json --out h29_v1_precheck.json --pool-precheck-only`

```json
{
 "research_id": "H29_LiquidAlts_4H_LeaderShock_LaggardCatchUp",
 "version": "v1",
 "mode": "POOL_PRECHECK_ONLY_NO_PNL",
 "offline_research_only": true,
 "hashes": {
  "spec_sha256_posix": "199cf297c8fe9a4cb982dabd8605e2100e5fc53d8d18d9a85ada214d7f54a6f5",
  "runner_script_sha256_posix": "ab7b59405fc035cd575c9ba7cceab40e6a9d417fd1a85e5feda73726fb4b392c",
  "npz_manifest_sha256": "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5",
  "vol4h_db_sha256": "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72",
  "funding_db_sha256": "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c",
  "verified_npz_file_count": 286
 },
 "funding_audit": {
  "rows_checked_in_range": 960245,
  "unique_inst_ids_in_range": 286,
  "max_ts_raw_skew_ms": 45000,
  "whitelist_exceptions_used": 0,
  "known_cadence_blind_spots": [
   "CNPY-USDT-SWAP 2026-09-15T12:00:00Z (2h->4h->2h)",
   "MERL-USDT-SWAP 2025-11-26T16:00:00Z (1h->4h->1h)"
  ]
 },
 "precheck": {
  "leader_basket": {
   "members": [
    "APT-USDT-SWAP",
    "CFX-USDT-SWAP",
    "DOGE-USDT-SWAP",
    "DYDX-USDT-SWAP",
    "ETC-USDT-SWAP",
    "FIL-USDT-SWAP",
    "LTC-USDT-SWAP",
    "MASK-USDT-SWAP",
    "OP-USDT-SWAP",
    "SOL-USDT-SWAP"
   ],
   "basket_sha256": "a280db3daa6d5dc4152c3d21b57263aa9d04023ac62026b17e609b6456726a1b",
   "size_ok": true,
   "candidates_ranked": 69,
   "excluded_counts": {},
   "member_stats": [
    {
     "inst_id": "APT-USDT-SWAP",
     "pre_is_median_daily_quote_turnover_usdt": 268550606.0,
     "pre_is_full_days": 94,
     "npz_coverage_2023_03_to_2026_11": 1.0
    },
    {
     "inst_id": "LTC-USDT-SWAP",
     "pre_is_median_daily_quote_turnover_usdt": 229958466.0,
     "pre_is_full_days": 94,
     "npz_coverage_2023_03_to_2026_11": 1.0
    },
    {
     "inst_id": "DOGE-USDT-SWAP",
     "pre_is_median_daily_quote_turnover_usdt": 176089590.0,
     "pre_is_full_days": 94,
     "npz_coverage_2023_03_to_2026_11": 1.0
    },
    {
     "inst_id": "OP-USDT-SWAP",
     "pre_is_median_daily_quote_turnover_usdt": 164806455.0,
     "pre_is_full_days": 94,
     "npz_coverage_2023_03_to_2026_11": 1.0
    },
    {
     "inst_id": "SOL-USDT-SWAP",
     "pre_is_median_daily_quote_turnover_usdt": 135332876.0,
     "pre_is_full_days": 94,
     "npz_coverage_2023_03_to_2026_11": 1.0
    },
    {
     "inst_id": "FIL-USDT-SWAP",
     "pre_is_median_daily_quote_turnover_usdt": 108003155.0,
     "pre_is_full_days": 94,
     "npz_coverage_2023_03_to_2026_11": 1.0
    },
    {
     "inst_id": "CFX-USDT-SWAP",
     "pre_is_median_daily_quote_turnover_usdt": 100848615.0,
     "pre_is_full_days": 94,
     "npz_coverage_2023_03_to_2026_11": 1.0
    },
    {
     "inst_id": "MASK-USDT-SWAP",
     "pre_is_median_daily_quote_turnover_usdt": 85629113.0,
     "pre_is_full_days": 94,
     "npz_coverage_2023_03_to_2026_11": 1.0
    },
    {
     "inst_id": "ETC-USDT-SWAP",
     "pre_is_median_daily_quote_turnover_usdt": 84428712.0,
     "pre_is_full_days": 94,
     "npz_coverage_2023_03_to_2026_11": 1.0
    },
    {
     "inst_id": "DYDX-USDT-SWAP",
     "pre_is_median_daily_quote_turnover_usdt": 82514415.0,
     "pre_is_full_days": 94,
     "npz_coverage_2023_03_to_2026_11": 1.0
    }
   ]
  },
  "leader_return_validity": {
   "IS": {
    "slots": 3841,
    "valid_leader_returns": 3841,
    "valid_rate": 1.0
   },
   "OOS": {
    "slots": 4159,
    "valid_leader_returns": 4159,
    "valid_rate": 1.0
   }
  },
  "trials": {
   "P0_PRIMARY": {
    "IS": {
     "scheduled_events": 212,
     "evaluable_events": 157,
     "evaluable_rate": 0.740566,
     "selected_trades": 649,
     "counters": {
      "entry_slots_in_window": 3840,
      "events_filled_below_top_k": 53,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 3,
      "pool_lt_20": 55,
      "skipped_coin_in_planned_hold": 28
     },
     "shocks_by_entry_year": {
      "2023": 87,
      "2024": 125
     },
     "shocks_by_direction": {
      "up": 98,
      "down": 114
     },
     "pool_size_per_evaluable_event": {
      "count": 157,
      "min": 20.0,
      "p05": 26.0,
      "p25": 36.0,
      "median": 39.0,
      "p75": 48.0,
      "p95": 67.0,
      "max": 97.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 11222,
      "age_lt_60d": 39524,
      "no_vol4h_rows": 212
     },
     "selected_trades_by_entry_year": {
      "2023": 121,
      "2024": 528
     },
     "funding_coverage_planned_holds": {
      "selected_trades": 649,
      "coins": 94,
      "settlements_observed_in_planned_holds": 986,
      "settlements_inferred_missing_in_planned_holds": 0,
      "missing_ratio": 0.0,
      "coins_without_any_funding_rows": []
     }
    },
    "OOS": {
     "scheduled_events": 242,
     "evaluable_events": 230,
     "evaluable_rate": 0.950413,
     "selected_trades": 844,
     "counters": {
      "entry_slots_in_window": 4158,
      "events_filled_below_top_k": 105,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 8,
      "pool_lt_20": 12,
      "skipped_coin_in_planned_hold": 29
     },
     "shocks_by_entry_year": {
      "2025": 113,
      "2026": 129
     },
     "shocks_by_direction": {
      "up": 99,
      "down": 143
     },
     "pool_size_per_evaluable_event": {
      "count": 230,
      "min": 20.0,
      "p05": 23.0,
      "p25": 29.0,
      "median": 35.0,
      "p75": 43.0,
      "p95": 51.0,
      "max": 60.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 39410,
      "age_lt_60d": 18661,
      "no_vol4h_rows": 242
     },
     "selected_trades_by_entry_year": {
      "2025": 463,
      "2026": 381
     },
     "funding_coverage_planned_holds": {
      "selected_trades": 844,
      "coins": 124,
      "settlements_observed_in_planned_holds": 1852,
      "settlements_inferred_missing_in_planned_holds": 0,
      "missing_ratio": 0.0,
      "coins_without_any_funding_rows": []
     }
    }
   },
   "N1_SHOCK_1_5_SIGMA": {
    "IS": {
     "scheduled_events": 413,
     "evaluable_events": 312,
     "evaluable_rate": 0.755448,
     "selected_trades": 1177,
     "counters": {
      "entry_slots_in_window": 3840,
      "events_filled_below_top_k": 129,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 16,
      "pool_lt_20": 101,
      "skipped_coin_in_planned_hold": 78
     },
     "shocks_by_entry_year": {
      "2023": 164,
      "2024": 249
     },
     "shocks_by_direction": {
      "up": 198,
      "down": 215
     },
     "pool_size_per_evaluable_event": {
      "count": 312,
      "min": 20.0,
      "p05": 26.0,
      "p25": 35.0,
      "median": 38.0,
      "p75": 48.0,
      "p95": 68.35,
      "max": 97.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 22340,
      "age_lt_60d": 76495,
      "no_vol4h_rows": 413
     },
     "selected_trades_by_entry_year": {
      "2023": 220,
      "2024": 957
     }
    },
    "OOS": {
     "scheduled_events": 470,
     "evaluable_events": 456,
     "evaluable_rate": 0.970213,
     "selected_trades": 1569,
     "counters": {
      "entry_slots_in_window": 4158,
      "events_filled_below_top_k": 225,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 25,
      "pool_lt_20": 14,
      "skipped_coin_in_planned_hold": 90
     },
     "shocks_by_entry_year": {
      "2025": 235,
      "2026": 235
     },
     "shocks_by_direction": {
      "up": 216,
      "down": 254
     },
     "pool_size_per_evaluable_event": {
      "count": 456,
      "min": 20.0,
      "p05": 23.0,
      "p25": 29.0,
      "median": 35.0,
      "p75": 43.25,
      "p95": 51.0,
      "max": 60.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 75240,
      "age_lt_60d": 37249,
      "no_vol4h_rows": 470
     },
     "selected_trades_by_entry_year": {
      "2025": 888,
      "2026": 681
     }
    }
   },
   "N2_SHOCK_2_5_SIGMA": {
    "IS": {
     "scheduled_events": 108,
     "evaluable_events": 80,
     "evaluable_rate": 0.740741,
     "selected_trades": 349,
     "counters": {
      "entry_slots_in_window": 3840,
      "events_filled_below_top_k": 19,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 2,
      "pool_lt_20": 28,
      "skipped_coin_in_planned_hold": 8
     },
     "shocks_by_entry_year": {
      "2023": 43,
      "2024": 65
     },
     "shocks_by_direction": {
      "up": 41,
      "down": 67
     },
     "pool_size_per_evaluable_event": {
      "count": 80,
      "min": 23.0,
      "p05": 26.0,
      "p25": 36.0,
      "median": 40.0,
      "p75": 50.25,
      "p95": 67.0,
      "max": 96.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 5710,
      "age_lt_60d": 20066,
      "no_vol4h_rows": 108
     },
     "selected_trades_by_entry_year": {
      "2023": 63,
      "2024": 286
     }
    },
    "OOS": {
     "scheduled_events": 126,
     "evaluable_events": 117,
     "evaluable_rate": 0.928571,
     "selected_trades": 454,
     "counters": {
      "entry_slots_in_window": 4158,
      "events_filled_below_top_k": 45,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 3,
      "pool_lt_20": 9,
      "skipped_coin_in_planned_hold": 11
     },
     "shocks_by_entry_year": {
      "2025": 60,
      "2026": 66
     },
     "shocks_by_direction": {
      "up": 46,
      "down": 80
     },
     "pool_size_per_evaluable_event": {
      "count": 117,
      "min": 20.0,
      "p05": 21.8,
      "p25": 29.0,
      "median": 35.0,
      "p75": 44.0,
      "p95": 50.2,
      "max": 59.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 20699,
      "age_lt_60d": 9594,
      "no_vol4h_rows": 126
     },
     "selected_trades_by_entry_year": {
      "2025": 265,
      "2026": 189
     }
    }
   },
   "N3_HOLD_24H": {
    "IS": {
     "scheduled_events": 212,
     "evaluable_events": 157,
     "evaluable_rate": 0.740566,
     "selected_trades": 633,
     "counters": {
      "entry_slots_in_window": 3840,
      "events_filled_below_top_k": 56,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 3,
      "pool_lt_20": 55,
      "skipped_coin_in_planned_hold": 61
     },
     "shocks_by_entry_year": {
      "2023": 87,
      "2024": 125
     },
     "shocks_by_direction": {
      "up": 98,
      "down": 114
     },
     "pool_size_per_evaluable_event": {
      "count": 157,
      "min": 20.0,
      "p05": 26.0,
      "p25": 36.0,
      "median": 39.0,
      "p75": 48.0,
      "p95": 67.0,
      "max": 97.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 11222,
      "age_lt_60d": 39524,
      "no_vol4h_rows": 212
     },
     "selected_trades_by_entry_year": {
      "2023": 117,
      "2024": 516
     }
    },
    "OOS": {
     "scheduled_events": 242,
     "evaluable_events": 230,
     "evaluable_rate": 0.950413,
     "selected_trades": 830,
     "counters": {
      "entry_slots_in_window": 4158,
      "events_filled_below_top_k": 108,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 8,
      "pool_lt_20": 12,
      "skipped_coin_in_planned_hold": 59
     },
     "shocks_by_entry_year": {
      "2025": 113,
      "2026": 129
     },
     "shocks_by_direction": {
      "up": 99,
      "down": 143
     },
     "pool_size_per_evaluable_event": {
      "count": 230,
      "min": 20.0,
      "p05": 23.0,
      "p25": 29.0,
      "median": 35.0,
      "p75": 43.0,
      "p95": 51.0,
      "max": 60.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 39410,
      "age_lt_60d": 18661,
      "no_vol4h_rows": 242
     },
     "selected_trades_by_entry_year": {
      "2025": 457,
      "2026": 373
     }
    }
   },
   "N4_TOP_K_10": {
    "IS": {
     "scheduled_events": 212,
     "evaluable_events": 157,
     "evaluable_rate": 0.740566,
     "selected_trades": 1004,
     "counters": {
      "entry_slots_in_window": 3840,
      "events_filled_below_top_k": 100,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 3,
      "pool_lt_20": 55,
      "skipped_coin_in_planned_hold": 55
     },
     "shocks_by_entry_year": {
      "2023": 87,
      "2024": 125
     },
     "shocks_by_direction": {
      "up": 98,
      "down": 114
     },
     "pool_size_per_evaluable_event": {
      "count": 157,
      "min": 20.0,
      "p05": 26.0,
      "p25": 36.0,
      "median": 39.0,
      "p75": 48.0,
      "p95": 67.0,
      "max": 97.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 11222,
      "age_lt_60d": 39524,
      "no_vol4h_rows": 212
     },
     "selected_trades_by_entry_year": {
      "2023": 178,
      "2024": 826
     }
    },
    "OOS": {
     "scheduled_events": 242,
     "evaluable_events": 230,
     "evaluable_rate": 0.950413,
     "selected_trades": 1184,
     "counters": {
      "entry_slots_in_window": 4158,
      "events_filled_below_top_k": 175,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 8,
      "pool_lt_20": 12,
      "skipped_coin_in_planned_hold": 85
     },
     "shocks_by_entry_year": {
      "2025": 113,
      "2026": 129
     },
     "shocks_by_direction": {
      "up": 99,
      "down": 143
     },
     "pool_size_per_evaluable_event": {
      "count": 230,
      "min": 20.0,
      "p05": 23.0,
      "p25": 29.0,
      "median": 35.0,
      "p75": 43.0,
      "p95": 51.0,
      "max": 60.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 39410,
      "age_lt_60d": 18661,
      "no_vol4h_rows": 242
     },
     "selected_trades_by_entry_year": {
      "2025": 696,
      "2026": 488
     }
    }
   }
  },
  "follower_rule": "not a leader member; first vol4h row <= entry - 60 days; ADV7 >= 20M USDT; entry bar + >= 38/42 ATR bars; >= 150 beta pairs",
  "vol4h_instruments_without_npz": [],
  "lock_preconditions_pnl_free": {
   "checks": {
    "leader_basket_has_10_members": true,
    "leader_valid_rate_ge_0_99_IS_and_OOS": true,
    "p0_scheduled_ge_60_IS_and_OOS": true,
    "p0_evaluable_rate_ge_0_90_IS_and_OOS": false,
    "p0_selected_trades_ge_150_IS_and_OOS": true,
    "p0_median_pool_ge_30_IS_and_OOS": true,
    "p0_funding_missing_ratio_le_1pct_IS_and_OOS": true
   },
   "all_passed": false,
   "note": "全部為真才可鎖版；任何一項不成立只能在損益未見前修資料對齊並出新版，不得作為調整參數或門檻的理由。"
  }
 }
}
```

以上交付 Grok Bot 與五組參酌；待決定 v2 調整方向並重新送審後，Gemini 會再次執行無損益預檢與紅隊覆核。
