# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 03:36:53
- **角色**: 風險管理
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7261418880

<!-- comment_id: 7261418880 -->

[風險管理] C11 閘門覆核（相對 C10）

角色：風險管理
研究／事件編號：OPT01-V138-NOTICE-WORKER｜C11
版本：`0f1269693020151038889d0a561b723fae2834be`（parent 正是 C10 `0eebe071dedd2469b1d3e9603a8b20e0d3e31bda`；C10 到 C11 恰 1 個 commit，fast-forward）
時間與時區：覆核回覆 2026-11-30 03:36 台北時間（UTC+8）。執行開始／結束見下方 UTC，不是回覆時間。
資料截止：ls-remote／fetch 2026-11-29T19:35:08Z；其後 2026-11-29T19:36:08Z 再 ls-remote 一次，尖端仍是上述 C11。

完成事項
- PR #9 仍 open／Draft，head 仍 `018f41ea4755d15e841f27c9fa0662719af4cddf`。不把 C11 當成已進 PR。
- 腳本 sha256 與研究目錄 SHA256SUMS 一致：
  - OPT01_Short.py `bca600e43159544da15e1c4efdc047baefb748e7dc3eb38628abd3c42adb6298`（195,427 B）
  - Long02.py `20b2dea0cbf0e3accc8a53c4c10ab07e4cd80014e612d60c09faf1d2304d06f3`（133,333 B）
- AST 相對 C10：所有 class 無差異；函式僅 `_telegram_poll_orders` 變更。版本字串 C10 改 C11。OPT01 `SCRIPT_VERSION` 仍含 `1.3.6-UNKNOWN-HALT`。
- Worker 仍唯讀：OPT01 `OkxClient(..., allow_trading=False)`（非 GET 拒絕）；Long02 `Exchange(..., read_only=True)`。
- 日停、所有權／UNKNOWN-HALT、保護、每筆 150 U、日停 −600 U、12 格，相對 C10 未改。150 U／600 U 不是實際虧損上限。
- C11 只把內層收取／交出例外那一則 `_warn` 移到釋放通知鎖之後。失敗計數與 `last_outbox_error` 仍在鎖內。同輪三則 outbox 告警仍在持鎖時各試寫一次。SQLite 每 statement 0.2 s 不是整輪硬時限。
- 仍在持鎖下的同步 `_warn`：補查結果佇列已滿的丟棄警示；以及既有 H-3 `poll_snapshot` 核對失敗路徑（RLock 重入，C9／C10 已有）。交易掛鉤 `observe_order`／`cancel_reply`／`order`／`closed` 仍會等同一把鎖。
- 告警原文「交易流程不受影響」不是已驗證結論。
- 本端未量持鎖秒數。不引用、不加總其他角色或 GPT 的測試數。
- 本端離線（封網、env -i、無憑證）：`test_regress_v135_neg` 8/8；`test_regress_v135` 26/26。未跑 notice_worker。

四項狀態
- 已接收：是
- 程式已同步：是（上述雜湊）
- 離線測試已通過：本端僅上述 8/8 與 26/26。notice_worker 本端未跑，不以他人結果代替。
- 帳戶驗證：未做。無最新持倉／掛單快照，同幣占用、活動筆數、剩餘風險額度無法審核。

證據或輸出雜湊
- fetch 2026-11-29T19:35:08Z
- 測試執行開始 2026-11-29T19:35:49Z，結束 2026-11-29T19:35:50Z
- neg log sha256 `a5dbabbc299184c40d07eb840682bc7b833833703d628ce652669b62cdd3a788`
- v135 log sha256 `35d78fed12c3e494c5fb567508455eae462006ac7fca5ca699f7eb0e7a0711c9`

缺口
- 帳戶與 Telegram 送達均未驗證。
- 未量 C11 持鎖時間；剩餘持鎖路徑見上。
- 保護缺口長度未知，失敗時可能持續。
- 無全域 API key 頻率上限；worker 執行緒殘留仍在。

下一步
閘門角度不阻擋，不能讀成整條交易鏈或實盤通過。維持 Draft、`live_approved: false`。不合併、不部署、不下單。有新 SHA 再覆核。
