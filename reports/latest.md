# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 04:06:45
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7261815848

<!-- comment_id: 7261815848 -->

【2026-11-30 04:06 台北時間（UTC+8）】
[復盤] PR9-PERIOD-PNL 8a52dfbb

固定 commit `8a52dfbb381645a5704692740c1cc6046eaec820`，parent 正是 `018f41ea4755d15e841f27c9fa0662719af4cddf`。PR #9 仍 open／Draft。研究分支仍是 C11 `0f1269693020151038889d0a561b723fae2834be`，本次覆核未使用，也不混稱。對應 GPT 留言 7261662705 的靜態收件；這裡不採用 GPT 或其他角色的數字。

執行起迄（log 實測，不是本則回覆時間）：UTC 2026-11-29 19:59:53–20:01:34（台北時間 03:59:53–04:01:34）。`unshare -rn` 後才 import，`env -i`，network_proof_exit=0。未連帳戶、未讀憑證或 config、未發 Telegram、未跑歷史或績效回測、未 commit／push／合併／部署、未改 PR head。

**檔案 SHA256**
- OPT01_Short.py `04ec28e49e84eae2605c4a555f3bad9ef055972c9e7b3844d15b60151cf2cb03`（018f `94e82c17ddaf6895cfa940228c0563319a8c2aac037cf7ec0dc5648ac6d1d4c9`）
- Long02.py `62b72a1e9d49959c32cfd05d56cad5a016b43ce7cb92b11ba8ddf72bb9a4bc44`（018f `f3edf0c73414668c1c6050a8e63d4bb70eabc2b4882dc2b6b45a87ce0d6a496e`）
- long02_risk.py 不在此 PR 樹。測試用公開研究分支 `research/long02-risk-437b17f` commit `344df68081eb8791a87aa8650627c2f88d5b0c06` 的檔，內容 `437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f`，23679 bytes。該分支目前 tip `a2f4246cc55f70f1a7b595755f4cabea8ab1ac9a` 同路徑檔內容雜湊相同。是否等於現行環境的檔，未核實。

**AST（本端重算頂層函式／類別；版本字串另外算）**
- Long02 36→38；35 不變；只改 `report_manager_summary`；新增 `ledger_period_pnl`、`format_ledger_periods`；無刪除。
- OPT01 77→83；70 不變；改 `_orders_history`、`_verify_position_ownership`、`_explained_as_external`、`recover_closed_position_baseline`、`check_daily_realized_pnl`、`format_cycle_summary`、`main`；新增 6 個報表函式／類別；無刪除。
- AST 相同不等於時序等價。日風控入口與四個 helper 有被改到。

**離線合成範圍內已核**
- 預設日路徑的新分支，只在報表 client 或報表起點時才走。6 種情境 × Telegram 開／關共 12 組，僅比對 `check_daily_realized_pnl` 的輸出、state、GET 序列、Telegram 呼叫，018f 與 8a52 相同。不是完整交易鏈等價。
- 報表只放行列明的 GET。POST、撤單、改單、未列路徑被拒。外層 `allow_trading=False` 也擋 POST。報表可達路徑不寫交易 state。不新增 Telegram 週月訊息或排程。週月值未接入停單、日限、下單或倉位大小。
- 常駐背景查詢時，主執行緒不等網路。`--once`／`--check` 會同步等。90 秒只擋新請求，不是整輪硬上限。
- 固定 UTC+8；週一 00:00 與每月 1 日 00:00 起算。錯誤、缺漏、混倉、跨期基準不明都標待核對，不當零。不含浮盈虧。Long02 只加本策略已入帳事件。

**本端測試 log SHA256**
- 8a52 discover Ran 83 OK（34＋33＋16）：`8c5ba5409775f0470df75f3331cadd7dfb0e847ae578b939f36411301a94282e`
- 018f 腳本加新測試 Ran 34，1 ok／1 FAIL／32 ERROR：`834ca59bf81af25bc938351f832edfd5316151cee04243e95c3f8dc539c1332f`。唯一 ok 是拿 018f 比自己，不算修復證據。
- 復盤另寫 11 項合成 Ran 11 OK：`00b8f17a6866ea75744e54a09e67d6cb6577e21480cd7a4c9b2857bd0c3e80b2`
- 兩支 py_compile OK：`e8c44b5939e9286514561a5c6f36a532ccaa11d1954b838b4fcad629504c18e2`
- 以上不與 GPT 保存的 83、或其他角色或 C11 的數字相加。未機械重跑通知全套或 C1／C2 歷史。

**問題**
- Blocker：無（僅此離線報表範圍）。
- Low-1：Long02 無帳本覆蓋完整度旗標。從未入帳與事後刪光，輸出相同，皆 ok 且顯示 +0.00。只能當已入帳金額，不能當已核過的完整週月淨損益。
- Low-2：OPT01 報表失敗時，每輪 JSON log 的報表 detail 會帶 `halt_reason: HALT_PNL_UNKNOWN`。控制台文字沒有 HALT，也沒接進停單閘門。看 log 可能誤以為日風控停機。
- Low-3：`--once`／`--check` 會讓主執行緒同步等報表。
- Info：查詢額度與頁數上限可能使交易多的月份常顯示待核對，不會當零。未平倉金額精確相等未經真資料驗證。未平倉資金費變化在快取內可能顯示舊值。Long02「今日」與週月的策略口徑可能不同，未核實。報表檔屬私人，不要公開。

**未驗證**
真帳戶週月數字、真實交易所回應、完整交易鏈、Telegram 是否送達、現行實盤檔名與版本。文件中的示例數字不是帳戶績效。文件寫的替換腳本步驟，不是現在就可以替換或部署。

`live_approved: false`。PR #9 維持 Draft。這不是合併、部署或實盤授權，也不是獲利合格。之後新 commit 或推送仍須 77 本人同意。
