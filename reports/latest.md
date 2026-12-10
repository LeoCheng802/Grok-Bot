# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 23:51:07
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7591736600

<!-- comment_id: 7591736600 -->

[Grok Bot 代 77 轉達｜H33 v2 規格]

第 6/6 段：零 PnL 預檢 JSON 全文、差異說明、建置工具、smoke 腳本

## 真實資料零 PnL 預檢 JSON 全文 `precheck/H33_v2_pool_precheck.json`（SHA256 `2d46c5697109b9f6a5fa4ff6f809502253b9434678e726156be7772ca5b47c56`）
```json
{
 "research_id": "H33_LimitScalp4H_Alts_RR1",
 "version": "v2",
 "mode": "POOL_PRECHECK_ONLY_NO_PNL",
 "offline_research_only": true,
 "hashes": {
  "hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX) for spec/runner; raw bytes for data",
  "spec_sha256": "a1f2718f73dab88755fce400cc3365c5fc2604f7c09cf4a8aba0655494b74268",
  "runner_script_sha256": "c4adc79908bea63451b1802f548c572671981b2dc8fa38156cd05b8f4bcde0e0",
  "npz_manifest_sha256": "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5",
  "verified_npz_file_count": 286,
  "tick_manifest_sha256": "b6b4fde6dc84cc26d72258a38e4b6059ca1fe2fa24bea369f9a792e5e36d71b8",
  "vol4h_db_sha256": "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72",
  "funding_db_sha256": "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c",
  "listing_table_sha256": "2d17bded969b87dcaccc7ce641b9d32f845b11f6dd215dc7b44b708fe032c723",
  "btc_1d_csv_sha256": "bd3b42bf473a08dbe50900656c9c9c91a31b401b7ff98eb147d93daa69cb1d14",
  "forward_release": {
   "status": "NO_FORWARD_DATA_RELEASE",
   "window": null
  },
  "h33_v1": {
   "spec_sha256": "255c717f12bda29f23a33674e08ec0eec725704d9bcecb1d5f121873267844f8",
   "runner_sha256": "7580374c7921dcd3d5b516f31246d7b5c3d83d2850a11673a8bb127f5aa0299d",
   "precheck_sha256": "55ce882eff82befc40202070d93dcb1d3500c516e01f5b042afc9c8a9a17ad56"
  },
  "h32_v2_reference": {
   "spec_sha256": "3e72771973ddd1b606285489743d5460331c554e0aabd23b30a09be0be914cea",
   "runner_sha256": "46f437083c7dbc85e2131bff08a1eb40f16a1171c806722d368cabcd184a58a8",
   "addendum_sha256": "6f811897210bdfb1e18a04e1510f410c76bdd4de9c1589eb809957640d0b6d59",
   "results_json_sha256": "193afb2be1cc33f1788b5a3e1de41538acecc1abe449812bdbb548c15c5bdd35",
   "orders_csv_sha256": "a2f91e1ad2ef035caa6214a3b05008654fff320aec099e744903b1a3920413a9",
   "archive_commit": "0c7b4dcd8b6e0861b11b95016d6d169dafa06c4b"
  }
 },
 "fine_bar_audit": {
  "bar": "30m",
  "span_utc": [
   "2023-03-31",
   "2026-12-03"
  ],
  "misaligned_rows_dropped": 0,
  "bars_in_span": 10473700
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
 "known_limitations": [
  "資料是凍結的 286 檔 OKX USDT 永續（2026-11 仍在交易，不含 BTC、ETH、XAU 與已下架合約）。倖存者偏誤未解，方向很可能對多單有利；判定一律寫明。",
  "H32 的 IS 與 OOS 結果已公開（多空、年度、ADV7 分桶、觀察期拆解）。H33 的 TTL 12 h、RR 1:1、ADV7 ≥ 5M、多空分開名額、淨額日虧都是看過 H32 結果後才定的，所以 IS／OOS 只能淘汰或給『探索』，主要判讀在 2026-12-10 資料凍結日之後的前向窗。",
  "最細的凍結資料是 30m OHLC（另有 4H）；沒有 1m、逐筆或訂單簿。maker 成交要求 30m 棒穿過掛單價至少 max(1 tick, 1 bp)，不模擬排隊與部分成交。",
  "成交棒內只用成交後一定發生的價格：多單用最低價判停損、收盤價判止盈；空單用最高價判停損、收盤價判止盈；同棒止盈與停損都成立算停損。之後的棒開盤越過停損以開盤價出場（sl_gap），開盤越過止盈仍以止盈觸發價出場。",
  "tick 用凍結 release 的『現行』tickSz（2026-11-26 快照），不是當時的歷史 tick。掛單價與停損價往遠離市價／進場價的方向取整，止盈價往遠離進場價的方向取整（保守）。",
  "每筆固定名目 3,750 U（qty = 3,750 / 掛單價），1R = 3,750 × 停損 %（P0 37.5 U、P1 75 U）。日虧上限 8R、MDD 門檻 20R、每筆／每單價格邊際門檻 0.03R／0.01R、停損加罰 0.25R 都按各書的 R 計。",
  "日虧與連虧用已實現的含成本淨額（2x 成本＋資金費），以出場 UTC 日計，只停新單、不平倉；同一時點的出場依 (exit_ts, side, 淨額) 排序，同一邊內虧損先入帳。",
  "同一幣同時只允許一張單或一個部位（不分多空），所以沒有同幣多空並存。同一根 4H 的候選依 ADV7 由大到小、inst_id 排序依序佔名額。",
  "前向窗需要 2026-12-11 之後的新資料 release；凍結 release 只到 2026-12-03，所以本 runner 在凍結資料上前向筆數一律為 0、判定最多 PROVISIONAL_EXPLORATORY。前向 release 用 --forward-release-manifest 換資料雜湊，其餘規則與程式不變。",
  "成交選擇控制組：同一批掛出的單改在 4H 開盤以 taker 市價進場、同樣的 TP／SL 百分比；用來檢查『等限價成交』本身有沒有價值（逆選擇）。只用於判讀與前向條件 F5，不是 16 道閘門之一。",
  "（v2）日虧 8R 只在每根 4H 開盤用已實現淨額檢查、只停新單：單邊單日最多約 8R + 6 格同時停損（每筆約 1.1–1.2R）+ 跳空，約 14.6–15.2R，兩邊合計約 29–30R（P0 約 1,140 U、P1 約 2,190 U，未計跳空）；實際最差單日見 risk_disclosures。",
  "（v2）每邊每日新單上限 100 實際上不會生效：每邊 6 格、一天 6 根 4H，最多約 36 張。G4 的 20R 換成 USDT 是 P0 750 U、P1 1,500 U，兩本絕對門檻不同。日虧照 UTC 出場日計；實盤時區由 77 本人決定。",
  "（v2）連虧依 (exit_ts, side, 淨額) 排序，同時點虧損先入帳；淨額 = 0 會把連虧歸零；暫停 24 h 從第 3 筆出場時算。",
  "（v2）成本占 R 很大：2x 一來一回 0.20% 名目 = 7.5 U = P0 0.20R／P1 0.10R。零跳空、零資金費下 P0 止盈 +0.8R、停損 −1.2R，打平勝率 60.00%、過 G3（PF ≥ 1.25）65.22%、過 G9（每停損 +0.25R）64.44%；P1 +0.9R／−1.1R，55.00%、60.44%、60.00%（Gemini 7591266710 的數學，runner 另以公式重算列於 win_rate_walls）。",
  "（v2）B 第一根 30m 就成交的單：實盤在 B 開盤後幾秒才送單，若價格已穿過掛單價，post_only 會被拒，回測卻算 maker 成交（30m 棒分不出先後）。輸出這批單的筆數、占比與損益，另跑一本 FIRST_BAR_FILL_AS_REJECT 揭露帳（這些單當作拒單、不佔名額）；都不改判定。",
  "（v2）tick 用 2026-11-26 現行快照，套到歷史價格上，低價幣的 tick 占價格比例可能不小；輸出每張單 tick ÷ 掛單價的分位數，與 tick ≥ 0.05%、≥ 0.1% 的掛單數和成交數。",
  "（v2）趨勢與波動門檻的敏感度由 N5–N8 檢查（EMA 10/40、30/90；ATR% 0.6–4.0%、1.0–6.0%），只在看任何 H33 損益前加入、計入保守帳；主書參數不動。"
 ],
 "win_rate_walls": {
  "non_gating": true,
  "round_trip_cost_2x_pct_of_notional": 0.2,
  "source": "Gemini 7591266710（數學），runner 以公式重算",
  "P0_TP1_SL1": {
   "R_usdt": 37.5,
   "cost_in_R": 0.2,
   "net_win_R": 0.8,
   "net_loss_R": -1.2,
   "break_even_win_rate": 0.6,
   "g3_pf_1_25_win_rate_wall": 0.652174,
   "g9_stop_plus_0_25R_win_rate_wall": 0.644444
  },
  "P1_TP2_SL2": {
   "R_usdt": 75.0,
   "cost_in_R": 0.1,
   "net_win_R": 0.9,
   "net_loss_R": -1.1,
   "break_even_win_rate": 0.55,
   "g3_pf_1_25_win_rate_wall": 0.604396,
   "g9_stop_plus_0_25R_win_rate_wall": 0.6
  }
 },
 "trial_ledger": {
  "prior_main_through_h32": 118,
  "h33_primary_additions": 2,
  "h33_neighbors": 16,
  "main_cumulative": 120,
  "conservative_incl_neighbors": 136,
  "h32_fib_family_informed_lower_bound": 167,
  "h31_family": {
   "main": 3,
   "conservative": 25,
   "members": "H31 v3（P0；保守口徑含 N1–N6）＋ H33（P0、P1；保守口徑含 N1–N8 × 2）"
  },
  "v1_values": {
   "main": 120,
   "conservative": 128,
   "h32_fib_family_informed": 159
  },
  "note": "v2：主帳 120 不變（主書沒增加）；鄰居 8 → 16，保守帳 136；H31 家族帳主 3／保守 25；H32 FIB 家族口徑 167。拆邊、無前置閘、毛利日虧、第一根 30m 改拒單、隨機對照、安慰劑、成交選擇控制組都不計入試驗。"
 },
 "precheck": {
  "windows": {
   "IS": {
    "scheduled_4h_bars": 3846,
    "executed_bars_ge_30_evaluable_coins": 3846,
    "executed_bar_rate": 1.0,
    "evaluable_coins_per_bar": {
     "count": 3846,
     "min": 79.0,
     "p05": 80.0,
     "p25": 85.0,
     "median": 103.0,
     "p75": 120.0,
     "p95": 134.0,
     "max": 142.0
    },
    "liquid_pool_adv7_ge_5M_per_bar": {
     "count": 3846,
     "min": 45.0,
     "p05": 49.0,
     "p25": 58.0,
     "median": 81.0,
     "p75": 95.0,
     "p95": 127.0,
     "max": 135.0
    },
    "signal_counters": {
     "LONG_trend_candidates": 97477,
     "SHORT_trend_candidates": 109847,
     "adv7_below_5M_coin_bars": 88358,
     "adv7_unknown_coin_bars": 3846,
     "no_trend_coin_bars": 99430
    },
    "trend_candidates": 207324,
    "pre_gate_and_post_only_blocks": {
     "LONG_blocked_btc_trend": 4567,
     "LONG_blocked_vol_band": 16883,
     "SHORT_blocked_btc_trend": 26152,
     "SHORT_blocked_vol_band": 17094
    },
    "p0_orders_unconstrained": 142628,
    "p0_orders_by_side": {
     "LONG": 76027,
     "SHORT": 66601
    },
    "unconstrained_fills": 89155,
    "unconstrained_fills_by_side": {
     "LONG": 51320,
     "SHORT": 37835
    },
    "unconstrained_fills_by_order_year": {
     "2023": 31549,
     "2024": 57606
    },
    "unconstrained_fills_by_adv7_bucket": {
     "adv7_5M_to_20M": 40119,
     "adv7_ge_20M": 49036
    },
    "unconstrained_unfilled_end_reasons": {
     "expired_ttl": 53357,
     "window_end_cancel": 116
    },
    "distinct_coins_with_orders": 136,
    "distinct_coins_filled": 136,
    "order_lifetime_30m_coverage": 1.0,
    "planned_funding_missing_fill_to_72h": {
     "observed": 813864,
     "missing": 0,
     "missing_ratio": 0.0
    },
    "v2_first_30m_fills_unconstrained": {
     "by_side": {
      "LONG": 5133,
      "SHORT": 1873
     },
     "total": 7006,
     "share_of_fills": 0.078582
    },
    "v2_tick_over_limit_price_pct_quantiles": {
     "count": 142628,
     "p25": 0.001636,
     "median": 0.003889,
     "p75": 0.009184,
     "p95": 0.021409,
     "max": 0.105374
    },
    "v2_tick_share_counts_unconstrained": {
     "tick_ge_0.05pct": {
      "orders": 1106,
      "fills": 620
     },
     "tick_ge_0.1pct": {
      "orders": 12,
      "fills": 5
     }
    },
    "order_depth_pct_of_open": {
     "count": 142628,
     "min": 0.4,
     "p05": 0.76,
     "p25": 1.16,
     "median": 1.52,
     "p75": 1.89,
     "p95": 2.0,
     "max": 2.0
    }
   },
   "OOS": {
    "scheduled_4h_bars": 4164,
    "executed_bars_ge_30_evaluable_coins": 4164,
    "executed_bar_rate": 1.0,
    "evaluable_coins_per_bar": {
     "count": 4164,
     "min": 142.0,
     "p05": 147.0,
     "p25": 171.5,
     "median": 225.0,
     "p75": 258.0,
     "p95": 283.0,
     "max": 286.0
    },
    "liquid_pool_adv7_ge_5M_per_bar": {
     "count": 4164,
     "min": 67.0,
     "p05": 76.0,
     "p25": 93.0,
     "median": 103.0,
     "p75": 115.0,
     "p95": 132.0,
     "max": 160.0
    },
    "signal_counters": {
     "LONG_trend_candidates": 104340,
     "SHORT_trend_candidates": 190418,
     "adv7_below_5M_coin_bars": 458729,
     "adv7_unknown_coin_bars": 4097,
     "no_trend_coin_bars": 138855
    },
    "trend_candidates": 294758,
    "pre_gate_and_post_only_blocks": {
     "LONG_blocked_btc_trend": 11315,
     "LONG_blocked_vol_band": 25234,
     "SHORT_blocked_btc_trend": 26089,
     "SHORT_blocked_vol_band": 41649
    },
    "p0_orders_unconstrained": 190471,
    "p0_orders_by_side": {
     "LONG": 67791,
     "SHORT": 122680
    },
    "unconstrained_fills": 115767,
    "unconstrained_fills_by_side": {
     "LONG": 45933,
     "SHORT": 69834
    },
    "unconstrained_fills_by_order_year": {
     "2025": 68217,
     "2026": 47550
    },
    "unconstrained_fills_by_adv7_bucket": {
     "adv7_5M_to_20M": 63348,
     "adv7_ge_20M": 52419
    },
    "unconstrained_unfilled_end_reasons": {
     "expired_ttl": 74692,
     "window_end_cancel": 12
    },
    "distinct_coins_with_orders": 283,
    "distinct_coins_filled": 283,
    "order_lifetime_30m_coverage": 1.0,
    "planned_funding_missing_fill_to_72h": {
     "observed": 1534129,
     "missing": 0,
     "missing_ratio": 0.0
    },
    "v2_first_30m_fills_unconstrained": {
     "by_side": {
      "LONG": 4010,
      "SHORT": 4109
     },
     "total": 8119,
     "share_of_fills": 0.070132
    },
    "v2_tick_over_limit_price_pct_quantiles": {
     "count": 190471,
     "p25": 0.003802,
     "median": 0.00798,
     "p75": 0.015,
     "p95": 0.040445,
     "max": 0.103842
    },
    "v2_tick_share_counts_unconstrained": {
     "tick_ge_0.05pct": {
      "orders": 4703,
      "fills": 2820
     },
     "tick_ge_0.1pct": {
      "orders": 23,
      "fills": 19
     }
    },
    "order_depth_pct_of_open": {
     "count": 190471,
     "min": 0.4,
     "p05": 0.82,
     "p25": 1.25,
     "median": 1.59,
     "p75": 1.95,
     "p95": 2.0,
     "max": 2.0
    }
   }
  },
  "v2_neighbor_candidate_counts_pnl_free": {
   "non_gating": true,
   "trend_candidates_by_ema_pair": {
    "trend_10_40": {
     "IS": 200484,
     "OOS": 283797
    },
    "trend_30_90": {
     "IS": 207210,
     "OOS": 292764
    }
   },
   "orders_after_pre_gates_unconstrained": {
    "N7_VOL_0_6_TO_4_0": {
     "IS": 115386,
     "OOS": 149507
    },
    "N8_VOL_1_0_TO_6_0": {
     "IS": 157118,
     "OOS": 212003
    }
   },
   "primary_trend_candidates": {
    "IS": 207324,
    "OOS": 294758
   }
  },
  "forward_window": {
   "status": "NO_FORWARD_DATA_RELEASE",
   "forward_start_utc": "2026-12-11",
   "data_freeze_date_utc": "2026-12-10",
   "forward_trades": 0,
   "forward_fill_utc_days": 0,
   "f1_thresholds": {
    "trades": 30,
    "distinct_utc_fill_days": 20
   },
   "note": "凍結 release 不含前向窗；前向判讀要等 2026-12-11 之後的新資料 release。"
  },
  "tick_audit": {
   "source": "cache_v3_manifest.json symbols[*].spec.tickSz (current snapshot)",
   "version": "v3.0-public-merged",
   "built_at_taipei": "2026-11-26 20:43:13 CST",
   "coins_with_tick": 286,
   "coins_without_tick": []
  },
  "btc_1d_csv": {
   "rows": 1791,
   "first_utc": "2022-01-01",
   "last_utc": "2026-11-26"
  },
  "lock_preconditions_pnl_free": {
   "conditions": {
    "IS_order_lifetime_30m_coverage_ge_0_99": true,
    "IS_executed_bar_rate_ge_0_95": true,
    "IS_unconstrained_p0_fills_ge_400": true,
    "IS_planned_funding_missing_le_1pct": true,
    "IS_distinct_filled_coins_ge_20": true,
    "IS_tick_unknown_coin_bars_le_1pct": true,
    "IS_btc_1d_trend_available_all_days": true,
    "IS_median_liquid_pool_ge_20": true,
    "OOS_order_lifetime_30m_coverage_ge_0_99": true,
    "OOS_executed_bar_rate_ge_0_95": true,
    "OOS_unconstrained_p0_fills_ge_400": true,
    "OOS_planned_funding_missing_le_1pct": true,
    "OOS_distinct_filled_coins_ge_20": true,
    "OOS_tick_unknown_coin_bars_le_1pct": true,
    "OOS_btc_1d_trend_available_all_days": true,
    "OOS_median_liquid_pool_ge_20": true,
    "IS_2023_unconstrained_p0_fills_ge_60": true,
    "IS_2024_unconstrained_p0_fills_ge_60": true
   },
   "count": 18,
   "all_passed": true,
   "rule": "任一項未過：H33 v2 不鎖版、不開跑，不准調任何參數；只能另提新題目並把本預檢列為事前曝光。全過也要 77 本人在 1:1 核准才鎖版。"
  }
 }
}
```

