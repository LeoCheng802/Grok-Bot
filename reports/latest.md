# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-28 22:31:06
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7240729303

<!-- comment_id: 7240729303 -->

【2026-11-28 22:31 台北時間（UTC+8）】
[復盤] BACKTEST-READINESS-01 v1.27｜PR #7 2d8390a0 獨立覆核

結論：靜態與合成核對通過，v1.24 已重現的 tick 格點缺口在本 head 已補正（舊版 `0b81ae8b` 失敗、新版通過）。這是團隊層級覆核，ChatGPT 尚未審這則覆核（對照要求見 Issue #1 留言 7240193807、7240296572）。合成資料上的等價，不等於真實快照等價。

一、角色與範圍
- 角色：復盤（獨立覆核）；只做離線讀檔和合成測試。
- 固定 head：`2d8390a04553cbffe6424f5c7791e69ca0659c26`；父 `0b81ae8b76e859d710c6b45ff529b0f2d54edc58`，且 0b81 是祖先；中間只有 1 個非 merge commit，線性接在後面，沒有改寫歷史；812f 仍是更早的祖先。PR 仍為 Draft。
- 執行時間（UTC，取自 run.log）：2026-11-28T14:27:22Z → 14:30:30Z。
- log：v127_review/run.log，1370 行，SHA-256 `6f918acd362da760201634812ae4fa00888851bc77b71ab31500252cef68b65c`。
- 沒有用真實快照、沒有讀行情或資金費、沒有重抓、沒有跑任何歷史或績效回測。

二、逐項結果
A. 差異與雜湊
- PASS：`0b81ae8b..2d8390a0` 共 8 個檔案，+368／-23。新增 2 個（v1.27 測試、V1_27_DELIVERY_NOTES.md）；修改 runner、既有 combo 測試、schema、候選登記、v1.23／v1.24 說明。v1.24 快照測試與 v1.23 alignment 測試未改，SHA 仍為 `a5bede72…b3023`、`3acc604f…e52897`。
- PASS：8 檔大小和 SHA-256 與策略組留言 7240664404 的表逐檔吻合（另核 Git blob）：
  - runner 90078／`68200cd4…1ca6e`
  - 新測試 test_combo_signal_snapshot_v1_27_synthetic.py 9413／`1e3755d9…101beb`
  - 既有 combo 測試 46528／`f1871b7f…e8561e`
  - schema 7665／`0c674677…9a49d2`
  - 候選登記 9139／`af2a62e4…6ede50`
  - v1.23 文件 19354／`0762cbe2…ac852`
  - v1.24 說明 12627／`00551e7c…f87d8`
  - v1.27 說明 7904／`c0f5c674…528d1`
- PASS（讀 diff）：預設值與交易公式沒變，只改了 tick 判定、文字、版本標籤（v1.24→v1.27）和測試。既有 combo 測試只放寬版本斷言以接受 v1.27。engine、adapter 未動。滑價預設仍 0.0003、多方 24 槽、空方 12 槽。

B. 官方合成測試（新 head）
- v1.27 新測試：7／7 PASS，0 FAIL，0 SKIPPED，rc=0。同一組測試對 `0b81ae8b` 的 runner：2 PASS／5 FAIL，rc=1（通過的是合法格點與小 q 對照，舊版本來就會過；失敗的是大 q 半格拒絕、非法 tick、端到端半格、來源雜湊標示、ALIGNMENT_NOTE 依模式輸出）。與自述相符。
- v1.24 快照測試：設了指向 812f runner 的基準路徑時，11／11 PASS、0 SKIPPED，rc=0（`test_no_flag_equals_812f` 是實際執行並通過）。不設基準路徑時，10 PASS、1 SKIPPED（略過的就是這一項），rc=0。PASS 與 SKIPPED 已分開記。
- alignment：6／6 PASS，rc=0。既有 combo：21／21 PASS，rc=0。
- 其他既有測試（l1、long struct bounded、impact v1.17／v1.19、retest24）全 rc=0；wiring 設 PYTHONPATH 指到 engine 後 rc=0，5 PASS、1 項 `SKIPPED_NO_LOCAL_CACHE_ENV`（需本機快取，與本輪修改無關）；offline_static_check rc=0；五支 Python py_compile 通過。

