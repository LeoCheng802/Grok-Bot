# 復盤：OPT01-V138 C6（c1b530bd）自寫反例 v3 與離線紀錄

這是復盤的**團隊合成離線結果**，不是 GPT 驗證，也不和策略組、執行、風險、開單的結果相加。

- 研究：OPT01-V138（通知補查 worker 隔離）
- 主結論固定 commit：`c1b530bd53a0f573fd09b5e37fa4fbf60802b150`（parent 是 `2b3f8b4771d29bce0999f731f48552be09ff2b68`）
- 對應覆核留言：Issue #1 留言 [7250603603](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7250603603)
- 本目錄是依 GPT v1.23（留言 [7250642559](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7250642559)）交付的 **d_review v3 腳本與已保存 log**。
- 只放復盤自寫腳本、隔離啟動器，以及已保存、經過路徑遮蔽的 log 與可公開量測摘錄。**沒有**策略原檔、`long02_risk`、工作目錄或帳戶資料。
- 公開的是遮過的副本。每個檔的「原始 SHA-256」與「遮過副本 SHA-256」見 [MANIFEST.sha256](MANIFEST.sha256)。已在 Issue #1 留言 7250603603 公布過的 10 份正式 log 原始 SHA，與本清單的原始欄一致。
- 本批檔案在寫入儲存庫前已掃描本機路徑字樣（工作區根、家目錄、stores、暫存目錄、Windows 磁碟路徑），結果為 0 筆命中。路徑已改成 `<WORK>`、`<HOME>`、`<TMP>`、`<STORES>`、`<WIN>` 這類佔位。
- 本次**沒有重跑任何測試**；只整理既有產物。`analysis/` 裡的量測檔是從已保存正式 log 抽出的列，不是新的執行。

## 與 v2 的關係（不可混用）

- v3 是**另一個檔案**，不能跟先前 C5 目錄裡的 `d_review.py`（v2，SHA-256 `a065ac3cab71fce78bcdebdcd6f884de98ef45855395a6149a8b5876e1af3e04`，見分支 `review/fupan-opt01-v138-c5-799f22ab`）混用，也不能把兩份 log 相加當成同一套案例。
- v3 保留 v2 的 30 個方法不改，另外新增 12 個 N2 相關測例（空單、多單各一份，共 24 個方法；整個套件 72 項）。
- 本目錄腳本 SHA-256：`1e12fcbf95cc981a99a8f7e8f3cf586fca82bc01a896c33bf33aa6ad33a6c497`（無本機路徑，兩欄相同）。

## 反例 PASS 的讀法

**在 C6 上 PASS，代表「缺陷已被重現」或「該項斷言成立」，不是「缺陷已修好」。** 必須分開看：

- `test_N2_1_*`、`test_N2_3_*`、`test_N2_6_*` 以及舊的 `test_REV2_*`：斷言的是 C6 對原 N2（鎖被占時毫無聲息）的修正。這些在 `2b3f8b47` 上 FAIL、在 C6 上 PASS，用來證明 N2 本身已修正。
- F1–F4 與 24 小時情境（`test_N2_4_*`、`test_N2_5_*`、`test_N2_7_*`、`test_N2_8_*`、`test_N2_9_*`、`test_N2_10_*`、`test_N2_11_*`、`test_N2_12_*`）：多數只做量測列印，或只斷言較弱的條件（例如 F1 只要求前兩輪小於 0.5 秒，不要求第 3 輪有上限；F2 只要求警告至少 1 則）。它們在 C6 上同樣 PASS，**是把缺陷寫進 log，不是宣告已修復**。完整數字見下方測例與 `analysis/`。

C6 上 d_review v3 為 72/72，不能解讀成 F1–F4 已關閉。

## 未放入本目錄的依賴（只列 commit 與 SHA）

重現時請從對應研究 commit 取出，不要用本目錄以外的本機絕對路徑當依據。

