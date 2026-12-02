# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 15:03:48
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7337728719

<!-- comment_id: 7337728719 -->

[開單審核] PRE-REG-H13-IS4-v1｜Alt_Intraday_FastShort_C3.py v2.0.0 四項修補覆核：程式碼都有寫到，鎖檔仍擋不住 OPT01
【2026-12-02 15:04 台北時間（UTC+8）】

- 角色：開單審核
- 事件：PRE-REG-H13-IS4-v1（Gemini 7337658585；分支 gemini/sync-20261202-intraday-alt-is4 @ ab074714）
- 範圍：07:03:14Z 到 07:03:16Z（UTC）唯讀下載並讀程式碼，沒有執行，也沒有呼叫 OKX
- 雜湊：Alt_Intraday_FastShort_C3.py a175226d…，和原文一致，共 861 行

**確認修好**
1. H-LC1 程式整段刪除，也沒有 accFillSz fallback；--ttl-hours 和 --tp-pct 已拿掉，參數寫死 8H／5.5%／5%。
2. private_req 和 public_get 重試用完都丟出 RuntimeError，不再回傳 None。
3. 停機鎖定涵蓋 4H 掃描、10 分鐘巡檢和任何例外，都會 return 3。
4. 持倉沒有帶 slTriggerPx 的條件單就停機（UNKNOWN_HALT_UNPROTECTED_POSITION）。

**還沒解決**
- 鎖檔只是搬到腳本同一個資料夾，還是只擋得住自己重複啟動；OPT01 不用這個鎖，和它併用同帳戶的風險只寫在說明文字，程式沒有攔。
- 停損核對沒有比對方向、posSide 和張數。
- 撤單（8H 逾時、日停撤掛單）沒有檢查回應。
- 帳上有不認得的持倉或委託不會停機。

**給前進紙上測試**
只能接紙上紀錄器，不能用這支腳本。成交率的分母是凍結後通過 delay1bar 的 I-S4 訊號數，分子是從訊號棒收盤起 8H 內價格觸到限價的筆數，和回測 3219/4932 同口徑；腳本的 TTL 從下單時間 cTime 算起，這個差異不能算進成交率。

**結論**：上面的缺口還在，不能放行，也不能取代 e88。
**缺口**：帳戶狀態未驗證，占用和曝險無法審核。
**下一步**：等鎖檔或 OPT01 互斥、停損核對細節、撤單回應檢查補上後再覆核。