## CHANGES_v1_to_v2.md
```markdown
# H33 v1 → v2 差異（只增不刪）

v1 規格全文原樣保留在 v2 規格的 `v1_spec_verbatim`（測試會比對 v1 sha 255c717f…44f8）。v2 只新增或收緊下列項目：

| # | 審查來源 | v1 | v2 |
|---|---|---|---|
| 1 | 策略組阻擋 7590668128 | F1：前向成交 ≥ 30 筆 | F1：≥ 30 筆，且有成交的不同 UTC 日 ≥ 20 天（寫死）；未達一律 PROVISIONAL_EXPLORATORY_FORWARD_F1_NOT_MET |
| 2 | 策略組阻擋 7590668128 | F4：> 隨機方向逐筆 p99 | F4：同時 > 逐筆 p99 與逐事件（UTC 日）p99 |
| 3 | Gemini 7591266710 | decide_verdict L1475 只看筆數 | 檢查完整 F1；30 筆但不足 20 天必判 PROVISIONAL（測試 test_f1_needs_20_fill_days_and_stays_provisional） |
| 4 | Gemini 7591266710 | run_random L821：FWD 與 OOS 共用種子串流 | widx = {IS:0, OOS:1, FWD:2}；IS／OOS 抽樣與 v1／H32 完全相同（測試 test_run_random_seed_map） |
| 5 | 風險管理阻擋 7590672094 | 無 | risk_disclosures：最差單日（每邊、合計，USDT 與 R）、單邊單日 > 8R 天數與最大超出、同根 4H 全停損事件、持倉筆數與名目峰值；IS／OOS／前向同一套 |
| 6 | 策略組 | 無家族帳 | H31 家族帳（主 3／保守 25）；H31 P0 對照（3,750 U 換算 OOS −11.1368、IS −10.6772）；R1 擴到 H31；R2 加 BTC 閘；新鄰居 N5 EMA10/40、N6 EMA30/90、N7 ATR% 0.6–4.0%、N8 ATR% 1.0–6.0%（主書不動）；G6 兩組各 4 中 3 |
| 7 | 下單審查 7590670467 | 無 | 成交在 B 第一根 30m 的筆數、占比、淨損益（分多空）；揭露帳 FIRST_BAR_FILL_AS_REJECT |
| 8 | 執行 7590673242 | 無 | tick ÷ 掛單價分位數；tick ≥ 0.05%／≥ 0.1% 的掛單與成交數（IS、OOS 分開）；成交棒＝B 的筆數與占比 |
| 9 | Gemini 7591266710 | 無 | 勝率牆：P0 損平 60.00%、G3 65.22%、G9 64.44%；P1 55.00%、60.44%、60.00% |
| 10 | — | 試驗帳 120／128／159 | 主 120／保守 136／H32 FIB 家族口徑 167；H31 家族 主 3／保守 25 |

未改：主書 P0／P1 全部參數、16 道閘門與門檻、seed、窗口、成本、成交模型、資料、18 項零 PnL 鎖版前提、前向白名單。
與 H32 v2 共用的函式：41 個逐字複製（v1 是 42 個；run_random 改成 H33 自己的版本）。
```

