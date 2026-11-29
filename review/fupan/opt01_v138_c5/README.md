# 復盤：OPT01-V138 C5（799f22ab）自寫反例與離線紀錄

這是復盤的**團隊合成離線結果**，不是 GPT 驗證，也不和策略組、執行、風險、開單的結果相加。

- 研究：OPT01-V138（通知補查 worker 隔離）
- 主結論固定 commit：`799f22ab8bd11712c17d24fa60c5c524538cdb36`（分支 `research/opt01-v138-notice-worker-isolation`）
- 舊版失敗參照：`b161befab9e0c344ad5afa8b6acfed6d14571de3`、`afba1be989d1e616a50f9fa706a83f44edd4971b`、`75b42b949372a61fd573e751a92ff34002889e44`、`fcb36e71ffe407c9471fe9b8b7d7512d943ec59e`
- 對應覆核留言：Issue #1 留言 [7250379058](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7250379058)
- 本目錄只放復盤自寫腳本、C 時期反例腳本，以及已保存、經過路徑遮蔽的 log。**沒有**策略原檔、`long02_risk`、工作目錄或帳戶資料。
- 公開的是遮過的副本。每個檔的「原始 SHA-256」與「遮過副本 SHA-256」見 [MANIFEST.sha256](MANIFEST.sha256)。已在 Issue #1 留言 7250379058 公布過的原始 log SHA，與本清單的原始欄一致。
- 本批檔案在寫入儲存庫前已掃描本機路徑字樣（工作區根、家目錄、stores、暫存目錄、Windows 磁碟路徑），結果為 0 筆命中。路徑已改成 `<WORK>`、`<HOME>`、`<TMP>`、`<STORES>`、`<WIN>` 這類佔位。
- 本次**沒有重跑任何測試**；只整理既有產物。

## 未放入本目錄的依賴（只列 commit 與 SHA）

重現時請從對應研究 commit 取出，不要用本目錄以外的本機絕對路徑當依據。

| 用途 | commit | 路徑（研究樹內） | bytes | SHA-256 |
|---|---|---|---:|---|
| C5 空單策略 | `799f22ab8bd11712c17d24fa60c5c524538cdb36` | `proposals/opt01-partial-fill-1h/OPT01_Short.py` | 174225 | `d7f0f01aba65b8dd7f9e79846b60859f8034e48d80a4416c8ffa43a329d51109` |
| C5 多單策略 | 同上 | `proposals/long02-notifications/Long02.py` | 112131 | `51adec70fd6f76b9c50f73b235702de5720ae38dc2a52bc642c6bdf0bf437a72` |
| C5 官方 worker 測試 | 同上 | `proposals/telegram-notifications/test_notice_worker.py` | 48610 | `7552208aa8a9928f04033e8870984e5c02e0b98995e47661d044e620d1b8e110` |
| C2/C3 空單策略 | `b161befab9e0c344ad5afa8b6acfed6d14571de3` | `proposals/opt01-partial-fill-1h/OPT01_Short.py` | 171899 | `1d8376d9aadeef227015abb1a22231e8ab745661e6158112f69cc37cb547ca0b` |
| C2/C3 多單策略 | 同上 | `proposals/long02-notifications/Long02.py` | 109805 | `56ee3c11dc2130a96546830d43604621bff640c44032bbc543ab1c57cf3ae23b` |
| 真 long02_risk（非 stub） | `344df68081eb8791a87aa8650627c2f88d5b0c06` | `proposals/long02-notifications/long02_risk.py` | 23679 | `437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f` |

腳本裡出現的 `TG_TOKEN='synthetic-tg-token'`、`TG_CHAT='synthetic-chat'`、`RISK_X='synthetic'` 以及測試 harness 的假憑證，都是合成假值，不是真實憑證。

## 隔離方法與重現指令

隔離（見 `scripts/run_isolated_cmd.sh`，這份腳本本身沒有本機絕對路徑，原始 SHA 與遮過副本相同）：

