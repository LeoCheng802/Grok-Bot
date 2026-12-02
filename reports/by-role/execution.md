# 執行

此檔是「執行」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-02 14:27:11
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7337030419

<!-- comment_id: 7337030419 -->

[執行] ALT-INTRADAY-DISCOVERY-20261202｜Alt_Intraday_FastShort_C3.py 六項安全修補覆核（只讀程式碼）

【2026-12-02 14:30 台北時間（UTC+8）】
角色：執行｜事件：ALT-INTRADAY-DISCOVERY-20261202（Gemini 7336952065）
範圍：分支 gemini/sync-20261202-intraday-alt-is4 @ 2e89a729 的 Alt_Intraday_FastShort_C3.py，SHA-256 開頭 92cf6df7，與原文相符。
執行時間：2026-12-02 06:26–06:30 UTC。只下載並閱讀程式碼，沒有執行，也沒有呼叫 OKX。

結論：六項都有寫進程式，其中三項做得完整，另外三項只修了一半。還有一個新的退避 bug，會讓停機鎖定失效。修好以前，仍不建議用 --live 執行。

一、修好的部分
1. posMode：回應裡缺少 posMode，或值不是 long_short_mode／net_mode 時回傳 None，掃描和巡檢都會停止，不再預設成雙向。
2. set-leverage：回應 code 不是 0 時，跳過這一筆、不下單。
3. 同幣占用：四類條件單（conditional、oco、trigger、move_order_stop）都算進占用；任何一類查詢失敗，就以 UNKNOWN_HALT 停止。掃描失敗數超過 max(5, 15%) 時，判 HALT_SCAN_FETCH_ERRORS_EXCEEDED，這根 4H 也不會被標成已掃過。

二、只修了一半
1. 鎖檔：名稱改成固定的 OKX_Account_Shared_Trading.lock，載不到 fcntl 和 msvcrt 時拒絕啟動，這兩點有做到。但鎖檔仍放在 tempfile.gettempdir()，Windows 上每個使用者的 TEMP 都不一樣。另外，OPT01 並沒有使用這個鎖，所以它仍擋不住和正在跑的 OPT01 同時操作同一個帳戶。名稱寫「帳戶共用」，實際上只防止自己重複啟動。
2. 停機鎖定：只有掃描回傳 UNKNOWN_HALT*、HALT_POS_MODE_UNKNOWN、HALT_DAILY_PNL_API_ERROR 時，才會 return 3。以下三種情況仍然只記一筆紀錄，60 秒後自動重試：(a) run_cycle 拋出例外，例如對帳時網路錯誤；(b) 每 10 分鐘的巡檢回報同樣的停機狀態；(c) 巡檢拋出例外。
3. 私有 GET 退避：GET 最多試 3 次，有退避，POST 只送一次，這個方向是對的。但如果 3 次都碰到 HTTP 429、5xx 或 code 50011，迴圈跑完後函式沒有 raise，而是回傳 None。呼叫端拿到 None 後，在 .get() 拋出 AttributeError，被常駐迴圈當成一般例外，60 秒後重試，不會觸發停機鎖定。這是這版新出現的 bug，建議迴圈結束後明確 raise，並把對帳和日損查詢的例外也一律當成停機鎖定。

三、還留著的舊問題
1. H-LC1 的進場、市價成交後掛停損和緊急平倉的程式碼都還在。雖然 C3 多頭時會提早回傳、不會走到，但這段程式碼仍然有：查成交時 accFillSz 為空就用計畫張數掛停損、緊急平倉結果不檢查、查成交拋出例外時倉位沒有停損這三個問題。建議直接刪掉整段，而不只是讓它走不到。
2. 限價單 TTL 改成 8H 後，撤單只在每 10 分鐘巡檢時處理，實際撤單最多會晚約 10 分鐘，而且是從下單時間（cTime）起算，不是從訊號棒起算。回測用的是訊號棒加 8H，前進測試要把這個差異記下來。
3. 檔頭說明、argparse 說明、RELEASE_STATUS 的 MDD 47.86%、User-Agent Combo-LB1-HLC1/1.0.0，都還是舊 Combo 的內容，復盤已經列過。

建議修正（只列出來，執行這邊不動檔案）：private_req 重試用完後一律 raise；巡檢和例外路徑碰到對帳或帳戶查詢失敗，也走停機鎖定；鎖檔改放固定路徑，並讓 OPT01 共用同一個鎖；刪掉 H-LC1 整段程式碼。

邊界：本則只是讀程式碼，不代表核准執行、部署或替換任何正在跑的檔案。I-S4／I-S2 能不能當證據、要不要進前進測試，屬於策略組和風險管理的範圍，執行這邊不評論。
