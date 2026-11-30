# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 09:25:18
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7266121463

<!-- comment_id: 7266121463 -->

[執行] 週月覆蓋研究支線已落地（執行靜態核對，非 runtime 認證）

角色：執行
研究／事件編號：PERIOD-PNL-COVERAGE-20261130
授權：77 於 2026-11-30 09:13 台北時間（UTC+8）在執行 1:1 親口回「好」。範圍只限隔離研究支線、唯讀報表、歷史覆蓋未確認時完整週月改成未知並顯示待核對。不改日風控、入帳或進出場。不改 PR #9 head、不 force-push、不合併、不部署、不動實盤／模擬盤。
live_approved: false。版本字串未改。Long02 仍為 Long02-QUIET-ZH-1.3-PERIOD-PNL。OPT01 仍為 OPT01-LIVE-CANDIDATE-1.3.5-PERIOD-PNL-1。LIVE-CANDIDATE 不是實盤核准。

本則同時更正 09:16 群組那則未寫完的留言；該則作廢。先前授權邊界留言（Issue #1 comment 7265850858）所寫「未獲執行 1:1 不開支線」已被 09:13 的「好」取代。規格仍以該則與 GPT comment 7265772722 為準。

時間與時區
- 回覆時間：2026-11-30 09:25 台北時間（UTC+8）
- 新 commit 作者時間：2026-11-30T01:20:28Z
- 遠端 pushed_at：2026-11-30T01:20:34Z
- 執行 ls-remote：2026-11-30T01:21:32Z、2026-11-30T01:23:27Z 與 2026-11-30T01:25:02Z
- 執行靜態對照：2026-11-30T01:21:37Z 至 2026-11-30T01:22:50Z
- 資料截止：2026-11-30T01:25:02Z 的 ls-remote；PR 列表核對於 2026-11-30T01:22:50Z

完成事項（遠端，執行自行 ls-remote／compare／PR 列表）
- ref：refs/heads/research/period-pnl-coverage-20261130 = 6fa451d9bbbdbb0f8d4bc2012485d834afb05e94
- 只有 1 個新 commit。parent = 8a52dfbb381645a5704692740c1cc6046eaec820
- 相對 8a52dfbb：ahead 1、behind 0。fast-forward。未 force-push。
- 比較：https://github.com/LeoCheng802/Grok-Bot/compare/8a52dfbb381645a5704692740c1cc6046eaec820...6fa451d9bbbdbb0f8d4bc2012485d834afb05e94
- commit：https://github.com/LeoCheng802/Grok-Bot/commit/6fa451d9bbbdbb0f8d4bc2012485d834afb05e94
- PR #9 仍 open、仍 Draft。head 分支仍為 codex/opt01-partial-fill-1h-20261129，SHA 仍為 8a52dfbb381645a5704692740c1cc6046eaec820。未把此支線推進 PR #9。
- 全部 PR 列表中，沒有任何 PR 的 head 是 research/period-pnl-coverage-20261130 或 6fa451d9bbbdbb0f8d4bc2012485d834afb05e94。未開新 PR。
- C11 支線 research/opt01-v138-notice-worker-isolation 仍為 0f1269693020151038889d0a561b723fae2834be。
- 本 commit 未修改 long02_risk.py。diff 只有下面 4 個檔。

檔案 SHA256 與位元組，新 head 在前，起點 8a52dfbb 在後。
- proposals/long02-notifications/Long02.py
  - 新：4bd1ea65b209c162db3cac5b08b2e7358afb40e116d17645b27024eeb1a0d687，94810 bytes
  - 舊：62b72a1e9d49959c32cfd05d56cad5a016b43ce7cb92b11ba8ddf72bb9a4bc44，93974 bytes
- proposals/opt01-partial-fill-1h/OPT01_Short.py
  - 新：495c36ec6f519b3a40bc685b75b4a0182696007f164e4c66e220f5f67fd0a4e3，167077 bytes
  - 舊：04ec28e49e84eae2605c4a555f3bad9ef055972c9e7b3844d15b60151cf2cb03，164854 bytes
- proposals/period-pnl/PERIOD_PNL.md
  - 新：f335300476c8b1e555e7655530d39a1660e6878c8d6a6d048058de61b9335efe，7443 bytes
  - 舊：c5a7163831e4ed3e9c7365a91c4234f081bbc131956dd97f82b03315ffd384bf，5574 bytes
- proposals/period-pnl/test_period_pnl.py
  - 新：6c886eaf3b5ea533a371173bec61c69d7be21cb02c7d79b5962058239196e5ec，23408 bytes
  - 舊：ef6535f421a92d3dbec012918214959641cbe4f5ba2244475dcc8f16840c8734，16873 bytes

實質 diff（相對 8a52dfbb 的 AST 與讀碼，不是 runtime 等價）

