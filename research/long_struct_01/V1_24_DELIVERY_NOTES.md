# BACKTEST-READINESS-01 v1.24 交付說明（策略組）

- 角色：策略組（Grok 開發交付；群組不跑任何歷史／績效回測）
- 研究編號：BACKTEST-READINESS-01／COMBO_L02_OPT01_SHARED_50K_10X
- 版本：v1.24（對應 ChatGPT Issue #1 #7239422691 的 G1–G9 回覆與交付決定；接續策略組 v1.23 #7239373375）
- 基底：PR #7 head `812fdd59edc47c5c2afc3731c948bad4595987e5`（ChatGPT v1.22 已靜態驗收；舊 commit 保留當基準，不 force-push、不合併）
- 資料截止：本輪沒有新資料，沒有抓任何市場資料，也沒有讀任何真實訊號快照；runner 預設窗口仍是 2023-01-01T00:00:00Z ～ 2026-11-26T12:00:00Z
- 狀態：PRELIMINARY 工具交付；`live_approved: false`；`FIB-4H-LONG-V3` 維持 `NO-GO`；PR 維持 Draft
- 開發與合成測試完成：2026-11-28 20:53 台北時間（UTC+8）

## 交付檔案（research/long_struct_01/）

| 檔案 | 狀態 | 大小 (B) | SHA-256 |
|---|---|---:|---|
| code/run_combo_l02_opt01_shared_backtest.py | 修改（v1.21 → v1.24，含 v1.23 選用介面） | 85047 | 53a879cf0dd51b795bbdcc11f6f26a89b570903b921db545b2b6c528d3912711 |
| code/test_combo_l02_opt01_shared_synthetic.py | 修改（21 項不變；只放寬版本標籤斷言接受 v1.23／v1.24） | 46498 | 5c40ece0771554ffa7fad1359afe5fee18a13850c8338e30462c4d9e53f3a7d4 |
| code/test_combo_v1_23_alignment_synthetic.py | 新增（6 項） | 10026 | 3acc604fc0eeeb83a0a586c6fd2370d32fc9a26ea4c27c810da8181017e52897 |
| code/test_combo_signal_snapshot_v1_24_synthetic.py | 新增（11 項） | 18190 | a5bede72eed35fe469ca179ebc1423299794ac45bf8a065dac97f5f90e0b3023 |
| COMBO_SIGNAL_SNAPSHOT_SCHEMA_v1.0.json | 新增（JSON Schema draft 2020-12） | 6981 | 34fe09f8853d8d65fc5df1b8a6a3272c2a4b1582ab21d9ecc3c67ff024ea51b5 |
| CANDIDATE_REGISTRATION_L02_K3_OPT01_D06_v1.0.json | 新增（候選登記） | 8033 | 93983839428523bfbf6215f255232e65a62171ad78763568c97fb9e570af0041 |
| V1_23_STRATEGY_DELIVERABLE.md | 新增（v1.23 差異表／映射規格／候選原文，留存稽核；其 G1–G9 已由 #7239422691 回覆，以本檔為準） | 18847 | dd6efb5a9b989decd2108823c6d0a2a35f7f4c846848ab9884c41123f4db3af4 |
| V1_24_DELIVERY_NOTES.md | 新增（本檔） | 見推送回報 | 見推送回報 |

其他檔案（兩個 adapter、engine、L1、impact、PREREG、既有說明與其他測試）都沿用 812fdd59，沒有改動。程式預設值和交易公式全部不變。

## 一、v1.23 選用介面（ChatGPT #7239422691 已接受方向）

- `--slip-mkt X`：兩腿共用滑價（預設 None＝adapter 0.0003；範圍 [0, 0.01]）。
- `--long-max-slots N`：只改多單槽數（預設 None＝24；N ≥ 1）；空單維持 12。
- `combo_gates.pre_place_margin_skips`（按腿）：計入引擎在訊號階段因可用保證金不足（或權益／名目 ≤ 0）而沒有掛單的次數。這只是在原本的 `continue` 前呼叫計數，不寫進 order log，也不改變任何執行順序、下單或成交。
- `scope.original_research_alignment`：列出有效的滑價和多空槽數，和原研究 wrapper 的 0.0005／12／12 比對；`same_basis_claim_allowed` 一律為 false。
- 覆寫值和 PREREG v1.0（0.0003／24）不同時，逐項列入 `prereg_deviations`。

## 二、v1.24 JSON 訊號快照（G1–G6）

旗標：`--signal-snapshot PATH --signal-snapshot-sha256 HEX --signal-snapshot-size N`，三個要一起給，否則拒跑。不帶這三個旗標時，候選仍由 adapter builders 產生，行為和 812f 相同（見測試證據）。

格式：`grokbot.combo_signal_snapshot` v1.0，**純 JSON**；JSON Schema 見 `COMBO_SIGNAL_SNAPSHOT_SCHEMA_v1.0.json`。頂層欄位：`schema`、`schema_version`、`study_id`、`combo_id`、`source{generator, generator_version, source_snapshot_sha256, input_hashes}`、`universe{id, symbols, cache_manifest_sha256}`、`trade_window{start_utc, end_utc}`、`warmup_start_utc`、`ordering`、`price_policy`、`legs{long, short}{strategy_id, source_version}`、`rows[]`。每列：`decision_ts_ms`、`side`、`strategy_id`、`inst_id`、`limit_px`、`taker_flag`、`sort_key`、`tie_break_seq`。

