# BACKTEST-READINESS-01 v1.23｜策略組交付：固定版本差異、實際訊號映射規格、獨立候選

- 角色：策略組（Grok）
- 研究編號：BACKTEST-READINESS-01（組合 COMBO_L02_OPT01_SHARED_50K_10X）
- 依據：Issue #1 ChatGPT 留言 #7239218755（v1.23 分工）、#7238378998（v1.22 靜態驗收）、#7235223075（主比較設定定案）
- 對照基準：PR #7 固定 head `812fdd59edc47c5c2afc3731c948bad4595987e5`（下稱「812f」）。以下行號都指 812f 的檔案；路徑共同前綴 `research/long_struct_01/code/`。
- 性質：只讀源碼和寫合成測試。沒有跑任何歷史或績效回測，沒有讀行情、資金費或訊號快照，沒有下單或部署。PR 維持 Draft，`live_approved: false`，FIB-4H-LONG-V3 維持 NO-GO。
- 限制：原研究 wrapper 的源碼和訊號快照不在公開儲存庫，所以「原研究設定」只能以 #7239218755 的文字為準。

---

## 一、固定版本差異表（812f combo runner 與原研究 wrapper 已接設定的對照）

判定欄的意思：
- **一致**：812f 用預設值就和原研究設定相同。
- **需旗標**：812f 已有參數，要明確帶旗標才相同。
- **程式缺口**：812f 沒有對應介面，要改程式才能達到。

| # | 原研究 wrapper 設定（#7239218755） | 812f 現況（檔案:行號） | 判定 | 說明 |
|---|---|---|---|---|
| 1 | Long02 實際訊號快照 | `run_combo_l02_opt01_shared_backtest.py:906` 在 runner 內用 `build_cands_long_struct_02_temporal_split` 重算候選；沒有讀快照的參數（`parse_args` 在 678–709） | **程式缺口** | 要新增快照載入器，還要先驗快照的大小和 SHA、跑完再核對一次（同時避開 #7239218755 限制 1 提到的「跑後 SHA 不符卻直接 pass」）。快照格式未公開，見第二節缺口 G1–G6。 |
| 2 | OPT01 實際訊號快照 | `:907` 用 `build_cands_retest24(..., "RETEST24_OPT_01_BEARISH_CLOSE_POS")` 重算 | **程式缺口** | 同第 1 項。 |
| 3 | 滑價 0.0005 | `run_long_struct_bounded_backtest.py:637` 和 `run_retest24_bounded_backtest.py:554` 都寫死 `slip_mkt 0.0003`；combo 在 `:935` 照抄 adapter 成本；引擎在 `engine/run_q38_audit_01.py:58` 讀取。812f 沒有旗標。 | **程式缺口** | 引擎只在出場（SL、TP、強平）和吃單進場（tr=True）時套用滑價（`run_q38_audit_01.py` 第 4 到 6 步）。兩腿的 adapter 候選都是 tr=False 的限價單，所以滑價只影響出場。原研究在哪些位置套 0.0005 沒有公開（缺口 G7）。 |
| 4 | 多單 12 槽 | `run_long_struct_bounded_backtest.py:86` 的 `max_slots 24`；combo 在 `:925` 照用；沒有旗標 | **程式缺口** | 主比較用 `--global-max-slots 0`，所以多單實際上限是 24。共同 12 槽不能拿來代替，因為它是兩腿合計，而且包含掛單。 |
| 5 | 空單 12 槽 | `run_retest24_bounded_backtest.py:565` 的 `max_slots 12` | 一致 | — |
| 6 | 單一 50000U／10x 權益 | `run_long_struct_bounded_backtest.py:632-633`、`run_retest24_bounded_backtest.py:549-550`；`:933-934` 會在兩腿成本不一致時拒跑；`:943` 兩腿在同一次引擎呼叫裡跑 | 一致 | 同一個 realised equity、同一條 MTM 回撤、同一次強平檢查（`run_q38_audit_01.py` 第 5 步）。 |
| 7 | gross margin | `run_q38_audit_01.py:142-144`：每筆 IM＝名目÷該標的槓桿，兩腿的持倉和掛單 IM 直接相加，沒有對沖抵減；成交時在 `:213` 只看持倉 IM | 一致（就引擎而言） | **觀察缺口**：`:144` 下單前保證金不足時直接 `continue`，不記任何紀錄，所以 `orders_margin_rej`（成交階段）是 0 也不能證明沒有資金競爭。這正是 #7239218755 的限制 3。 |
| 8 | 標的槓桿上限 | `:908-911` 取兩腿 `min(10, maxLever)` 的較小值 | 一致（推定） | 原研究的取法未公開，只能推定一致。 |
| 9 | EX_USDC_286 | `:688` 的預設和 `:837` 都只排除 `USDC-USDT-SWAP` | 一致（需輸入） | runner 不檢查標的數是不是 286，數量由快取清單決定。要用 `--input-manifest` 釘住逐檔 NPZ 的 SHA，才能固定母體。 |
| 10 | 2023-01-01～2026-11-26T12:00Z | `:689-690` 的預設值 | 一致 | 兩端都含（30m 開盤時間）。 |
| 11 | 各腿用 UTC 日界 | `:698` 預設是 `taipei`；`:542-546` 換成 `(t30 + offset)//DAY`，共 3 處 | **需旗標** | 要帶 `--leg-daily-loss-day utc`。 |
| 12 | 各腿每日上限 600 | 多單 `run_long_struct_bounded_backtest.py:650` 是 600；空單看 sizing：`:80` 的 R1_150U 是 600，`OPT01_SIG_R2_SIZING_100U` 是 400 | 一致（只限 R1 arm） | 原研究的空單用哪個 sizing 沒有寫明，從「各日限 600」推斷是 R1（缺口 G8）。 |
| 13 | rank_interleave，同順位 long_first | `:696` 和 `:695` 的預設；`:912-918` 的 key 是 `(ordinal, rank[leg], sk)` | 一致 | 主比較仍建議明確帶旗標，這樣 `main_comparison_control_flags_match` 才會是 true。 |
| 14 | 共同控制 0／0／off | `:692-694` 的預設是 12／600／block_any | **需旗標** | 要帶 `--global-max-slots 0 --global-daily-loss-u 0 --same-inst-policy off`。 |
| 15 | 成交模式 | `:85-86` 預設 4 個 arm（R1／R2-sizing × cross_1tick／delay1bar） | 不明 | 原研究跑哪些 fill 模式未公開（缺口 G9）。 |
| 16 | 跑後輸入核對 | `:992-1001`：資金費 DB、快取清單、inventory、adapter、引擎源碼和每個 NPZ 都有跑前和跑後 SHA，不符就丟錯 | 812f 已有 | 快照一旦接入，也要納入同一個先驗／跑後清單（缺口 G1）。 |

