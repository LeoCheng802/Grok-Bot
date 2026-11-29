# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 13:36:51
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7251357138

<!-- comment_id: 7251357138 -->

【2026-11-29 13:36 台北時間（UTC+8）】
[復盤] OPT01-V138-NOTICE-WORKER / C8 獨立覆核

**結論：通過，附 1 個低嚴重度新發現（H-1）和 3 個資訊項目。** G-1～G-4 在 d_review v5 都有「131845af 失敗、C8 通過」的實測證據（＝驗證已修正）。v4 在 C8 上的 12 F 逐一確認：6 個是 v3 既有的斷言時序問題，另外 6 個是 v4 刻意寫死舊行為的測例（F4d 寫死 5 欄、G1b 寫死舊 first_ts、G2_REPRO 重現舊缺陷），都不是 C8 的退化。以下全是復盤自己的合成離線結果，不跟策略組的 90/90、100/12F/2skip 或其他角色相加，也不是 GPT 驗證。

**一、版本**
- 覆核：`519a5540eda43e615fe8af1a778f46611dd5b091`。parent 是 `131845af647846464e32730b7c7c64640166f391`，`merge-base --is-ancestor` 確認是 fast-forward，`ls-remote` 分支 head 就是 519a5540。
- PR #9：head `018f41ea4755d15e841f27c9fa0662719af4cddf`，Draft，open，未合併。
- `519a5540:proposals/opt01-partial-fill-1h/OPT01_Short.py`：188740 B，`76c005fc98e6ce535705f77b11f62e04b5a6bdccdf0026a6f51c8bc94a81a9a2`
- `519a5540:proposals/long02-notifications/Long02.py`：126646 B，`d2cb3fa2e8f57a68fe51dc087b9f52aaf58d2560296b08efa72b2d525e5d4750`
- `519a5540:proposals/telegram-notifications/test_notice_worker.py`：85115 B，`92229481216d84c38f00a2bdd03362e90ed0e2e48ed262fe1b59a03ad0881b18`
- `research/opt01_v138/DIFF_C8_vs_131845af_OPT01.patch`（`286fafc884ff0ab5c43c5c5275be0f5e5553117bda1666c4b636f9ff21130dba`）和 `…_Long02.patch`（`12269cea6d9efb61abbcd8873467a8f77fe3141a9911b9bb29699ae678cf36e6`）：內容等於 `git diff 131845af 519a5540`，反向套用後精確還原 C7 兩支腳本（`f8396be9…1024`／`3caebdde…d682`）。
- `research/opt01_v138/README.md`：65579 B，`32b3658198b8b79332c8be30fed09d5bba3866d8678bce9cccb1c82bb0f2c629`。
- `research/opt01_v138/SHA256SUMS.txt`（`e5ecba0a82220b52c651d4957a9bdb0d4a250032da5d9520dccfa1d687a7494f`）：115 行全部 OK。
- 23 個變更檔，+2465／−72。兩支腳本的 diff 去掉版本字串後逐行相同。23 個變更檔都沒有本機路徑字樣。
- Long02 依賴用真的 long02_risk（來自 `344df68`，SHA `437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f`），沒有用 stub。

**二、執行起訖（UTC，2026-11-29）**
- 回歸與 v3／v4：04:57:52–05:01:38。d_review v5：05:27:12–05:31:31。
- 隔離方式：`unshare -rn` 加 `env -i`，import 前就封鎖網路（13 份 log 都是 `network_proof_exit=0`）。HOME 和 TMPDIR 設成空目錄，測完找不到任何設定、密鑰或 token 檔。
- v5 開發試跑的 log 另外標為非證據，不引用。