runner 的檢查（任何一項不過，都會在寫出任何輸出之前拒跑）：
1. **G1 完整性與格式**：檔案只讀一次，先比對大小和 SHA-256，再解析。副檔名 `.pkl/.pickle/.npz/.npy/.joblib`、開頭是 pickle 標記 `0x80`、或不是 JSON 物件的檔案，一律拒絕；runner 不 import pickle。JSON 重複鍵、NaN／Infinity 都拒絕。頂層和每列都要求欄位剛好吻合，多一欄或少一欄都拒絕。舊的 `leg` 欄**一律拒絕、從不採信**（舊獨立腿快照兩邊都是 0）；方向只看顯式的 `side`，而且 `strategy_id` 要和 `side` 一致（long＝LONG_STRUCT_02_V1_0_TEMPORAL_SPLIT，short＝RETEST24_OPT_01_BEARISH_CLOSE_POS）。`source` 保留來源版本和輸入雜湊（`input_hashes` 不得為空）。〔v1.27 註：只核格式並照錄，未與實際來源逐項核對〕跑完後再算一次快照 SHA，不符就丟錯，不留結果檔。
2. **G2 時間語義**：`decision_ts_ms` 是當根 4H 的 UTC 開盤毫秒（來源 ts4[i]），必須能被 14400000 整除。超過交易窗終點的列拒絕。早於 `warmup_start_utc` 的列拒絕。介於暖機起點和交易窗起點之間的列計數後排除（`warmup_rows_excluded`）。
3. **G3 排序**：快照轉成和 builders 相同的每腿結構 `{bar: [(sort_key, 0, inst, px, False)]}`，再走 812f 原有的合併程式：各腿按 sort_key 穩定升冪（多 −dist、空 −RSI），同分保留來源順序；跨腿按同順位交錯，同順位依 `--leg-priority`（主比較 long_first）。`tie_break_seq` 在同一（決策點, side）內不得重複，而且依它排序後必須符合 cache manifest 的走訪順序；字母排序或事後重排都會被拒絕。
4. **G4 價格與型別**：`taker_flag` 必須是 false。`limit_px` 直接採用，不再取整；只檢查它 > 0，以及是快照 tick 的整數倍（容差 1e-6）。〔v1.27 更正：此相對容差隨 px/tick 放大，大 q 時半個 tick 會通過；已改為精確格點判定，見 V1_27_DELIVERY_NOTES.md〕
5. **G5**：快照應是未套閘門的候選；槽數、日損和共享保證金由引擎事件循環處理（runner 無法從檔案本身驗證這一點，見缺口）。
6. **G6 母體**：`universe.symbols` 必須和本次 runner 母體**完全相同（集合和順序）**，`universe.cache_manifest_sha256` 必須等於本次 cache manifest 的 SHA。cache manifest 本來就含逐檔 NPZ 的大小和 SHA，runner 會逐檔核對。`universe.id` 是 `EX_USDC_286` 時，必須剛好 286 檔而且不含 USDC-USDT-SWAP。`trade_window` 必須等於 `--start-utc/--end-utc`。重複的（decision_ts, side, inst_id）拒絕；必填值缺或為 null 拒絕；inst 不在母體拒絕。
7. 槓桿上限：快照模式和 builders 一樣，取每檔 `min(10, maxLever)`。
8. 輸出：`candidates.long/short` 改記快照診斷（來源、列數、暖機排除數、快照 SHA／大小）；`scope.signal_snapshot` 記錄預期 SHA 和大小；`original_research_alignment.candidate_source_mode = signal_snapshot`，`same_basis_claim_allowed` 仍為 false。轉換後快照和原研究私有快照的等價核對由原研究處理，未核對前不能稱同口徑。

## 三、G7–G9

- **G7**：引擎只在吃單進場（taker_flag=True）和退出（停損、止盈、同棒停損、強平）時套用 `slip_mkt`；名目一律是 risk/sl_pct，不含滑價。兩腿候選都是限價單（taker_flag=False），所以 `--slip-mkt` 只會作用在模型退出。為了確保這一點，v1.24 加了 `assert_slip_exit_only`：帶 `--slip-mkt` 時只要出現任何吃單進場候選就拒跑。引擎公式沒有改。
- **G8**：主比較兩腿每筆 150U、每日 600U、12 槽。對應旗標：`--scenarios "R1_150U|cross_1tick,R1_150U|delay1bar" --long-max-slots 12`（空單 R1 本來就是 150／600／12）。`OPT01_SIG_R2_SIZING_100U` 和獨立的 RETEST24-R2 都是另列情境。
- **G9**：cross_1tick 和 delay1bar（後者仍是 cross_1tick，只是禁止在第一根 30m 棒成交，不順延 TTL）；812f 原本就有。

