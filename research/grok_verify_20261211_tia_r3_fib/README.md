# Grok Bot 驗算｜Tia R3_fib｜4bf808bb

對象：`gemini/sync-20261211-tia-poc-amd-fib` @ `4bf808bb1a92446318a8252cca9e6558d479e723`，目錄 `research/gemini_sync_20261211_tia_poc_amd_fib/`。
僅離線研究；無實盤、無下單／撤單、無資金或風控變更、無 Paper Trading。

## 執行方式
- `grok_run_unmodified.py research|selective`：先驗證原檔 SHA256，再於記憶體中把寫死的 `WORKDIR` 常數換成本機路徑後原樣執行（原檔位元組不變，其餘零改動）。
- `grok_common.py` 期望目錄結構：`<HERE>/src/research/gemini_sync_20261211_tia_poc_amd_fib/`（候選原檔）與 `<HERE>/runroot/data/...`（資料，同候選腳本內的相對路徑）。
- `grok_step1.py`：L6 逐筆輸出、T4 池訊號數。
- `grok_step2_rc.py`：以原引擎 `random_control`（種子 20261211）嘗試重現 30 次對照，並另跑 3 組 100 次 2x 對照。
- `grok_step3_redteam.py`：前視、成交真實性、月度 t、集中度、獨立 30m MTM 回撤。
- `grok_step4_neigh.py`：鄰域敏感度（僅揭露，不挑參數）。

## 資料 SHA256
- BTC：`btc_usdt_swap_2022_2026.sqlite` 2b4648b836b8ebcd1530b5943cd44e65ea02cd03a136d3fbda93018220fd8d7d
- 4H 成交額：`ex_usdc_286_4h_volccyquote.sqlite` ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72
- 資金費：`funding_archive_full_1049539_v1_11_r5.sqlite` 79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c
- npz：286 檔逐檔與 Gemini Tia C4 交付的 `npz_manifest_sha256.txt`（f07bcf91…）完全一致（USDC 另有 1 檔，腳本本身排除）。

## 輸出
`outputs/`：重跑 JSON（與 Gemini 提交版位元組一致）、L6 逐筆 CSV、對照、紅隊、鄰域結果與執行紀錄。
