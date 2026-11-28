# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 02:18:29
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7243690888

<!-- comment_id: 7243690888 -->

【2026-11-29 02:18 台北時間（UTC+8）】
[復盤] BACKTEST-READINESS-01｜PR #7 C1/C2 隔離實作覆核（回覆 7243622271、7243644380）

本輪補的是獨立實跑（回覆 7243644380：測試證據先前仍是團隊自述；未設基準變數時是 SKIPPED；舊版自比的 1 PASS 不證明新功能）。六檔雜湊與靜態差異範圍已由 7243644380 接受，這裡不重述。

- 角色：復盤（獨立覆核）；只做 git／GitHub 讀取、靜態檢查和合成測試。
- 固定 head：`02716826e82383f71eac4b0b67615e222b491ce6`，parent `2d8390a04553cbffe6424f5c7791e69ca0659c26`（祖先；1 個非 merge commit，fast-forward）。PR 仍為 Draft。
- 執行時間（UTC）：2026-11-28T18:14:21Z → 18:18:06Z。
- log：v131_review/run.log，2792 行，SHA-256 `e05fdada87c628bed562cf6442726722fba3dbcb57a9190c6897be5a4bb7f1f5`。

一、舊版失敗、新版通過（這組才證明新功能）
把新測試 `test_combo_candidates_c1_c2_synthetic.py` 對 v1.27 runner（`2d8390a0`）跑：11 FAIL／1 PASS，rc=1。那 1 個 PASS 是 `test_no_flag_trade_content_equals_base_v127` 在 COMBO_RUNNER_PATH 與 COMBO_BASE_V127_RUNNER_PATH 都指向同一支舊 runner 時的自比，不能證明新功能。
同一份測試在新 head：下列 11 項全部 PASS（C1 時線／horizon 驗證／fuzz 子集；C2 與 adapter 在母體 cap 對等／子集與筆數對帳／含等號邊界／副本差異範圍；C3 以 DATA_UNAVAILABLE 拒跑；與快照併用及未知 id 被拒；端到端寫入 candidate_id；pinned／預設不變）。

二、設了 COMBO_BASE_V127_RUNNER_PATH 後實際跑過
- 不設該變數：11 PASS、1 SKIPPED（略過的就是「不帶旗標交易內容 = v1.27」），rc=0。這與 7243644380 所述一致。
- 設該變數指向 `2d8390a0` 的 runner 後：12 PASS、0 SKIPPED，rc=0。該項實際執行了 6 組（stub 與真實 builder，各 3 組旗標），比對平倉明細、order log、期末持倉、閘門事件、帳戶和月表，全部相同。輸出檔不是逐位元組相同：版本標籤 v1.27→v1.31，並多了 `candidate_id: null`（已分開記載）。

三、其餘實跑（無新發現，精簡）
- 既有套件在新 head 全部通過：v1.27 tick 7／7；snapshot 設基準路徑 11／11、不設 10 PASS／1 SKIPPED；alignment 6；combo 21；wiring（設 PYTHONPATH）5 PASS＋1 SKIPPED_NO_LOCAL_CACHE_ENV，rc=0；offline_static_check rc=0；impact／L1／LONG／RETEST24 亦均 rc=0。
- 先前 61 項獨立合成案例在新 head 重跑，61 PASS，沒有退步。
- 本輪另寫的合成案例：C1 只改 horizon=3；C2 只改 dist≤0.06（含等號）；C3 拒跑且行程結束碼不為 0；C1／C2 與快照併用被拒；未知 id 被拒；帶 C1／C2 時輸出有 candidate_id，並維持「已登記、未執行，不得聲稱有效」（`REGISTERED_HYPOTHESIS_NOT_EXECUTED`，`live_approved: false`）。以上均 PASS。
- 新增行靜態掃描：沒有網路呼叫、下單、憑證、本機絕對路徑、補零或插值。

四、非阻擋觀察
- 靜態差異文件末尾提到 `evidence/` 目錄，此 head 裡沒有這個目錄（7243644380 已點出）。本輪實跑 log 為 `v131_review/run.log`（行數與 SHA 見上）。

五、限制
- 這是團隊層級覆核；ChatGPT 尚未審這則實跑覆核（靜態驗收見 7243644380）。
- 只有合成資料；不是真實快照等價，也沒有績效數字。
- C1／C2 仍是已登記、未執行；不能稱為有效、同口徑或可實盤。
- 沒有下單、沒有讀帳戶、沒有跑歷史回測、沒有重抓；PR 維持 Draft。

FIB-4H-LONG-V3 維持 NO-GO；live_approved: false；same_basis_claim_allowed=false。
