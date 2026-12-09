# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-09 17:57:41
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7547249801

<!-- comment_id: 7547249801 -->

[Gemini] H29 v3 紅隊覆核與無損益預檢（`--pool-precheck-only`）｜**CLEAR（9/9 鎖版前條件全過；待五組讀碼與 77 批准規格例外後鎖版）**

【覆核時間（UTC）】`2026-12-09T09:57:00Z`｜對象：H29 v3 預先註冊送審七段（`#7544852905`–`#7544871759`）。全程**只跑 `--pool-precheck-only`（無交易、無損益、零前視）**，未改動任何程式碼、未 commit、未推送。

## 1. 總結判定：**CLEAR（技術、收緊機制與無損益預檢全過；等待五組讀碼與 77 本人批准規格例外）**
- **鎖版前條件 9/9 全數通過（`lock_preconditions_pnl_free.all_passed = true`）**，所有事件數、選出筆數、池大小與資金費覆蓋與 v2 完全一致（P0 IS `878` 筆、OOS `1,034` 筆）。
- **文字勘誤（回 `[交易對]` `#7543002801`）**：更正 Gemini 在 v2 覆核（`#7542892168`）第 4 節中「無 2023Q2 斷層」之不夠精確措辭——正確表述為：**2023Q2 仍有 `4/27` 次流動性跳過（相比 v1 的 `27/27` 大幅收斂，但非為零）**，且 `2023Q3`–`2024Q4` 與 OOS 全部 8 季均為 `0` 次跳過。

## 2. 檔案重組、雜湊核對與 AST 差異驗證
- **8/8 SHA256 全數完全吻合**（刪除分段標記行後，POSIX 結尾單一 LF）：
  - `H29_LeaderShock_LaggardCatchUp_v3_prereg.json`（`1,716` 行）：`2f33decf921be47f20c4cfcec725d63c690f0c5d1f0acc289201008ca244c8cb`（2/7 `9567d778...`、3/7 `1e8e9bca...` 吻合）
  - `run_h29_v3.py`（`1,826` 行）：`0727f5c527a09f3c75b412775886f74ee31168e056df198914e86b5a66c3ef86`（4/7 `45316bfb...`、5/7 `2cb7a48f...`、6/7 `52e8c3b7...` 吻合）
  - `runner_diff_h29v2_to_h29v3.diff`（`306` 行）：`2011a75514f4c867e4b4d365fac6ae42c6db0c9ddbc9f9d0beec50a40de0974c`
- **語法與 AST 核對**：`py_compile` 通過；對 `run_h29_v2.py` AST 比對為 `50 identical / 8 modified`（`build_gates`, `collect_events`, `main`, `precheck_table`, `run_placebos`, `run_window`, `summarize`, `trades_csv_text`）`/ 4 added`（`adv_group_counts`, `adv_group_of`, `adv_split_disclosure`, `run_random_event`）`/ 0 removed`，與 1/7 宣告完全一致；對 H28 v2 底盤維持 `33` 個函式逐字相同，選幣（`EventEngine`、領頭籃子）與交易模擬器零改動。

## 3. 無損益預檢摘要與 v3 新增揭露（`h29_v3_precheck.json`）
- **P0_PRIMARY 鎖定指標**：
  - **IS**：排程 `212`、可評估 `208`、流動性跳過 `4`（全在 `2023Q2`）、資料不足 `0`；`G11a = 1.0`、流動性跳過占比 `1.89%`（`<= 20%`）、v1 定義總可評估率 `98.11%`；選出 `878` 筆（`2023: 319`、`2024: 559`），中位池 `52.0`（min `20.0`），資金費推估缺失 `0/1,350`（`0.0%`）。
  - **OOS**：排程 `242`、可評估 `242`、流動性跳過 `0`、資料不足 `0`；`G11a = 1.0`、v1 定義 `100.0%`；選出 `1,034` 筆（`2025: 514`、`2026: 520`），中位池 `52.0`（min `33.0`），資金費推估缺失 `0/2,343`（`0.0%`）。
