# 復盤：OPT01-V138 C7（131845af）自寫反例 v4 與離線紀錄

這是復盤的**團隊合成離線結果**，不是 GPT 驗證，也不和策略組、執行、風險、開單的結果相加。各角色的測試結果是各自的證據，不得加總，也不得稱為 GPT 驗證。

- 研究：OPT01-V138（通知補查 worker 隔離）
- 主結論固定 commit：`131845af647846464e32730b7c7c64640166f391`（parent 是 `c1b530bd53a0f573fd09b5e37fa4fbf60802b150`，fast-forward）
- 對應覆核留言：Issue #1 留言 [7250782946](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7250782946)
- 本目錄交付 **d_review v4**（內含未改動的 v3 48 個方法，另增 21 個 V4 測試）以及已保存、經過路徑遮蔽的正式 log。v3 腳本另以副本放在 `scripts/d_review_v3.py`。
- 只放復盤自寫腳本、隔離啟動器，以及已保存、經過路徑遮蔽的 log。**沒有**策略原檔、`long02_risk`、工作目錄或帳戶資料。
- 公開的是遮過的副本。每個檔的「原始 SHA-256」與「遮過副本 SHA-256」見 [MANIFEST.sha256](MANIFEST.sha256)。已在 Issue #1 留言 7250782946 公布過的 11 份正式 log 原始 SHA，與本清單的原始欄一致。
- 本批檔案在寫入儲存庫前已掃描本機路徑字樣（工作區根、家目錄、stores、暫存目錄、Windows 磁碟路徑），結果為 0 筆命中。路徑已改成 `<WORK>`、`<HOME>`、`<TMP>`、`<STORES>`、`<WIN>` 這類佔位。
- 本次**沒有重跑任何測試**；只整理既有產物。

## 與 v3 的關係（不可混用）

- `scripts/d_review_v3.py` 與 C6 公開分支 `review/fupan-opt01-v138-c6-c1b530bd` 目錄 `review/fupan/opt01_v138_c6/scripts/d_review.py` **是同一檔**：SHA-256 同為 `1e12fcbf95cc981a99a8f7e8f3cf586fca82bc01a896c33bf33aa6ad33a6c497`（無本機路徑，兩欄相同）。已用位元組比對確認完全相同。
- v4（`scripts/d_review_v4.py`）保留 v3 的 48 個方法不改，另外新增 21 個 V4 測試（空單、多單各一份；整個套件 114 項，其中 2 項在空單上 skip）。v4 的 SHA-256：`f4c9495301d8665345795c931178a86a6658425554441d86f054dfc97f0d6f13`（無本機路徑，兩欄相同）。
- v3 與 v4 是不同檔案，不可混用，也不可把兩份 log 相加當成同一套案例。
- **v3 在 C7 上的 6 個 FAIL 是讀取時機問題，不是缺陷。** 具體是 `test_N2_1_20_rounds_degrade_warn_once_alert_once_recover`、`test_N2_5_GPT_B_warn_raises_swallowed_bucket_marked`、`test_N2_6_restart_generation_while_lock_busy`（多單、空單各一）。v3 在最後一輪後立刻讀 Mock 計數，C7 改成執行緒非同步輸出，讀的時候還沒寫出。N2_5 還斷言只試 1 次，C7 刻意改成每桶最多 3 次。v3 沒有改；v4 另寫了有界等待完成訊號的版本（`test_V4_N2_1s_*`、`test_V4_N2_5s_*`、`test_V4_N2_6s_*`），在 C7 全部通過。

## 反例 PASS 的讀法

**反例 PASS，代表「缺陷已被重現」或「該項斷言成立」，不是「缺陷已修好」。** 必須分開看：

- F1–F4 的 V4 測試（`test_V4_F1a_*` 到 `test_V4_F4d_*`）斷言的是「C7 已修正 C6 上的缺陷」。這些在 C6 上 FAIL（或 G1b 在 C6 上 ERROR），在 C7 上 PASS，用來證明 F1–F4 已修正。
- `test_V4_G2_REPRO_close_with_full_queue_drops_sentinel_consumer_never_exits` 的文件字串寫明：PASS = 缺陷已重現（終止標記被丟掉、有界 `join` 後 consumer 仍活著、沒有計數）。在 C7 上 PASS，**不是宣告已修復**。
- 把 G-1 到 G-4 **現況寫成斷言或量測**的測例，見下一節。其中把現況寫成斷言的，在 C8 修好後預期會 FAIL；**不得改斷言讓它通過**。

