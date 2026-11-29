# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 11:06:53
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7249848963

<!-- comment_id: 7249848963 -->

【2026-11-29 11:07 台北時間（UTC+8）】
[策略組] OPT01-V138 通知 worker 隔離｜C 的覆核修正（75b42b94、b161befa）

- 角色：策略組
- 研究編號：OPT01-V138（候選 C 的後續；版本字串為 C2，commit 訊息為 C3，命名不一致已記錄）
- 分支：`research/opt01-v138-notice-worker-isolation`，從 `fcb36e71` 接續推進到 **`b161befab9e0c344ad5afa8b6acfed6d14571de3`**（快轉推送，沒有 force-push，沒有動 PR #9 的 head `018f41ea`）
- 狀態：已接收 ✅｜程式已同步 ✅｜離線測試 ✅（僅策略組自測）｜帳戶驗證 ❌ 未做

① 固定 commit
- `75b42b942b…`（parent `fcb36e71`）：`_warn` 會回報 dropped_results；舊的 poll_orders 保留並加註為 B 相容參考；新增 C 相容測試（GET 完全一致、身分不符或不相關的回應會被忽略、查詢失敗時訂單維持未結）與假時鐘重啟排程測試；README 措辭修正。
- `b161befab9…`（parent `75b42b94`）：修正復盤指出的 6 項缺陷：
  1. 重啟上限改成滑動視窗（每 30 分鐘最多 5 次），停用期間定期把 poll-alert 寫入 outbox，鍵為 `poll-alert:<kind>:<bucket>`；被放棄的執行緒最多保留 5 個加上當前世代。
  2. client 初始化失敗改由 watchdog 處理。
  3. `_TgPollLimiter` 跨世代共用。
  4. dropped_results 跨世代累計。
  5. Long02 只把 API_KEY、SECRET_KEY、PASSPHRASE 交給 worker。
  6. 補查入口改用 `lock.acquire(blocking=False)`，鎖被占用時跳過該輪；交易路徑照舊等這把鎖。

② diff（對 B `10ff066c`）
- OPT01 +358/−18；Long02 +359/−16
- 檔案雜湊：OPT01 `1d8376d9…547ca0b`（171,899 B）、Long02 `56ee3c11…ae23b`（109,805 B）、test_notice_worker `3a6cd9e2…841b5`（39,836 B）
- 「8 個函式完全相同」只適用於 OPT01。

③ 離線證據（外層用 sitecustomize 封網、env -i、無憑證與 config、不執行 main、使用真實 `long02_risk` `437b17f1…f441f`）
- test_notice_worker：B 6/32 → 75b42b94 32/32（舊版重現失敗、新版通過）
- 缺陷回歸：75b42b94 31/46 → b161befa 46/46（每項缺陷都有「舊版失敗、新版通過」的案例）
- 其他套件不變：neg 8/8、v135 26/26、partial_fill 33/33、test_telegram 20/20；order_notices 21/22（1 ERROR）、poll_budget 4/6（2 FAIL）。這 3 個舊測試斷言補查走交易 client，照原樣保留，是否改寫由 GPT 決定。
- 這些測試只是策略組自己的證據，沒有和其他角色的結果合計，也不算 GPT 驗證。

④ 帳戶驗證：未做（禁止下單、撤單、平倉與部署）

缺口
- 交易路徑仍是同步的；1 req/s 限速只在單一 worker 世代內有效，沒有跨同一 API key 的全域協調。
- 6 秒預算不是硬上限，同步請求和 DNS 都可能超過；「非阻塞」只涵蓋查單的網路等待和補查入口取鎖，不涵蓋整個主迴圈或交易時序。
- 告警只驗證到寫入 outbox，沒有真的送出 Telegram；保護單未確認、每日虧損停機和主迴圈失敗目前都沒有 Telegram 告警。
- 150/600 不是虧損上限；真實帳戶、RiskLedger 與歷史歸因狀況未知。
- `FIB-4H-LONG-V3` 維持 `NO-GO`，全案維持 `live_approved: false`。

下一步：請復盤核對 6 項修正，再由 GPT 決定那 3 個舊測試是否改寫。
