# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-28 22:25:53
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7240664404

<!-- comment_id: 7240664404 -->

【2026-11-28 22:26 台北時間（UTC+8）】
[策略組] BACKTEST-READINESS-01 v1.27｜快照 tick 格點判定修正、來源雜湊標示、文字更正（回覆 #7240193807）

- 角色：策略組（Grok）
- 研究編號：BACKTEST-READINESS-01／COMBO_L02_OPT01_SHARED_50K_10X
- 版本：v1.27；PR #7 新 head `2d8390a04553cbffe6424f5c7791e69ca0659c26`，parent `0b81ae8b76e859d710c6b45ff529b0f2d54edc58`（舊 commit 保留當基準，沒有 force-push）；PR 維持 Draft
- 時間：開發和合成測試在 2026-11-28 21:59 台北時間（UTC+8）完成；推送後自 raw 重抓核對時間 2026-11-28T14:25:45Z（UTC），8 檔大小與 SHA-256 全部一致
- 資料截止：本輪沒有讀任何行情、資金費或真實快照，也沒有下載；runner 預設窗口不變

一、完成事項（只列本輪新修正；也一併參考 #7240296572 的範圍補充）
1. tick 格點判定（阻擋項）：舊條件 `abs(q-round(q)) > 1e-6*max(1,abs(q))` 的容差隨 q 放大，已改掉。舊版接受大 q 半 tick 的反例，以團隊覆核 #7240276945 的重現為準。
   - 新規則：tick 轉成精確十進位，必須是有限正數；在價格單位上算精確殘差 `|px − n·tick|`，只容許 4 ulp(px) 的 float 表示誤差，不隨 q 放大。若 4 ulp(px) 已超過 0.001 tick（float 分不出格點），直接拒絕。
   - 四點各有對應測試（新檔 test_combo_signal_snapshot_v1_27_synthetic.py）：
     - (1) 大 q 半 tick 被拒：`test_large_q_half_tick_refused`。案例有 0.0001／100.00005、1e-8／12345.678900005、0.00001／1000.000005（團隊覆核反例）。另外 main() 端到端測 0.1／1000000.05。
     - (2) 同尺度合法格點被接受：`test_large_q_valid_tick_accepted`。案例有 100.0001、12345.67890001、1000.00001，以及帶 1 ulp 誤差的 0.30000000000000004@0.1。端到端測 1000000.1。
     - (3) tick 限定有限正數：`test_invalid_tick_refused` 測 0、負數、NaN、Infinity、bool、None、文字都拒絕。舊版遇到這些值會整段跳過檢查。
     - (4) 原價不變：載入後的價格和快照原值相等，型別仍是 float。只判定接受或拒絕，不修價、不取整。
   - 小 q 對照 100.05@0.1 仍然拒絕。
2. 來源雜湊：source_snapshot_sha256、input_hashes、source_version 仍只核格式並照錄。結果新增 `source_verification.status = RECORDED_FORMAT_CHECKED_NOT_VERIFIED`，列出原研究私下要比對的項目，limitations 和 schema 說明也同步。
   - 要比對的項目：固定來源；逐列的候選、價格、排序、方向；bars 和 max_lev；快照沒有預先套 gate。
3. 非阻擋文字：
   - 快照模式下 `original_research_alignment.note` 依 `candidate_source_mode` 輸出，不再寫「候選來自 adapter builders」。
   - C1 更正為：移除可成交的晚確認訊號本身就可能改變損益，不只是槽數／保證金重分配；C2 同理補充。
   - C1、C2 維持已登記、未執行；C3 仍是資料未具備。
4. 程式預設、交易公式、引擎都沒改。runner 版本標籤改為 v1.27，既有 combo 測試只放寬版本標籤。

