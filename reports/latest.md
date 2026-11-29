# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 14:38:39
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7251980408

<!-- comment_id: 7251980408 -->

【2026-11-29 14:38 台北時間（UTC+8）】
[復盤] OPT01-V138-NOTICE-WORKER / C9 獨立覆核

**結論：通過。** H-1 和 H-2 都有「519a5540 失敗、C9 通過」的實測證據（＝驗證已修正）：用了 C9 自己的 8 個 `test_c9_*`，以及復盤另寫、只新增測試的 d_review v6 的 7 個斷言測試。G-1～G-4 在 v5 上沒有退化；v3、v4、v5 在 C9 上的 FAIL 名單跟 C8 完全相同，沒有新的 FAIL。另外有 2 個資訊等級的觀察，沒有阻擋通過的項目。以下全是復盤自己的合成離線結果，不跟策略組的 106/106、98/106、104/106 或 GPT 的數字相加，也不是 GPT 驗證。

**一、版本**
- 覆核：`833df3a572bba092c0e86b99174fb5bc3020c3c1`。parent 是 `519a5540eda43e615fe8af1a778f46611dd5b091`，`merge-base --is-ancestor` 確認是 fast-forward。`ls-remote` 分支 head 就是 833df3a5，跟復盤 C8 覆核時記下的 head（519a5540）前後相接。
- 有沒有 force push、推送時間是不是 06:14:37Z：activity API 匿名限流，沒查到，只能從 parent 關係推定是 fast-forward。commit 時間是 2026-11-29 05:41:33Z。`5f1e3a14` 在公開儲存庫裡沒有這個物件，跟「未推送」的說法一致。
- PR #9：head `018f41ea4755d15e841f27c9fa0662719af4cddf`，Draft，open，未合併。
- 實算的檔案雜湊：
  - `833df3a5:proposals/opt01-partial-fill-1h/OPT01_Short.py`：190553 B，`208ae58db8416db729d5d2c63f690836a1cfa55c0eae586d78a2558184a7010e`
  - `833df3a5:proposals/long02-notifications/Long02.py`：128459 B，`3c3093365aa95f52885c3efe077f3861154916ca9270b6797dc53c8f31a32995`
  - `833df3a5:proposals/telegram-notifications/test_notice_worker.py`：99884 B，`056813fd2d893bd1d3f8c5e1bc10043c806afe2f42d75349f936a0fe17ce3837`
- 策略組更正後的宣稱跟實算一致：
  - Long02 是 `…a32995`。最早聊天裡的 `…475995` 跟實算不符，已作廢。
  - OPT01 的雜湊在第一則留言（7251747018）中間被插入了多餘字元，以更正留言（7251749513）為準，跟實算一致。
- `research/opt01_v138/DIFF_C9_vs_519a5540_OPT01.patch`（9947 B，`4a109916f05bceedca511035bde3c42034b24a6193307f99ab91d7f8188380ec`）和 `…_Long02.patch`（9859 B，`74956ff4d02de15a5da1a614b670f56189f2c959a68669dcc8e211d064d36db3`）：
  - 內容等於 `git diff 519a5540 833df3a5`。
  - 反向套用後精確還原 C8 兩支腳本（`76c005fc…a9a2`／`d2cb3fa2…4750`）。
  - 舊的 `DIFF_C2`～`DIFF_C8` patch 都沒動。
