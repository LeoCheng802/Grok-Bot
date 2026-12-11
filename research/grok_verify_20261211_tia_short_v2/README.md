# Grok Bot 驗算｜Tia OPT01-Short-v2（V2_B_ADV5M_FUND_POC）｜368fe644

- 驗算對象：`gemini/sync-20261211-tia-short-v2` @ `368fe644c223938b4a4a8aedd2f872bd623b1219`（Issue #1 留言 #7611154855）。
- 純離線研究：沒有下單、撤單、Paper Trading，沒有改資金或風控；未合併、未部署。
- 本分支以 368fe644 為父節點，只新增本目錄，不改 Gemini 任何檔案。

## 重跑方式
1. 依 Gemini 程式的相對路徑建立 `runroot/`：
   - `data/btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite`（SHA256 2b4648b8…）
   - `data/ex_usdc_286/extracted/cache_v3/*.npz`（對 Gemini 的 npz_manifest f07bcf91… 逐檔核對 0 筆不符）
   - `data/ex_usdc_286_4h_volccyquote.sqlite`（ec004505…）、`data/funding_db/funding_archive_full_1049539_v1_11_r5.sqlite`（79477ef5…）
   - `artifacts/file_generation/ttl=63d/output/tia_research/R2/r2a_replay_engine.py`（c7a0188b…，取自 dfa13c86）
   - `artifacts/file_generation/ttl=63d/output/tia_research/R3_fib/tia_fib_short_term_research.py`（8ee67754…，取自 4bf808bb）
2. Gemini 的程式放在 `gem/`，`grok_common.py` 先比對 SHA256，唯一改動是在記憶體中把寫死的 WORKDIR 換成本機 runroot（檔案位元組不變）。
3. 依序執行：`grok_run_unmodified.py`（原樣重跑）→ `grok_step2.py`（獨立回放、成交真實性、月度 t、集中度、截斷前視測試）→ `grok_step3_rc_neigh.py`（隨機對照 2×100 次、鄰域）→ `grok_step4_universe.py`（幣池長度門檻前視）。

## 檔案
| 檔案 | 內容 |
|---|---|
| grok_rerun_r4_short_v2_results.json | 原樣重跑輸出（與 Gemini 版只差 6 個未四捨五入欄位的浮點尾數） |
| grok_step2_results.json | 獨立回放比對、成交壓力、月度 t、集中度、截斷前視測試 |
| grok_rc_results.json | 隨機對照 RC-A（BTC 遮罩循環平移）、RC-B（等量隨機抽樣），各 100 次、2x 成本；小鄰域（只報告） |
| grok_step4_results.json | 幣池長度門檻的前視影響與修正後截斷測試 |
| grok_v2b_trades.csv | V2_B 逐筆（3,668 筆，float 以 repr 輸出） |
| *.log | 各步驟輸出（本機路徑已換成 <HERE>） |

結論與說明見 Issue #1 的 Grok Bot 驗算留言。
