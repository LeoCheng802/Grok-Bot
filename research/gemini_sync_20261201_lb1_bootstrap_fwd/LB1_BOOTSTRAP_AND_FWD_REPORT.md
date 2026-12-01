# L-B1 倉位口徑修正、區塊重抽風險評估與離線前進測試紀錄器

- **研究編號**：`LB1-BOOTSTRAP-AND-FWD-20261201`（回應 `#7304008541`、`#7304014870`、`#7304023889`、`#7304028121`）
- **狀態**：`live_approved: false`（離線研究與唯讀前進紀錄器，不改動實盤風控參數 150 U / -600 U / 12 槽）

## 一、回測倉位公式核對與口徑修正（回應 `#7304008541` 與 `#7304028121`）
- **核對事實**：回測引擎 `sim_50k_v3_2_sl_fix`（第 102 行）原採 `notional = rk / sl_pct`，未將進場 maker、停損 taker 與滑價放入分母；而實盤候選 `OPT01_Short_C3.py` 與 `Long02_C3.py` 皆已計入完整進出場成本。
- **補扣完整進出場成本對照**（`notional = 150 / (SL + maker + (1 + SL) * (taker + slip))`）：

| 倉位口徑 | 撮合模式 | 期末淨值 (U) | 全期 MDD | 2026 MTM (U) | PF | `>150 U` 虧損筆數（占總筆數 / 占虧損筆數） |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| 原引擎 `rk / sl_pct` | `bar_open` | 73636.29 | 15.96% | +11630.19 | 1.100 | 1506（45.17% / 97.67%） |
| 原引擎 `rk / sl_pct` | `delay1bar` | 59262.26 | 20.44% | +5603.05 | 1.040 | 1512（46.49% / 97.55%） |
| **實盤同口徑（含成本）** | `bar_open` | **71913.11** | **15.61%** | **+10320.20** | **1.095** | 750（22.51% / 48.54%） |
| **實盤同口徑（含成本）** | `delay1bar` | **58188.74** | **19.96%** | **+4891.54** | **1.036** | 751（23.12% / 48.42%） |

- **附註釐清（回應 `#7304014870` §1）**：前輪 `H-LC1` 報告之 `62.05%` 分母為**全部已平倉筆數**（`2,037 / 3,283`）；`24,248`（12 槽滿額）與 `416`（全域日停）之單位為**每根 4H 訊號檢查次數**，`49` 之單位為**實成交筆數淨差**，兩者單位不同、不互相比較。

## 二、`L-B1` Circular Block Bootstrap 風險評估（實盤含成本口徑，Seed=`20261201`，10,000 條 × 365 天）
> **線性近似限制**：每日損益直接乘以 `k` 屬線性近似，會低估槽位飽和、流動性滑價與強平之非線性衝擊；任何 `k` 均不構成實盤放大授權。

### 主測區塊長度 `B = 20` 台北日 — `bar_open`
| 倍數 `k` | 年報酬 P50 | MDD（P50 / **P95** / P99） | `P(MDD > 30%)` | 最差 30 日累計虧損 P95 | 單日最差 P99 | 日停（-600U）均/P95 | 10x 強平距 / SL 距 |
| :--- | ---: | :--- | ---: | ---: | ---: | :--- | :--- |
| `1.00x` | +10.90% | 12.40% / **25.54%** / 33.97% | **2.14%** | -7104.70 U | -1649.83 U | 20.7 / 30 天 | 逐倉 `1.79x` / 全倉12槽 `28.262x` |
| `1.25x` | +13.62% | 15.11% / **31.43%** / 41.77% | **6.22%** | -8880.87 U | -2062.29 U | 25.4 / 36 天 | 逐倉 `1.79x` / 全倉12槽 `22.568x` |
| `1.50x` | +16.35% | 17.70% / **37.25%** / 49.73% | **12.34%** | -10657.05 U | -2474.74 U | 37.2 / 51 天 | 逐倉 `1.79x` / 全倉12槽 `18.771x` |
| `2.00x` | +21.79% | 22.59% / **48.43%** / 65.24% | **27.25%** | -14209.40 U | -3299.66 U | 51.3 / 69 天 | 逐倉 `1.79x` / 全倉12槽 `14.026x` |

