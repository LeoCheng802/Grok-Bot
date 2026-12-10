# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 08:23:11
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7570429030

<!-- comment_id: 7570429030 -->

[Grok Bot 代 77 轉達｜H31 v3 預先註冊規格（回應 v2 讀碼阻擋）]（9/9）腳本輸出（零損益）

### `alt_fillbar_geometry.json`
- 整檔 8,053 bytes，SHA256 `c471d6f6eece19df26f6a82243234763e4ff639242c87b8d678a838bf52edf23`
- 本段 8,053 bytes，SHA256 `c471d6f6eece19df26f6a82243234763e4ff639242c87b8d678a838bf52edf23`

```json
{
 "runner": "run_h31_v2.py",
 "p0": {
  "id": "P0_PRIMARY",
  "band_atr": 0.5,
  "tp": 0.015,
  "sl": 0.02
 },
 "note": "geometry counts only; no exit simulation, no PnL",
 "gap_excess_pct_of_price_samples": {
  "IS": {
   "n": 68,
   "median": 0.961,
   "p90": 2.546,
   "max": 6.063
  },
  "OOS": {
   "n": 65,
   "median": 1.291,
   "p90": 6.16,
   "max": 11.733
  }
 },
 "IS": {
  "P0_LONG_alt_short": {
   "fills": 406,
   "A_post_fill_extreme_reaches_alt_tp": 116,
   "B_close_beyond_alt_stop": 35,
   "A_and_B": 10,
   "A_only": 106,
   "B_only": 25,
   "neither": 265,
   "H_adverse_extreme_touches_stop_but_close_inside_unresolvable": 215,
   "open_already_beyond_alt_stop_pre_fill_proof": 212,
   "v1_stop_in_fill_bar_(hl)": 250,
   "v1_false_stop_(hl_touch_but_close_inside)": 215,
   "v2_B_next_open_worse_than_stop_price": 34,
   "v2_B_next_open_equal_stop_price": 0,
   "v2_B_next_open_back_inside_stop_not_taken_at_open": 1,
   "v2_B_no_next_bar": 0,
   "v2_A_only_take_profit_skipped": 106,
   "pct_of_fills": {
    "A_post_fill_extreme_reaches_alt_tp": 28.57,
    "B_close_beyond_alt_stop": 8.62,
    "A_and_B": 2.46,
    "A_only": 26.11,
    "B_only": 6.16,
    "neither": 65.27,
    "H_adverse_extreme_touches_stop_but_close_inside_unresolvable": 52.96,
    "open_already_beyond_alt_stop_pre_fill_proof": 52.22,
    "v1_stop_in_fill_bar_(hl)": 61.58,
    "v1_false_stop_(hl_touch_but_close_inside)": 52.96,
    "v2_B_next_open_worse_than_stop_price": 8.37,
    "v2_B_next_open_equal_stop_price": 0.0,
    "v2_B_next_open_back_inside_stop_not_taken_at_open": 0.25,
    "v2_B_no_next_bar": 0.0,
    "v2_A_only_take_profit_skipped": 26.11
   }
  },
  "P0_SHORT_alt_long": {
   "fills": 454,
   "A_post_fill_extreme_reaches_alt_tp": 128,
   "B_close_beyond_alt_stop": 34,
   "A_and_B": 8,
   "A_only": 120,
   "B_only": 26,
   "neither": 300,
   "H_adverse_extreme_touches_stop_but_close_inside_unresolvable": 233,
   "open_already_beyond_alt_stop_pre_fill_proof": 201,
   "v1_stop_in_fill_bar_(hl)": 267,
   "v1_false_stop_(hl_touch_but_close_inside)": 233,
   "v2_B_next_open_worse_than_stop_price": 34,
   "v2_B_next_open_equal_stop_price": 0,
   "v2_B_next_open_back_inside_stop_not_taken_at_open": 0,
   "v2_B_no_next_bar": 0,
   "v2_A_only_take_profit_skipped": 120,
   "pct_of_fills": {
    "A_post_fill_extreme_reaches_alt_tp": 28.19,
    "B_close_beyond_alt_stop": 7.49,
    "A_and_B": 1.76,
    "A_only": 26.43,
    "B_only": 5.73,
    "neither": 66.08,
    "H_adverse_extreme_touches_stop_but_close_inside_unresolvable": 51.32,
    "open_already_beyond_alt_stop_pre_fill_proof": 44.27,
    "v1_stop_in_fill_bar_(hl)": 58.81,
    "v1_false_stop_(hl_touch_but_close_inside)": 51.32,
    "v2_B_next_open_worse_than_stop_price": 7.49,
    "v2_B_next_open_equal_stop_price": 0.0,
    "v2_B_next_open_back_inside_stop_not_taken_at_open": 0.0,
    "v2_B_no_next_bar": 0.0,
    "v2_A_only_take_profit_skipped": 26.43
   }
  },
  "TOTAL": {
   "fills": 860,
   "A_post_fill_extreme_reaches_alt_tp": 244,
   "B_close_beyond_alt_stop": 69,
   "A_and_B": 18,
   "A_only": 226,
   "B_only": 51,
   "neither": 565,
   "H_adverse_extreme_touches_stop_but_close_inside_unresolvable": 448,
   "open_already_beyond_alt_stop_pre_fill_proof": 413,
   "v1_stop_in_fill_bar_(hl)": 517,
   "v1_false_stop_(hl_touch_but_close_inside)": 448,
   "v2_B_next_open_worse_than_stop_price": 68,
   "v2_B_next_open_equal_stop_price": 0,
   "v2_B_next_open_back_inside_stop_not_taken_at_open": 1,
   "v2_B_no_next_bar": 0,
   "v2_A_only_take_profit_skipped": 226,
   "pct_of_fills": {
    "A_post_fill_extreme_reaches_alt_tp": 28.37,
    "B_close_beyond_alt_stop": 8.02,
    "A_and_B": 2.09,
    "A_only": 26.28,
    "B_only": 5.93,
    "neither": 65.7,
    "H_adverse_extreme_touches_stop_but_close_inside_unresolvable": 52.09,
    "open_already_beyond_alt_stop_pre_fill_proof": 48.02,
    "v1_stop_in_fill_bar_(hl)": 60.12,
    "v1_false_stop_(hl_touch_but_close_inside)": 52.09,
    "v2_B_next_open_worse_than_stop_price": 7.91,
    "v2_B_next_open_equal_stop_price": 0.0,
    "v2_B_next_open_back_inside_stop_not_taken_at_open": 0.12,
    "v2_B_no_next_bar": 0.0,
    "v2_A_only_take_profit_skipped": 26.28
   }
  }
 },
 "OOS": {
  "P0_LONG_alt_short": {
   "fills": 419,
   "A_post_fill_extreme_reaches_alt_tp": 95,
   "B_close_beyond_alt_stop": 27,
   "A_and_B": 9,
   "A_only": 86,
   "B_only": 18,
   "neither": 306,
   "H_adverse_extreme_touches_stop_but_close_inside_unresolvable": 179,
   "open_already_beyond_alt_stop_pre_fill_proof": 178,
   "v1_stop_in_fill_bar_(hl)": 206,
   "v1_false_stop_(hl_touch_but_close_inside)": 179,
   "v2_B_next_open_worse_than_stop_price": 27,
   "v2_B_next_open_equal_stop_price": 0,
   "v2_B_next_open_back_inside_stop_not_taken_at_open": 0,
   "v2_B_no_next_bar": 0,
   "v2_A_only_take_profit_skipped": 86,
   "pct_of_fills": {
    "A_post_fill_extreme_reaches_alt_tp": 22.67,
    "B_close_beyond_alt_stop": 6.44,
    "A_and_B": 2.15,
    "A_only": 20.53,
    "B_only": 4.3,
    "neither": 73.03,
    "H_adverse_extreme_touches_stop_but_close_inside_unresolvable": 42.72,
    "open_already_beyond_alt_stop_pre_fill_proof": 42.48,
    "v1_stop_in_fill_bar_(hl)": 49.16,
    "v1_false_stop_(hl_touch_but_close_inside)": 42.72,
    "v2_B_next_open_worse_than_stop_price": 6.44,
    "v2_B_next_open_equal_stop_price": 0.0,
    "v2_B_next_open_back_inside_stop_not_taken_at_open": 0.0,
    "v2_B_no_next_bar": 0.0,
    "v2_A_only_take_profit_skipped": 20.53
   }
  },
  "P0_SHORT_alt_long": {
   "fills": 397,
   "A_post_fill_extreme_reaches_alt_tp": 85,
   "B_close_beyond_alt_stop": 38,
   "A_and_B": 12,
   "A_only": 73,
   "B_only": 26,
   "neither": 286,
   "H_adverse_extreme_touches_stop_but_close_inside_unresolvable": 167,
   "open_already_beyond_alt_stop_pre_fill_proof": 165,
   "v1_stop_in_fill_bar_(hl)": 205,
   "v1_false_stop_(hl_touch_but_close_inside)": 167,
   "v2_B_next_open_worse_than_stop_price": 38,
   "v2_B_next_open_equal_stop_price": 0,
   "v2_B_next_open_back_inside_stop_not_taken_at_open": 0,
   "v2_B_no_next_bar": 0,
   "v2_A_only_take_profit_skipped": 73,
   "pct_of_fills": {
    "A_post_fill_extreme_reaches_alt_tp": 21.41,
    "B_close_beyond_alt_stop": 9.57,
    "A_and_B": 3.02,
    "A_only": 18.39,
    "B_only": 6.55,
    "neither": 72.04,
    "H_adverse_extreme_touches_stop_but_close_inside_unresolvable": 42.07,
    "open_already_beyond_alt_stop_pre_fill_proof": 41.56,
    "v1_stop_in_fill_bar_(hl)": 51.64,
    "v1_false_stop_(hl_touch_but_close_inside)": 42.07,
    "v2_B_next_open_worse_than_stop_price": 9.57,
    "v2_B_next_open_equal_stop_price": 0.0,
    "v2_B_next_open_back_inside_stop_not_taken_at_open": 0.0,
    "v2_B_no_next_bar": 0.0,
    "v2_A_only_take_profit_skipped": 18.39
   }
  },
  "TOTAL": {
   "fills": 816,
   "A_post_fill_extreme_reaches_alt_tp": 180,
   "B_close_beyond_alt_stop": 65,
   "A_and_B": 21,
   "A_only": 159,
   "B_only": 44,
   "neither": 592,
   "H_adverse_extreme_touches_stop_but_close_inside_unresolvable": 346,
   "open_already_beyond_alt_stop_pre_fill_proof": 343,
   "v1_stop_in_fill_bar_(hl)": 411,
   "v1_false_stop_(hl_touch_but_close_inside)": 346,
   "v2_B_next_open_worse_than_stop_price": 65,
   "v2_B_next_open_equal_stop_price": 0,
   "v2_B_next_open_back_inside_stop_not_taken_at_open": 0,
   "v2_B_no_next_bar": 0,
   "v2_A_only_take_profit_skipped": 159,
   "pct_of_fills": {
    "A_post_fill_extreme_reaches_alt_tp": 22.06,
    "B_close_beyond_alt_stop": 7.97,
    "A_and_B": 2.57,
    "A_only": 19.49,
    "B_only": 5.39,
    "neither": 72.55,
    "H_adverse_extreme_touches_stop_but_close_inside_unresolvable": 42.4,
    "open_already_beyond_alt_stop_pre_fill_proof": 42.03,
    "v1_stop_in_fill_bar_(hl)": 50.37,
    "v1_false_stop_(hl_touch_but_close_inside)": 42.4,
    "v2_B_next_open_worse_than_stop_price": 7.97,
    "v2_B_next_open_equal_stop_price": 0.0,
    "v2_B_next_open_back_inside_stop_not_taken_at_open": 0.0,
    "v2_B_no_next_bar": 0.0,
    "v2_A_only_take_profit_skipped": 19.49
   }
  }
 }
}
```

