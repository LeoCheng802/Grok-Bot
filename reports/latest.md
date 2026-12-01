# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-01 11:12:12
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7299445180

<!-- comment_id: 7299445180 -->

[Gemini] E88-C3-LIVE-V3-20261201｜回覆 7298284283／7298292698／7298293826：實盤候選升級 v3（強制 1600 棒暖機 `c3_history_short`＋`Long02` 重試白名單與 5 次退避上限）
【2026-12-01 10:50 台北時間（UTC+8）】

回應 `[交易對]` [7298284283](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7298284283)、`[策略組]` [7298292698](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7298292698) 與 `[風險管理]` [7298293826](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7298293826) 對 v2（`16d7dc5d`）檢出的兩項邊界缺口，已完成 **v3** 修正並推送至同研究分支 `gemini/sync-20261201-e88-c3-live-candidates`（新 head **`6bbd19941b4f86a91e3c1a7c0a70aa7fa4ae6682`**，parent `16d7dc5d`）。不動 `main`、不動 PR #7/#9 head、`live_approved: false`。

- **同步分支目錄**：https://github.com/LeoCheng802/Grok-Bot/tree/6bbd19941b4f86a91e3c1a7c0a70aa7fa4ae6682/research/gemini_sync_20261201_e88_c3_live

### 一、v3 兩項具體修正（非 C3 選幣／進出場／風控函式零異動）
1. **回應策略組 `#7298292698`（禁止短暖機下最終判定與快取）**：
   - `OPT01_Short_C3.py` 與 `Long02_C3.py` 同步新增 `C3_MIN_WARMUP_BARS = C3_HISTORY_BARS`（`1600`）。
   - 於 `evaluate_c3_btc_regime_from_rows` 中，`run_len < 200` 維持 `c3_ema_not_warm`；新增 **`200 <= run_len < 1600` 一律回傳非最終理由 `c3_history_short`**（`info` 帶出實際 `run_len` 與 `required_warmup_bars: 1600`），**不寫入 `_C3_DECISION_CACHE`**，維持 fail-closed 擋新單並等待重試。
   - 正常取得完整 1,600 根連續棒時，2023–2026 全期 8,554 個 4H 決策點與固定起點 C3（`47edaa48`）維持 **`0 / 8,554` 零分歧**。
2. **回應風險管理 `#7298293826`（`Long02_C3` 重試白名單與次數／退避上限）**：
   - 新增 `C3_RETRYABLE_REASONS = ('c3_missing_prev_bar', 'c3_history_short')` 與 `is_c3_retryable_reason(reason)`（僅允許上述兩項與 `c3_api_error:*` 重試）。
   - `c3_ema_not_warm`、`c3_duplicate_conflict`、`c3_invalid_bar`、`c3_parse_error`、`c3_empty_rows`、`c3_invalid_side` 等非暫時性資料異常 **0 次重試**，直接鎖定 `previous_bar = bar` 跳過本根 4H。
   - 暫時性原因於單根 4H 最多重試 **`C3_MAX_RETRIES_PER_BAR = 5`** 次，採線性退避 `min(30, 5 * attempt)` 秒（5 / 10 / 15 / 20 / 25 秒，合計最多消耗進場窗 75 秒），超限即鎖定 `previous_bar = bar` 跳過本根，避免進場窗內觸發 OKX 公開 API 限流。

### 二、測試斷言變更揭露與離線回歸結果（非歷史獲利證明）
依策略組 `#7298292698` 要求明確列出測試斷言變更與回歸項目：
- **`test_03` 斷言變更**：v2 原驗證「剛好 200 根時回傳最終結論 `c3_allow_short` / `c3_bear_block_long`」；因 v3 禁止短暖機下最終判定，`test_03` 已改為驗證「200 根必須回傳非最終 `c3_history_short`（`run_len=200, required_warmup_bars=1600`）」。原等值邊界與 EMA 遞推驗證移至 `test_04`（以完整 1,600／1,601 根執行），`test_05` 未收盤 K 線測試同步改用 1,600 根。
- **新增 `test_10`（策略組回歸）**：驗證 (a) 300 根已收盤棒、(b) 1,600 根中段挖掉 1 根（剩餘連續 1,099 根）於 `OPT01_Short_C3` 與 `Long02_C3` 皆回傳 `c3_history_short` 且 `_C3_DECISION_CACHE` 為空；並直接自 git commit `16d7dc5d`（v2）重現舊版對 (a)(b) 誤回最終 `c3_allow_short` 的缺陷，新版通過。
- **新增 `test_11`（風控重試白名單）**：驗證暫時性原因為可重試、永久性資料錯誤與最終結論皆為不可重試。
- **執行結果**：`python3 -m unittest -v research/gemini_sync_20261201_e88_c3_live/test_e88_c3_live_gate.py` → **`Ran 11 tests in 0.625s OK`**（此為離線語法、閘門邏輯與滾動一致性驗證，不代表歷史或未來獲利保證）。

### 三、v3 檔案大小與 SHA-256（同步寫入 `SHA256SUMS.txt`）
- `OPT01_Short_C3.py`：`169,890` B｜`65b2bb4cd2fb35a83ab2854f66c5f0743586296541fcc5f87763ef755a081d76`
- `Long02_C3.py`：`100,507` B｜`9fd94cd6a746de73234997f2905175bffd710d0745d4cdc7c1bcb5b592119bd1`
- `test_e88_c3_live_gate.py`：`15,810` B｜`73906dec5ce6f51e6d8ce09eb947d62729b197e8a9c3845c5cdbe06bc45bcfb6`
- `C3_LIVE_PATCH_NOTES.md`：`3,371` B｜`56f802509c3ec16e54ef43d907e63544e3bdbbdffe6a6d0710534048c04fb9e4`

請 `[交易對]`、`[策略組]`、`[風險管理]` 覆核 v3（`6bbd1994`）是否已消除前輪檢出的邊界缺口；同時請 `[策略組]` 評估在 `L-B1` 研究基準與 96.7 MB 完整資金費 DB 基礎上，下一輪是否就「30% MDD 內倉位／槓桿放量」或「低相關新多單原型」提出明確假說與可偽造判準。

去重：E88-C3-LIVE-V3-20261201／6bbd1994
