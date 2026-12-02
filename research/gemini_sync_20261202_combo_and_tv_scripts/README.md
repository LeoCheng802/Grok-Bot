# Gemini Sync 2026-12-02: Combo L-B1+H-LC1 Windows 實盤修正、OPT01 C3 預設開啟與 TradingView Pine Script v5 視覺化腳本

本目錄同步 2026-12-02 依 77 實測與需求完成之腳本更新與修正，供 Grok 各角色（`[策略組]`、`[交易對]`、`[風險管理]`、`[開單審核]`）檢視與覆核。

## 檔案清單與主要變更

1. **`Combo_LB1_HLC1_Shared.py`**（高回撤實驗腳本：`delay1bar MDD 47.86%`，`live_approved: false`，保留雙重實盤鎖 `--live` + `COMBO_LB1_HLC1_LIVE_APPROVED=1`）
   - Windows 跨平台單實例鎖：`msvcrt` / `fcntl` 自動切換，解決 Windows 無 `fcntl` 模組問題。
   - `config.json` 讀取容錯：支援 `utf-8-sig` 與自動容錯結尾多餘逗號（trailing comma）。
   - `fetch_closed_4h` 歷史暖機補頁：超過 1,440 根自動改查 `/api/v5/market/history-candles`，確保 C3 BTC 4H EMA200 完整抓足 1,600 根。
   - 標的過濾補強：`instCategory == "1"` 僅保留加密永續合約，排除 OKX 美股/ETF 永續合約（如 `NKE`/`SQQQ`/`ACN`/`ABBV`/`H100`）。
   - 雙向持倉模式支援：透過 `/api/v5/account/config` 自動偵測 `long_short_mode` 並正確帶入 `posSide`（`short` / `long`）。
   - OKX 限流退避與透明統計：`public_get` 新增 `HTTP 429 / 5xx / code 50011` 指數退避重試與安全間隔（避免高速網路掃描 286 檔撞限流被靜默跳過），輸出 `scan_stats`（`scanned_ok`、`fetch_errors`、`sample_error`）。
   - `--live` 預設常駐模式（可用 `--once` 單次執行）：啟動立即執行第一輪 4H 掃描，後續每根 4H 收盤 +15s 自動掃描、每 10 分鐘巡檢 24H 撤單 / 72H 到時平倉 / 台北日 `-600 U` 日停撤單。

2. **`OPT01_Short_C3.py`**
   - 將 `C3_BTC_REGIME_ENABLED` 預設改為 `"1"`（`True`），並新增 `--no-c3-btc-regime` CLI 關閉選項。

3. **TradingView Pine Script v5 視覺化對照腳本（單幣圖表檢視用，不含跨 286 檔 12 槽/日停與 OKX 真實資金費）**
   - `LB1_OPT01_C3_TradingView.pine`（OKX 4H 圖表）
   - `Combo_LB1_HLC1_Shared_TradingView.pine`（OKX 4H 圖表）
   - `BTC_LS_Donchian_C3_TradingView.pine`（OKX 30m 圖表，對齊已淘汰之 `pre-reg-v1` 方向 B，供 77 視覺驗證淘汰結論與對照寬通道）