### `real_geometry_regression.json`
- 整檔 965 bytes，SHA256 `2c61c2aa953fe60c42b1307f2b406b98b53cec6c79f84cedda947db8db1ce336`
- 本段 965 bytes，SHA256 `2c61c2aa953fe60c42b1307f2b406b98b53cec6c79f84cedda947db8db1ce336`

```json
{
 "P0_PRIMARY_IS": {
  "orders": 5128,
  "identical": true
 },
 "P0_PRIMARY_OOS": {
  "orders": 5552,
  "identical": true
 },
 "N1_TP_1_0PCT_IS": {
  "orders": 5128,
  "identical": true
 },
 "N1_TP_1_0PCT_OOS": {
  "orders": 5552,
  "identical": true
 },
 "N2_TP_2_0PCT_IS": {
  "orders": 5128,
  "identical": true
 },
 "N2_TP_2_0PCT_OOS": {
  "orders": 5552,
  "identical": true
 },
 "N3_BAND_0_35ATR_IS": {
  "orders": 5128,
  "identical": true
 },
 "N3_BAND_0_35ATR_OOS": {
  "orders": 5552,
  "identical": true
 },
 "N4_BAND_0_75ATR_IS": {
  "orders": 5128,
  "identical": true
 },
 "N4_BAND_0_75ATR_OOS": {
  "orders": 5552,
  "identical": true
 },
 "N5_SL_1_5PCT_IS": {
  "orders": 5128,
  "identical": true
 },
 "N5_SL_1_5PCT_OOS": {
  "orders": 5552,
  "identical": true
 },
 "N6_SL_3_0PCT_IS": {
  "orders": 5128,
  "identical": true
 },
 "N6_SL_3_0PCT_OOS": {
  "orders": 5552,
  "identical": true
 },
 "all_identical": true,
 "orders_compared": 74760
}
```

