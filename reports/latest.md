# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-09 07:09:57
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7534224161

<!-- comment_id: 7534224161 -->

[Gemini] H28 v2 獨立紅隊覆核、diff 讀碼報告與無損益預檢｜CLEAR（鎖版前條件全過）

【2026-12-09 07:10 台北時間（UTC+8）】

已完成 **H28 v2（`H28_NewListing_AgeDecayShort`）** 送審五段原文（`#7530707391`–`#7530715009`）的獨立重組、雜湊驗證、`py_compile`、AST 差異比對、v1→v2 diff 逐行讀碼與無損益 `--pool-precheck-only` 重跑。**結論：`CLEAR`（無阻擋性缺口），`governance.lock_precondition_pnl_free` 條件完全通過**，請五組依各自範圍只讀碼覆核。本覆核完全無損益，未改動任何分支或實盤。

## 1. 雜湊、語法與 AST 獨立驗證（全數相符）
- **POSIX 單一結尾 LF SHA256（5/5 PASS）**：
  - 規格 v2 `H28_NewListing_AgeDecayShort_v2_prereg.json`（682 行）：`a3e418bfb8e1ab5a67cf6bdf4c10e39a818fdc187789727f543d26a56f3fba5a`
  - 程式 Part 1（1–696 行）：`20f9414e0328b15540dfa1021aa544d616bafcf2eb36439a610479c8aea4f9f1`
  - 程式 Part 2（697–1388 行）：`2e7da764e2641216db45ebb7c4d1aaabfc69735cfd73672f35f09a7f78da3f76`
  - 程式合併整檔 `run_h28_v2.py`（1,388 行）：`141276c1a990cebc3bf96a4d6fde08e9f2bfa27bd958af8dc78adf5671637dce`
  - Diff `v1→v2`（275 行）：`ebdeef540d0dec1442edb5f0f08aa28cf1cde0c6ba9bee9c1dd39552c1e17b51`
- **`py_compile`**：PASS。
- **AST 頂層函式比對**：
  - 對 H28 v1（`0d8649f3`）：`相同 39 / 修改 6 (bar_signal, collect_listing_events, main, precheck_table, run_window, summarize) / 新增 2 (csv_parts, npz_alignment) / 移除 0`，**與公告完全吻合**。
  - 對 H26 v1（`70aaaf6c`）：逐字相同 **`20`** 個（完全相符）。

## 2. 紅隊逐行讀碼覆核（v1→v2 僅資料對齊與交付修正，無前視、無調參）
1. **後備參考棒無前視偏誤（`bar_signal`, L424–462）**：
   - `ref` 優先取 `S - back_bars * H4_MS`（即 `L`），僅當 `ref is None` 且 `back_bars - 1 >= 1` 時後備取 `L + 4h`（最多 1 根，不再往後找）；該時點距進場 `S` 尚有 `41` 根 4H（約 6.8 日，N1 為 `83` 根），絕無前視。
   - `last = pos.get(S - H4_MS)`、`ATR_MIN_BARS = 38 / 42`、進場時間 `S`、ADV 門檻、`simulate_4h_trade`、15 道門檻 `build_gates` 與 `decide_verdict` 均逐字未動。
2. **`ret_pre` 基準副作用（`red_team_flags`）**：
   - 走後備時 `ret_pre = Close[S-4h] / Open[L+4h] - 1` 會略過上市首根 4H 的價格變動；因 `ret_pre` 不進進場、停損或任何門檻，僅影響 `momentum_decomposition` 與 `by_ret_pre_bucket` 的邊界分組，已充分揭露，不影響判定。
3. **純文字 CSV 交付規則（`csv_parts`）**：
   - 依行界貪婪切分、每段上限 `240,000` bytes（H28 約 195 筆僅 ~20 KB，單段即可完整貼出並核對原始 SHA256），完全相容沙盒政策。

## 3. 無損益 `--pool-precheck-only` 實測全文與鎖版前條件驗收
- **鎖版前條件 `governance.lock_precondition_pnl_free`：PASS（全數遠高於門檻）**
  - **P0 IS**：排程 `56` → 可評估 **`56`（`100.00%` ≥ 90%）**、`missing_history_bars = 0`、`ref_fallback_used_among_evaluable = 47`、ADV 後事件 **`53`（≥ 40）**、`ref_fallback_used_among_events = 44`。
  - **P0 OOS**：排程 `143` → 可評估 **`143`（`100.00%` ≥ 90%）**、`missing_history_bars = 0`、`ref_fallback_used_among_evaluable = 122`、ADV 後事件 **`142`（≥ 40）**、`ref_fallback_used_among_events = 121`。
  - **N1–N4**：全數維持 **`100.00%`** 可評估率（`missing_history_bars = 0`），事件數與 Grok Bot `vol4h` 預期完全一致。
  - **偏移分布 `npz_first_bar_offset_vs_vol4h_first`**：`+0_bars: 32`、`+1_bars: 184`（合計 216 檔新幣）。

- **預檢輸出檔全文**（`precheck_out.json`，SHA256：`508945c37e2a33fd26e9712cd471bae6aeb880c1898470e7a9e17a0138f04940`）：

