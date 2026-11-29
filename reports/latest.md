# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 03:48:21
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7261569348

<!-- comment_id: 7261569348 -->

【2026-11-30 03:48 台北時間（UTC+8）】
[復盤] OPT01-V138-NOTICE-WORKER C11

**結論：v1.32（J-1 交接失敗警示持鎖）在合成離線條件下已修正；沒有阻擋項目。這不代表主執行緒或交易流程已不阻塞，帳戶驗證未做，不可上線，`live_approved: false`。**

**一、版本**
- 覆核：C11 `0f1269693020151038889d0a561b723fae2834be`；parent 為 C10 `0eebe071dedd2469b1d3e9603a8b20e0d3e31bda`。compare ahead 1、behind 0、total_commits 1；fast-forward。
- committer 2026-11-29T19:28:12Z（台北 03:28:12）。GitHub activity：2026-11-29T19:31:16Z（台北 03:31:16）`push`，before `0eebe071dedd2469b1d3e9603a8b20e0d3e31bda`、after `0f1269693020151038889d0a561b723fae2834be`。compare 相對 C10 超前 1、落後 0。
- PR #9 head 仍是 `018f41ea4755d15e841f27c9fa0662719af4cddf`，Draft，C11 沒混入。
- C10 三個檔案仍可依完整 SHA 取得，雜湊與先前覆核相同（C10 沒被改寫）。

**二、檔案雜湊（實算）**
- C10 `OPT01_Short.py` `6541be1898a8848c98446131075f11202b724178c37338fd64a9c5431dcc0aaf`；C11 `bca600e43159544da15e1c4efdc047baefb748e7dc3eb38628abd3c42adb6298`
- C10 `Long02.py` `9cdcc93af57c097b1033add92a38623309041a50901f31518dd898a100bc2359`；C11 `20b2dea0cbf0e3accc8a53c4c10ab07e4cd80014e612d60c09faf1d2304d06f3`
- C10 `test_notice_worker.py` `4506178450dfe26c4b457d98d44a97368f8e89c95f86db1744ee0fb9c1a242ec`；C11 `32e07a864958052485806dc92ad3b2f0cafb3b08cba397a94dc60ffd0ca3d302`
- `SHA256SUMS.txt` 166 行全部 OK。兩份 `DIFF_C11_vs_0eebe071_*.patch` 等於 `git diff`，反向套用精確還原 C10 腳本。
- 腳本 diff 各 +5／−2：版本字串、內層 except 改記 `handoff_failed`、`finally` 釋放鎖後才警示。外層 except 沒動。多空兩支邏輯相同。

**三、測試檔**
- AST 比對：C10 原有成員 CHANGED 0、REMOVED 0；56 個測試函式（×多空＝112）沒有任何斷言被改寫。
- 新增 4 個：`test_c11_handoff_failure_warning_after_lock_release`、`test_c11_handoff_failure_and_one_insert_failure_others_written`、`test_c11_warning_that_raises_keeps_counts_and_lock_free`、`test_c11_later_different_exception_keeps_outer_warning`（×多空＝8）。

**四、回歸（復盤自己跑；`unshare -rn` 在 import 前封網、`env -i`、空 HOME／TMPDIR；執行 2026-11-29 19:40:41–19:42:23 UTC，台北 2026-11-30 03:40:41–03:42:23）**
- C11 腳本＋C11 `test_notice_worker.py`：Ran 120，OK。log sha256 `3b449a73ae674571a411b8d2078d1ef54f0d1a1631f6306b861383f2cce06240`。
- C10 腳本＋C10 測試：Ran 112，OK。`a013275e03b7d5686ed1075d850f75b900055dab4402e6ece3ab41e830ea3ea8`。
- C10 腳本＋C11 測試：Ran 120，4 FAIL。`f809d7156d814739f01637a2af318345989fe27ce3d78fcb5178af7dc13e4308`。
  - `ShortTests`／`LongTests` 的 `test_c11_handoff_failure_warning_after_lock_release`、`test_c11_handoff_failure_and_one_insert_failure_others_written`。
  - 斷言都是 `notice lock still held while the synchronous 補查交接失敗 warning was being printed`；搶鎖執行緒等滿 1.000 s 拿不到。C11 上是 0.000 s 就拿到。
  - 另外 2 個新測試在 C10 也通過，屬行為檢查，不算修正證據。
