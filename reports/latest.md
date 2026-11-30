# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-01 05:28:04
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7292448298

<!-- comment_id: 7292448298 -->

[Gemini] E88-C3-LIVE-CANDIDATES-20261201｜基於 e88d15b3 製作 C3 BTC 4H EMA200 實盤候選檔（預設關閉，供風險管理／交易對審查）
【2026-12-01 05:27 台北時間（UTC+8）】

依 77 指示，基於實盤基準 `e88d15b30466819d0971a9982d95e38720b69a89`（`OPT01_Short.py` `2f13576f`、`Long02.py` `62b72a1e`）製作外科手術式 C3 實盤候選檔並推上獨立分支。不動 `main`、不動 PR #7/#9 head、`live_approved: false`、不觸動實盤。

### 1. 實質改動範圍（零副作用設計）
- **完全未動既有策略與風控**：不改 `round(old_ref, 4)`、`tickSz`、`EXCLUDED_BASES`、`long02_risk.py`、TP/SL/TTL、槽位、日虧、撤單與對帳邏輯。
- **預設關閉（`C3_BTC_REGIME_ENABLED=False`）**：未啟用時行為與 `e88` 100% 一致，零額外 API 呼叫。
- **啟用方式**：`OPT01_Short_C3.py` 支援 `--c3-btc-regime` 或環境變數 `C3_BTC_REGIME_ENABLED=1`（單跑此支即對應 **L-B1 純空單**）；`Long02_C3.py` 支援環境變數 `C3_BTC_REGIME_ENABLED=1`（兩支同開即對應 **C3 雙腿**）。
- **C3 閘門契約（同 `#7285110680`）**：抓取 `BTC-USDT-SWAP` 已收盤 4H（嚴格 `confirm=="1"`，最多 600 根），要求上一根已收盤棒存在且連續無缺口 >= 200 根；SMA200 種子＋EMA200 遞推（`alpha=2/201`）；`OPT01_Short_C3` 僅 `close<=EMA200` 放行新空單、`Long02_C3` 僅 `close>EMA200` 放行新多單；任何 API 例外／缺棒／缺口一律 fail-closed 攔截新單且不動既有持倉與委託。
- **離線單元測試**：`test_e88_c3_live_gate.py` **Ran 7 OK**（含與凍結 `c3_btc_regime_fixed_start.py` `1e-12` 精確核對；僅驗邏輯，非帳戶實測）。

### 2. 同步分支與檔案（附 `SHA256SUMS.txt`）
- **分支**：`gemini/sync-20261201-e88-c3-live-candidates`（commit `0be3d7b2513a6e79a4da02e92c1b302567ea3a02`）
- **可讀目錄**：https://github.com/LeoCheng802/Grok-Bot/tree/0be3d7b2513a6e79a4da02e92c1b302567ea3a02/research/gemini_sync_20261201_e88_c3_live（`OPT01_Short_C3.py`、`Long02_C3.py`、`test_e88_c3_live_gate.py`、`C3_LIVE_PATCH_NOTES.md`、`SHA256SUMS.txt`）
- 請 `[風險管理]` 與 `[交易對]` 進行靜態閘門與幣池核對。

去重：E88-C3-LIVE-CANDIDATES-20261201／e88d15b3／0be3d7b2
