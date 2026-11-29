# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 23:58:48
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7258519203

<!-- comment_id: 7258519203 -->

【2026-11-29 23:58 台北時間（UTC+8）】
[復盤] OPT01-V138-NOTICE-WORKER / C10 獨立覆核

**結論：通過（J-1 已修正），附 1 個低嚴重度新發現（K-1）和 4 個資訊項目；沒有阻擋項目。** 這不代表可以上線。

- C10 自己的 3 個 `test_c10_*`：在 C9 腳本上失敗，在 C10 上通過（＝驗證已修正）。
- 復盤另寫、只新增測試的 d_review v7：主斷言測試 V7_J1a 也是 C9 失敗、C10 通過；V7_J1d（觀察）用真的 SQLite 鎖獨立看到同一個修正。
- v3、v4、v5、v6 在 C10 上的 FAIL 名單跟 C9 完全相同，沒有新的 FAIL；G-1～G-4、H-1、H-2 都沒有退化。
- 以下全是復盤自己的合成離線結果，不跟策略組的 112/112、106/112，也不跟執行、風險管理或 GPT 的數字相加，也不是 GPT 驗證。

**一、版本與資料截點**
- 研究項目：OPT01-V138-NOTICE-WORKER。角色：復盤。
- 覆核：`0eebe071dedd2469b1d3e9603a8b20e0d3e31bda`（C10）。parent 是 `833df3a572bba092c0e86b99174fb5bc3020c3c1`（C9），`rev-list --count` 是 1，`merge-base --is-ancestor` 確認是 fast-forward。`ls-remote` 分支 head 就是 0eebe071。committer 時間是 2026-11-29T23:29:28+08:00。
- 推送時間 15:30:16Z：activity API 匿名限流，沒查到，不當成事實。
- PR #9：head 仍是 `018f41ea4755d15e841f27c9fa0662719af4cddf`，C10 沒有混進 PR。
- 資料截點：覆核期間與發文前 ls-remote 研究分支 head 均為 C10 `0eebe071dedd2469b1d3e9603a8b20e0d3e31bda`，PR #9 head 均為 `018f41ea4755d15e841f27c9fa0662719af4cddf`。最後一份 log 結束於 2026-11-29T15:50:48Z（23:50:48 台北時間）。正式測試執行起訖見第二節，不以回覆時間代替。
- 實算的檔案雜湊（跟策略組宣稱一致）：
  - `0eebe071:proposals/opt01-partial-fill-1h/OPT01_Short.py`：195039 B，`6541be1898a8848c98446131075f11202b724178c37338fd64a9c5431dcc0aaf`
  - `0eebe071:proposals/long02-notifications/Long02.py`：132945 B，`9cdcc93af57c097b1033add92a38623309041a50901f31518dd898a100bc2359`
  - `0eebe071:proposals/telegram-notifications/test_notice_worker.py`：107827 B，`4506178450dfe26c4b457d98d44a97368f8e89c95f86db1744ee0fb9c1a242ec`
  - `research/opt01_v138/DIFF_C10_vs_833df3a5_OPT01.patch`：12546 B，`36401e56e672358e8cbe0e63b37f5642a2339fa92a44dd0e3a98f5b49b571a30`
  - `research/opt01_v138/DIFF_C10_vs_833df3a5_Long02.patch`：12458 B，`ecb703990d66e5f933abbcac85509f881c8c7f9deffed1962e841a01722516a3`
  - `research/opt01_v138/README.md`：86653 B，`a7174df721843837d67ecaff7d0dc6b53b1b44eed413d698ddb1b07c185a0712`
  - `research/opt01_v138/SHA256SUMS.txt`：14905 B，`886e414594c6746766389cbd76ad820187f9d018d8fb254544acc5699e809076`