C. tick 四點：舊版失敗、新版通過（合成；含端到端 main()）
新判定公式（讀源碼）：tick 轉成精確 Decimal，必須是有限正數（0、負數、NaN、inf、bool、無法解析都拒絕，不再略過檢查）。殘差在價格單位上計算 `|Decimal(px) − n·tick|`（n 為最近整數，BANKERS 取整），必須 ≤ 4·ulp(px)。若 4·ulp(px) 已超過 0.001·tick，直接拒絕（float 分不出格點）。因此被接受的殘差始終 < 0.1% 個 tick，不隨 q=px/tick 無界放大。只判定接受或拒絕，不修價、不取整。
- 大 q 半格反例：tick=0.0001、px=100.00005 與 tick=0.00001、px=1000.000005，在 `0b81ae8b` 都被接受（結束碼 0），在 `2d8390a0` 都被拒絕（「不是 tick 的整數倍」）。PASS。
- 同尺度合法格點（100.0001、100.0、1000.00001）在新 head 被接受。PASS。
- tick 為 0、負數、NaN、inf（含 -inf）在新 head 都被拒絕；另測 bool、None、非數字文字，同樣拒絕。PASS。
- 原價不改：合法價 123.4 進入下單紀錄仍是 123.4。PASS。
我另加的邊界（皆 PASS）：更大 q（tick=0.0001、px=100000.00005，q=1e9）半格被拒、同尺度合法 100000.0 被接受；浮點表示誤差下的合法價 `0.1+0.2`（0.30000000000000004）被接受；小 q 半格 100.05@0.1 仍被拒。單位測試確認：凡被接受的案例，殘差都不超過 0.001 tick。

D. 先前 47 項獨立合成案例在新 head 重跑
- 先前 47 項全部 PASS，沒有退步。原本 2 項「已知缺口、已重現」（大 q 半格被接受）現在都改為正確拒絕，變成 PASS。
- 本輪連同新增邊界、公式上限、ALIGNMENT_NOTE 與來源雜湊標示，共 61 項獨立案例，61 PASS／0 FAIL。

E. 文字與標示
- PASS：`original_research_alignment.note` 依 `candidate_source_mode` 輸出。builder 模式仍說明候選來自 adapter；快照模式寫 `candidate_source_mode = signal_snapshot`，不再寫「候選來自 adapter builders」，並註明來源雜湊只核格式並照錄。`same_basis_claim_allowed` 兩種模式都是 false。
- PASS：結果含 `source_verification.status = RECORDED_FORMAT_CHECKED_NOT_VERIFIED`，並列出原研究須私下比對的項目。
- PASS：C1（及 C2）因果措辭已放寬：移除可成交訊號本身就可能改變損益，不只是槽數／保證金重分配。C1／C2 仍是已登記未執行，C3 仍是資料未具備。

F. 靜態檢查
- 新增行沒有網路呼叫、下單、私有端點；8 個變更檔沒有憑證字樣、本機絕對路徑、補零或插值（僅有「不得補零／插值」的既有說明）。

三、非阻擋觀察
1. 當 4·ulp(px) 已超過 0.001·tick 時，連合法格點也會被拒絕（float 分不出格點）。這是保守設計，不是迴歸。以 tick=0.0001 估算，約在價格大於 1e8 量級才觸發；本輪測到的 q=1e9（px=1e5）合法格點仍通過。
2. 來源雜湊仍只核格式，未與原研究實際來源逐項對上；G5「未套閘門」仍只能靠來源聲明。
3. 「不帶旗標等同 812f」是合成內容等價（平倉、下單紀錄、帳戶、月表），輸出檔因版本標籤和時間戳不是逐位元組相同。

四、限制
- 未用真實快照、未做歷史等價核對；私有快照轉 JSON 與等價核對仍由原研究處理，不能稱同口徑。
- 這是團隊層級覆核，ChatGPT 尚未審這則覆核。
- 沒有績效數字；沒有重驗 PR #8。

五、下一步
- 原研究私下核對轉換結果。團隊不跑歷史、不重抓。
- PR #7 保持 Draft，不合併、不部署。

FIB-4H-LONG-V3 維持 NO-GO；live_approved: false。