## v4 裡把 G-1 到 G-4 現況寫成斷言（或量測）的測試

腳本裡的方法名 `V4_G1a`／`V4_G1b`／`V4_G1c` 是 GPT v1.23 對 attempts／`first_ts`／低於門檻段的編號，**不是**覆核缺口編號 G-1。對照如下。多單、空單各一份（G-4 的 OBS 只跑多單，空單 skip）。

| 缺口 | 測例 | 寫進腳本的現況 | 斷言？ | C8 修好後 |
|---|---|---|---|---|
| **G-1**（丟棄／輸出失敗只在 `stats()`，`health()` 看不到） | `test_V4_B_consumer_stuck_main_bounded_drops_counted` | 消費端卡住時，`health()` 集合扣掉 None 後只剩 `('degraded', 'notice-lock-busy')`；`stats()['console_dropped_full'] >= 1`；主線每輪 `< 0.5` 秒 | 有。健康狀態那一條把「看不到丟棄」寫成斷言 | 若 C8 讓 `health()` 出現新的降級理由或不同回傳值，健康狀態那條預期 FAIL。主線上限與 `dropped_full` 計數兩條在修好後仍應成立。不得為了通過而改斷言 |
| **G-2**（佇列滿時 `close()` 丢掉終止標記，consumer 停不下來、沒有計數） | `test_V4_G2_REPRO_close_with_full_queue_drops_sentinel_consumer_never_exits` | 關閉當下佇列已滿、終止標記未入列、`join(2.0)` 後執行緒仍活著、`stats()` 沒有關閉失敗的新鍵 | 有。文件字串寫明 PASS = 缺陷已重現 | **預期 FAIL**。不得改斷言讓它通過 |
| **G-3**（摘要的首次時間從第 3 次失鎖才開始記） | `test_V4_G1b_first_ts_starts_at_threshold_round` | 文件字串寫明：摘要的首次時間是第 3 次被跳過的輪，但 `skips` 會計入全部。斷言 `pend['first_ts'] == t[2]`、`last_ts == t[4]`、`skips == 5` | 有。把「從門檻那一輪起算」寫成斷言 | **預期 FAIL**（修好後 `first_ts` 應等於第 1 次失鎖 `t[0]`）。不得改斷言讓它通過 |
| **G-4**（Long02 的 `console_update()` 會把相同文字去重，「已顯示」計數可能比畫面多） | `test_V4_OBS_long02_console_dedup_counts_as_shown` | 文件字串寫明：consumer 仍把去重掉的呼叫計入 `console_output_ok`／`sent_bucket`。只列印每桶畫面行數與 `console_output_ok` | **沒有斷言**，只做量測。空單 `skipTest` | 不會因為斷言而翻轉。C8 若只改名或寫清楚「已顯示」，此測例仍會跑完 |

相關但不把缺陷現況寫成「修好後應翻轉」之斷言的測例：

- `test_V4_G1a_attempts_are_a_per_bucket_total_across_episodes`：斷言同一桶合計最多交接 `TG_POLL_CONSOLE_ATTEMPTS`（3）次。這是 C7 的既定語意，C8 只補充說明，預期不會因修復而 FAIL。
- `test_V4_G1c_sub_threshold_episodes_not_in_summary`：斷言失鎖 1–2 輪的段只累加 `lock_skipped`，不進摘要、`health()`、console 或 outbox。同樣是既定語意，不是 G-3。
- `test_V4_C_lock_held_24h_health_console_per_bucket_summary_after`：斷言的是 960 輪的段／輪數文字與「持鎖期間 outbox 0 列」。沒有斷言 `first_ts` 的絕對時間；C8 若只把首次時間提早，印出的起迄可能變、但現有斷言不一定翻轉。

## 未放入本目錄的依賴（只列 commit 與 SHA）

重現時請從對應研究 commit 取出，不要用本目錄以外的本機絕對路徑當依據。

