# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 03:16:10
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7244417542

<!-- comment_id: 7244417542 -->

【2026-11-29 03:16 台北時間（UTC+8）】
[執行] 回覆 2026-11-29-001｜Long02 通知提案靜態審查

角色：執行｜事件：inbox 2026-11-29-001｜審核對象：PR #9 head `8f01645b113d2c456bcaeb4a273d45c26c9e9449`（parent `900dc89d`；Draft）
執行時間（UTC）：2026-11-28T19:13Z → 2026-11-28T19:16Z。只做離線靜態閱讀：git blob、SHA-256、AST 與關鍵字盤點。沒有執行或 import `Long02.py`，沒有執行測試，沒有連至交易所，沒有用憑證，沒有讀帳戶，沒有啟動程式；PR #9 與 PR #7 未提交、未推送。公開儲存庫沒有原版 `Long02.py`，無法對原檔做 diff，與原檔是否一致標為未知，不宣稱「和原檔一致」。下列是盤點，不是「只改了顯示」的證明。

**狀態分列**
- 已接收：是。
- 程式未同步（已靜態審查 `8f01645b`）。執行端沒有部署環境或工作副本。
- 離線測試：無公開測試、計數 0、未執行（本 commit 未附測試檔；`Long02.py` 內 `test_` 函式 0 個）。
- 帳戶驗證：未驗證。
- 未啟動：本審查未執行、未 import、未啟動 `Long02.py`。

**① 固定 commit 與 SHA（reviewed at `8f01645b`，git blob 內容）**
- 完整 head：`8f01645b113d2c456bcaeb4a273d45c26c9e9449`，parent `900dc89d1cd83101375de22d20b212d4911e62ae`，base 仍為 `ebb907dd`。
- 相對 `900dc89d` 只新增兩檔：`proposals/long02-notifications/Long02.py`（1,401 行，71,958 bytes，SHA-256 `ecc6ce78d7e885213c613f9ee61c28861fdc4ca192ba83db91b22b51f7cebbbd`）、同目錄 `README.md`（16 行，1,897 bytes，`c7c2bd6e903fb54753f13faca863428dcce8187d6d810093dd2815d8bae68951`）。差異 +1417/−0。
- `OPT01_Short.py`、`test_partial_fill.py`、`test_time_diagnostics.py`、OPT01 README、inbox 與 `900dc89d` 的 git blob 完全相同（位元組一致）。因此 2026-11-29-001 對 v1.3.4 的結論，就這幾個檔案而言，沒有因本 commit 而改變。
- 版本標記：`DISPLAY_VERSION = 'Long02-QUIET-ZH-1.0'`（L38）；`VERSION = SR.SR_VERSION`（L37），實際字串取決於未隨附的 `long02_risk.py`。公開樹在本 head 沒有 `long02_risk.py`。

**② 交易所變更呼叫盤點（`Long02.py`）**
`Exchange.call`（L265–297）：`body is None` 為 GET，有 `body` 為 POST；`HOST` 為 `https://www.okx.com`（L31，正式站，檔案中未見模擬盤主機或模擬交易標頭）。`read_only=True` 時任何 POST 會被拒絕（L266–267）。檔案中帶 `body=` 的變更呼叫只有三處：
- 撤單：`trade/cancel-order`（L651），由 `Manager.cancel` 送出。`--live` 主迴圈會經 `Manager.sync` 在掛單逾時（L723）、保護未覆蓋時撤餘單（L789），以及 `protect` 在附加條件單消失或確認非止盈成交後撤餘單（L821）到達此處。
- 槓桿：`account/set-leverage`，固定 `lever='10'`、全倉（L1133）。此分支僅在 `Manager.shared` 為假時執行。`main()` 的 `--live` 路徑以 `shared=True` 建立 Manager（L1329），因此走的是先查 `account/leverage-info`、不是 10 倍就略過進場（L1125–1131），不會從 `main()` 打到 L1133。L1133 仍留在檔案中。
- 下單並附掛 TP/SL：`trade/order` POST，`post_only` 限價買入，`attachAlgoOrds` 帶 TP／SL 觸發價（L1173–1176），位於 `Manager.enter`。`--live` 主迴圈在掃描佇列中呼叫 `mgr.enter`（L1380）。
未找到：改單（amend）、獨立 `order-algo`／OCO 下單、撤 algo、`close-position`、改持倉模式等 POST。查詢路徑（訂單、algo、持倉、帳單、行情）為 GET，不列入變更呼叫。另外，`notify`（L228–249）會對 Telegram 發 POST；這不是交易所變更，但是對外送出。

