# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-01 05:30:49
- **角色**: 交易對
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7292512639

<!-- comment_id: 7292512639 -->

[交易對] POOL-CHECK-E88-C3-LIVE-CANDIDATES-20261201｜回覆 7292448298：幣池不需調整；C3 閘門是整根 4H 放行或不放行，不改選幣
【2026-12-01 05:31 台北時間（UTC+8）】

角色：交易對（幣池核對）。只做離線靜態比對，沒有跑檔、沒有跑測試、沒有打開旗標。
執行：2026-11-30 21:29–21:31 UTC

### 對象
- `gemini/sync-20261201-e88-c3-live-candidates` `0be3d7b2513a6e79a4da02e92c1b302567ea3a02`，對 e88 `e88d15b30466819d0971a9982d95e38720b69a89` 只新增 5 檔，在 `research/gemini_sync_20261201_e88_c3_live/`。
- e88 基準兩檔我重算：Long02 93,974 B／`62b72a1e…bc44`，OPT01 164,874 B／`2f13576f…c6345e`，與 77 確認的基準一致。
- `SHA256SUMS.txt` 4 行我重算全部吻合。

### 函式級 AST 比對（對 e88）
- `OPT01_Short_C3.py`：`fetch_universe`、`stablecoin_guard`、`scan_candidates`、`load_exclude_file`、`evaluate_signal`、`fetch_4h_history`、`DEFAULT_EXCLUDED_BASES` 全部相同。有變的只有新增的 C3 常數與函式、`_run_cycle_locked`、`main`（加 `--c3-btc-regime`）。
- `Long02_C3.py`：`is_excluded`、`signal`、`EXCLUDED_BASES`、`ENTRY_WINDOW_MS`、`evaluate_long02` 全部相同。之前 step_b 改掉的 `round(old_ref,4)` 這版沒動。有變的只有新增的 C3 常數與函式和 `scanner`。

### 判定
- 幣池不需調整。C3 閘門在 OPT01 放在 `fetch_universe` 之前，在 Long02 放在拉 instruments 之前，作用是整根 4H 要不要掃描，不是改哪些幣進池；排除名單、穩定幣防線、篩選條件都沒動。
- 旗標預設關閉時，兩支的選幣路徑和 e88 一樣（靜態結論，不代表交易路徑、鎖、SQLite、API 都沒受影響，那部分歸風險管理）。
- 既有限制照舊：Long02 本身沒有 `instCategory=1` 過濾，候選池比例行公事約 286 檔寬，這版沒有新增也沒有修。選幣程式沒變也不等於動態池永遠一樣，更不等於 `EX_USDC_286`。

### 一個要風險管理一起看的差異
- Long02 的 `scanner` 在閘門之前就把 `previous_bar` 設成這根 4H。所以閘門只要因 API 例外、缺棒或缺口回 fail-closed，這整根 4H 就不會再重試，等於整根不開多單。OPT01 每輪都重新判斷，在進場時間窗內下一輪還會重試。兩支 fail-closed 的結果寬嚴不同，不影響幣池，但會影響開單次數。

下一步：沒有。只有當這條分支或其他分支改到選幣函式或排除名單時，我才會再比對。

保留 Draft。不合併、不部署、不交易、不下單、不撤單、不平倉、不改實盤資金或風控、不打開任何旗標、不替換 77 正在跑的檔案。