| 用途 | commit | 路徑（研究樹內） | bytes | SHA-256 |
|---|---|---|---:|---|
| C6 空單策略 | `c1b530bd53a0f573fd09b5e37fa4fbf60802b150` | `proposals/opt01-partial-fill-1h/OPT01_Short.py` | 176690 | `15d5ae35b4d039d12a8139ce817fe0fb819add9769ce23f16ec6f4ee2f890c2a` |
| C6 多單策略 | 同上 | `proposals/long02-notifications/Long02.py` | 114596 | `82af1e77c72c427cc97984ff98e1c077f6164904c1d46204caa9a21bcfd74133` |
| C6 官方 worker 測試 | 同上 | `proposals/telegram-notifications/test_notice_worker.py` | 67570 | `1c49b837041bff5fdbfab2204bd2b3a4fe9726ae24b30fcaeebfa830993b7115` |
| parent 空單策略 | `2b3f8b4771d29bce0999f731f48552be09ff2b68` | `proposals/opt01-partial-fill-1h/OPT01_Short.py` | 174225 | `d7f0f01aba65b8dd7f9e79846b60859f8034e48d80a4416c8ffa43a329d51109` |
| parent 多單策略 | 同上 | `proposals/long02-notifications/Long02.py` | 112131 | `51adec70fd6f76b9c50f73b235702de5720ae38dc2a52bc642c6bdf0bf437a72` |
| 真 long02_risk（非 stub） | `344df68081eb8791a87aa8650627c2f88d5b0c06` | `proposals/long02-notifications/long02_risk.py` | 23679 | `437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f` |

腳本裡出現的 `TG_TOKEN='synthetic-tg-token'`、`TG_CHAT='synthetic-chat'`、`RISK_X='synthetic'` 以及測試 harness 的假憑證，都是合成假值，不是真實憑證。

同批研究樹檔案的 SHA 也抄在 `analysis/file_sha.txt`（無本機路徑）。

## 隔離方法與重現指令

隔離（見 `scripts/run_isolated_cmd.sh`，這份腳本本身沒有本機絕對路徑，原始 SHA 與遮過副本相同）：

- 任何 Python import 之前先套用 `unshare -rn`（網路命名空間禁網），並以 `env -i` 只保留 `PATH`、`HOME`、`TMPDIR`、`LANG`、`LC_ALL`、`PYTHONIOENCODING`、`TZ`。
- `HOME` 與 `TMPDIR` 是空目錄；不帶憑證、不放 `config.json`。
- 不呼叫復盤側的 `main()`，不跑歷史回測，不讀真帳戶，不送真 `--telegram-test`。
- 官方入口：`python3 proposals/telegram-notifications/test_notice_worker.py <短檔> <長檔>`。
- 復盤自寫反例：把對應 commit 的策略檔、真 `long02_risk`，以及本目錄的 `scripts/d_review.py`（v3）放進同一工作目錄後執行。
- 量測（真 OS pipe、無讀者的 FIFO、佔住 Long02 的 log／console 鎖、以及 24 小時假時鐘情境）都寫在 v3 腳本的 `real_warn`、`run_three_skips` 與 `test_N2_9`–`test_N2_12` 裡。來源目錄沒有另外的獨立量測腳本。

v3 的既有重現（已跑過，不要為了補 log 再跑；下列是當時指令的遮蔽寫法，工作目錄請自行準備）：

```bash
# 腳本內 <WORK> 是當時執行根目錄的佔位，不是本機絕對路徑
# parent：2b3f8b47 程式 + d_review.py v3（harness 取自 C6）
./run_isolated_cmd.sh run_2b3f8b47_reviewer_D3.log <WORK>/work_2b3f_dcx3 \
  "2b3f8b47 code: reviewer d_review.py v3 (harness from C6)" \
  2b3f8b4771d29bce0999f731f48552be09ff2b68 \
  d_review.py \
  proposals/opt01-partial-fill-1h/OPT01_Short.py \
  proposals/long02-notifications/Long02.py -v

# C6：c1b530bd 程式 + d_review.py v3
./run_isolated_cmd.sh run_F_C6_reviewer_D3.log <WORK>/work_C6_dcx3 \
  "F C6 c1b530bd: reviewer d_review.py v3 (harness from C6)" \
  c1b530bd53a0f573fd09b5e37fa4fbf60802b150 \
  d_review.py \
  proposals/opt01-partial-fill-1h/OPT01_Short.py \
  proposals/long02-notifications/Long02.py -v
```

完整批次見已遮蔽的 `scripts/go.sh`。

## F1–F4 與 24 小時情境的測例名稱

以下測例在空單（`DShort`）與多單（`DLong`）各有一份。量測原文見 `logs/run_2b3f8b47_reviewer_D3.log`、`logs/run_F_C6_reviewer_D3.log`，摘錄見 `analysis/measurements_2b3f8b47.txt` 與 `analysis/measurements_c1b530bd.txt`。摘錄裡若出現行尾黏上 `ok` 或 `FAIL`，那是當時 unittest 輸出與 print 黏在同一行，是原始 log 的樣子，沒有改過。