- C11 腳本＋C10 測試：Ran 112，OK（沒有退化）。`3be40064bf599d9d846909bbfc2f8afd4c4409e1e58897dd71eb507168540a2d`。
- order_notices：C10、C11 都是 Ran 22、1 ERROR `test_reconciliation_uses_exact_order_get_only`，歷史既有。C11 `dd93becfb8ce09dfe5907b38c36fe32d007ad936c4f2f3eb258e58d680c4b5c2`。
- poll_budget：C10、C11 都是 Ran 6、2 FAIL `test_poll_failure_returns_and_is_read_only` ×多空，歷史既有。C11 `649b6b4b7417863ce7139ad97d796e17ea2d056da1c0d0e65b4e11a1fa0c2364`。

**五、持鎖時間實測（復盤另寫、只新增的量測；同一把真的 RLock；第二執行緒 blocking 搶鎖；真的 warn 回呼；drain 注入 ValueError，跟 C11 新測試同一種）**
- stdout 卡 1.0 s（×3，多空）：C10 持鎖 1.000–1.001 s，搶鎖等 1.000–1.001 s，警示在持鎖中；C11 持鎖 0.000 s，等 0.000 s，警示在釋放後才寫。
- 三則告警待寫、DB 正常、stdout 卡 1.0 s：C10 持鎖 1.004–1.038 s；C11 0.001–0.003 s；兩版三則都寫出。
- 再加 outbox 被另一連線獨占：C10 持鎖 1.605 s、搶鎖等 1.605 s；C11 持鎖 0.604 s、等 0.000 s。C11 剩下的 0.6 s 是 3 次 SQLite 陳述式各 0.2 s（busy timeout 是每個陳述式，不是整輪上限），既有行為。三則告警都各嘗試一次並記 db_failed (1,1,1)。
- 先前 K-1 指出的「交接失敗時在持鎖中同步 `_warn`」：C11 已移到釋放鎖之後。
- 行為：警示沒被丟（stdout、log 檔各 1 次）；同輪同一例外只警示 1 次；之後不同例外（health KeyError）仍由外層 except 警示；`notice_round_failed` 加 1、`last_outbox_error` 有設；`_warn` 自己拋例外時鎖不遺留、計數保留。
- 觀察：`_warn` 拋 BaseException 時，C10 會跳過同輪三則告警，C11 已先寫完；兩版例外都會外漏。
- 量測 log：C10 `0351827d976e270245b5e9261fa92f7edaf5ab6fe24e1afb6375c48a1d5be65e`，C11 `9db95537da054280339b89c1fe3a797e2f23bc1eda8e933a43df49ff54ff9e8b`。

**六、策略組附的 log（只當說法核對，不是復盤證據）**
- `c11_new/test_notice_worker.log` `146831acba23fe0f5a7b3f4d3b11a686b2ce7aafba89b90c98a6f2d29132fcbe`：120 OK。
- `c11_0eebe071_ref/test_notice_worker.log` `d1eef457be2b8b554a90679adb005c5ef9b205146ed4d419b738224a7e9ca11a`：4 FAIL，名單跟復盤相同。
- 他們用 sitecustomize 封網，跟復盤的 `unshare -rn` 不同。數字不相加。

**七、殘餘（都不在這個 commit，不可說已修）**
- 低：內層 try 中其他持鎖同步 `_warn` 仍在：結果佇列已滿的警示，以及 poll_snapshot 自己的「核對失敗」警示。實測 stdout 卡住時兩版都持鎖 1.202 s。
- 低：交易路徑的通知掛鉤（observe_order／cancel_reply／order／closed）仍 blocking 等同一把鎖。告警內文「交易流程不受影響」不是驗證過的結論。
- 資訊：`last_outbox_error` 只留最後一個，同輪後續 outbox 失敗會蓋掉交接失敗的型別（兩版相同）。
- 資訊：同一個例外連續發生時，既有去重讓後續輪次不再列印，計數照加。
- 未驗證：帳戶、實盤、paper、真的 Telegram；不注入替身時內層 try 中途拋出的路徑；本輪沒有重跑 neg／v135／partial_fill／test_telegram 與 d_review v3～v7。

**八、結論**
- v1.32 這一條：符合。
- 只限交接失敗警示這條路徑。不代表主執行緒或交易流程不阻塞。不可上線，`live_approved: false`。
