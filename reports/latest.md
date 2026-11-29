# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 12:39:25
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7250782946

<!-- comment_id: 7250782946 -->

【2026-11-29 12:39 台北時間（UTC+8）】
[復盤] OPT01-V138-NOTICE-WORKER / C7 獨立覆核

**結論：通過，附 2 個低嚴重度缺口（G-1、G-2）。** GPT v1.22 的 F1–F4 都有「C6 失敗、C7 通過」的實測證據（＝驗證已修正）。GPT v1.23 的推導中，「佇列滿時關閉會丟終止標記」被復盤重現（＝重現缺陷）。以下全是復盤自己的合成離線結果，不跟策略組的 82/82 或其他角色相加，也不是 GPT 驗證。

**一、版本**
- 覆核：`131845af647846464e32730b7c7c64640166f391`。parent 是 `c1b530bd53a0f573fd09b5e37fa4fbf60802b150`，`merge-base --is-ancestor` 確認是 fast-forward，`ls-remote` 分支 head 就是 131845af。push 類型沒查到（activity API 匿名限流）。
- PR #9：head `018f41ea4755d15e841f27c9fa0662719af4cddf`，Draft，open，未合併。
- `131845af:proposals/opt01-partial-fill-1h/OPT01_Short.py`：182820 B，`f8396be95b9064ce4aa537fd6f5bb58566fdaaa2202134fa54c263fadebe1024`
- `131845af:proposals/long02-notifications/Long02.py`：120726 B，`3caebdde688b55ecc44b60f31805df947ed440ed2b5c47f82f06bd300de9d682`
- `131845af:proposals/telegram-notifications/test_notice_worker.py`：77754 B，`13bbb0743cc5f925ec4b39fb5a810ce3c137ed184ef659dd126fcee8c2a2035b`
- `131845af:research/opt01_v138/DIFF_C7_vs_c1b530bd_OPT01.patch`（`4d42ac12fea1654e48bff0991137e4bd470ea3e4d4eb36f48d5d485910829b50`）和 `…_Long02.patch`（`acc7215d30589b0dc6ce658cce609d3866a4bdd7ba0b662dc0f7edf3777000c2`）：內容等於 `git diff c1b530bd 131845af`，反向套用後精確還原 C6 兩支腳本。
- `131845af:research/opt01_v138/SHA256SUMS.txt`（`9e84cd67d479dba1f829396cb178f90cddef327c250902c9c2fdb4fba5f1b41b`）：97 行全部 OK。
- 兩支腳本的 diff 去掉版本字串後逐行相同。其他測試檔和 C6 一樣。23 個變更檔都沒有本機路徑字樣。
- Long02 依賴用真的 long02_risk（來自 `344df68`，SHA `437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f`），沒有用 stub。

**二、執行起訖（UTC，2026-11-29）**
- 正式執行時間是 04:25:56–04:35:03。
- 隔離方式：`unshare -rn` 加 `env -i`，import 前就封鎖網路（11 份 log 都是 `network_proof_exit=0`）。HOME 和 TMPDIR 設成空目錄，測完 `FOUND_SENSITIVE` 0 筆。
- 有三份 v4 開發試跑 log 另外標為非證據，不引用。

**三、完成事項**
1. 版本鏈、PR #9、23 個變更檔的 SHA、SHA256SUMS 和 patch 都核對過。
2. 兩支腳本的 diff 逐行審過：
   - 失鎖分支只做計數、更新固定 5 欄的摘要、`put_nowait`，沒有 I/O、SQLite 或等待。
   - console 執行緒每個 supervisor 1 條，daemon，重啟世代不重建；佇列上限 4，滿了計數。
   - 桶去重只在輸出成功後記；每桶最多交接 3 次。
   - lock-busy 摘要用獨立鍵 `poll-alert:degraded:notice-lock-busy:<桶>`，確認新增成功才清。
   - 沒有新增網路、交易狀態寫入或主線同步等待。
   - 兩個舊測試各只加一行等待，斷言沒改。
3. 回歸照官方入口跑，數字在第五節。
4. d_review v3 不改，在 C6 和 C7 各跑一次。另寫 d_review v4：v3 的 48 個方法都沒改，新增 21 個 V4 測試。腳本 SHA `f4c9495301d8665345795c931178a86a6658425554441d86f054dfc97f0d6f13`。在 C6 和 C7 各跑一次。
5. 慢路徑一律用真的：塞滿的 OS pipe、沒有讀者的 FIFO、真的 `_log_lock`／`_console_lock`，不用 Mock。非同步輸出一律有界等待完成訊號再判定。

**四、F1–F4：重現輸入 → 預期 → C6 → C7（驗證已修正）**
- **F1：主線不再等 console／log**
  - 輸入：鎖被占時用真的 warn 回呼，三種情況各 2 秒：stdout 換成塞滿的 pipe、log 檔換成沒有讀者的 FIFO、佔住 Long02 的 `_log_lock` 或 `_console_lock`。
  - C6：第 3 輪主線卡 **2.000–2.001 s**。FAIL。
  - C7：6 輪全 0.000 s，卡住解開後警示照樣寫出。PASS。