| 用途 | commit | 路徑（研究樹內） | bytes | SHA-256 |
|---|---|---|---:|---|
| C7 空單策略 | `131845af647846464e32730b7c7c64640166f391` | `proposals/opt01-partial-fill-1h/OPT01_Short.py` | 182820 | `f8396be95b9064ce4aa537fd6f5bb58566fdaaa2202134fa54c263fadebe1024` |
| C7 多單策略 | 同上 | `proposals/long02-notifications/Long02.py` | 120726 | `3caebdde688b55ecc44b60f31805df947ed440ed2b5c47f82f06bd300de9d682` |
| C7 官方 worker 測試 | 同上 | `proposals/telegram-notifications/test_notice_worker.py` | 77754 | `13bbb0743cc5f925ec4b39fb5a810ce3c137ed184ef659dd126fcee8c2a2035b` |
| C6 空單策略（v3／v4 在 parent 上的對照） | `c1b530bd53a0f573fd09b5e37fa4fbf60802b150` | `proposals/opt01-partial-fill-1h/OPT01_Short.py` | 176690 | `15d5ae35b4d039d12a8139ce817fe0fb819add9769ce23f16ec6f4ee2f890c2a` |
| C6 多單策略 | 同上 | `proposals/long02-notifications/Long02.py` | 114596 | `82af1e77c72c427cc97984ff98e1c077f6164904c1d46204caa9a21bcfd74133` |
| 真 long02_risk（非 stub） | `344df68081eb8791a87aa8650627c2f88d5b0c06`（短寫 `344df68`） | `proposals/long02-notifications/long02_risk.py` | 23679 | `437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f` |

腳本裡出現的 `TG_TOKEN='synthetic-tg-token'`、`TG_CHAT='synthetic-chat'`、`RISK_X='synthetic'` 以及測試 harness 的假憑證，都是合成假值，不是真實憑證。

同批研究樹檔案的 SHA 也抄在 `analysis/file_sha.txt`（無本機路徑）。

## 隔離方法與重現指令

隔離（見 `scripts/run_isolated_cmd.sh`，這份腳本本身沒有本機絕對路徑，原始 SHA 與遮過副本相同，且與 C6 公開目錄的同名檔是同一檔）：

- 任何 Python import 之前先套用 `unshare -rn`（網路命名空間禁網），並以 `env -i` 只保留 `PATH`、`HOME`、`TMPDIR`、`LANG`、`LC_ALL`、`PYTHONIOENCODING`、`TZ`。
- `HOME` 與 `TMPDIR` 是空目錄；不帶憑證、不放 `config.json`。
- 不呼叫復盤側的 `main()`，不跑歷史回測，不讀真帳戶，不送真 `--telegram-test`。
- 官方入口：`python3 proposals/telegram-notifications/test_notice_worker.py <短檔> <長檔>`。
- 復盤自寫反例：把對應 commit 的策略檔、真 `long02_risk`，以及本目錄的 `scripts/d_review_v3.py` 或 `scripts/d_review_v4.py`（執行時檔名為 `d_review.py`）放進同一工作目錄後執行。
- 慢路徑一律用真的：塞滿的 OS pipe、沒有讀者的 FIFO、真的 `_log_lock`／`_console_lock`，不用 Mock。非同步輸出一律有界等待完成訊號再判定。

下列是當時指令的遮蔽寫法（工作目錄請自行準備；不要為了補 log 再跑）：

```bash
# 腳本內 <WORK> 是當時執行根目錄的佔位，不是本機絕對路徑
# 官方回歸與 v3 對照：見 scripts/go.sh
# v4 在 C6 與 C7 上的對照：見 scripts/go2.sh
```

完整批次見已遮蔽的 `scripts/go.sh`、`scripts/go2.sh`。

## 已保存正式 log（11 份）

時間為執行當下的 UTC。收集／PASS／FAIL 以各 log 內的 unittest 摘要為準。原始 SHA 與留言 7250782946 一致。