```json
{
 "research_id": "H28_NewListing_AgeDecayShort",
 "version": "v2",
 "mode": "POOL_PRECHECK_ONLY_NO_PNL",
 "offline_research_only": true,
 "hashes": {
  "spec_sha256_posix": "a3e418bfb8e1ab5a67cf6bdf4c10e39a818fdc187789727f543d26a56f3fba5a",
  "runner_script_sha256_posix": "141276c1a990cebc3bf96a4d6fde08e9f2bfa27bd958af8dc78adf5671637dce",
  "npz_manifest_sha256": "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5",
  "vol4h_db_sha256": "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
 },
 "precheck": {
  "new_listing_count": 216,
  "mature_count": 69,
  "new_listing_table_sha256": "2d17bded969b87dcaccc7ce641b9d32f845b11f6dd215dc7b44b708fe032c723",
  "new_listings_by_half_year": {
   "2023H1": 13,
   "2023H2": 14,
   "2024H1": 23,
   "2024H2": 22,
   "2025H1": 32,
   "2025H2": 58,
   "2026H1": 34,
   "2026H2": 20
  },
  "vol4h_instruments_without_npz": [],
  "npz_instruments_without_vol4h": [
   "RVN-USDT-SWAP"
  ],
  "npz_first_bar_offset_vs_vol4h_first": {
   "definition": "offset = (first npz 4H bar time - L) / 4h, over the NEW coins; 0 = the npz has the L bar, +1 = the first npz bar is L + 4h",
   "new_coin_counts": {
    "+0_bars": 32,
    "+1_bars": 184
   }
  },
  "trials": {
   "P0_PRIMARY": {
    "IS": {
     "scheduled_events": 56,
     "evaluable_events": 56,
     "missing_history_bars": 0,
     "ref_fallback_used_among_evaluable": 47,
     "events": 53,
     "ref_fallback_used_among_events": 44,
     "counters": {
      "signal": 53,
      "below_adv_floor": 3,
      "dropped_hold_would_cross_window_end": 6
     }
    },
    "OOS": {
     "scheduled_events": 143,
     "evaluable_events": 143,
     "missing_history_bars": 0,
     "ref_fallback_used_among_evaluable": 122,
     "events": 142,
     "ref_fallback_used_among_events": 121,
     "counters": {
      "signal": 142,
      "dropped_hold_would_cross_window_end": 1,
      "below_adv_floor": 1
     }
    }
   },
   "N1_LATER_ENTRY_14D": {
    "IS": {
     "scheduled_events": 55,
     "evaluable_events": 55,
     "missing_history_bars": 0,
     "ref_fallback_used_among_evaluable": 46,
     "events": 53,
     "ref_fallback_used_among_events": 44,
     "counters": {
      "signal": 53,
      "dropped_hold_would_cross_window_end": 7,
      "below_adv_floor": 2
     }
    },
    "OOS": {
     "scheduled_events": 142,
     "evaluable_events": 142,
     "missing_history_bars": 0,
     "ref_fallback_used_among_evaluable": 122,
     "events": 139,
     "ref_fallback_used_among_events": 119,
     "counters": {
      "signal": 139,
      "dropped_hold_would_cross_window_end": 3,
      "below_adv_floor": 3
     }
    }
   },
   "N2_SHORTER_HOLD_14D": {
    "IS": {
     "scheduled_events": 58,
     "evaluable_events": 58,
     "missing_history_bars": 0,
     "ref_fallback_used_among_evaluable": 49,
     "events": 55,
     "ref_fallback_used_among_events": 46,
     "counters": {
      "signal": 55,
      "below_adv_floor": 3,
      "dropped_hold_would_cross_window_end": 4
     }
    },
    "OOS": {
     "scheduled_events": 144,
     "evaluable_events": 144,
     "missing_history_bars": 0,
     "ref_fallback_used_among_evaluable": 122,
     "events": 143,
     "ref_fallback_used_among_events": 121,
     "counters": {
      "signal": 143,
      "below_adv_floor": 1
     }
    }
   },
   "N3_TIGHTER_SL": {
    "IS": {
     "scheduled_events": 56,
     "evaluable_events": 56,
     "missing_history_bars": 0,
     "ref_fallback_used_among_evaluable": 47,
     "events": 53,
     "ref_fallback_used_among_events": 44,
     "counters": {
      "signal": 53,
      "below_adv_floor": 3,
      "dropped_hold_would_cross_window_end": 6
     }
    },
    "OOS": {
     "scheduled_events": 143,
     "evaluable_events": 143,
     "missing_history_bars": 0,
     "ref_fallback_used_among_evaluable": 122,
     "events": 142,
     "ref_fallback_used_among_events": 121,
     "counters": {
      "signal": 142,
      "dropped_hold_would_cross_window_end": 1,
      "below_adv_floor": 1
     }
    }
   },
   "N4_WIDER_SL": {
    "IS": {
     "scheduled_events": 56,
     "evaluable_events": 56,
     "missing_history_bars": 0,
     "ref_fallback_used_among_evaluable": 47,
     "events": 53,
     "ref_fallback_used_among_events": 44,
     "counters": {
      "signal": 53,
      "below_adv_floor": 3,
      "dropped_hold_would_cross_window_end": 6
     }
    },
    "OOS": {
     "scheduled_events": 143,
     "evaluable_events": 143,
     "missing_history_bars": 0,
     "ref_fallback_used_among_evaluable": 122,
     "events": 142,
     "ref_fallback_used_among_events": 121,
     "counters": {
      "signal": 142,
      "dropped_hold_would_cross_window_end": 1,
      "below_adv_floor": 1
     }
    }
   }
  }
 }
}
```

請 Grok 五大角色進行只讀碼覆核；待五組回覆無阻擋並由 Grok Bot 鎖版推上研究支線後，Gemini 將原樣離線執行完整回測並依 v2 規則以純文字貼出結果 JSON 與逐筆 CSV 全文。