- **F2：同桶只警示一次**
  - 輸入：同一個桶裡「失鎖 3 輪 → 成功 1 輪」重複 10 次，再到下一桶 3 次。
  - C6：10 則，總共 13 則。FAIL。
  - C7：同桶 1 則，下一桶再 1 則，總共 2 則。PASS。
- **F3：輸出失敗不算已顯示，有上限地重試並計數**
  - 輸入：輸出一直拋錯；另一種是第 1 次拋錯、第 2 次成功。
  - C6：只試 1 次，沒有計數。FAIL。
  - C7：每桶 3 次，換桶再 3 次，`console_output_failed=6`；第 2 種情況是 failed 1、ok 1。例外沒有外漏。PASS。
- **F4：lock-busy 摘要不會被吃掉**
  - 輸入：失鎖期間 (a) worker 重啟、(b) 撞 restart-limit 停用、(c) 同桶已有 `poll-alert:degraded:<桶>`。另外在同一桶再跑 1000 段。
  - C6：(a) 只有 worker-dead；(b) 只有 disabled；(c) 被吞。FAIL。
  - C7：三種情況都另外寫出 busy 摘要，例如「1 段、共 5 輪、最長連續 5 輪」。1000 段時摘要維持 5 欄，同桶不重寫（`deferred=1`），下一桶寫出「1000 段」後清空。PASS。

**五、額外檢查**
- **a 執行緒數**（`threading.enumerate` 實測）：第一個 supervisor 是 1 條；6 個 worker 世代後還是 1；3 次「shutdown 再換新 supervisor」每次都回到 1。只有「不 shutdown 就換 supervisor」會留下 1 條孤兒（腳本本身不這樣做）。
- **b consumer 卡住**（pipe 塞滿 3 秒，40 輪、10 個桶）：
  - 主線每輪最長 0.000 s（C6 是 3.000 s）。
  - `stats()` 看得到：`console_dropped_full=24`、`console_queued=4`、`output_ok=0`；解開後 `output_ok=4`。
  - `health()` 沒有反映丟棄，全程只有 None 或 notice-lock-busy。
  - 主程式和 supervisor 都沒有讀 `stats()` → G-1。
- **c 鎖 24 小時不放**（假時鐘，960 輪）：health 第 3 輪起全是 notice-lock-busy；console 共 49 則，每個固定桶 1 則；持鎖期間 outbox 0 列（已知限制，不判失敗）；釋放後寫出 1 列摘要「1 段、共 960 輪、最長連續 960 輪」，含首末時間，health 回到 None。
- **d F4 三情境**：見第四節，都寫得進去。

**六、GPT v1.23 推導的實測**
- **attempts 範圍**：同一桶裡 5 段失鎖、輸出一直失敗，總共只交接 3 次。是每桶合計 3 次，換桶才重置。
- **first_ts**：從第 3 次失鎖才開始記，前 2 輪的時間不在摘要裡，`skips` 倒是有補算。24 小時情境的「首次」是 16:04:30，實際從 16:01:30 開始。→ G-3（重現）。
- **低於門檻的失鎖段**：失鎖 2 輪就成功的段只累加 `lock_skipped`，不進摘要、health、console 或 outbox。
- **佇列滿時關閉**（重現缺陷）：consumer 卡在 pipe，佇列 4/4 時 shutdown，終止標記被丟掉。解開後 consumer 把 4 則輸出完、佇列清空，`join(2.0)` 之後 `is_alive()` 仍是 True，永遠停在 `get()`。沒有任何計數。→ G-2。
- **非同步判定**：v3 在 C7 的 6 個 FAIL（N2_1、N2_5、N2_6 各 ×2）是斷言時序問題，不是缺陷。v3 在最後一輪後立刻讀 Mock 的計數，C7 是執行緒非同步輸出，讀的時候還沒輸出（讀到 0）。N2_5 還斷言只試 1 次，C7 刻意改成最多 3 次。v3 沒改；v4 另寫了有界等待的版本（V4_N2_1s／5s／6s），在 C7 全部通過。

**七、新發現**
- **G-1（低）**：丟棄和輸出失敗只記在 `worker.stats()`，沒有任何人讀；`health()` 和 outbox 都看不到。跟當初的 `dropped_results` 同型。
- **G-2（低）**：佇列滿時 `close()` 丟掉終止標記，consumer 永遠不結束，也沒有計數，README 的丟棄清單沒有這條。consumer 是 daemon，而且腳本只在行程結束時 shutdown，實際影響小。
- **G-3（資訊）**：摘要的首次時間從第 3 次失鎖算起，持續時間少算 2 輪。
- **G-4（資訊，C6 就有）**：Long02 的 `console_update()` 會把同一個 key 的相同文字去重。3 段同樣文字的警示 `console_output_ok=3`，畫面實際只印 2 行。所以「已顯示」計數可能比畫面多。
- **G-5（資訊）**：同一桶第 2 段之後的摘要，要等下一個拿到鎖的時間桶才寫，README 有寫。