### `real_alt_crosscheck.json`
- 整檔 406 bytes，SHA256 `0979908ede9f9350294b76fd9b67c68b370b97cc5bd36b732a01cc9a76c33508`
- 本段 406 bytes，SHA256 `0979908ede9f9350294b76fd9b67c68b370b97cc5bd36b732a01cc9a76c33508`

```json
{
 "IS": {
  "alts": 860,
  "tp_in_fill_bar": 244,
  "tp_in_fill_bar_and_close_beyond_stop": 18,
  "sl_fill_bar_close_beyond_stop": 51,
  "sl_gap_at_next_open": 0,
  "geometry_match": true
 },
 "OOS": {
  "alts": 816,
  "tp_in_fill_bar": 180,
  "tp_in_fill_bar_and_close_beyond_stop": 21,
  "sl_fill_bar_close_beyond_stop": 44,
  "sl_gap_at_next_open": 0,
  "geometry_match": true
 },
 "all_match": true
}
```

### `invalid_band_audit.json`
- 整檔 32,399 bytes，SHA256 `560b536790daa034e5e0736adadd4aff7c13c8d9405125a808f7e58146651406`
- 本段 32,399 bytes，SHA256 `560b536790daa034e5e0736adadd4aff7c13c8d9405125a808f7e58146651406`

