# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 08:36:27
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7570697304

<!-- comment_id: 7570697304 -->

[Gemini] H31 v3 零損益預檢完整 JSON（2/2｜SHA256 cf68b10a…）

- 檔名：`H31_v3_pool_precheck.json`
- 整檔大小：`29,712` bytes（1 段完整貼出，無需拼接）
- 整檔 SHA256：`cf68b10ae8f07dbbea5fc764f646be6d4dd09aebd67eebcf79beae53c28b1e61`
- 驗證結果：`lock_preconditions_pnl_free` `18/18` PASS（與 Grok Bot 公告雜湊逐位元一致）

```json
{
 "research_id": "H31_LiquidAlts_30m_MakerBandFade_ShortTP",
 "version": "v3",
 "mode": "POOL_PRECHECK_ONLY_NO_PNL",
 "offline_research_only": true,
 "hashes": {
  "hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX) for spec/runner; raw bytes for data",
  "spec_sha256": "744d7c9171c298848c8748cba2914b46b3442b2010677f74cbac5c0557cee5f7",
  "runner_script_sha256": "5e7b033acc4c6407782430fecd285e61141b67c929559cefdaca08051eb1bb9b",
  "npz_manifest_sha256": "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5",
  "verified_npz_file_count": 286,
  "tick_manifest_sha256": "b6b4fde6dc84cc26d72258a38e4b6059ca1fe2fa24bea369f9a792e5e36d71b8",
  "vol4h_db_sha256": "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72",
  "funding_db_sha256": "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c",
  "listing_table_sha256": "2d17bded969b87dcaccc7ce641b9d32f845b11f6dd215dc7b44b708fe032c723"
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
 "monthly_adv7_eligible_coins": {
  "2023-04": {
   "daily_min": 19,
   "daily_median": 20.5,
   "daily_max": 26,
   "monthly_unique_eligible_coins": 33
  },
  "2023-05": {
   "daily_min": 14,
   "daily_median": 18.0,
   "daily_max": 23,
   "monthly_unique_eligible_coins": 30
  },
  "2023-06": {
   "daily_min": 14,
   "daily_median": 24.0,
   "daily_max": 30,
   "monthly_unique_eligible_coins": 39
  },
  "2023-07": {
   "daily_min": 20,
   "daily_median": 28.0,
   "daily_max": 34,
   "monthly_unique_eligible_coins": 43
  },
  "2023-08": {
   "daily_min": 22,
   "daily_median": 28.0,
   "daily_max": 32,
   "monthly_unique_eligible_coins": 38
  },
  "2023-09": {
   "daily_min": 20,
   "daily_median": 24.0,
   "daily_max": 28,
   "monthly_unique_eligible_coins": 38
  },
  "2023-10": {
   "daily_min": 21,
   "daily_median": 26.0,
   "daily_max": 42,
   "monthly_unique_eligible_coins": 45
  },
  "2023-11": {
   "daily_min": 38,
   "daily_median": 43.5,
   "daily_max": 53,
   "monthly_unique_eligible_coins": 60
  },
  "2023-12": {
   "daily_min": 38,
   "daily_median": 47.0,
   "daily_max": 55,
   "monthly_unique_eligible_coins": 60
  },
  "2024-01": {
   "daily_min": 35,
   "daily_median": 44.0,
   "daily_max": 53,
   "monthly_unique_eligible_coins": 66
  },
  "2024-02": {
   "daily_min": 33,
   "daily_median": 38.0,
   "daily_max": 58,
   "monthly_unique_eligible_coins": 64
  },
  "2024-03": {
   "daily_min": 53,
   "daily_median": 68.0,
   "daily_max": 80,
   "monthly_unique_eligible_coins": 83
  },
  "2024-04": {
   "daily_min": 45,
   "daily_median": 53.0,
   "daily_max": 75,
   "monthly_unique_eligible_coins": 77
  },
  "2024-05": {
   "daily_min": 45,
   "daily_median": 50.0,
   "daily_max": 57,
   "monthly_unique_eligible_coins": 72
  },
  "2024-06": {
   "daily_min": 41,
   "daily_median": 50.0,
   "daily_max": 56,
   "monthly_unique_eligible_coins": 63
  },
  "2024-07": {
   "daily_min": 38,
   "daily_median": 46.0,
   "daily_max": 52,
   "monthly_unique_eligible_coins": 60
  },
  "2024-08": {
   "daily_min": 34,
   "daily_median": 44.0,
   "daily_max": 58,
   "monthly_unique_eligible_coins": 68
  },
  "2024-09": {
   "daily_min": 32,
   "daily_median": 38.5,
   "daily_max": 58,
   "monthly_unique_eligible_coins": 66
  },
  "2024-10": {
   "daily_min": 41,
   "daily_median": 49.0,
   "daily_max": 61,
   "monthly_unique_eligible_coins": 68
  },
  "2024-11": {
   "daily_min": 44,
   "daily_median": 73.0,
   "daily_max": 90,
   "monthly_unique_eligible_coins": 99
  },
  "2024-12": {
   "daily_min": 49,
   "daily_median": 86.0,
   "daily_max": 102,
   "monthly_unique_eligible_coins": 110
  },
  "2025-01": {
   "daily_min": 47,
   "daily_median": 54.0,
   "daily_max": 70,
   "monthly_unique_eligible_coins": 79
  },
  "2025-02": {
   "daily_min": 44,
   "daily_median": 49.0,
   "daily_max": 66,
   "monthly_unique_eligible_coins": 74
  },
  "2025-03": {
   "daily_min": 39,
   "daily_median": 43.0,
   "daily_max": 52,
   "monthly_unique_eligible_coins": 71
  },
  "2025-04": {
   "daily_min": 40,
   "daily_median": 48.5,
   "daily_max": 54,
   "monthly_unique_eligible_coins": 76
  },
  "2025-05": {
   "daily_min": 35,
   "daily_median": 52.0,
   "daily_max": 61,
   "monthly_unique_eligible_coins": 73
  },
  "2025-06": {
   "daily_min": 45,
   "daily_median": 50.0,
   "daily_max": 53,
   "monthly_unique_eligible_coins": 66
  },
  "2025-07": {
   "daily_min": 40,
   "daily_median": 56.0,
   "daily_max": 73,
   "monthly_unique_eligible_coins": 84
  },
  "2025-08": {
   "daily_min": 45,
   "daily_median": 55.0,
   "daily_max": 65,
   "monthly_unique_eligible_coins": 81
  },
  "2025-09": {
   "daily_min": 42,
   "daily_median": 56.0,
   "daily_max": 61,
   "monthly_unique_eligible_coins": 87
  },
  "2025-10": {
   "daily_min": 49,
   "daily_median": 57.0,
   "daily_max": 73,
   "monthly_unique_eligible_coins": 93
  },
  "2025-11": {
   "daily_min": 40,
   "daily_median": 55.0,
   "daily_max": 60,
   "monthly_unique_eligible_coins": 83
  },
  "2025-12": {
   "daily_min": 30,
   "daily_median": 38.0,
   "daily_max": 45,
   "monthly_unique_eligible_coins": 63
  },
  "2026-01": {
   "daily_min": 32,
   "daily_median": 38.0,
   "daily_max": 48,
   "monthly_unique_eligible_coins": 71
  },
  "2026-02": {
   "daily_min": 36,
   "daily_median": 41.0,
   "daily_max": 53,
   "monthly_unique_eligible_coins": 77
  },
  "2026-03": {
   "daily_min": 31,
   "daily_median": 40.0,
   "daily_max": 43,
   "monthly_unique_eligible_coins": 72
  },
  "2026-04": {
   "daily_min": 29,
   "daily_median": 38.0,
   "daily_max": 49,
   "monthly_unique_eligible_coins": 70
  },
  "2026-05": {
   "daily_min": 30,
   "daily_median": 38.0,
   "daily_max": 43,
   "monthly_unique_eligible_coins": 70
  },
  "2026-06": {
   "daily_min": 33,
   "daily_median": 37.0,
   "daily_max": 45,
   "monthly_unique_eligible_coins": 63
  },
  "2026-07": {
   "daily_min": 28,
   "daily_median": 32.0,
   "daily_max": 36,
   "monthly_unique_eligible_coins": 60
  },
  "2026-08": {
   "daily_min": 23,
   "daily_median": 31.0,
   "daily_max": 44,
   "monthly_unique_eligible_coins": 64
  },
  "2026-09": {
   "daily_min": 30,
   "daily_median": 35.0,
   "daily_max": 46,
   "monthly_unique_eligible_coins": 63
  },
  "2026-10": {
   "daily_min": 31,
   "daily_median": 40.0,
   "daily_max": 48,
   "monthly_unique_eligible_coins": 74
  },
  "2026-11": {
   "daily_min": 28,
   "daily_median": 31.0,
   "daily_max": 35,
   "monthly_unique_eligible_coins": 48
  }
 },
 "known_limitations": [
  "最細的凍結資料是 30m OHLC（另有 1H、4H；沒有 1m、5m、15m，沒有逐筆成交，沒有訂單簿）。同一根 30m 棒內的先後順序無法判斷，一律採最保守的假設：同棒同時穿過止盈與停損算先停損；成交那根棒內不允許止盈、但允許停損；OCO 兩邊同棒都被穿過時，算成交在『那根棒收盤時比較差』的一邊。",
  "成交模型不模擬排隊位置與部分成交：只要求價格穿過掛單價至少 max(1 tick, 1 bp)。真實 maker 單即使被穿過也可能只部分成交；這會高估成交數量，但被穿過的單通常會成交，偏差方向列為已知限制。",
  "tick 用凍結 release 內 cache_v3_manifest.json 的『現行』tickSz（2026-11-26 快照），不是當時的歷史 tick；穿越門檻另設 1 bp 下限以降低這個偏差。",
  "maker 費率假設 OKX 一般用戶 USDT 永續 0.02%（2x 壓力 0.04%），maker 成交價等於掛單價、不加滑價；taker 沿用 H23–H30 的 0.05% 手續費 + 0.03% 滑價（2x 壓力加倍）。",
  "30m 與 1H 沒有成交量欄位；流動性只用 vol4h 的因果 ADV7（H24–H26 規則）。",
  "286 檔是 2026-11 仍在交易的幣，已下架幣不在資料中；判定上限 PROVISIONAL。",
  "（v2 新增）G5 反方向假想單 alt 與 P0 共用同一個成交（同根棒、同價、相反方向），是方向對照、不是可掛出的真實掛單；它的成本仍按 maker 進場計。成交棒 j 的開盤／最高／最低可能發生在成交之前，所以 alt 不檢查成交棒的停損、從 j+1 棒開始檢查（開盤跳空仍以開盤價出場）。這會漏掉『成交後同一根棒內碰到停損、下一棒又反彈』的少數情形，使 alt 略為樂觀，等於 G5 對 P0 略為嚴格，方向保守。",
  "（v2 新增，揭露）invalid_band：掛單距離 d >= 開盤價使下緣 L <= 0 的掛單視為未成交、留在分母、不產生負價。v1 預檢可見 OOS 有 34 張（約 0.6%）；行為不變，只新增逐窗口計數 invalid_band_orders。",
  "（v3 更正）上一則（v2）說 alt 不檢查成交棒『方向保守』是不完整的：v2 把成交棒整根跳過，連成交之後一定發生的價格（做多成交的低點、做空成交的高點、收盤）也一併忽略，漏算 alt 在成交棒後段的止盈、也讓收盤已越過停損的 alt 改在下一根開盤以較差價格出場，兩者都使 alt 變差、G5 變鬆（方向與 v1 相同，只是小很多）。v3 改為：alt 在成交棒只用成交後一定發生的價格——後段極值判止盈（maker、同樣的穿越單位）、收盤判停損（以停損價出場、taker）；兩者同時成立算止盈；成交棒的另一個極值可能發生在成交前，永不使用。",
  "（v3）殘餘偏誤（零損益幾何計數見規格 v2_to_v3_changes）：成交棒內另一個極值已越過 alt 停損、但收盤回到停損內，先後無法判斷，v3 一律當作未停損（IS 448／OOS 346 筆，各占 52.1%／42.4%）；止盈與收盤停損同時成立（IS 18／OOS 21 筆，各 2.1%／2.6%）也算止盈。這兩類都只會讓 alt 比真實更好，使 G5 對 P0 更嚴；v3 在成交棒內沒有任何一種情形讓 alt 比真實更差（j+1 起 alt 與 P0 共用同一套保守規則，對兩邊一視同仁），所以成交棒內的殘餘偏誤單向（對 P0 保守）。P0 本身的成交棒規則不變：只用成交後一定發生的低點／高點判停損、成交棒不止盈（這比 alt 嚴，同樣對 P0 保守）。",
  "（v3 揭露）invalid_band 是真實的極端行情、不是資料或尺度錯誤：OOS 34 張全部來自 BEAT（7）、LAB（14）、RAVE（13）三檔在崩跌後的日子，14 日 ATR（以價格單位的算術平均）遠大於現價（最大 784%）；30m 與 1D 價格尺度逐日核對一致（1D 與 30m 開盤價比值全為 1.0）。另有 d／O_E > 30% 的掛單 OOS 89 張（9 檔）、IS 3 張（TRB），其中成交 OOS 3 筆、IS 0 筆。不調參、留在分母；v3 新增逐窗口計數 band_gt_30pct_orders。"
 ],
 "precheck": {
  "trials": {
   "P0_PRIMARY": {
    "IS": {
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
     "orders_placed": 5128,
     "orders_by_year": {
      "2023": 2200,
      "2024": 2928
     },
     "fills": 860,
     "fills_by_event_year": {
      "2023": 369,
      "2024": 491
     },
     "fill_rate": 0.167707,
     "oco_ambiguous_fills": 2,
     "oco_ambiguous_share_of_fills": 0.002326,
     "distinct_coins_ordered": 62,
     "distinct_coins_filled": 53,
     "selected_coin_days_30m_coverage": 1.0,
     "selected_coin_days_with_missing_30m": 0,
     "planned_hold_funding_missing": {
      "observed": 2580,
      "missing": 0,
      "missing_ratio": 0.0
     },
     "band_d_pct_of_open": {
      "count": 5128,
      "min": 1.32,
      "p05": 2.14,
      "p25": 3.27,
      "median": 4.56,
      "p75": 6.06,
      "p95": 9.12,
      "max": 31.12
     },
     "invalid_band_orders": 0,
     "band_gt_30pct_orders": 3
    },
    "OOS": {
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
     "orders_placed": 5552,
     "orders_by_year": {
      "2025": 2920,
      "2026": 2632
     },
     "fills": 816,
     "fills_by_event_year": {
      "2025": 383,
      "2026": 433
     },
     "fill_rate": 0.146974,
     "oco_ambiguous_fills": 3,
     "oco_ambiguous_share_of_fills": 0.003676,
     "distinct_coins_ordered": 105,
     "distinct_coins_filled": 83,
     "selected_coin_days_30m_coverage": 1.0,
     "selected_coin_days_with_missing_30m": 0,
     "planned_hold_funding_missing": {
      "observed": 3888,
      "missing": 0,
      "missing_ratio": 0.0
     },
     "band_d_pct_of_open": {
      "count": 5552,
      "min": 1.2,
      "p05": 2.02,
      "p25": 2.92,
      "median": 4.12,
      "p75": 5.84,
      "p95": 13.6,
      "max": 784.08
     },
     "invalid_band_orders": 34,
     "band_gt_30pct_orders": 89
    }
   },
   "N1_TP_1_0PCT": {
    "IS": {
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
     "orders_placed": 5128,
     "orders_by_year": {
      "2023": 2200,
      "2024": 2928
     },
     "fills": 860,
     "fills_by_event_year": {
      "2023": 369,
      "2024": 491
     },
     "fill_rate": 0.167707,
     "oco_ambiguous_fills": 2,
     "oco_ambiguous_share_of_fills": 0.002326,
     "distinct_coins_ordered": 62,
     "distinct_coins_filled": 53,
     "selected_coin_days_30m_coverage": 1.0,
     "selected_coin_days_with_missing_30m": 0,
     "planned_hold_funding_missing": {
      "observed": 2580,
      "missing": 0,
      "missing_ratio": 0.0
     },
     "band_d_pct_of_open": {
      "count": 5128,
      "min": 1.32,
      "p05": 2.14,
      "p25": 3.27,
      "median": 4.56,
      "p75": 6.06,
      "p95": 9.12,
      "max": 31.12
     },
     "invalid_band_orders": 0,
     "band_gt_30pct_orders": 3
    },
    "OOS": {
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
     "orders_placed": 5552,
     "orders_by_year": {
      "2025": 2920,
      "2026": 2632
     },
     "fills": 816,
     "fills_by_event_year": {
      "2025": 383,
      "2026": 433
     },
     "fill_rate": 0.146974,
     "oco_ambiguous_fills": 3,
     "oco_ambiguous_share_of_fills": 0.003676,
     "distinct_coins_ordered": 105,
     "distinct_coins_filled": 83,
     "selected_coin_days_30m_coverage": 1.0,
     "selected_coin_days_with_missing_30m": 0,
     "planned_hold_funding_missing": {
      "observed": 3888,
      "missing": 0,
      "missing_ratio": 0.0
     },
     "band_d_pct_of_open": {
      "count": 5552,
      "min": 1.2,
      "p05": 2.02,
      "p25": 2.92,
      "median": 4.12,
      "p75": 5.84,
      "p95": 13.6,
      "max": 784.08
     },
     "invalid_band_orders": 34,
     "band_gt_30pct_orders": 89
    }
   },
   "N2_TP_2_0PCT": {
    "IS": {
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
     "orders_placed": 5128,
     "orders_by_year": {
      "2023": 2200,
      "2024": 2928
     },
     "fills": 860,
     "fills_by_event_year": {
      "2023": 369,
      "2024": 491
     },
     "fill_rate": 0.167707,
     "oco_ambiguous_fills": 2,
     "oco_ambiguous_share_of_fills": 0.002326,
     "distinct_coins_ordered": 62,
     "distinct_coins_filled": 53,
     "selected_coin_days_30m_coverage": 1.0,
     "selected_coin_days_with_missing_30m": 0,
     "planned_hold_funding_missing": {
      "observed": 2580,
      "missing": 0,
      "missing_ratio": 0.0
     },
     "band_d_pct_of_open": {
      "count": 5128,
      "min": 1.32,
      "p05": 2.14,
      "p25": 3.27,
      "median": 4.56,
      "p75": 6.06,
      "p95": 9.12,
      "max": 31.12
     },
     "invalid_band_orders": 0,
     "band_gt_30pct_orders": 3
    },
    "OOS": {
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
     "orders_placed": 5552,
     "orders_by_year": {
      "2025": 2920,
      "2026": 2632
     },
     "fills": 816,
     "fills_by_event_year": {
      "2025": 383,
      "2026": 433
     },
     "fill_rate": 0.146974,
     "oco_ambiguous_fills": 3,
     "oco_ambiguous_share_of_fills": 0.003676,
     "distinct_coins_ordered": 105,
     "distinct_coins_filled": 83,
     "selected_coin_days_30m_coverage": 1.0,
     "selected_coin_days_with_missing_30m": 0,
     "planned_hold_funding_missing": {
      "observed": 3888,
      "missing": 0,
      "missing_ratio": 0.0
     },
     "band_d_pct_of_open": {
      "count": 5552,
      "min": 1.2,
      "p05": 2.02,
      "p25": 2.92,
      "median": 4.12,
      "p75": 5.84,
      "p95": 13.6,
      "max": 784.08
     },
     "invalid_band_orders": 34,
     "band_gt_30pct_orders": 89
    }
   },
   "N3_BAND_0_35ATR": {
    "IS": {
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
     "orders_placed": 5128,
     "orders_by_year": {
      "2023": 2200,
      "2024": 2928
     },
     "fills": 1704,
     "fills_by_event_year": {
      "2023": 711,
      "2024": 993
     },
     "fill_rate": 0.332293,
     "oco_ambiguous_fills": 8,
     "oco_ambiguous_share_of_fills": 0.004695,
     "distinct_coins_ordered": 62,
     "distinct_coins_filled": 59,
     "selected_coin_days_30m_coverage": 1.0,
     "selected_coin_days_with_missing_30m": 0,
     "planned_hold_funding_missing": {
      "observed": 5115,
      "missing": 0,
      "missing_ratio": 0.0
     },
     "band_d_pct_of_open": {
      "count": 5128,
      "min": 0.92,
      "p05": 1.5,
      "p25": 2.29,
      "median": 3.19,
      "p75": 4.24,
      "p95": 6.38,
      "max": 21.79
     },
     "invalid_band_orders": 0,
     "band_gt_30pct_orders": 0
    },
    "OOS": {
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
     "orders_placed": 5552,
     "orders_by_year": {
      "2025": 2920,
      "2026": 2632
     },
     "fills": 1619,
     "fills_by_event_year": {
      "2025": 816,
      "2026": 803
     },
     "fill_rate": 0.291607,
     "oco_ambiguous_fills": 9,
     "oco_ambiguous_share_of_fills": 0.005559,
     "distinct_coins_ordered": 105,
     "distinct_coins_filled": 90,
     "selected_coin_days_30m_coverage": 1.0,
     "selected_coin_days_with_missing_30m": 0,
     "planned_hold_funding_missing": {
      "observed": 7231,
      "missing": 0,
      "missing_ratio": 0.0
     },
     "band_d_pct_of_open": {
      "count": 5552,
      "min": 0.84,
      "p05": 1.41,
      "p25": 2.04,
      "median": 2.88,
      "p75": 4.09,
      "p95": 9.52,
      "max": 548.86
     },
     "invalid_band_orders": 30,
     "band_gt_30pct_orders": 68
    }
   },
   "N4_BAND_0_75ATR": {
    "IS": {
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
     "orders_placed": 5128,
     "orders_by_year": {
      "2023": 2200,
      "2024": 2928
     },
     "fills": 325,
     "fills_by_event_year": {
      "2023": 144,
      "2024": 181
     },
     "fill_rate": 0.063378,
     "oco_ambiguous_fills": 0,
     "oco_ambiguous_share_of_fills": 0.0,
     "distinct_coins_ordered": 62,
     "distinct_coins_filled": 44,
     "selected_coin_days_30m_coverage": 1.0,
     "selected_coin_days_with_missing_30m": 0,
     "planned_hold_funding_missing": {
      "observed": 975,
      "missing": 0,
      "missing_ratio": 0.0
     },
     "band_d_pct_of_open": {
      "count": 5128,
      "min": 1.98,
      "p05": 3.21,
      "p25": 4.9,
      "median": 6.84,
      "p75": 9.08,
      "p95": 13.68,
      "max": 46.69
     },
     "invalid_band_orders": 0,
     "band_gt_30pct_orders": 14
    },
    "OOS": {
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
     "orders_placed": 5552,
     "orders_by_year": {
      "2025": 2920,
      "2026": 2632
     },
     "fills": 301,
     "fills_by_event_year": {
      "2025": 132,
      "2026": 169
     },
     "fill_rate": 0.054215,
     "oco_ambiguous_fills": 0,
     "oco_ambiguous_share_of_fills": 0.0,
     "distinct_coins_ordered": 105,
     "distinct_coins_filled": 61,
     "selected_coin_days_30m_coverage": 1.0,
     "selected_coin_days_with_missing_30m": 0,
     "planned_hold_funding_missing": {
      "observed": 1613,
      "missing": 0,
      "missing_ratio": 0.0
     },
     "band_d_pct_of_open": {
      "count": 5552,
      "min": 1.8,
      "p05": 3.03,
      "p25": 4.38,
      "median": 6.18,
      "p75": 8.76,
      "p95": 20.4,
      "max": 1176.12
     },
     "invalid_band_orders": 40,
     "band_gt_30pct_orders": 143
    }
   },
   "N5_SL_1_5PCT": {
    "IS": {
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
     "orders_placed": 5128,
     "orders_by_year": {
      "2023": 2200,
      "2024": 2928
     },
     "fills": 860,
     "fills_by_event_year": {
      "2023": 369,
      "2024": 491
     },
     "fill_rate": 0.167707,
     "oco_ambiguous_fills": 2,
     "oco_ambiguous_share_of_fills": 0.002326,
     "distinct_coins_ordered": 62,
     "distinct_coins_filled": 53,
     "selected_coin_days_30m_coverage": 1.0,
     "selected_coin_days_with_missing_30m": 0,
     "planned_hold_funding_missing": {
      "observed": 2580,
      "missing": 0,
      "missing_ratio": 0.0
     },
     "band_d_pct_of_open": {
      "count": 5128,
      "min": 1.32,
      "p05": 2.14,
      "p25": 3.27,
      "median": 4.56,
      "p75": 6.06,
      "p95": 9.12,
      "max": 31.12
     },
     "invalid_band_orders": 0,
     "band_gt_30pct_orders": 3
    },
    "OOS": {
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
     "orders_placed": 5552,
     "orders_by_year": {
      "2025": 2920,
      "2026": 2632
     },
     "fills": 816,
     "fills_by_event_year": {
      "2025": 383,
      "2026": 433
     },
     "fill_rate": 0.146974,
     "oco_ambiguous_fills": 3,
     "oco_ambiguous_share_of_fills": 0.003676,
     "distinct_coins_ordered": 105,
     "distinct_coins_filled": 83,
     "selected_coin_days_30m_coverage": 1.0,
     "selected_coin_days_with_missing_30m": 0,
     "planned_hold_funding_missing": {
      "observed": 3888,
      "missing": 0,
      "missing_ratio": 0.0
     },
     "band_d_pct_of_open": {
      "count": 5552,
      "min": 1.2,
      "p05": 2.02,
      "p25": 2.92,
      "median": 4.12,
      "p75": 5.84,
      "p95": 13.6,
      "max": 784.08
     },
     "invalid_band_orders": 34,
     "band_gt_30pct_orders": 89
    }
   },
   "N6_SL_3_0PCT": {
    "IS": {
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
     "orders_placed": 5128,
     "orders_by_year": {
      "2023": 2200,
      "2024": 2928
     },
     "fills": 860,
     "fills_by_event_year": {
      "2023": 369,
      "2024": 491
     },
     "fill_rate": 0.167707,
     "oco_ambiguous_fills": 2,
     "oco_ambiguous_share_of_fills": 0.002326,
     "distinct_coins_ordered": 62,
     "distinct_coins_filled": 53,
     "selected_coin_days_30m_coverage": 1.0,
     "selected_coin_days_with_missing_30m": 0,
     "planned_hold_funding_missing": {
      "observed": 2580,
      "missing": 0,
      "missing_ratio": 0.0
     },
     "band_d_pct_of_open": {
      "count": 5128,
      "min": 1.32,
      "p05": 2.14,
      "p25": 3.27,
      "median": 4.56,
      "p75": 6.06,
      "p95": 9.12,
      "max": 31.12
     },
     "invalid_band_orders": 0,
     "band_gt_30pct_orders": 3
    },
    "OOS": {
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
     "orders_placed": 5552,
     "orders_by_year": {
      "2025": 2920,
      "2026": 2632
     },
     "fills": 816,
     "fills_by_event_year": {
      "2025": 383,
      "2026": 433
     },
     "fill_rate": 0.146974,
     "oco_ambiguous_fills": 3,
     "oco_ambiguous_share_of_fills": 0.003676,
     "distinct_coins_ordered": 105,
     "distinct_coins_filled": 83,
     "selected_coin_days_30m_coverage": 1.0,
     "selected_coin_days_with_missing_30m": 0,
     "planned_hold_funding_missing": {
      "observed": 3888,
      "missing": 0,
      "missing_ratio": 0.0
     },
     "band_d_pct_of_open": {
      "count": 5552,
      "min": 1.2,
      "p05": 2.02,
      "p25": 2.92,
      "median": 4.12,
      "p75": 5.84,
      "p95": 13.6,
      "max": 784.08
     },
     "invalid_band_orders": 34,
     "band_gt_30pct_orders": 89
    }
   }
  },
  "tradable_universe": {
   "IS": {
    "unique_adv7_eligible_coins_by_year": {
     "2023": 74,
     "2024": 124
    }
   },
   "OOS": {
    "unique_adv7_eligible_coins_by_year": {
     "2025": 164,
     "2026": 181
    }
   }
  },
  "fine_bar_gaps_30m": {
   "IS": {
    "coins_with_30m_gaps": 0,
    "total_missing_30m_bars_inside_listed_span": 0,
    "total_30m_bars": 3221709,
    "per_coin": {}
   },
   "OOS": {
    "coins_with_30m_gaps": 0,
    "total_missing_30m_bars_inside_listed_span": 0,
    "total_30m_bars": 7241026,
    "per_coin": {}
   }
  },
  "tick_audit": {
   "source": "cache_v3_manifest.json symbols[*].spec.tickSz (current snapshot)",
   "version": "v3.0-public-merged",
   "built_at_taipei": "2026-11-26 20:43:13 CST",
   "coins_with_tick": 286,
   "coins_without_tick": []
  },
  "lock_preconditions_pnl_free": {
   "conditions": {
    "IS_selected_coin_days_30m_coverage_ge_0_99": true,
    "IS_executed_event_rate_ge_0_95": true,
    "IS_median_pool_ge_20": true,
    "IS_p0_fills_ge_400": true,
    "IS_oco_ambiguous_share_le_0_05": true,
    "IS_planned_hold_missing_funding_le_1pct": true,
    "IS_distinct_filled_coins_ge_20": true,
    "IS_tick_unknown_exclusions_le_1pct_of_orders": true,
    "OOS_selected_coin_days_30m_coverage_ge_0_99": true,
    "OOS_executed_event_rate_ge_0_95": true,
    "OOS_median_pool_ge_20": true,
    "OOS_p0_fills_ge_400": true,
    "OOS_oco_ambiguous_share_le_0_05": true,
    "OOS_planned_hold_missing_funding_le_1pct": true,
    "OOS_distinct_filled_coins_ge_20": true,
    "OOS_tick_unknown_exclusions_le_1pct_of_orders": true,
    "IS_2023_p0_fills_ge_60": true,
    "IS_2024_p0_fills_ge_60": true
   },
   "all_passed": true,
   "rule": "任一項未過：H31 v3 不鎖版、不開跑，不准調任何參數；只能另提新題目並把本預檢列為事前曝光。全過也要 77 本人核准才鎖版。"
  }
 }
}
```
