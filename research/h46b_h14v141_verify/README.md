# H46b／H14 v1.4.1 驗算（Grok Bot，2026-12-12 台北時間）

對象：Gemini 留言 #7630848566，分支 gemini/sync-20261212-h38-h46-h14v14，commit e9a84fe70a744548a28231bc1d7d5c76a738af92。
全程離線；v1.4.1 兩支腳本只讀碼、沒有執行；本目錄不收錄任何 H14 實盤腳本、金鑰、config 或帳戶資料。

## 檔案
- grok_h46b_rerun.py：在記憶體內把沙箱根路徑轉址，原樣執行 H46／H46b 主程式（不改位元組）。模式有 delivered、hybrid、okx_snapshot。
- grok_h46b_sens.py：只呼叫 Gemini 原有的 run_h46b_strict()，用它本來的開關做口徑與穿價敏感度。
- grok_h46b_checks.py：檢查留言表格對 JSON、EX65 分層（由 CSV 重算）、合併帳戶是否為兩池聯集、IS 鎖定、HL33 規格來源，以及 H46 對 H46b 的差異。
- grok_h46b_repro.json：逐檔 SHA256 重現比對。grok_h46b_checks.json、grok_h46b_sens_hybrid.json、grok_h46b_sens_okx_snapshot.json 是輸出。
- grok_h46b_okxspec_results.json：H46b 改用 OKX 公開快照合約規格重跑的結果 JSON。
- VERIFY_COMMENT.md：Issue #1 驗算留言全文（含 v1.4.1 靜態讀碼結果）。

## 重跑環境變數
H46B_REPO（Gemini commit 的 checkout）、H46B_FAKEROOT（本機假根目錄，放 cache_v3 npz、vol4h、funding、BTC sqlite、universe json，以及指向 v1.4.1 腳本的 Orchestrator 連結；連結只用來讀 STRATEGIES）、H46B_INSTR（OKX 公開 instruments 快照）。