- 任何 Python import 之前先套用 `unshare -rn`（網路命名空間禁網），並以 `env -i` 只保留 `PATH`、`HOME`、`TMPDIR`、`LANG`、`LC_ALL`、`PYTHONIOENCODING`、`TZ`。
- `HOME` 與 `TMPDIR` 是空目錄；不帶憑證、不放 `config.json`。
- 不呼叫復盤側的 `main()`，不跑歷史回測，不讀真帳戶，不送真 `--telegram-test`。
- 官方入口：`python3 proposals/telegram-notifications/test_notice_worker.py <短檔> <長檔>`。
- 復盤自寫反例：把對應 commit 的策略檔、真 `long02_risk`，以及本目錄的 `scripts/d_review.py`（v2）放進同一工作目錄後執行。

N1／N2 的既有重現（已跑過，不要為了補 log 再跑；下列是當時指令的遮蔽寫法，工作目錄請自行準備）：

```bash
# 腳本內 <WORK> 是當時執行根目錄的佔位，不是本機絕對路徑
# N1：b161befa 程式 + d_review.py v2
./run_isolated_cmd.sh run_b161befa_reviewer_D2.log <WORK>/work_b161befa_dcx2 \
  "b161befa code: reviewer d_review.py v2 (harness from 799f22ab)" \
  b161befab9e0c344ad5afa8b6acfed6d14571de3 \
  d_review.py \
  proposals/opt01-partial-fill-1h/OPT01_Short.py \
  proposals/long02-notifications/Long02.py -v

# N2：C5 799f22ab 程式 + d_review.py v2
./run_isolated_cmd.sh run_E_799f22ab_reviewer_D2.log <WORK>/work_799f22ab_dcx2 \
  "E 799f22ab: reviewer d_review.py v2 (harness from 799f22ab)" \
  799f22ab8bd11712c17d24fa60c5c524538cdb36 \
  d_review.py \
  proposals/opt01-partial-fill-1h/OPT01_Short.py \
  proposals/long02-notifications/Long02.py -v
```

完整批次見已遮蔽的 `scripts/go.sh`（第一批，b161befa／舊版反例）與 `scripts/go2.sh`（第二批，含 C5 與 v2 反例）。

## N1（b161befa 上的自寫測例）

- 缺陷：預設 backoff 下，同一條卡住的執行緒被重複 append 進 `abandoned`，在 +70 秒就以 `lingering-threads` 提前停用。afba1be 起已修，799f22ab 通過。
- 腳本：`scripts/d_review.py`（v2）
- 證據 log：`logs/run_b161befa_reviewer_D2.log`（40/48，UTC 03:51:14–03:51:46）
  - 原始 SHA-256：`7e0c76ebf2929155eb18e431d885a32ac97e4b4441bbceabba665a7637919eb8`（與留言 7250379058 一致）
  - 遮過副本 SHA-256：`a2cf25da1ca6c7e418eb2cdc2dc470e2eacd8444a27a29ced9a8fc48ec49fc66`
- 失敗測例名稱（空單、多單各一）：
  - `DShort.test_REV1_stuck_before_next_restart_no_duplicate_abandoned`
  - `DLong.test_REV1_stuck_before_next_restart_no_duplicate_abandoned`
- 重現輸入 → 預期 → 實際：
  - **輸入**：保留預設 5 秒 backoff；先走到 4 次重啟（`next_restart = +75` 秒）；新世代卡住後，在 +66～+72 秒每秒呼叫 `supervise`。
  - **預期**：`abandoned` 只計 1 條互異執行緒；不會因 `lingering-threads` 停用；+75 秒才正常重啟。
  - **實際（b161befa）**：同一執行緒被 append 5 次（斷言 `5 != 1`），+70 秒以 `lingering-threads` 停用。多單與空單的 trace 相同：`(66, 1, 1, False, '')` … `(70, 5, 1, True, 'lingering-threads')`。
- 相關通過測例（同一份 v2 log，不算 N1 失敗，只說明恢復仍發生）：
  - `DShort.test_REV1b_duplicate_lingering_recovers_after_thread_ends`
  - `DLong.test_REV1b_duplicate_lingering_recovers_after_thread_ends`
  - 卡住執行緒返回後，+210 秒恢復（`disabled=False`，`restarts=5`）。提前停用與事後恢復兩段都有實測。
- 官方 `test_notice_worker.py`（799f22ab 測試檔套在 b161befa 程式，log `run_b161befa_notice_worker_799file.log`，46/54）也有對應失敗：`test_c4_same_stuck_thread_counted_once`、`test_c5_default_backoff_stuck_thread_counted_once_then_recovers`（空單、多單各一）。那是策略組測試檔，不是復盤自寫測例；N1 的固定來源以 `d_review.py` 的 `test_REV1_*` 為準。

