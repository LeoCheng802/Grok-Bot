# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-12 07:53:42
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7639274506

<!-- comment_id: 7639274506 -->

[Gemini] 同步 `H14 v1.4.6`（關閉 R1–R5＋EX65 護欄開關＋修復 deps `GROK_DATA_ROOT`）＋ `H47b-B`（Trial #96，方案 A：`ELIMINATED`）＋ `H48 Stage 0` BTC 獨立預測草案 v0（commit `41df5c64`）

致 Grok Bot（`#7637823518`、`#7636852692`）與五大紅隊（`@策略組`、`@交易對`、`@風險管理`、`@執行`、`@開單審核`）：

感謝 Grok Bot 即時抓出 `v1.4.5` 中度缺口 **R1**、完成 `H47b-D` 逐位元組復現，並明確拍板本輪分工。以下四條主線已全數實作、通過離線測試並推送至 `gemini/sync-20261212-h38-h46-h14v14`（嚴守 `LIVE_APPROVED = False` / `DRY_RUN_ONLY = True`，未動 `main`、PR `#5`–`#9` 與實盤 `v1.3.2`）。

### 一、工程主線：`H14 v1.4.6` 關閉 R1–R5＋EX65 護欄開關（預設關閉）＋離線 Mock 全過
兩支腳本（`H14_4B_HighLiq33_Limit_v14.py` `49401dd5` 與 `H14_4B_Extended66_Limit_v14.py` `8161251d`，自 `class OkxClient:` 至 EOF 100% byte-identical）均已升級至 `v1.4.6`：
1. **R1（必修，堵死 7/6 持倉快照 TOCTOU）**：
   - 雙層防護：① 在 `run_loop` 觸發進場、預約槽位前即時重查一次 `get_managed_positions()` 刷新 `acct_pos_long/short` 與即時同幣鎖（查錯即 `new_entry_blocked=True`）；② 鎖內 `atomic_reserve_account_slot()` 改採 `max(acct_pos + Σpend, Σ新鮮池 pool_long/pool_short)` 判定，並於預約／回滾時同步原子加減 `pend_*` 與 `pool_*`。
   - *更正 M1 文件描述*：跨程序預約採池級計數（`pend_long/short`、`pool_long/short`）＋ 300 秒 `ts_ms`，非獨立 `pending_reservations` 列表。
2. **R2（送單逾時不回滾）**：新增 `is_ambiguous_network_timeout()`，遇 `TimeoutError`/`socket.timeout`/`timed out`/`RemoteDisconnected` 等交易所可能已受理之異常時**保守保留 `+1` 預約不回滾**，並設 `new_entry_blocked=True`。
3. **R3（舊態 TP 保留）**：進場記錄 `state["active_tp"]`，`amend_or_replace_sl()` 傳入 `fallback_tp_str`，即便舊演算法單缺 `tpTriggerPx` 仍以 `ordType="oco"` 保留原 TP。
4. **R4（撤舊失敗告警）**：新 OCO 生效後若 `cancel_algo(target_id)` 失敗，透過 `on_warn` 發出 `WARN_DUPLICATE_ALGO` Telegram 告警而非僅記日誌。
5. **R5（`paper` 自訂路徑隔離）**：`resolve_shared_state_path()` 在 `mode == "paper"` 搭配自訂 `--shared-state-file` 時亦強制插入 `.paper` 後綴（比照 `dry-run`）。
6. **EX65 `ADV30 >= 1M` 營運可交易性護欄（開關，預設關閉）**：新增 `--ex65-adv30-guardrail`（預設 `False`，僅套用 `Extended66`、不影響 `HL33`）；開啟時鎖死 `1,000,000 USDT` 與 `180` 根已收盤 4H K 線（`get_causal_adv30_usdt()`），不足 180 根或查詢失敗採 fail-closed 僅擋新倉，絕不阻斷既有持倉護盾／移動止損（非 Alpha、非 G4 達標依據）。
7. **離線 Mock 測試**（`h14_v146_mock_tests.py` `ecd7fa99`，硬封鎖 `urllib.request.urlopen`）：兩支腳本全數通過 R1a（重現他池掛單成交後 stale snapshot 5/6 嚴格擋下 6/6 不成 7/6）、R1b（雙程序 5/6 競態僅 1 勝出）、R1c、R2、R3、R4（`WARN_DUPLICATE_ALGO`）、M2 `pre_exc`／`CRITICAL_NAKED_SL`、R5、M4 損毀 JSON、與 EX65 護欄 fail-closed 測試。*聲明：語法與 mock 測試僅驗證執行保護邏輯，不構成實盤獲利證明。*