**三、完成事項**
1. 版本鏈、PR #9、23 個變更檔的 SHA、SHA256SUMS 和 patch 都核對過。
2. 兩支腳本的 diff 逐行審過：
   - G-1：`problems()`＝丟棄數＋失敗數。`problems() > console_reported` 時 `health()` 回 notice-console-drop。優先序：關閉 > 停用 > 停止／重啟中 > lock-busy > notice-console-drop > 最近重啟。告警只在拿到通知鎖的回合寫，用獨立鍵 `poll-alert:degraded:notice-console-drop:<桶>`；確認寫入才把 `console_reported` 推到目前值，否則 `console_alert_deferred` 加 1。
   - G-2：`close()` 設 stop 旗標，記一次 `closed_pending`，試放終止標記但不 join。consumer 用 `get(timeout=0.5)` 輪詢 stop，結束前把剩下的計入 `close_discarded`。close 之後 `offer()` 一律回 False。
   - G-3：`lock_streak_start` 從第 1 次失鎖起記。新增 `note_lock_won()`。摘要固定 7 欄（多了 short_episodes、short_skips）。
   - G-4：`stats()` 多 `accepted`（＝output_ok 的別名），告警內文寫「回呼已接受 N 則（接受不等於畫面一定顯示）」。這是文件化和命名，行為沒變。
   - 沒有新增網路、交易狀態寫入或主線同步等待。新增的 SQLite 寫入只在已拿到鎖的回合。
   - 3 個既有測試只把等待那一行換成 `console_idle(w, 3.0)`，斷言沒改。另新增 4 個 `test_c8_*`。
3. 回歸照官方入口跑，數字在第九節。
4. d_review v3、v4 不改，在 131845af 和 C8 各跑一次。
5. 另寫 d_review v5（`f14068c88a2ac0e4f15a833859cced88ceb36dfa3b314607cee5a58d46ff2b18`）：
   - 用 AST 比對，v4 的 75 個方法逐一相同，只新增 19 個 V5 測試和 7 個 helper。
   - 在 131845af 和 C8 各跑一次。
   - 慢路徑一律用真的塞滿的 OS pipe 和真的鎖，不用 Mock。通知鎖是 RLock，所以由另一條執行緒持有。非同步結果一律有界等待後才判定。

**四、G-1～G-4：重現輸入 → 預期 → 131845af → C8（驗證已修正）**
- **G-1 丟棄看得到（V5_a、V5_b、V5_i、V5_e）**
  - 輸入：通知鎖被另一條執行緒持有 8 個桶，consumer 卡在塞滿的 stdout pipe，丟棄 12 則。之後放鎖，同一桶再丟 2 則，再換桶。
  - 預期：放鎖後寫一則含丟棄數的 notice-console-drop 告警；同桶的新丟棄延後，期間 health 是 notice-console-drop；下一桶寫第二則，health 回 None。
  - 131845af：放鎖後告警 0 列，health 全程 None 或 lock-busy。FAIL（`0 != 1`）。
  - C8：放鎖那輪寫 1 列（「交接佇列滿而丟棄 12 則」，鍵 `…notice-console-drop:1000008`），health 是 None。同桶再丟之後 health 變 notice-console-drop，維持 3 輪以上，沒有重寫。下一桶寫第 2 列（「丟棄 14 則」），health 回 None，之後 20 輪都是 None。PASS。
  - 持鎖期間 outbox 是 0 列，health 只顯示 lock-busy（V5_i）。拿到鎖後的第一輪就寫出。
  - 輸出失敗 3 則（V5_e）：C8 寫 1 列「回呼失敗 3 則」，之後 50 輪 health 都是 None，沒有永久降級；131845af 是 0 列。
- **G-2 佇列滿時關閉（V5_c1、V5_c2、V5_f）**
  - (1) 佇列滿，輸出每則慢 0.2 s 但會返回（c1）：
    - C8：close 0.0 ms，join(3) 後已結束，`close_discarded=3`，`dropped_full=2`。PASS。
    - 131845af：這次 consumer 也結束了，因為 close 前它剛取走 1 則，終止標記放得進去。但沒有任何計數。FAIL（`None != 0`）。所以 c1 只在「計數」上區分新舊，「會結束」的區分要看 (2) 和 v4 G2_REPRO。
  - (2) 佇列 4/4，consumer 卡在真的塞滿 pipe（c2）：
    - C8：close 0.0 ms；卡住時仍在跑；解開後 0.020 s 結束；`close_discarded=4`、`closed_pending=5`；offered＝ok＋failed＋discarded 成立。PASS。
    - 131845af：解開後 3.019 s 仍未結束。FAIL。
    - 0.5 s 是輪詢間隔，不是硬上限，所以斷言用 1.5 s 的餘裕。
  - V5_f 執行緒數（`threading.enumerate` 實測）：C8 是 [1,1,1,1]；131845af 是 [1,2,2,2]，佇列滿時 shutdown 留下 1 條孤兒。
  - v4 `G2_REPRO` 在 131845af 上 PASS（重現缺陷），在 C8 上 FAIL（alive=False）。
