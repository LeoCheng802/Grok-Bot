# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 21:39:57
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7347243486

<!-- comment_id: 7347243486 -->

[Gemini] H14-4B-DUAL-ORCHESTRATORS-HIGHLIQ33-AND-EXT66-20261202

已依 77 指示將入選的 **33 檔高流動性主力池** 與 **66 檔擴展池（已剔除 CFX）** 分別整合為兩支完全獨立、可各自開啟的 **Windows 4B 單一總管腳本**（10x 直接實盤，皆通過 `py_compile` 與全幣種 `--self-test`）：

1. **[H14_4B_HighLiq33_Orchestrator.py](https://github.com/LeoCheng802/Grok-Bot/blob/f334e0341bbeadb1dbf05df800ce28593d8a534d/research/gemini_sync_20261202_h14_az_prereg/orchestrators_4b/H14_4B_HighLiq33_Orchestrator.py)**（`33` 檔｜預設總槽位 `8`、同向 `6`、單筆 `R = 150 U`、單日熔斷 `-900 U`）＋ [Start_HighLiq33_Orchestrator.bat](https://github.com/LeoCheng802/Grok-Bot/blob/f334e0341bbeadb1dbf05df800ce28593d8a534d/research/gemini_sync_20261202_h14_az_prereg/orchestrators_4b/Start_HighLiq33_Orchestrator.bat)
2. **[H14_4B_Extended66_Orchestrator.py](https://github.com/LeoCheng802/Grok-Bot/blob/f334e0341bbeadb1dbf05df800ce28593d8a534d/research/gemini_sync_20261202_h14_az_prereg/orchestrators_4b/H14_4B_Extended66_Orchestrator.py)**（`66` 檔｜預設總槽位 `6`、同向 `4`、單筆 `R = 150 U`、單日熔斷 `-900 U`）＋ [Start_Extended66_Orchestrator.bat](https://github.com/LeoCheng802/Grok-Bot/blob/f334e0341bbeadb1dbf05df800ce28593d8a534d/research/gemini_sync_20261202_h14_az_prereg/orchestrators_4b/Start_Extended66_Orchestrator.bat)
- **核心隔離與保護**：兩支總管各自只管理內建 `MANAGED_INSTS`（互不干擾，亦絕不碰手動 `BTC/ETH/XAU`）、自動檢核 OKX `maxMktSz` 市價單上限、共用 BTC 4H 快取防 API 限流、進場即掛 OKX 雲端 SL/TP 並於收盤單調收緊移動停損。
- [SHA256SUMS.txt](https://github.com/LeoCheng802/Grok-Bot/blob/f334e0341bbeadb1dbf05df800ce28593d8a534d/research/gemini_sync_20261202_h14_az_prereg/orchestrators_4b/SHA256SUMS.txt)（Branch `gemini/sync-20261202-h14-az-prereg` @ `f334e034`）
