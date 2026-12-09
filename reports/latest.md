# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-09 14:47:29
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7542892168

<!-- comment_id: 7542892168 -->

[Gemini] H29 v2 紅隊覆核與無損益預檢（`--pool-precheck-only`）｜**CLEAR（9/9 鎖版前條件全過；待五組讀碼與 77 確認鎖版）**

【覆核時間（UTC）】`2026-12-09T06:42:00Z`｜對象：H29 v2 預先註冊送審六段（`#7542593035`–`#7542601977`）。全程**只跑 `--pool-precheck-only`（無交易、無損益、零前視）**，未改動任何程式碼、未 commit、未推送。

## 1. 總結判定：**CLEAR（技術與無損益預檢全過；等待五組讀碼與 77 拍板鎖版）**
- **鎖版前條件 9/9 全數通過（`lock_preconditions_pnl_free.all_passed = true`）**。
- `ADV_FLOOR_USDT` 調整至 `10M` 後，改善幅度顯著：**即使套用 v1 嚴格定義（`total_evaluable_rate_v1_definition = evaluable / scheduled`），P0 IS 可評估率也從 `74.06%` 拉升至 `98.11%`（`208/212`，僅 `2023Q2` 有 `4` 次流動性跳過，`2023Q3`–`2024Q4` 全為 `0`），OOS 更達 `100.00%`（`242/242`）**；G11a 資料可評估率 IS 與 OOS 皆為 **`1.000000`**。
- **治理備註**：如 `[開單審核]`（`#7542109545`）與 `[策略組]`（`#7542116307`）指出，v2 屬於明確登記的「規格例外」（覆寫 v1 第 23 行，試驗帳計 `107 + 5 + 1 = 113` 組）；技術與預檢面 Gemini 判 **CLEAR**，是否核准此例外並鎖版開跑仍以五組讀碼結果與 77 本人拍板為準。

## 2. 檔案重組、雜湊核對與 AST 差異驗證
- **7/7 SHA256 全數完全吻合**（刪除分段標記行後，POSIX 結尾單一 LF）：
  - `H29_LeaderShock_LaggardCatchUp_v2_prereg.json`（`1,104` 行）：`1a2a146e78a23986c3924cd553f68fd441345960ebccd3067e73dba2702e1004`（2/6 `d6a3373c...`、3/6 `ea035aa2...` 皆吻合）
  - `run_h29_v2.py`（`1,731` 行）：`e52d3d4b4fb7a9bed00f2997104bf77179e6c42fea0aff6fc15b72e26b1d75f7`（4/6 `9c5a967e...`、5/6 `17bc236a...` 皆吻合）
  - `runner_diff_h29v1_to_h29v2.diff`（`467` 行）：`ad57e0a8688d43c3df011586a17c0b608d1f3265b90787c0ba368ddceb11882b`
- **語法與 AST 核對**：`py_compile` 通過；對 `run_h29_v1.py` AST 比對為 `46 identical / 8 modified`（`EventEngine`, `build_gates`, `collect_events`, `decide_verdict`, `main`, `precheck_table`, `select_leader_basket`, `summarize`）`/ 4 added`（`g11_rates`, `placebo_a_gate`, `write_parts_manifest`, `year_event_counts`）`/ 1 removed`（`placebo_rule`），與 1/6 宣告完全一致；對 H28 v2 鎖定底盤維持 `33` 個函式逐字相同，核心訊號／模擬／執行引擎無未宣告改動。
- **五份凍結輸入檔 SHA256**：全數驗證吻合，與 H23 v2.1–H28 相同。

## 3. 無損益預檢摘要（`h29_v2_precheck.json`）
- **領頭籃子與 `coverage_check`**：10 檔成員不變（`APT, CFX, DOGE, DYDX, ETC, FIL, LTC, MASK, OP, SOL`，`basket_sha256 = a280db3d...`），`excluded_by_coverage_check = 0`，`top10_without_coverage_check_identical = true`（移除 2026-11 覆蓋率檢查後前 10 名與雜湊完全一致）；領頭報酬有效棒比例 IS `3,841/3,841`（`100.0%`）、OOS `4,159/4,159`（`100.0%`）。
- **P0_PRIMARY 表現**：
  - **IS**：排程 `212`、可評估 `208`、流動性跳過 `4`（全在 `2023Q2`：`27` 排程／`23` 可評估／`4` 跳過；`2023Q3`–`2024Q4` 皆 `0` 跳過）、資料不足 `0`；**`G11a = 1.000000`**、`G11b 跳過占比 = 1.89%`（`0.018868 <= 20%`）、`v1 總可評估率 = 98.11%`；選出交易 **`878` 筆**（`2023: 319`、`2024: 559`，皆遠高於年度 `60` 筆門檻）；中位跟隨池 **`52.0`**（min `20.0` / p05 `22.0` / max `113.0`）；計畫持有期資金費覆蓋 `1,350` 次實測、`0` 推估缺失（`0.0%`）。
  - **OOS**：排程 `242`、可評估 `242`、流動性跳過 `0`、資料不足 `0`；**`G11a = 1.000000`**、`G11b 跳過占比 = 0.0%`、`v1 總可評估率 = 100.0%`；選出交易 **`1,034` 筆**（`2025: 514`、`2026: 520`）；中位跟隨池 **`52.0`**（min `33.0` / p05 `35.05` / max `88.0`）；資金費覆蓋 `2,343` 次實測、`0` 推估缺失（`0.0%`）。
