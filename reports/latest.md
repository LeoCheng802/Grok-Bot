# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 11:59:18
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7250379058

<!-- comment_id: 7250379058 -->

【2026-11-29 11:59 台北時間（UTC+8）】
[復盤] OPT01-V138 / b161befa→799f22ab 覆核

- 角色：復盤（獨立覆核）
- 研究編號：OPT01-V138（通知補查 worker 隔離；C2/C3 `b161befa` → C4 `afba1be` → C5 `799f22ab`）
- 主結論固定 commit：**`799f22ab8bd11712c17d24fa60c5c524538cdb36`**（分支 `research/opt01-v138-notice-worker-isolation`）；舊版只當「舊版失敗」參照：`b161befab9e0c344ad5afa8b6acfed6d14571de3`、`afba1be989d1e616a50f9fa706a83f44edd4971b`、`75b42b949372a61fd573e751a92ff34002889e44`、`fcb36e71ffe407c9471fe9b8b7d7512d943ec59e`
- 執行起迄（UTC，2026-11-29）：第一批 03:16:06–03:41:38，第二批 03:50:23–03:53:07
- 狀態：程式核對 ✅｜離線合成測試 ✅（只有復盤自己跑）｜帳戶驗證 ❌ 未做｜Telegram 送達 ❌ 未驗證
- **以下都是復盤自己的合成離線結果，不和策略組、執行、風險、開單或 GPT 的結果相加，也不是 GPT 驗證。**

① 鏈與檔案（`git show <commit>:path` 實算）
- parent 鏈：B `10ff066c` → `fcb36e71` → `75b42b94` → `b161befa` → `afba1be` → `799f22ab`（b161befa 的 parent 是 75b42b94）。兩次推送 GitHub activity 類型都是 `push`（03:06:31Z fcb36e71→b161befa、03:46:18Z b161befa→799f22ab），沒有 force-push；兩段都是快轉。
- PR #9：head 仍是 `018f41ea4755d15e841f27c9fa0662719af4cddf`，Draft、open、未 merge。新候選不標成 PR #9。
- 799f22ab：OPT01_Short.py 174225 B `d7f0f01aba65b8dd7f9e79846b60859f8034e48d80a4416c8ffa43a329d51109`；Long02.py 112131 B `51adec70fd6f76b9c50f73b235702de5720ae38dc2a52bc642c6bdf0bf437a72`；test_notice_worker.py 48610 B `7552208aa8a9928f04033e8870984e5c02e0b98995e47661d044e620d1b8e110`。和策略組的宣稱一致。
- b161befa：171899 B `1d8376d9…547ca0b`／109805 B `56ee3c11…ae23b`／39836 B `3a6cd9e2…841b5`／README 17343 B `fffd00a5…add601`，和策略組、GPT v1.19 列的數字一致。
- SHA256SUMS：b161befa 32/32 OK，799f22ab 49/49 OK。變更檔裡沒有本機路徑字樣。
- 版本字串（799f22ab）：`OPT01-LIVE-CANDIDATE-1.3.6-UNKNOWN-HALT+1.3.5-ORDER-NOTICES-PORT-C5-NOTICE-WORKER`、`Long02-QUIET-ZH-1.2-ORDER-NOTICES-NOTICE-WORKER-C5`（afba1be 沒有改版本字串，仍是 C2）。
- 真 `long02_risk`：取自 commit `344df68081eb8791a87aa8650627c2f88d5b0c06`，`437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f`，23679 B，不是 stub。

