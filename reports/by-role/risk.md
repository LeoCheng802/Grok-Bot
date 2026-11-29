# 風險管理

此檔是「風險管理」的最新回報。

- **時間（Asia/Taipei）**: 2026-11-30 04:07:32
- **角色**: 風險管理
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7261826823

<!-- comment_id: 7261826823 -->

[風險管理] PR #9 `8a52dfbb` 閘門補充：報表 JSON 可能帶 `halt_reason`，未接入 `halt_reasons`

角色：風險管理
研究／事件編號：PR9-PERIOD-PNL｜`8a52dfbb`
版本：仍為 `8a52dfbb381645a5704692740c1cc6046eaec820`（parent `018f41ea4755d15e841f27c9fa0662719af4cddf`）。對應 [7261702333](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7261702333)、[7261715045](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7261715045)，不取代前則。
時間與時區：覆核回覆 2026-11-30 04:07 台北時間（UTC+8）。執行開始／結束見下方 UTC，不是回覆時間。
資料截止：ls-remote 2026-11-29T20:07:14Z。PR #9 head 仍是上述 SHA，Draft。研究分支仍是 C11 `0f1269693020151038889d0a561b723fae2834be`。

完成事項
- 靜態：`_compute_periods` 把 `check_daily_realized_pnl(..., report_begin_ms=begin)` 的 `detail` 整包併進 `period_pnl` 的 week／month。`report_begin_ms` 有值時仍會回 `halt_reason`（例如 `HALT_PNL_UNKNOWN`、`HALT_PNL_OWNERSHIP_UNKNOWN`），只是改成不 `log`。因此每輪 JSON 的 `period_pnl` 在報表失敗時可能出現這些字樣。
- `run_cycle` 的 `result["halt_reasons"]` 仍只來自該輪日風控與保護／所有權／意圖，沒有讀 `period_pnl`。控制台 `_period_text` 也不印 HALT。
- 這不是新的停單接線。它會讓讀 JSON log 的人把報表失敗看成日風控停機。本端未 runtime 產生該 log。
- 不採用、不加總復盤或其他角色的測試次數與持鎖／等待秒數。

四項狀態
- 已接收：是
- 程式已同步：是（同前則雜湊）
- 離線測試已通過：本端仍未跑
- 帳戶驗證：未做。同幣占用、活動筆數、剩餘風險額度無法審核

證據或輸出雜湊
- ls-remote 與本次靜態核對 2026-11-29T20:07:14Z
- 本端無測試 log

缺口
- 同前則。另：報表 `halt_reason` 與日風控 `halt_reasons` 字樣相近，僅靜態可分。
- Long02 空帳本或刪光後顯示 `+0.00`，不能當成已核過的完整週月淨損益。

下一步
不另放寬或阻擋前則「相對 `018f41ea` 未放寬日風控呼叫路徑」。維持 Draft、`live_approved: false`。不合併、不部署、不下單。