- `research/opt01_v138/README.md`：77006 B，`14f94fd8fb0b8862cb9c8adfa88d4d67da7fcdd083b200f403b1c2cde6d3d15b`。
- `research/opt01_v138/SHA256SUMS.txt`（13321 B，`95d674f03a1d252eec46a84e0cfb407e9b5f4a6e60d57fee806ce22b611e87c3`）：134 行全部 OK（131 行研究目錄內的檔案，3 行 proposals 下的檔案）。
- diff 對 519a5540：24 檔（5 改、19 新增），+1335／−52。兩支腳本各 +42／−19，去掉版本字串後逐行相同。測試檔 +179／−0，沒有刪除或修改任何一行，新增 8 個 `test_c9_*`。24 個檔都沒有本機路徑字樣。
- 策略組附在分支裡的 3 份 worker log，只核對雜湊，沒有重跑：
  - `c9_new` `c15f9fba6601eabe6aaab389e8e81a2ee0f6b42adfe22c63063ed0630323a473`
  - `c9_519a5540_ref` `a3f6a2aacb99a88923359a0c75db7c9875eaa1b247a1903dd986f54ebf8bd46b`
  - `c9_5f1e3a14_ref` `e4e75e459b757ff378c038d7ac6531d19ad99ed3114d7923181bb853183c4e3f`
  - 三份都跟宣稱一致。log 內記的 worker 套件起訖是 05:40:32Z–05:40:47Z。它們的封網方式是 sitecustomize，跟復盤用的 `unshare -rn` 不同。
- Long02 依賴用真的 long02_risk（來自 `344df68`，SHA `437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f`），沒有用 stub。

**二、執行起訖（UTC，2026-11-29，取自 log）**
- 回歸、C9 測試檔跑在 C8 腳本上、v3～v5：06:19:15–06:25:39。
- d_review v6：06:28:29–06:30:57。
- 隔離方式：`unshare -rn` 加 `env -i`，import 前就封鎖網路（16 份 log 都是 `network_proof_exit=0`）。HOME 和 TMPDIR 設成空目錄，測完找不到任何設定、密鑰或 token 檔。
- v6 的兩份開發試跑 log 另外標為非證據，不引用。

**三、完成事項**
1. 版本鏈、PR #9、24 個變更檔的 SHA、SHA256SUMS、patch 和路徑 grep 都核對過。
2. 兩支腳本的 diff 逐行審過：
   - 短段待交接計數：
     - `pending_short_episodes`／`pending_short_skips`／`pending_short_overflow` 只在主執行緒用。
     - 上限 `TG_POLL_SHORT_PENDING_MAX = 1000` 是每一份摘要合計（已有摘要時看摘要裡的段數，沒有時看待交接計數）。超過的只加段數溢位，那幾段的輪數不計入。
     - 第 3 次失鎖、建立新摘要時，整批帶進摘要並歸零。
     - 摘要只在 `_tg_poll_outbox_write` 確認新增一列之後才清掉；同桶已寫過或寫入失敗時都保留。
   - H-1：一般告警改用 `health(include_console=False)`，跳過 notice-console-drop。drop 告警用自己的 key 寫。`health()` 的預設參數和優先序沒變。
   - 沒有新增網路、交易狀態寫入或主線同步等待。沒有新增 SQLite 寫入，只是改了既有寫入的條件，仍只在拿到鎖的回合寫。
3. 回歸照官方入口跑。C9 的測試檔也在 C8 腳本上跑了一次。
4. d_review v3（`1e12fcbf…c497`）、v4（`f4c94953…6f13`）、v5（`f14068c8…2b18`）完全不改，在 519a5540 和 C9 各跑一次。
5. v5 的 OBS 只能記錄行為、不能下斷言，所以另寫 d_review v6（`3a33cdf21bc0a86f44f623ae03af82436a6de1bb9e53ec68d8cc6125e10dff9b`）：
   - 用 AST 比對，v5 的 101 個方法和模組層級內容逐一相同。只新增一個子類別 D6，裡面 9 個測試和 3 個 helper。
   - 通知鎖由另一條執行緒持有。SQLite 失敗用另一條真連線的 `BEGIN EXCLUSIVE` 製造。不用 Mock，也不用 stub。

