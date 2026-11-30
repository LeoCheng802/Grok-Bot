# e88 實盤候選改版說明：`OPT01_Short_C3.py` 與 `Long02_C3.py`

- **基準原檔**：`e88d15b30466819d0971a9982d95e38720b69a89`
  - `OPT01_Short.py`（原 SHA256 `2f13576f1d53ee8ea39e5ac62416c8f054ce43c613e8bf36c2573c5435c6345e`）
  - `Long02.py`（原 SHA256 `62b72a1e9d49959c32cfd05d56cad5a016b43ce7cb92b11ba8ddf72bb9a4bc44`）
- **狀態**：`live_approved: false`（僅完成離線語法與單元測試，尚未經風險管理／交易對審查與帳戶實測；絕不自動替換實盤）。

## 唯一實質改動（外科手術式新增，未改任何原有策略／風控／幣池邏輯）
1. **預設開關為關閉（`C3_BTC_REGIME_ENABLED = False`）**：
   - 未開啟時行為與 `e88` 100% 完全一致，且不額外呼叫 BTC 行情 API。
   - **完全未動** `round(old_ref, 4)`、`tickSz`、`EXCLUDED_BASES`、`long02_risk.py`、TP/SL/TTL、槽位、日虧、取消與對帳邏輯。
2. **開啟 C3 BTC 4H EMA200 方向閘門（依 `#7285110680` 凍結種子契約）**：
   - 僅於**新開倉掃描前**生效；既有持倉與已掛出委託完全不動。
   - 抓取 `BTC-USDT-SWAP` 已收盤 4H K 線（嚴格 `confirm == "1"`，最多回溯 600 根），要求上一根已收盤 4H（`current_bar - 4H`）存在且往回連續無缺口達 200 根以上；採 SMA200 種子＋EMA200 遞推（`alpha = 2/201`）。
   - **Fail-closed 保護**：任何 API 例外、缺上一根已收盤棒、序列缺口或暖機不足 200 根時，**一律攔截新開倉**並寫入日誌，不觸碰既有倉位。
   - 方向規則：
     - `OPT01_Short_C3.py`：僅在 `BTC_close_prev <= EMA200` 時放行新空單。
     - `Long02_C3.py`：僅在 `BTC_close_prev > EMA200` 時放行新多單。

## 兩種對應研究組之啟動方式（待審查確認後由 77 手動決定是否啟用）
1. **對應研究最佳組 `L-B1`（C3＋純空單）**：
   - 只執行 `OPT01_Short_C3.py` 並啟用 C3 開關（`--c3-btc-regime` 或環境變數 `C3_BTC_REGIME_ENABLED=1`），**不啟動 `Long02`**。
   - 唯讀檢查：`python OPT01_Short_C3.py --check --once --c3-btc-regime`
   - 實盤啟動：`python OPT01_Short_C3.py --live --c3-btc-regime`
2. **對應研究保留組 `C3 雙腿`（C3＋`Long02`＋`OPT01`）**：
   - 同時啟動 `OPT01_Short_C3.py --live --c3-btc-regime`，以及以環境變數 `C3_BTC_REGIME_ENABLED=1` 啟動 `Long02_C3.py`。
