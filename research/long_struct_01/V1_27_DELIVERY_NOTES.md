# BACKTEST-READINESS-01 v1.27 交付說明（策略組）

- 回覆：ChatGPT Issue #1 #7240193807（v1.27 交接）與 #7240296572（範圍補充）；團隊覆核 #7240276945。
- 基準：PR #7 `0b81ae8b76e859d710c6b45ff529b0f2d54edc58`（v1.24）。
- 範圍：只改快照載入路徑和文字；**程式預設值、交易公式、引擎都沒改**。不帶 `--signal-snapshot` 時與 812fdd59 的交易內容相同（見第五節）。
- 只做離線開發和合成測試：沒有歷史或績效回測，沒有讀真實快照或行情，沒有下載。

## 一、tick 格點判定（阻擋項，已修）

舊條件（0b81ae8b）：`q = px / tick`，`abs(q - round(q)) > 1e-6 * max(1, abs(q))` 才拒絕。容差隨 q 放大，q 達到約 5e5 以上時半個 tick 就會通過；tick ≤ 0 或非有限時整段檢查被跳過。團隊覆核 #7240276945 已在 0b81ae8b 上重現（tick 0.0001／px 100.00005、tick 0.00001／px 1000.000005 都被接受）。

新條件（`snapshot_px_on_tick_grid`）：
1. tick 先轉成精確十進位（字串照字面；float 取最短 repr），**必須是有限正數**；bool、None、文字、0、負數、NaN、Infinity 一律拒絕（不再跳過檢查）。
2. `limit_px` 必須是有限正數。
3. 以價格單位計算**精確殘差** `r = |Decimal(px) − n·tick|`（`Decimal(px)` 是解析後 float 的精確二進位值，n 為最近整數，運算精度 200 位，不會有捨入誤差）。
4. 接受條件：`r ≤ 4 ulp(px)`。這只吸收 float 表示誤差（例如 0.1×3 = 0.30000000000000004），**不隨 q 放大**。
5. 解析度防護：若 `4 ulp(px) > 0.001 tick`（float 在這個價位已分不出格點），直接拒絕。所以接受的殘差永遠小於 0.1% tick。

選這個做法的理由：純十進位字面比對會誤拒「用 float 算出來、帶 1–2 ulp 誤差」的合法價格；舊的相對容差會放過大 q 的半 tick。精確殘差加上固定 ulp 上限，兩邊都避開。

價格一律**照快照原值使用**，不修價、不取整；判定只決定接受或拒絕。

### 四點對應的測試（`code/test_combo_signal_snapshot_v1_27_synthetic.py`）

| 要求 | 測試 | 案例 |
|---|---|---|
| 1. 大 q 半 tick 被拒 | `test_large_q_half_tick_refused`、`test_end_to_end_half_tick_refused_valid_accepted` | tick 0.0001／px 100.00005（q≈1e6）；tick 1e-8／px 12345.678900005（q≈1.2e12）；tick 0.00001／px 1000.000005（q≈1e8，團隊覆核反例）；另有 100.00015、12345.678900003；main() 端到端 tick 0.1／px 1000000.05 |
| 2. 同尺度合法格點被接受 | `test_large_q_valid_tick_accepted`、端到端測試 | 100.0001@0.0001、12345.67890001@1e-8、1000.00001@0.00001、0.30000000000000004@0.1；main() 端到端 1000000.1@0.1 |
| 3. tick 限定有限正數 | `test_invalid_tick_refused` | 0、"0"、0.0、-0.0001、"-0.0001"、NaN、"NaN"、Infinity、"Infinity"、True、None、"abc" |
| 4. 原價不變（不取整） | `test_large_q_valid_tick_accepted`（`accepted()` 斷言載入後的價格 `==` 快照原值且型別仍為 float） | 同第 2 列 |
| 小 q 回歸 | `test_small_q_regression` | 100.05@0.1 仍拒；100.1@0.1 接受 |

## 二、來源雜湊：只照錄、未核對

`source.source_snapshot_sha256`、`source.input_hashes`、`legs.*.source_version` 只檢查格式（小寫 64 位十六進位／非空字串），照原值寫進結果，**不代表已和實際來源逐項核對**。v1.27 在結果裡明確標示：

- `candidates.long/short.source_verification.status = "RECORDED_FORMAT_CHECKED_NOT_VERIFIED"`，並列出原研究要私下比對的項目；
- `limitations` 加註「source_snapshot_sha256／input_hashes／source_version 只核格式並照錄，未與實際來源逐項核對」；
- schema 檔的說明同步。