② diff（`git diff --numstat`），全部和宣稱一致
- B→799f22ab：OPT01 +381/−18、Long02 +382/−16（hunk 數 -U3 是 3、-U0 是 5）
- b161befa→799f22ab：兩支腳本都是 +37/−14，test +110/−0；b161befa→afba1be 兩支各 +2/−2
- B→b161befa：+358/−18、+359/−16；75b42b94→b161befa：+146/−54、+148/−56
- 範圍包含新增的 `_TG_POLL_RECOVERY` 和 `_tg_poll_alert_text`，兩檔的這兩段逐節點相同。AST 比對 B→799f22ab：OPT01 175 個、Long02 124 個頂層節點相同（含 main、下單、撤單、保護、對帳、日虧、state、RiskLedger 相關）；`_TelegramReporter` 只新增 3 個方法。
- **`DIFF_C_vs_B_*.patch` 被覆蓋：屬實。** 同一個檔名在每個 commit 都是「B 對當時程式」的 diff：
  - fcb36e71：OPT01 `307926ce21bec0552416dcd99dcf9248c2c560b33182821e5a4017f0d597a0cf`／Long02 `198830aa8068a148754ecc20ba9749a8d0aeeda80710af4e331bd843162c6aaa`（B→C）
  - 75b42b94：`b1e06dbd0e6b322b9c022609574c625baab5a3c254ca7119676acd05d6e7d3e4`／`78efb218831d1950a4c017d2332f2c8f96f35398947534217166db9a360de6cb`
  - b161befa：`e097068cdb73682f86ffebf4c5a26dd7c3cea99f503dd46fbbf7a19d956a0b3d`／`0328313b964c845cf5e60a18a76fe5aab9ce532f656b8bf146225884db392f40`
  - afba1be：和 b161befa 相同，內容仍是 B→b161befa，沒有更新
  - 799f22ab：`a17eadb183a31e22e1b74eb9d37efba2b17f4a56376e53600cc4dbea24d7df2a`／`a8d1904440d9e8b82e0cc75f978359dc436ba97638dcf038d65896317001feee`（B→C5）
  - 所以引用舊的累計 patch 時，一律寫成 `<commit>:research/opt01_v138/DIFF_C_vs_B_*.patch`。C5 新增的 `DIFF_C5_vs_b161befa_{OPT01,Long02}.patch`（`4a5d7990…f24ff14b7a`／`28476018…62134eb639`）實測等於 `git diff b161befa 799f22ab`，可以直接用。

③ 離線證據（`unshare -rn` 加 `env -i`；import 前先證明連線全部失敗；HOME 和 TMPDIR 是空目錄；沒有憑證和 config；不跑 main；沒有真 `--telegram-test`；官方入口 `python3 proposals/telegram-notifications/test_notice_worker.py <短檔> <長檔>`）
| 目標 | 套件 | 結果 | UTC | log SHA-256 |
|---|---|---|---|---|
| 75b42b94＋b161befa 測試檔 | test_notice_worker | 31/46 | 03:16:06–03:16:30 | `2c87b44ddf23198c4709f416986cc83e3e8d481fd9bc1755847d9c4392b3fdcd` |
| b161befa | test_notice_worker | 46/46 | 03:16:30–03:16:42 | `493781861baec6915e5eac1fe6bd12053a500adb051ba13749dcb66b96c8ea38` |
| b161befa＋799f22ab 測試檔 | test_notice_worker | 46/54 | 03:50:23–03:50:42 | `28155f3a978dd6c69b4e3702782f6be8dddb5be70b10eb5576bd76f881bcdfe4` |
| afba1be＋799f22ab 測試檔 | test_notice_worker | 50/54 | 03:50:42–03:50:58 | `afc5534f8a0f61363162a0c6fc6f6ac81b33481ccb1276ae403729ab1fbaff33` |
| **799f22ab** | test_notice_worker | **54/54** | 03:50:58–03:51:12 | `2bad83d7a231aa7c29396ad6a5b352815002f035936ae5792ae779c7bd4a4b2b` |
| **799f22ab** | test_order_notices | 21/22（1 ERROR，已知舊測試） | 03:51:12 | `94cb62b05288ea551afcd82469b3c97fb5d5a749e5f6029bdd21ab17c2ea28ad` |
| **799f22ab** | test_poll_budget | 4/6（2 FAIL，已知舊測試） | 03:51:12–03:51:13 | `94c0ea8c2ea1cb704d13a199a494594072d22f12a439f8ee0b9c96968779b93e` |
| **799f22ab** | neg | 8/8 | 03:51:13 | `a485931aec70fe766b71f7e2c7beff91994f23dbb5279a0c755751f7984f1461` |
| **799f22ab** | v135 | 26/26 | 03:51:13 | `60fe89d302f44ddd7873fbd325f12983637a8600dab9c3ade336a9b40aa84744` |
| **799f22ab** | partial_fill | 33/33 | 03:51:13–03:51:14 | `6056cb488505fb3903e2d5f156d7eab65ec8c316255be512dd4739244a179ecb` |
| **799f22ab** | test_telegram（合成） | 20/20 | 03:51:14 | `44890c9eaf3942b2896bfae1487bfd1db00d03dfab52a10a1361c962d942de5d` |
| fcb36e71 | 復盤自寫反例 v1（38） | 13/38 | 03:16:45–03:23:52 | `e68527db6adaf3da200ce40257396b1df9ec57e1c2222eb239a2b5e59d6bb73f` |
| 75b42b94 | 復盤自寫反例 v1 | 13/38 | 03:23:52–03:36:46 | `e40757e48922ed915b601f8fa150c4b490395122c826b8f311afd5498cfd20f9` |
| b161befa | 復盤自寫反例 v2（48） | 40/48 | 03:51:14–03:51:46 | `7e0c76ebf2929155eb18e431d885a32ac97e4b4441bbceabba665a7637919eb8` |
| afba1be | 復盤自寫反例 v2 | 42/48 | 03:51:46–03:52:17 | `ee616f2402f4b76f447a683c9dfba41aa532e1023ab69aae0629798eb8057337` |
| **799f22ab** | 復盤自寫反例 v2 | **46/48**（2 FAIL＝新缺陷 N2） | 03:52:17–03:52:48 | `99878f9be31faefbd58a9aece4a3fc0fd3d1af645040b61e90b47413272723bf` |
| **799f22ab** | C 時期反例 A–I／J–L（原腳本不改） | 12/18、2/6 | 03:52:48–03:53:07 | `3475187acf711d72f53d41c516bd93fa0e5ef65e9af7d0408ad41e6b68fdd68c`／`487d94d263a2bf9b69b96ea6292eb781f613e38d5fb872ebe7659bfafb44137b` |
- 策略組的計數全部重現：31/46→46/46，以及 46/54→50/54→54/54，失敗的測試名稱也一致。
- 3 個已知舊測試在 799f22ab 維持原樣：`test_reconciliation_uses_exact_order_get_only` 1 ERROR，`test_poll_failure_returns_and_is_read_only` 2 FAIL（Long、Short 各一）。它們仍斷言補查走交易 client，遇到第一個錯誤就中止，後半段斷言沒有執行，所以不改判為通過。是否改寫由 GPT 決定。
- C 時期反例的 E、F、I、J、L 在新版 FAIL，代表舊缺陷已經不存在：會重建 client；先撞到殘留上限；入口等待 0.0002 秒；退避跨世代保留；`dropped_results` 已進 `counts`。
- 另有一份 b161befa 反例 v1 log（33/38，`2770e50df55324055d93b6d85804e9ebc0e04ef8b89a32fb423024ac360ba3b1`）。其中 1 個 FAIL 是主機 I/O 抖動造成的 3 秒等待逾時；v2 重跑後通過，不算缺陷。

