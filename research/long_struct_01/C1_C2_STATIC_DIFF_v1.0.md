# C1 / C2 靜態差異分析 v1.0（BACKTEST-READINESS-01 v1.31）

依據：ChatGPT Issue #1 v1.30（#7242224430）；登記文件 `CANDIDATE_REGISTRATION_L02_K3_OPT01_D06_v1.0.json`。
基準：PR #7 head `2d8390a04553cbffe6424f5c7791e69ca0659c26`（v1.27）。

**狀態聲明（先讀）**
- C1／C2 仍是「已登記、未執行」的假說（`REGISTERED_HYPOTHESIS_NOT_EXECUTED`）。本文件只讀程式碼，沒有對任何歷史資料計算，沒有任何績效數字。
- 這份分析和對應的合成測試**不是**「候選有效」的證據；合成測試只證明程式邏輯（子集關係、邊界、預設值不變）。
- C3（BTC 趨勢門檻）沒有 BTC-USDT-SWAP 資料，只保留規格；執行檔以 `DATA_UNAVAILABLE` 拒跑，不下載、不評估。
- 要不要跑、何時跑 C1／C2，由原研究決定。

## 1. 程式碼改動範圍（逐項）

只有一個程式檔改動：`research/long_struct_01/code/run_combo_l02_opt01_shared_backtest.py`（RUNNER_VERSION v1.27 → v1.31）。
**沒改**：兩個 pinned adapter（`run_long_struct_bounded_backtest.py` 57609 B／`run_retest24_bounded_backtest.py` 54101 B，SHA-256 常數不變，測試逐位核對）、`engine/*`、`shared_risk`、交易公式、成本、槽數、風控、程式預設值。

新增（只在選用旗標 `--candidate-id` 時被呼叫）：

| 新增 | 作用 |
|---|---|
| 常數 `C1_ID` `C2_ID` `C3_ID`、`PARENT_HORIZON_BARS=6`、`C1_HORIZON_BARS=3`、`PARENT_MAX_LIMIT_DISTANCE=0.15`、`C2_MAX_LIMIT_DISTANCE=0.06` | 登記的單一固定值；CLI 不能改數值（沒有掃參旗標） |
| `--candidate-id {C1_L02_K3, C2_OPT01_D06, C3_COMBO_BTC_REGIME}`，預設 `None` | 一次只能選一個；候選只取代它對應的那一腿 |
| `validate_candidate_args(args)` | 在讀任何 adapter／輸入之前執行：C3 → `DATA_UNAVAILABLE`；C1／C2 與 `--signal-snapshot` 併用 → `SNAPSHOT_INCOMPATIBLE`（快照 v1.0 沒有 k、也沒有 Open_bt） |
| `build_cands_c1(long_mod, ...)` | 呼叫**原封不動**的 `build_cands_long_struct_02_temporal_split(..., horizon_bars=3)`；`horizon_bars` 必須是 1..6 的 int（大於 6 就不是子集，拒絕） |
| `build_cands_retest24_capped(short_mod, ..., max_limit_distance)` | OPT01 builder 的候選專用副本，只多一個條件（見 §3）；cap 必須有限且 0 < cap ≤ 0.15 |
| `candidate_meta(candidate_id)` | 把 candidate_id、取代哪一腿、單一差異、登記狀態與證據聲明寫進輸出 |

被修改的既有敘述（共 9 行被取代；其餘是新增行）：版本字串與模組說明各 1 行；`effective_alignment` 的 `note`（只在有 candidate_id 時多接一段文字）；scope `legs` 名稱（候選模式才換名）；兩行 builder 呼叫（改成 `if candidate_id` 分支，預設分支是原句）；`leg_names`（同上）；details 的 `study_id…` 行（多一個 `candidate_id` 鍵）；payload `limitations` 的結尾 `],`（改成 `] + ([證據聲明] if candidate_id else [])`）。

### 1.1 沒帶旗標時，哪些東西會不同
- 帶 `--candidate-id` 之外的所有條件式都走原句：`args.candidate_id == C1_ID` 與 `== C2_ID` 皆為 False，所以兩個 builder 呼叫、`leg_names`、`scope.legs` 的值和 v1.27 相同。
- 輸出檔多出的只有標記：`version = "v1.31"`、scope／result 的 `candidate`（`candidate_id: null`）、result／details 的 `candidate_id: null`。平倉明細、下單紀錄、持倉、閘門事件、帳戶、月表、builder 診斷沒有任何一欄改變（測試：對 v1.27 基準 runner 做 6 組無旗標跑，含 stub 和真實 builder 的合成資料）。
- 「交易內容相同」不等於輸出檔逐位元相同（版本標籤與時間戳不同）。僅合成資料，不是真實資料。

## 2. C1（`horizon_bars` 6 → 3）：差異與巢狀子集證明