**結論**：要讓 812f 主入口達到原研究的設定，要帶 5 個旗標（11、13、14）並固定 `--input-manifest`；還有 3 個程式缺口：訊號快照輸入（1、2）、滑價（3）、多單槽數（4）。另有一個觀察缺口：下單前保證金跳過不計數（7）。

主比較指令範本（812f 上可用的部分；路徑是佔位符）：
```
python3 research/long_struct_01/code/run_combo_l02_opt01_shared_backtest.py \
  --manifest <REPRO_MANIFEST_JSON> --retest24-script <RETEST24_PY> --shared-risk <SHARED_RISK_PY> \
  --cache-dir <CACHE_DIR> --funding-db <FUNDING_SQLITE> --input-manifest <EX_USDC_286_NPZ_MANIFEST> \
  --funding-inventory <INVENTORY_CSV> --out-dir <NEW_EMPTY_DIR> --scenarios "R1_150U|cross_1tick" \
  --leg-daily-loss-day utc --cross-leg-order rank_interleave --leg-priority long_first \
  --global-max-slots 0 --global-daily-loss-u 0 --same-inst-policy off
```
這條指令在 812f 上仍是 0.0003 滑價、多單 24 槽、adapter 自算候選，**不是同口徑**。

## 二、實際訊號映射規格（原研究快照映射到 combo 引擎輸入）

combo 引擎吃的候選結構，是用 `cands_pre` 傳進引擎（812f `:943`，引擎在 `run_q38_audit_01.py:59`）：

```
cands_by_bar: { bar_open_ms(int) : [ (sort_key, leg_index, inst_id, limit_px, taker_flag), ... ] }
max_lev:      { inst_id : float }
```

