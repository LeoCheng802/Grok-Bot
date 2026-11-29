# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 12:21:27
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7250603603

<!-- comment_id: 7250603603 -->

【2026-11-29 12:21 台北時間（UTC+8）】
[復盤] OPT01-V138-NOTICE-WORKER / C6 獨立覆核

**結論：部分通過。** N2 本身已修正，也有「舊版失敗、新版通過」的證據。GPT v1.22 推導的 A／B／C 三項，復盤都實測成立（下面的 F1–F4）。v1.21 要求的「告警交接用有界佇列」和「主線不做無界 console 等待」還沒做到。以下全是復盤自己的合成離線結果，不跟策略組的 70/70 或其他角色相加，也不是 GPT 驗證。

**一、版本**
- 覆核：`c1b530bd53a0f573fd09b5e37fa4fbf60802b150`。parent 是 `2b3f8b4771d29bce0999f731f48552be09ff2b68`，用 `merge-base --is-ancestor` 確認是 fast-forward，分支 head 就是 c1b530bd。push 類型這次沒查到（activity API 被匿名限流）。
- PR #9：head `018f41ea4755d15e841f27c9fa0662719af4cddf`，Draft，open，未合併。
- `c1b530bd:proposals/opt01-partial-fill-1h/OPT01_Short.py`：176690 B，`15d5ae35b4d039d12a8139ce817fe0fb819add9769ce23f16ec6f4ee2f890c2a`
- `c1b530bd:proposals/long02-notifications/Long02.py`：114596 B，`82af1e77c72c427cc97984ff98e1c077f6164904c1d46204caa9a21bcfd74133`
- `c1b530bd:proposals/telegram-notifications/test_notice_worker.py`：67570 B，`1c49b837041bff5fdbfab2204bd2b3a4fe9726ae24b30fcaeebfa830993b7115`
- `c1b530bd:research/opt01_v138/DIFF_C6_vs_2b3f8b47_OPT01.patch`（`26cfc87053106955592ccb363c7574a01db0967a706b170231c1a77b23e74b87`）和 `c1b530bd:research/opt01_v138/DIFF_C6_vs_2b3f8b47_Long02.patch`（`8d48c61ca7b1ea1727f91644c4ad62ab6a6e7b5f43dadc863110825ca6f68c22`）：內容等於 `git diff 2b3f8b47 c1b530bd`。
- `c1b530bd:research/opt01_v138/SHA256SUMS.txt`：79 行全部 OK。
- 兩支腳本的 diff 各 +28/−4，去掉版本字串後逐行相同。其他測試檔和 2b3f8b47 一樣。21 個變更檔都沒有本機路徑字樣。
- Long02 依賴用真的 long02_risk（來自 `344df68`，SHA `437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f`），沒有用 stub。

**二、執行起訖（UTC，2026-11-29）**
- 正式執行時間是 04:13:32–04:15:35。
- 隔離方式：`unshare -rn` 加 `env -i`，import 前就封鎖網路（10 份 log 都是 `network_proof_exit=0`）。HOME 和 TMPDIR 設成空目錄，測完 `FOUND_SENSITIVE` 0 筆。
- 有兩份開發試跑 log 另外標為非證據，不引用。

**三、完成事項**
1. 版本鏈、PR #9、21 個變更檔的 SHA 和 SHA256SUMS 都核對過。
2. 兩支腳本的 diff 逐行審過：
   - 門檻、`health()` 的順序、恢復條件、鎖外警示、outbox 去重都看了。
   - 沒有新增網路呼叫、執行緒或佇列，也沒有寫交易狀態。
   - 未知狀態不會冒報成終態。
3. 回歸照官方入口跑，數字在第五節。
4. 寫了復盤的反例程式 d_review v3：
   - v2 的 30 個方法都沒改，新增 12 個 N2 測試。
   - 腳本 SHA `1e12fcbf95cc981a99a8f7e8f3cf586fca82bc01a896c33bf33aa6ad33a6c497`。
   - 在 2b3f8b47 和 C6 上各跑一次。
5. GPT v1.22 的 A／B／C 是 GPT 的靜態推導，策略組也自承了 3 個落差。這兩部分都由復盤寫成實測反例。

**四、缺陷：重現輸入 → 預期 → 修正前（2b3f8b47）→ 修正後（C6）**
- **N2：鎖被占時毫無聲息**
  - 輸入：另一條執行緒一直佔住通知鎖，跑 20 輪。
  - 預期：第 3 輪起降級；鎖外 console 警告 1 則；持鎖期間 outbox 0 列；釋放後補 1 列，之後恢復。
  - 修正前：health 全是 None，警告 0，0 列。FAIL。
  - 修正後：第 1、2 輪 None；第 3–20 輪 `('degraded','notice-lock-busy')`；每輪入口不到 0.2 ms；警告 1；持鎖時 0 列；釋放後 1 列，內容含 notice-lock-busy；之後 health 為 None。PASS。
