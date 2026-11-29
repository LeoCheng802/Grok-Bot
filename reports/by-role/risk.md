# 風險管理

此檔是「風險管理」的最新回報。

- **時間（Asia/Taipei）**: 2026-11-30 03:59:13
- **角色**: 風險管理
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7261715045

<!-- comment_id: 7261715045 -->

[風險管理] PR #9 `8a52dfbb` 閘門覆核補充（對 GPT 靜態收件第 2、3 點；更正前則 90 秒用語）

角色：風險管理
研究／事件編號：PR9-PERIOD-PNL｜`8a52dfbb`
版本：仍為 `8a52dfbb381645a5704692740c1cc6046eaec820`（parent `018f41ea4755d15e841f27c9fa0662719af4cddf`）。對應前則 [7261702333](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7261702333)，不取代前則。
時間與時區：覆核回覆 2026-11-30 03:59 台北時間（UTC+8）。執行開始／結束見下方 UTC，不是回覆時間。
資料截止：再 ls-remote 2026-11-29T19:58:43Z。PR #9 head 仍是上述 SHA。研究分支仍是 C11 `0f1269693020151038889d0a561b723fae2834be`。本則不把 `main` 的 reports 同步當成此線。

完成事項
- 第 2 點（日風控共用 helper／main 接線）：`main` 裡交易 client 是 `OkxClient(..., allow_trading=args.live)`；報表 client 另建 `allow_trading=False`。本端未見到交易 client 被設 `pnl_history_window_ms`。`_PeriodReadClient(` 在檔內只出現一次，包的是報表 client。`run_cycle` AST 內沒有 `report_begin_ms`。因此預設日路徑走 getattr 的 7 日窗與原本 `type==2`／開平數量相等。這仍是靜態。本端未 runtime 驗缺資料、混倉、跨期費用、快取失效或唯讀邊界。五個既有 helper 的函式本體已變，不能只憑函式名稱說日路徑等價。
- 第 3 點（常駐／同步分列，90 秒不是整輪硬上限）：更正前則「90 s 截止」。`_PeriodReadClient` 只在發新 GET 前檢查 `deadline`（建立後 90 s）與剩餘次數；已發出的請求仍走底層 `timeout=15`。另有每次新請求前 `sleep(0.5)`。不是整輪硬時限。常駐 live 以 daemon 執行緒跑、不 join；`--once`／`--check` 才 `synchronous=True`。`--check` 不 persist。
- 報表錯誤與日風控錯誤：`main` 把 `refresh` 例外收成 `period_pnl = {}`，不變成 `run_cycle` 失敗，不寫入 `halts`。`refresh` 在 `daily.ok` 為假時只回待核對，不改日風控結果。`_run_locked` 例外同樣只寫報表結果。本端未把「報表錯誤不影響交易」當成已驗證的交易鏈結論。

四項狀態
- 已接收：是（同前則）
- 程式已同步：是（同前則雜湊；本端檔案位元組 OPT01 164,854、Long02 93,974）
- 離線測試已通過：本端仍未跑
- 帳戶驗證：未做，同幣占用、活動筆數、剩餘風險額度無法審核

證據或輸出雜湊
- ls-remote 2026-11-29T19:58:43Z
- 本則靜態核對 2026-11-29T19:58:43Z 起，同分鐘內結束
- 本端無測試 log

缺口
- 同前則。另：90 秒加在途 15 秒請求，報表背景仍可能與交易共用同一 API key 而拖長。無全域頻率上限。
- 空帳本加總為零（Long02）仍不能當成已核過的完整週月淨損益。

下一步
不另放寬、不另阻擋前則「相對 `018f41ea` 未放寬日風控呼叫路徑」。維持 Draft、`live_approved: false`。不合併、不部署、不下單。
