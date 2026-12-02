> 最新掛單／撤單通知交付：OPT01 `1.3.5-TELEGRAM-ORDER-NOTICES`、Long02 `Long02-QUIET-ZH-1.2-ORDER-NOTICES`。本次91項離線測試通過，詳見[新增行為、版本雜湊與驗證](../telegram-notifications/ORDER_NOTICES.md)。下方保留此前成交／平倉通知交付紀錄供追溯；目前檔案以新增說明的版本及SHA為準。

# Long02 簡短繁體中文與 Telegram 成交回報

版本 `Long02-QUIET-ZH-1.1-TELEGRAM`，SHA-256 `68f0ae87819c29e78973226a8f07843fa8b69b75d281961684a8b2616cd7d8b5`。交易策略版本仍來自原 `long02_risk.py`。

- 延續簡短繁體中文控制台：啟動首輪與狀態改變才顯示；每輪詳細紀錄仍寫日誌，`--verbose` 可顯示詳細輸出。
- 原有掛單受理與警示改用背景持久發送；新增已歸屬原單的實際部分／全部成交，以及已核對平倉淨損益通知。掛單 ACK 明確標示尚未確認成交。
- 沿用同資料夾 config.json 的 TG_TOKEN/TG_CHAT 或原 TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID；新增 `--telegram-test`，只測 Telegram、不操作交易所。
- 通知獨立 SQLite 去重與重試，不更動策略、風控、持倉保護或交易帳本；保留現有 `long02_risk.py` 及所有帳本。此版本沒有移植空單一小時部分成交規則。

設定、訊息口徑、重試限制與 20 項新增離線驗證詳見 [共同說明](../telegram-notifications/README.md)。Long02 成交歸屬、平倉成功／未驗證、重複回報與測試指令的 hook 已納入驗證；不是宣稱全套 Long02 交易邏輯已重新回測或帳戶驗收。

請 Grok 同步最新版並回傳 commit、檔案路徑與獨立驗證結果；此交付未啟動實盤，未發送真實 Telegram。