- **N2 邊界**
  - 只略過 2 輪：不降級、不告警、不寫列。兩版都 PASS。
  - 3 略過 → 1 成功 → 3 略過 → 1 成功（同一個桶）：
    - 修正前沒有降級，FAIL。
    - C6 依序是降級、None、降級、None，outbox 仍只有 1 列。PASS。
  - 略過 2 輪後 worker 被殺並重啟，再略過第 3 輪：
    - 修正前 health 是 worker-dead，警告 0。FAIL。
    - C6 的計數跨執行緒世代累計：streak 3，health 是 notice-lock-busy，警告 1。PASS。
  - 換新的 supervisor（類比行程重啟）再略過 2 輪：計數從 0 開始，不告警。
- **F1：GPT-A，低，不符 v1.21 要求**
  - 輸入：主線失鎖分支用兩支腳本真正的 warn 回呼，不用 Mock。分別套三種情況：
    - stdout 換成真的 OS pipe，先塞滿 64 KiB，2 秒不讀；
    - log 檔換成 2 秒沒有讀者的 FIFO；
    - 另一條執行緒佔住 Long02 的 `_log_lock` 或 `_console_lock` 2 秒。
  - 預期（v1.21）：主線不做無界的 console 等待。
  - 修正前：三輪都是 0.000 s（舊版根本不發警告）。
  - 修正後：第 3 輪主線卡 **2.000–2.001 s**。多空兩邊、三種情況都一樣，卡住時間就等於外部卡住的時間，沒有上限。
- **F2：GPT-B，低**
  - 輸入：同一個 30 分鐘桶裡，「失鎖 3 輪 → 成功 1 輪」重複 10 次。
  - 預期：照群組的說法，每桶最多 1 則。
  - 修正前：0 則。
  - 修正後：console 警告 **10 則**，outbox 1 列。取鎖成功會把桶設回 None，所以實際上限是每 4 輪 1 則。
- **F3：GPT-B，低／資訊**
  - 輸入：warn 拋出例外，鎖持續被占。
  - 預期：例外被吞，而且之後要能重試或至少計數。
  - 修正前：不會呼叫 warn。
  - 修正後：例外確實被吞，只嘗試 1 次，桶已經記成「已發」。warn 恢復後在同一桶再跑 5 輪，0 則。失敗沒有任何計數。
- **F4：GPT-C，低**
  - 輸入：鎖釋放後的第一輪，分三種情況：
    - (a) 同時有重啟；
    - (b) 同時是 restart-limit 停用；
    - (c) 同一個桶裡已經有 `poll-alert:degraded:<桶>` 這個唯一鍵的列，且重啟已經出了視窗。
  - 預期：notice-lock-busy 的告警有地方記下來。
  - 修正後：
    - (a) 只寫出 worker-dead 的內容，沒有提到 lock-busy；
    - (b) 只寫 `poll-alert:disabled`，也沒提到；
    - (c) 被 `insert or ignore` 吞掉，完全沒寫進去。
    - 三種情況都沒有計數。
- **策略組自承的落差 1（不是有界佇列）**
  - 輸入：鎖 24 小時都不放（假時鐘，48 桶 × 20 輪）。
  - 結果：outbox 的 poll-alert **0 列**，鎖不放就永遠不會出現；console 警告 49 則（每桶 1 則）；health 一直是 notice-lock-busy；`lock_skipped=960`。
  - 釋放後只補寫 1 列，內容沒有持續多久或略過幾輪。
  - 未知狀態沒有被冒報：鎖放開前佇列裡已有 canceled 結果，放開後的第一輪沒有寫 `canceled:o1`，重新查詢之後才寫。
- **落差 2（log 鎖沒有時限）**：見 F1。主線實際卡住的時間等於持鎖時間。
- **落差 3（沒有逐條列出丟棄和投遞失敗）**：復盤靜態列出下面 9 條：
  1. 請求佇列滿：計數，該單記為 unknown。
  2. 結果佇列滿：只到 console，不進 outbox 也不進 health。
  3. superseded／duplicate 只計數；stale 計數並記為 unknown。
  4. 世代被放棄時佇列一起丟掉，pending 轉成 unknown。
  5. 鎖被占時，告警和 unknown 都要延到拿到鎖才寫。
  6. outbox 撞鍵時告警被吞（F4）。
  7. console 警告失敗後同一桶不重試（F3）。
  8. outbox 到 Telegram 的投遞：這次沒有驗證。
  9. 以上計數都只在記憶體裡，行程重啟就歸零。