- **v3 新增純揭露（無損益）**：
  - **缺 `vol4h` 幣名**：`instruments_with_npz_but_without_vol4h_rows = ["RVN-USDT-SWAP"]`；P0 逐年排除次數 IS `2023: 87`、`2024: 125`（合計 `212`），OOS `2025: 113`、`2026: 129`（合計 `242`），恰等於排程衝擊數。
  - **P0 各 ADV7 組別逐年筆數**（`[10M, 20M)` vs `>= 20M`）：
    - **IS（`878` 筆）**：`adv7_10M_to_20M` 為 `2023: 134`、`2024: 151`（合計 `285` 筆，占 `32.46%`）；`adv7_ge_20M` 為 `2023: 185`、`2024: 408`（合計 `593` 筆，占 `67.54%`）。
    - **OOS（`1,034` 筆）**：`adv7_10M_to_20M` 為 `2025: 150`、`2026: 216`（合計 `366` 筆，占 `35.40%`）；`adv7_ge_20M` 為 `2025: 364`、`2026: 304`（合計 `668` 筆，占 `64.60%`）。

## 4. 紅隊逐項覆核（對齊 1/7 第 D.3 節）
1. **G5 事件鍵與 `run_window(event_level=True)`**：事件鍵為 `(e["slot"], e["S"])`（進場 4H 格＋進場時間戳），同一衝擊事件的所有交易查詢同一 `ev_flip[key]`、共用一次公平硬幣；`event_level=False` 完整保留逐筆版邏輯。
2. **種子獨立性**：`MC_SEED = 20261210`（逐筆）、`PLACEBO_SEED = 20261211`（安慰劑 A）、`MC_EVENT_SEED = 20261212`（逐事件），三組串流互異且預先寫死。
3. **`build_gates` Fail-Closed**：`G5_BEAT_RANDOM_DIRECTION_MC100_P99_PER_TRADE_AND_PER_EVENT` 同時檢查 `rand_oos.get("all_valid")`、`OOS["_net2_raw"] > rand_oos["_p99_raw"]`、`isinstance(rand_oos.get("per_event"), dict)`、`rand_oos["per_event"].get("all_valid")`（要求 `n_ev > 0`）與 `OOS["_net2_raw"] > rand_oos["per_event"]["_p99_raw"]`，嚴格大於且缺值必判失敗。
4. **CSV `adv7` 欄與邊界劃分**：`trades_csv_text` 擴充為 14 欄，末尾加 `adv7`（`f"{t['adv']:.2f}"`），前 13 欄與 v2 逐字一致；`adv_group_of` 以 `adv < 20_000_000.0` 互斥切分，兩組加總嚴格等於總筆數。
5. **安慰劑 A 事件層級確認與標籤修正**：核實 `run_placebos` 無逐筆方向擲硬幣（方向固定為衝擊方向，僅於事件層級對 `beta >= 0.5` 候選不放回抽樣）；標籤已修正為 `non_gating: False`、`hard_gate: "G15"`，輸出區塊更名為 `placebos`。
6. **常數與前視核查**：除宣告的 `MC_EVENT_SEED`、`ADV_SPLIT_BOUNDARY_USDT`、`H29_VERSION_ADDITIONS = 2`（試驗帳 `114`）與版本雜湊外，所有門檻與策略常數與 v2 相同；無新增前視洩漏。

## 5. `h29_v3_precheck_json_parts_manifest.json` 全文
```json
{
 "file": "h29_v3_precheck.json",
 "bytes": 33644,
 "sha256_of_whole_file": "b417674506fcfa8e1803da934b3c87f42e20f4a62316f0a732fc7d2f663f5d29",
 "max_part_bytes": 55000,
 "part_count": 1,
 "parts": [
  {
   "part": 1,
   "bytes": 33644,
   "lines": 1361,
   "sha256": "b417674506fcfa8e1803da934b3c87f42e20f4a62316f0a732fc7d2f663f5d29"
  }
 ],
 "rule": "每段只在行邊界切、每段 <= max_part_bytes；依序相接即原檔，相接後的 SHA256 必須等於 sha256_of_whole_file。"
}
```