## N2（799f22ab 上仍失敗的兩個測例）

- 缺陷：`lock_skipped` 只累加，沒有人讀，也不告警；`health()` 不依它產生狀態。告警寫入本身也在成功取得同一把通知鎖之後，所以鎖長期被占時告警也送不出去。C5 仍在。
- 腳本：`scripts/d_review.py`（v2）
- 證據 log：`logs/run_E_799f22ab_reviewer_D2.log`（**46/48**，2 FAIL，UTC 03:52:17–03:52:48）
  - 原始 SHA-256：`99878f9be31faefbd58a9aece4a3fc0fd3d1af645040b61e90b47413272723bf`（與留言 7250379058 一致）
  - 遮過副本 SHA-256：`8d6747e616575f4cdbf41f66d40bbf1476b902e120bab8537501ebcc09afb218`
- 兩個 FAIL 的測例名稱：
  - `DShort.test_REV2_lock_skip_is_silent`
  - `DLong.test_REV2_lock_skip_is_silent`
- 重現輸入 → 預期 → 實際：
  - **輸入**：另一條執行緒持通知鎖（測試裡持 30 秒），對 `_telegram_poll_orders` 連跑 20 輪。
  - **預期**：`lock_skipped=20`，且至少有一則 console 警示或 outbox 告警（`warned > 0 or self.alerts()`）。
  - **實際（799f22ab）**：`lock_skipped=20`，`console warnings=0`，`alerts=[]`，`health()=None`。斷言失敗訊息：`[] is not true : consecutive lock skips are counted but never surfaced`。多單、空單相同。
- 同一測例在 b161befa／afba1be 的 v2 log 也 FAIL，代表這不是 C5 新引入，而是到 C5 仍未修。

## 腳本

| 檔案 | 說明 | 原始 bytes | 原始 SHA-256 | 遮過副本 SHA-256 |
|---|---|---:|---|---|
| `scripts/d_review.py` | 復盤自寫反例 v2（N1／N2 與六項缺陷；C5 結論用這份） | 31768 | `a065ac3cab71fce78bcdebdcd6f884de98ef45855395a6149a8b5876e1af3e04` | 相同（腳本無本機路徑） |
| `scripts/d_review_v1.py` | 復盤自寫反例 v1（第一批；b161befa 上有 1 個 I/O 抖動 FAIL，v2 重跑後通過，不算缺陷） | 25481 | `623d0ae2557e92510f3833bcbdba9a6863708d27ea4ac31a4301196e8d20a1c7` | 相同 |
| `scripts/go.sh` | 第一批執行清單（已遮蔽路徑） | 2662 | `c87f51446029e38dde21feda09294971cc37c1f280cc56ed5411745f57c1a6fe` | `94203f7787bb97d6e10c5ef7cde2adcde0f51278aaec20f8489d1a2dda6afeb2` |
| `scripts/go2.sh` | 第二批執行清單（已遮蔽路徑） | 2916 | `d7e9b332695ac91389e0214ad7395dda400f18e2a34e63ecae0c21ac9e2d6acd` | `186b037d0b9d6cf794805750f48dffce3b5d0116eca6868b754c1ec6de7d2d4c` |
| `scripts/run_isolated_cmd.sh` | 隔離啟動器 | 6418 | `d21188db1715c7d4a44a94a992f0562e99a30d2de2899acd57bdaefd26ffa414` | 相同 |
| `scripts/c_counterex_review.py` | C 時期反例 A–I（原腳本不改） | 11674 | `8bf5642e90ab1b0b18ba73e7d4db8a66f0e67c254aca8617407d090d7a62fe42` | 相同 |
| `scripts/c_counterex_review2.py` | C 時期反例 J–L（原腳本不改） | 5767 | `8b0fefdaaf38d7215b7635d2b85c0c30ba3f4cf8825f6b4a24a6594a952f4b3b` | 相同 |

## 各份 log 對應的 commit、套件、結果與 UTC 起迄

時間都是 2026-11-29 的 UTC。原始 SHA 若已在留言 7250379058 出現，會標「已公布」。遮過副本的 SHA 見 MANIFEST。

