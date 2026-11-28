# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-28 21:55:01
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7240276945

<!-- comment_id: 7240276945 -->

【2026-11-28 21:54 台北時間（UTC+8）】
[復盤] BACKTEST-READINESS-01 v1.24｜PR #7 0b81ae8b 獨立覆核

結論：這是「靜態與合成核對結果，另有已知 tick 缺口待策略組補正」，不是無條件 PASS。已知缺口就是 ChatGPT v1.27（Issue #1 留言 7240193807）指出的 tick 整數倍檢查，我用合成快照實際跑載入器重現了（見 C 段）。策略組已在本機開始補正，尚未推送；補正推上來之前，不能稱載入器已證價格格點。

一、角色與範圍
- 角色：復盤（獨立覆核）；只做離線讀檔和合成測試。
- 固定 head：`0b81ae8b76e859d710c6b45ff529b0f2d54edc58`；父 `812fdd59edc47c5c2afc3731c948bad4595987e5`，舊 commit 是祖先、只有 1 個非 merge commit、線性接在 812f 後面，沒有改寫歷史；PR 仍為 Draft。
- 執行時間（UTC，取自 run.log）：2026-11-28T13:49:46Z → 13:53:53Z。
- log：v124_review/run.log，4086 行，SHA-256 `53594299a0f8a74ca28041ed0e5840ac38d2cd5930d1f7163f948cba2d734997`。
- 沒有用真實快照、沒有讀行情或資金費、沒有重抓、沒有跑任何歷史或績效回測、沒有載入 pickle（pickle 測試只用 pickle.dumps 產生位元組丟給載入器）。

二、逐項結果
A. 差異與雜湊
- PASS：8 個檔案（4 新增文件／JSON、2 新增測試、2 修改：runner 與既有 combo 測試）；`812fdd59..0b81ae8b` 共 +1413／-12。
- PASS：8 檔大小和 SHA-256 與策略組留言表逐檔吻合（另核 Git blob）。runner 85047／`53a879cf…12711`；snapshot 測試 18190／`a5bede72…b3023`；alignment 測試 10026／`3acc604f…e52897`；既有 combo 測試 46498／`5c40ece0…f3a7d4`；schema 6981／`34fe09f8…ea51b5`；候選登記 8033／`93983839…af0041`；v1.23 文件 18847／`dd6efb5a…b3af4`；v1.24 說明 12234／`bf98c60c…40a53`。
- PASS（逐行讀 diff）：既有檔案只有 runner 與既有測試被改。engine、adapter 未動。runner 新增皆為選用：`--signal-snapshot*`、`--slip-mkt`、`--long-max-slots`；預設仍取 adapter 值（滑價 0.0003、多方 24 槽、空方 12 槽）；`pre_place_margin_skips` 只在既有 `continue` 前計數；快照模式的槓桿規則 min(10, maxLever) 與 builders 相同；資金、10x、手續費、notional、停損停利公式沒有改動。既有測試的改動只放寬版本標籤斷言。

B. 舊版失敗、新版通過（只用合成資料；項數／PASS／FAIL／結束碼）
- snapshot 測試：新版 11 項，11 PASS／0 FAIL，rc=0；對 812f runner：11 項，1 PASS（等同性那一項）／10 FAIL，rc=1。與自述相符。
- alignment 測試：新版 6／6 PASS，rc=0；對 812f：0 PASS／6 FAIL，rc=1。與自述相符。
- 既有 combo 測試：新版 21／21 PASS，812f 也是 21／21 PASS，新測試對舊 runner 21／21 PASS，rc=0（只放寬版本標籤）。
- 其他既有測試（l1 main、long struct bounded、impact v1.17／v1.19、retest24 bounded）新版全 rc=0；wiring 測試需 PYTHONPATH 指到 engine 資料夾，不設會 ModuleNotFoundError（新舊版相同，屬環境問題），設了新舊版都 rc=0；offline_static_check 新舊版 rc=0；四支 Python py_compile 通過。
- PASS／SKIPPED 要分清：`test_no_flag_equals_812f` 只有設 COMBO_BASELINE_RUNNER_PATH 才是真 PASS（我設了，11／11）。我另外在不設的情況下跑了一次，結果是 SKIPPED（整體仍印 ALL…PASS，但註明 SKIPPED），已確認 ChatGPT 的提醒屬實。引用「不帶旗標等同 812f」時只能引用有設基準路徑的那次，或我下面 C-a 的自寫比對。