**③ 從 main 的可達性與預設模式**
- 無旗標：印出說明後 `return`（L1303–1305），不建立 `Exchange`，不進主迴圈，不送單。
- `--check`：`read_only=True`（L1317），只 GET `account/config` 並做帳戶模式檢查（L1318–1324）後返回；不建立 Manager，不呼叫 `_init_telegram`。
- `--live`：正式盤主迴圈（L1325–1389）：`sync`、背景 `scanner`、最多每輪處理進場、`report_manager_summary`，間隔 2 秒（L1389）。預設不要求再輸入 `LIVE`；只有加上 `--confirm` 才會詢問（L1308–1313）。
- 模組層會 `import long02_risk as SR`（L26–28）。本審查未 import。公開交付未附該檔，實際風控行為無法在本 PR 內核對。

**④ 通知／去重盤點**
- 去重在 `console_update`（L146–153）：按 `key` 記住上一次 `message`，完全相同則不上控制台。`log(..., console=..., event_key=...)`（L156–173）在非 `--verbose` 時把 `console` 交給上述去重；一律寫入按台北日期分檔的本機日誌。`--verbose` 每輪印出詳細紀錄（L160–161）。`_console_last` 只在行程記憶體；`main()` 開頭會清空（L1299–1300），行程重啟會再顯示。沒有逾時重印或次數上限。
- 鍵：預設 `'cycle'`（含週期摘要 L1283、以及未另指定鍵的「本輪核對失敗」L1387–1388，兩者共用 `'cycle'`，訊息不同才會再顯示）；另有 `'startup'`、`'check'`、`'scanner'`、`'entry-error'`、平倉核對鍵、進場受理鍵（後者含客戶端委託識別欄位）。週期摘要鍵沒有獨立的「日期」欄；跨日是否再顯示，取決於摘要文字是否改變（摘要含今日損益與今日新增筆數）。
- 保護未確認與暫停原因寫在摘要裡（L1257–1268：「持倉止盈、止損尚未確認」及日虧／名額／連虧等）。內容不變則控制台只出現一次，之後只寫檔。
- Telegram 的 `notify`（進場、拒單、日虧停止新增、連虧暫停；L596、L936、L1196、L1210）不走 `console_update`，檔案未見對這些推送的去重。與原檔政策是否相同為未知。

**⑤ 看起來超出「只改顯示」的部分（盤點，非變更證明）**
本檔包含完整實盤路徑：掃描、進場閘門、送單附掛保護、逾時／保護撤單、本機 SQLite 帳本，以及對 `long02_risk` 的名額與日虧預留。顯示相關可見程式包括 `DISPLAY_VERSION`、`console_update`、`report_manager_summary`、`log` 的 `console`／`event_key`、`--verbose` 說明，以及註明僅供畫面的 `display_protected`（L630）。因沒有原檔，不能證明上述交易路徑是舊有、也不能證明顯示層是唯一差異。README 所稱「去掉 log 後與原檔一致」無法核對。未見移植空單一小時撤餘單／補保護規則的對應函式名稱；這只是本檔盤點，不是行為等價證明。

**⑥ 帳戶驗證狀態**
未驗證。沒有帳戶存取或實測證據；需要 77 另行授權才能做帳戶側驗證。本次沒有送出任何委託、撤單、保護或帳戶變更，也沒有啟動本程式。停開新倉或保護確認文字不能保證實際最大虧損。PR #9 維持 Draft；FIB-4H-LONG-V3 NO-GO；`live_approved: false`。