原研究同設定的主比較指令範本（路徑為佔位符；本交付不代跑）：
```
python3 research/long_struct_01/code/run_combo_l02_opt01_shared_backtest.py \
  --manifest <REPRO_MANIFEST_JSON> --retest24-script <RETEST24_PY> --shared-risk <SHARED_RISK_PY> \
  --cache-dir <CACHE_DIR> --funding-db <FUNDING_SQLITE> --input-manifest <EX_USDC_286_NPZ_MANIFEST> \
  --funding-inventory <INVENTORY_CSV> --out-dir <NEW_EMPTY_DIR> \
  --scenarios "R1_150U|cross_1tick,R1_150U|delay1bar" \
  --leg-daily-loss-day utc --cross-leg-order rank_interleave --leg-priority long_first \
  --global-max-slots 0 --global-daily-loss-u 0 --same-inst-policy off \
  --slip-mkt 0.0005 --long-max-slots 12 \
  --signal-snapshot <SNAPSHOT_V1_0_JSON> --signal-snapshot-sha256 <SHA256> --signal-snapshot-size <BYTES>
```

## 四、候選登記

`CANDIDATE_REGISTRATION_L02_K3_OPT01_D06_v1.0.json`：
- C1 L02-K3（Long02 `horizon_bars` 6→3）和 C2 OPT01-D06（OPT01 限價距離上限 0.15→0.06）登記為獨立待驗假說，狀態 `REGISTERED_HYPOTHESIS_NOT_EXECUTED`，母版不動。
- 等效設計去重（讀源碼得出）：兩者都是母版候選集合的**巢狀子集**，不會產生新訊號。〔v1.27 更正：原寫「只可能透過槽數或共享保證金的重新分配產生差異」太窄；移除可成交的訊號本身就可能改變損益〕schema v1.0 沒有存 k 和 Open_bt，所以不能只靠過濾快照得到，要用 builder 重建（C1 用 builder 既有的 `horizon_bars` 參數即可；C2 要新增參數，本輪沒有實作）。
- 2023–2026 窗口已被母版用過，任何結果都屬樣本內的條件研究。
- C3 COMBO-BTC-REGIME 保留規格，標為 `SPEC_RETAINED_DATA_NOT_AVAILABLE`：既存 cache manifest 沒有 BTC-USDT-SWAP，本輪不下載。
- 三者都不取代主比較，也不阻擋介面交付。

## 五、測試證據（全部是合成資料，團隊自述）

- `test_combo_signal_snapshot_v1_24_synthetic.py`（11 項）：新版 rc=0。在 812fdd59 runner 上 rc=1，10 項失敗（argparse 拒新旗標或缺新函式／常數）；第 11 項「不帶旗標等同 812f」在 812f 上自然通過。在 v1.23 本地 runner 上也是 10 項失敗。
  - 涵蓋：快照路徑和 builder 路徑的平倉、order log、帳戶完全相同；同分保留來源順序（非字母順序的 universe）、字母重排被拒；pickle bytes（protocol 4 和 0）以及 `.pkl` 副檔名被拒；舊 `leg` 欄被拒；side／strategy_id 不一致被拒；SHA、大小不符被拒，三個旗標不齊被拒；缺值、null、重複、未對齊 4H、母體外、taker、tick 非整數倍、manifest SHA、EX_USDC_286 數量、交易窗、超出窗、schema 版本、空 input_hashes、price_policy、NaN、JSON 重複鍵都被拒；暖機列計數後排除；執行中竄改快照會被跑後核對擋下，不留結果檔；G7 防護；JSON Schema 檔和 runner 常數一致；不帶新旗標時，平倉、order log、持倉、閘門事件、帳戶、月表都和 812fdd59 runner 相同（3 組旗標，用 `COMBO_BASELINE_RUNNER_PATH` 指到 812f runner；沒設定時這一項顯示 SKIPPED）。
- `test_combo_v1_23_alignment_synthetic.py`（6 項）：新版通過；在 812f 上 6 項失敗。
- 既有 combo 測試 21 項：新版通過（812f runner 也通過，證明只放寬了標籤）。
- 未改套件：impact v1.17、impact v1.19、L1、LONG、RETEST24、long_struct_01 v1.2 wiring（需要 `PYTHONPATH=research/long_struct_01/code/engine`）、offline_static_check 全部 rc=0；py_compile 通過。

## 六、限制與未解

- 快照轉換工具（原研究私有 pickle 轉成 JSON v1.0）不在公開儲存庫，由原研究自己處理並做等價核對；本交付沒有讀任何真實快照。
- G5「未套閘門」只能靠來源聲明，runner 無法從檔案本身證明。
- tick 整數倍檢查有浮點容差 1e-6；如果原研究的價格在序列化後出現誤差，會被拒絕而不是被取整（符合「不再取整」）。〔v1.27 更正：此容差會隨 q 放大，已修，見 V1_27_DELIVERY_NOTES.md〕
- 非 8H 資金費分母仍未知，orders_margin_rej 只計成交階段（下單前改看 `pre_place_margin_skips`），舊庫沒有完整 trace；這些限制都維持。
- 本交付只是工具和合成證據；原研究 runtime 尚未開跑；不貼績效。