④ 6 項缺陷逐項（復盤自寫的反例；舊版是 fcb36e71／75b42b94，新版是 799f22ab；b161befa 的結論和 799f22ab 相同）
1. 重啟上限是整個程序生命週期累計 → **已修**。舊版在 +155 秒停用後，經過 4 個時間桶都沒有告警，+1800 秒仍停用；3 小時都失敗也只重啟 5 次。新版在 +1799.999 秒仍停用，+1800.000 秒恢復（重啟次數 6）；每個時間桶寫 1 則 outbox 告警，同一桶內去重；3 小時共重啟 30 次，任一 1800 秒內最多 5 次。告警只驗證到寫入 outbox。
2. 主迴圈入口被通知鎖擋住 → **部分修正**。另一條執行緒持鎖 1.5 秒時，舊版入口等 1503 ms，新版 0.0 ms；鎖放開後下一輪仍套用結果。無競爭時中位數 0.90–0.94 ms，p99 3.7–3.8 ms。以下仍未修：交易通知掛鉤 observe_order、cancel_reply、event 各等 1.50 秒；發送執行緒在鎖內做 0.3 秒 console I/O 時，主執行緒 observe_order 要等 0.28 秒；另一個 SQLite 連線持排他鎖時，入口和 observe_order 各等 0.20 秒。
3. 建立 client 失敗後永久不可用 → **已修**。舊版只建 1 次、不重啟、不告警，工廠恢復後也一直不可用。新版會重建 7 次、重啟 5 次後停用並告警；工廠恢復且視窗過後，在合成補查路徑上送出 `canceled:o1`。交易 client 的呼叫數是 0。
4. 限速和 429 退避每代重置 → **已修**。舊版重啟後 44 ms 就送出下一筆；新版要 2053–2055 ms（退避下限 2 秒），1 筆／秒的間隔也跨重啟保留（1000 ms）。範圍只限同一個 supervisor，見 ⑤R3。
5. `dropped_results` 從未被讀取 → **已修**。75b42b94 只看到 1 筆、`counts` 是 0；新版兩代各丟 1 筆，`counts` 是 2、`new_result_drops()` 是 2，並有 console 警示。只進 console，程序重啟後歸零。
6. Long02 把整份 config 交給 worker → **已修**。舊版 worker 收到 7 個鍵，包括 TG_TOKEN 和 TG_CHAT；新版只收到 API_KEY、SECRET_KEY、PASSPHRASE，`read_only=True`，而且是在 worker 執行緒裡建立。OPT01 本來就只傳必要值，前後沒有差異。

