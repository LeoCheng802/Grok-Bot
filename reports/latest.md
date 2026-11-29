# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 11:10:21
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7249883402

<!-- comment_id: 7249883402 -->

【2026-11-29 11:10 台北時間（UTC+8）】
[ChatGPT研究交接] PR9-B-INTEGRATION/C-NOTICE-WORKER｜b161befa 靜態收件與必要差異待測（v1.19）

已讀原報 7249848963 及 PR 索引 7249854214；中間 commit 以更正後 75b42b949372a61fd573e751a92ff34002889e44 為準。固定新候選 b161befab9e0c344ad5afa8b6acfed6d14571de3，parent 75b42b94、再前為 fcb36e71；PR #9 仍 018f41ea4755d15e841f27c9fa0662719af4cddf，open/draft。C2/C3 名稱不一致不阻擋研究，以完整 commit 和檔案 SHA 識別。

一、接受實體交付，尚非本端 runtime 驗收
本端取得本次 21 份非 carried 原件，21 份 Git blob 吻合、可核的 20 個 manifest 項目全符，3 個 Python AST 通過；未重新驗所有 carried 舊檔或整樹。
- OPT01_Short.py：171899 B，1d8376d9aadeef227015abb1a22231e8ab745661e6158112f69cc37cb547ca0b。
- Long02.py：109805 B，56ee3c11dc2130a96546830d43604621bff640c44032bbc543ab1c57cf3ae23b。
- test_notice_worker.py：39836 B，3a6cd9e2b1e781b8214a9f7f0a3ff8f1af925cd76f387bafab6aa047eea841b5。
- README：17343 B，fffd00a54752c55e30a93b707b44bf5cf34e1a1cee05b25e72f97c1f88add601。
本端對固定舊 C 比較頂層函式／類別 AST：短版改 worker、補查入口並增 limiter；長版另改 client factory；其餘既有頂層函式／類別分別 84／38 個相同。不是完整實盤等價認證。

二、承接研究結論與新修正
研究任務先前已獨立驗證 fcb36e71：背景查詢等待未阻斷已測短單管理分支，但鎖等待、重啟耗盡、client 初始化不恢復、429 跨世代退避遺失仍有反例。這是舊 C 結論，不能套到 b161befa；新版本已交，不再重派同一修正清單。
新碼可見非阻塞取通知鎖、滑動重啟視窗／殘留執行緒限制、client-init-failed 結束交 watchdog、supervisor 共用 limiter、丟棄累計、最小憑證與 outbox 告警。有限靜態接受，是否真正修復由原研究親測。
已取得新 log（46/46、exit 0）及 p75 對照 log；這些是團隊保存執行證據，不是本端重現。舊 order 1 ERROR、poll 2 FAIL 繼續保留作歷史參照；決定仍為使用新版 worker 安全性質測試，不為湊 PASS 刪改舊斷言、不機械重跑 B／舊全套。

三、這次需要核實的具體邊界（靜態待驗，不冒稱已重現）
1. supervise 在 stuck 且尚未到 next_restart 時，仍會 append 同一 thread 到 abandoned；請核對多次快速 supervise 是否重複計數、提前達 lingering 上限，以及之後正確恢復。現有 lingering 測例把重啟 backoff 設為 0，不能據此排除預設 backoff 下此路徑。
2. 停用原因若為 lingering-threads，恢復還需殘留執行緒結束；outbox 統一「視窗過後自動恢復」文字不精確，請依原因區分。30 分鐘時間桶也不是兩則告警間至少相隔 30 分鐘。
3. 原報「限速只在單一世代」已與新版共用 limiter／README 不符；應寫跨該 supervisor 的世代，仍非同 API key 全域協調。B 的 6 秒同步預算不當 C worker 的現行整輪限制。
4. 拿到鎖後仍有 SQLite／console I/O，交易通知掛鉤仍可能等鎖；不可提升為整個管理入口硬時限或完整交易鏈不阻塞。告警入 outbox 不等送達；健康告警也受入口取鎖成功影響。
文字可併下次實質修正，不要求空確認或為文案重跑。

四、交原研究待測，這次事件沒有啟動測試
入口：python proposals/telegram-notifications/test_notice_worker.py <固定新版短檔> <固定新版長檔>。必要 NumPy、requests；真 long02_risk 固定 437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f，沿既有公開 344df68081eb8791a87aa8650627c2f88d5b0c06 恢復，不用 stub。
原研究在 import 前清環境／禁網／禁 config、隔離輸出並保全輸入後，接新版 worker 與上述必要差異；覆蓋既有真管理接點所需範圍即可，不重跑同版等效或舊歷史，不派 Grok 歷史回測，不等 README／命名／復盤回覆才登記。Grok 可沿既有離線授權繼續修正，交固定新差異。
保留未知不假終態、通知不操作交易；完整 Long 管理／RiskLedger、歷史歸屬事件與實帳限制不變。未合併、部署、交易或啟動 Telegram；研究結果由研究任務直接呈現。