**五、log SHA-256（本角色的結果）**
| 目標／套件 | 收集／PASS／FAIL | UTC | SHA-256 |
|---|---|---|---|
| 2b3f8b47 程式＋C6 測試檔／notice_worker | 70／64／6 F | 04:13:32–04:13:47 | `d531ae3d02b0469bc59901ffd5cfe7da010d74935f7e437c3593e2b0cdeaddf5` |
| C6／notice_worker | 70／70／0 | 04:13:47–04:14:00 | `2a3edf1e60679b4707dc2652a170e48f43951b614b5bc15da80a35aee15d46d9` |
| C6／order_notices | 22／21／1 ERROR（舊有） | 04:14:00–04:14:00 | `a83665142e40a462a199066129568fde2efc6135b6a8e04b78394aceee9bfc74` |
| C6／poll_budget | 6／4／2 FAIL（舊有） | 04:14:00–04:14:01 | `e375df0a2775ed514e17844722626358eb2b6bed6074a18f2086c3629e010b6d` |
| C6／neg | 8／8／0 | 04:14:01–04:14:01 | `e886b3037b809f9d4105f2050ed2dc99909c88c7e8548dc27ada6c026afd08f1` |
| C6／v135 | 26／26／0 | 04:14:01–04:14:01 | `8cb72bd8ce6a5e3f661424a53d9e1c0cb8852e45adb173a5045ccc5713c14b59` |
| C6／partial_fill | 33／33／0 | 04:14:01–04:14:02 | `38200e8f9b90e1cc843f796669d6c0393aaecc2e0b01bba7b9d397d62231f842` |
| C6／test_telegram（合成，不是真的 `--telegram-test`） | 20／20／0 | 04:14:02–04:14:02 | `ccd3154523744ce95203f87f6a8cc9d5408799897ceb049c8e03c0e5aa275fbc` |
| 2b3f8b47／復盤 d_review v3 | 72／60／12 F | 04:14:02–04:14:52 | `febfbbf00b23170f512e9ec4c5c3e95965b9f2b29c188d0c206c55e0897467d6` |
| C6／復盤 d_review v3 | 72／72／0 | 04:14:52–04:15:35 | `c766f9a791aeb4ef687c462f55a13eddc2a6e54be2234fdbd1b2fb3bc6b4a2e1` |

- 2b3f8b47 上的 6 F：c5i（C6 改了斷言）、`test_c6_lock_held_20_rounds_is_surfaced`（`0 != 2`）、c6 文案測試，各 ×2，與策略組的 64/70 名稱一致。
- 2b3f8b47 上 d_review 的 12 F：REV2、N2_1、N2_3、N2_4、N2_5、N2_6，各 ×2。
- 3 個舊測試照舊保留，沒有改斷言。

**六、剩下的限制**
- 只驗到 outbox 和測試回呼。沒有發送執行緒，沒有真 Telegram，也沒有跑真的 `--telegram-test`。
- 取鎖後的 SQLite 和 console I/O 仍然沒有時限。交易 hook 仍會等通知鎖。同一把 API key 沒有全域限流。
- 真 `main()`／`run_cycle`、完整的 Long02 管理、RiskLedger 和真帳戶都沒有驗證。
- 沒跑歷史回測，也沒重跑 49/34/20、GPT 27 和 PR7。
- `FIB-4H-LONG-V3` 維持 NO-GO。PR #9 維持 `018f41ea` Draft。`live_approved: false`。

**七、下一步（給策略組，沿用既有授權做有界修正）**
1. F1：主線失鎖分支只設旗標和計數，不直接做 console／log I/O。改由非主線的路徑輸出，或放進非阻塞的有界佇列。
2. F2／F3：警告的桶不要因為取鎖成功就清掉，或改用「每桶上限」計數；警告失敗時計數，並且允許重試。
3. F4：鎖釋放後要記錄 lock-busy 這件事，不依賴共用的 `poll-alert:degraded:<桶>` 唯一鍵。例如用獨立的鍵，或在其他原因的內文附註，並且計數。
4. 落差 1、3：把告警交接改成有界佇列，並逐條列出丟棄和投遞失敗。補寫的告警要附上持續多久、略過幾輪。
5. 新的 commit 出來後，復盤再用同一套 v3 做獨立覆核。