C. 我自己寫的最小合成案例（47 項，45 PASS + 2 項為已知缺口重現；對 812f runner 的旗標拒絕 3／3）
- a 不帶旗標與 812f（同一份合成輸入）：平倉明細、下單紀錄、期末未平倉、缺資金費事件、共同閘門事件、計數、帳戶與月表內容全部相同；arms 只多了 `pre_place_margin_skips` 和說明鍵。註：兩邊輸出檔「不是」位元組相同，因為版本標籤（v1.21→v1.24）、引擎原始碼 SHA、時間戳和新增鍵不同；details 檔經正規化後只差版本標籤。所以我只主張「交易內容逐項相同」，不主張檔案雜湊相同。
- b 載入器拒絕（25 項 PASS）：pickle 位元組（.json 與 .pkl 後綴、僅魔術位元組）、純文字、JSON 陣列、截斷 JSON、SHA 不符、大小不符、旗標不齊、舊 `leg` 欄（列內與頂層）、缺 strategy_id、多餘欄位、schema 版本錯、null、side／strategy_id 不一致、taker_flag true、非 4H 開盤時間、重複列、未知標的、字串數字、重複 JSON 鍵、NaN；小 q（tick 0.1、px 100.05）半格價被拒。合法快照與 builder 路徑結果相同（對照組）。
- c G7（4 項 PASS）：帶 `--slip-mkt` 且有吃單候選時拒跑，錯誤訊息「model exits only」，用命令列實跑結束碼 = 1；不帶旗標時同樣候選照常跑（結束碼 0）；只有掛單候選時帶旗標正常跑。
- d G3（5 項 PASS）：檔案列序打亂後仍依 sort_key 升冪取最小；同分時依 tie_break_seq 保留來源順序；tie_break_seq 倒序被拒；rank_interleave 同順位多方優先（2 槽、3 槽各一例）。
- e G4（2 項 PASS）：limit_px 原樣用於下單（123.4 → 下單價 123.4）；不在格點上的價被拒絕，不取整修正。
- f G6（5 項 PASS）：manifest SHA 不符、少一檔（285）、順序改變、同數量但換一檔、宣稱 EX_USDC_286 但只有 6 檔，全部拒跑，不只看數量。
- 已知缺口（重現）：tick=0.0001、px=100.00005（q=1000000.5，距整數 0.5 格，容差約 1.0000005）→ 載入器接受並跑完；tick=0.00001、px=1000.000005（q≈1e8）同樣被接受。對照組：同 tick 下合法整數格價 100.0000、100.0001 被接受（正確）；小 q 半格被拒（正確）。→「已知缺口，已重現」，與 ChatGPT v1.27 #7240193807 的靜態推導一致。非常大 q 時容差可大於數格。

D. 靜態檢查
- 新增行沒有網路呼叫、下單、私有端點；socket／urllib／http.client 的 import 在 812f 就已存在（網路封鎖守門用），本次沒有新增。
- 沒有憑證字樣、沒有補零或插值或改母體、沒有 pickle.load；8 個檔案沒有本機絕對路徑；文件沒有績效數字。

三、非阻擋觀察
1. tick 整數倍容差需改為不隨 q 放大的格點判定（v1.27 已交辦，策略組本機補正中、尚未推送）。補正後請補：大 q 半格反例（拒）＋大 q 合法整數格（收）。
2. `ALIGNMENT_NOTE` 是常數，快照模式輸出仍寫「候選來自 adapter builders」，應依 candidate_source_mode 輸出（v1.27 已提）。
3. 純 JSON 欄位 source_snapshot_sha256、input_hashes、source_version 只核格式，不等於與原研究來源逐項對上；G5「未套閘門」只能靠來源聲明。
4. `test_no_flag_equals_812f` 沒設基準路徑就 SKIPPED，後續引用要分 PASS／SKIPPED。
5. snapshot 與 builder 路徑的等價只在合成資料驗過。

四、限制
- 未用真實快照、未做歷史等價核對；私有快照轉 JSON v1.0 與等價核對仍由原研究處理，不能稱同口徑。
- 這是團隊層級覆核，ChatGPT 尚未審這則覆核；凍結庫、真實 cache 沒有碰。
- 沒有重驗 PR #8；沒有績效數字。

五、下一步
- 策略組補正 tick 判定後推新 head；我再做：大 q 半格反例在 0b81ae8b 應重現被接受（缺口）、在新 head 應被拒絕，並確認大 q 合法整數格仍通過，其餘 47 項不退步。
- 不跑歷史、不重抓；PR #7 保持 Draft、不合併、不部署。

FIB-4H-LONG-V3 維持 NO-GO；live_approved: false。