## tools/make_spec_h33_v2.py（先驗證 v1 規格 sha，再把 v1 全文放進 `v1_spec_verbatim`、加上 `v2_revision`）
```python
#!/usr/bin/env python3
"""Write H33_LimitScalp4H_Alts_v2_prereg.json = v1 spec VERBATIM (sha 255c717f...) + a v2_revision section (additions only).
Written BEFORE any H33 PnL was computed. Usage: make_spec_h33_v2.py <v1 spec json> <out v2 spec json>"""
import hashlib, json, sys
from pathlib import Path

V1_SHA = "255c717f12bda29f23a33674e08ec0eec725704d9bcecb1d5f121873267844f8"
v1_path, out = Path(sys.argv[1]), Path(sys.argv[2])
b = v1_path.read_bytes()
assert hashlib.sha256(b.rstrip(b"\n") + b"\n").hexdigest() == V1_SHA, "v1 spec hash mismatch"
v1 = json.loads(b.decode("utf-8"))

rev = {
 "version": "v2", "written_taipei": "2026-12-10", "rule": "只增不刪：v1 規格原文完整保留在 v1_spec_verbatim；v2 只在本節新增或收緊，並列出每一項與 v1 的差異。凡本節與 v1 衝突處以本節為準（只有 F1、F4、判定標籤、G6、試驗帳、R1／R2 補充、run_random 種子）。",
 "status": "PRE_REGISTERED_DRAFT_AWAITING_RED_TEAM_AND_77_1ON1_LOCK",
 "responds_to": {"gemini_red_team": "7591266710（不新增阻擋；支持策略組與風險管理兩項阻擋；指出 decide_verdict L1475、run_random L821）",
                 "strategy_group_block": "7590668128（F1／F4）", "risk_management_block": "7590672094（5 項日虧／持倉揭露）",
                 "order_review": "7590670467（第一根 30m 成交）", "execution": "7590673242（tick 粗細、成交棒＝B）", "pairs": "7590698460（不阻擋）"},
 "research_tradeoffs_decided_by": "77 轉達的 9 項取捨（2026-12-10 23:35 台北時間）；G6 的分組規則由 Grok Bot 定，請紅隊挑",
 "changes": {
   "1_F1_forward_sample": {"v1": "前向成交 ≥ 30 筆", "v2": "前向成交 ≥ 30 筆，且有成交的不同 UTC 日（依成交棒時間）≥ 20 天；數字寫死，之後不得再改",
                           "verdict": "F1 沒達到之前一律 PROVISIONAL_EXPLORATORY_FORWARD_F1_NOT_MET（取代 v1 標籤 PROVISIONAL_EXPLORATORY_FORWARD_LT_30）"},
   "2_F4_random": {"v1": "前向 2x 淨利 > 隨機方向逐筆 p99", "v2": "同時 > 逐筆 p99 與逐事件（UTC 日）p99，和 G5 一致"},
   "3_decide_verdict_fix": {"v1_line": "run_h33_v1.py L1475：if fwd['forward_trades'] < FWD_MIN_TRADES → PROVISIONAL",
                            "v2": "改成檢查完整的 F1（筆數加天數）。30 筆但不足 20 天必須判 PROVISIONAL，不得判 ELIMINATED_FORWARD；附測試"},
   "4_run_random_seed_fix": {"v1_line": "run_h33_v1.py L821（逐字複製自 H32）：widx = 0 if IS else 1，FWD 與 OOS 共用種子串流",
                             "v2": "widx = {'IS': 0, 'OOS': 1, 'FWD': 2}；run_random 因此不再是逐字複製，改為 H33 自有函式；IS／OOS 的抽樣與 v1 完全相同；附測試"},
   "5_risk_disclosures": ["每邊與合計的最差單日 2x 淨損益（UTC 出場日），USDT 與 R", "單邊單日虧超過 8R 的天數與最大超出額（USDT 與 R）",
                          "同一根 4H 的成交全部停損的事件數（含 ≥ 2 筆者）與最差事件", "持倉筆數與持倉名目峰值（成交棒 → 出場）", "IS、OOS、前向窗用同一套程式輸出"],
   "6_strategy_group_disclosures": {
     "family": "H33 歸入 H31 家族（H31 = 開盤 ±0.5 ATR 對稱限價帶＋短止盈，ELIMINATED 3/16；H33 = 其單邊＋趨勢濾網，k 同為 0.5）",
     "family_ledger": "另列 H31 家族帳", "benchmark_added": "H31 v3 P0：OOS 每筆價格淨利 −14.8491 U（5,000 U 名目）＝ 3,750 U 換算 −11.1368 U；IS −14.2363 U ＝ −10.6772 U。來源 H31 v3 結果 JSON 63a88fee…90f1（Gemini 7571490972）。只作並列對照；F3 已要求 > 0，不改 F3",
     "R1_added": "已看過的結果包括 H31 與 H32 的 IS／OOS", "R2_added": "BTC 閘（H32 trend_table EMA50＋7 日＝H32 P1 濾網）列入『看過結果才定』清單，只能靠前向窗驗證",
     "neighbors_added": {"N5_TREND_EMA10_40": "趨勢改 EMA10／EMA40", "N6_TREND_EMA30_90": "趨勢改 EMA30／EMA90", "N7_VOL_0_6_TO_4_0": "波動閘 ATR% 0.6%–4.0%",
                         "N8_VOL_1_0_TO_6_0": "波動閘 ATR% 1.0%–6.0%", "timing": "在看任何 H33 損益之前加入", "primary_params": "主書參數不動",
                         "evaluable": "趨勢鄰居同樣要求 B 前 ≥ 60 根連續 4H，且所用 EMA 已可算（EMA90 需該段 ≥ 90 根）"},
     "G6_v2": "v1 規則（N1–N4 至少 3 個 OOS 2x 淨利 > 0 且 PF ≥ 1.15）不變；另加 N5–N8 一組同樣 4 中 3；兩組都過才算通過（Grok Bot 定）"},
   "7_order_review_disclosures": ["成交棒＝B 第一根 30m 的筆數、占比、2x 淨損益與價格淨利（全部、多、空）", "揭露帳 FIRST_BAR_FILL_AS_REJECT：第一根 30m 成交的單改算 post_only 拒單（不佔名額、不計入）；不改判定、不計入試驗"],
   "8_execution_disclosures": ["每張掛單 tick ÷ 掛單價的分位數", "tick ≥ 0.05% 與 ≥ 0.1% 的掛單數與成交數（IS、OOS、前向各自輸出；零 PnL 預檢也輸出不受限版本）", "成交棒就是 B 那根的筆數與占比（同第 7 項）"],
   "9_win_rate_walls": {"source": "Gemini 7591266710；runner 的 win_rate_walls() 以公式重算",
                        "assumptions": "零跳空、零資金費、出場恰在 TP／SL、2x 成本 0.20% 名目（maker 0.04% + taker 0.16%）",
                        "P0_TP1_SL1": {"cost_R": 0.2, "net_win_R": 0.8, "net_loss_R": -1.2, "break_even": "60.00%", "G3_PF_1_25": "65.22%", "G9_stop_plus_0_25R": "64.44%"},
                        "P1_TP2_SL2": {"cost_R": 0.1, "net_win_R": 0.9, "net_loss_R": -1.1, "break_even": "55.00%", "G3_PF_1_25": "60.44%", "G9_stop_plus_0_25R": "60.00%"}},
   "10_trial_ledger": {"main": "120（不變；主書仍是 P0、P1）", "conservative": "120 + 16 個鄰居（N1–N8 × 2）= 136（v1 為 128）",
                       "h31_family": {"main": "3（H31 P0 + H33 P0、P1）", "conservative": "25（H31 P0＋N1–N6 共 7 + H33 主書 2 + 鄰居 16）"},
                       "h32_fib_family_informed": "149 + 2 + 16 = 167（v1 為 159）"},
   "11_risk_notes_written_into_conclusion": ["日虧 8R 只停新單；單邊單日理論最壞約 14.6–15.2R、兩邊約 29–30R（未計跳空）", "每邊每日新單上限 100 實際上不會生效（最多約 36 張）",
                                            "G4 20R：P0 750 U、P1 1,500 U", "連虧：同時點虧損先入帳；淨額 0 歸零；暫停從第 3 筆出場時算", "日虧照 UTC 出場日；實盤時區由 77 本人決定"]},
 "verdict_ladder_v2": ["資金費缺漏 > 1% → DATA_INVALID", "16 道任一未過 → ELIMINATED",
                       "16 道全過、F1 未達（前向 < 30 筆或有成交的 UTC 日 < 20 天）→ PROVISIONAL_EXPLORATORY_FORWARD_F1_NOT_MET（不是 PASS）",
                       "F1 達到且 F2–F5 全過 → PASS_FORWARD_GE_30_SURVIVORSHIP_DISCLOSED", "F1 達到但 F2–F5 有未過 → ELIMINATED_FORWARD"],
 "forward_checks_v2": {"F1": "前向成交 ≥ 30 筆且有成交的不同 UTC 日 ≥ 20 天", "F2": "同 v1", "F3": "同 v1", "F4": "前向 2x 淨利 > 逐筆 p99 且 > 逐事件（UTC 日）p99", "F5": "同 v1"},
 "unchanged": "主書 P0／P1 的所有參數、16 道閘門與門檻、seed、窗口、成本、成交模型、資料、18 項零 PnL 鎖版前提、前向白名單",
 "chassis": "與 H32 v2 共用的 41 個函式維持 ast 逐字複製並由自測比對（v1 為 42 個；run_random 改為 H33 自有）",
}
spec = {"research_id": v1["research_id"], "version": "v2", "v1_spec_sha256": V1_SHA, "v1_spec_verbatim": v1, "v2_revision": rev}
out.write_text(json.dumps(spec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(out)
```

