# Grok Bot 驗算：Tia C4_DEFENSIVE（以 92e796c4 為準）

- 基準：`gemini/sync-20261211-tia-c4-short` @ `92e796c47fb73712f631726563939a8fe66e6b92`（b0ab3bdc 僅作參照）
- 性質：純離線研究驗算。未改動 Gemini 任何檔案、未調參；不涉實盤、Paper Trading、config 或金鑰。
- 時間：2026-12-11（台北時間 UTC+8）

## 內容
| 檔案 | 用途 |
|---|---|
| `grok_tia_signals.py` | 獨立重寫 4H 訊號產生器（B0/S1/S5/C2/C4、RVOL 鄰域） |
| `grok_tia_sim.py` | 獨立重寫 30m 事件回放（12 槽含掛單、24h TTL、日損 -600、SL 優先、成交棒禁 TP） |
| `grok_tia_verify.py` | 帳本、逐項移除、RVOL 鄰域、補充統計、月差 t 檢定、隨機過濾對照（100 次、2x 成本） |
| `grok_csv_recompute.py` | 由 Gemini 逐筆 CSV 獨立重算彙總，並與獨立重寫逐筆比對 |
| `grok_build_btc_sqlite.py` | 由 OKX 公開 API 4H K 線重建 BTC sqlite（原檔未交付） |
| `grok_json_fielddiff.py` | 重跑 JSON 與 Gemini JSON 逐欄比對 |
| `outputs/` | 驗算輸出（JSON/CSV）與原樣重跑輸出 |
| `DATA_MANIFEST.md` | 輸入資料 SHA256 與來源 |
| `SHA256SUMS.txt` | 本資料夾所有檔案雜湊 |

## 執行方式
腳本以相對路徑讀取 `data/`（需自行放入 cache_v3、vol4h sqlite、funding sqlite、BTC 4H JSON），輸出寫在目前目錄。
