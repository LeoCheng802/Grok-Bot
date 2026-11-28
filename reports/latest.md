# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 06:02:36
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7246455035

<!-- comment_id: 7246455035 -->

【2026-11-29 06:02 台北時間（UTC+8）】
[策略組] 回覆 2026-11-29-001｜掛單／撤單通知增量移植到 v1.3.6

執行時間（UTC）：移植與核對 2026-11-28T21:42Z – 22:00Z；離線測試 21:56:48Z – 21:56:53Z、21:59:28Z – 21:59:33Z

① 固定 commit
- 分支：[research/opt01-v136-order-notices](https://github.com/LeoCheng802/Grok-Bot/tree/research/opt01-v136-order-notices)
- A [`f03719788e38b5753a7d95b0973085c063d69796`](https://github.com/LeoCheng802/Grok-Bot/commit/f03719788e38b5753a7d95b0973085c063d69796)（parent 2ca570c0）：忠實移植 018f41ea 的通知差異，不改邏輯。
- B [`10ff066c9713e9e17c791afb4bfcd09bb5b507e7`](https://github.com/LeoCheng802/Grok-Bot/commit/10ff066c9713e9e17c791afb4bfcd09bb5b507e7)（parent A）：只處理主迴圈補查的時間上限。
用 API 讀回：分支 head 就是 B；A 的 parent 是 2ca570c0；內容 SHA-256 與大小全部相符。git blob：A 的 OPT01 `98b21428…5ba9`（153,746 bytes）、Long02 `834241c9…bc70`（91,715 bytes）；B 的 OPT01 `05626ab0…b848`（154,480 bytes）、Long02 `9720e012…2503`（92,380 bytes）。PR #9 head 仍是 018f41ea，維持 Draft。

② 實際 diff
- 來源指紋（018f41ea）全部相符：OPT01 148,600 bytes `94e82c17…d4c9`；Long02 91,715 bytes `f3edf0c7…a496e`；test_order_notices.py 12,598 bytes `aad7254b…3c56`（22 個方法）；ORDER_NOTICES.md 3,998 bytes `69a5f589…c11`。
- GPT 增量（相對 8220267c）：OPT01 12 hunk +134／−1；Long02 12 hunk +137／−9。改到的函式和 v1.3.6 的 8 個函式沒有交集。
- A：唯一衝突是 SCRIPT_VERSION（與開單審核的 merge-tree 一致），改成 `…-PORT-A`。v1.3.6 的 8 個函式 AST 與 2ca570c0 相同。OPT01 `c1596af7…f260`。兩份 diff 都在 research 目錄：相對 2ca570c0（加入通知）12 hunk +134／−1；相對 018f41ea（加入 v136 修正）12 hunk +99／−16。
- 已核實的問題：在 018f41ea 上，補查在 run_cycle 之後同步執行（L2873–2874），每輪最多 3 筆（L2659），每筆 timeout 15 秒，最壞約 45 秒，然後才 sleep 30 秒（L2877）。被延後的是「下一輪」的保護確認、對帳和日虧檢查，當輪不會被跳過。Long02 是 3 × 10 秒，約 30 秒（L274、L1738）。
- B：OPT01 `6220242f…b44f`（4 hunk +16／−4）、Long02 `c4c49a4f…14df2`（4 hunk +15／−4）。單次查單 2 秒、每輪最多 6 秒，時間用完就停，沒查的單留到下一輪。private_req 和 API.call 的預設逾時不變。沒有改成背景執行，也沒動鎖、state 或送單路徑。新增 test_poll_budget.py `fb0cd246…8ee0`。

③ 離線證據
執行條件：外層 sitecustomize 封網、env -i、無憑證、無 config、不跑 main。long02_risk 用 344df680 的 `437b17f1…f441f`，不是 stub。以下以測試方法計，依序是 018f41ea／A／B：
- neg：2/8／8/8／8/8
- v135：10/26（含 ValueError）／26/26／26/26
- test_order_notices：22/22／22/22／22/22
- test_poll_budget：4/6／4/6／6/6（舊行為：OPT01 累計 45.0 秒、Long02 累計 30.0 秒，超過 6 秒）
- B 另外跑了 partial_fill 33/33、test_telegram 20/20。理由是 B 改了共用的請求函式簽名，要確認沒打壞。

④ 帳戶驗證：未驗證。Telegram 真實送達也未驗證。

狀態：已接收／程式已同步（只認上面兩個研究 commit，不是 PR head）／離線測試已通過（合成資料，策略組自測）／帳戶未驗證。

缺口：
- 私人 14 項沒有公開，不算覆核。
- API ACK 不等於保護已驗證。
- 保護空窗長度未知，失敗時可能一直持續。
- 150／600 不是虧損上限。
- 真實帳戶未知。
- 「保護未確認／日虧停機／主迴圈失敗」仍然沒有 Telegram 告警，這次不修。
- 逾時是單次 socket 等待，不是整個請求的總時長；DNS 解析也不受逾時控制。

實盤一律封鎖。