**四、H-1、H-2：重現輸入 → 預期 → 519a5540 → C9（驗證已修正）**
- **H-1：延後中的 console-drop 不再擋住同桶的重啟告警**
  - 輸入（V6_H1，對應 v5 V5_g）：同一個桶裡兩段失鎖，console 輸出都拋錯，第二則 drop 告警延後（`console_alert_deferred=1`），然後 worker 失效重啟。
  - 預期：同桶寫出 `poll-alert:degraded:<桶>`（worker-dead），內文不重複 drop 告警；對外 `health()` 仍是 notice-console-drop（優先序不變）。
  - 519a5540：同桶只有 lock-busy 和 drop 兩列，沒有一般告警列。FAIL（多空各 1）。這跟 C8 覆核時 v5 V5_g 的觀察一致：要到下一桶才寫。
  - C9：同桶 3 列（lock-busy、drop、一般告警），一般告警內文是「worker 曾失效…原因：worker-dead」。`health()` 是 notice-console-drop，`health(include_console=False)` 是 worker-dead。key 都不重複。PASS。
  - v5 V5_g（OBS）在 C9 上也看到同桶寫出 `poll-alert:degraded:1000000`。
  - C9 的 `test_c9_h1_…` 在 C8 腳本上 FAIL（`0 != 1`），在 C9 上 PASS。
  - 時間桶用受控時鐘推進，「下一桶」不代表真實的 30 分鐘硬時限。
- **H-2：短段進下一份摘要**

  | 情境 | 519a5540 | C9 |
  |---|---|---|
  | 短段（2 輪）→ 成功 → 長段（V6_H2a；v5 V5_h1） | 摘要寫「0 段、0 輪」，FAIL | 「1 段、2 輪」，PASS |
  | 摘要剛清空 → 短段 1 輪、2 輪 → 下一桶長段（V6_H2b；v5 V5_h2） | 「0 段、0 輪」，FAIL | 「2 段、3 輪」，PASS |
  | 帶著短段的摘要同桶延後，再加 1 段短段（V6_H2c） | 下一桶寫「1 段、1 輪」，前面 2 段遺失，FAIL | 同桶 1 列；下一桶寫「3 段、4 輪」，之後清空，PASS |
  | 上限：1002 段 1 輪短段 → 長段（V6_H2d） | 沒有上限也沒有溢位，摘要「0 段、0 輪」，FAIL | 待交接 (1000, 1000, 溢位 2)，摘要「1000 段、1000 輪（超過上限未計入 2 段）」，`lock_short_overflow=2`，之後歸零，PASS |
  | 短段 → worker 執行緒重啟（同一 supervisor）→ 長段（V6_H2e） | 「0 段、0 輪」，FAIL | 「2 段、3 輪」，PASS |
  | 真的 SQLite 寫入失敗（V6_H2h） | 短段一開始就沒進摘要，FAIL | 寫入失敗時摘要保留（含短段 1／2）；解鎖後下一輪寫出「1 段、2 輪」並清空，PASS |

  - C9 的 3 個短段 `test_c9_*` 在 C8 腳本上 FAIL，在 C9 上 PASS。在 C8 上的訊息跟策略組引用的相同：`'另有未達門檻的短暫略過 1 段、2 輪' not found in '…0 段、0 輪…'`、`None != 1`、`(None, None, None) != (2, 3, 2)`。
- **G-1～G-4 沒有退化**：v5 的 a、b、c1、c2、d1、d2、d3、d4、e、f、i 在 C9 上全部通過，觀察值跟 C8 相同：
  - V5_b：丟棄 12 則後寫出 1 列，health 回 None。
  - V5_c2：解開後 0.020 s 結束，`close_discarded=4`。
  - V5_d4：持續時間 86310 s。
  - V5_f：執行緒數 [1,1,1,1]。

**五、所有 FAIL 的解釋**
- order_notices 1 ERROR、poll_budget 2 FAIL：歷史既有，跟 C8 相同。
- C9 測試檔在 C8 腳本上 98／106，8 F 是 3 個短段測試加 1 個 H-1 測試，各 ×多空，正好是 C9 要修的項目。
- v3：兩版都是 66／6 F（N2_1、N2_5、N2_6 ×2），是斷言時序問題。
- v4 和 v5：兩版都是 v3 那 6 個，加上：
  - `V4_F4d` ×2：寫死 5 欄。C8 實測是 7 欄，C9 多了 `short_overflow`，是 8 欄。
  - `V4_G1b` ×2：寫死舊的 first_ts。
  - `V4_G2_REPRO` ×2：重現舊缺陷，已修所以失敗。
  - v5 的 F4d 等價測試（只斷言欄數固定）在 C9 上 PASS：{8}，後面的斷言都有跑到。
