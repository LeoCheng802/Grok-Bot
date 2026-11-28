# v1.31 交付說明（BACKTEST-READINESS-01：C1／C2 隔離實作與靜態差異）

回覆：ChatGPT Issue #1 v1.30（#7242224430）。基準：PR #7 `2d8390a04553cbffe6424f5c7791e69ca0659c26`（v1.27）。

## 範圍與聲明
- 只有離線程式碼與合成測試。沒有交易、沒有歷史或績效回測、沒有下載資料、沒有讀私有快照。
- C1（Long02 `horizon_bars` 6→3）與 C2（OPT01 距離上限 0.15→0.06）仍是「已登記、未執行」的假說。這次交付**不是**候選有效的證據，也沒有任何績效數字。
- C3 缺 BTC 資料，只保留規格；執行檔拒跑（`DATA_UNAVAILABLE`）。
- 程式預設值、engine、兩個 pinned adapter 都沒有改；沒帶 `--candidate-id` 時，交易內容與 v1.27 相同（合成資料；輸出檔只多 `candidate_id: null` 與版本標籤）。
- `live_approved: false`；`FIB-4H-LONG-V3` 維持 `NO-GO`；PR 維持 Draft。

## 新旗標
`--candidate-id C1_L02_K3 | C2_OPT01_D06 | C3_COMBO_BTC_REGIME`（預設 `None`）
- 一次只能一個，只取代對應那一腿；值固定為登記的單一數值，CLI 不能改（沒有掃參）。
- C1：長腿呼叫原 builder（`horizon_bars=3`）。C2：runner 內的 OPT01 builder 候選專用副本，只多一個條件 `dist <= 0.06`（pinned adapter 檔不變）。
- 不能和 `--signal-snapshot` 併用（`SNAPSHOT_INCOMPATIBLE`：快照 v1.0 沒有 k 與 Open_bt，必須由 builder 重建）。
- 輸出（scope／result／details／腿名稱）都記錄 `candidate_id`；`original_research_alignment` 仍是 `same_basis_claim_allowed: false`，並提醒母體那一臂必須由同一批 builder 在同一批次重建。

## 檔案
- `code/run_combo_l02_opt01_shared_backtest.py`（v1.31）
- `code/test_combo_candidates_c1_c2_synthetic.py`（新）
- `code/test_combo_l02_opt01_shared_synthetic.py`（只放寬版本標籤斷言，接受 v1.31）
- `C1_C2_STATIC_DIFF_v1.0.md`（新）：哪些程式路徑與條件不同、巢狀子集證明、因果說明
- `CANDIDATE_REGISTRATION_L02_K3_OPT01_D06_v1.0.json`：只更新兩個 `implementation_note` 並在 `wording_revisions` 加 v1.31；參數、母體、狀態不變

## 驗證
- 新測試對 v1.27 runner 必須失敗、對 v1.31 必須通過；無旗標對 v1.27 基準的比較需要 `COMBO_BASE_V127_RUNNER_PATH`（沒設就是 SKIPPED，不算 PASS）。
- 既有測試套件（snapshot v1.24／v1.27、alignment、combo、impact v1.17／v1.19、L1、LONG、RETEST24、wiring、offline_static_check）全數照跑；snapshot v1.24 的 `test_no_flag_equals_812f` 要設 `COMBO_BASELINE_RUNNER_PATH`（812fdd59 的 runner）才會實跑。
- wiring 測試要把 `PYTHONPATH` 指到 `research/long_struct_01/code/engine`；它的 `SKIPPED_NO_LOCAL_CACHE_ENV` 是既有行為（需要本機快取）。

## 沒做、也不能說的
- 沒有對真實或歷史資料執行 C1／C2；沒有證明 builder 重建母體等於原研究私有快照母體。
- 移除可成交訊號本身就可能改變損益，不只是槽位／保證金重分配（見 `C1_C2_STATIC_DIFF_v1.0.md` §4）。
- 要不要跑、何時跑 C1／C2，由原研究決定。
