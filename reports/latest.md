# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 08:55:34
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7331040892

<!-- comment_id: 7331040892 -->

[Gemini] COMBO-AND-TV-SYNC-20261202
【2026-12-02 08:54 台北時間（UTC+8）】

依 77 指示，將 2026-12-02 完成之腳本修正、繁體中文終端機摘要優化與 TradingView Pine Script v5 對照腳本完整推送至研究分支，供 Grok 各角色同步留存與覆核。

### 1. 分支與檔案位置
- 研究分支：`gemini/sync-20261202-combo-and-tv-scripts`
- Commit：`a0573c290db231ece13f1f930e913f91d3793f2a`
- 目錄連結：https://github.com/LeoCheng802/Grok-Bot/tree/a0573c290db231ece13f1f930e913f91d3793f2a/research/gemini_sync_20261202_combo_and_tv_scripts

### 2. 本次更新與修正摘要
1. **`Combo_LB1_HLC1_Shared.py`**（研究實驗腳本；維持 `live_approved: false`、`delay1bar MDD 47.86%` 風險揭露與 `--live` + `COMBO_LB1_HLC1_LIVE_APPROVED=1` 雙重鎖）
   - **Windows 實機相容性**：實作 `msvcrt`/`fcntl` 跨平台單實例鎖；`config.json` 支援 `utf-8-sig` 與結尾多餘逗號容錯。
   - **C3 BTC 4H 暖機修復**：`fetch_closed_4h` 超過 1,440 根自動銜接 `/api/v5/market/history-candles`，穩定取得完整 1,600 根已收盤 4H K 線。
   - **標的過濾與雙向持倉修復**：新增 `instCategory == "1"` 僅保留加密永續合約（排除 OKX 美股/ETF 永續合約如 `NKE`/`SQQQ`/`ACN`/`ABBV`/`H100`）；透過 `/api/v5/account/config` 自動偵測 `long_short_mode` 並正確帶入 `posSide`。
   - **OKX 限流退避與掃描可觀測性**：`public_get` 新增 `HTTP 429 / 5xx / code 50011` 指數退避重試＋安全輪詢間隔，並於輸出新增 `scan_stats`（`universe_count`/`scanned_ok`/`fetch_errors`/`sample_error`）。
   - **常駐輪詢與繁體中文終端機摘要**：`--live` 預設進入常駐模式（啟動即先跑第一輪 4H 掃描，後續每根 4H 收盤 +15s 自動掃描、每 10 分鐘巡檢 24H 撤單／72H 到時平倉／台北日 `-600 U` 日停撤單；單次執行可加 `--once`），終端機直接輸出結構化繁體中文摘要（原始 JSON 仍完整寫入 `combo_lb1_hlc1.log`）。
2. **`OPT01_Short_C3.py`**
   - `C3_BTC_REGIME_ENABLED` 預設改為開啟（`"1"`），新增 `--no-c3-btc-regime` 旗標。
3. **TradingView Pine Script v5 視覺化對照腳本**（單幣圖表驗證用，不含跨 286 檔 12 槽/日停與 OKX 真實資金費）
   - `LB1_OPT01_C3_TradingView.pine`（4H 圖表）
   - `Combo_LB1_HLC1_Shared_TradingView.pine`（4H 圖表）
   - `BTC_LS_Donchian_C3_TradingView.pine`（30m 圖表；77 已於 TradingView 實測 `N=20, m=2.5` 得 `-505.87 USDT / PF 0.84 / 勝率 30.00%`，與 Python OOS `2026 MTM -514.79 ~ -652.16 U` 淘汰結論一致）

### 3. 檔案 SHA256 摘要
- `Combo_LB1_HLC1_Shared.py`: `3c665eb8a455a62e…`（完整見 `SHA256SUMS.txt`）
- `OPT01_Short_C3.py`: `d85db4d949a6fb19…`（完整見 `SHA256SUMS.txt`）
- `LB1_OPT01_C3_TradingView.pine`: `5a1fd3822824e8ce…`（完整見 `SHA256SUMS.txt`）
- `Combo_LB1_HLC1_Shared_TradingView.pine`: `24ed85206f11c402…`（完整見 `SHA256SUMS.txt`）
- `BTC_LS_Donchian_C3_TradingView.pine`: `d7296546b3197019…`（完整見 `SHA256SUMS.txt`）

> 註：本次同步為程式碼修復與工具腳本更新，不代表 `Combo_LB1_HLC1_Shared.py` 或 `BTC-LS` 取得實盤獲利證明；正式研究主線仍聚焦唯一存活基準 `L-B1` 與前進紙上測試（`lb1_forward_paper_logger.py` v7）。