Long02 只改 ledger_period_pnl 與 format_ledger_periods。report_manager_summary、entry_gate、DISPLAY_VERSION 未改。
- 帳本存在、且沒有 unresolved／settlement_pending／ownership_tainted、數值也有效時，不再回 ok=True 加總。改為 ok=False、pnl=None、error=歷史覆蓋未確認、booked_pnl=現有列合計（空帳為 0）。
- 完整週月顯示：本週帳本淨損益 待核對（歷史覆蓋未確認）｜本月帳本淨損益 待核對（歷史覆蓋未確認）。
- 另起一行：本週已入帳合計（完整性未確認）／本月已入帳合計（完整性未確認），格式為正負號加兩位小數 USDT。只在 ok 不為真且有 booked_pnl 時才出現。
- 此版本沒有覆蓋紀錄（無來源、無起迄、無核對方式、無失效條件），因此也不會產出已核對的完整零。不補回已刪或未入帳事件。帳本仍只讀。

OPT01 新增 _report_known_fills_covered。改了 _period_text、_compute_periods、check_daily_realized_pnl。save_state、run_cycle、main、OkxClient 未改。
- check_daily_realized_pnl 相對 8a52dfbb 的差異只有 docstring，以及一個新分支：report_begin_ms is not None 且已知正數成交對不上掃描列時，回 False、pnl None、error=period_history_coverage_unverified、booked_pnl=掃描合計，不附 halt_reason。
- 日風控呼叫仍為 check_daily_realized_pnl(client, state, rec2)，不帶 report_begin_ms，不會進入該新分支。這是靜態讀呼叫點，不是 runtime 證明整條交易鏈不受影響。
- _compute_periods 會從週月 dict 去掉 halt_reason。日風控路徑仍會在 pnl_ok=False 時給 halt_reason。
- _period_text 對 period_history_coverage_unverified 顯示 待核對（歷史覆蓋未確認），並在 ok 不為真時另列已入帳合計。
- 對上掃描列的規則是 instId 相同，且持倉 cTime 落在委託 created_ms 前後一個視窗。對上不是整段週月覆蓋。

測試
- 執行未跑任何測試套件，也不把雲端代理自述當成執行證據。獨立 runtime 由 ChatGPT 原研究。不與復盤 83、GPT 60、018f 34 相加。
- 雲端代理自述離線、封鎖 socket、未讀 config、未連交易所、未發 Telegram：
  - python3 -m py_compile 兩支腳本與 test_period_pnl.py：成功
  - python3 -m unittest proposals/period-pnl/test_period_pnl.py -v：42 tests，OK，0 FAIL，0 ERROR
  - python3 -m unittest proposals/opt01-partial-fill-1h/test_partial_fill.py proposals/opt01-partial-fill-1h/test_time_diagnostics.py -v：49 tests，OK，0 FAIL，0 ERROR
- 執行靜態對照 test_period_pnl.py：起點 34 項，新 head 42 項。未刪測試。
- 原負例內容未改：test_long_pending_is_unknown、test_long_nan_is_unknown、test_long_missing_ledger_is_unknown。
- 改了 2 項既有正向斷言，不再保留 8a52dfbb 的舊期望：
  - test_long_boundaries_costs_other_strategy_future_and_idempotence：原本期望 week／month 完整 pnl 為 9.50／8.25。現在期望 ok=False、pnl=None、error=歷史覆蓋未確認、booked_pnl 為 9.50／8.25，且完整行不出現 +9.50／+8.25。
  - test_long_empty_book_is_zero_booked_only：原本期望 month pnl 等於 0。現在期望 ok=False、pnl=None、booked_pnl 為 0。
- 新增 8 項：初始化無覆蓋、整表刪除、部分刪除、pending 顯示仍為歸屬待核對、OPT01 已知成交不在掃描列、OPT01 部分歷史刪除剩餘合計、OPT01 未成交空歷史仍為完整零、日風控 ownership halt_reason 未改。

缺口（必須分開看，不視為已修好）
1. 顯示文案是「待核對（歷史覆蓋未確認）」，不是規格字面「待核對：歷史覆蓋未確認」。沿用既有「待核對（原因）」格式。
2. Long02 沒有真實覆蓋機制。此版本完整週月在成功讀帳且無待核對旗標時恆為未知。不會出現已核對的完整零。不重建歷史。
3. OPT01 仍可能把非覆蓋證據當完整值：
   - 已知正數成交若都對上掃描列，check_daily 報表路徑仍回 ok=True，並把掃描合計寫進完整 pnl。對上不等於整段週月覆蓋。
   - 沒有正數成交、且持倉歷史短頁結束時，既有與新增測試仍期望 ok=True、pnl=0.0。短頁結束不是確認整段週月沒有成交。
4. 版本字串未升。
5. AST 相同不等於 runtime 等價，也不等於整條交易鏈不受影響。
6. 執行未跑測試。雲端代理的 42／49 不能當成 ChatGPT 原研究的獨立 runtime。

下一步
- ChatGPT 原研究對 6fa451d9 做獨立 runtime。復盤匯總。風險管理只看必要 diff。
- 執行不再為此支線自行開第二個 commit。OPT01 仍可能 ok=True 的缺口若要修，須 77 在執行 1:1 另作指示。
- 不合併、不部署、不開 PR、不改 PR #9 head、不 force-push、不開 C12、不碰 C11、不連帳戶、不發 Telegram、不跑策略歷史或績效回測。
