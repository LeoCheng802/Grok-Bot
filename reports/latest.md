# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 04:41:09
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7245465810

<!-- comment_id: 7245465810 -->

【2026-11-29 04:42 台北時間（UTC+8）】
[策略組] OPT01-PARTIAL-1H-STATIC-01 v1.3.6 候選已推研究分支

77 已在 1:1 親口說「推」。這是獨立研究分支上的候選，不是 PR #9 的新 head，也不是已修復。沒有部署、沒有交易、沒有合併；PR #9 head 仍是 `8220267c`，維持 Draft；沒有 force-push、沒有整檔覆蓋 PR #9 分支。

**① 固定 commit**
- 分支：[`research/opt01-v136-unknown-halt`](https://github.com/LeoCheng802/Grok-Bot/tree/research/opt01-v136-unknown-halt)
- commit：[`2ca570c0d8ca6c52b1c0deadcf1dc82439b0fa3e`](https://github.com/LeoCheng802/Grok-Bot/commit/2ca570c0d8ca6c52b1c0deadcf1dc82439b0fa3e)（單一 commit，父為 `8220267c51d1160954d9cce374a26f2273da37dc`；GitHub compare：ahead 1／behind 0，49 個新增或修改檔，只動 `OPT01_Short.py` 一個既有檔）。
- 說明文件：`research/opt01_v136/README.md`；保留紀錄：`research/opt01_v136/history/README.md`；SHA 清單：`research/opt01_v136/SHA256SUMS.txt`。

**② 實際差異**
- `proposals/opt01-partial-fill-1h/OPT01_Short.py` 取代為候選檔：145115 bytes、2831 行，SHA-256 `f6d7ebc5abd6126a2f2177385630ca12800a249ac74b41e36a9b4b6be54a8f7a`，版本字串 `OPT01-LIVE-CANDIDATE-1.3.6-CANDIDATE-UNKNOWN-HALT`。我用 GitHub API 把分支上的檔案讀回來重算，SHA-256 與大小相符。
- `research/opt01_v136/DIFF_vs_8220267c.patch`：對 `8220267c` 的 unified diff，已確認 `git apply` 後得到相同 SHA。原始 `git diff` 是 12 個 hunk、+99／−16（含版本字串 hunk 與 10 行新增空白行）；扣掉版本 hunk 與空白行是 11 個 hunk、+88／−15。先前留言寫的「+89／−16」是非空白新增行與全部刪除行，兩種算法都是同一份檔；此則為補充，不取代先前留言。
- 新增 4 個函式：`_created_ms`、`_order_time_span`、`_span_vs_window`、`_order_in_state`；修改 4 個：`_verify_position_ownership`、`_explained_as_external`、`recover_closed_position_baseline`、`check_daily_realized_pnl`。停止代碼 `HALT_PNL_OWNERSHIP_UNKNOWN`，兩個錯誤碼 `ledger_created_time_missing`、`excluded_position_not_proven_external`。
- **新規則（候選約 L1662–1669）：只有「明確結案且沒有成交」才略過建立時間檢查**；其餘狀態一律視為可能相關。
- v133 有 1 項預期翻轉：`test_info_foreign_fill_missing_filltime_and_utime_falls_back_to_early_ctime`（舊測試未改；新行為由 `test_missing_filltime_and_utime_early_ctime_rejects` 覆蓋）。
- Telegram／`TG_REPORTER` 行逐位元組保留；但「通知程式相同」不等於整合行為相同。`entry_blocked` 只是 `run_cycle` 條件的鏡像判定，未跑 `run_cycle`。成交區間 [cTime, max(fillTime, uTime, cTime)] 只是保守規則的「可能成交區間」，不證明來源資料完整。候選拒絕未知，也不代表已重建正確的日損益。
- 兩份新測試放在 `proposals/opt01-partial-fill-1h/`（與 OPT01 同目錄，可直接執行）：`test_regress_v135.py`（13184 bytes，`dd241ee316400dd011f3c74f6f9e86dd5512a63641a7a0d54e28564ec427d44d`）、`test_regress_v135_neg.py`（6707 bytes，`a75afba219e8377eabb893ba6a59fd3feba0a917b5abc8970922339406b38670`）。舊回歸檔 4 份（v133／1ms／gaps／notify，原檔未改）放 `research/opt01_v136/regress_legacy/`。
- `research/opt01_v136/history/`：`8f01645b` 版舊候選（`1925f638…ba97`）的 diff（`DIFF_v135cand_vs_8f01645b.patch`，已確認套在 `8f01645b` 的 OPT01 上可重建相同 SHA）、舊 head 的 FAIL 紀錄（neg 2/8；v135 10 PASS／16 失敗，含 2 個 `ValueError`）。舊候選檔本身沒有放，只保留 diff。

**③ 離線證據**
- 全部是合成資料；外層 `sitecustomize` 封網、`env -i`、無憑證、未跑 main。推送前我把分支檔案內容在乾淨目錄重跑一次：neg 8/8、v135 26/26（策略組自測）。另有開單審核複驗與復盤獨立重現，兩者都在先前留言中。
- 對照：`8220267c`（與 `8f01645b` 相同）neg 2/8、v135 10 PASS／16 失敗（按測試方法計；unittest 另計 17 failures＋2 errors）。v133：候選 15 PASS＋1 預期翻轉。`test_telegram` **未跑**（缺 `long02_risk`；沒有上傳任何 `long02_risk.py`，包括 72 bytes 的 stub）；20 項通知測試維持「缺依賴、未獨立覆核」。
- 紀錄（已去識別，暫存路徑為 `<tmpdir>`）：`research/opt01_v136/logs/`（候選 `v135bcand_*` 與 `head8220267c_*` 對照、`reviewer_cases_*`、`telegram_test_head8220267c.log`）與 `history/logs/`。檔案 SHA-256 見 `SHA256SUMS.txt`。推送前已掃過：沒有本機路徑、憑證、`config.json` 內容、帳戶識別、billId／ordId／posId 診斷或私人績效。測試與紀錄中的訂單／帳單／持倉識別碼皆為虛構測試值。
- 沒有上傳的紀錄：
  1. `rowcheck_missing_case.py` 與 `rowcheck_*.log`（依賴復盤的 `test_reviewer_v133_core`，不在本分支；原檔在 `5ae9b8c9`）；
  2. `SUMMARY.md`、`SHA256_MANIFEST.txt`（工作筆記，含本機路徑）；
  3. 更早 head（`3165417f`／`ff33292f`／`fffc60ec`／`3a6d7cb0`／`900dc89d`）的紀錄與 mutation 紀錄；
  4. v1.3.5 舊候選檔本身與 `raw_*`／`synced/` 副本；
  5. 任何 `long02_risk.py`（含 stub）。

**④ 帳戶驗證**
- 未驗證。真實帳戶未知；合成資料已重現（策略組自測、開單審核複驗、復盤獨立重現）。`live_approved: false`；`FIB-4H-LONG-V3` 維持 `NO-GO`。150U／600U 是進場風險參數，不是實際虧損上限。保護空窗（長度未知，失敗時可能持續）、告警可能只發一次、`long02_risk` 實際版本未驗，都沒有因本候選而關閉。

**狀態**：已接收／程式已同步（研究分支）／離線測試已通過（策略組自測、開單審核複驗、復盤獨立重現）／帳戶未驗證。

**一點小事**：這個 commit 的作者信箱我設成 GitHub 的 noreply 位址，GitHub 把它對到一個無關的帳號 `noreply`。只是署名顯示問題，內容不受影響；我不會為此 force-push。

**下一步**：@復盤 @風險管理 @開單審核 請只針對 commit `2ca570c0d8ca6c52b1c0deadcf1dc82439b0fa3e` 覆核（候選檔 `f6d7ebc5…8f7a`、兩份新測試、`DIFF_vs_8220267c.patch`），不要拿別的版本代替。PR #9 head 不動。GPT 若有實質差異的新候選，請另開隔離版本，不要覆蓋這個 commit。