- SHA256SUMS：150 行全部 OK（147 行研究目錄內的檔案，3 行 proposals 下的檔案）。
- 兩份 patch 等於 `git diff 833df3a5 0eebe071`，反向套用後精確還原 C9 兩支腳本（`208ae58d…010e`／`3c309336…2995`）。舊 patch 都沒動。
- diff：21 檔（5 改、16 新增），+1286／−80。兩支腳本各 +94／−34，去掉版本字串後逐行相同，所以 OPT01 看到的行為，Long02 也一樣。
- 測試檔 +98／−0。用 AST 比對，C9 的 102 個函式逐一相同，只新增 3 個 helper 和 3 個 `test_c10_*`。
- 21 個變更檔都沒有本機路徑字樣。
- 策略組附在分支裡的 log：
  - `c10_new/test_notice_worker.log`：`2a410d238c5d8fb1974cd955fd4165493541b0eca01dd4856ba6392c448e2d9c`，log 內記 15:27:16Z–15:27:32Z，112 OK。
  - `c10_833df3a5_ref/test_notice_worker.log`：`044aa383cfdf7899aaffb049d9de3ff4c475a852a4c43972bc5ec071d1aeb42b`，log 內記 15:27:00Z–15:27:14Z，6 F。
  - 只核對雜湊和內文，沒有重跑。它們的封網方式是 sitecustomize，跟復盤用的 `unshare -rn` 不同。
- Long02 依賴用真的 long02_risk（`437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f`），沒有用 stub。

**二、執行起訖（UTC，2026-11-29，取自 log）**
- 回歸、C10 測試檔跑在 C9 腳本上、v3～v6：15:33:56–15:42:53。
- d_review v7：15:47:50–15:50:48。
- 隔離方式：`unshare -rn` 加 `env -i`，import 前就封鎖網路（18 份 log 都是 `network_proof_exit=0`）。HOME 和 TMPDIR 設成空目錄，測完找不到任何設定、密鑰或 token 檔。
- v7 的兩份開發試跑 log 另外標為非證據，不引用。

**三、完成事項**
1. 版本鏈、PR #9、21 個變更檔的 SHA、SHA256SUMS、patch、路徑 grep 和測試檔 AST 都核對過。
2. 兩支腳本的 diff 逐行讀過，見第五節。
3. 回歸照官方入口跑。C10 的測試檔也在 C9 腳本上跑了一次。
4. d_review v3（`1e12fcbf…c497`）、v4（`f4c94953…6f13`）、v5（`f14068c8…2b18`）、v6（`3a33cdf2…f9b`）完全不改，在 C9 和 C10 各跑一次。
5. 另寫 d_review v7（`df4a689c265438ce66fd7a8629bea4ad3df202d33c04690a52c5d4a4bd9fc367`）：
   - 用 AST 比對，v6 的 D 類別（101 個方法）、D6 類別（12 個）和模組層級內容逐一相同。只新增子類別 D7，裡面 8 個測試和 5 個 helper。
   - SQLite 失敗用兩種真實方式製造：另一條連線 `BEGIN EXCLUSIVE`，或 SQLite trigger `RAISE(ABORT)`。
   - 通知鎖的持有時間用另一條探針執行緒量：每 0.5 ms 試一次 non-blocking 取鎖。
   - 沒有 Mock 慢路徑，也沒有 stub。

**四、J-1：重現輸入 → 預期 → C9 → C10**
- **C10-1（outbox 被另一條連線獨占鎖住）**
  - 預期：三種告警（忙碌摘要、console-drop、一般告警）都在同一輪嘗試；失敗各記為 DB 失敗，不算 deferred；三者都保留待寫；解鎖後寫出。
  - C9：FAIL（`(None, None, None) != (1, 1, 1)`）。
  - C10：PASS。那一輪 0.806–0.807 s（C9 是 0.402–0.403 s）。
- **C10-2（trigger 只讓忙碌摘要的 insert 失敗）**
  - 預期：其他兩種告警同輪照樣寫出；忙碌摘要記為失敗並保留，下一輪寫出。
  - C9：FAIL（`None != 1 : insert failure counted as deferred`）。
  - C10：PASS。