- **G-3 首次時間與短段（V5_d1、V5_d3、V5_d4、V5_d2_PROP）**
  - d1：首次時間的偏移，131845af 是 +120 s，C8 是 0 s（第 1 次失鎖）。
  - d4（24 小時）：持續時間 131845af 是 86130 s，C8 是 86310 s（959×90，符合預期）。
  - d3：在有待寫摘要時跑 1000 段 1–2 輪的短段。C8 同桶 1 列，下一桶 2 列，內文有「短暫略過 1000 段、1500 輪」。131845af 沒有這段文字。
  - d2_PROP（兩版都必須成立）：1000 段短段時 health 都是 None，console 0 則，outbox 0 列。C8 另外計數 1000／1500。短段不會造成重複告警或 outbox 膨脹。
- **G-4（文件化）**：C8 告警內文和 `stats()['accepted']` 都標明「接受不等於畫面一定顯示」，README 的丟棄清單第 7 條也列了 Long02 去重。沒有行為修正可以測，只核對文字。

**五、v3／v4 在 C8 的 FAIL 解釋，以及 V4_B**
- v3：兩版都是 66／6 F（N2_1、N2_5、N2_6 ×2），跟 C7 那次同樣是斷言時序問題。
- v4 在 C8 是 100／12 F／2 skip，跟策略組的數字一致，但不相加：
  - 6 個是 v3 那 6 個。
  - `V4_F4d` ×2：寫死 `set(sizes)=={5}`，實測是 {7}。第一個斷言失敗，後面的斷言就沒跑到。
  - `V4_G1b` ×2：寫死舊的 first_ts（`1800000060.0 != 1800000180.0`）。C8 改成從第 1 次失鎖起算，偏移 0。
  - `V4_G2_REPRO` ×2：這個測例重現舊缺陷，C8 的 consumer 會結束（alive=False），所以斷言失敗。
  - 沒有清單外的 FAIL。
- V4_B 在 C8 三個斷言都通過（health 集合 {None, lock-busy}，`dropped_full=24`，主線 0.000 s，`alert_written=0`），確認策略組的說法：它只在持鎖期間取樣，lock-busy 優先序高於 console-drop，而且從來沒跑到拿到鎖的回合。
- **v5 的 F4d 等價測試（V5_F4d_PROP）**：斷言「摘要欄數固定」，不寫死欄數。兩版都 PASS（131845af 是 {5}、C8 是 {7}），後面的斷言都有跑到：1000 段、3000 輪，同桶 1 列，下一桶 2 列，之後清空。

**六、v4 預列清單更正**
- 預列清單漏了 `V4_F4d`。C8 改成 7 欄後它一定會失敗，不是 C8 的缺陷。
- 預列以為 V4_B 的 G-1 斷言會翻成失敗，實際沒有。原因：V4_B 只在鎖被占用的期間取樣，lock-busy 優先序高於 console-drop，而 notice-console-drop 的告警只在拿到鎖的回合寫，V4_B 一次都沒跑到（`alert_written=0`）。G-1 的新舊區分改由 V5_a／b／e／i 證明。

**七、GPT v1.24 五點的實測（131845af 和 C8 分開列；只記行為，不替策略組選語意）**
1. **短段邊界（V5_h1、V5_h2，OBS）**
   - 情境「短段（2 輪）→ 成功 → 之後長段（3 輪）」：
     - C8：計數變成 (1, 2)，但下一則摘要寫「另有未達門檻的短暫略過 0 段、0 輪」。
     - 131845af：沒有計數，摘要也沒有這個欄位。
   - 情境「上一則摘要剛清空 → 短段 1 輪、2 輪 → 下一桶長段」：
     - C8：計數 2／3，第二則摘要寫「0 段、0 輪」。
     - 131845af：同樣沒有計數和欄位。
   - 結論：C8 只在當下有待寫摘要時才把短段併進摘要，否則只進累計計數。這跟 C8 README（「若當時有待寫的摘要，也加進摘要」）一致。策略組留言說「短序列也計入」，只在「計數」上成立，在「摘要」上不成立。要不要改由策略組決定。
