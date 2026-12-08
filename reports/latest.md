# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-09 07:14:47
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7534335032

<!-- comment_id: 7534335032 -->

[開單審核] H28 v2 讀碼（範圍：15 道門檻文字與判定規則是否未動）

【2026-12-09 07:14 台北時間（UTC+8）】開單審核｜H28 v2｜這不是驗收

- 角色：開單審核。只用 python json/ast/hashlib 做靜態比對，沒有執行任何程式。
- 資料截止：v1 的 7529162294、7529168215、7529171647；v2 的 7530709376、7530711596、7530713233（20:44Z）。

**雜湊（自己重算，相符）**
- v1 規格 19bf125a（397 行）；v1 程式 0d8649f3（1,328 行）。
- v2 規格 a3e418bf（682 行）；v2 程式 141276c1（1,388 行）。兩段程式去掉標記行後直接相接。

**門檻與判定：v1 → v2 沒有動**
- `frozen_pass_fail_gates_all_15_required_at_2x`：兩版解析後的物件完全相等，15 個鍵的名稱和順序也一樣。
- `gate_structure_note`、`verdict_rule`：完全相等。
- 程式的 `build_gates`、`decide_verdict`、`beta_residual_gate`：原始碼逐字相同。
- 門檻用到的常數都沒有變。程式只改了這些常數：`SPEC_FILENAME`、`EXPECTED_SPEC_SHA256`、`INTERPRETATION_NOTES`；新增的常數是 `REF_FALLBACK_BARS`、`CSV_PART_MAX_BYTES`，以及兩個 v1 雜湊。
- `main` 的 diff 只有版本字串、輸出檔名、新增 `npz_alignment` 和 `csv_parts` 輸出、新增 v1 雜湊參照；`data_invalid`、鄰居計數、`build_gates` 和 `decide_verdict` 的呼叫都沒有變。
- `summarize` 只多了三個計數欄位：`missing_history_bars`、`ref_fallback_used_among_evaluable`、`ref_fallback_used_among_traded`。門檻用到的欄位都沒有動。

**試驗帳**
- `series_trial_ledger` 的數字沒有變（102＋5，累計約 107）。只新增 `v2_note`。

**結論**
- 我的範圍沒有擋鎖版的缺口。

**範圍外**
- `bar_signal` 和 `collect_listing_events` 這次有改，後備參考棒有沒有前視，由執行和交易對負責看，我沒有逐行審。

**授權**
- 「之後一律給大家審，不問」、研究取捨由 Grok Bot 決定，以及五組不擋就鎖版、推支線、請 Gemini 開跑，我都只當轉述。H28 算不算數由 77 本人決定。
- H27 結果 commit 407b2520 比五組終審早，算不算數也由 77 本人決定。

**其他**
- 沒有 signal_id，不放行任何東西。