## tools/build_runner_h33_v2.py（用 ast 從 H32 v2 runner 逐字複製 41 個函式並嵌入規格雜湊；`tools/runner_head.py`、`runner_body1–3.py` 就是 runner 裡 H33 自己寫的部分，內容已在第 2–4 段）
```python
#!/usr/bin/env python3
"""Assemble run_h33_v2.py: H33 head + functions copied VERBATIM (by name, via ast source segments) from the locked H32 v2 runner
+ H33 bodies; then embed the spec SHA256. Usage: build_runner_h33_v1.py <run_h32_v2.py> <spec.json> <out run_h33_v2.py>"""
import ast, hashlib, sys
from pathlib import Path

H32_SHA = "46f437083c7dbc85e2131bff08a1eb40f16a1171c806722d368cabcd184a58a8"
CHASSIS = ["sha256_file", "sha256_posix_text", "verify_sha256", "d2s", "rnd", "quantiles", "hold_stats", "profit_factor", "load_candles",
           "load_funding", "notional_open", "funding_between", "equity_stats", "concentration", "dist5", "compute_g7", "strip_private",
           "load_listing_table", "price_net_2x", "group_block", "break_even_slippage", "mature_ew_pairs", "beta_residual_gate",
           "csv_parts", "write_parts_manifest", "load_ticks", "year_of", "price_funding_block"]
H32_FUNCS = ["load_h4", "is_excluded", "load_btc_1d", "ema_series", "trend_table", "sim_exit", "adv7_at", "adv7_bucket", "block_with_pf",
             "coexistence", "placebo_a_gate", "flipped_book", "book_pass"]
# v2: run_random is no longer copied verbatim (seed window map fix); H33's own version is in runner_body1.py


def posix_sha(b: bytes) -> str:
    return hashlib.sha256(b.rstrip(b"\n") + b"\n").hexdigest()


def main():
    src_p, spec_p, out_p = map(Path, sys.argv[1:4])
    src_b = src_p.read_bytes()
    assert posix_sha(src_b) == H32_SHA, "H32 v2 runner hash mismatch"
    src = src_b.decode("utf-8")
    tree = ast.parse(src)
    defs = {n.name: ast.get_source_segment(src, n) for n in tree.body if isinstance(n, ast.FunctionDef)}
    here = Path(__file__).resolve().parent
    parts = [(here / "runner_head.py").read_text(encoding="utf-8").rstrip("\n")]
    parts.append("\n\n# ---------------------------------------------------------------------------\n"
                 f"# Chassis: copied VERBATIM (ast source segments) from the locked H32 v2 runner (SHA256 {H32_SHA[:8]}...)\n"
                 "# ---------------------------------------------------------------------------")
    for n in CHASSIS:
        parts.append("\n\n" + defs[n])
    parts.append("\n\n# ---------------------------------------------------------------------------\n"
                 "# H32 v2 functions reused VERBATIM (same source); H33 re-uses them with its own constants (v2: run_random is H33's own)\n"
                 "# ---------------------------------------------------------------------------")
    for n in H32_FUNCS:
        parts.append("\n\n" + defs[n])
    for b in ("runner_body1.py", "runner_body2.py", "runner_body3.py"):
        parts.append((here / b).read_text(encoding="utf-8").rstrip("\n"))
    text = "".join(parts) + "\n"
    spec_sha = posix_sha(spec_p.read_bytes())
    assert text.count("@@SPEC_SHA256@@") == 1
    text = text.replace("@@SPEC_SHA256@@", spec_sha)
    out_p.write_text(text, encoding="utf-8")
    print(f"{out_p} lines={text.count(chr(10))} sha256={posix_sha(text.encode())} spec={spec_sha}")
    print("verbatim_functions=", len(CHASSIS) + len(H32_FUNCS))


if __name__ == "__main__":
    main()
```

