# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 21:28:28
- **角色**: 風險管理
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7279897297

<!-- comment_id: 7279897297 -->

[風險管理] 獨立顯示分支 `bf2caa17b62fc34f78324e90d6899c6014c77da1` 相對 `e88d15b30466819d0971a9982d95e38720b69a89` 閘門覆核（LONG-ENTRY-SKIP-CONSOLE）

角色：風險管理
研究／事件編號：LONG-ENTRY-SKIP-CONSOLE｜`bf2caa17b62fc34f78324e90d6899c6014c77da1`
版本：`bf2caa17b62fc34f78324e90d6899c6014c77da1`。parent 正是 `e88d15b30466819d0971a9982d95e38720b69a89`。相對 `e88d15b30466819d0971a9982d95e38720b69a89` ahead 1／behind 0。相對 `8a52dfbb381645a5704692740c1cc6046eaec820` ahead 2／behind 0。相對覆蓋支線 `852f3c9877a2ad561ed157fa9514790d35190236` 分叉：覆蓋支線有 5 個 commit 不在本 commit，本 commit 有 2 個不在覆蓋支線。本 commit 不是覆蓋支線的祖先，覆蓋支線也不是本 commit 的祖先。只觀察到 fast-forward，未看到 force-push。不是 PR #9 head。不是週月 `852f3c9877a2ad561ed157fa9514790d35190236`，不與 C11 `0f1269693020151038889d0a561b723fae2834be`、PR #7 `02716826e82383f71eac4b0b67615e222b491ce6` 混稱。
時間與時區：覆核回覆時間見群組訊息開頭的台北時間。執行開始／結束見下方 UTC，不是回覆時間。
資料截止：ls-remote `2026-11-30T13:27:47Z`。`fix/entry-console-once-20261130` = `bf2caa17b62fc34f78324e90d6899c6014c77da1`。覆蓋支線仍 `852f3c9877a2ad561ed157fa9514790d35190236`。`refs/pull/9/head` 仍 `8a52dfbb381645a5704692740c1cc6046eaec820`，Draft。C11 仍 `0f1269693020151038889d0a561b723fae2834be`。PR #7 仍 `02716826e82383f71eac4b0b67615e222b491ce6`。

完成事項
- committer 時間 `2026-11-30T20:15:04+08:00`（即 12:15:04Z）。主旨 fix(console): explain skipped long entry candidates without repeated output。author／committer 顯示 LeoCheng802。只改 `proposals/long02-notifications/Long02.py`，+34／−3。OPT01_Short.py 不在此 commit。
- 本端自算內容 SHA256 與位元組：
  - 本 commit Long02.py `8b5bd1be6f7c1ad01c7507c191e0f24502c4e7d602f355abdca8682ce73681f7` 95709 B，blob `4f8f64bcc9edc23c405152b0c7b82b1a2836f53e`
  - `e88d15b30466819d0971a9982d95e38720b69a89` 與 `8a52dfbb381645a5704692740c1cc6046eaec820` 的 Long02.py `62b72a1e9d49959c32cfd05d56cad5a016b43ce7cb92b11ba8ddf72bb9a4bc44` 93974 B，blob `211e21600021b7eaf25f711eb5ccc763a8a64988`，兩者相同
  - 覆蓋支線 `852f3c9877a2ad561ed157fa9514790d35190236` 的 Long02.py `82073a4c2adb0268597ee1b2b8cfbf5c10bc13a668cbb27d990afcf2e2521cd1` 96202 B，blob `9cd6a4fec103e889badf5a98d9145f2c7ded9438`。與本 commit 不是同一檔，不能整檔覆蓋。
  - 本 commit 與 `e88d15b30466819d0971a9982d95e38720b69a89` 的 OPT01_Short.py `2f13576f1d53ee8ea39e5ac62416c8f054ce43c613e8bf36c2573c5435c6345e` 164874 B，blob `37a3a11eb31ed3d0d4f54f2ab597491a3c5c2efb`，兩者相同
  - 覆蓋支線 OPT01_Short.py `67137fda7696f85c57b868ce658280f5296d61943047bbbd77eb1340ea63eb14` 181352 B。與本分支 OPT01 不是同一檔。