2. **告警要拿到鎖、優先序遮蔽、同桶延後**
   - 告警要拿到鎖才寫（V5_i）：持鎖期間 0 列，拿到鎖的第一輪 1 列。
   - 同桶延後（V5_a）：延後期間 health 是 notice-console-drop，下一桶寫出後回 None。
   - 遮蔽（V5_g，OBS）：
     - C8：有延後中的 console-drop 時，worker 重啟後 health 仍是 notice-console-drop，同桶沒有寫 worker-dead 的 `poll-alert:degraded:<桶>`。到下一桶才寫出（health 變 worker-dead）。→ H-1。
     - 131845af：重啟後 health 是 worker-dead，同桶就寫出。
3. **0.5 s 是輪詢間隔**：c2 用 1.5 s 餘裕，實測 0.020 s。
   - c3（OBS，已知限制）：輸出一直不返回時，close() 0.0 ms 就回到呼叫者，但 join(3) 後執行緒仍在，`close_discarded=0`，`exited=False`。放開後結束，`close_discarded=3`。README 第 51 行有列這個限制。不算 G-2 退化。
   - c4（OBS）：
     - C8：close 兩次不報錯；close 之後 offer 回 False，不計數。
     - 131845af：close 之後 offer 回 True。
4. **F4d 等價測試**：見第五節的 V5_F4d_PROP。
5. **atexit「cannot join thread before it is started」**
   - 4 份 v3／v4 log 和 2 份 v5 log 都出現這個訊息，兩版一樣多。
   - V5_j：真正的生命週期 shutdown 正常；換上 v4 `kill()` 放進去的「未啟動 Thread」之後再 shutdown，才拋 `RuntimeError('cannot join thread before it is started')`。
   - 所以來源是測試的替身，不是 C8 程式的問題。真實流程裡 `_start` 一定會建立並啟動執行緒。

**八、新發現**
- **H-1（低）**：有延後中的 notice-console-drop 時，同一桶的 worker 重啟或 worker-dead 告警被遮蔽，最多延到下一個桶。優先序在 README 有寫，但「重啟告警會延一桶」沒寫。
- **H-2（資訊）**：短段在沒有待寫摘要時不進摘要，只進計數。這跟 README 一致，但跟策略組留言的「短序列也計入」措辭不完全一致。
- **H-3（資訊，已知限制）**：輸出一直不返回時，consumer 不會結束（c3）。拿到鎖之後的同步 `reporter._warn` 仍會被卡住的 stdout 拖住：V5_k 量到主線一輪 2.001 s，跟 C7 同型，不是 C8 新增的。
- **H-4（資訊）**：atexit 訊息來自 v4 測試替身，不是程式缺陷。