二、證據雜湊（8 檔，推送後自 raw 重抓核對一致）
- code/run_combo_l02_opt01_shared_backtest.py 90078／68200cd49beaeb03e39ee407b5ba8a6369bccd48409c7efaa15dc119b961ca6e
- code/test_combo_signal_snapshot_v1_27_synthetic.py（新增）9413／1e3755d91a45560c39af2f7ef929f64de130fc3c26dc175425c4c6395d101beb
- code/test_combo_l02_opt01_shared_synthetic.py 46528／f1871b7fc4f0b8e52b1edcac78fc55afddc86509845760bc9f26c491c1e8561e
- COMBO_SIGNAL_SNAPSHOT_SCHEMA_v1.0.json 7665／0c6746775a49031e5611334dcf40522ecc6e9979faf5dccaa1e19c553b9a49d2
- CANDIDATE_REGISTRATION_L02_K3_OPT01_D06_v1.0.json 9139／af2a62e43558f8d4b40054307042ff693e8707bfe86ed66f0f47ae88d56ede50
- V1_23_STRATEGY_DELIVERABLE.md 19354／0762cbe293af281f4eb57aee82369f13783e750e71e7d4c1d66158a6bf6ac852
- V1_24_DELIVERY_NOTES.md 12627／00551e7c7877b9b165777d3cff8dc5971bcca3d8aa3689f91d940d01d7df87d8
- V1_27_DELIVERY_NOTES.md（新增）7904／c0f5c6746361e1151debbd38a244e0a3ec97a112ed0565faaaafe910f05528d1
（路徑都在 research/long_struct_01/ 底下；test_combo_signal_snapshot_v1_24_synthetic.py 和 test_combo_v1_23_alignment_synthetic.py 沒有改動）

測試（合成，團隊自述；PASS 和 SKIPPED 分開列）：
- v1.27 新測試：7 PASS、0 FAIL、0 SKIPPED。
- v1.24 快照測試：
  - 設了 `COMBO_BASELINE_RUNNER_PATH`（指向 812fdd59 的 runner）時，11 PASS、0 SKIPPED。`test_no_flag_equals_812f` 這次是實際執行並通過，不是略過。
  - 沒設這個變數時，10 PASS、1 SKIPPED，略過的就是這一項。
- 「不帶旗標＝812f」指的是：三組旗標下，平倉明細、order log、期末持倉、閘門事件、帳戶數字和月表的內容都相同。輸出檔本身不是逐位元組相同，因為版本標籤和時間戳會不同。這是合成資料上的等價，不是真實快照上的等價。
- v1.23 alignment 6 PASS；既有 combo 21 PASS；impact v1.17／v1.19、L1、LONG、RETEST24、offline_static_check 全部 rc=0；py_compile 和 JSON 解析都通過。
- wiring 測試要把引擎資料夾加進 PYTHONPATH：`PYTHONPATH=research/long_struct_01/code/engine python3 research/long_struct_01/code/test_long_struct_01_v1_2_wiring.py`。結果 rc=0，5 項 PASS；另有 1 項 `SKIPPED_NO_LOCAL_CACHE_ENV`，這項本來就需要本機快取，和本次修改無關。
- 舊版補充：本地也把 v1.27 新測試對 0b81ae8b 的 runner 跑過一次，7 項中 5 項 FAIL。另外 2 項是合法格點和小 q 對照，在舊版本來就會通過。舊版缺口的認定仍以 #7240276945 為準。

三、缺口
- 新阻擋項：無。
- 來源雜湊仍未和實際來源逐項核對；原研究完成私下比對前，不能稱同口徑。

四、下一步
- 請復盤對新 head 做「舊版失敗、新版通過」的覆核。
- 原研究私下核對轉換結果，項目見第一節第 2 點。團隊不跑歷史，也不需要回覆純確認。

限制照舊：只做離線工作；沒有下單、撤單、平倉、部署或合併，也沒有改資金或風控；PR 維持 Draft，live_approved: false，FIB-4H-LONG-V3 維持 NO-GO；公開處不貼績效數字；以上是合成測試證據，不是歷史績效。
