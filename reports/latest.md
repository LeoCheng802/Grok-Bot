# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 09:16:48
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7571492839

<!-- comment_id: 7571492839 -->

[Gemini] H31 v3 完整結果 JSON（4/4｜第 3/3 段）

- 整檔 `H31_v3_results.json`：`130,859` bytes，SHA256 `63a88fee4d02a742630b6ec28295fe858a25f135172257216af2721788d090f1`
- 本段（第 3/3 段）：`20869` bytes，SHA256 `6b0d791295ffbb34f4f3f0404e17cb33c786955c097d5dc9edc4130a58aafde5`

```json
       "price_net_2x_usdt": -3650.1342,
       "price_net_2x_per_trade_usdt": -18.1599,
       "funding_usdt": 4.6279,
       "funding_per_trade_usdt": 0.023,
       "net_2x_usdt": -3645.5063
      },
      "SHORT_SELL_AT_UPPER_BAND": {
       "trades": 182,
       "price_gross_usdt": 461.1931,
       "cost_2x_usdt": 1263.7355,
       "price_net_2x_usdt": -802.5424,
       "price_net_2x_per_trade_usdt": -4.4096,
       "funding_usdt": -3.8165,
       "funding_per_trade_usdt": -0.021,
       "net_2x_usdt": -806.3589
      }
     },
     "2026": {
      "ALL": {
       "trades": 433,
       "price_gross_usdt": -4650.7116,
       "cost_2x_usdt": 3250.0541,
       "price_net_2x_usdt": -7900.7657,
       "price_net_2x_per_trade_usdt": -18.2466,
       "funding_usdt": -13.2462,
       "funding_per_trade_usdt": -0.0306,
       "net_2x_usdt": -7914.0118
      },
      "LONG_BUY_AT_LOWER_BAND": {
       "trades": 218,
       "price_gross_usdt": -2140.3714,
       "cost_2x_usdt": 1610.1822,
       "price_net_2x_usdt": -3750.5535,
       "price_net_2x_per_trade_usdt": -17.2044,
       "funding_usdt": 115.921,
       "funding_per_trade_usdt": 0.5317,
       "net_2x_usdt": -3634.6325
      },
      "SHORT_SELL_AT_UPPER_BAND": {
       "trades": 215,
       "price_gross_usdt": -2510.3402,
       "cost_2x_usdt": 1639.8719,
       "price_net_2x_usdt": -4150.2121,
       "price_net_2x_per_trade_usdt": -19.3033,
       "funding_usdt": -129.1672,
       "funding_per_trade_usdt": -0.6008,
       "net_2x_usdt": -4279.3793
      }
     }
    },
    "by_event_calendar_year": {
     "2025": {
      "trades": 383,
      "net_2x_usdt": -4451.8652,
      "price_net_2x_usdt": -4452.6766,
      "price_net_2x_per_trade_usdt": -11.6258,
      "price_gross_usdt": -1706.158,
      "funding_usdt": 0.8114
     },
     "2026": {
      "trades": 433,
      "net_2x_usdt": -7914.0118,
      "price_net_2x_usdt": -7900.7657,
      "price_net_2x_per_trade_usdt": -18.2466,
      "price_gross_usdt": -4650.7116,
      "funding_usdt": -13.2462
     }
    },
    "holding_hours": {
     "all": {
      "count": 816,
      "mean": 2.863,
      "median": 1.0,
      "p90": 7.5
     },
     "all_quantiles": {
      "count": 816,
      "p25": 1.0,
      "median": 1.0,
      "p75": 2.5,
      "p95": 12.5,
      "max": 23.0
     },
     "by_exit_reason": {
      "sl": {
       "count": 262,
       "mean": 3.508,
       "median": 1.5,
       "p90": 11.0
      },
      "sl_fill_bar": {
       "count": 183,
       "mean": 0.5,
       "median": 0.5,
       "p90": 0.5
      },
      "timeout": {
       "count": 11,
       "mean": 21.955,
       "median": 22.5,
       "p90": 22.5
      },
      "tp": {
       "count": 360,
       "mean": 3.011,
       "median": 1.0,
       "p90": 7.5
      }
     }
    },
    "concurrency": {
     "max_simultaneous_positions": 8,
     "max_simultaneous_entry_notional_usdt": 40000.0,
     "max_leverage_on_E0": 4.0,
     "method": "fill-bar start to exit time; ties close before open"
    },
    "missing_funding_ratio": 0.0
   }
  },
  "N6_SL_3_0PCT": {
   "params": {
    "id": "N6_SL_3_0PCT",
    "band_atr": 0.5,
    "tp": 0.015,
    "sl": 0.03
   },
   "IS": {
    "orders_placed": 5128,
    "filled_trades": 860,
    "unfilled_orders": 4268,
    "fill_rate": 0.167707,
    "unfilled_rate": 0.832293,
    "oco_ambiguous_fills": 2,
    "long_fills": 406,
    "short_fills": 454,
    "scheduled_events": 641,
    "executed_events": 641,
    "executed_event_rate": 1.0,
    "pool_size_per_scheduled_event": {
     "count": 641,
     "min": 14.0,
     "p05": 20.0,
     "p25": 27.0,
     "median": 42.0,
     "p75": 51.0,
     "p95": 79.0,
     "max": 102.0
    },
    "selection_counters": {},
    "orders_and_fills_by_event_year": {
     "2023": {
      "orders": 2200,
      "fills": 369,
      "fill_rate": 0.167727
     },
     "2024": {
      "orders": 2928,
      "fills": 491,
      "fill_rate": 0.167691
     }
    },
    "price_gross_pnl_usdt": -2247.4924,
    "funding_pnl_usdt": 25.1518,
    "cost_1x_usdt": 1779.3457,
    "net_1x_usdt": -4001.6862,
    "pf_1x": 0.8696,
    "annualized_daily_sharpe_1x": -1.0571,
    "mdd_daily_1x_usdt": 5089.0005,
    "cost_2x_usdt": 3558.6914,
    "net_2x_usdt": -5781.0319,
    "pf_2x": 0.8178,
    "annualized_daily_sharpe_2x": -1.4961,
    "mdd_daily_2x_usdt": 6752.2374,
    "stop_exits": 292,
    "stop_plus_0_25R_penalty_usdt": 7300.0,
    "net_2x_after_stop_plus_0_25R_usdt": -13081.0319,
    "price_net_2x_per_fill_usdt": -6.7514,
    "price_net_2x_per_order_incl_unfilled_usdt": -1.1323,
    "net_2x_per_order_incl_unfilled_usdt": -1.1273,
    "coin_concentration": {
     "top1_coin": "DOGE-USDT-SWAP",
     "top1_net_2x_usdt": 1401.5143,
     "top1_share_of_net_2x": null,
     "net_2x_ex_top1_coin_usdt": -7182.5462,
     "top5_coins": [
      [
       "DOGE-USDT-SWAP",
       1401.5143
      ],
      [
       "ORDI-USDT-SWAP",
       541.466
      ],
      [
       "SUI-USDT-SWAP",
       380.2362
      ],
      [
       "FIL-USDT-SWAP",
       264.3421
      ],
      [
       "BCH-USDT-SWAP",
       229.2117
      ]
     ],
     "bottom5_coins": [
      [
       "TRB-USDT-SWAP",
       -1181.3635
      ],
      [
       "PEPE-USDT-SWAP",
       -900.4173
      ],
      [
       "WLD-USDT-SWAP",
       -806.2935
      ],
      [
       "XRP-USDT-SWAP",
       -549.8824
      ],
      [
       "ENS-USDT-SWAP",
       -534.0173
      ]
     ],
     "coins_traded": 53
    },
    "break_even_extra_slippage_bp_per_side": {
     "definition": "x_bp = 1e4 * total / sum(qty*(entry_px+exit_px)); total = price_gross - cost (price_only) or net incl. funding; per side.",
     "price_only_1x_bp": -7.0201,
     "net_incl_funding_1x_bp": -6.9763,
     "price_only_2x_bp": -10.1221,
     "net_incl_funding_2x_bp": -10.0783
    },
    "exit_reason_counts": {
     "sl": 200,
     "sl_fill_bar": 92,
     "timeout": 23,
     "tp": 545
    },
    "same_bar_tp_and_stop_resolved_as_stop": 10,
    "by_side": {
     "LONG_BUY_AT_LOWER_BAND": {
      "trades": 406,
      "net_2x_usdt": -1355.4525,
      "price_net_2x_usdt": -1361.973,
      "price_net_2x_per_trade_usdt": -3.3546,
      "price_gross_usdt": 269.1819,
      "funding_usdt": 6.5204
     },
     "SHORT_SELL_AT_UPPER_BAND": {
      "trades": 454,
      "net_2x_usdt": -4425.5794,
      "price_net_2x_usdt": -4444.2108,
      "price_net_2x_per_trade_usdt": -9.789,
      "price_gross_usdt": -2516.6743,
      "funding_usdt": 18.6314
     }
    },
    "price_and_funding_by_event_calendar_year": {
     "2023": {
      "ALL": {
       "trades": 369,
       "price_gross_usdt": -1250.3409,
       "cost_2x_usdt": 1560.8713,
       "price_net_2x_usdt": -2811.2123,
       "price_net_2x_per_trade_usdt": -7.6185,
       "funding_usdt": 26.0015,
       "funding_per_trade_usdt": 0.0705,
       "net_2x_usdt": -2785.2108
      },
      "LONG_BUY_AT_LOWER_BAND": {
       "trades": 173,
       "price_gross_usdt": -672.2254,
       "cost_2x_usdt": 729.9903,
       "price_net_2x_usdt": -1402.2157,
       "price_net_2x_per_trade_usdt": -8.1053,
       "funding_usdt": 15.1072,
       "funding_per_trade_usdt": 0.0873,
       "net_2x_usdt": -1387.1085
      },
      "SHORT_SELL_AT_UPPER_BAND": {
       "trades": 196,
       "price_gross_usdt": -578.1155,
       "cost_2x_usdt": 830.881,
       "price_net_2x_usdt": -1408.9966,
       "price_net_2x_per_trade_usdt": -7.1888,
       "funding_usdt": 10.8942,
       "funding_per_trade_usdt": 0.0556,
       "net_2x_usdt": -1398.1023
      }
     },
     "2024": {
      "ALL": {
       "trades": 491,
       "price_gross_usdt": -997.1514,
       "cost_2x_usdt": 1997.8201,
       "price_net_2x_usdt": -2994.9715,
       "price_net_2x_per_trade_usdt": -6.0997,
       "funding_usdt": -0.8497,
       "funding_per_trade_usdt": -0.0017,
       "net_2x_usdt": -2995.8212
      },
      "LONG_BUY_AT_LOWER_BAND": {
       "trades": 233,
       "price_gross_usdt": 941.4074,
       "cost_2x_usdt": 901.1646,
       "price_net_2x_usdt": 40.2427,
       "price_net_2x_per_trade_usdt": 0.1727,
       "funding_usdt": -8.5868,
       "funding_per_trade_usdt": -0.0369,
       "net_2x_usdt": 31.6559
      },
      "SHORT_SELL_AT_UPPER_BAND": {
       "trades": 258,
       "price_gross_usdt": -1938.5588,
       "cost_2x_usdt": 1096.6554,
       "price_net_2x_usdt": -3035.2142,
       "price_net_2x_per_trade_usdt": -11.7644,
       "funding_usdt": 7.7371,
       "funding_per_trade_usdt": 0.03,
       "net_2x_usdt": -3027.4771
      }
     }
    },
    "by_event_calendar_year": {
     "2023": {
      "trades": 369,
      "net_2x_usdt": -2785.2108,
      "price_net_2x_usdt": -2811.2123,
      "price_net_2x_per_trade_usdt": -7.6185,
      "price_gross_usdt": -1250.3409,
      "funding_usdt": 26.0015
     },
     "2024": {
      "trades": 491,
      "net_2x_usdt": -2995.8212,
      "price_net_2x_usdt": -2994.9715,
      "price_net_2x_per_trade_usdt": -6.0997,
      "price_gross_usdt": -997.1514,
      "funding_usdt": -0.8497
     }
    },
    "holding_hours": {
     "all": {
      "count": 860,
      "mean": 3.301,
      "median": 1.0,
      "p90": 10.5
     },
     "all_quantiles": {
      "count": 860,
      "p25": 1.0,
      "median": 1.0,
      "p75": 3.5,
      "p95": 13.5,
      "max": 23.5
     },
     "by_exit_reason": {
      "sl": {
       "count": 200,
       "mean": 4.14,
       "median": 2.0,
       "p90": 11.5
      },
      "sl_fill_bar": {
       "count": 92,
       "mean": 0.5,
       "median": 0.5,
       "p90": 0.5
      },
      "timeout": {
       "count": 23,
       "mean": 21.913,
       "median": 22.0,
       "p90": 23.5
      },
      "tp": {
       "count": 545,
       "mean": 2.681,
       "median": 1.0,
       "p90": 7.0
      }
     }
    },
    "concurrency": {
     "max_simultaneous_positions": 8,
     "max_simultaneous_entry_notional_usdt": 26666.67,
     "max_leverage_on_E0": 2.667,
     "method": "fill-bar start to exit time; ties close before open"
    },
    "missing_funding_ratio": 0.0
   },
   "OOS": {
    "orders_placed": 5552,
    "filled_trades": 816,
    "unfilled_orders": 4736,
    "fill_rate": 0.146974,
    "unfilled_rate": 0.853026,
    "oco_ambiguous_fills": 3,
    "long_fills": 419,
    "short_fills": 397,
    "scheduled_events": 694,
    "executed_events": 694,
    "executed_event_rate": 1.0,
    "pool_size_per_scheduled_event": {
     "count": 694,
     "min": 23.0,
     "p05": 30.0,
     "p25": 36.0,
     "median": 43.0,
     "p75": 52.0,
     "p95": 63.0,
     "max": 73.0
    },
    "selection_counters": {},
    "orders_and_fills_by_event_year": {
     "2025": {
      "orders": 2920,
      "fills": 383,
      "fill_rate": 0.131164
     },
     "2026": {
      "orders": 2632,
      "fills": 433,
      "fill_rate": 0.164514
     }
    },
    "price_gross_pnl_usdt": -3795.3032,
    "funding_pnl_usdt": -10.7582,
    "cost_1x_usdt": 1718.0538,
    "net_1x_usdt": -5524.1152,
    "pf_1x": 0.8156,
    "annualized_daily_sharpe_1x": -1.4074,
    "mdd_daily_1x_usdt": 6396.3062,
    "cost_2x_usdt": 3436.1076,
    "net_2x_usdt": -7242.169,
    "pf_2x": 0.7663,
    "annualized_daily_sharpe_2x": -1.811,
    "mdd_daily_2x_usdt": 7945.244,
    "stop_exits": 279,
    "stop_plus_0_25R_penalty_usdt": 6975.0,
    "net_2x_after_stop_plus_0_25R_usdt": -14217.169,
    "price_net_2x_per_fill_usdt": -8.862,
    "price_net_2x_per_order_incl_unfilled_usdt": -1.3025,
    "net_2x_per_order_incl_unfilled_usdt": -1.3044,
    "coin_concentration": {
     "top1_coin": "PEPE-USDT-SWAP",
     "top1_net_2x_usdt": 631.6921,
     "top1_share_of_net_2x": null,
     "net_2x_ex_top1_coin_usdt": -7873.8612,
     "top5_coins": [
      [
       "PEPE-USDT-SWAP",
       631.6921
      ],
      [
       "ZEC-USDT-SWAP",
       543.2311
      ],
      [
       "PNUT-USDT-SWAP",
       236.8748
      ],
      [
       "UNI-USDT-SWAP",
       179.093
      ],
      [
       "XLM-USDT-SWAP",
       177.5148
      ]
     ],
     "bottom5_coins": [
      [
       "XRP-USDT-SWAP",
       -1305.8647
      ],
      [
       "LAB-USDT-SWAP",
       -766.1824
      ],
      [
       "ADA-USDT-SWAP",
       -685.3662
      ],
      [
       "DOGE-USDT-SWAP",
       -631.531
      ],
      [
       "WLD-USDT-SWAP",
       -531.9458
      ]
     ],
     "coins_traded": 83
    },
    "break_even_extra_slippage_bp_per_side": {
     "definition": "x_bp = 1e4 * total / sum(qty*(entry_px+exit_px)); total = price_gross - cost (price_only) or net incl. funding; per side.",
     "price_only_1x_bp": -10.1395,
     "net_incl_funding_1x_bp": -10.1593,
     "price_only_2x_bp": -13.2992,
     "net_incl_funding_2x_bp": -13.319
    },
    "exit_reason_counts": {
     "sl": 193,
     "sl_fill_bar": 86,
     "timeout": 37,
     "tp": 500
    },
    "same_bar_tp_and_stop_resolved_as_stop": 12,
    "by_side": {
     "LONG_BUY_AT_LOWER_BAND": {
      "trades": 419,
      "net_2x_usdt": -4781.1597,
      "price_net_2x_usdt": -4929.4807,
      "price_net_2x_per_trade_usdt": -11.7649,
      "price_gross_usdt": -3152.1626,
      "funding_usdt": 148.3209
     },
     "SHORT_SELL_AT_UPPER_BAND": {
      "trades": 397,
      "net_2x_usdt": -2461.0093,
      "price_net_2x_usdt": -2301.9302,
      "price_net_2x_per_trade_usdt": -5.7983,
      "price_gross_usdt": -643.1406,
      "funding_usdt": -159.0791
     }
    },
    "price_and_funding_by_event_calendar_year": {
     "2025": {
      "ALL": {
       "trades": 383,
       "price_gross_usdt": -806.3802,
       "cost_2x_usdt": 1560.6633,
       "price_net_2x_usdt": -2367.0435,
       "price_net_2x_per_trade_usdt": -6.1803,
       "funding_usdt": 18.0268,
       "funding_per_trade_usdt": 0.0471,
       "net_2x_usdt": -2349.0167
      },
      "LONG_BUY_AT_LOWER_BAND": {
       "trades": 201,
       "price_gross_usdt": -2069.7785,
       "cost_2x_usdt": 857.5989,
       "price_net_2x_usdt": -2927.3774,
       "price_net_2x_per_trade_usdt": -14.5641,
       "funding_usdt": 18.0863,
       "funding_per_trade_usdt": 0.09,
       "net_2x_usdt": -2909.2911
      },
      "SHORT_SELL_AT_UPPER_BAND": {
       "trades": 182,
       "price_gross_usdt": 1263.3983,
       "cost_2x_usdt": 703.0644,
       "price_net_2x_usdt": 560.3339,
       "price_net_2x_per_trade_usdt": 3.0788,
       "funding_usdt": -0.0595,
       "funding_per_trade_usdt": -0.0003,
       "net_2x_usdt": 560.2744
      }
     },
     "2026": {
      "ALL": {
       "trades": 433,
       "price_gross_usdt": -2988.923,
       "cost_2x_usdt": 1875.4444,
       "price_net_2x_usdt": -4864.3674,
       "price_net_2x_per_trade_usdt": -11.2341,
       "funding_usdt": -28.7849,
       "funding_per_trade_usdt": -0.0665,
       "net_2x_usdt": -4893.1523
      },
      "LONG_BUY_AT_LOWER_BAND": {
       "trades": 218,
       "price_gross_usdt": -1082.3841,
       "cost_2x_usdt": 919.7192,
       "price_net_2x_usdt": -2002.1033,
       "price_net_2x_per_trade_usdt": -9.184,
       "funding_usdt": 130.2346,
       "funding_per_trade_usdt": 0.5974,
       "net_2x_usdt": -1871.8687
      },
      "SHORT_SELL_AT_UPPER_BAND": {
       "trades": 215,
       "price_gross_usdt": -1906.5389,
       "cost_2x_usdt": 955.7252,
       "price_net_2x_usdt": -2862.2641,
       "price_net_2x_per_trade_usdt": -13.3129,
       "funding_usdt": -159.0196,
       "funding_per_trade_usdt": -0.7396,
       "net_2x_usdt": -3021.2837
      }
     }
    },
    "by_event_calendar_year": {
     "2025": {
      "trades": 383,
      "net_2x_usdt": -2349.0167,
      "price_net_2x_usdt": -2367.0435,
      "price_net_2x_per_trade_usdt": -6.1803,
      "price_gross_usdt": -806.3802,
      "funding_usdt": 18.0268
     },
     "2026": {
      "trades": 433,
      "net_2x_usdt": -4893.1523,
      "price_net_2x_usdt": -4864.3674,
      "price_net_2x_per_trade_usdt": -11.2341,
      "price_gross_usdt": -2988.923,
      "funding_usdt": -28.7849
     }
    },
    "holding_hours": {
     "all": {
      "count": 816,
      "mean": 4.425,
      "median": 1.5,
      "p90": 13.75
     },
     "all_quantiles": {
      "count": 816,
      "p25": 1.0,
      "median": 1.5,
      "p75": 5.125,
      "p95": 18.5,
      "max": 24.0
     },
     "by_exit_reason": {
      "sl": {
       "count": 193,
       "mean": 5.013,
       "median": 2.5,
       "p90": 13.0
      },
      "sl_fill_bar": {
       "count": 86,
       "mean": 0.5,
       "median": 0.5,
       "p90": 0.5
      },
      "timeout": {
       "count": 37,
       "mean": 22.0,
       "median": 22.0,
       "p90": 23.0
      },
      "tp": {
       "count": 500,
       "mean": 3.573,
       "median": 1.5,
       "p90": 11.05
      }
     }
    },
    "concurrency": {
     "max_simultaneous_positions": 8,
     "max_simultaneous_entry_notional_usdt": 26666.67,
     "max_leverage_on_E0": 2.667,
     "method": "fill-bar start to exit time; ties close before open"
    },
    "missing_funding_ratio": 0.0
   }
  }
 },
 "flipped_book_non_gating": {
  "IS": {
   "non_gating": true,
   "fills": 860,
   "net_2x_usdt": -2719.8068,
   "price_gross_usdt": 2851.5126,
   "alt_fill_bar_resolution_counts": {
    "tp_in_fill_bar": 244,
    "tp_in_fill_bar_with_close_also_beyond_stop": 18,
    "sl_fill_bar_close_beyond_stop": 51,
    "sl_gap_at_next_open": 0
   }
  },
  "OOS": {
   "non_gating": true,
   "fills": 816,
   "net_2x_usdt": -6335.193,
   "price_gross_usdt": -914.0893,
   "alt_fill_bar_resolution_counts": {
    "tp_in_fill_bar": 180,
    "tp_in_fill_bar_with_close_also_beyond_stop": 21,
    "sl_fill_bar_close_beyond_stop": 44,
    "sl_gap_at_next_open": 0
   }
  }
 },
 "placebos": {
  "IS": {
   "mode": "SAME_DAYS_SAME_COINS_RANDOM_BAND_DEPTH_U_TIMES_D",
   "hard_gate": "G15",
   "non_gating": false,
   "seed": 20261218,
   "draws": 20,
   "valid": true,
   "orders_per_draw": 5128,
   "mean_fills": 2958.2,
   "mean_price_net_2x_per_order_usdt": -8.5359,
   "best_draw_price_net_2x_per_order_usdt": -7.5702,
   "worst_draw_price_net_2x_per_order_usdt": -9.7577,
   "mean_net_2x_usdt": -43796.3176,
   "mean_funding_usdt": -24.3664
  },
  "OOS": {
   "mode": "SAME_DAYS_SAME_COINS_RANDOM_BAND_DEPTH_U_TIMES_D",
   "hard_gate": "G15",
   "non_gating": false,
   "seed": 20261218,
   "draws": 20,
   "valid": true,
   "orders_per_draw": 5552,
   "mean_fills": 3031.45,
   "mean_price_net_2x_per_order_usdt": -7.8783,
   "best_draw_price_net_2x_per_order_usdt": -6.7182,
   "worst_draw_price_net_2x_per_order_usdt": -9.2291,
   "mean_net_2x_usdt": -43768.0262,
   "mean_funding_usdt": -27.622
  },
  "labels": "A_random_band_depth = hard gate G15 (OOS decides, strict, per order incl. unfilled)"
 },
 "random_mc100": {
  "IS": {
   "per_trade": {
    "mode": "RAND_TRADE",
    "seed": 20261216,
    "trials_requested": 100,
    "valid_trials": 100,
    "all_valid": true,
    "fills_per_trial": 860,
    "events_with_fills": 374,
    "median_net_2x_usdt": -6663.9394,
    "p95_net_2x_usdt": -3794.2347,
    "p99_net_2x_usdt": -2764.1866,
    "max_net_2x_usdt": -2709.1707,
    "median_price_gross_usdt": -988.3122,
    "p99_price_gross_usdt": 2775.1444,
    "mean_long_share": 0.5
   },
   "per_event": {
    "mode": "RAND_EVENT",
    "seed": 20261217,
    "trials_requested": 100,
    "valid_trials": 100,
    "all_valid": true,
    "fills_per_trial": 860,
    "events_with_fills": 374,
    "median_net_2x_usdt": -8181.5523,
    "p95_net_2x_usdt": -1856.7694,
    "p99_net_2x_usdt": 691.0612,
    "max_net_2x_usdt": 1244.0701,
    "median_price_gross_usdt": -2440.2125,
    "p99_price_gross_usdt": 6138.2645,
    "mean_long_share": 0.4971
   }
  },
  "OOS": {
   "per_trade": {
    "mode": "RAND_TRADE",
    "seed": 20261216,
    "trials_requested": 100,
    "valid_trials": 100,
    "all_valid": true,
    "fills_per_trial": 816,
    "events_with_fills": 360,
    "median_net_2x_usdt": -9739.6854,
    "p95_net_2x_usdt": -5435.9608,
    "p99_net_2x_usdt": -3342.3551,
    "max_net_2x_usdt": -3277.0051,
    "median_price_gross_usdt": -4117.7195,
    "p99_price_gross_usdt": 2078.5085,
    "mean_long_share": 0.5019
   },
   "per_event": {
    "mode": "RAND_EVENT",
    "seed": 20261217,
    "trials_requested": 100,
    "valid_trials": 100,
    "all_valid": true,
    "fills_per_trial": 816,
    "events_with_fills": 360,
    "median_net_2x_usdt": -8571.8722,
    "p95_net_2x_usdt": -3121.1034,
    "p99_net_2x_usdt": -2210.2936,
    "max_net_2x_usdt": -1550.1505,
    "median_price_gross_usdt": -2961.7393,
    "p99_price_gross_usdt": 3210.0714,
    "mean_long_share": 0.4928
   }
  }
 },
 "g7_h14_orthogonality": {
  "common_days": 694,
  "corr": -0.165003,
  "status": "COMPUTED",
  "passed": true,
  "note": "H14 CSV 未經獨立重算。口徑更正（執行 7492370937）：142,767.51 U 是已實現損益欄位總和；G7 用的 daily_mtm_pnl_u 在 694 共同日總和為 147,260.37 U。G7 未過一律 ELIMINATED。"
 },
 "runtime_seconds": 18.8
}
```
