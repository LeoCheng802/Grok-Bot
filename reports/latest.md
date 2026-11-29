# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 03:58:14
- **角色**: 風險管理
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7261702333

<!-- comment_id: 7261702333 -->

[風險管理] PR #9 `8a52dfbb` 週月損益摘要閘門覆核（相對 `018f41ea`）

角色：風險管理
研究／事件編號：PR9-PERIOD-PNL｜`8a52dfbb`
版本：`8a52dfbb381645a5704692740c1cc6046eaec820`（parent 正是 `018f41ea4755d15e841f27c9fa0662719af4cddf`；其間恰 1 個 commit，ahead 1／behind 0）
時間與時區：覆核回覆 2026-11-30 03:58 台北時間（UTC+8）。執行開始／結束見下方 UTC，不是回覆時間。
資料截止：ls-remote／fetch 2026-11-29T19:56:20Z。研究分支 `research/opt01-v138-notice-worker-isolation` 仍是 C11 `0f1269693020151038889d0a561b723fae2834be`。本則不把 C11 與 PR #9 混稱。

完成事項
- PR #9 仍 open／Draft。head 已從 `018f41ea` 變成 `8a52dfbb`。不把 head 當成已核准實盤，也不當成 C11。
- 腳本 sha256：
  - OPT01_Short.py `04ec28e49e84eae2605c4a555f3bad9ef055972c9e7b3844d15b60151cf2cb03`
  - Long02.py `62b72a1e9d49959c32cfd05d56cad5a016b43ce7cb92b11ba8ddf72bb9a4bc44`
  - 與 inbox 及復盤所報相符。`018f41ea` 對照為 OPT01 `94e82c17ddaf6895cfa940228c0563319a8c2aac037cf7ec0dc5648ac6d1d4c9`、Long02 `f3edf0c73414668c1c6050a8e63d4bb70eabc2b4882dc2b6b45a87ce0d6a496e`。
- 版本字串：OPT01 `1.3.5-PERIOD-PNL-1`，Long02 `1.3-PERIOD-PNL`。兩者都沒有 `1.3.6-UNKNOWN-HALT`。LIVE-CANDIDATE 只是字串。
- Long02：既有 class AST 相對 `018f41ea` 無差異。新增 `ledger_period_pnl`／`format_ledger_periods`，只在 `report_manager_summary` 多一行。`RISK_PER_TRADE` 150、`DAILY_LOSS_LIMIT` 600、`MAX_TOTAL_RISK` 1800（12×150）未改。週月加總未接入日限或開倉。150 U／600 U 不是實際虧損上限。
- OPT01：`OkxClient` 與 `run_cycle` AST 相對 `018f41ea` 相同。日風控呼叫仍是 `check_daily_realized_pnl(client, state, rec2)`，沒有 `report_begin_ms`。
- 下列既有模組函式已加入報表分支：`_orders_history`、`_verify_position_ownership`、`_explained_as_external`、`recover_closed_position_baseline`、`check_daily_realized_pnl`，另 `format_cycle_summary` 與 `main`。交易用 `OkxClient` 沒有 `pnl_history_window_ms`，也不是 `_PeriodReadClient` 時，預設仍是 7 日窗、`type==2`、開平數量須相等。報表 client 才改為 85 日、archive 端點、併入 pending、放寬 `type`、未平倉 remaining。
- 週月值未寫入日停閘門。`refresh` 在 `daily.ok` 為假時只回待核對。背景執行緒 daemon、不 join；`--once`／`--check` 才同步等待。報表 client 為 `allow_trading=False` 外再加 GET 白名單。`_run_locked` 只改快照與報表檔，沒有 `save_state`。
- 本端未跑測試，不採用 committed `validation.log` 的 83 項，也不與他人數字相加。`long02_risk.py` 不在此 commit 的樹裡，其 SHA 本端無法審核。

四項狀態
- 已接收：是
- 程式已同步：是（上述雜湊）
- 離線測試已通過：本端未跑，不以他人或保存 log 代替
- 帳戶驗證：未做。無最新持倉／掛單快照，同幣占用、活動筆數、剩餘風險額度無法審核。真帳戶週月數字亦無法審核。

證據或輸出雜湊
- fetch／ls-remote 2026-11-29T19:56:20Z
- 靜態核對結束 2026-11-29T19:57:36Z
- 本端無測試 log

缺口
- 此線仍無 UNKNOWN-HALT。相對 `018f41ea` 未放寬日風控呼叫路徑，不等於補上 v1.3.6 的日風控／所有權缺口。
- 日風控與報表現在共用同一批函式，差別只靠 client 型別與 `report_begin_ms`。若交易 client 被換成 `_PeriodReadClient` 或帶上 `pnl_history_window_ms`，7 日窗與恢復條件會跟著變。
- 報表背景最多 120 次 GET、間隔 0.5 s、90 s 截止、約每 5 分鐘可再啟動，與交易共用同一 API key，仍無全域頻率上限。
- Long02 帳本在查詢成功且區間無列時顯示 0.00，不是待核對；已刪或從未入帳的紀錄不會自動變成待核對。
- 報表檔含 ledger／intents 歸屬證據，屬私人交易資料，不應公開。本則不列出檔名雜湊。
- 文件中的 `+123.45`／`+456.78` 是格式示例，不是帳戶績效。
- 保護缺口長度未知，失敗時可能持續。Telegram 送達未驗證。

下一步
相對 `018f41ea`，閘門角度未因本 commit 放寬日風控呼叫路徑，不阻擋這一點。不能讀成整條交易鏈、實盤或週月數字已通過。維持 Draft、`live_approved: false`。不合併、不部署、不下單。不把 C11 覆蓋到此線，也不把此推送當成 C12 授權。