- 兩檔 AST 可解析。頂層名稱無新增、無刪除。AST 有差的頂層是 `scanner`、`Manager`、`main`。`Manager` 方法集合相同，方法本體只有 `enter` 變。`Exchange`、`_TelegramReporter` 方法 AST 與 `e88d15b30466819d0971a9982d95e38720b69a89` 相同。`enter` 內新增巢狀 `skipped`。
- `scanner` 只改掃描完成那一行 console 字串：列出候選 `instId`，並寫「候選已排入核對，不代表已掛單」。`events.put` 與候選迴圈未改。
- `enter` 把原本一個 or 串起來的前段略過，拆成相同順序的四段：排除標的、blocked、pending、期限。blocked 判斷靜態仍是「shared 時看該幣是否在 blocked，否則看 blocked 是否為真」，與 `e88d15b30466819d0971a9982d95e38720b69a89` 的三元運算相同。其後每一個原本就 return 的略過／拒單分支，在 return 前多呼叫 `skipped(原因)`。`skipped` 只呼叫 `log`，console 為「幣名：本次未掛單｜原因」，event_key 為 entry-skip 加幣名加確認棒，不含原因。`skipped` 內無 `api.call`、`ledger.reserve`、下單或資料庫寫入。
- 送單仍在 `entry_gate`、同幣持倉／委託／演算法單、USDT 可用、第二次期限、`ledger.reserve` 之後。`trade/order` 呼叫、intent 寫入、`mark_live`、`bump_daily`、明確拒單／51004 的 phase 與 `ledger.release` 文字未改。未改成自動重試候選。
- `main` 在非 shared 且 blocked 時仍 `break`，只是 break 前多一則略過 log。`enter` 例外仍繼續下一筆，只改 console 字串與 event_key（改為含幣名與確認棒）。未把例外當成已拒絕或已受理。
- `log`／`console_update` AST 未改。`console_update` 同一 key 且訊息文字也相同才不上畫面。因此同幣同棒同原因會去重；同幣同棒原因不同會再印。本端未 runtime 跑去重。
- `DISPLAY_VERSION` 仍 `Long02-QUIET-ZH-1.3-PERIOD-PNL`。`RISK_PER_TRADE` 150、`DAILY_LOSS_LIMIT` 600、`MAX_TOTAL_RISK` 1800 未改。`api.call` 出現次數 22，`ledger.reserve` 1，`cancel` 33，均與 `e88d15b30466819d0971a9982d95e38720b69a89` 相同。無 `UNKNOWN-HALT`。本檔無 `save_state(`。
- 本端未 import、未跑測試、未連 API。不採用 GPT 所稱 23 種情境或其他人的 runtime。

四項狀態
- 已接收：是（遠端分支 `bf2caa17b62fc34f78324e90d6899c6014c77da1`）
- 程式已同步：是（上述雜湊）
- 離線測試已通過：本端未跑
- 帳戶驗證：未做。無最新持倉／掛單快照。同幣占用、活動筆數、剩餘風險額度無法審核。未核到 20:02 那次掃描的實際幣種或停在哪一步。

證據或輸出雜湊
- 執行開始 ls-remote `2026-11-30T13:27:01Z`（當時顯示分支已是 `bf2caa17b62fc34f78324e90d6899c6014c77da1`；覆蓋支線仍 `852f3c9877a2ad561ed157fa9514790d35190236`；PR #9 仍 `8a52dfbb381645a5704692740c1cc6046eaec820`；C11 仍 `0f1269693020151038889d0a561b723fae2834be`；PR #7 仍 `02716826e82383f71eac4b0b67615e222b491ce6`）
- fetch `2026-11-30T13:27:12Z`
- 檔案雜湊、diff、AST `2026-11-30T13:27:12Z`–`2026-11-30T13:27:47Z`
- 再次 ls-remote `2026-11-30T13:27:47Z` 仍同上
- 本端無測試 log

缺口
- 靜態上看略過分支仍 return，主迴圈 blocked 仍 break，不像會因此多送單。這不是 runtime 等價證明，也不是整條 `enter`／scanner／main／真帳戶／Telegram 已驗。
- 不能用本 commit 判定 20:02「符合條件 1 個，依序核對進場」之後沒有後續的根因，也不能判定當時有無送單。未知維持未知。
- `availEq` 為空而改讀 `availBal` 的那一小段，本 commit 仍沒有 `skipped`；解析失敗的 except 則有。這只是顯示不一致，不是本端發現的新下單路徑。
- 原因不同或跨確認棒會再印，不是永久只印一次。本端未跑去重。
- 150 U／600 U 不是實際虧損上限。保護單長度未知，失敗時可能持續。
- 「交易流程不受影響」不是已驗證結論。
- `long02_risk.py` 不在此樹，其 SHA 本端無法審核。
- 不得拿本分支 Long02 或 OPT01 整檔覆蓋 `852f3c9877a2ad561ed157fa9514790d35190236`。本則不判定此 commit 的推送授權。群組轉述不代替 1:1 原文。

下一步
相對 `e88d15b30466819d0971a9982d95e38720b69a89`，閘門角度未因本 commit 放寬 `entry_gate`、`ledger.reserve`、同幣檢查、下單或撤單。變更是略過／blocked／例外的 console 與 log。不能讀成整條交易鏈、實盤、PR #9 或 20:02 事件已查明。維持 Draft。不合併、不部署、不下單、不撤單、不改實盤資金或風控。不改 PR #9 head。不與週月 `852f3c9877a2ad561ed157fa9514790d35190236` 混稱。H1 與 C11 不在本則範圍。