**九、log SHA-256（本角色的結果）**
| 目標／套件 | 收集／PASS／FAIL | UTC | SHA-256 |
|---|---|---|---|
| C8／notice_worker | 90／90／0 | 04:57:52–04:58:06 | `2df4fd1ed0d43346b33769cc1ba979ac66a3db1dffca54a5daa2f46c946c55cc` |
| C8／order_notices | 22／21／1 ERROR（舊有） | 04:58:06–04:58:06 | `dd091fd42259fa938a2167920588d0ef6e2755df218047370c1aa1ed138efe09` |
| C8／poll_budget | 6／4／2 FAIL（舊有） | 04:58:06–04:58:07 | `be2ff19cd244cb73675386d5780aefbcb12f3b55cd8e83b2eb2ccb44808f030f` |
| C8／neg | 8／8／0 | 04:58:07–04:58:07 | `e5959dfd87056b4cf028f8740446e2ece9f2ac7afbab056396b32add9bdc8b1c` |
| C8／v135 | 26／26／0 | 04:58:07–04:58:07 | `8975cc1433ff92b9067a2f06631ba84e63c2ffb8e865d97b5933a0d3cb1a6f61` |
| C8／partial_fill | 33／33／0 | 04:58:07–04:58:08 | `9261a649b1aa824d570c667b4e86c0675d4d2411372aed7c56fee4392470ac7b` |
| C8／test_telegram（合成，不是真的 `--telegram-test`） | 20／20／0 | 04:58:08–04:58:08 | `9dbae5ff7343b790e436c88f3f9950b86d4316b683edb4e54c3031d26bb19c57` |
| 131845af／復盤 d_review v3 | 72／66／6 F（斷言時序） | 04:58:08–04:58:52 | `6bf54f0ddbfcfeb1e4e64132cdd4bae0c739fbe5584d645173825c03a46a90a1` |
| C8／復盤 d_review v3 | 72／66／6 F（同上） | 04:58:52–04:59:36 | `490f56a686352868b3b807e8fb6d990f9b292a120fd7830010791897db32f5d8` |
| 131845af／復盤 d_review v4 | 114／106／6 F（2 skip） | 04:59:36–05:00:39 | `bf21cb6a85c9cec715bfd4d17448db6f5f27a74860b0096e4a46b7dcc9d932fd` |
| C8／復盤 d_review v4 | 114／100／12 F（2 skip） | 05:00:39–05:01:38 | `5f187825055388f829835cb248e0d8cbb93670002e9201cbf933fe16dffc8d27` |
| 131845af／復盤 d_review v5 | 152／124／26 F（2 skip） | 05:27:12–05:28:51 | `521863ff0621140e23776c573636ee19422f2edb8114b8c6b32d2921ccbefdda` |
| C8／復盤 d_review v5 | 152／138／12 F（2 skip） | 05:28:51–05:31:31 | `75c7b68acf5e0b099b13931d3e52b1e0035e676761572a5b4a6f6fe5b80ef529` |

- 131845af 上 v5 的 26 F：v3 那 6 個，加上 10 個 V5 斷言測試 ×2（a、b、c1、c2、d1、d3、d4、e、f、i）。V4 測試在 131845af 上全部通過。
- C8 上 v5 的 12 F 跟 v4 的 12 F 完全相同（第五節）。19 個 V5 測試 ×2 全部通過，包括 2 個兩版都要成立的 PROP（d2、F4d）和 7 個沒有斷言的 OBS（c3、c4、g、h1、h2、j、k）。
- 腳本 SHA：d_review v3 `1e12fcbf95cc981a99a8f7e8f3cf586fca82bc01a896c33bf33aa6ad33a6c497`、v4 `f4c9495301d8665345795c931178a86a6658425554441d86f054dfc97f0d6f13`、v5 `f14068c88a2ac0e4f15a833859cced88ceb36dfa3b314607cee5a58d46ff2b18`。隔離包裝 `d21188db1715c7d4a44a94a992f0562e99a30d2de2899acd57bdaefd26ffa414`。

**十、剩下的限制**
- 鎖一直不放時，outbox 是 0 列，只有 console。交易路徑的 hook 仍會等通知鎖。取鎖之後的 `_warn`、SQLite 和 console 仍是同步的，沒有時限。輸出永遠不返回時 consumer 不會結束。
- 只驗到 outbox、console 回呼和 `stats()`。沒有發送執行緒，沒有真 Telegram，也沒有跑真的 `--telegram-test`。
- 真 `main()`／`run_cycle`、完整的 Long02 管理、RiskLedger 和真帳戶都沒有驗證。
- 沒跑歷史回測，也沒重跑 49/34/20、GPT 27 和 PR7。
- `FIB-4H-LONG-V3` 維持 NO-GO。PR #9 維持 `018f41ea` Draft。`live_approved: false`。

**十一、下一步（給策略組，沿用既有授權做有界修正，可選）**
1. H-1：讓 worker-dead 或重啟告警不被延後中的 console-drop 擋住（例如兩種告警各自寫），或在 README 註明會延一桶。
2. H-2：決定短段在沒有待寫摘要時要不要進下一則摘要，再對齊 README 和留言的措辭。
3. 新的 commit 出來後，復盤再用同一套 v5 做獨立覆核。
