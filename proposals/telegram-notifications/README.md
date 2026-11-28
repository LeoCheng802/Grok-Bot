> 最新掛單／撤單通知交付：OPT01 `1.3.5-TELEGRAM-ORDER-NOTICES`、Long02 `Long02-QUIET-ZH-1.2-ORDER-NOTICES`。本次91項離線測試通過，詳見[新增行為、版本雜湊與驗證](ORDER_NOTICES.md)。下方保留此前成交／平倉通知交付紀錄供追溯；目前檔案以新增說明的版本及SHA為準。

# 多空 Telegram 成交與平倉通知

77 回報換腳本後 77_BOT 不再通知，並確認設定位於腳本同資料夾 `config.json`。原 OPT01 沒有 Telegram sender；原 Long02 僅接掛單受理與部分警示，沒有實際成交及已驗證平倉回報。本版補上這些事件，沿用現有帳戶、策略、風控及主迴圈。

## 交付

|檔案|版本|SHA-256|
|---|---|---|
|`../opt01-partial-fill-1h/OPT01_Short.py`|`1.3.5-TELEGRAM-NOTIFICATIONS`|`ed900ec1625d215a642afdd04ea32fcafe7490a4bfaa08e19be1dd6839654c79`|
|`../long02-notifications/Long02.py`|`Long02-QUIET-ZH-1.1-TELEGRAM`|`68f0ae87819c29e78973226a8f07843fa8b69b75d281961684a8b2616cd7d8b5`|

通知程式各自內嵌，只需替換原兩個檔案；Long02 沿用原 `long02_risk.py`。沒有新增 pip 相依。保持原 `config.json`、交易狀態與風控帳本。

## 設定與使用

- `TG_TOKEN` / `TG_CHAT`，亦支援 `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID`；補充別名 `TELEGRAM_TOKEN` / `TG_CHAT_ID`。同名環境變數優先於 config。
- 若使用群組主題，可設 `TG_THREAD_ID` 或 `TELEGRAM_MESSAGE_THREAD_ID` 為正整數。
- 不要求把 Token、API key 或 chat ID 貼到聊天或 GitHub。此交付不包含真實設定。
- `python OPT01_Short.py --telegram-test` 或 `python Long02.py --telegram-test`：只呼叫 Telegram getMe 與 sendMessage，顯示實際 bot 名稱；不建立交易所 client，不需要交易所 API 憑證，不下單撤單。成功 exit 0、失敗 exit 2。
- 原實盤啟動指令不變。`--check` 不初始化 Telegram、不發通知；啟動時會顯示設定是否已讀取，這不等於已確認訊息送達。

## 通知規則

1. 已核對為本策略的原進場單累計成交張數增加，發「多單／空單｜部分成交／全部成交」、標的、累計張數、均價、台北成交時間。ACK 不冒充成交；Long02 舊掛單訊息明確改寫成「掛單已受理（尚未確認成交）」。
2. 平倉淨損益僅採既有已核對來源。Long02 需原出場鏈及費用核對完成；OPT01 需家族歸屬核對且持倉歷史 `type=2`，金額為該持倉的 `realizedPnl`。不把單次持倉淨損益冒充今日損益。OPT01 跨日基準缺失仍停開單，但已核對全平持倉的通知不必等待當日基準修復。
3. 首次啟用前的歷史成交和平倉不補發。之後重啟保留原追蹤起點與已通知紀錄；累計成交數量相同不重發，增加才再通知。並非逐筆成交明細串流，同輪多次撮合可能合成一次累計更新。
4. 各策略建立獨立 `Long02_telegram_<識別摘要>.sqlite` / `OPT01_telegram_<識別摘要>.sqlite`，用來存待送通知、成功回條及成交進度；不寫交易狀態。請保留通知檔，移動腳本資料夾時一起移動。更換 bot/chat/account key 會隔離為新的通知檔，不把舊收件者的待送訊息送至新收件者。
5. Telegram 網路傳送由背景執行緒處理，失敗保存並退避重試，遵守 429 retry_after。重啟回收逾時的發送中紀錄。失敗原因以簡短繁體中文顯示，遮蔽 token/chat；交易風控不因 Telegram 成敗而改變。
6. 本機去重不能保證 Telegram exactly-once：伺服器已收到但回覆遺失時，重試可能重複；成交／平倉訊息附穩定事件碼可辨識。程序關閉時背景停止，待送紀錄留待下次實盤啟動；不保證長期停機、超過交易所歷史保留範圍或被原核對流程擋住的事件能補齊。平倉核對不明時不推估獲利。

## 離線驗證

新增 `test_telegram.py` 20 項通過：兩檔持久去重、首次基準、重啟補讀、增量成交、無成交/非有限數值拒絕、平倉損益、429 重試、成功回條、逾時 lease 回收、路由隔離、設定別名、測試指令不建交易所 client、網路錯誤保密、資料庫故障隔離，以及兩策略原單歸屬與平倉 hook。

在隔離資料夾使用原配套 `long02_risk.py`，以虛構憑證、mock HTTP、禁止 socket 連線執行；不得拿生產設定跑此測試。測試指令：

```bash
python proposals/telegram-notifications/test_telegram.py proposals/opt01-partial-fill-1h/OPT01_Short.py proposals/long02-notifications/Long02.py
```

Long02 參數也可改為隔離副本絕對路徑，旁邊放既有風控模組。本公開 PR 沒有重新交付或改動該風控模組。

另重新執行原公開 OPT01 測試 33+16=49 項，以及 14 項本機私人回歸，全部通過；合計 83 項。公開可跑為 69 項，私人回歸資料未上傳。兩檔語法檢查通過。本次沒有真實 Telegram 送訊、沒有讀取使用者 config、沒有帳戶操作；尚不能宣稱 77_BOT 實際收到或 Grok 已同步。

Telegram API 契約：<https://core.telegram.org/bots/api#getme>、<https://core.telegram.org/bots/api#sendmessage>、<https://core.telegram.org/bots/api#responseparameters>。