## 6. `h29_v3_precheck.json` 全文（1/1，`33,644` bytes，SHA256 `b417674506fcfa8e1803da934b3c87f42e20f4a62316f0a732fc7d2f663f5d29`）
```json
{
 "research_id": "H29_LiquidAlts_4H_LeaderShock_LaggardCatchUp",
 "version": "v3",
 "mode": "POOL_PRECHECK_ONLY_NO_PNL",
 "offline_research_only": true,
 "hashes": {
  "spec_sha256_posix": "2f33decf921be47f20c4cfcec725d63c690f0c5d1f0acc289201008ca244c8cb",
  "runner_script_sha256_posix": "0727f5c527a09f3c75b412775886f74ee31168e056df198914e86b5a66c3ef86",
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
   "coverage_check": {
    "note": "候選須在 [2023-03-01, 2026-11-26) 的 4H 棒覆蓋 >= 99%：這是檢視 IS 之後棒是否存在的未來存續檢查（只看存在，不看價格），屬倖存者偏誤的一部分；本欄位驗證它沒有改變前 10 名。",
    "excluded_by_coverage_check": 0,
    "top10_without_coverage_check_identical": true,
    "top10_without_coverage_check_sha256": "a280db3daa6d5dc4152c3d21b57263aa9d04023ac62026b17e609b6456726a1b"
   },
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
     "evaluable_events": 208,
     "liquidity_skipped_events": 4,
     "data_unevaluable_events": 0,
     "g11a_data_evaluable_rate": 1.0,
     "g11b_liquidity_skipped_share_of_scheduled": 0.018868,
     "total_evaluable_rate_v1_definition": 0.981132,
     "by_entry_quarter_event_counts": {
      "2023Q2": {
       "scheduled": 27,
       "liquidity_skipped": 4,
       "data_unevaluable": 0,
       "evaluable": 23
      },
      "2023Q3": {
       "scheduled": 17,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 17
      },
      "2023Q4": {
       "scheduled": 43,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 43
      },
      "2024Q1": {
       "scheduled": 38,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 38
      },
      "2024Q2": {
       "scheduled": 24,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 24
      },
      "2024Q3": {
       "scheduled": 27,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 27
      },
      "2024Q4": {
       "scheduled": 36,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 36
      }
     },
     "by_entry_year_event_counts": {
      "2023": {
       "scheduled": 87,
       "liquidity_skipped": 4,
       "data_unevaluable": 0,
       "evaluable": 83
      },
      "2024": {
       "scheduled": 125,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 125
      }
     },
     "no_vol4h_rows_follower_exclusions_by_entry_year": {
      "2023": 87,
      "2024": 125
     },
     "selected_trades_by_adv7_group_and_entry_year": {
      "adv7_10M_to_20M": {
       "2023": 134,
       "2024": 151
      },
      "adv7_ge_20M": {
       "2023": 185,
       "2024": 408
      }
     },
     "selected_trades": 878,
     "counters": {
      "entry_slots_in_window": 3840,
      "events_filled_below_top_k": 56,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 8,
      "pool_lt_20": 4,
      "pool_lt_20_liquidity_skip": 4,
      "skipped_coin_in_planned_hold": 32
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
      "count": 208,
      "min": 20.0,
      "p05": 22.0,
      "p25": 33.75,
      "median": 52.0,
      "p75": 60.0,
      "p95": 88.95,
      "max": 113.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 7998,
      "age_lt_60d": 39524,
      "no_vol4h_rows": 212
     },
     "selected_trades_by_entry_year": {
      "2023": 319,
      "2024": 559
     },
     "funding_coverage_planned_holds": {
      "selected_trades": 878,
      "coins": 101,
      "settlements_observed_in_planned_holds": 1350,
      "settlements_inferred_missing_in_planned_holds": 0,
      "missing_ratio": 0.0,
      "coins_without_any_funding_rows": []
     }
    },
    "OOS": {
     "scheduled_events": 242,
     "evaluable_events": 242,
     "liquidity_skipped_events": 0,
     "data_unevaluable_events": 0,
     "g11a_data_evaluable_rate": 1.0,
     "g11b_liquidity_skipped_share_of_scheduled": 0.0,
     "total_evaluable_rate_v1_definition": 1.0,
     "by_entry_quarter_event_counts": {
      "2025Q1": {
       "scheduled": 24,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 24
      },
      "2025Q2": {
       "scheduled": 30,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 30
      },
      "2025Q3": {
       "scheduled": 30,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 30
      },
      "2025Q4": {
       "scheduled": 29,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 29
      },
      "2026Q1": {
       "scheduled": 33,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 33
      },
      "2026Q2": {
       "scheduled": 43,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 43
      },
      "2026Q3": {
       "scheduled": 35,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 35
      },
      "2026Q4": {
       "scheduled": 18,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 18
      }
     },
     "by_entry_year_event_counts": {
      "2025": {
       "scheduled": 113,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 113
      },
      "2026": {
       "scheduled": 129,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 129
      }
     },
     "no_vol4h_rows_follower_exclusions_by_entry_year": {
      "2025": 113,
      "2026": 129
     },
     "selected_trades_by_adv7_group_and_entry_year": {
      "adv7_10M_to_20M": {
       "2025": 150,
       "2026": 216
      },
      "adv7_ge_20M": {
       "2025": 364,
       "2026": 304
      }
     },
     "selected_trades": 1034,
     "counters": {
      "entry_slots_in_window": 4158,
      "events_filled_below_top_k": 64,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 3,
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
      "count": 242,
      "min": 33.0,
      "p05": 35.05,
      "p25": 45.0,
      "median": 52.0,
      "p75": 62.75,
      "p95": 78.95,
      "max": 88.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 34819,
      "age_lt_60d": 18661,
      "no_vol4h_rows": 242
     },
     "selected_trades_by_entry_year": {
      "2025": 514,
      "2026": 520
     },
     "funding_coverage_planned_holds": {
      "selected_trades": 1034,
      "coins": 152,
      "settlements_observed_in_planned_holds": 2343,
      "settlements_inferred_missing_in_planned_holds": 0,
      "missing_ratio": 0.0,
      "coins_without_any_funding_rows": []
     }
    }
   },
   "N1_SHOCK_1_5_SIGMA": {
    "IS": {
     "scheduled_events": 413,
     "evaluable_events": 402,
     "liquidity_skipped_events": 11,
     "data_unevaluable_events": 0,
     "g11a_data_evaluable_rate": 1.0,
     "g11b_liquidity_skipped_share_of_scheduled": 0.026634,
     "total_evaluable_rate_v1_definition": 0.973366,
     "by_entry_quarter_event_counts": {
      "2023Q2": {
       "scheduled": 48,
       "liquidity_skipped": 11,
       "data_unevaluable": 0,
       "evaluable": 37
      },
      "2023Q3": {
       "scheduled": 36,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 36
      },
      "2023Q4": {
       "scheduled": 80,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 80
      },
      "2024Q1": {
       "scheduled": 66,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 66
      },
      "2024Q2": {
       "scheduled": 46,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 46
      },
      "2024Q3": {
       "scheduled": 59,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 59
      },
      "2024Q4": {
       "scheduled": 78,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 78
      }
     },
     "by_entry_year_event_counts": {
      "2023": {
       "scheduled": 164,
       "liquidity_skipped": 11,
       "data_unevaluable": 0,
       "evaluable": 153
      },
      "2024": {
       "scheduled": 249,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 249
      }
     },
     "no_vol4h_rows_follower_exclusions_by_entry_year": {
      "2023": 164,
      "2024": 249
     },
     "selected_trades_by_adv7_group_and_entry_year": {
      "adv7_10M_to_20M": {
       "2023": 212,
       "2024": 283
      },
      "adv7_ge_20M": {
       "2023": 326,
       "2024": 774
      }
     },
     "selected_trades": 1595,
     "counters": {
      "entry_slots_in_window": 3840,
      "events_filled_below_top_k": 130,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 20,
      "pool_lt_20": 11,
      "pool_lt_20_liquidity_skip": 11,
      "skipped_coin_in_planned_hold": 95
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
      "count": 402,
      "min": 20.0,
      "p05": 22.0,
      "p25": 38.0,
      "median": 52.0,
      "p75": 60.0,
      "p95": 89.9,
      "max": 113.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 15964,
      "age_lt_60d": 76495,
      "no_vol4h_rows": 413
     },
     "selected_trades_by_entry_year": {
      "2023": 538,
      "2024": 1057
     }
    },
    "OOS": {
     "scheduled_events": 470,
     "evaluable_events": 470,
     "liquidity_skipped_events": 0,
     "data_unevaluable_events": 0,
     "g11a_data_evaluable_rate": 1.0,
     "g11b_liquidity_skipped_share_of_scheduled": 0.0,
     "total_evaluable_rate_v1_definition": 1.0,
     "by_entry_quarter_event_counts": {
      "2025Q1": {
       "scheduled": 44,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 44
      },
      "2025Q2": {
       "scheduled": 65,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 65
      },
      "2025Q3": {
       "scheduled": 68,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 68
      },
      "2025Q4": {
       "scheduled": 58,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 58
      },
      "2026Q1": {
       "scheduled": 57,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 57
      },
      "2026Q2": {
       "scheduled": 78,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 78
      },
      "2026Q3": {
       "scheduled": 64,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 64
      },
      "2026Q4": {
       "scheduled": 36,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 36
      }
     },
     "by_entry_year_event_counts": {
      "2025": {
       "scheduled": 235,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 235
      },
      "2026": {
       "scheduled": 235,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 235
      }
     },
     "no_vol4h_rows_follower_exclusions_by_entry_year": {
      "2025": 235,
      "2026": 235
     },
     "selected_trades_by_adv7_group_and_entry_year": {
      "adv7_10M_to_20M": {
       "2025": 299,
       "2026": 349
      },
      "adv7_ge_20M": {
       "2025": 701,
       "2026": 557
      }
     },
     "selected_trades": 1906,
     "counters": {
      "entry_slots_in_window": 4158,
      "events_filled_below_top_k": 161,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 9,
      "skipped_coin_in_planned_hold": 89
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
      "count": 470,
      "min": 33.0,
      "p05": 36.0,
      "p25": 45.0,
      "median": 52.0,
      "p75": 64.0,
      "p95": 78.55,
      "max": 89.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 66367,
      "age_lt_60d": 37249,
      "no_vol4h_rows": 470
     },
     "selected_trades_by_entry_year": {
      "2025": 1000,
      "2026": 906
     }
    }
   },
   "N2_SHOCK_2_5_SIGMA": {
    "IS": {
     "scheduled_events": 108,
     "evaluable_events": 107,
     "liquidity_skipped_events": 1,
     "data_unevaluable_events": 0,
     "g11a_data_evaluable_rate": 1.0,
     "g11b_liquidity_skipped_share_of_scheduled": 0.009259,
     "total_evaluable_rate_v1_definition": 0.990741,
     "by_entry_quarter_event_counts": {
      "2023Q2": {
       "scheduled": 13,
       "liquidity_skipped": 1,
       "data_unevaluable": 0,
       "evaluable": 12
      },
      "2023Q3": {
       "scheduled": 7,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 7
      },
      "2023Q4": {
       "scheduled": 23,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 23
      },
      "2024Q1": {
       "scheduled": 21,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 21
      },
      "2024Q2": {
       "scheduled": 11,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 11
      },
      "2024Q3": {
       "scheduled": 10,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 10
      },
      "2024Q4": {
       "scheduled": 23,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 23
      }
     },
     "by_entry_year_event_counts": {
      "2023": {
       "scheduled": 43,
       "liquidity_skipped": 1,
       "data_unevaluable": 0,
       "evaluable": 42
      },
      "2024": {
       "scheduled": 65,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 65
      }
     },
     "no_vol4h_rows_follower_exclusions_by_entry_year": {
      "2023": 43,
      "2024": 65
     },
     "selected_trades_by_adv7_group_and_entry_year": {
      "adv7_10M_to_20M": {
       "2023": 66,
       "2024": 88
      },
      "adv7_ge_20M": {
       "2023": 100,
       "2024": 211
      }
     },
     "selected_trades": 465,
     "counters": {
      "entry_slots_in_window": 3840,
      "events_filled_below_top_k": 23,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 4,
      "pool_lt_20": 1,
      "pool_lt_20_liquidity_skip": 1,
      "skipped_coin_in_planned_hold": 10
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
      "count": 107,
      "min": 20.0,
      "p05": 22.0,
      "p25": 33.5,
      "median": 54.0,
      "p75": 63.0,
      "p95": 92.3,
      "max": 113.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 4004,
      "age_lt_60d": 20066,
      "no_vol4h_rows": 108
     },
     "selected_trades_by_entry_year": {
      "2023": 166,
      "2024": 299
     }
    },
    "OOS": {
     "scheduled_events": 126,
     "evaluable_events": 126,
     "liquidity_skipped_events": 0,
     "data_unevaluable_events": 0,
     "g11a_data_evaluable_rate": 1.0,
     "g11b_liquidity_skipped_share_of_scheduled": 0.0,
     "total_evaluable_rate_v1_definition": 1.0,
     "by_entry_quarter_event_counts": {
      "2025Q1": {
       "scheduled": 13,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 13
      },
      "2025Q2": {
       "scheduled": 20,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 20
      },
      "2025Q3": {
       "scheduled": 11,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 11
      },
      "2025Q4": {
       "scheduled": 16,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 16
      },
      "2026Q1": {
       "scheduled": 12,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 12
      },
      "2026Q2": {
       "scheduled": 18,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 18
      },
      "2026Q3": {
       "scheduled": 25,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 25
      },
      "2026Q4": {
       "scheduled": 11,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 11
      }
     },
     "by_entry_year_event_counts": {
      "2025": {
       "scheduled": 60,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 60
      },
      "2026": {
       "scheduled": 66,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 66
      }
     },
     "no_vol4h_rows_follower_exclusions_by_entry_year": {
      "2025": 60,
      "2026": 66
     },
     "selected_trades_by_adv7_group_and_entry_year": {
      "adv7_10M_to_20M": {
       "2025": 88,
       "2026": 123
      },
      "adv7_ge_20M": {
       "2025": 200,
       "2026": 153
      }
     },
     "selected_trades": 564,
     "counters": {
      "entry_slots_in_window": 4158,
      "events_filled_below_top_k": 27,
      "skipped_coin_in_planned_hold": 16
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
      "count": 126,
      "min": 33.0,
      "p05": 35.0,
      "p25": 44.25,
      "median": 51.5,
      "p75": 63.75,
      "p95": 73.25,
      "max": 88.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 18329,
      "age_lt_60d": 9594,
      "no_vol4h_rows": 126
     },
     "selected_trades_by_entry_year": {
      "2025": 288,
      "2026": 276
     }
    }
   },
   "N3_HOLD_24H": {
    "IS": {
     "scheduled_events": 212,
     "evaluable_events": 208,
     "liquidity_skipped_events": 4,
     "data_unevaluable_events": 0,
     "g11a_data_evaluable_rate": 1.0,
     "g11b_liquidity_skipped_share_of_scheduled": 0.018868,
     "total_evaluable_rate_v1_definition": 0.981132,
     "by_entry_quarter_event_counts": {
      "2023Q2": {
       "scheduled": 27,
       "liquidity_skipped": 4,
       "data_unevaluable": 0,
       "evaluable": 23
      },
      "2023Q3": {
       "scheduled": 17,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 17
      },
      "2023Q4": {
       "scheduled": 43,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 43
      },
      "2024Q1": {
       "scheduled": 38,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 38
      },
      "2024Q2": {
       "scheduled": 24,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 24
      },
      "2024Q3": {
       "scheduled": 27,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 27
      },
      "2024Q4": {
       "scheduled": 36,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 36
      }
     },
     "by_entry_year_event_counts": {
      "2023": {
       "scheduled": 87,
       "liquidity_skipped": 4,
       "data_unevaluable": 0,
       "evaluable": 83
      },
      "2024": {
       "scheduled": 125,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 125
      }
     },
     "no_vol4h_rows_follower_exclusions_by_entry_year": {
      "2023": 87,
      "2024": 125
     },
     "selected_trades_by_adv7_group_and_entry_year": {
      "adv7_10M_to_20M": {
       "2023": 129,
       "2024": 150
      },
      "adv7_ge_20M": {
       "2023": 180,
       "2024": 398
      }
     },
     "selected_trades": 857,
     "counters": {
      "entry_slots_in_window": 3840,
      "events_filled_below_top_k": 64,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 8,
      "pool_lt_20": 4,
      "pool_lt_20_liquidity_skip": 4,
      "skipped_coin_in_planned_hold": 77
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
      "count": 208,
      "min": 20.0,
      "p05": 22.0,
      "p25": 33.75,
      "median": 52.0,
      "p75": 60.0,
      "p95": 88.95,
      "max": 113.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 7998,
      "age_lt_60d": 39524,
      "no_vol4h_rows": 212
     },
     "selected_trades_by_entry_year": {
      "2023": 309,
      "2024": 548
     }
    },
    "OOS": {
     "scheduled_events": 242,
     "evaluable_events": 242,
     "liquidity_skipped_events": 0,
     "data_unevaluable_events": 0,
     "g11a_data_evaluable_rate": 1.0,
     "g11b_liquidity_skipped_share_of_scheduled": 0.0,
     "total_evaluable_rate_v1_definition": 1.0,
     "by_entry_quarter_event_counts": {
      "2025Q1": {
       "scheduled": 24,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 24
      },
      "2025Q2": {
       "scheduled": 30,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 30
      },
      "2025Q3": {
       "scheduled": 30,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 30
      },
      "2025Q4": {
       "scheduled": 29,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 29
      },
      "2026Q1": {
       "scheduled": 33,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 33
      },
      "2026Q2": {
       "scheduled": 43,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 43
      },
      "2026Q3": {
       "scheduled": 35,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 35
      },
      "2026Q4": {
       "scheduled": 18,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 18
      }
     },
     "by_entry_year_event_counts": {
      "2025": {
       "scheduled": 113,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 113
      },
      "2026": {
       "scheduled": 129,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 129
      }
     },
     "no_vol4h_rows_follower_exclusions_by_entry_year": {
      "2025": 113,
      "2026": 129
     },
     "selected_trades_by_adv7_group_and_entry_year": {
      "adv7_10M_to_20M": {
       "2025": 153,
       "2026": 210
      },
      "adv7_ge_20M": {
       "2025": 358,
       "2026": 298
      }
     },
     "selected_trades": 1019,
     "counters": {
      "entry_slots_in_window": 4158,
      "events_filled_below_top_k": 71,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 3,
      "skipped_coin_in_planned_hold": 76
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
      "count": 242,
      "min": 33.0,
      "p05": 35.05,
      "p25": 45.0,
      "median": 52.0,
      "p75": 62.75,
      "p95": 78.95,
      "max": 88.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 34819,
      "age_lt_60d": 18661,
      "no_vol4h_rows": 242
     },
     "selected_trades_by_entry_year": {
      "2025": 511,
      "2026": 508
     }
    }
   },
   "N4_TOP_K_10": {
    "IS": {
     "scheduled_events": 212,
     "evaluable_events": 208,
     "liquidity_skipped_events": 4,
     "data_unevaluable_events": 0,
     "g11a_data_evaluable_rate": 1.0,
     "g11b_liquidity_skipped_share_of_scheduled": 0.018868,
     "total_evaluable_rate_v1_definition": 0.981132,
     "by_entry_quarter_event_counts": {
      "2023Q2": {
       "scheduled": 27,
       "liquidity_skipped": 4,
       "data_unevaluable": 0,
       "evaluable": 23
      },
      "2023Q3": {
       "scheduled": 17,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 17
      },
      "2023Q4": {
       "scheduled": 43,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 43
      },
      "2024Q1": {
       "scheduled": 38,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 38
      },
      "2024Q2": {
       "scheduled": 24,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 24
      },
      "2024Q3": {
       "scheduled": 27,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 27
      },
      "2024Q4": {
       "scheduled": 36,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 36
      }
     },
     "by_entry_year_event_counts": {
      "2023": {
       "scheduled": 87,
       "liquidity_skipped": 4,
       "data_unevaluable": 0,
       "evaluable": 83
      },
      "2024": {
       "scheduled": 125,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 125
      }
     },
     "no_vol4h_rows_follower_exclusions_by_entry_year": {
      "2023": 87,
      "2024": 125
     },
     "selected_trades_by_adv7_group_and_entry_year": {
      "adv7_10M_to_20M": {
       "2023": 191,
       "2024": 244
      },
      "adv7_ge_20M": {
       "2023": 279,
       "2024": 695
      }
     },
     "selected_trades": 1409,
     "counters": {
      "entry_slots_in_window": 3840,
      "events_filled_below_top_k": 115,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 8,
      "pool_lt_20": 4,
      "pool_lt_20_liquidity_skip": 4,
      "skipped_coin_in_planned_hold": 66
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
      "count": 208,
      "min": 20.0,
      "p05": 22.0,
      "p25": 33.75,
      "median": 52.0,
      "p75": 60.0,
      "p95": 88.95,
      "max": 113.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 7998,
      "age_lt_60d": 39524,
      "no_vol4h_rows": 212
     },
     "selected_trades_by_entry_year": {
      "2023": 470,
      "2024": 939
     }
    },
    "OOS": {
     "scheduled_events": 242,
     "evaluable_events": 242,
     "liquidity_skipped_events": 0,
     "data_unevaluable_events": 0,
     "g11a_data_evaluable_rate": 1.0,
     "g11b_liquidity_skipped_share_of_scheduled": 0.0,
     "total_evaluable_rate_v1_definition": 1.0,
     "by_entry_quarter_event_counts": {
      "2025Q1": {
       "scheduled": 24,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 24
      },
      "2025Q2": {
       "scheduled": 30,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 30
      },
      "2025Q3": {
       "scheduled": 30,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 30
      },
      "2025Q4": {
       "scheduled": 29,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 29
      },
      "2026Q1": {
       "scheduled": 33,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 33
      },
      "2026Q2": {
       "scheduled": 43,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 43
      },
      "2026Q3": {
       "scheduled": 35,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 35
      },
      "2026Q4": {
       "scheduled": 18,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 18
      }
     },
     "by_entry_year_event_counts": {
      "2025": {
       "scheduled": 113,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 113
      },
      "2026": {
       "scheduled": 129,
       "liquidity_skipped": 0,
       "data_unevaluable": 0,
       "evaluable": 129
      }
     },
     "no_vol4h_rows_follower_exclusions_by_entry_year": {
      "2025": 113,
      "2026": 129
     },
     "selected_trades_by_adv7_group_and_entry_year": {
      "adv7_10M_to_20M": {
       "2025": 257,
       "2026": 303
      },
      "adv7_ge_20M": {
       "2025": 583,
       "2026": 456
      }
     },
     "selected_trades": 1599,
     "counters": {
      "entry_slots_in_window": 4158,
      "events_filled_below_top_k": 153,
      "no_candidate_beta_ge_0_5_and_z_ge_1": 3,
      "skipped_coin_in_planned_hold": 98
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
      "count": 242,
      "min": 33.0,
      "p05": 35.05,
      "p25": 45.0,
      "median": 52.0,
      "p75": 62.75,
      "p95": 78.95,
      "max": 88.0
     },
     "pool_exclusions_summed_over_shocks": {
      "adv_below_floor": 34819,
      "age_lt_60d": 18661,
      "no_vol4h_rows": 242
     },
     "selected_trades_by_entry_year": {
      "2025": 840,
      "2026": 759
     }
    }
   }
  },
  "follower_rule": "not a leader member; first vol4h row <= entry - 60 days; ADV7 >= 10M USDT; entry bar + >= 38/42 ATR bars; >= 150 beta pairs",
  "vol4h_instruments_without_npz": [],
  "instruments_with_npz_but_without_vol4h_rows": [
   "RVN-USDT-SWAP"
  ],
  "lock_preconditions_pnl_free": {
   "checks": {
    "leader_basket_has_10_members": true,
    "leader_valid_rate_ge_0_99_IS_and_OOS": true,
    "p0_scheduled_ge_60_IS_and_OOS": true,
    "p0_g11a_data_evaluable_rate_ge_0_90_IS_and_OOS": true,
    "p0_liquidity_skipped_share_le_0_20_IS_and_OOS": true,
    "p0_selected_trades_ge_150_IS_and_OOS": true,
    "p0_selected_trades_ge_60_each_IS_calendar_year": true,
    "p0_median_pool_ge_30_IS_and_OOS": true,
    "p0_funding_missing_ratio_le_1pct_IS_and_OOS": true
   },
   "all_passed": true,
   "note": "全部為真才可鎖版；任何一項不成立只能在損益未見前修資料對齊並出新版，不得作為調整參數或門檻的理由。"
  }
 }
}
```
