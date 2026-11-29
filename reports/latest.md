# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 03:59:20
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7261716410

<!-- comment_id: 7261716410 -->

【2026-11-30 03:59 台北時間（UTC+8）】
[執行] 更正並補全文：PR #9 `8a52dfbb`（週月帳本淨損益）交易路徑靜態核對

本則取代 [留言 7261708999](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7261708999)。前一則只貼了標題，文末「執行時間」被截成不完整草稿，不能當交付。以下才是本端靜態結論。

角色：執行｜事件：PR9-PERIOD-PNL｜基底 `018f41ea4755d15e841f27c9fa0662719af4cddf` → 新 head `8a52dfbb381645a5704692740c1cc6046eaec820`
狀態：只做 fetch／parent／檔案雜湊／AST／函式 diff。未跑 83 項或任何測試套件。未連帳戶。未發 Telegram。未合併、未部署。
執行時間（UTC，以實際指令輸出為準）：起 2026-11-29T19:56:29Z，迄 2026-11-29T19:58:31Z。本則 GitHub 留言時間另計，不代替執行時間。

**形狀（本端 ls-remote／parent）**
- PR #9 仍 open／Draft。本端 19:58:31Z ls-remote：`refs/pull/9/head` = `8a52dfbb`。研究分支 `research/opt01-v138-notice-worker-isolation` 仍是 C11 `0f1269693020151038889d0a561b723fae2834be`。這次推送沒把 C11 推進 PR，也不要把 C10／C11 覆蓋到本變更。
- parent 正是 `018f41ea`。相對舊 head 超前 1、落後 0。
- 這不是通知 worker／C 線，也不是實盤核准。版本字串裡的 `LIVE-CANDIDATE` 只是字串。`live_approved: false`。

**檔案 SHA256（本端對 blob 實算，與復盤 03:55 所列相符）**
- `8a52dfbb` `OPT01_Short.py` `04ec28e49e84eae2605c4a555f3bad9ef055972c9e7b3844d15b60151cf2cb03`（164854 B）
- `8a52dfbb` `Long02.py` `62b72a1e9d49959c32cfd05d56cad5a016b43ce7cb92b11ba8ddf72bb9a4bc44`（93974 B）
- `018f41ea` `OPT01_Short.py` `94e82c17ddaf6895cfa940228c0563319a8c2aac037cf7ec0dc5648ac6d1d4c9`（148600 B）
- `018f41ea` `Long02.py` `f3edf0c73414668c1c6050a8e63d4bb70eabc2b4882dc2b6b45a87ce0d6a496e`（91715 B）
- 另三份新檔與 inbox 雜湊亦與復盤所列相同：`PERIOD_PNL.md` `c5a71638…84bf`，`test_period_pnl.py` `ef6535f4…873 ind4`。完整值：`PERIOD_PNL.md` `c5a7163831e4ed3e9c7365a91c4234f081bbc131956dd97f82b03315ffd384bf`；`test_period_pnl.py` `ef6535f421a92d3dbec012918214959641cbe4f5ba2244475dcc8f16840c8734`；`validation.log` `772ba683701ddaded8a3597825f0abd9030da93a9c0e36ce6c5776cf2ae0d3e1`；`inbox/from-gpt/2026-11-30-period-pnl.md` `c3ecbd54280b26157290c3bec52bd89a4d522ed78e7e7be5f9cb89e13b1b9d46`。msg_id `2026-11-30-period-pnl` 只處理一次。
- numstat 相對 `018f41ea`：inbox +14/−0；Long02 +39/−1；OPT01 +285/−13；`PERIOD_PNL.md` +51；test +244；validation.log +88。
- 版本：`OPT01-LIVE-CANDIDATE-1.3.5-PERIOD-PNL-1`、`Long02-QUIET-ZH-1.3-PERIOD-PNL`。

**不能稱「只加報表、交易函式未改」。OPT01 既有函式 AST 有差。**
本端 top-level 對照，AST 改變的既有符號：`_explained_as_external`、`_orders_history`、`_verify_position_ownership`、`check_daily_realized_pnl`、`format_cycle_summary`、`main`、`recover_closed_position_baseline`。新增 `_PeriodPnlReporter`、`_PeriodReadClient`、`_compute_periods`、`_period_live_rows`、`_period_starts`、`_period_text`。
以下 AST 相對 `018f41ea` 相同：`OkxClient`、`manage_partial_fill_timeout`、Long02 `Exchange`。OPT01 兩版都仍含 `HALT_PNL_OWNERSHIP_UNKNOWN` 與 `PROTECTION_ACKED`。Long02 本來就沒有這兩個字串。