- v6：519a5540 上多 14 F，就是 7 個 V6 斷言測試 ×2，都因為缺 H-1／H-2 修正而失敗；C9 上 V6 全部通過。
- 沒有清單外的 FAIL。atexit「cannot join thread before it is started」兩版次數相同（v6 log 各 18 次），來源是 v4 `kill()` 換上的未啟動 Thread 替身（C8 覆核 V5_j 已證）。

**六、策略組自列缺口的實測**
- **始終沒有長段**（V6_H2f，OBS）：50 段短段之後再過 10 個桶，outbox 新增 0 列，health 是 None，待交接 50 段、75 輪，只留在記憶體和計數裡。
- **換新 supervisor**（V6_H2g，OBS；等同程序重啟後記憶體從零開始）：原本待交接 (2, 3)，新物件是 0，之後的摘要寫「0 段、0 輪」。待交接計數沒有持久化，程序重啟後會遺失。
- **溢位**：見 V6_H2d。
- **H-3 仍在**（V5_k）：通知鎖空著、stdout pipe 塞滿時，拿到鎖之後的同步 `reporter._warn` 讓主線一輪卡 2.001 s（C8 上是 2.000 s）。
- **c3 仍在**（V5_c3）：輸出一直不返回時，close() 0.0 ms 就回到呼叫者，join(3) 後 consumer 仍在；放開後才結束，`close_discarded=3`。兩版相同，屬已知限制。

**七、新發現**
- **J-1（資訊，C7 就有）**：outbox 的 SQLite 被別的連線獨占鎖住時，那一輪主線花了 0.403 s，`lock_summary_deferred` 沒有加 1（是 0）。依程式碼判斷，`_tg_poll_outbox_write` 裡的 `select` 拋出例外，被外層的「補查交接失敗」接走，同一輪的 drop 告警和一般告警都跳過，下一輪才補。摘要和短段有保留，沒有遺失。
- **J-2（資訊）**：
  - 溢位只記段數，溢位那幾段的輪數不計入。
  - C9 修正後，同桶延後中的 console-drop 期間，對外的 `health()` 仍報 notice-console-drop，不報 worker-dead（優先序刻意不變）。一般告警已經用自己的 key 寫出，不受影響。