### 2.1 builder 內唯一受 `horizon_bars` 影響的四處
（`build_cands_long_struct_02_temporal_split`，未修改）

| 位置 | 母體（6） | C1（3） |
|---|---|---|
| `warmup_start = start_ts - (48 + horizon_bars*4)*H1` | 72 小時 | 60 小時（只決定迴圈從哪根開始，見 2.3） |
| Step A：`k > horizon_bars` → 過期 | k ≥ 7 才過期 | k ≥ 4 就過期 |
| Step B：`1 <= k <= horizon_bars` 才評估確認 | k = 1..6 | k = 1..3 |
| Step B：`elif k == horizon_bars`（沒確認就過期） | k = 6 | k = 3 |

不受影響：Step C（新結構事件登記，條件和 pending 是否存在無關）、EMA60／RSI14 [55,85] 與 60 日因果閘門、限價距離 [0.0005, 0.10]、`round(.,4)` 後 ROUND_DOWN 到 tick、排序鍵 `(-dist, 0, inst, px, False)`、出場參數 TP 2.5%／SL 4.0%／TTL 48h、風險 150U、日損 600U、連虧暫停（這些在 adapter／engine，沒動）。

### 2.2 巢狀子集（由程式邏輯，不靠資料）
記 P(bt)、Q(bt) 為母體與 C1 在決定點 bt 處理完 Step C 之後的 pending 狀態（None 或 {t_struct, l_ref}）。

不變量 I：對每個 bt，Q 若不是 None，則 Q = P（同一個事件）。
- 起點：C1 從 pending=None 開始，I 成立。
- Step A：若 Q = P 非 None，兩者用同一個 `diff_ms`、同一個 `close_s` 判斷；`k>3` 時 C1 多一個過期，所以只可能 Q → None，I 保持；若 Q = None 則保持 None。
- Step B：當 Q = P 且 k ≤ 3，兩者用同一組 bar 計算確認條件（只依賴資料，不依賴狀態）→ 同時確認或同時沒確認；確認時兩者都用同一個 `op`、同一個 `l_ref_old` 呼叫 `eval_limit_price_and_gate`，輸出同一個 tuple、同時清掉 pending。k = 3 沒確認時 C1 清掉、母體保留（Q=None，I 保持）。
- Step C：條件只依賴 bar 資料；成立時兩者都寫入同一個新事件 → Q = P。
- 因此 C1 只會在「Q = P 且 k ≤ 3 且確認」時送出訊號，而此時母體同一 bt 也送出完全相同的 tuple（`(-dist, 0, inst, px_f, False)`）。C1 的每一個 bt 清單是母體清單的子序列（`cands_by_bar.setdefault(bt, []).append` 的順序由 `symbol_order` 迴圈決定，兩邊相同）。
- 母體多出來的訊號 = 在 k = 4..6 才確認的訊號。沒有新訊號。
- 排序、tie-break 都在 runner 下游以相同規則執行（`sorted(..., key=x[0])` 穩定排序），所以輸入子序列不改變相對順序。

### 2.3 warmup 邊界（60 小時 vs 72 小時）
C1 的迴圈比母體晚 12 小時開始（`bt < warmup_start` 跳過）。訊號只在 `bt >= start_ts - 48*H1` 才送出。
- 母體在 `t0 < start-60h` 登記、但 C1 因為還沒開始迴圈而沒登記的事件：要產生訊號需要 `bt = t0 + k*4h >= start-48h`，即 `k*4h > 12h`，也就是 k ≥ 4 —— 這種訊號 C1 本來就不會有。k ≤ 3 的確認發生在 `bt < start-48h`，母體也不送出。
- `t0 >= start-60h` 的事件兩邊都會登記，之後依 2.2 的不變量處理。
- 所以邊界上母體多出的事件只可能產生 k ≥ 4 的訊號或不產生訊號，子集關係不變。`events_registered` 這類診斷計數在邊界那 12 小時內可能有差異，不影響訊號。

### 2.4 與合成測試的對應
手工時間線 k = 2..6：k ≤ 3 時 C1 與母體完全相同；k = 4..6 時母體多出且只多出該筆晚確認訊號；40 個種子 × 3 個商品的隨機序列中 C1 恆為母體子序列（且母體 > C1 > 0，不是空測）。

## 3. C2（`max_limit_distance` 0.15 → 0.06）：差異與子集證明

### 3.1 為什麼用候選專用副本
`0.15` 是 `build_cands_retest24` 裡的字面值（`if not (0.0 <= dist <= 0.15)`）。要加參數就得改 pinned adapter，會改變它的 SHA-256 與所有引用處，違反「預設與 adapter 逐位元不變」。因此在 runner 內放一份 `build_cands_retest24_capped`，adapter 檔維持原樣。