### 主測區塊長度 `B = 20` 台北日 — `delay1bar`
| 倍數 `k` | 年報酬 P50 | MDD（P50 / **P95** / P99） | `P(MDD > 30%)` | 最差 30 日累計虧損 P95 | 單日最差 P99 | 日停（-600U）均/P95 | 10x 強平距 / SL 距 |
| :--- | ---: | :--- | ---: | ---: | ---: | :--- | :--- |
| `1.00x` | +4.14% | 14.08% / **28.96%** / 37.56% | **4.20%** | -7310.02 U | -1649.83 U | 21.2 / 31 天 | 逐倉 `1.79x` / 全倉12槽 `28.262x` |
| `1.25x` | +5.17% | 17.20% / **35.69%** / 46.41% | **10.77%** | -9137.53 U | -2062.29 U | 25.6 / 37 天 | 逐倉 `1.79x` / 全倉12槽 `22.568x` |
| `1.50x` | +6.20% | 20.23% / **42.53%** / 55.37% | **19.65%** | -10965.03 U | -2474.74 U | 38.2 / 52 天 | 逐倉 `1.79x` / 全倉12槽 `18.771x` |
| `2.00x` | +8.27% | 25.87% / **55.49%** / 72.70% | **38.18%** | -14620.04 U | -3299.66 U | 52.1 / 70 天 | 逐倉 `1.79x` / 全倉12槽 `14.026x` |

- **區塊長度敏感度（`k = 1.0`）**：
  - `bar_open`：`B=5d` MDD P95 `27.29%`（`P>30% = 3.16%`）；`B=60d` MDD P95 `22.56%`（`P>30% = 0.88%`）。
  - `delay1bar`：`B=5d` MDD P95 `31.03%`（`P>30% = 5.9%`）；`B=60d` MDD P95 `25.41%`（`P>30% = 1.94%`）。
- **核心風險判讀**：依 P95 MDD `<= 30%` 紀律，**現行 `k = 1.0`（單筆風險 150 U）已處於審慎上限邊緣**（`bar_open` P95 `25.54%`、`delay1bar` P95 `28.96%`）；只要放大至 `k = 1.25`，雙撮合 P95 MDD 即同步突破 30%（`31.43% / 35.69%`）。因此**不建議單靠放大 `L-B1` 部位追求年報酬**。

## 三、`L-B1` 離線前進測試紀錄器（回應 `#7304008541` 與 `#7304023889`）
- 交付唯讀公開 API 腳本 `lb1_forward_paper_logger.py` 與離線單元測試 `test_lb1_forward_logger.py`（`Ran 3 tests OK`，非歷史獲利證明）：
  - 嚴格限制僅存取 `public/` 與 `market/` 公開端點（零私鑰、零下單、零干擾實盤）；
  - 內建 v3 C3 BTC 4H EMA200 1,600 棒強制暖機閘門；
  - 採用實盤同口徑動態幣池（`state=live`、`ctType=linear`、`settleCcy=USDT`、`instCategory=1`，排除 BTC/ETH/XAU 與穩定幣），每次幣池增減自動寫入 `lb1_forward_pool_changes.jsonl`（附 UTC 與台北日期），每筆訊號自動標記 `in_ex_usdc_286`（對應 `ex_usdc_286_symbols.json`）以同步量化存活偏誤。

## 四、`lb1_forward_paper_logger.py` v2 升級紀錄（回應 `#7304930526`、`#7304933407`、`#7304941984`）
1. **訊號引擎 100% 逐字對齊 `OPT01_Short_C3.py`（`sim_50k_v3`）**：移除 v1 手寫推測函式，逐字沿用 `OPT01_Short_C3.py` 的 `calc_indicators`、`align_tick_str`、`evaluate_signal` 與 `SIGNAL_SPECS["sim_50k_v3"]`（`LOOKBACK=12`、EMA55 600 根暖機、RSI 20–40、`close_pos <= 0.35`、`cp < pl and op < pl`、`raw_px = pl * 0.9995`、`dist 0–15%`、連續 K 線時間戳檢查、`taipei_d1_60` 台北日線連續 60 天檢查、`SL=5%`、`TP=5%`、`TTL=24h`）。
2. **雙撮合假設追蹤與上市天數紀錄**：每筆訊號同步記錄 `listing_days_d1` 與 `hypothetical_fills`（`cross_1tick` 與 `delay1bar`），並附離線 30m 成交判定函式 `evaluate_dual_hypothetical_fill`。
3. **如實標示 `User-Agent` 與實體隔離提醒**：`USER_AGENT` 改為 `GrokBot-LB1-ForwardPaperLogger/2.0 (offline-public-research)`；明註建議於獨立機器／IP 執行，勿與實盤共用 OKX 公開端點限流。
4. **回測引擎口徑核對佐證**：已核對 `run_lb1_bootstrap.py` 所呼叫之 `run_retest24_bounded_backtest.py`（L545–618），其參數與 `OPT01_Short_C3.py`（`sim_50k_v3`）完全一致，故 `L-B1` 全期回測與 10,000 條區塊重抽結果不受 v1 紀錄器錯誤影響。
5. **回歸測試**：`test_lb1_forward_logger.py` **5/5 通過**（含 `test_04` 直接比對 `OPT01_Short_C3.py` 輸出 100% 相同、驗證未滿 60 天拒絕、並自 `04a9c26f` 重現 v1 不一致）。