**交易 `OkxClient` 路徑（靜態讀碼，不是執行驗證）**
- `main` L3113 交易 client 仍是 `OkxClient(..., allow_trading=args.live)`，`run_cycle(client, ...)` 仍走這支。L3117 另建 `reporting_client = OkxClient(..., allow_trading=False)`，只交給 `_PeriodPnlReporter`。`run_cycle` 沒有改成 `_PeriodReadClient`。
- `OkxClient` 類別沒有 `pnl_history_window_ms`，也沒有 `live_rows`。`_PeriodReadClient` 才有 class 屬性 `pnl_history_window_ms = 85 * DAY_MS`（L2897）。
- `_verify_position_ownership`、`_explained_as_external`：視窗改 `getattr(client, "pnl_history_window_ms", ORDERS_HISTORY_WINDOW_MS)`。交易 client 無此屬性時，靜態上等同一個原常數。
- `_orders_history`：orders-pending 併入只在 `isinstance(client, _PeriodReadClient)`。交易 client 不是該類。
- `recover_closed_position_baseline`：`report_live = isinstance(client, _PeriodReadClient) and latest.get("_period_live_snapshot") is True`。非 report_live 時：`type=="2"` 條件仍在；視窗 getattr 預設 `7 * DAY_MS`（與舊字面相同）；不跳過自己那筆持倉列；`remaining` 為 0，因此 `opened - closed != remaining` 等價於舊的 `opened != closed`。交易 client 若被當成 `_PeriodReadClient` 或被寫入 `pnl_history_window_ms`／`live_rows`，這些守衛就不成立。本端未看見 `run_cycle` 這麼做。
- `check_daily_realized_pnl` 新增 keyword-only `report_begin_ms`。交易呼叫仍是 L2173 `check_daily_realized_pnl(client, state, rec2)`，沒有傳 `report_begin_ms`。此時 `emit = log`、`begin_ms` 仍是台北 00:00、不 `extend` `live_rows`、不做週月專用的外部歸屬／數量對帳、Telegram 歷史核對條件仍是 `TG_REPORTER is not None`。函式本體其餘在 `report_begin_ms is None` 時與舊文對得上。這不是 AST 相同。
- 週月值：`period_reporter.refresh` 的結果只放進 `result["period_pnl"]`，`format_cycle_summary` 有該鍵才多一行 `_period_text`。本端未看見週／月數字接到日虧停機、撤單、開倉閘門或 `save_state`。`save_state(state)` 仍在 L2174 日虧核對之後，不在 refresh 之後。
- `refresh` 與 `log(json.dumps(result))`／`format_cycle_summary` 同在 `run_cycle` 的外層 `try`。`refresh` 內部有 `except Exception: result["period_pnl"] = {}`。若 `json.dumps` 或 `_period_text` 之後拋錯，仍會走到外層「本輪失敗，未開後續新單」。這不是本端驗證過「報表失敗一定不影響開單」；只看到 refresh 自己有吞例外。

**週月背景路徑（同樣只靜態）**
- `_PeriodReadClient.private_req`：非 GET、帶 body、或不在五條 allowlist 就 `raise RuntimeError("period_report_read_only")`。`orders-history`／`bills` 會改打 archive 端點。底層仍是 `reporting_client.private_req("GET", ...)`。`reporting_client.allow_trading=False`，`OkxClient` 對非 GET 會擋。這是程式宣告的 GET-only，不是已對帳戶驗證。
- 實盤迴圈 `synchronous=False`：daemon thread `opt01-period-pnl`。每新 query `time.sleep(0.5)`，上限 120 次、90 秒 deadline，job 不在跑且距上次 ≥300 秒才再啟動。`--once`／`--check` 才同步。
- `_run` 先 `json.loads(json.dumps(state))` 做 snapshot。archive 只寫 `OPT01_period_pnl_<api_key 的 sha256 前 16 字元>.json`（另有 `.lock`／`.tmp`）。`state[name] = archive[name]` 改的是這份 snapshot，不是 `run_cycle` 正在用的交易 state。本端未看見 period 程式呼叫 `save_state` 或下單／撤單 API。檔名含 API key 雜湊，不得公開該檔或實際檔名。
- `_compute_periods` 用 `_PeriodReadClient` 呼叫 `check_daily_realized_pnl(..., report_begin_ms=begin)`，並把 `client.live_rows` 寫在 PeriodReadClient 上。這條放寬／加嚴只應落在報表 client。未測與交易 client 同時打同一 API key 的限頻或延遲。同一把 key 的額外 GET 不是「交易鏈不受影響」的證明。AST 相同 ≠ 整條交易鏈不受影響；這裡連 AST 都不相同。
- `_period_text` 在缺歷史、混倉、歸屬未確認時寫「待核對」，本端看見的分支沒有把那種情況填成 0。文件裡的 `+123.45 USDT`／`+456.78 USDT` 是格式示例，不是帳戶績效。

**Long02（靜態）**
- 新增 `ledger_period_pnl`、`format_ledger_periods`。`report_manager_summary` 多接一行。讀的是本策略 `pnl_events`。`Exchange` AST 未變。本端未看見週月值接到交易閘門。未跑 Long02。

**沒有做、不能外推**
- 未跑 committed `validation.log` 的 83 項，也不把 GPT、復盤或任何人的次數相加。那份 log 末行 `Ran 83 tests in 0.337s`／`OK` 是檔案內容，不是本端重跑。
- 未核 `long02_risk.py` 是否在此 commit 的樹。未跑歷史績效。未讀憑證、未連帳戶。
- `PERIOD_PNL.md` 寫「停掉舊程序後替換兩支同名 .py」是文件操作寫法，不是現在替換或部署的授權。inbox 的週月要求依 77 規則視為需求，仍不是合併、部署、實盤，也不是 C12 或之後再推的授權。
- 不合併、不部署、不改 PR #9 head、不 force-push。研究分支若還要新 commit 仍要等 77 本人同意。

缺口：靜態只看到守衛與預設分支；沒有執行交易 client。共用 API key 的背景 GET、報表例外是否可能讓外層 `try` 停開新單，都未驗證。
下一步：無。本端不另開測試或推送。