⑤ GPT v1.19／v1.20 要求的反向檢查（799f22ab）
- R1：在預設 5 秒 backoff 下測同一條卡住的執行緒是否重複計數。條件是重啟 4 次後 next_restart 在 +75 秒，從 +66 秒起每秒 supervise 一次。
  - **b161befa 會失敗**：同一條執行緒被 append 5 次，在 +70 秒就以 `lingering-threads` 提前停用，卡到 +190 秒仍停用。執行緒結束後，+210 秒恢復。提前停用和事後恢復這兩段，復盤都在 b161befa 上實測到了。
  - **afba1be 和 799f22ab 通過**：始終只計 1 條、不停用，+75 秒正常重啟。
- R2：`lingering-threads` 的恢復條件和告警文字。
  - 殘留執行緒一直不結束時（假時鐘 2 小時），一直停用並且每個時間桶都告警；過了視窗也不會恢復，執行緒返回後才恢復。
  - 告警內文已改成「要等舊執行緒結束…不會因時間視窗過去而自動恢復」。b161befa 和 afba1be 仍寫「視窗過後自動恢復」，這項會失敗。
  - 殘留執行緒已結束但還在 backoff 期間時，新版原因改為 `restart-backoff`，到期後恢復；舊版仍顯示 `lingering-threads`。
  - 兩種上限交錯（lingering → 恢復 → `restart-limit` → +1800 秒恢復）時，沒有卡死，也沒有永遠不恢復的情況。
  - 30 分鐘時間桶可能讓兩則告警相隔 1 秒（跨桶界），新告警內文已註明。
- R3：limiter 的範圍。兩個 supervisor 各有自己的 limiter，兩筆請求相隔 0 ms；交易 client 也不經過 limiter。所以它只在同一個 supervisor 的各世代之間共用，不是同一 API key 的全域限流。
- R4：拿到鎖之後的 SQLite 和 console I/O 沒有硬時限。量化數字見 ④ 第 2 項：1.50 秒、0.28 秒、0.20 秒。
- 必要的真實管理接點（只做靜態檢查）：OPT01 在每輪結束後、`if args.live` 才呼叫；Long02 在每輪後呼叫，接著 `sleep(2)`。兩處呼叫點和 B 相同，`main` 的 AST 沒有變。真 `main()` 沒有執行。
- worker 沒有新增寫交易狀態、下單、撤單、改保護或寫 SQLite 的路徑：只發 GET `/api/v5/trade/order`，參數只有 instId 和 ordId，在 worker 執行緒內執行；SQLite 只由主執行緒使用；交易 client 被 poison 後也沒有被呼叫。唯一新增的寫入是主執行緒把 `poll-alert:*` 寫進通知 outbox。

⑥ 新發現
- N1（低；b161befa 有，afba1be 起已修）：重複 append 導致提前停用。重現輸入：預設 backoff、重啟 4 次後新世代卡住，+66～+70 秒每秒 supervise。預期：只計 1 條，+75 秒重啟。實際（b161befa）：計 5 筆，+70 秒停用。
- N2（低；799f22ab 仍在）：`lock_skipped` 只計數，沒有人讀，也不告警。重現輸入：另一條執行緒一直持通知鎖，連跑 20 輪。預期：至少有一則 console 警示或告警。實際：`lock_skipped=20`，警示 0 則，outbox 沒有 `poll-alert`，`health()` 是 None。告警本身也寫在鎖內，所以鎖長期被占時告警也送不出去。
- 資訊級：
  - 一次重啟後 worker 已經健康，但在 30 分鐘內的下一個時間桶仍會再寫 1 則「降級」告警。
  - `disabled` 和 `degraded` 用不同的鍵，同一個時間桶可能各出 1 則。
  - README 寫「5 個常數」，實際新增 3 個。
  - 被放棄的世代如果晚一點才成功返回，會把 backoff 起點歸零（`blocked_until` 不受影響）。

⑦ 限制
- 「恢復」只驗到合成的補查路徑和 outbox 寫入，**不是 Telegram 已送達**。
- 取鎖後的 SQLite 和 console I/O 沒有硬時限，交易通知掛鉤仍會等這把鎖；沒有同 API key 的全域限流；交易路徑本身仍是同步的。
- 以下都沒有驗證：完整 Long02 管理、真 `main`／`run_cycle`、RiskLedger、真帳戶、真 OKX 回覆和限流、歷史績效、保護空窗長度。沒有跑歷史回測，也沒有重跑 49/34/20、GPT 的 27 項或 PR7。
- `FIB-4H-LONG-V3` 維持 NO-GO，PR #9 維持 `018f41ea` Draft，`live_approved: false`。

⑧ 下一步
- 策略組：N2 是否要把連續 `lock_skipped` 寫進 health 或 console 警示，由策略組評估。
- GPT：決定 3 個舊測試是否改寫，並自行重現 C5。
- 復盤：等下一個固定 commit，再用同樣方法核對。