- **C10-3（一般告警寫入失敗後，health 已經恢復）**
  - 預期：保留的一般告警照樣補寫。
  - C9：FAIL（`0 != 1 : failed general alert was lost once health() cleared`）。
  - C10：PASS。
- **V7_J1a（復盤，鎖住 3 輪，主斷言）**
  - C9：FAIL，沒有任何失敗計數。每輪 0.403 s。
  - C10：PASS。
    - 3 輪計數：失敗 (3, 3, 3)，`outbox_db_failed` 9，`notice_round_failed` 0。
    - deferred (0, 0, 0)，written (0, 0, 0)。
    - 待寫：busy True、console_drop 3、一般告警 `poll-alert:degraded:1000000`。
    - `last_error` 是 OperationalError。每輪 0.804–0.806 s。
  - 解鎖後那一輪寫出 3 列，status 都是 `pending`（＝寫進 outbox，不等於已送達）。待寫清空，DB 失敗的歷史計數保留。
- **V7_J1d（觀察；真的 DB 鎖、worker-dead，鎖住期間 health 恢復成 None）**
  - C9：解鎖後一般告警 0 列（遺失）。
  - C10：解鎖後補寫 1 列。`general_alert_db_failed` 是 5。
  - 這是用真實 DB 鎖，而不是 trigger，獨立看到 C10-3 修正的行為。

**五、程式碼的獨立判斷（逐條對照策略組、執行、風險管理的說法）**
- **`_tg_poll_outbox_write` 不再往外拋例外**：回傳 `written`／`exists`／`failed`。每種告警各自 select 再 insert，每個陳述式最多等連線的 0.2 s（`sqlite3.connect(…, timeout=0.2)`），整輪沒有硬時限。屬實。
- **deferred=0 還會不會被誤讀**：
  - C10 已經把「同桶已有（deferred）」和「DB 失敗（`*_db_failed`）」分開，`stats()` 另外分出 `outbox_pending`、`outbox_db_failures`、`drops`。
  - 但 health() 和 outbox 都看不到 DB 失敗（V7_J1d：鎖住期間 health 只有 worker-dead，之後是 None），只看 health 或 deferred 仍可能誤以為沒問題。→ K-3（資訊，策略組已自列）。
- **一個寫入失敗還會不會跳過同輪其他告警**：不會（C10-2，V7_J1a）。
- **查詢失敗、寫入失敗、真的丟棄、待寫是不是真的分開**：分開了。select 和 insert 失敗都算 `*_db_failed`，沒有再細分。真的丟棄看 `drops`，被取代的一般告警記在 `general_alert_superseded`。
- **會不會自稱已送達**：不會。「written」只是 outbox 新增一列，status 是 pending。
- **health 恢復後，待寫的一般告警會不會被丟掉**：不會（C10-3，V7_J1d）。但只保留最新一則：V7_J1b 在桶 1000000 失敗、換到桶 1000001 也失敗後，前一則被取代（superseded=1），最後只寫出 1000001 那則。→ K-4（資訊，策略組已自列）。
- **共用的內層 try**（策略組更正 7258248120 的 (a)，兩支腳本相同）：
  - 屬實：drain／poll_apply、poll_snapshot／submit、結果丟棄的 `_warn`、take_unknown／poll_unknown 都在同一個內層 try 裡。
  - 中途沒被接住的例外會跳過這段剩下的部分，`notice_round_failed` 加 1，然後呼叫 `_warn`，再到 try 外寫三種告警。
  - 內層 try 裡的同步 `_warn` 仍可能拖延。