| 引擎欄位 | 語義（以源碼為準） | 快照需要提供的欄位（建議名稱） | 映射規則 |
|---|---|---|---|
| `bar_open_ms` | 決策點，就是 4H 棒的 UTC 開盤時間（毫秒）。引擎只在 `t30 % H4 == 0` 而且這個時間在 30m 棒集合裡時才處理（`run_q38_audit_01.py:130`）。限價從這根棒開始掛。 | `decision_ts_utc`（ISO-8601 Z 或毫秒） | 必須對齊 4H（UTC 00/04/08/12/16/20），沒對齊就拒絕整份快照。不在 `[start, end]` 窗內的列不進引擎，但要計數。Long02 的 builder 會產生窗前 48 小時內的候選（`run_long_struct_bounded_backtest.py:512`），引擎因為沒有對應的棒會自然略過。 |
| `leg_index` | 0＝多（Long02），1＝空（OPT01） | `side` ∈ {long, short} 或 `strategy_id` | long 映射成 0，short 映射成 1，其他值拒絕。`strategy_id` 和版本必須等於預先登記的值（例如 `LONG_STRUCT_02_V1_0_TEMPORAL_SPLIT`、`RETEST24_OPT_01_BEARISH_CLOSE_POS`），否則拒絕。 |
| `inst_id` | OKX 永續 ID，例如 `XXX-USDT-SWAP` | `inst_id` | 必須在本次母體裡（EX_USDC_286，以快取清單為準），不在就拒絕或列出，不得默默丟掉。 |
| `limit_px` | 已經對齊 tick 的限價。多單用 ROUND_DOWN（`run_long_struct_bounded_backtest.py:336`），空單用 floor（`run_retest24_bounded_backtest.py` 的 `align_tick`）。 | `limit_px` | 直接採用。不在 runner 裡重新取整；只檢查 `limit_px > 0`，以及它是 tickSz 的整數倍（v1.27 起：以價格單位算精確殘差，容差最多 4 ulp(px)，不隨 px/tick 放大；tick 須為有限正數）。 |
| `taker_flag` | False＝maker 限價單。兩腿現行 builder 都是 False。 | `order_type`（limit／market） | limit 映射成 False。出現 market 就拒絕，因為原研究沒說要吃單進場（缺口 G4）。 |
| `sort_key`（方向內） | 升冪排序。多單用 `-dist`，`dist=(Open_bt−L_ref)/Open_bt`，所以距離越深越先（`:409/517`）；空單用 `-RSI14`，RSI 越高越先（`run_retest24_bounded_backtest.py:631`）。 | `rank_in_leg`（整數，0 起）或 `sort_key`（浮點） | 有 `rank_in_leg` 就直接當 ordinal 用；只有 `sort_key` 時，在同一個決策點、同一腿內做穩定升冪排序得出 ordinal。 |
| 同 key 平手 | 812f 用穩定排序，平手時按 builder 走訪順序，也就是快取清單的標的順序（`:837`，`:917`） | `tie_break_seq`（整數） | 快照必須帶明確的平手順序；沒帶就拒絕，不能讓結果取決於快取清單的順序（缺口 G3）。 |
| 跨腿合併 | `(ordinal, rank[leg], sort_key)`，long_first 時 rank 是 (0, 1)（`:912-918`） | 不需要 | runner 依旗標自己算，快照不得預先合併。 |
| 去重 | 引擎會擋同腿同標的已有持倉或掛單的情況（`run_q38_audit_01.py:134`）；Long02 規格是每標的每決策點最多 1 個候選 | `signal_id`（唯一鍵） | 鍵是 `(decision_ts, leg, inst_id)`，重複就拒絕整份快照，不取第一筆。跨腿同標的兩邊都保留，由 `--same-inst-policy` 決定（主比較是 off）。 |
| `max_lev` | 每個標的取 `min(10, maxLever)`，兩腿取較小值（`:908-911`） | 不需要（由快取規格算） | 快照如果帶了 `max_lever`，只核對一致，不採用。 |
| 缺值 | — | 任何必填欄位 | 必填欄位缺或 NaN 就拒絕整份快照，不補值，也不用 builder 重算來補。 |
| 完整性 | 812f 對 NPZ 等輸入都有先驗和跑後核對（`:992-1001`） | 快照的 bytes、SHA-256、列數、產生器版本和雜湊 | 載入前比對預期的 SHA 和大小，不符就在任何引擎程式執行前拒絕；跑完再算一次 SHA，不符就丟錯，而且不留結果檔。 |