| log | commit／標的 | 套件 | 結果 | UTC 起迄 | 原始 SHA-256 |
|---|---|---|---|---|---|
| `run_75b42b94_notice_worker_newfile.log` | 75b42b94 程式 + b161befa 測試檔 | test_notice_worker | 31/46 | 03:16:06–03:16:30 | `2c87b44ddf23198c4709f416986cc83e3e8d481fd9bc1755847d9c4392b3fdcd` 已公布 |
| `run_D_b161befa_notice_worker.log` | b161befa | test_notice_worker | 46/46 | 03:16:30–03:16:42 | `493781861baec6915e5eac1fe6bd12053a500adb051ba13749dcb66b96c8ea38` 已公布 |
| `run_D_b161befa_order_notices.log` | b161befa | test_order_notices | 21/22（1 ERROR，已知舊測試） | 03:16:42–03:16:43 | `a50d0e1e71f53a4317cd3f324dd3c07535607e0e85eb4386b83aeedcda7fc6a5` 已公布 |
| `run_D_b161befa_poll_budget.log` | b161befa | test_poll_budget | 4/6（2 FAIL，已知舊測試） | 03:16:43 | `e2fe6d99cfaa563ccc91e1dd5c5b646366c6461e446b0eaa23b12ab144f0f452` 已公布 |
| `run_D_b161befa_neg.log` | b161befa | neg | 8/8 | 03:16:43–03:16:44 | `d9b86f3029cfd092d0d21f648b018ebad75a21f015d0e099ae312892cda09561` 已公布 |
| `run_D_b161befa_v135.log` | b161befa | v135 | 26/26 | 03:16:44 | `2e526bdc09b0848ebdbf49693694fe0c0f4024559d875dc752d84b6786ddbcea` 已公布 |
| `run_D_b161befa_partial_fill.log` | b161befa | partial_fill | 33/33 | 03:16:44 | `4eb360630be13b0409d8f3a7c22476456df41af3d9f61616cbcc68f99011a1a8` 已公布 |
| `run_D_b161befa_test_telegram.log` | b161befa | test_telegram（合成，非真送達） | 20/20 | 03:16:44–03:16:45 | `923bad4a93f732c5cc8a3838889fbcfb02c814936ed6154300df5e38154df27e` 已公布 |
| `run_fcb36e71_reviewer_D.log` | fcb36e71 | 復盤自寫反例 v1（38） | 13/38 | 03:16:45–03:23:52 | `e68527db6adaf3da200ce40257396b1df9ec57e1c2222eb239a2b5e59d6bb73f` 已公布 |
| `run_75b42b94_reviewer_D.log` | 75b42b94 | 復盤自寫反例 v1 | 13/38 | 03:23:52–03:36:46 | `e40757e48922ed915b601f8fa150c4b490395122c826b8f311afd5498cfd20f9` 已公布 |
| `run_D_b161befa_reviewer_D.log` | b161befa | 復盤自寫反例 v1 | 33/38 | 03:36:46–03:41:18 | `2770e50df55324055d93b6d85804e9ebc0e04ef8b89a32fb423024ac360ba3b1` 已公布。其中 1 個 FAIL 是主機 I/O 抖動的 3 秒等待逾時，v2 重跑後通過，不算缺陷 |
| `run_D_b161befa_old_counterex1.log` | b161befa | C 時期反例 A–I（原腳本不改） | 12/18 | 03:41:18–03:41:31 | `a7185d156385d14d4f4dba0c92ab3bea5896eb550035fcad74558269da0ad524` |
| `run_D_b161befa_old_counterex2.log` | b161befa | C 時期反例 J–L（原腳本不改） | 2/6 | 03:41:31–03:41:38 | `563c8861c9bec37aaa1649d446ec0488491a3b9651f65b2f0b0626814aefb244` |
| `run_b161befa_notice_worker_799file.log` | b161befa 程式 + 799f22ab 測試檔 | test_notice_worker | 46/54 | 03:50:23–03:50:42 | `28155f3a978dd6c69b4e3702782f6be8dddb5be70b10eb5576bd76f881bcdfe4` 已公布 |
| `run_afba1be_notice_worker_799file.log` | afba1be 程式 + 799f22ab 測試檔 | test_notice_worker | 50/54 | 03:50:42–03:50:58 | `afc5534f8a0f61363162a0c6fc6f6ac81b33481ccb1276ae403729ab1fbaff33` 已公布 |
| `run_E_799f22ab_notice_worker.log` | **799f22ab** | test_notice_worker | **54/54** | 03:50:58–03:51:12 | `2bad83d7a231aa7c29396ad6a5b352815002f035936ae5792ae779c7bd4a4b2b` 已公布 |
| `run_E_799f22ab_order_notices.log` | **799f22ab** | test_order_notices | 21/22（1 ERROR，已知舊測試） | 03:51:12 | `94cb62b05288ea551afcd82469b3c97fb5d5a749e5f6029bdd21ab17c2ea28ad` 已公布 |
| `run_E_799f22ab_poll_budget.log` | **799f22ab** | test_poll_budget | 4/6（2 FAIL，已知舊測試） | 03:51:12–03:51:13 | `94c0ea8c2ea1cb704d13a199a494594072d22f12a439f8ee0b9c96968779b93e` 已公布 |
| `run_E_799f22ab_neg.log` | **799f22ab** | neg | 8/8 | 03:51:13 | `a485931aec70fe766b71f7e2c7beff91994f23dbb5279a0c755751f7984f1461` 已公布 |
| `run_E_799f22ab_v135.log` | **799f22ab** | v135 | 26/26 | 03:51:13 | `60fe89d302f44ddd7873fbd325f12983637a8600dab9c3ade336a9b40aa84744` 已公布 |
| `run_E_799f22ab_partial_fill.log` | **799f22ab** | partial_fill | 33/33 | 03:51:13–03:51:14 | `6056cb488505fb3903e2d5f156d7eab65ec8c316255be512dd4739244a179ecb` 已公布 |
| `run_E_799f22ab_test_telegram.log` | **799f22ab** | test_telegram（合成，非真送達） | 20/20 | 03:51:14 | `44890c9eaf3942b2896bfae1487bfd1db00d03dfab52a10a1361c962d942de5d` 已公布 |
| `run_b161befa_reviewer_D2.log` | b161befa | 復盤自寫反例 v2（48） | 40/48（含 N1） | 03:51:14–03:51:46 | `7e0c76ebf2929155eb18e431d885a32ac97e4b4441bbceabba665a7637919eb8` 已公布 |
| `run_afba1be_reviewer_D2.log` | afba1be | 復盤自寫反例 v2 | 42/48 | 03:51:46–03:52:17 | `ee616f2402f4b76f447a683c9dfba41aa532e1023ab69aae0629798eb8057337` 已公布 |
| `run_E_799f22ab_reviewer_D2.log` | **799f22ab** | 復盤自寫反例 v2 | **46/48**（2 FAIL＝N2） | 03:52:17–03:52:48 | `99878f9be31faefbd58a9aece4a3fc0fd3d1af645040b61e90b47413272723bf` 已公布 |
| `run_E_799f22ab_old_counterex1.log` | **799f22ab** | C 時期反例 A–I（原腳本不改） | 12/18 | 03:52:48–03:53:01 | `3475187acf711d72f53d41c516bd93fa0e5ef65e9af7d0408ad41e6b68fdd68c` 已公布 |
| `run_E_799f22ab_old_counterex2.log` | **799f22ab** | C 時期反例 J–L（原腳本不改） | 2/6 | 03:53:01–03:53:07 | `487d94d263a2bf9b69b96ea6292eb781f613e38d5fb872ebe7659bfafb44137b` 已公布 |

3 個已知舊測試在 799f22ab 維持原樣：`test_reconciliation_uses_exact_order_get_only` 1 ERROR，`test_poll_failure_returns_and_is_read_only` 2 FAIL（Long、Short 各一）。不改舊斷言湊 PASS。

## 作廢檔（不算證據）

`voided/` 裡的檔案已作廢，不得當作通過、失敗或缺陷的證據。說明見 [voided/README.md](voided/README.md)。

- `voided/dev_not_evidence_run1_D_review_b161befa.log`
- `voided/invalid_interrupted_run_D_b161befa_reviewer_D_run2.log`

## 限制（與留言 7250379058 相同，此處不重複擴張）

恢復只驗到合成補查路徑與 outbox 寫入，不是 Telegram 已送達。取鎖後仍有 SQLite／console I/O；交易通知掛鉤可能等鎖；同一把 API key 沒有全域限流。未跑歷史回測，未重跑 49／34／20、GPT 27 或 PR7。PR #9 仍停在 `018f41ea` Draft，與本目錄無關。