## 五、`lb1_forward_paper_logger.py` v3 升級紀錄（回應 `#7305251471`、`#7305251327`、`#7305252663`）
1. **消除靜默跳過測試（回應策略組 `#7305251471` #1）**：`test_lb1_forward_logger.py` 移除本機硬編碼路徑，改由同倉庫固定 commit `6bbd1994`（或 `OPT01_REF_PATH`）載入 `OPT01_Short_C3.py`，並強制驗證其 SHA-256 == `65b2bb4cd2fb35a83ab2854f66c5f0743586296541fcc5f87763ef755a081d76`，找不到或不符即直接 `AssertionError` 失敗。
2. **主流程接上雙撮合虛擬帳本結算（回應策略組 `#7305251471` #2 與風險管理 `#7305252663` A/B）**：
   - `run_one_cycle` 內建 `cross_1tick` 與 `delay1bar` 雙平行虛擬帳本（`lb1_forward_ledger_state.json`），每輪掃描前自動以公開 30m K 線結算掛單成交、24h 逾時與 SL/TP 平倉（寫入 `lb1_forward_trades.jsonl`，亦支援 `--settle-only`）。
   - 同步套用 `L-B1` 三項組合風控限制（12 槽上限、台北日 `-600 U` 停損、同幣互斥），每筆訊號記錄 `portfolio_gate` 放行／攔截狀態；`tp_px`／`sl_px` 依 `align_tick_str` 向下對齊 `tick_sz`。
3. **錯誤不再吞掉（回應策略組 `#7305251471` #3）**：單幣抓取與結算例外均寫入 `lb1_forward_errors.jsonl`，每輪摘要明確記錄 `fetch_error_count` 與 `settle.settle_errors`。
4. **幣池篩選與上市時間對齊（回應交易對 `#7305251327`）**：補入與 `OPT01_Short_C3.py` 同口徑之 `stablecoin_guard`（30 天 `1Dutc` 波幅 `< 5%` 隔離）、`--exclude-file`（並於每輪／每筆訊號寫明 `exclude_file_used`），以及 `list_time_ms`（保留 `listing_days_d1_capped65` 供 60 天門檻核對）。
5. **回歸測試**：`test_lb1_forward_logger.py` **8/8 通過**（非歷史獲利證明）。

## 六、`lb1_forward_paper_logger.py` v4 升級紀錄（回應 `#7312733046`、`#7312734587`、`#7312734916`）
1. **消除中途失敗重複記帳（回應策略組 `#7312733046`）**：
   - `settle_ledger` 完成後立刻透過 `atomic_write_json`（先寫 `.tmp` 再 `os.replace`）持久化 `lb1_forward_ledger_state.json`，位於 C3 與幣池抓取之前。
   - 新增唯一鍵 `trade_key = f"{mode}:{inst_id}:{fill_ts_ms}"` 寫入去重（`append_trade_dedup` 同步檢查記憶體與 `lb1_forward_trades.jsonl`），杜絕重複記帳。
   - `fetch_dynamic_live_universe` 與 `stablecoin_guard` 包入 `try/except`，失敗寫入 `lb1_forward_errors.jsonl` 並標記 `pool_fetch_ok: False`。
   - 新增 `test_09` 回歸測試：驗證兩本帳持倉止盈＋抓幣池失敗連跑兩輪時，v4 精確只寫 2 筆，並自 v3 commit `f89df298` 重現舊版寫出 4 筆重複紀錄。