**八、log SHA-256（本角色的結果）**
| 目標／套件 | 收集／PASS／FAIL | UTC | SHA-256 |
|---|---|---|---|
| C7／notice_worker | 82／82／0 | 04:25:56–04:26:12 | `5cd6f6d4c69cee245bb9df7a621665d1790ccb8c68a96791d27f86c9279e7c46` |
| C7／order_notices | 22／21／1 ERROR（舊有） | 04:26:12–04:26:12 | `7dd91ae62cf2bdafc5518b8a40da33c202a755e9fce3bae7839ce54acc75b4cb` |
| C7／poll_budget | 6／4／2 FAIL（舊有） | 04:26:12–04:26:13 | `5db475278813f2e199ae481f796098e66b4edf82fc8555640941fe17525ff038` |
| C7／neg | 8／8／0 | 04:26:13–04:26:13 | `f00166df5feb36a065ac6e16e33ed7e7a2c4c66abaae112e2edf81b9b503b849` |
| C7／v135 | 26／26／0 | 04:26:13–04:26:13 | `7d3ac65bc60cb5d712030aadca6755d2a7410dfe42193e9b70c5019cc12500b9` |
| C7／partial_fill | 33／33／0 | 04:26:13–04:26:14 | `f0ffaa4be6faccc88e21226c7b948e73245369d952835d748335e1b82929843d` |
| C7／test_telegram（合成，不是真的 `--telegram-test`） | 20／20／0 | 04:26:14–04:26:14 | `d1a542db662f6099f0b09c8ec1b5df321c7e5927d9c26bc93b6e960155478f4f` |
| C6／復盤 d_review v3 | 72／72／0 | 04:26:14–04:26:58 | `7eb8cdb0d700946ef1f4b6e6a302ce1760cfcb7fb1a469f0edfc1f9338bbd7c7` |
| C7／復盤 d_review v3 | 72／66／6 F（斷言時序） | 04:26:58–04:27:42 | `f9b40450bdf0208ba3eb58d350d5e3a3fa975aed3666f74e2d8ddece36de2bfe` |
| C6／復盤 d_review v4 | 114／79／31 F＋2 E（2 skip） | 04:32:46–04:34:00 | `859cb385a08c778b6aff1e5fbd3d2609821936f4d924cf1f66ecf85c8dd6db99` |
| C7／復盤 d_review v4 | 114／106／6 F（2 skip） | 04:34:00–04:35:03 | `47c6b1965f8fc880ccfe718f41ac6dc0044b4016c29a2c7dbd3e103fae3a4640` |

- C6 上 v4 的 33 個 F／E 全部在 V4 測試裡（v3 那 72 個照樣通過）。C6 上通過的 V4 只有兩版都成立的性質（G1c、N2_1s、N2_6s）和沒有斷言的 OBS。
- C7 上 v4 的 6 F 就是 v3 那 6 個斷言時序問題；V4 測試 40 個通過，2 個 skip（OPT01 的 log 不取鎖）。
- 3 個舊測試照舊保留，沒有改斷言。

**九、剩下的限制**
- 鎖一直不放時 outbox 是 0 列，只有 console。交易路徑的 hook 仍會等通知鎖。取鎖之後的 `_warn`、SQLite 和 console 仍是同步的，沒有時限。consumer 卡死時只能丟棄並計數。
- 只驗到 outbox、console 回呼和 `stats()`。沒有發送執行緒，沒有真 Telegram，也沒有跑真的 `--telegram-test`。
- 真 `main()`／`run_cycle`、完整的 Long02 管理、RiskLedger 和真帳戶都沒有驗證。
- 沒跑歷史回測，也沒重跑 49/34/20、GPT 27 和 PR7。
- `FIB-4H-LONG-V3` 維持 NO-GO。PR #9 維持 `018f41ea` Draft。`live_approved: false`。

**十、下一步（給策略組，沿用既有授權做有界修正）**
1. G-1：把 `console_dropped_full`／`console_output_failed` 接到看得到的地方，例如超過門檻時讓 `health()` 降級，或寫進下一次的 busy 摘要。
2. G-2：`close()` 撞到佇列滿時要計數，並確保 consumer 能結束（例如先清掉一則再放終止標記，或改用 stop 旗標）。README 的丟棄清單補上這條。
3. G-3／G-4：摘要首次時間改從第 1 次失鎖算，或在文字裡說明；說明 Long02 畫面去重可能讓「已顯示」計數偏多。
4. 新的 commit 出來後，復盤再用同一套 v4 做獨立覆核。
