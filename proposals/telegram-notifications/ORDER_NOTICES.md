# 多空 Telegram 掛單與撤單通知

77 要求多空腳本也發出掛單、撤單系統通知。此次以目前交付的 OPT01 v1.3.5 與 Long02 1.1 為底補通知，未移入其他研究分支 v1.3.6 的歸屬候選，請勿以本通知版覆蓋該分支修正。

|檔案|版本|SHA-256|
|---|---|---|
|OPT01_Short.py|1.3.5-TELEGRAM-ORDER-NOTICES|94e82c17ddaf6895cfa940228c0563319a8c2aac037cf7ec0dc5648ac6d1d4c9|
|Long02.py|Long02-QUIET-ZH-1.2-ORDER-NOTICES|f3edf0c73414668c1c6050a8e63d4bb70eabc2b4882dc2b6b45a87ce0d6a496e|

## 使用
替換上述兩檔，保留同目錄 config.json、原 long02_risk.py、交易帳本及既有 *_telegram_*.sqlite，再依原指令重新啟動。無新增第三個必要模組。--telegram-test 仍只發測試訊息，--check 不啟用通知。首次升級不補發已存在的舊掛單受理或舊撤單；已有掛單之後被撤仍可通知。原成交／平倉通知及背景重試保留。

## 事件與確認
- 掛單受理：方向、標的、價格、張數；原下單有附掛參數時顯示止盈／止損。以原 ordId 去重，相同價格的不同委託仍各自通知；查單補認領時可補通知。ACK不冒充實際成交。
- 撤單申請：先記錄通知用追蹤資訊，依收到的 sCode/ordId 分別顯示「撤單申請已受理，等待確認」或「撤單未確認，等待查單」。不是撤單完成。
- 撤單完成：只在相同原單識別及方向查到 canceled/mmp_canceled 後顯示「已成交 X 張｜已撤回 Y 張」。原因來自本次策略撤單路徑：空單一小時部分成交、原TTL、日虧；多單原TTL、合約封鎖或持倉／保護變動。
- 撤單途中全成：回報「已全部成交，無剩餘委託可撤」，不顯示撤單成功。若原掛單由交易所回報取消、沒有本地請求原因，只寫原因未確認，不臆測手動或交易所規則。
- 查無、逾時、錯誤或錯誤單號不當作已撤。原交易所送單、撤單與保護管理決策不因通知失敗改變。

## 查單及持久化
使用原 Telegram SQLite 新增 order_notices 與獨立首次啟用時間，保留舊 outbox/fill_marks 及送達紀錄。通知入佇列與終態標記在同一SQLite交易。新追蹤只接受已有所有權核對的原進場單。
既有查單結果可直接更新通知；管理輪次之後對需核對的原 ordId 補唯讀GET。每輪最多3筆，正常觀察後30秒再到期，失敗至少60秒後重查。這不是精準即時推播；排隊、交易所或網路延遲會影響時間。補查不送撤單、不重開單、不修改交易帳本；補查是新增的交易所唯讀請求，仍有延遲及API負荷。
背景Telegram傳送沿用去重/重試，回條遺失仍可能產生重複訊息。需要腳本運行、設定有效且Telegram可連線；尚未在77實際帳戶或Telegram執行。

## 驗證
本次離線：新增22項掛撤單測試 + 原20項Telegram + 33項部分成交 + 16項時間核對，共91項通過，兩檔語法通過。覆蓋ACK/終態區分、部分成交餘額、撤單途中全成、錯誤單號、查無、重啟、首次升級、舊通知資料保全、查詢節流、不同委託同價、資料庫異常、TTL/day-loss及多單取消例外傳遞。未重跑此前14項私人回歸，不宣稱包含其中。
測試使用虛構資料、mock API且禁止socket，未讀真實config、不操作帳戶。Long02 使用原配套 long02_risk.py（SHA-256 437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f）；未修改或在本變更重發該依賴。

```bash
python proposals/telegram-notifications/test_order_notices.py proposals/opt01-partial-fill-1h/OPT01_Short.py proposals/long02-notifications/Long02.py
```

Long02測試路徑可指向隔離副本，旁邊放原配套依賴。完整回歸另執行既有三套測試；不是策略歷史回測，因此次改的是通知與唯讀查單。
OKX撤單API契約：<https://www.okx.com/docs-v5/en/#order-book-trading-trade-post-cancel-order>。