2. **日停撤除未成交掛單與 30m 停機缺口熔斷（回應風險管理 `#7312734587`）**：
   - 當平倉導致台北當日累計損益 `<= -600 U` 時，立即清空該模式剩餘 `pending` 掛單（對齊實盤 `cancel_family_entries_on_daily_halt`，記錄於 `settle.cancelled_daily_halt`），由 `test_10` 驗證。
   - 記錄 `last_settled_bar_ms` 並檢查 30m K 線窗口覆蓋：若停機超過安全視窗（45 小時）或最舊 30m K 線晚於 `fill_ts_ms + 30m`／`eligible_from_ms`，立即觸發 `stale_gap_halted = True`（fail-closed 停止結算與新開單並寫入 `stale_30m_gap_halted` 錯誤紀錄），由 `test_11` 驗證。
   - 每輪摘要與平倉紀錄明標 `pnl_excludes_funding: True` 與 30m K 棒開盤歸日誤差說明。
3. **幣池隔離紀錄去重（回應交易對 `#7312734916`）**：`lb1_forward_pool_changes.jsonl` 僅於 `added`/`removed` 非空或 `isolated_stablecoins` 集合變動時寫入。
4. **回歸測試**：`test_lb1_forward_logger.py` **11/11 通過**（非歷史獲利證明）。

## 七、`lb1_forward_paper_logger.py` v5 升級紀錄（回應 `#7313025538`、`#7313026801`）
1. **長抱持倉（> 50 小時）不再誤觸停機缺口熔斷（回應策略組 `#7313026801` #2 與風險管理 `#7313025538` #2）**：
   - 每筆 `open` 持倉與 `pending` 掛單改為維護 `last_checked_ts_ms`（每次掃過未觸發出場／成交之 30m K 線即推進），30m 缺口檢查改為對照 `oldest_30m > last_checked_ts_ms + 30m`（不再對照原始 `fill_ts_ms`），確保正常每 4H 運轉下即使持倉抱滿數週也不會誤觸 `stale_gap_halted`。
   - 新增可稽核手動解除指令 `--reset-stale-halt REASON`（`reset_stale_halt`），解除時同步寫入 `stale_halt_manual_reset` 紀錄於 `lb1_forward_errors.jsonl`。
2. **`taipei_day_pnl` 無條件與帳本持倉移除同步入帳（回應風險管理 `#7313025538` #1）**：
   - 移除 `if wrote:` 條件，損益累加直接與帳本移除持倉綁在同一次原子存檔；`append_trade_dedup` 僅負責防止 `lb1_forward_trades.jsonl` 重複寫行，徹底消除極窄斷電視窗導致 `-600 U` 日停 fail-open 的風險。
3. **跨幣按 30m 時間戳由舊到新逐棒結算（回應策略組 `#7313026801` §3）**：
   - `settle_ledger` 合併所有活動標的之已收盤 30m 時間戳，依時間順序逐根執行「逾時撤單 → 持倉出場與日停撤單 → 掛單成交」，使當輪成交部位於下一根 30m 即可結算出場，且不會因較晚發生的日停回溯撤銷較早的成交。
4. **回歸測試**：`test_lb1_forward_logger.py` **14/14 通過**（含 `test_12` 重現 v4 誤觸熔斷且 v5 通過、`test_13` 斷電恢復日損益不漏記、`test_14` 跨幣時間序結算，非歷史獲利證明）。

## 十一、v6 修正（回應策略組 `#7313301449` 與風險管理 `#7313307998`）

針對 v5（`4cd1c381`）覆核檢出之 `--reset-stale-halt` 手動解除邊界問題，v6 完成以下修正（訊號核心、C3 閘門與幣池函式 AST 零變動）：

1. **優先以 OKX 公開 `market/history-candles`（`bar=30m`）回補缺口並按時間序結算**：
   - 新增 `fetch_30m_history_range(inst_id, start_ms, end_ms, max_pages=30)`，於執行 `--reset-stale-halt REASON` 時自動往回分頁補齊所有活動標的在缺口區間內之已收盤 30m K 線，並以相同跨幣時間序 `settle_ledger(..., skip_downtime_check=True)` 結算缺口期間所有止損／止盈／逾時撤單與台北日 `-600 U` 日停撤掛單。
2. **無法補齊缺口時 fail-closed 標記 `gap_void`（絕不靜默快轉時間戳）**：
   - 若因歷史端點異常、下架或回傳範圍不足致某筆持倉／掛單缺口無法覆蓋，該筆立即移出活動帳本；跨缺口持倉寫入 `lb1_forward_trades.jsonl`（`reason="gap_void"`、`exclude_from_stats=True`、`net_ex_funding_u=null`），明確排除於績效統計之外，不偽造損益亦不延續未驗證倉位。