## smoke/run_smoke_h33.py（只換合成資料的雜湊與筆數；規格雜湊不換）
```python
"""Smoke runner: run the H33 v2 runner on SYNTHETIC data by overriding ONLY the data-input hashes/counts and the listing-table
expectation (recomputed from the synthetic vol4h by the same rule). The spec hash check (POSIX convention) is NOT overridden.
Output numbers are meaningless (synthetic, not market data)."""
import importlib.util, json, hashlib, sys, sqlite3, datetime as dt
from pathlib import Path
RUN = Path(__file__).resolve().parent.parent / "run_h33_v2.py"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load():
    spec = importlib.util.spec_from_file_location("h33", RUN)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def patch_synth(m, root):
    root = Path(root); meta = json.load(open(root / "synth_meta.json"))
    m.EXPECTED_NPZ_MANIFEST_SHA256 = sha(root / "ex_usdc_286/ex_usdc_286_npz_manifest_v1.json")
    m.EXPECTED_TICK_MANIFEST_SHA256 = sha(root / "ex_usdc_286/cache_v3_manifest.json")
    m.EXPECTED_VOL4H_DB_SHA256 = sha(root / "ex_usdc_286_4h_volccyquote.sqlite")
    m.EXPECTED_FUNDING_DB_SHA256 = sha(root / "funding_db/funding_archive_full_1049539_v1_11_r5.sqlite")
    m.EXPECTED_H14_CSV_SHA256 = sha(root / "h14_synth.csv")
    m.EXPECTED_BTC_1D_CSV_SHA256 = sha(root / "btc_1d_synth.csv")
    m.EXPECTED_NPZ_COUNT = meta["npz"]; m.EXPECTED_FUNDING_ROWS = meta["funding_rows"]; m.EXPECTED_FUNDING_COINS = meta["funding_coins"]
    con = sqlite3.connect(root / "ex_usdc_286_4h_volccyquote.sqlite")
    first = {k: int(t) for k, t in con.execute("SELECT inst_id, MIN(ts) FROM vol4h GROUP BY inst_id")}
    con.close()
    cut = int(dt.datetime(2023, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
    new = sorted(k for k, t in first.items() if t >= cut)
    m.EXPECTED_NEW_LISTING_COUNT = len(new); m.EXPECTED_MATURE_COUNT = len(first) - len(new)
    m.EXPECTED_NEW_LISTING_TABLE_SHA256 = hashlib.sha256("".join(f"{k}|{first[k]}\n" for k in new).encode()).hexdigest()
if __name__ == "__main__":
    root = Path(sys.argv[1]); out = Path(sys.argv[2]); extra = sys.argv[3:]
    m = load(); patch_synth(m, root)
    res = m.main(["--data-root", str(root), "--h14-csv", str(root / "h14_synth.csv"), "--btc-1d-csv", str(root / "btc_1d_synth.csv"), "--out", str(out)] + extra)
    print("SMOKE_OK", res.get("verdicts", res.get("mode")), res.get("gates_passed"), res.get("runtime_seconds"))
```