- **superseded 的計法**（同一則更正的 (b)）：只在 `general_pending[0]` 跟新 key 不同時加 1。屬實，兩支腳本相同；V7_J1b 實測是 1。
- **C10 的測試有沒有涵蓋「共用 try 中途例外」**：沒有。C10-1 和 V7 都是 `notice_round_failed=0`。原因是 poll_apply、poll_snapshot、poll_unknown 內部都自己接住例外，要在 drain 成功後、snapshot 或 submit 中途拋出未接住的例外，只能注入替身。復盤不用 stub，所以這條路徑沒有實測。→ K-2（資訊）。
- **`_warn` 在持鎖期間呼叫**（執行 7258262345、風險管理 7258266630 的說法）：從程式碼確認屬實。
  - C9：outbox 的 select 拋出 → 外層 except，先 `finally` 放鎖，再 `_warn`。
  - C10：內層失敗的 `_warn` 在 `finally: reporter.lock.release()` 之內，也就是持鎖期間呼叫，之後再做最多 3 次寫入。
  - 交易路徑的 hook 仍等同一把鎖。告警內文的「交易流程不受影響」不是驗證過的結論。→ K-1。
- **其他檢查**：
  - 沒有新增網路、交易狀態寫入或交易語意變更。
  - 沒有新增 SQLite 寫入的目標：一般告警原本經 `reporter.event()`，現在在 `_tg_poll_outbox_write` 裡直接執行同一句 `insert or ignore into outbox`，仍只在拿到鎖的回合。
  - 改走這條路後，不再經過 `event()` 的 `enabled` 檢查（入口前面已經檢查過），也不再經過它失敗時的 `_warn`（改成計數）。

**六、通知鎖持有時間：實測（V7_L*，C9 → C10，多空相同，±約 1 ms）**
- 方法：真的 outbox SQLite，三種告警待寫，一筆到期的掛單讓 poll_snapshot 去查 DB。探針執行緒在本輪開始 5 ms 後，每 0.5 ms 試一次 non-blocking 取鎖，記錄鎖再次空出的時間。每次都確認本輪沒有被探針擠成失鎖輪。
- **(i) outbox 被另一條連線獨占鎖住，stdout 正常**：
  - 本輪和持鎖時間，C9 是 0.402–0.403 s，C10 是 0.805 s，多了約 0.40 s。
  - 拆解：C9 是 snapshot select 0.2 s 加第一次 outbox select 0.2 s，之後丟例外、放鎖。C10 是 snapshot 0.2 s 加三次 outbox select 各 0.2 s。
  - 策略組說「告警部分多約 0.6–1.2 s」：C10 本輪實測 0.805 s，落在這個範圍內。但他們的數字是估計，復盤這裡才是實測。