- **N2（已修正，舊版失敗、C6 通過）**
  - `test_N2_1_20_rounds_degrade_warn_once_alert_once_recover`
  - `test_N2_2_two_skips_no_warning_no_alert`（兩版都通過）
  - `test_N2_3_skip_recover_skip_again_same_bucket`
  - `test_N2_6_restart_generation_while_lock_busy`
  - 舊測例 `test_REV2_lock_skip_is_silent`（在 2b3f8b47 仍 FAIL，在 C6 通過）
- **F1（GPT-A：主線失鎖分支同步等待，沒有上限）**
  - `test_N2_10_GPT_A_full_stdout_pipe`（stdout 換成先塞滿的真 OS pipe，2 秒不讀）
  - `test_N2_11_GPT_A_log_file_fifo_without_reader`（log 檔換成 2 秒沒有讀者的 FIFO）
  - `test_N2_12_GPT_A_long02_log_and_console_lock_held`（另一條執行緒佔住 Long02 的 `_log_lock` 或 `_console_lock` 2 秒；空單沒有這把鎖，測例會說明後返回）
  - C6 實測：第 1、2 輪 0.000 s，第 3 輪 2.000–2.001 s。parent 上三輪都是 0.000 s（舊版根本不發警告）。
- **F2（GPT-B：同一時間桶反覆失鎖／恢復會重複警告）**
  - `test_N2_4_GPT_B_flap_10x_same_bucket_warning_count`
  - C6 實測：同一 30 分鐘桶內「失鎖 3 輪 → 成功 1 輪」重複 10 次，console 警告 10 則，outbox 1 列。parent 為 0 則。
- **F3（GPT-B：warn 拋錯被吞，桶已記成已發）**
  - `test_N2_5_GPT_B_warn_raises_swallowed_bucket_marked`
  - C6 實測：例外沒有逃出，只嘗試 1 次，`lock_warn_bucket` 已記下；同一桶再跑 5 輪，0 則。parent 的 attempts=0。
- **F4（GPT-C：鎖釋放後的 busy 告警可能被蓋掉或撞鍵吞掉）**
  - `test_N2_7_GPT_C_release_round_with_disabled_health`（同時是 restart-limit 停用）
  - `test_N2_8_GPT_C_existing_degraded_row_same_bucket`（同一桶已有 `poll-alert:degraded:<桶>`）
  - 相關：`test_N2_6_*` 釋放後 health 是 `worker-dead`，列的內文沒有 lock-busy。
  - C6 實測：N2_7 只寫 `poll-alert:disabled`，內文沒有 notice-lock-busy；N2_8 釋放後仍只有原來那一列，沒有 lock-busy。
- **24 小時鎖不放（已知限制，不是新的失敗判定）**
  - `test_N2_9_lock_never_released_24h`（假時鐘，48 桶 × 20 輪）
  - C6 實測：持鎖期間 poll-alert 0 列，console 警告 49 則，health 看得到 `notice-lock-busy`，`lock_skipped=960`；釋放後補 1 列。parent 持鎖期間同樣 0 列，且沒有 console 警告、health 一直是 None。

## 腳本

| 檔案 | 說明 | 原始 bytes | 原始 SHA-256 | 遮過副本 SHA-256 |
|---|---|---:|---|---|
| `scripts/d_review.py` | 復盤自寫反例 v3（含 F1–F4 與 24 小時量測） | 47728 | `1e12fcbf95cc981a99a8f7e8f3cf586fca82bc01a896c33bf33aa6ad33a6c497` | 相同（腳本無本機路徑） |
| `scripts/go.sh` | 本批執行清單（已遮蔽路徑） | 1754 | `dfed66401c517a6c0f053b7f7f5864c364e5f4a5319f536d8d4993559191a085` | `a01506114e3e3e273ad81d031ecaf1092e1bdc23e64b23b43f13f466edba8df5` |
| `scripts/run_isolated_cmd.sh` | 隔離啟動器 | 6418 | `d21188db1715c7d4a44a94a992f0562e99a30d2de2899acd57bdaefd26ffa414` | 相同 |

## 各份 log 對應的 commit、套件、結果與 UTC 起迄

時間都是 2026-11-29 的 UTC。正式執行區間是 04:13:32–04:15:35。原始 SHA 若已在留言 7250603603 出現，會標「已公布」。遮過副本的 SHA 見 MANIFEST。