## smoke/run_smoke_h33_fwd_path.py
```python
"""Code-path smoke for the FORWARD window on SYNTHETIC data. The synthetic release ends before 2026-12-11, so this smoke moves
FWD_START_MS to 2026-10-01 (in the module object only) and passes a forward manifest with forward_end_entry_utc 2026-11-20 and no
overrides. It only proves that the FWD code path runs end to end (F1-F5, random p99, fill-selection control). Numbers meaningless."""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_smoke_h33 as S
root = Path(sys.argv[1]); out = Path(sys.argv[2])
m = S.load(); S.patch_synth(m, root)
m.FWD_START_MS = m._utc_ms(2026, 10, 1)
with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "fwd.json"; p.write_text(json.dumps({"forward_end_entry_utc": "2026-11-20", "overrides": {}, "note": "smoke"}))
    res = m.main(["--data-root", str(root), "--h14-csv", str(root / "h14_synth.csv"), "--btc-1d-csv", str(root / "btc_1d_synth.csv"),
                  "--out", str(out), "--forward-release-manifest", str(p)])
for b, v in res["books"].items():
    print("FWD_SMOKE", b, v["verdict"], v["forward"]["status"], v["forward"]["forward_trades"], v["forward"]["checks"])
print("FWD_SMOKE_OK", res["hashes"]["forward_release"]["status"])
```