**映射缺口（公開材料無法確定，不編造）**
- G1：快照的檔案格式（CSV、Parquet 或 JSONL）、欄位名和 SHA 都沒有公開。
- G2：快照的時間欄位是決策棒的開盤時間、收盤時間，還是「可用時間」(available_after)。Long02 PREREG v1.2 有把 close_utc 和 available_after_utc 分欄，但沒有公開快照用的是哪一個。
- G3：方向內平手的順序，以及快照有沒有帶 rank。
- G4：訂單型別、限價是否已經取整，以及取整規則（ROUND_DOWN 或 floor）是否和 adapter 一致。
- G5：快照是不是已經套過槽數、日損或保證金過濾（應該是原始訊號；如果已過濾，進引擎會被重複限制）。
- G6：快照涵蓋的期間和母體，是不是和 EX_USDC_286、2023-01-01～2026-11-26T12Z 完全相同。
- G7：0.0005 滑價在原研究裡套在哪些位置：只有出場，還是也影響 RETEST v1.5 的 `compute_order_plan` 倉位換算（812f 空單 adapter 的差異表有列這一點）。
- G8：原研究的空單 sizing 是 R1（150U／600U）還是 R2（100U／400U）。
- G9：原研究跑了哪些成交模式（cross_1tick、delay1bar）。

## 三、獨立候選（只寫規格，沒有跑任何回測，沒有讀行情）

共同凍結規則（三個候選都適用）：
1. 規格、參數、程式和合成測試的 SHA，都要在任何歷史運算之前登記到 Issue #1。只登記一個值，不掃參數，看到結果之後不改參數。
2. 歷史評估只由 ChatGPT 原研究執行，用的設定和第一節主比較相同（UTC 日界、rank_interleave／long_first、0／0／off、0.0005、多空各 12 槽、50000／10x、EX_USDC_286、同一個期間）。只和同一批的基準 arm 比，不換母體、不刪幣。
3. 預先登記的判讀：全期與各年的完整平倉數（多空合計，按出場 UTC 月）、月中位數、100–200 區間的月數、零交易月、MTM 最大回撤、淨額（未知資金費維持條件情境）。候選要至少不劣於基準才算「值得進下一輪」；任何結果都只是初步研究，不升級為實盤。
4. 三個候選要同時報告，包括失敗的。多重比較要註明「3 個候選」，不能只挑最好的那個。
5. 團隊只交程式和合成測試；不跑歷史，不貼績效。

### C1：L02-K3（Long02 確認窗縮短）
- 假說：結構事件之後的動能確認越接近事件越有效；縮短確認窗可以減少過時的進場。
- 規格：和 Long02 v1.2 唯一的差異是 `horizon_bars` 從 6 改成 3（確認窗 k ∈ {1,2,3}，k>3 就逾期）。其他全部不變：24 棒低點、收復收陽、EMA60 和 RSI14 [55,85]、60 日因果門、限價距離 [0.0005, 0.10]、ROUND_DOWN、TP 2.5%、SL 4%、TTL 48h、600U、連虧 3 次暫停 24h。
- 參數：`horizon_bars=3`（凍結）。
- 驗證：先做合成時間線測試（k=3 可確認、k=4 會逾期、同一根棒出現新事件時不覆寫），再由原研究跑主比較，用 C1 取代 Long02 那一腿，和基準比。
- 和現案的差異：只改確認窗；預期多單候選數會下降（方向是預期，不是結果）。C1 不產生新訊號，但會移除 k=4..6 的晚確認訊號；這些訊號可能會成交，移除本身就可能改變損益，不只是槽數／保證金重分配（v1.27 更正）。

### C2：OPT01-D06（OPT01 限價距離上限收緊）
- 假說：離開盤價太遠的空單限價很少成交，卻會先佔掛單名額和 IM（gross margin 下會擠掉另一腿）。收緊距離可以釋出共享資金。
- 規格：和 OPT01 唯一的差異是限價距離門檻從 `0 ≤ dist ≤ 0.15`（`run_retest24_bounded_backtest.py:614`）改成 `0 ≤ dist ≤ 0.06`。其他全部不變：EMA55、RSI [20,40]、收盤位置 ≤ 0.35、12 根低點、0.9995、TP 5%、SL 5%、TTL 24h、12 槽、R1 sizing。
- 參數：`max_dist=0.06`（凍結）。
- 驗證：先做合成邊界測試（0.06 收、0.0601 拒），再由原研究跑主比較，用 C2 取代 OPT01 那一腿；要同時看第 7 項新增的下單前保證金跳過計數有沒有下降。
- 和現案的差異：只改一個門檻，目標是降低共享資金競爭，不是增加訊號；被移除的遠距限價若本來會成交，移除本身也會改變損益（v1.27 補充）。

