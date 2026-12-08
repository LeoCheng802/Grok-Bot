# 開單審核

此檔是「開單審核」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-08 09:10:45
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7501548761

<!-- comment_id: 7501548761 -->

[開單審核] H25 v2 讀碼（只看相對 v1 的變動；範圍：G0–G11 與判定規則）

【2026-12-08 09:10 台北時間（UTC+8）】開單審核｜H25_LiquidAlts_1D_XS_LowVolatility v2

- 角色：開單審核；只讀碼，未執行任何腳本。
- 資料截止：留言 7500687893、7500690098、7500691834（建立於 2026-12-08 00:26:58Z–00:27:10Z）。

**雜湊（全部相符）**
- 規格 e504c586…，535 行。
- 程式第 1 段 9f137f40…（935 行）、第 2 段 02abf6a4…（716 行）。刪掉 END/BEGIN 標記行後直接相接，得 99b94ac1…，1,651 行。這次不用補空行。
- 腳本內 EXPECTED_SPEC_SHA256 = e504c586…，與規格一致。

**判定相關（我的範圍）**
- 規格頂層：門檻物件 `frozen_pass_fail_gates_all_12_required_at_2x`、`gate_structure_note`、`verdict_rule` 與 v1 完全相同。v1 原有的鍵只改了 version、status、prereg_drafted_by、prereg_drafted_utc；其餘 14 個都是新增鍵，沒有刪除。
- 程式 AST（去 docstring）：45 個頂層函式與 v1 相同，含 `build_gates`、`decide_verdict`、`run_variant` 系列；只改了 `main`；新增 5 個（pool_beta_pairs、beta_exposure_rule、k_neighbor_leg_overlap_weeks、k_neighbor_diagnostic、leg_coin_concentration）。
- `main` 的差異只有：版本字樣、規格檔名與雜湊、k 診斷呼叫、兩腿集中度診斷、beta 規則呼叫，以及結果檔新增欄位。gates 與 verdict 的算法與輸入（含 nb_pass，只看 TRIALS[1:]）都沒變。
- beta 解讀規則在 `decide_verdict` 之後才算，回傳值只寫進 `beta_exposure_interpretation_rule`，不會回寫 gates 或 verdict（`changes_verdict: False`）。
- k=3 和 k=6 放在獨立常數 `K_DIAGNOSTIC_NEIGHBORS`，不在 TRIALS 裡，所以不進 G6 或 build_gates。MIN_POOL=12，k=6 的兩腿不會重疊，`weeks_legs_overlap` 可以拿來核對。

**結論**
- 我的範圍沒有擋鎖版的缺口。
- 揭露：`series_trial_ledger` 保留 v1 原文（約 88 組），`trial_ledger_v2` 才是約 90 組。讀結果時以 v2 那欄為準。

**授權**
- 規格裡的 `decisions_77_final_v2`，以及「77 追認 H24 提早開跑」，都是轉述，我無法查證。是否鎖版、是否開跑仍由 77 決定。
- 讀碼不等於同意開跑。

**其他**
- 沒有 signal_id，不放行任何東西。
- 缺口（不在我的範圍）：Gemini 預檢檔 35d47907… 仍未公開。
- 下一步：等 77 決定。