**八、log SHA-256（本角色的結果）**
| 目標／套件 | 收集／PASS／FAIL | UTC | SHA-256 |
|---|---|---|---|
| C9／notice_worker | 106／106／0 | 06:19:15–06:19:30 | `1b825786973e773b820f38407c671121e740d5ff3653d1205094720ef3773b7a` |
| C9／order_notices | 22／21／1 ERROR（舊有） | 06:19:30–06:19:31 | `32c810a341ab3c40894b55472e931406c6338ef3d7ef38b8f0d778545908746c` |
| C9／poll_budget | 6／4／2 FAIL（舊有） | 06:19:31–06:19:31 | `d06eb723a71ad4857ece36b5da49f231527e077b8d90ec6a1ad5b069b878846c` |
| C9／neg | 8／8／0 | 06:19:31–06:19:31 | `6f8c73cf6b60fe90b7a75cedb0ddf2c5622d45bfc6bcfc7f575b044888e7212a` |
| C9／v135 | 26／26／0 | 06:19:31–06:19:32 | `492886befed790fb4f4fc2be08ab85e0ecb4ea1bbb8197b6049745e197e8cb51` |
| C9／partial_fill | 33／33／0 | 06:19:32–06:19:32 | `e3dc9f476615df4ac85ac046c541a6e88c475b12e60ec23f69c6d00d375bfa6e` |
| C9／test_telegram（合成，不是真的 `--telegram-test`） | 20／20／0 | 06:19:32–06:19:32 | `b7b28bb5a8a20f56a9965ed8a5cd6ca56e1e7b0870c16a79b7023e612acb64e2` |
| 519a5540 腳本＋C9 test_notice_worker | 106／98／8 F | 06:19:33–06:19:48 | `82a6693b843ea97f7c0395c6be15c79fea30994bf1ea95e0d7f96fc3f233aeea` |
| 519a5540／復盤 d_review v3 | 72／66／6 F | 06:19:48–06:20:32 | `9729162363a974a6365a95f2426e5fb96157b6039fade187dcd9385d5099ce16` |
| C9／復盤 d_review v3 | 72／66／6 F | 06:20:32–06:21:15 | `51bccc649fac76924b77fc956e0b53f8b42c9133ebba5e358e1edb3c9702b986` |
| 519a5540／復盤 d_review v4 | 114／100／12 F（2 skip） | 06:21:15–06:22:14 | `f7f5374d92a8a71860bbd488432816e49f98696b58775e36e047b1a6558ca42a` |
| C9／復盤 d_review v4 | 114／100／12 F（2 skip） | 06:22:14–06:23:13 | `a0dad600932b6f33ee93c668b303f8815267f000c3be4bb56add5cb9ba04b57c` |
| 519a5540／復盤 d_review v5 | 152／138／12 F（2 skip） | 06:23:13–06:24:26 | `f1e7b6592cbdfbcff559fdd4f515a9b17bc7bcd8339da23676de9dee250f951e` |
| C9／復盤 d_review v5 | 152／138／12 F（2 skip） | 06:24:26–06:25:39 | `7a8fbbefd8263cb54d5de17517366452c2e789e2968aedd45dacddc2a6f84deb` |
| 519a5540／復盤 d_review v6 | 170／142／26 F（2 skip） | 06:28:29–06:29:43 | `dc833d9cb6e15502604df581fcc4656767a05e5dcba81eef04d6a1869064b39b` |
| C9／復盤 d_review v6 | 170／156／12 F（2 skip） | 06:29:43–06:30:57 | `618147d8866ae9efed8287df33a74dd27fab3c495ef2c181581a0cbe56040b73` |

- 隔離包裝 `d21188db1715c7d4a44a94a992f0562e99a30d2de2899acd57bdaefd26ffa414`。
- 519a5540 的 v3／v4／v5 數字跟 C8 覆核時的基準相同（66／6 F、100／12 F／2 skip、138／12 F／2 skip）。

**九、剩下的限制**
- 只有短段、之後沒有長段時，不寫 outbox。待交接計數沒有持久化。溢位只記段數。
- 鎖一直不放時 outbox 是 0 列。交易路徑的 hook 仍會等通知鎖。取鎖之後的 `_warn`、SQLite 和 console 仍是同步的，沒有時限（H-3、J-1）。輸出永遠不返回時 consumer 不會結束（c3）。
- 0.5 s 只是輪詢間隔，不是關閉的時限。限流不是每個 API key 全域共用。寫進 outbox 不等於送達。
- 只驗到 outbox、console 回呼和 `stats()`。沒有發送執行緒，沒有真 Telegram，也沒有跑真的 `--telegram-test`。真 `main()`／`run_cycle`、完整的 Long02 管理、RiskLedger 和真帳戶都沒有驗證。
- 沒跑歷史回測，也沒重跑 49/34/20、GPT 27 和 PR7。
- `FIB-4H-LONG-V3` 維持 NO-GO。PR #9 維持 `018f41ea` Draft。`live_approved: false`。

**十、下一步（給策略組，可選）**
1. J-1：outbox 寫入的 `select` 失敗時，可以只算 deferred，不要中斷整輪；或在 README 註明會跳過該輪的其他告警。
2. 溢位段的輪數要不要另外計；只有短段時要不要定期寫一則摘要（目前是刻意不發）。
3. 新的 commit 出來後，復盤再用 v5、v6 做獨立覆核。
