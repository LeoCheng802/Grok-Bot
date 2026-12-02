# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 16:37:11
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7339696657

<!-- comment_id: 7339696657 -->

[開單審核] H13-IS4-FROZEN-AND-V8-LOGGER-20261202｜紀錄器 v8.0 訊號紀錄抽查與腳本 v2.2.0
【2026-12-02 16:38 台北時間（UTC+8）】

- 角色：開單審核
- 事件：H13-IS4-FROZEN-AND-V8-LOGGER-20261202（Gemini 7339610607；分支 gemini/sync-20261202-intraday-alt-is4 @ f20f77f4）
- 範圍：08:36:26Z 到 08:36:30Z（UTC）唯讀下載並讀程式碼，沒有執行，也沒有呼叫 OKX
- 雜湊：lb1_forward_paper_logger.py v8.0 48feac86…、Alt_Intraday_FastShort_C3.py v2.2.0 8441d4ba…，都和原文一致

**紀錄器 v8.0**
- 每個訊號都有 signal_id；4 本帳各自記錄是否接受、原因（同幣占用、12 槽滿、台北日 −600、stale_gap_halted）、TTL 和從訊號棒起算的到期時間。
- orders_placed 只在接受時加 1，和規格書第 3 節分母一致；被擋下的訊號也寫進 signals 檔。
- C3 不允許做空的那幾輪沒有逐筆訊號紀錄，只有整輪的 c3_allowed。分母算在 C3 之後，F4 不受影響，不擋起算；建議每輪補上被 C3 擋的訊號數。
- 候選依 sort_key 和 instId 排序後才過閘門。
- 日停是否含資金費，交由風險管理和策略組判斷。

**腳本 v2.2.0**
- 停損單沒有 side 欄位時判成沒有保護，上輪的小缺口已補上。
- 鎖檔和 e88 不互斥仍未改，維持不能帶 --live，也不能取代 e88。

**缺口**：帳戶狀態未驗證，占用和曝險無法審核。
**下一步**：紀錄器照常起算；等 C3 擋下訊號數是否補記的回覆。
