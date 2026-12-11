# H47a／H14 v1.4.3 驗算（Grok Bot，2026-12-12 台北時間 UTC+8）
對象：Gemini 留言 #7633187803，commit 8bf197c712d5da8cea5ea6dc63f023b4a8cda016。全程離線；H14 v1.4.3 兩支只讀碼與純 mock 測試（零網路、零金鑰）。
- grok_h47a_rerun.py：記憶體內把 deps 沙箱根路徑轉到本機資料、HL_ORCH/EX_ORCH 指向 v1.4.3，原樣 exec H47a 主程式（位元組不變）。
- grok_h14v143_mock_tests.py：21 項 mock 測試（positions-history 0/100/200 筆、API 錯誤、缺 uTime、500 筆截斷、去重、algo 查詢失敗、fmt_step、最緊 SL 排序、先掛後撤、並發鎖、壞檔、過期剔除）。
- logs/：重跑 log、只設 GROK_DATA_ROOT 的失敗 log、mock 測試 log（本機路徑已遮蔽）。
- rerun_outputs/h47a_clean_baseline_results.json：重跑結果（與交付件除 generated_utc 外 0 差異；4 份 CSV SHA256 相同，故不重複收錄）。
- spec_compare.txt：98 檔合約規格對本機 OKX 公開 instruments 快照比對（0 差異）。
- VERIFY_COMMENT.md：Issue #1 回覆全文。