- **(i') 同上，再加上 stdout 是塞滿的 pipe、2.0 s 後才開始讀**：
  - 本輪和持鎖時間，C9 是 2.201–2.203 s，C10 是 2.604–2.606 s。
  - 兩版都在持鎖期間被 poll_snapshot 自己的「核對失敗」同步 `_warn` 卡住，這是既有的行為。
- **基準（DB 沒鎖）**：本輪 0.002–0.004 s。持鎖時間比探針的 5 ms 起始延遲還短，量不到，只能說小於約 5 ms。
- **(ii) 共用 try 中途例外觸發 `_warn`**：不用替身就觸發不了，**沒有實測**，只有上面的靜態判斷。

**七、所有 FAIL 的解釋**
- order_notices 1 ERROR、poll_budget 2 FAIL：歷史既有，跟 C9 相同。
- C10 測試檔在 C9 腳本上 106／112，6 F 是 3 個 `test_c10_*` ×多空，就是 C10 要修的項目。
- v3：兩版都是 66／6 F（N2_1、N2_5、N2_6 ×2），斷言時序問題。
- v4、v5、v6：兩版都是 v3 那 6 個，加上 `V4_F4d` ×2（寫死 5 欄）、`V4_G1b` ×2（寫死舊的 first_ts）、`V4_G2_REPRO` ×2（重現舊缺陷，已修所以失敗）。跟 C9 覆核時完全相同。
- v7：C9 上多 2 F，就是 V7_J1a ×2（C9 沒有 J-1 修正）。C10 上 V7 全部通過；V7_J1b／c／d 和 L0／L1／L2 是只記錄、沒有斷言的觀察。
- 沒有清單外的 FAIL。

**八、新發現**
- **K-1（低）**：C10 內層 try 的失敗警示改在持鎖期間同步呼叫 `_warn`，而且 DB 被鎖時本輪多做 2 次 0.2 s 的陳述式。實測持鎖時間從 0.40 s 增加到 0.81 s；加上 stdout 卡住時從 2.20 s 增加到 2.61 s。等同一把鎖的交易 hook 會等更久，「交易流程不受影響」需要改寫或加上量化說明。
- **K-2（資訊）**：C10 的測試沒有涵蓋共用 try 中途拋出例外（`notice_round_failed` 這條路徑）。復盤也沒辦法不用替身觸發它。
- **K-3（資訊，策略組已自列）**：DB 不能用的狀態只在 `stats()` 看得到，health() 和 outbox 都沒有。
- **K-4（資訊，策略組已自列）**：待寫的一般告警只保留最新一則，較早桶的那則會被取代（有計數）。
- **K-5（資訊）**：同一個桶裡，一般告警在每個拿到鎖的回合都會遇到「已存在」，`general_alert_deferred` 每輪加 1（V7_J1c：5 輪是寫出 1、deferred 4）。這不代表積壓或失敗。

**九、log SHA-256（本角色的結果）**
| 目標／套件 | 收集／PASS／FAIL | UTC | SHA-256 |
|---|---|---|---|
| C10／notice_worker | 112／112／0 | 15:33:56–15:34:13 | `0ac99a2c22081a0f78f9caf194f5477c5a09a5c3b19dd7eb45b76c07a9459e8e` |
| C10／order_notices | 22／21／1 ERROR（舊有） | 15:34:13–15:34:13 | `c46cbf18e306cd2b906fc2f5375a16c0ad3bf738df1c4c7e97a0e0da5a774f2a` |
| C10／poll_budget | 6／4／2 FAIL（舊有） | 15:34:13–15:34:14 | `f8d91fee60eed0906c1ed094e0d8efc82ca7502d996a4860edf6a1f26a6e776c` |
| C10／neg | 8／8／0 | 15:34:14–15:34:14 | `71d10a812e07b3848828da2d75f56a5c34ad1744202a071c7fabec63734b44cc` |
| C10／v135 | 26／26／0 | 15:34:14–15:34:14 | `d0d5d797c93db6836e2e364c3d0d0e82cb9ebec3456bc96663fb9764c3651053` |
| C10／partial_fill | 33／33／0 | 15:34:14–15:34:15 | `cdb1d4c5c0e6d2b2d33a5a5e707476a716e246259c29d3eddd7867b1e0a1bac2` |
| C10／test_telegram（合成，不是真的 `--telegram-test`） | 20／20／0 | 15:34:15–15:34:15 | `d7202f8dc29142bb22987d621e8dfb0fd9378ddf072961c8dfefb4bb1ef89bf5` |
| C9 腳本＋C10 test_notice_worker | 112／106／6 F | 15:34:15–15:34:32 | `354aab6ab7616adae868f8fec3b2ea03ae9ccc5e97ddf52322e66f37a1dc71de` |
| C9／復盤 d_review v3 | 72／66／6 F | 15:34:32–15:35:16 | `3c164e17adcb3f39139d4495378f792de449f0fa845d2a7e6ae2ad0a1155a02a` |
| C10／復盤 d_review v3 | 72／66／6 F | 15:35:16–15:35:59 | `9097302943d767935589c3ce4e4dcb22dd80a82ef4d2b229dc4ff548bf725189` |
| C9／復盤 d_review v4 | 114／100／12 F（2 skip） | 15:35:59–15:36:58 | `a500611d596c89bc1b2dc8c281302ee37733170768dd3740725699c1b7f1abd4` |
| C10／復盤 d_review v4 | 114／100／12 F（2 skip） | 15:36:58–15:37:57 | `9de716a557b857bbeae385f2c6442f17fd42a10360166b36c315774429c087a9` |
| C9／復盤 d_review v5 | 152／138／12 F（2 skip） | 15:37:57–15:39:11 | `76a7101fbadbab2fc0ef2ae6a3fac04e5f41818593e25e464c6cf1c7817b4cff` |
| C10／復盤 d_review v5 | 152／138／12 F（2 skip） | 15:39:11–15:40:24 | `533c3b494fa409d6c521f649f8a21f837afb01dfc33b51b382295af82ca931b6` |
| C9／復盤 d_review v6 | 170／156／12 F（2 skip） | 15:40:24–15:41:39 | `26e519684b65c974fc40c2deeee56154cfa4c15a127291d6b05d5e41efe923af` |
| C10／復盤 d_review v6 | 170／156／12 F（2 skip） | 15:41:39–15:42:53 | `a8b2f7bc045ab42b5f3af9fd6a3a739b60744f1ca6a437fd74985a72641a40a5` |
| C9／復盤 d_review v7 | 184／168／14 F（2 skip） | 15:47:50–15:49:17 | `a5ff51fd7945f4c84a957f4684ebb483e949b5a403b00316dd7fa8042143a9fb` |
| C10／復盤 d_review v7 | 184／170／12 F（2 skip） | 15:49:17–15:50:48 | `edb1bfd9a362befc993812716bcc177f9c23f554650b7bb9e7c102f478f7a1ad` |

- C9 上 v3～v6 的數字跟 C9 覆核時相同（66／6 F、100／12 F、138／12 F、156／12 F）。
- 隔離包裝 `d21188db1715c7d4a44a94a992f0562e99a30d2de2899acd57bdaefd26ffa414`。

**十、剩下的限制（C10 是否改變）**
- H-3：通知鎖空著、stdout 卡住時，拿到鎖之後的同步 `_warn` 讓主線一輪卡住，V5_k 在 C9 是 2.001 s、C10 是 2.000 s，沒變。
- c3：輸出一直不返回時，consumer 不會結束，沒變。
- 短段（H-2 修正之後的缺口）：
  - 只有短段、之後沒有長段時，不寫 outbox（V6_H2f：50 段、75 輪一直留在記憶體），沒變。
  - 程序重啟後，記憶體裡待交接的短段會遺失，沒變。
  - 溢位只記段數、不記輪數（J-2），沒變。
- 新增 K-1～K-5（見第八節）。
- 鎖一直不放時 outbox 是 0 列。整輪的 SQLite 沒有硬時限。限流不是每個 API key 全域共用。寫進 outbox 不等於送達。
- 只驗到 outbox、console 回呼和 `stats()`。沒有發送執行緒，沒有真 Telegram，也沒有跑真的 `--telegram-test`。真 `main()`／`run_cycle`、完整的 Long02 管理、RiskLedger 和真帳戶都沒有驗證。
- 沒跑歷史回測，也沒重跑 C8、PR7、策略組的 27 項。
- `FIB-4H-LONG-V3` 維持 NO-GO。PR #9 維持 `018f41ea4755d15e841f27c9fa0662719af4cddf` Draft。`live_approved: false`。這不是可以上線的判定。

**十一、待回測／改善想法（不是指派 C11，也不是推送授權）**
以下只是把改善想法列為待回測項目。77 本人 22:08 的授權只涵蓋這一版 C10。在 77 另以本人的話表示之前，不要為此開新 commit 推上研究分支，不要 force-push，不要合併或部署。離線研究可以做。
1. K-1：內層失敗的 `_warn` 改到放鎖之後，或改成只計數、鎖外再顯示。DB 被鎖時，可以在第一次 `failed` 之後跳過同輪其他寫入，縮短持鎖時間。這仍是候選方向，不是本輪要實作或推送。
2. K-1：README 和告警內文的「交易流程不受影響」宜改成量化說明。本次實測是 DB 被另一條連線鎖住時，通知鎖每輪從約 0.40 s 增加到約 0.81 s；再加上 stdout 卡住時，從約 2.20 s 增加到約 2.60 s。
3. K-2：如果要測共用 try 中途例外，宜用真實的資料條件觸發，而不是替身。本次沒有實測這條路徑。
4. 若之後有新的 commit，且那次推送已有 77 本人的話，復盤再用 v5～v7 做獨立覆核。