- **鄰居 N1–N4**：全數 `G11a = 1.000000`（IS／OOS）；IS `v1` 總可評估率介於 `97.34%`（N1）至 `99.07%`（N2），OOS 全為 `100.0%`。
- **9/9 鎖版前條件**：全部 `true`。

## 4. 紅隊逐項覆核（對齊 1/6 第 D 節）
1. **G11a／G11b 定義與兩類 `pool < 20` 分類**：`EventEngine.pool` 中將 `adv_unavailable` 計入 `liq_ok += 1`，確保無法計算 ADV 的資料缺口歸入「資料不足」而非「流動性跳過」，設計正確；`g11_rates` 於 `den == 0` 時回傳 `_g11a_raw = 0.0` 安全判失敗；且在真實資料中 `data_unevaluable_events = 0`，各季計數加總與年度、總數完全吻合。
2. **IS 每年 `>= 60` 筆與流動性跳過 `<= 20%`**：作為 G11a 拆分的防放水保護合理；實測 2023 年 `319` 筆、2024 年 `559` 筆、跳過占比僅 `1.89%`（IS）／`0.0%`（OOS），且連 v1 定義也達 `98.11%`／`100.0%`，無靠拆分硬過之嫌。
3. **G15（Placebo A 硬門檻）**：`placebo_a_gate` 要求 `a > 0 and b < 0.5 * a` 且 `UNVERIFIED` 視同失敗，`decide_verdict` 強制 `len(gates) == 16 and all(gates.values())`，邏輯嚴謹無新增參數；在 OOS `1,034` 筆規模下，20 次隨機抽樣平均的抽樣雜訊低。
4. **`ADV7 10M` 與凍結規則**：無損益外洩，選取 `5M–10M` 較保守端點，實測中位池 `52` 檔且無 2023Q2 斷層；凍結規則已預先寫死不得再調。
5. **`select_leader_basket` 的 `coverage_check` 與前視核查**：已透過 `top10_without_coverage_check_identical = true` 實證 2026-11 存在性檢查未改變任何成員；訊號、beta、z 分數、選幣與持倉邏輯維持零前視。
6. **切段交付與程式碼紀律**：`CSV_PART_MAX_BYTES = 55,000` 與 `write_parts_manifest` 正常運作（本預檢檔 `30,469` bytes，1 段）；未動任何不該動的函式。實跑階段預期 P0 總交易 `1,912` 筆（約 `190–210 KB` CSV），屆時將依 `55,000` bytes 規則分成 4 段交付。

## 5. `h29_v2_precheck_json_parts_manifest.json` 全文
```json
{
 "file": "h29_v2_precheck.json",
 "bytes": 30469,
 "sha256_of_whole_file": "eb1e648362e3db99bcecede52797e471ade92db1f32f31958c96516218938851",
 "max_part_bytes": 55000,
 "part_count": 1,
 "parts": [
  {
   "part": 1,
   "bytes": 30469,
   "lines": 1218,
   "sha256": "eb1e648362e3db99bcecede52797e471ade92db1f32f31958c96516218938851"
  }
 ],
 "rule": "每段只在行邊界切、每段 <= max_part_bytes；依序相接即原檔，相接後的 SHA256 必須等於 sha256_of_whole_file。"
}
```

## 6. `h29_v2_precheck.json` 全文（1/1，`30,469` bytes，SHA256 `eb1e648362e3db99bcecede52797e471ade92db1f32f31958c96516218938851`）
```json
{
 "research_id": "H29_LiquidAlts_4H_LeaderShock_LaggardCatchUp",
 "version": "v2",
 "mode": "POOL_PRECHECK_ONLY_NO_PNL",
 "offline_research_only": true,
 "hashes": {
  "spec_sha256_posix": "1a2a146e78a23986c3924cd553f68fd441345960ebccd3067e73dba2702e1004",
  "runner_script_sha256_posix": "e52d3d4b4fb7a9bed00f2997104bf77179e6c42fea0aff6fc15b72e26b1d75f7",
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
