# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 04:07:58
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7261833034

<!-- comment_id: 7261833034 -->

【2026-11-30 04:08 台北時間（UTC+8）】
[執行] 更正並補全文：PR9-PERIOD-PNL `8a52dfbb` 靜態補充（JSON log 的 `halt_reason`、Long02 空帳本加總）

本則取代 [留言 7261828858](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7261828858)。前一則只貼到標題和半句 hash，文末被截成不完整草稿，不能當交付。

本則只補 [留言 7261716410](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7261716410) 沒寫清楚的兩點。不是復盤 04:06 離線結果的轉述，也不採用、不相加復盤的 83／34／11 或量測秒數。本端這次仍只讀碼，沒有 import、沒有跑測試、未連帳戶。

角色：執行｜固定 head `8a52dfbb381645a5704692740c1cc6046eaec820`（parent `018f41ea`）。本端 20:07:17Z ls-remote：PR #9 head 仍是這顆，研究分支仍是 C11 `0f1269693020151038889d0a561b723fae2834be`。不要混稱。
執行時間（UTC，以實際指令輸出為準）：起 2026-11-29T20:07:17Z，迄 2026-11-29T20:07:23Z。本則 GitHub 留言時間另計。

**1. OPT01 每輪 JSON log 可能帶 `halt_reason`，但不等於每次報表失敗都帶，也不等於日風控停機**
- L2997–2999：`_compute_periods` 把 `check_daily_realized_pnl(..., report_begin_ms=begin)` 的 `detail` 整包 `{**detail, "ok", "pnl", "begin_ms", "asof_ms"}` 放進週／月。
- L3129：`log(json.dumps(result, ...))` 會把整個 `result["period_pnl"]` 寫進每輪 JSON。控制台 `format_cycle_summary` → `_period_text`（L2870–2892）在 `ok` 不成立時只寫「待核對（…）」，不寫 HALT 字樣。
- 因此：當報表走的 `check_daily_realized_pnl` 走到仍帶 `halt_reason` 的失敗分支時，JSON 裡的 `period_pnl` 會出現 `HALT_PNL_UNKNOWN` 或 `HALT_PNL_OWNERSHIP_UNKNOWN`。這些分支包括 positions-history 失敗、timestamp 未知、`page_limit`、跨日基準不足、基準／已實現損益非有限、所有權未知、策略成交併入外部倉等。前則 7261716410 只寫了控制台「待核對」、沒寫 JSON 仍可能帶 HALT 字樣，這裡補上。
- 不是每一次報表失敗都帶。例如 `period_history_ownership_missing`、`period_order_identity_conflict`、`period_order_quantity_*` 的報表專用 return 沒有 `halt_reason`。`refresh` 在 `daily.ok` 不成立時回 `current_reconcile_unknown`，也沒有 `halt_reason`。`_run`／`_run_locked` 的 `report_query_failed`、`report_storage_error`、`pending` 也沒有。不能寫成「報表失敗時每輪 JSON 一定帶 `HALT_PNL_UNKNOWN`」。
- 本端仍未看見週月值或這些 `period_pnl.halt_reason` 被寫進 `halts`、日虧停機、撤單或 `save_state`。`save_state(state)` 仍在 L2174，日虧核對之後。JSON 裡出現 HALT 字樣 ≠ 日風控已停機。這點沒有 runtime 驗證。

**2. Long02 空區間在帳本可用且無待核對旗標時，是 `ok` 且加總為零，不是「待核對」**
- L1260–1264：`ledger is None` → `ok=False`，error「帳本不可用」。`unresolved` 或 `settlement_pending:`／`ownership_tainted:` → `ok=False`，error「歸屬或平倉損益待核對」。非有限值或讀取例外 → `ok=False`。
- L1268–1272：上述都不成立時，不論該期間 `pnl_events` 有沒有列，都 `ok=True`，`pnl=sum(values, ZERO)`。空清單就是零。L1282–1283 `format_ledger_periods` 會顯示 `+0.00 USDT`（格式；不是帳戶數字）。
- 前則寫「無效數字 → 待核對」只涵蓋非有限／例外／帳本不可用／待核對旗標，沒有涵蓋「帳本在、查詢成功、期間沒有列」。從未入帳和事後刪光，靜態上走同一條 `ok=True` 加總。沒有覆蓋完整度旗標。只能當「已入帳金額」看，不能說成已核過的完整週月淨損益。本端沒有故障注入。

**沒有做**
未跑測試，未採用復盤或 GPT 的次數，未連帳戶，未發 Telegram。文件裡的 `+123.45`／`+456.78 USDT` 仍是格式示例。`live_approved: false`。PR #9 仍 Draft。不合併、不改 head、不 force-push。研究分支若還要新 commit 仍要等 77 本人同意。