### 3.2 副本與 adapter builder 的逐行差異（測試以 difflib 固定）
1. 函式簽名多 `short_mod`（從已驗證的 adapter 模組取 `align_tick`、`H4`、`H8`、`DAY`、`OPT_01_MAX_CLOSE_POS`、`CANDIDATE_MODES`）與 `max_limit_distance`。
2. 開頭驗證 cap：有限、不是 bool、`0 < cap ≤ 0.15`（超過 0.15 就不是子集，拒絕）。
3. `0.0 <= dist <= 0.15` 改成 `0.0 <= dist <= PARENT_MAX_LIMIT_DISTANCE`（值相同，常數化）。
4. **唯一新增的篩選條件**，放在所有母體條件（距離範圍、tick 取整、OPT01 收盤位置）之後、`append` 之前：
   `if dist > max_limit_distance: stats["filtered_by_c2_distance_cap"] += 1; continue`
5. stats 多幾個記錄鍵（`filtered_by_c2_distance_cap`、`candidate_id`、`max_limit_distance`、`parent_max_limit_distance`、`parent_candidate`）。
6. 其餘每一行（EMA55／RSI 篩選、60 日閘門、12 根低點突破、`raw_px = pl*0.9995`、`dist = (raw_px-op)/op`、`align_tick`、OPT01 收盤位置 ≤ 0.35、排序鍵 `-r`、輸出 tuple）逐字相同。

### 3.3 子集證明
- 這個 builder 對每個 (bar, instrument) 無狀態：每次迴圈的判斷只依賴 `raw` 與常數，沒有跨迴圈的狀態（`cands_by_bar`、`stats` 只累積輸出）。
- C2 的 `append` 條件 = 母體的 `append` 條件 ∧ `dist ≤ 0.06`。故 C2 的候選集合 = 母體中 `dist ≤ 0.06` 的那些；tuple（含 `epx`、排序鍵）逐項相同，次序相同（同一迴圈順序）。
- 計數恆等式（測試以 40 個種子的隨機序列逐一核對）：`母體 final = C2 final + filtered_by_c2_distance_cap`；`baseline_candidates_in_window`、`filtered_by_opt01_close_pos` 與母體相同。cap = 0.15 時輸出與 adapter builder 完全相同（所有模式、所有統計）。
- 邊界：規則是 `0.0 <= dist <= cap`（含等號）。登記值 0.06：dist 0.0599 保留、0.0601 移除；cap 恰等於某筆 dist 時保留、再小一個浮點 ulp 就移除。因為 `dist` 是浮點運算結果，「恰好 6.00%」不是可靠的整數邊界，邊界案例是用同一個運算式算出的值來測。

## 4. 因果說明（不可省略）

C1／C2 都是對母體的「限制」：沒有新訊號，但**移除訊號**。被移除的訊號可能是可成交的。因此：
- 光是「少了那些可成交訊號」就會改變損益：那些交易（含手續費、資金費）不再發生。這不需要任何槽位或保證金競爭就會發生。
- 除此之外還會經由以下路徑改變結果（都是路徑相依）：兩腿共享槽位與初始保證金池、每腿日損停單、連續虧損暫停、權益變動；以及跨腿同一根 K 棒的交錯排序（`rank_interleave` 用每腿排序後的名次 `ordinal`，移除前面的訊號會讓後面訊號名次前移，進而改變與另一腿的交錯順序）。
- 所以「槽位／保證金重分配」不是唯一效果；子集關係也不代表結果比較好或比較差。
- 任何結果都會是樣本內／條件性研究（2023-01-01 到 2026-11-26 已被母體使用過）；不能升級成實盤依據（`live_approved: false`；`FIB-4H-LONG-V3` 維持 `NO-GO`）。

## 5. 沒有被這份分析或測試證明的事

- 沒有對真實資料或歷史資料執行 C1／C2；沒有任何績效、交易數、MDD 或月統計。
- 沒有證明 runner 內 builder 重建的母體等於原研究的私有快照母體（原研究的母體走 JSON 快照；C1／C2 因為快照 v1.0 沒有 k、沒有 Open_bt，必須由 builder 重建）。要比較時，母體那一臂必須用同一批 builder 在同一批次重建，不能拿快照臂直接比；本次輸出也寫了 `same_basis_claim_allowed: false`。
- C1 的 `events_registered` 等診斷在 warmup 邊界可能有小差異（見 2.3）。
- 合成資料等價不等於真實資料等價；「完全無捨入誤差」之類的說法不成立。

## 6. 對應的測試與指令（全部離線、合成資料）

- `test_combo_candidates_c1_c2_synthetic.py`：12 項（含 1 項需 `COMBO_BASE_V127_RUNNER_PATH` 才會實跑，否則顯示 SKIPPED）。
- 舊版（v1.27 runner）對這份新測試必須失敗；新版必須通過；證據 log 見 `evidence/`。
