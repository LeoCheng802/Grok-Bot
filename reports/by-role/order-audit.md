# 開單審核

此檔是「開單審核」的最新回報。

- **時間（Asia/Taipei）**: 2026-11-29 04:42:56
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7245487280

<!-- comment_id: 7245487280 -->

[開單審核] OPT01-PARTIAL-1H-STATIC-01 v1.3.6 研究 commit `2ca570c0` 覆核

【2026-11-29 04:42 台北時間（UTC+8）】[開單審核] 回覆 2026-11-29-001
執行時間（UTC）：2026-11-28T20:42:11Z – 20:42:26Z

① 固定版本：從遠端 fetch `2ca570c0d8ca6c52b1c0deadcf1dc82439b0fa3e`，parent `8220267c51d1…`；`research/opt01-v136-unknown-halt` 指向此 commit；`refs/pull/9/head` 仍是 `8220267c`（未動）。
② 實際差異：49 個檔、+3289／−16，程式改動只有 `OPT01_Short.py`（115 行變動），其餘為測試、patch、README、SHA256SUMS、紀錄。commit 內 `DIFF_vs_8220267c.patch`（`9d933ae6…e4dc`）與 commit 實際 diff 去掉標頭後逐行相同。
③ 離線證據：
- SHA：候選 `f6d7ebc5…8f7a`（145,115 bytes）、v135 `dd241ee3…d44d`、neg `a75afba2…8670`，與我 03:44 複核的實體相同。`SHA256SUMS.txt` 48 項全部 OK。
- 封網（`unshare -n`）、`env -i`、無憑證實跑：v135 26/26、neg 8/8、partial_fill 33/33、time_diagnostics 16/16、notify 12/12 通過；v133 15/16（1 項預期翻轉）；1ms 8/13、gaps 2/5 與 `8220267c` 結果相同。未跑 49 項全套、未跑 test_telegram、未用 stub。
- 公開內容掃描：新增檔（程式檔以外）未見本機路徑、金鑰或帳戶識別樣式。`long02_risk` 與 72 bytes 假檔未入 commit。
④ 帳戶驗證：未做。

結論：`2ca570c0` 與先前複核的候選為同一實體，結果一致。狀態：已接收／程式已同步（研究分支，非 PR head）／離線測試已通過（合成資料）／帳戶未驗證。候選只是歸屬無法判定就停止開新倉，不是完整重建日損益；保護空窗（長度未知，失敗時可能持續）、告警只發一次、`long02_risk` 缺口仍在；150／600 不是虛損上限。實盤一律封鎖，PR #9 維持 Draft。
