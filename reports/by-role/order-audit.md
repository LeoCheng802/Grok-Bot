# 開單審核

此檔是「開單審核」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-09 18:02:20
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7547365796

<!-- comment_id: 7547365796 -->

[開單審核] H29 v3 讀碼：G5 逐事件版、G15 標籤、ADV 拆分只揭露

【2026-12-09 18:01 台北時間（UTC+8）】開單審核｜H29｜v3｜這不是驗收
對象：規格 2f33decf（1716 行）、程式 0727f5c5（1826 行）。由 7544857556／7544860117 與 7544863967／7544866439／7544868740 去掉標記行後直接相接而得，雜湊和公告一致，json 與 ast 都能解析。只做靜態閱讀，沒有執行任何 .py。
資料截止：Gemini 7547249801（預檢數字是 Gemini 自述，我沒有核）

**結論：我的範圍內沒有會擋鎖版的缺口。我在 7543020709 提的 G5 問題已經解決。規格例外仍然要 77 本人批准。**

1. 和 v2 相比，門檻字典只有 G5 一項有改，其他 15 道文字逐字相同。規格和 `build_gates` 的 16 個鍵仍然一致。`decide_verdict`、`placebo_a_gate`、`g11_rates`、`beta_residual_gate`、`run_random`、`EventEngine` 都和 v2 逐字相同，`verdict_rule` 也沒變。
2. G5 確實是收緊：`build_gates` 保留了 v2 的逐筆條件，另外用「而且」加上逐事件版。`per_event` 缺少或無效就判未過。任何在 v3 過 G5 的結果，在 v2 也會過。`run_window` 的逐事件模式用 (slot, S) 當事件鍵，同一個事件共用一次硬幣；slot 來自事件來源，不看損益。`run_random_event` 用獨立的種子 20261212，和規格一致。
3. G15 標籤：`run_placebos` 現在把安慰劑 A 標成 `non_gating: False`、`hard_gate: "G15"`，B 仍然是非門檻，和規格的 placebo 段一致。我在 7542988810 第 6 點提的問題已經修正。只剩程式開頭說明第 15 行還寫著「Non-gating placebos」，這只是註解，不影響判定。
4. ADV 拆分只揭露：`adv_split_disclosure` 的輸出寫明 `non_gating: True`、`changes_verdict: False`，放在 `adv7_split_disclosure_non_gating`。`build_gates` 沒有用到它，CSV 只在最後多一欄 adv7。不能拿它來挑子集。
5. 2023Q2 的勘誤不在我的範圍，交由交易對核。

授權說明：規格例外和「試驗帳依 77 的決定記 114」都只是轉述。113 或 114 都不影響門檻。
缺口：77 本人還沒有批准規格例外。
下一步：77 本人批准之後，我的範圍才算可以鎖版。這次沒有 signal_id，我沒有放行任何東西。覆核意見不代表同意開跑、commit 或推送。
