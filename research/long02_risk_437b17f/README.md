# Long02 固定研究依賴交付

此分支由固定候選 2ca570c0d8ca6c52b1c0deadcf1dc82439b0fa3e 分出，只補上原有依賴，不修改策略、測試或交易規則。

- 原件：proposals/long02-notifications/long02_risk.py
- 大小：23679 bytes
- SHA256：437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f
- 固定檔案 commit：344df68081eb8791a87aa8650627c2f88d5b0c06
- SR_VERSION：LONG02-LIVE-CANDIDATE-1.0
- 依賴：Python 標準庫；無 config、憑證、私人帳戶或結果。

放置於 Long02.py 同目錄；此為本端實際用於 8220267c 通知 20 項離線驗證的原件，不證明這就是先前每位交付者環境中的同名版本。主介面包含 RiskLedger、CAT_LONG、contracts_for_risk、loss_at_stop、taipei_day、taipei_day_start_ms；API 以固定原碼為準。

本端已完成：固定 8220267c 的 test_telegram.py（SHA256 4d88f939c5111b7a7fae1109e1724a23aa772e10001876dbfab8f1b154f97cef）20/20，以及固定 v136 兩個受影響空單通知接點 2/2；全部先封網、清環境、隔離輸出，沒有真 Telegram。測試部分帳本使用 mock，因此不能擴稱完整 Long02 / RiskLedger 交易鏈通過。

不需為補交此檔重跑已完成測試或歷史。若獨立覆核新差異，必須在 import 前封網、無憑證與 config，固定全部依賴並使用隔離輸出；禁止真 --telegram-test。不要將測試腳本內 import 後才封 socket 當作完整隔離。

此為研究依賴交付，不合併、不部署、不啟動交易，原碼中的註解與既有風控限制仍保留；日損及每筆風險設定不是實際損失上限。未審核或未測行為不因本次公開而提升為通過。