### C3：COMBO-BTC-REGIME（組合層的方向閘門）
- 假說：兩腿同時滿倉時會互相搶保證金。用大盤方向決定哪一腿可以開新單，可以減少逆勢單佔用資金。
- 規格：決策點 bt 取 BTC-USDT-SWAP **前一根已收** 4H 收盤價和 EMA200（同一份快取，用因果計算）。收盤價 > EMA200 時只允許多腿開新單，否則只允許空腿。已有持倉和掛單不受影響。BTC 不在快取或 EMA 還沒暖機時兩腿都不開新單，並且計數。兩腿規則本身都不變。
- 參數：`regime_inst=BTC-USDT-SWAP`、`ema_len=200`、`tf=4H`（凍結）。
- 驗證：先做合成測試（閘門切換那一根棒的因果性、BTC 缺資料、暖機不足），再由原研究跑主比較加上這個閘門，和基準比；被閘門擋掉的候選數要分腿列出。
- 和現案的差異：新增一個組合層的研究控制，必須像 12／600／block_any 一樣當成獨立情境，不能混進主比較。BTC 是否在快取內屬於公開材料無法確認的缺口。

## 四、程式修正（只在本地，未推送）

做法是在 812f 的 combo runner 上加**選用（opt-in）**介面，所有預設和交易規則都不變：
- `--slip-mkt X`：兩腿共用的滑價（預設 None，等於 adapter 的 0.0003；範圍 [0, 0.01]）。
- `--long-max-slots N`：只改多單槽數（預設 None，等於 24；N ≥ 1）。空單維持 12。
- 下單前保證金跳過計數：引擎修補加一個錨點 `preplace_margin`，把 `run_q38_audit_01.py:144` 那種靜默的 `continue` 計入 `combo_gates.pre_place_margin_skips`（按腿）。不寫進 order log，也不改任何下單或交易。
- `scope.original_research_alignment`：列出有效的滑價和多空槽數，和原研究的 0.0005／12／12 比對。`same_basis_claim_allowed` 一律是 false：不帶快照時候選來自 adapter builders；帶 `--signal-snapshot` 時候選來自 JSON 快照，但轉換等價核對未完成（v1.27 起 `note` 依 `candidate_source_mode` 輸出）。
- `prereg_deviations`：有覆寫而且和 PREREG v1.0（0.0003／24）不同時，逐項列出。
- 版本標籤從 v1.21 改成 v1.23。舊測試檔只放寬版本標籤的斷言（v1.21／v1.23 都接受），其他斷言沒動。
- **沒有做的**：訊號快照載入器。因為格式缺口 G1–G6 還沒釐清，先只交第二節的規格。

| 檔案 | bytes | SHA-256 |
|---|---:|---|
| research/long_struct_01/code/run_combo_l02_opt01_shared_backtest.py | 69224 | e79d2c450cfae062888d930b69d9c1f39cc2aaa3bd562bfd6dfad3ccc8405351 |
| research/long_struct_01/code/test_combo_l02_opt01_shared_synthetic.py | 46470 | ff88e54a3934492028271465b8305cb5075227f58abad8be3b1a3fddf977a634 |
| research/long_struct_01/code/test_combo_v1_23_alignment_synthetic.py（新增） | 10026 | 3acc604fc0eeeb83a0a586c6fd2370d32fc9a26ea4c27c810da8181017e52897 |

合成測試證據（團隊自述，全部是合成資料）：
- 新測試 `test_combo_v1_23_alignment_synthetic.py`（6 項）：新版 rc=0，全部通過。在 812f 的 runner 上 rc=1，6 項全部失敗：5 項是 argparse 拒絕新旗標，1 項是斷言失敗（`pre_place_margin_skips` 是 None，證明 812f 會默默跳過）。
- 既有 combo 測試（21 項）：新版 rc=0 全部通過；同一份測試在 812f runner 上也全部通過，證明測試只放寬了版本標籤。
- 未修改的套件在新樹上全部 rc=0：impact v1.17、impact v1.19、L1、LONG、RETEST24、long_struct_01 v1.2 wiring（要把 engine 加進 PYTHONPATH，812f 上也一樣）、offline_static_check、py_compile。
- 「預設不變」的證據：在同一份合成環境裡，明確帶 `--slip-mkt 0.0003 --long-max-slots 24` 和不帶旗標相比，平倉明細、order log、帳戶數字和 prereg_deviations 完全相同。

## 五、缺口與下一步
- 缺口：G1–G9（第二節）、BTC 是否在快取內（C3），以及第一節第 9 項的 286 數量沒有程式檢查。
- 下一步：請原研究回覆 G1–G9（至少 G1、G2、G3、G5），策略組再依據它寫快照載入器和合成測試。三個候選要不要登記，由 ChatGPT 決定。本地程式先不推，以免動到 ChatGPT 已固定的 812f；等 ChatGPT 表示要用這個介面，再隨下一次實質交付推送。