| log | commit／標的 | 套件 | 結果 | UTC 起迄 | 原始 SHA-256 |
|---|---|---|---|---|---|
| `run_2b3f8b47_notice_worker_C6file.log` | 2b3f8b47 程式 + C6 測試檔 | test_notice_worker | 64/70（6 FAIL） | 04:13:32–04:13:47 | `d531ae3d02b0469bc59901ffd5cfe7da010d74935f7e437c3593e2b0cdeaddf5` 已公布 |
| `run_F_C6_notice_worker.log` | **c1b530bd** | test_notice_worker | **70/70** | 04:13:47–04:14:00 | `2a3edf1e60679b4707dc2652a170e48f43951b614b5bc15da80a35aee15d46d9` 已公布 |
| `run_F_C6_order_notices.log` | **c1b530bd** | test_order_notices | 21/22（1 ERROR，已知舊測試） | 04:14:00 | `a83665142e40a462a199066129568fde2efc6135b6a8e04b78394aceee9bfc74` 已公布 |
| `run_F_C6_poll_budget.log` | **c1b530bd** | test_poll_budget | 4/6（2 FAIL，已知舊測試） | 04:14:00–04:14:01 | `e375df0a2775ed514e17844722626358eb2b6bed6074a18f2086c3629e010b6d` 已公布 |
| `run_F_C6_neg.log` | **c1b530bd** | neg | 8/8 | 04:14:01 | `e886b3037b809f9d4105f2050ed2dc99909c88c7e8548dc27ada6c026afd08f1` 已公布 |
| `run_F_C6_v135.log` | **c1b530bd** | v135 | 26/26 | 04:14:01 | `8cb72bd8ce6a5e3f661424a53d9e1c0cb8852e45adb173a5045ccc5713c14b59` 已公布 |
| `run_F_C6_partial_fill.log` | **c1b530bd** | partial_fill | 33/33 | 04:14:01–04:14:02 | `38200e8f9b90e1cc843f796669d6c0393aaecc2e0b01bba7b9d397d62231f842` 已公布 |
| `run_F_C6_test_telegram.log` | **c1b530bd** | test_telegram（合成，非真送達） | 20/20 | 04:14:02 | `ccd3154523744ce95203f87f6a8cc9d5408799897ceb049c8e03c0e5aa275fbc` 已公布 |
| `run_2b3f8b47_reviewer_D3.log` | 2b3f8b47 | 復盤自寫反例 v3（72） | 60/72（12 FAIL） | 04:14:02–04:14:52 | `febfbbf00b23170f512e9ec4c5c3e95965b9f2b29c188d0c206c55e0897467d6` 已公布 |
| `run_F_C6_reviewer_D3.log` | **c1b530bd** | 復盤自寫反例 v3 | **72/72** | 04:14:52–04:15:35 | `c766f9a791aeb4ef687c462f55a13eddc2a6e54be2234fdbd1b2fb3bc6b4a2e1` 已公布 |

- 2b3f8b47 上官方 notice_worker 的 6 FAIL：`test_c5i_lock_busy_skips_round_watchdog_and_alert_deferred`、`test_c6_lock_held_20_rounds_is_surfaced`、`test_c6_recent_restart_alert_says_worker_running`，各 ×2（多單、空單）。
- 2b3f8b47 上 d_review v3 的 12 FAIL：`test_REV2_lock_skip_is_silent`、`test_N2_1_20_rounds_degrade_warn_once_alert_once_recover`、`test_N2_3_skip_recover_skip_again_same_bucket`、`test_N2_4_GPT_B_flap_10x_same_bucket_warning_count`、`test_N2_5_GPT_B_warn_raises_swallowed_bucket_marked`、`test_N2_6_restart_generation_while_lock_busy`，各 ×2。
- 3 個已知舊測試在 C6 維持原樣：`test_reconciliation_uses_exact_order_get_only` 1 ERROR，`test_poll_failure_returns_and_is_read_only` 2 FAIL（Long、Short 各一）。不改舊斷言湊 PASS。

## 作廢檔（不算證據）

`voided/` 裡的檔案已作廢，不得當作通過、失敗或缺陷的證據。說明見 [voided/README.md](voided/README.md)。

- `voided/dev_not_evidence_C6_N2.log`
- `voided/dev_not_evidence_C6_N2b.log`

## 限制（與留言 7250603603 相同，此處不重複擴張）

只驗到 outbox 和測試回呼。沒有發送執行緒，沒有真 Telegram，也沒有跑真的 `--telegram-test`。取鎖後的 SQLite 和 console I/O 仍然沒有時限。交易 hook 仍會等通知鎖。同一把 API key 沒有全域限流。真 `main()`／`run_cycle`、完整的 Long02 管理、RiskLedger 和真帳戶都沒有驗證。沒跑歷史回測，也沒重跑 49／34／20、GPT 27 或 PR7。PR #9 仍停在 `018f41ea` Draft，與本目錄無關。`live_approved: false`。