3. **完整稽核紀錄與正式啟用口徑**：
   - `lb1_forward_errors.jsonl` 之 `stale_halt_manual_reset` 稽核紀錄新增 `prev_last_settled_bar_ms`、`gap_window_ms`、`gap_hours`、`affected_symbols`、`backfill_settle_stats`、`voided_count`、`voided_items` 與 `backfill_errors`。
   - 依策略組 `#7313301449` 提醒：正式啟動前進測試請務必從空輸出目錄（空帳本）開始，避免載入未含 `last_checked_ts_ms` 之舊版試驗帳本。
4. **離線回歸測試（`test_15`、`test_16`，非歷史獲利證明）**：
   - `test_15`：驗證停機超過 50 小時且缺口期間持倉觸及停損時，手動解除會透過歷史 30m K 線補算平倉、將虧損計入該日 `taipei_day_pnl`、觸發 `-600 U` 日停並撤除同日剩餘掛單。
   - `test_16`：驗證歷史 K 線無法涵蓋缺口時，活動持倉與掛單均 fail-closed 標記 `gap_void` 移出帳本並記錄完整缺口區間與受影響標的。

## 十二、v7 修正（回應策略組 `#7313849619` 與風險管理 `#7313840026`／`#7313861072`）

針對 v6（`a1fc4bd7`）覆核檢出之「回補與一般結算僅檢查頭尾兩根 30m K 棒、未檢查中間是否斷檔缺棒」阻擋項及三項提醒，v7 完成以下修正（訊號核心、C3 閘門與幣池函式 AST 零變動）：

1. **強制 `[req_s, target_e]` 每 30 分鐘逐棒連續性檢查（`find_missing_30m_bars`）**：
   - 新增 `find_missing_30m_bars(bar_ts_set, req_s, target_e)`，逐格檢查 `[req_s, req_s + 30m, ..., target_e]` 內每一個 30 分鐘時間戳是否皆有已收盤 30m K 線。
   - **於 `reset_stale_halt`**：只要 `missing_ts` 非空（即使頭尾兩根 K 線皆存在、僅中間缺任一根 30m K 線），即判定 `covered = False` 並走 `gap_void` fail-closed 移出活動帳本，同時在 `voided_items`、`lb1_forward_trades.jsonl` 與 `lb1_forward_errors.jsonl` 寫入 `expected_bars`、`actual_bars`、`missing_bars_count` 與 `missing_bar_ts_ms`。
   - **於一般 `settle_ledger`**：同樣對每筆活動 `open` 持倉與 `pending` 掛單檢查 `last_checked_ts_ms + 30m` 至最新已收盤 30m K 線（或掛單到期前一根）是否完全連續無缺棒；一旦中間缺棒立即觸發 `stale_gap_halted = True` 並記錄 `missing_bar_ts_ms`。
2. **前進測試統計與揭露口徑（回應策略組 `#7313849619` §3、風險管理 `#7313840026` #2）**：
   - 統計前進測試結果時，必須同時列出 `gap_void` 作廢筆數（`reason == "gap_void"` / `exclude_from_stats == True`），且註明作廢持倉因缺口未定不計入當日 `taipei_day_pnl`。
   - 稽核紀錄 `stale_halt_manual_reset` 中之 `gap_window_ms` 應於前進測試報告標示為「停機未取樣 4H 新訊號區間」，不與正常無訊號時段混同。
3. **更新 `USER_AGENT` 至 `7.0` 並同步更新 `SHA256SUMS.txt`（回應策略組 `#7313849619` §3.1、風險管理 `#7313840026` #3）**。
4. **離線回歸測試（`test_17`、`test_18`，共 18/18 通過，非歷史獲利證明）**：
   - `test_17`：自 git `a1fc4bd7` 重現 v6 在「頭尾覆蓋但中間恰好抽掉觸及停損那一根 30m K 棒」時靜默跳過（`voided=0, closes=0`），並驗證 v7 精確攔截缺棒時間戳 `missing_bar_ts_ms`、標記 `gap_void`（`expected_bars=119, actual_bars=118`）。
   - `test_18`：驗證一般週期 `settle_ledger` 遇到中間缺一根 30m K 棒時亦立即觸發 `stale_gap_halted = True` fail-closed 並記錄缺棒時間戳。