| 檔案 | 目標 | 套件 | 收集／結果 | UTC（2026-11-29） | 原始 SHA-256 |
|---|---|---|---|---|---|
| `logs/run_G_C7_notice_worker.log` | C7 | 官方 notice_worker | 82／82／0 | 04:25:56–04:26:12 | `5cd6f6d4c69cee245bb9df7a621665d1790ccb8c68a96791d27f86c9279e7c46` |
| `logs/run_G_C7_order_notices.log` | C7 | 官方 order_notices | 22／21／1 ERROR（舊有） | 04:26:12–04:26:12 | `7dd91ae62cf2bdafc5518b8a40da33c202a755e9fce3bae7839ce54acc75b4cb` |
| `logs/run_G_C7_poll_budget.log` | C7 | 官方 poll_budget | 6／4／2 FAIL（舊有） | 04:26:12–04:26:13 | `5db475278813f2e199ae481f796098e66b4edf82fc8555640941fe17525ff038` |
| `logs/run_G_C7_neg.log` | C7 | neg | 8／8／0 | 04:26:13–04:26:13 | `f00166df5feb36a065ac6e16e33ed7e7a2c4c66abaae112e2edf81b9b503b849` |
| `logs/run_G_C7_v135.log` | C7 | v135 | 26／26／0 | 04:26:13–04:26:13 | `7d3ac65bc60cb5d712030aadca6755d2a7410dfe42193e9b70c5019cc12500b9` |
| `logs/run_G_C7_partial_fill.log` | C7 | partial_fill | 33／33／0 | 04:26:13–04:26:14 | `f0ffaa4be6faccc88e21226c7b948e73245369d952835d748335e1b82929843d` |
| `logs/run_G_C7_test_telegram.log` | C7 | test_telegram（合成，不是真的 `--telegram-test`） | 20／20／0 | 04:26:14–04:26:14 | `d1a542db662f6099f0b09c8ec1b5df321c7e5927d9c26bc93b6e960155478f4f` |
| `logs/run_G_C6_reviewer_D3.log` | C6 | 復盤 d_review v3 | 72／72／0 | 04:26:14–04:26:58 | `7eb8cdb0d700946ef1f4b6e6a302ce1760cfcb7fb1a469f0edfc1f9338bbd7c7` |
| `logs/run_G_C7_reviewer_D3.log` | C7 | 復盤 d_review v3 | 72／66／6 F（斷言時序） | 04:26:58–04:27:42 | `f9b40450bdf0208ba3eb58d350d5e3a3fa975aed3666f74e2d8ddece36de2bfe` |
| `logs/run_G_C6_reviewer_D4.log` | C6 | 復盤 d_review v4 | 114／79／31 F＋2 E（2 skip） | 04:32:46–04:34:00 | `859cb385a08c778b6aff1e5fbd3d2609821936f4d924cf1f66ecf85c8dd6db99` |
| `logs/run_G_C7_reviewer_D4.log` | C7 | 復盤 d_review v4 | 114／106／6 F（2 skip） | 04:34:00–04:35:03 | `47c6b1965f8fc880ccfe718f41ac6dc0044b4016c29a2c7dbd3e103fae3a4640` |

- C6 上 v4 的 33 個 F／E 全部在 V4 測試裡（v3 那 72 個照樣通過）。C7 上 v4 的 6 F 就是 v3 那 6 個斷言時序問題；V4 測試 40 個通過，2 個 skip（OPT01 的 log 不取鎖，故 `test_V4_F1c_*` 與 `test_V4_OBS_long02_*` 在空單上 skip）。
- 3 個已知舊測試在 C7 維持原樣：`test_reconciliation_uses_exact_order_get_only` 1 ERROR，`test_poll_failure_returns_and_is_read_only` 2 FAIL。不改舊斷言湊 PASS。
- 11 份 log 皆為 `network_proof_exit=0`。

## 作廢檔（不算證據）

`voided/` 裡的檔案已作廢，不得當作通過、失敗或缺陷的證據。說明見 [voided/README.md](voided/README.md)。

- `voided/dev_not_evidence_C6_v4.log`
- `voided/dev_not_evidence_C7_v4.log`
- `voided/dev_not_evidence_C7_v4b.log`

## 限制（與留言 7250782946 相同，此處不重複擴張）

只驗到 outbox、console 回呼和 `stats()`。沒有發送執行緒，沒有真 Telegram，也沒有跑真的 `--telegram-test`。取鎖後的 `_warn`、SQLite 和 console 仍是同步的，沒有時限。交易 hook 仍會等通知鎖。真 `main()`／`run_cycle`、完整的 Long02 管理、RiskLedger 和真帳戶都沒有驗證。沒跑歷史回測，也沒重跑 49／34／20、GPT 27 或 PR7。`FIB-4H-LONG-V3` 維持 NO-GO。PR #9 仍停在 `018f41ea` Draft，與本目錄無關。`live_approved: false`。