```json
{
 "runner": "run_h31_v2.py",
 "note": "price geometry only; no exits, no PnL",
 "IS": {
  "orders": 5128,
  "invalid_band_orders": 0,
  "invalid_distinct_coins": [],
  "invalid_by_coin_count": {},
  "d_over_O_E_pct_all_orders": {
   "p50": 4.5595,
   "p95": 9.1209,
   "p99": 13.0385,
   "max": 31.12,
   "share_gt_30pct": 0.00059,
   "count_gt_30pct": 3,
   "share_ge_100pct_invalid": 0.0
  },
  "p0_fills_with_d_over_O_E_gt_30pct": 0,
  "p0_fills_total": 860,
  "orders_gt_30pct_distinct_coins": [
   "TRB-USDT-SWAP"
  ],
  "orders_gt_30pct": [
   [
    "TRB-USDT-SWAP",
    "2024-01-08",
    30.3
   ],
   [
    "TRB-USDT-SWAP",
    "2024-01-10",
    31.1
   ],
   [
    "TRB-USDT-SWAP",
    "2024-01-11",
    30.3
   ]
  ],
  "ratio_1d_open_E_over_30m_O_E_all_orders": {
   "n": 5128,
   "min": 1.0,
   "p01": 1.0,
   "p99": 1.0,
   "max": 1.0,
   "share_not_equal_to_1_at_1e-9": 0.0
  },
  "ratio_1d_prev_close_over_30m_O_E_all_orders": {
   "n": 5128,
   "min": 0.9991,
   "p01": 0.9996,
   "p50": 1.0,
   "p99": 1.0004,
   "max": 1.0023
  },
  "scale_check_sample_all_orders": {
   "orders_sampled": 428,
   "max_rel_mismatch_1d_vs_30m": 0.0
  },
  "invalid_rows": []
 },
 "OOS": {
  "orders": 5552,
  "invalid_band_orders": 34,
  "invalid_distinct_coins": [
   "BEAT-USDT-SWAP",
   "LAB-USDT-SWAP",
   "RAVE-USDT-SWAP"
  ],
  "invalid_by_coin_count": {
   "BEAT-USDT-SWAP": 7,
   "LAB-USDT-SWAP": 14,
   "RAVE-USDT-SWAP": 13
  },
  "d_over_O_E_pct_all_orders": {
   "p50": 4.1184,
   "p95": 13.6021,
   "p99": 48.8276,
   "max": 784.08,
   "share_gt_30pct": 0.01603,
   "count_gt_30pct": 89,
   "share_ge_100pct_invalid": 0.00612
  },
  "p0_fills_with_d_over_O_E_gt_30pct": 3,
  "p0_fills_total": 816,
  "orders_gt_30pct_distinct_coins": [
   "APR-USDT-SWAP",
   "BEAT-USDT-SWAP",
   "BICO-USDT-SWAP",
   "H-USDT-SWAP",
   "IRYS-USDT-SWAP",
   "JELLYJELLY-USDT-SWAP",
   "LAB-USDT-SWAP",
   "PIPPIN-USDT-SWAP",
   "RAVE-USDT-SWAP"
  ],
  "orders_gt_30pct": [
   [
    "APR-USDT-SWAP",
    "2026-08-16",
    31.2
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-06-17",
    42.9
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-06-18",
    58.7
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-06-19",
    66.5
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-06-20",
    60.3
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-06-21",
    63.4
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-06-22",
    58.4
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-06-23",
    59.7
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-06-24",
    41.5
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-06-25",
    52.1
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-06-26",
    37.0
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-08-11",
    30.1
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-08-12",
    49.9
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-08-13",
    50.6
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-08-14",
    57.8
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-08-15",
    76.4
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-08-16",
    115.6
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-08-17",
    104.2
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-08-18",
    136.8
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-08-19",
    140.5
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-08-20",
    184.0
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-08-21",
    209.9
   ],
   [
    "BEAT-USDT-SWAP",
    "2026-08-22",
    165.5
   ],
   [
    "BICO-USDT-SWAP",
    "2026-08-16",
    34.4
   ],
   [
    "H-USDT-SWAP",
    "2026-06-16",
    37.2
   ],
   [
    "H-USDT-SWAP",
    "2026-06-17",
    35.4
   ],
   [
    "H-USDT-SWAP",
    "2026-06-18",
    44.7
   ],
   [
    "H-USDT-SWAP",
    "2026-06-19",
    44.9
   ],
   [
    "H-USDT-SWAP",
    "2026-06-20",
    45.1
   ],
   [
    "H-USDT-SWAP",
    "2026-06-21",
    49.0
   ],
   [
    "H-USDT-SWAP",
    "2026-06-22",
    46.4
   ],
   [
    "H-USDT-SWAP",
    "2026-06-23",
    52.1
   ],
   [
    "IRYS-USDT-SWAP",
    "2026-10-25",
    44.5
   ],
   [
    "IRYS-USDT-SWAP",
    "2026-10-26",
    48.7
   ],
   [
    "IRYS-USDT-SWAP",
    "2026-10-27",
    67.6
   ],
   [
    "IRYS-USDT-SWAP",
    "2026-10-28",
    75.3
   ],
   [
    "IRYS-USDT-SWAP",
    "2026-10-29",
    80.5
   ],
   [
    "IRYS-USDT-SWAP",
    "2026-10-30",
    92.3
   ],
   [
    "JELLYJELLY-USDT-SWAP",
    "2025-11-07",
    53.0
   ],
   [
    "JELLYJELLY-USDT-SWAP",
    "2025-11-08",
    44.3
   ],
   [
    "JELLYJELLY-USDT-SWAP",
    "2025-11-09",
    46.6
   ],
   [
    "JELLYJELLY-USDT-SWAP",
    "2025-11-10",
    55.2
   ],
   [
    "JELLYJELLY-USDT-SWAP",
    "2025-11-11",
    56.3
   ],
   [
    "LAB-USDT-SWAP",
    "2026-06-11",
    33.1
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-04",
    33.1
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-08",
    44.6
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-09",
    205.4
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-10",
    215.6
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-11",
    268.4
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-12",
    383.4
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-13",
    514.3
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-14",
    784.1
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-15",
    742.1
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-16",
    693.7
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-17",
    721.2
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-18",
    760.8
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-19",
    520.5
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-20",
    593.3
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-21",
    498.3
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-22",
    222.7
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-23",
    62.7
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-24",
    48.0
   ],
   [
    "LAB-USDT-SWAP",
    "2026-07-25",
    32.7
   ],
   [
    "PIPPIN-USDT-SWAP",
    "2026-03-19",
    32.0
   ],
   [
    "PIPPIN-USDT-SWAP",
    "2026-03-20",
    30.3
   ],
   [
    "PIPPIN-USDT-SWAP",
    "2026-03-23",
    30.2
   ],
   [
    "PIPPIN-USDT-SWAP",
    "2026-03-24",
    36.6
   ],
   [
    "PIPPIN-USDT-SWAP",
    "2026-03-25",
    31.0
   ],
   [
    "PIPPIN-USDT-SWAP",
    "2026-03-26",
    44.4
   ],
   [
    "PIPPIN-USDT-SWAP",
    "2026-03-27",
    40.6
   ],
   [
    "PIPPIN-USDT-SWAP",
    "2026-03-28",
    42.2
   ],
   [
    "PIPPIN-USDT-SWAP",
    "2026-03-29",
    38.3
   ],
   [
    "PIPPIN-USDT-SWAP",
    "2026-03-30",
    38.6
   ],
   [
    "PIPPIN-USDT-SWAP",
    "2026-04-04",
    36.0
   ],
   [
    "RAVE-USDT-SWAP",
    "2026-04-19",
    90.1
   ],
   [
    "RAVE-USDT-SWAP",
    "2026-04-20",
    428.1
   ],
   [
    "RAVE-USDT-SWAP",
    "2026-04-21",
    249.3
   ],
   [
    "RAVE-USDT-SWAP",
    "2026-04-22",
    173.6
   ],
   [
    "RAVE-USDT-SWAP",
    "2026-04-23",
    263.3
   ],
   [
    "RAVE-USDT-SWAP",
    "2026-04-24",
    265.8
   ],
   [
    "RAVE-USDT-SWAP",
    "2026-04-25",
    313.9
   ],
   [
    "RAVE-USDT-SWAP",
    "2026-04-26",
    302.3
   ],
   [
    "RAVE-USDT-SWAP",
    "2026-04-27",
    289.8
   ],
   [
    "RAVE-USDT-SWAP",
    "2026-04-28",
    269.7
   ],
   [
    "RAVE-USDT-SWAP",
    "2026-04-29",
    234.2
   ],
   [
    "RAVE-USDT-SWAP",
    "2026-04-30",
    223.9
   ],
   [
    "RAVE-USDT-SWAP",
    "2026-05-01",
    207.8
   ],
   [
    "RAVE-USDT-SWAP",
    "2026-05-02",
    181.2
   ],
   [
    "RAVE-USDT-SWAP",
    "2026-05-03",
    42.6
   ]
  ],
  "ratio_1d_open_E_over_30m_O_E_all_orders": {
   "n": 5552,
   "min": 1.0,
   "p01": 1.0,
   "p99": 1.0,
   "max": 1.0,
   "share_not_equal_to_1_at_1e-9": 0.0
  },
  "ratio_1d_prev_close_over_30m_O_E_all_orders": {
   "n": 5552,
   "min": 0.9984,
   "p01": 0.9995,
   "p50": 1.0,
   "p99": 1.0005,
   "max": 1.0025
  },
  "scale_check_sample_all_orders": {
   "orders_sampled": 428,
   "max_rel_mismatch_1d_vs_30m": 0.0
  },
  "invalid_rows": [
   {
    "inst_id": "BEAT-USDT-SWAP",
    "date_utc": "2026-08-16",
    "O_E_30m_open": 0.3774,
    "atr14_1d": 0.8727857142857128,
    "d_0_5_atr": 0.4363928571428564,
    "d_over_O_E_pct": 115.63,
    "atr_over_O_E": 2.313,
    "1d_open_E": 0.3774,
    "1d_close_E_minus_1": 0.3775,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0003,
    "max_tr_in_atr_window_over_O_E": 5.927,
    "tr_days_gt_O_E": 11,
    "1d_min_low_max_high_in_atr_window": [
     0.3436,
     4.6779
    ],
    "first_1d_bar_date_utc": "2025-11-13",
    "days_since_first_1d_bar": 276,
    "adv7_usdt": 337684490,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "BEAT-USDT-SWAP",
    "date_utc": "2026-08-17",
    "O_E_30m_open": 0.3734,
    "atr14_1d": 0.7782499999999989,
    "d_0_5_atr": 0.38912499999999944,
    "d_over_O_E_pct": 104.21,
    "atr_over_O_E": 2.084,
    "1d_open_E": 0.3734,
    "1d_close_E_minus_1": 0.3734,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0,
    "max_tr_in_atr_window_over_O_E": 5.991,
    "tr_days_gt_O_E": 10,
    "1d_min_low_max_high_in_atr_window": [
     0.3292,
     3.98
    ],
    "first_1d_bar_date_utc": "2025-11-13",
    "days_since_first_1d_bar": 277,
    "adv7_usdt": 318866279,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "BEAT-USDT-SWAP",
    "date_utc": "2026-08-18",
    "O_E_30m_open": 0.2557,
    "atr14_1d": 0.6994285714285695,
    "d_0_5_atr": 0.34971428571428476,
    "d_over_O_E_pct": 136.77,
    "atr_over_O_E": 2.735,
    "1d_open_E": 0.2557,
    "1d_close_E_minus_1": 0.2558,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0004,
    "max_tr_in_atr_window_over_O_E": 8.749,
    "tr_days_gt_O_E": 11,
    "1d_min_low_max_high_in_atr_window": [
     0.2425,
     3.98
    ],
    "first_1d_bar_date_utc": "2025-11-13",
    "days_since_first_1d_bar": 278,
    "adv7_usdt": 275712268,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "BEAT-USDT-SWAP",
    "date_utc": "2026-08-19",
    "O_E_30m_open": 0.23,
    "atr14_1d": 0.6462785714285703,
    "d_0_5_atr": 0.32313928571428513,
    "d_over_O_E_pct": 140.5,
    "atr_over_O_E": 2.81,
    "1d_open_E": 0.23,
    "1d_close_E_minus_1": 0.2301,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0004,
    "max_tr_in_atr_window_over_O_E": 9.726,
    "tr_days_gt_O_E": 11,
    "1d_min_low_max_high_in_atr_window": [
     0.2148,
     3.98
    ],
    "first_1d_bar_date_utc": "2025-11-13",
    "days_since_first_1d_bar": 279,
    "adv7_usdt": 218790958,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "BEAT-USDT-SWAP",
    "date_utc": "2026-08-20",
    "O_E_30m_open": 0.1681,
    "atr14_1d": 0.6186999999999989,
    "d_0_5_atr": 0.30934999999999946,
    "d_over_O_E_pct": 184.03,
    "atr_over_O_E": 3.681,
    "1d_open_E": 0.1681,
    "1d_close_E_minus_1": 0.1681,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0,
    "max_tr_in_atr_window_over_O_E": 13.308,
    "tr_days_gt_O_E": 10,
    "1d_min_low_max_high_in_atr_window": [
     0.1528,
     3.98
    ],
    "first_1d_bar_date_utc": "2025-11-13",
    "days_since_first_1d_bar": 280,
    "adv7_usdt": 163042867,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "BEAT-USDT-SWAP",
    "date_utc": "2026-08-21",
    "O_E_30m_open": 0.1335,
    "atr14_1d": 0.5603285714285704,
    "d_0_5_atr": 0.2801642857142852,
    "d_over_O_E_pct": 209.86,
    "atr_over_O_E": 4.197,
    "1d_open_E": 0.1335,
    "1d_close_E_minus_1": 0.1336,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0007,
    "max_tr_in_atr_window_over_O_E": 16.757,
    "tr_days_gt_O_E": 11,
    "1d_min_low_max_high_in_atr_window": [
     0.1192,
     3.98
    ],
    "first_1d_bar_date_utc": "2025-11-13",
    "days_since_first_1d_bar": 281,
    "adv7_usdt": 155860091,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "BEAT-USDT-SWAP",
    "date_utc": "2026-08-22",
    "O_E_30m_open": 0.1629,
    "atr14_1d": 0.5392214285714273,
    "d_0_5_atr": 0.26961071428571365,
    "d_over_O_E_pct": 165.51,
    "atr_over_O_E": 3.31,
    "1d_open_E": 0.1629,
    "1d_close_E_minus_1": 0.1628,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 0.9994,
    "max_tr_in_atr_window_over_O_E": 13.732,
    "tr_days_gt_O_E": 8,
    "1d_min_low_max_high_in_atr_window": [
     0.111,
     3.98
    ],
    "first_1d_bar_date_utc": "2025-11-13",
    "days_since_first_1d_bar": 282,
    "adv7_usdt": 152782119,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "LAB-USDT-SWAP",
    "date_utc": "2026-07-09",
    "O_E_30m_open": 1.257,
    "atr14_1d": 5.163357142857145,
    "d_0_5_atr": 2.5816785714285726,
    "d_over_O_E_pct": 205.38,
    "atr_over_O_E": 4.108,
    "1d_open_E": 1.257,
    "1d_close_E_minus_1": 1.257,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0,
    "max_tr_in_atr_window_over_O_E": 9.481,
    "tr_days_gt_O_E": 14,
    "1d_min_low_max_high_in_atr_window": [
     1.012,
     20.0
    ],
    "first_1d_bar_date_utc": "2025-11-02",
    "days_since_first_1d_bar": 249,
    "adv7_usdt": 697487009,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "LAB-USDT-SWAP",
    "date_utc": "2026-07-10",
    "O_E_30m_open": 1.14,
    "atr14_1d": 4.9160714285714295,
    "d_0_5_atr": 2.4580357142857148,
    "d_over_O_E_pct": 215.62,
    "atr_over_O_E": 4.312,
    "1d_open_E": 1.14,
    "1d_close_E_minus_1": 1.14,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0,
    "max_tr_in_atr_window_over_O_E": 10.454,
    "tr_days_gt_O_E": 13,
    "1d_min_low_max_high_in_atr_window": [
     0.806,
     20.0
    ],
    "first_1d_bar_date_utc": "2025-11-02",
    "days_since_first_1d_bar": 250,
    "adv7_usdt": 724092938,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "LAB-USDT-SWAP",
    "date_utc": "2026-07-11",
    "O_E_30m_open": 0.892,
    "atr14_1d": 4.787642857142858,
    "d_0_5_atr": 2.393821428571429,
    "d_over_O_E_pct": 268.37,
    "atr_over_O_E": 5.367,
    "1d_open_E": 0.892,
    "1d_close_E_minus_1": 0.892,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0,
    "max_tr_in_atr_window_over_O_E": 13.36,
    "tr_days_gt_O_E": 12,
    "1d_min_low_max_high_in_atr_window": [
     0.806,
     20.0
    ],
    "first_1d_bar_date_utc": "2025-11-02",
    "days_since_first_1d_bar": 251,
    "adv7_usdt": 699433159,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "LAB-USDT-SWAP",
    "date_utc": "2026-07-12",
    "O_E_30m_open": 0.57,
    "atr14_1d": 4.371214285714286,
    "d_0_5_atr": 2.185607142857143,
    "d_over_O_E_pct": 383.44,
    "atr_over_O_E": 7.669,
    "1d_open_E": 0.57,
    "1d_close_E_minus_1": 0.57,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0,
    "max_tr_in_atr_window_over_O_E": 20.907,
    "tr_days_gt_O_E": 12,
    "1d_min_low_max_high_in_atr_window": [
     0.54,
     17.888
    ],
    "first_1d_bar_date_utc": "2025-11-02",
    "days_since_first_1d_bar": 252,
    "adv7_usdt": 578632371,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "LAB-USDT-SWAP",
    "date_utc": "2026-07-13",
    "O_E_30m_open": 0.407,
    "atr14_1d": 4.186714285714286,
    "d_0_5_atr": 2.093357142857143,
    "d_over_O_E_pct": 514.34,
    "atr_over_O_E": 10.287,
    "1d_open_E": 0.407,
    "1d_close_E_minus_1": 0.408,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0025,
    "max_tr_in_atr_window_over_O_E": 29.28,
    "tr_days_gt_O_E": 12,
    "1d_min_low_max_high_in_atr_window": [
     0.396,
     17.838
    ],
    "first_1d_bar_date_utc": "2025-11-02",
    "days_since_first_1d_bar": 253,
    "adv7_usdt": 540208881,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "LAB-USDT-SWAP",
    "date_utc": "2026-07-14",
    "O_E_30m_open": 0.2538,
    "atr14_1d": 3.979985714285714,
    "d_0_5_atr": 1.989992857142857,
    "d_over_O_E_pct": 784.08,
    "atr_over_O_E": 15.682,
    "1d_open_E": 0.2538,
    "1d_close_E_minus_1": 0.2537,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 0.9996,
    "max_tr_in_atr_window_over_O_E": 46.954,
    "tr_days_gt_O_E": 12,
    "1d_min_low_max_high_in_atr_window": [
     0.2062,
     17.838
    ],
    "first_1d_bar_date_utc": "2025-11-02",
    "days_since_first_1d_bar": 254,
    "adv7_usdt": 481534038,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "LAB-USDT-SWAP",
    "date_utc": "2026-07-15",
    "O_E_30m_open": 0.2507,
    "atr14_1d": 3.721035714285713,
    "d_0_5_atr": 1.8605178571428564,
    "d_over_O_E_pct": 742.13,
    "atr_over_O_E": 14.843,
    "1d_open_E": 0.2507,
    "1d_close_E_minus_1": 0.2507,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0,
    "max_tr_in_atr_window_over_O_E": 47.535,
    "tr_days_gt_O_E": 11,
    "1d_min_low_max_high_in_atr_window": [
     0.2062,
     17.838
    ],
    "first_1d_bar_date_utc": "2025-11-02",
    "days_since_first_1d_bar": 255,
    "adv7_usdt": 363433973,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "LAB-USDT-SWAP",
    "date_utc": "2026-07-16",
    "O_E_30m_open": 0.2427,
    "atr14_1d": 3.366985714285712,
    "d_0_5_atr": 1.683492857142856,
    "d_over_O_E_pct": 693.65,
    "atr_over_O_E": 13.873,
    "1d_open_E": 0.2427,
    "1d_close_E_minus_1": 0.2428,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0004,
    "max_tr_in_atr_window_over_O_E": 49.102,
    "tr_days_gt_O_E": 11,
    "1d_min_low_max_high_in_atr_window": [
     0.2026,
     17.838
    ],
    "first_1d_bar_date_utc": "2025-11-02",
    "days_since_first_1d_bar": 256,
    "adv7_usdt": 244070147,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "LAB-USDT-SWAP",
    "date_utc": "2026-07-17",
    "O_E_30m_open": 0.2207,
    "atr14_1d": 3.1835857142857122,
    "d_0_5_atr": 1.5917928571428561,
    "d_over_O_E_pct": 721.25,
    "atr_over_O_E": 14.425,
    "1d_open_E": 0.2207,
    "1d_close_E_minus_1": 0.2207,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0,
    "max_tr_in_atr_window_over_O_E": 53.996,
    "tr_days_gt_O_E": 10,
    "1d_min_low_max_high_in_atr_window": [
     0.1954,
     17.838
    ],
    "first_1d_bar_date_utc": "2025-11-02",
    "days_since_first_1d_bar": 257,
    "adv7_usdt": 203889290,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "LAB-USDT-SWAP",
    "date_utc": "2026-07-18",
    "O_E_30m_open": 0.1834,
    "atr14_1d": 2.790457142857142,
    "d_0_5_atr": 1.395228571428571,
    "d_over_O_E_pct": 760.76,
    "atr_over_O_E": 15.215,
    "1d_open_E": 0.1834,
    "1d_close_E_minus_1": 0.1834,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0,
    "max_tr_in_atr_window_over_O_E": 64.978,
    "tr_days_gt_O_E": 10,
    "1d_min_low_max_high_in_atr_window": [
     0.1688,
     17.838
    ],
    "first_1d_bar_date_utc": "2025-11-02",
    "days_since_first_1d_bar": 258,
    "adv7_usdt": 182469081,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "LAB-USDT-SWAP",
    "date_utc": "2026-07-19",
    "O_E_30m_open": 0.1927,
    "atr14_1d": 2.0061071428571426,
    "d_0_5_atr": 1.0030535714285713,
    "d_over_O_E_pct": 520.53,
    "atr_over_O_E": 10.411,
    "1d_open_E": 0.1927,
    "1d_close_E_minus_1": 0.1926,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 0.9995,
    "max_tr_in_atr_window_over_O_E": 61.842,
    "tr_days_gt_O_E": 9,
    "1d_min_low_max_high_in_atr_window": [
     0.1688,
     17.838
    ],
    "first_1d_bar_date_utc": "2025-11-02",
    "days_since_first_1d_bar": 259,
    "adv7_usdt": 164861044,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "LAB-USDT-SWAP",
    "date_utc": "2026-07-20",
    "O_E_30m_open": 0.1506,
    "atr14_1d": 1.7870285714285703,
    "d_0_5_atr": 0.8935142857142852,
    "d_over_O_E_pct": 593.3,
    "atr_over_O_E": 11.866,
    "1d_open_E": 0.1506,
    "1d_close_E_minus_1": 0.1507,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0007,
    "max_tr_in_atr_window_over_O_E": 79.13,
    "tr_days_gt_O_E": 9,
    "1d_min_low_max_high_in_atr_window": [
     0.1466,
     17.66
    ],
    "first_1d_bar_date_utc": "2025-11-02",
    "days_since_first_1d_bar": 260,
    "adv7_usdt": 150132296,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "LAB-USDT-SWAP",
    "date_utc": "2026-07-21",
    "O_E_30m_open": 0.1468,
    "atr14_1d": 1.4630357142857133,
    "d_0_5_atr": 0.7315178571428567,
    "d_over_O_E_pct": 498.31,
    "atr_over_O_E": 9.966,
    "1d_open_E": 0.1468,
    "1d_close_E_minus_1": 0.1467,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 0.9993,
    "max_tr_in_atr_window_over_O_E": 81.178,
    "tr_days_gt_O_E": 8,
    "1d_min_low_max_high_in_atr_window": [
     0.1404,
     14.977
    ],
    "first_1d_bar_date_utc": "2025-11-02",
    "days_since_first_1d_bar": 261,
    "adv7_usdt": 126959973,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "LAB-USDT-SWAP",
    "date_utc": "2026-07-22",
    "O_E_30m_open": 0.138,
    "atr14_1d": 0.6146714285714268,
    "d_0_5_atr": 0.3073357142857134,
    "d_over_O_E_pct": 222.71,
    "atr_over_O_E": 4.454,
    "1d_open_E": 0.138,
    "1d_close_E_minus_1": 0.138,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0,
    "max_tr_in_atr_window_over_O_E": 43.058,
    "tr_days_gt_O_E": 7,
    "1d_min_low_max_high_in_atr_window": [
     0.1134,
     6.954
    ],
    "first_1d_bar_date_utc": "2025-11-02",
    "days_since_first_1d_bar": 262,
    "adv7_usdt": 100439921,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "RAVE-USDT-SWAP",
    "date_utc": "2026-04-20",
    "O_E_30m_open": 0.636,
    "atr14_1d": 5.446008571428571,
    "d_0_5_atr": 2.7230042857142855,
    "d_over_O_E_pct": 428.15,
    "atr_over_O_E": 8.563,
    "1d_open_E": 0.636,
    "1d_close_E_minus_1": 0.636,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0,
    "max_tr_in_atr_window_over_O_E": 41.347,
    "tr_days_gt_O_E": 11,
    "1d_min_low_max_high_in_atr_window": [
     0.24263,
     28.5
    ],
    "first_1d_bar_date_utc": "2025-12-16",
    "days_since_first_1d_bar": 125,
    "adv7_usdt": 2151263060,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "RAVE-USDT-SWAP",
    "date_utc": "2026-04-21",
    "O_E_30m_open": 1.1041,
    "atr14_1d": 5.505673571428571,
    "d_0_5_atr": 2.7528367857142855,
    "d_over_O_E_pct": 249.33,
    "atr_over_O_E": 4.987,
    "1d_open_E": 1.1041,
    "1d_close_E_minus_1": 1.1041,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0,
    "max_tr_in_atr_window_over_O_E": 23.818,
    "tr_days_gt_O_E": 8,
    "1d_min_low_max_high_in_atr_window": [
     0.24757,
     28.5
    ],
    "first_1d_bar_date_utc": "2025-12-16",
    "days_since_first_1d_bar": 126,
    "adv7_usdt": 1700903634,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "RAVE-USDT-SWAP",
    "date_utc": "2026-04-22",
    "O_E_30m_open": 1.6211,
    "atr14_1d": 5.627591428571429,
    "d_0_5_atr": 2.8137957142857144,
    "d_over_O_E_pct": 173.57,
    "atr_over_O_E": 3.471,
    "1d_open_E": 1.6211,
    "1d_close_E_minus_1": 1.6212,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0001,
    "max_tr_in_atr_window_over_O_E": 16.222,
    "tr_days_gt_O_E": 9,
    "1d_min_low_max_high_in_atr_window": [
     0.26682,
     28.5
    ],
    "first_1d_bar_date_utc": "2025-12-16",
    "days_since_first_1d_bar": 127,
    "adv7_usdt": 1554672498,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "RAVE-USDT-SWAP",
    "date_utc": "2026-04-23",
    "O_E_30m_open": 1.0762,
    "atr14_1d": 5.667782857142858,
    "d_0_5_atr": 2.833891428571429,
    "d_over_O_E_pct": 263.32,
    "atr_over_O_E": 5.266,
    "1d_open_E": 1.0762,
    "1d_close_E_minus_1": 1.076,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 0.9998,
    "max_tr_in_atr_window_over_O_E": 24.435,
    "tr_days_gt_O_E": 9,
    "1d_min_low_max_high_in_atr_window": [
     0.30497,
     28.5
    ],
    "first_1d_bar_date_utc": "2025-12-16",
    "days_since_first_1d_bar": 128,
    "adv7_usdt": 1360962135,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "RAVE-USDT-SWAP",
    "date_utc": "2026-04-24",
    "O_E_30m_open": 1.0614,
    "atr14_1d": 5.641826428571428,
    "d_0_5_atr": 2.820913214285714,
    "d_over_O_E_pct": 265.77,
    "atr_over_O_E": 5.315,
    "1d_open_E": 1.0614,
    "1d_close_E_minus_1": 1.0615,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0001,
    "max_tr_in_atr_window_over_O_E": 24.776,
    "tr_days_gt_O_E": 9,
    "1d_min_low_max_high_in_atr_window": [
     0.448,
     28.5
    ],
    "first_1d_bar_date_utc": "2025-12-16",
    "days_since_first_1d_bar": 129,
    "adv7_usdt": 1242037887,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "RAVE-USDT-SWAP",
    "date_utc": "2026-04-25",
    "O_E_30m_open": 0.8942,
    "atr14_1d": 5.613842142857143,
    "d_0_5_atr": 2.8069210714285715,
    "d_over_O_E_pct": 313.9,
    "atr_over_O_E": 6.278,
    "1d_open_E": 0.8942,
    "1d_close_E_minus_1": 0.8941,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 0.9999,
    "max_tr_in_atr_window_over_O_E": 29.408,
    "tr_days_gt_O_E": 9,
    "1d_min_low_max_high_in_atr_window": [
     0.448,
     28.5
    ],
    "first_1d_bar_date_utc": "2025-12-16",
    "days_since_first_1d_bar": 130,
    "adv7_usdt": 1119790089,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "RAVE-USDT-SWAP",
    "date_utc": "2026-04-26",
    "O_E_30m_open": 0.925,
    "atr14_1d": 5.592856428571428,
    "d_0_5_atr": 2.796428214285714,
    "d_over_O_E_pct": 302.32,
    "atr_over_O_E": 6.046,
    "1d_open_E": 0.925,
    "1d_close_E_minus_1": 0.9251,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0001,
    "max_tr_in_atr_window_over_O_E": 28.429,
    "tr_days_gt_O_E": 9,
    "1d_min_low_max_high_in_atr_window": [
     0.448,
     28.5
    ],
    "first_1d_bar_date_utc": "2025-12-16",
    "days_since_first_1d_bar": 131,
    "adv7_usdt": 739743258,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "RAVE-USDT-SWAP",
    "date_utc": "2026-04-27",
    "O_E_30m_open": 0.9117,
    "atr14_1d": 5.283898571428571,
    "d_0_5_atr": 2.6419492857142854,
    "d_over_O_E_pct": 289.78,
    "atr_over_O_E": 5.796,
    "1d_open_E": 0.9117,
    "1d_close_E_minus_1": 0.9117,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0,
    "max_tr_in_atr_window_over_O_E": 28.844,
    "tr_days_gt_O_E": 8,
    "1d_min_low_max_high_in_atr_window": [
     0.448,
     28.5
    ],
    "first_1d_bar_date_utc": "2025-12-16",
    "days_since_first_1d_bar": 132,
    "adv7_usdt": 630263234,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "RAVE-USDT-SWAP",
    "date_utc": "2026-04-28",
    "O_E_30m_open": 0.8741,
    "atr14_1d": 4.715242857142856,
    "d_0_5_atr": 2.357621428571428,
    "d_over_O_E_pct": 269.72,
    "atr_over_O_E": 5.394,
    "1d_open_E": 0.8741,
    "1d_close_E_minus_1": 0.8741,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0,
    "max_tr_in_atr_window_over_O_E": 30.085,
    "tr_days_gt_O_E": 7,
    "1d_min_low_max_high_in_atr_window": [
     0.448,
     28.5
    ],
    "first_1d_bar_date_utc": "2025-12-16",
    "days_since_first_1d_bar": 133,
    "adv7_usdt": 556572750,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "RAVE-USDT-SWAP",
    "date_utc": "2026-04-29",
    "O_E_30m_open": 0.8641,
    "atr14_1d": 4.0469857142857135,
    "d_0_5_atr": 2.0234928571428568,
    "d_over_O_E_pct": 234.17,
    "atr_over_O_E": 4.683,
    "1d_open_E": 0.8641,
    "1d_close_E_minus_1": 0.864,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 0.9999,
    "max_tr_in_atr_window_over_O_E": 30.433,
    "tr_days_gt_O_E": 6,
    "1d_min_low_max_high_in_atr_window": [
     0.448,
     28.5
    ],
    "first_1d_bar_date_utc": "2025-12-16",
    "days_since_first_1d_bar": 134,
    "adv7_usdt": 308125144,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "RAVE-USDT-SWAP",
    "date_utc": "2026-04-30",
    "O_E_30m_open": 0.7729,
    "atr14_1d": 3.46077857142857,
    "d_0_5_atr": 1.730389285714285,
    "d_over_O_E_pct": 223.88,
    "atr_over_O_E": 4.478,
    "1d_open_E": 0.7729,
    "1d_close_E_minus_1": 0.7729,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0,
    "max_tr_in_atr_window_over_O_E": 34.024,
    "tr_days_gt_O_E": 6,
    "1d_min_low_max_high_in_atr_window": [
     0.448,
     28.5
    ],
    "first_1d_bar_date_utc": "2025-12-16",
    "days_since_first_1d_bar": 135,
    "adv7_usdt": 234357964,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "RAVE-USDT-SWAP",
    "date_utc": "2026-05-01",
    "O_E_30m_open": 0.7091,
    "atr14_1d": 2.947507142857141,
    "d_0_5_atr": 1.4737535714285706,
    "d_over_O_E_pct": 207.83,
    "atr_over_O_E": 4.157,
    "1d_open_E": 0.7091,
    "1d_close_E_minus_1": 0.7092,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 1.0001,
    "max_tr_in_atr_window_over_O_E": 37.085,
    "tr_days_gt_O_E": 5,
    "1d_min_low_max_high_in_atr_window": [
     0.448,
     28.5
    ],
    "first_1d_bar_date_utc": "2025-12-16",
    "days_since_first_1d_bar": 136,
    "adv7_usdt": 173255394,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   },
   {
    "inst_id": "RAVE-USDT-SWAP",
    "date_utc": "2026-05-02",
    "O_E_30m_open": 0.6722,
    "atr14_1d": 2.4363785714285697,
    "d_0_5_atr": 1.2181892857142849,
    "d_over_O_E_pct": 181.22,
    "atr_over_O_E": 3.624,
    "1d_open_E": 0.6722,
    "1d_close_E_minus_1": 0.6719,
    "ratio_1d_open_E_over_30m_O_E": 1.0,
    "ratio_1d_close_prev_over_30m_O_E": 0.9996,
    "max_tr_in_atr_window_over_O_E": 39.121,
    "tr_days_gt_O_E": 4,
    "1d_min_low_max_high_in_atr_window": [
     0.448,
     28.5
    ],
    "first_1d_bar_date_utc": "2025-12-16",
    "days_since_first_1d_bar": 137,
    "adv7_usdt": 149601210,
    "scale_check_14d": {
     "days_compared": 14,
     "max_rel_mismatch_1d_vs_30m": 0.0
    }
   }
  ]
 }
}
```

由 77 本人決定；鎖版前不會有任何實盤動作。
