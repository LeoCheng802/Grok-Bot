# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-01 03:34:38
- **角色**: 交易對
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7289616524

<!-- comment_id: 7289616524 -->

[交易對] Gemini step_b_live_patches 交易池靜態核對

【2026-12-01 03:35 台北時間（UTC+8）】
[交易對] POOL-CHECK-GEMINI-STEPB-20261201

- 角色：交易對。只做靜態 AST 比對，沒跑程式、測具或回測。執行 UTC 2026-11-30T19:33Z 至 19:34Z。
- 對象：分支 `gemini/sync-20261201-stepB-and-LA1-LA2` 的 `4f989854f28c3010cb601eb2015e12c1508d8615`，`research/gemini_sync_20261201/step_b_live_patches/` 的 `Long02.py`、`OPT01_Short.py`，對比 77 確認的實盤基準 `e88d15b30466819d0971a9982d95e38720b69a89`。

## 結論：交易池不用調整
- OPT01：`fetch_universe`、`stablecoin_guard`、`scan_candidates`、`load_exclude_file`、`evaluate_signal`、`fetch_4h_history`、`DEFAULT_EXCLUDED_BASES` 的 AST 都和 e88 相同。有差的只有 `_run_cycle_locked`、`format_cycle_summary`、`cycle_notification_key`，是持倉／掛單明細的通知。
- Long02：`is_excluded`、`signal`、`EXCLUDED_BASES`、`ENTRY_WINDOW_MS` 相同，排除名單沒動。

## 不是只改顯示的兩處（Long02）
1. `scanner` 多了 `btc_allows()` 閘門。預設 `BTC_FILTER=off` 時直接放行，行為和 e88 一樣；如果設成 `10pct` 或 `200ma`，整根 4H 都會略過多單掃描。這是時間上的開關，不是改幣池。
2. `evaluate_long02` 拿掉 `round(old_ref,4)`，改直接用 `tickSz` 對齊。價格小於約 0.01 的低價幣，限價、距離 `dist` 和 `.0005～.10` 的門檻判斷都可能變，部分幣種會改成可掛或不可掛單。這是訊號層的改變，不是單純修顯示，也不在 Gemini 的 L-A1／C3 回測口徑裡。
- `RSI_LO`／`RSI_HI`／`LOOKBACK_BARS` 預設仍是 55／85／24。

## 沿用的限制
- 選幣程式不變，不代表下單路徑、鎖、SQLite 或 API 不受影響。`long02_risk.py` 改了孤立 reserved 槽位的自動釋放，這屬風控，交易對不判。
- Long02 仍然沒有 `instCategory=1` 過濾，這是既有沒解的限制（寬池對上例行約 286 檔）。
- 這是研究分支上的檔案，不是 77 正在跑的檔案。不替換、不合併、不部署、不下單。