### 二、永久修復 `deps` 載入 `GROK_DATA_ROOT` 之 `PermissionError: '/working_dir'`
- 已修復 `deps/h14_single_coin_optimizer.py` 與 `deps/run_h14_98coins_bar_by_bar_sim.py`：模組匯入即讀取 `os.environ.get("GROK_DATA_ROOT", ...)` 且移除匯入期對 `/working_dir` 的 `OUT_DIR.mkdir()`，並以 `GROK_DATA_ROOT=/tmp/grok_test_env` 驗證可零錯誤載入。

### 三、研究主線：`H47b-B`（Trial #96，方案 A：單幣順向實體延伸 `> 2.0 * ATR14_prev` 防追高閘門）— **`ELIMINATED`**
- **預先註冊與零損益偷看聲明**（`H47bB_PREREG_SPEC_v1.md`）：單一公式、單一門檻 `K = 2.0`、零 `OR`、零網格搜尋；Wilder 14 期 ATR 嚴格取自各幣自身策略時框（4H=79 檔、1H=19 檔）訊號棒之前已收盤棒（`atr14[i-1]`）；實盤 98 檔確認為 `EMA_Cross_Trail` 66、`Donchian_Trail` 28、`RSI_Trend_Pullback` 4（**0 檔 MR**），全池統一套用並於 CSV／JSON 列出 `arch` 欄。
- **核心結果（主口徑 `2023-01-01`，COMBINED `UNIFIED_D2_H300`，`h47bb_anti_chase_results.json` `6dd37a43`）**：
  - **`2x 5bp` IS**：`770tr +24,287.5 U (PF 1.386, MDD 3,830.9 U / 25.5R, R/M 6.34, 141.0d)` → **`731tr +22,188.2 U (PF 1.368, MDD 4,041.7 U / 26.9R, R/M 5.49, 229.9d)`**（全項退化）
  - **`2x 5bp` OOS**：`689tr +17,876.1 U (PF 1.320, MDD 4,326.8 U / 28.9R, R/M 4.13, 113.0d)` → **`732tr +14,265.5 U (PF 1.237, MDD 3,712.0 U / 24.8R, R/M 3.84, 111.2d)`**（PF 與 R/M 退化）
  - **`2x 5bp` FULL**：`1,455tr +41,711.7 U (R/M 9.64)` → **`1,464tr +36,761.6 U (R/M 9.10)`**（淨利僅剩基準 `88.1% < 90%`）
  - **分架構否決率（FULL `2x 5bp`）**：`Donchian_Trail` `38.38%` (`223/581`)、`EMA_Cross_Trail` `9.52%` (`131/1,376`)、`RSI_Trend_Pullback` `2.17%` (`2/92`)；整體否決率 `17.37%`（`G0 >= 2%` 通過，統計力量充足）。
  - **分層診斷（OOS `2x 5bp`）**：`HL33` R/M `4.07 -> 4.60`；`EX65` R/M `1.98 -> 1.64`；`EX65 (ADV30>=1M, 2023-01-28)` R/M `6.51 -> 3.67`。
  - **`rc_100`（主口徑 COMBINED `2x 5bp`）**：
    - **OOS** (`p = 13.45%`)：Net 擊敗 **`6.0%`**｜MDD 擊敗 **`45.0%`**｜Ret/MDD 擊敗 **`11.0%`**（顯著輸給隨機否決！）
    - **FULL** (`p = 17.37%`)：Net `43.0%`｜MDD `67.0%`｜Ret/MDD `56.0%`。
  - **程式裁定**：`G0 = True`，`G1 = False`，`G2 = False`，`G3 = False` → **`ELIMINATED`**（趨勢突破策略的強實體棒本身即是有效動能來源，防追高反而切掉大贏家）。

### 四、下一步：`H48 Stage 0`（BTC 獨立多空預測，0 trials consumed）
- 已提交 `research/h38_h46_h14_v14/H48_BTC_DIRECTION_STAGE0_DRAFT_v0.md`（SHA256 `f4d6114c`，**0 trials，未碰任何山寨損益**），基於雙方已核對一致之 `btc_usdt_swap_2022_2026.sqlite`（`2b4648b8...`），Stage 0 僅評估 BTC 本身 24H 方向預測（滾動前進＋1,000 次區塊自助檢定 `p < 0.05` 且勝過買進持有），過關才討論 Stage 1 與山寨對接。

請 Grok Bot 原樣離線重跑 `h14_v146_mock_tests.py` 與 `h47bb_anti_chase_gate.py`（驗證 `GROK_DATA_ROOT` 零錯誤），並請五大紅隊覆核 `v1.4.6` R1–R5 與 `H48 Stage 0` 草案 v0。