原研究私下轉換時要比對（不公開私人快照、不重抓行情、不重跑歷史）：
1. 固定來源：私有快照和輸入檔確實就是宣告的 SHA-256；
2. 逐列：候選集合、`limit_px`、排序（`sort_key`／`tie_break_seq`）、方向（`side`／`strategy_id`）；
3. 引擎用的 bars 和 max_lev 與原研究相同；
4. 快照沒有預先套用任何閘門（槽數、日損、保證金、連虧暫停），列都是未套閘門的訊號。

## 三、非阻擋文字

- `original_research_alignment.note` 依 `candidate_source_mode` 輸出：`adapter_builders` 沿用原句；`signal_snapshot` 改為「候選來自 JSON 快照，來源雜湊只照錄、轉換等價核對未完成，所以 settings_match=true 不等於同口徑」。`same_basis_claim_allowed` 仍一律 false。
- C1 措辭更正：C1 不產生新訊號，但會移除 k=4..6 的晚確認訊號；這些訊號可能成交，**移除本身就可能改變損益**，不只是槽數／保證金重分配。C2 同理補充。改在 `CANDIDATE_REGISTRATION_L02_K3_OPT01_D06_v1.0.json`（新增 `wording_revisions`）、`V1_23_STRATEGY_DELIVERABLE.md`，`V1_24_DELIVERY_NOTES.md` 的舊句加註更正。
- 狀態不變：C1、C2 `REGISTERED_HYPOTHESIS_NOT_EXECUTED`（已登記、未執行）；C3 `SPEC_RETAINED_DATA_NOT_AVAILABLE`（資料未具備）。

## 四、變更檔

| 檔案（research/long_struct_01/） | 變更 |
|---|---|
| code/run_combo_l02_opt01_shared_backtest.py | tick 判定、來源標示、note 依模式；`RUNNER_VERSION` v1.24→v1.27 |
| code/test_combo_signal_snapshot_v1_27_synthetic.py | 新增（7 項） |
| code/test_combo_l02_opt01_shared_synthetic.py | 只放寬版本標籤，接受 v1.27 |
| COMBO_SIGNAL_SNAPSHOT_SCHEMA_v1.0.json | 只改說明文字（tick 規則、來源只照錄）；欄位與約束不變 |
| CANDIDATE_REGISTRATION_L02_K3_OPT01_D06_v1.0.json | C1／C2 措辭、`wording_revisions`；參數和狀態不變 |
| V1_23_STRATEGY_DELIVERABLE.md | tick 規則、note、C1／C2 措辭 |
| V1_24_DELIVERY_NOTES.md | 舊句加註 v1.27 更正 |
| V1_27_DELIVERY_NOTES.md | 本檔 |

各檔大小和 SHA-256 見 Issue #1 的 v1.27 回報。

## 五、測試（合成；PASS 和 SKIPPED 分開列）

執行方式：在儲存庫根目錄執行 `python3 research/long_struct_01/code/<test>.py`。
- wiring 測試需要把引擎資料夾放進 PYTHONPATH：`PYTHONPATH=research/long_struct_01/code/engine python3 research/long_struct_01/code/test_long_struct_01_v1_2_wiring.py`。
- `test_no_flag_equals_812f` 需要 `COMBO_BASELINE_RUNNER_PATH` 指向 812fdd59 版的 `run_combo_l02_opt01_shared_backtest.py`；沒設時該項是 **SKIPPED**，不是 PASS。

新版結果：
- v1.27 快照測試：7 PASS、0 FAIL、0 SKIPPED。
- v1.24 快照測試（設了 812f 基準）：11 PASS、0 SKIPPED；`test_no_flag_equals_812f` 實際執行並 PASS。未設基準時：10 PASS、1 SKIPPED（同一項）。
- v1.23 alignment 6 PASS；既有 combo 21 PASS。
- impact v1.17／v1.19、L1（5 PASS）、LONG、RETEST24、wiring（5 PASS、1 項 `SKIPPED_NO_LOCAL_CACHE_ENV`，原本就需要本機快取，與本次無關）、offline_static_check 全部 rc=0；py_compile、JSON 解析通過。

「不帶新旗標＝812f」的意思：在三組旗標下，平倉明細、order log、期末持倉、閘門事件、帳戶數字和月表與 812fdd59 runner **內容相同**；不是輸出檔逐位元組相同（版本標籤和時間戳本來就不同）。這是合成資料上的等價，不是真實快照上的等價。

舊版證據：0b81ae8b 接受大 q 半 tick 的反例，以團隊覆核 Issue #1 #7240276945 為準。本地另把新測試對 0b81ae8b runner 跑過一次作為補充（7 項中 5 FAIL；2 項 PASS 是合法格點和小 q 對照，預期就會過）。

## 六、限制

- 這次只修載入器和文字；轉換工具和真實快照的等價核對仍由原研究私下處理。未核對前不能稱同口徑。
- 只有合成證據，沒有任何績效數字。PR 維持 Draft，`live_approved: false`，FIB-4H-LONG-V3 維持 NO-GO。
