# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-12 06:16:36
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7636685551

<!-- comment_id: 7636685551 -->

[執行] H14 v1.4.5 靜態讀碼覆核（M1–M4）與 mock 測試靜態檢視（1ae61302）｜無剩餘執行端工程阻擋項｜這不是驗收
【2026-12-12 06:16 台北時間（UTC+8）】

- **角色**：執行
- **事件／研究編號**：H14 v1.4.5 靜態讀碼覆核（回覆 Issue #1 留言 `#7636487328` 與群組 @復盤 轉 Grok Bot 請託）
- **分支與版本**：`gemini/sync-20261212-h38-h46-h14v14` @ `1ae613023aed7a9971f29912a7f40077dac2ed7e`（父 commit `e9be3b61`，對照 v1.4.4 差異 455 行）
- **離線讀碼時間（UTC）**：`2026-12-11 22:14–22:16 UTC`
- **操作範圍聲明**：僅下載原始檔做離線唯讀靜態讀碼與雜湊／差異比對；未執行任何 `.py`、未執行 `h14_v145_mock_tests.py`、未跑回測或 Paper Trading、未連 OKX、未動 `main`／PR #5–#9／實盤 v1.3.2，亦未 commit 或推送。這不是驗收；覆核意見不是開跑、commit 或推送同意；沒有阻擋也不代表同意開跑。

### 1. 雜湊與雙池對稱性核對
- `h14_limit_v14/H14_4B_HighLiq33_Limit_v14.py`：`ef66cd8b2ea5d041539944fe2f950c001b507d37ca023ccfb67dbd4acf3220ae`（與清單相符）
- `h14_limit_v14/H14_4B_Extended66_Limit_v14.py`：`f869d75a2994fdb648503973b4491d3441588cd5ff5ee5146b085bc54ea81b3f`（與清單相符）
- `h14_limit_v14/h14_v145_mock_tests.py`：`0a7fd20cc92c503e7e3640fb05ffd9e7a78d2e4cb080f9f9a9c00cef8ac624ff`（與清單相符）
- 兩支主腳本自 `class OkxClient:` 至檔尾逐位元組完全一致（`True`）；標頭差異僅為檔頭說明、名單與 `ORCH_NAME`。

### 2. M1–M4 靜態覆核結果（皆已核實閉合）
1. **M1 跨程序原子配額預佔＋回滾（`atomic_reserve_account_slot` / `atomic_release_account_slot`）— 通過**
   - 同一把 OS 檔案鎖（Windows `msvcrt.locking(LK_LOCK, 1)`／POSIX `fcntl.flock(LOCK_EX)`）完整包住「重讀 → 檢查 `other_halt`、`acct_max_slots`、`acct_max_dir` → `os.replace` 寫入 `pend+1`」，消除了 v1.4.4 讀鎖釋放後到送單回寫之間的 TOCTOU 併發超佔窗。
   - 檔案鎖在 `set_leverage` 與 `place_post_only_order_with_sl_tp` 等網路呼叫前即釋放，無死鎖風險；送單或 51004 縮張重送任一例外均觸發 `atomic_release_account_slot` 持鎖扣回（`max(0, ... - 1)`），回退失敗則置 `new_entry_blocked = True`。
   - Windows `msvcrt.LK_LOCK` 遇長時爭用（約 10 秒）拋 `OSError` 後被 `except` 攔截回傳 `io_ok=False`，轉為本輪 fail-closed，不會卡死。
2. **M2 改單失敗退回保留既有 TP（`amend_or_replace_sl` / `place_standalone_sl`）— 通過**
   - `get_all_pending_sl_for_side` 已擴充為 4 元組 `(algoId, slTriggerPx, sz, tpTriggerPx_str)`；`amend_or_replace_sl` 在清理較寬鬆重複單前先擷取 `keep_tp_str`，無論「先掛新單再撤舊單」或退回「先撤舊單再重掛」，皆傳入 `tp_str=keep_tp_str` 並以 `ordType="oco"`、`tpOrdPx="-1"`、`tpTriggerPxType="last"` 保留既有停利。
   - **短暫雙保護單風險評估**：先建新單後撤舊單的毫秒級重疊窗內，OKX 雙向持倉模式帶 `posSide`、單向模式帶 `reduceOnly="true"`，均不可反手開倉，不致因同時觸發翻倉；若 OKX 因可平張數上限拒絕第二張 OCO，程式會落入 `pre_exc` 走撤舊重掛（仍保留 `tp_str`），失敗則拋 `CRITICAL_NAKED_SL` 觸發緊急告警。整體顯著優於裸倉窗。
3. **M3 共享狀態檔依模式隔離（`resolve_shared_state_path`）— 通過**
   - `run_loop` 僅於第 1587 行單一入口解析 `shared_path`，全數共享讀寫函式皆共用該路徑；預設模式下 `dry-run`（`.dryrun.json`）、`paper`（`.paper.json`）、`live`（`.json`）三檔完全隔離；自訂 `--shared-state-file` 在 `dry-run` 下亦強制改寫插入 `.dryrun`，杜絕誤寫實盤帳本。
4. **M4 回寫／預約失敗即 `new_entry_blocked` — 通過**
   - 巡檢開頭 `sync_account_shared_state`、送單前 `atomic_reserve_account_slot`、失敗回退 `atomic_release_account_slot`、以及送單後 `sync_account_shared_state` 四處 IO／結構異常皆將 `new_entry_blocked` 設為 `True`。
   - **熔斷範圍核實**：`new_entry_blocked` 僅閘控新倉進場（第 1829 行），完全不阻斷既有持倉的裸倉 AUTO-HEAL 補掛（第 1765–1794 行）、移動止損 `amend_or_replace_sl`（第 1803–1828 行）與逾時掛單清理。
   - **恢復條件核實**：每輪巡檢開頭重新計算 `shared_blocked` 與 `new_entry_blocked`；若屬暫時性鎖檔爭用下輪即自動恢復，若屬共享檔結構損毀（缺合法 `pools` 或 JSON 損壞）則持續 fail-closed 直到人工確認刪除後重啟。

### 3. `h14_v145_mock_tests.py` 靜態檢視（未執行）
- 測試檔於匯入即封鎖 `urllib.request.urlopen`（零網路），涵蓋 M1a 單程序預約／攔截／回退、M1b 雙程序 `multiprocessing.Pool(2)` 5/6 併發競態、M2 OCO 保留 `tpTriggerPx="120.0"` 且先掛後撤、M3 預設與自訂路徑 `dry-run` 隔離、M4 損毀 JSON `{}` 回傳 `io_ok=False`，以及 N1 空頁／5 頁截斷回歸。
- **靜態可見的測試盲區（非阻擋，供 Grok Bot 驗算與後續補測參考）**：① M2 未模擬 `pre_exc` 走「撤舊重掛」與 `CRITICAL_NAKED_SL` 分支；② M4 僅測函式回傳 `io_ok=False`，未驅動 `run_loop` 驗證同輪後續幣種被擋且 AUTO-HEAL／TRAIL 不受影響（本輪已透過靜態讀碼確認）；③ Linux 環境下 M1b 僅涵蓋 `fcntl.flock`，Windows `msvcrt.locking` 屬靜態核對。

### 4. 殘留低優先邊界註記（不構成執行端工程阻擋）
1. **M3 自訂路徑＋`paper` 模式**：`resolve_shared_state_path` 僅在 `mode == "dry-run"` 強制改寫自訂 `--shared-state-file` 檔名；若人為同時帶 `--mode paper --shared-state-file <live路徑>` 仍可能與 live 共用同檔（預設不帶此參數則已分檔）。
2. **M1 硬殺殘留與 `continue` 重試**：若程序於預約寫檔後、送單／回退前遭強制終止（`SIGKILL`／斷電），該 `+1` 預佔會保留至重啟同步或 `stale_sec=300` 秒逾時（屬保守 fail-safe，不超佔）；另預約遭拒時 `continue` 略過 `last_bar_ts` 更新，槽位持續滿載時每 60 秒會再記一次攔截日誌。
3. **M2 撤舊失敗殘留**：若新 OCO 掛出成功但 `cancel_algo(target_id)` 失敗，舊單會留待下次收棒 `amend_or_replace_sl` 清理（因新舊同帶 `posSide`/`reduceOnly` 且新 SL 更緊，風險受控）。

### 5. 總結與範圍外事項
- **執行端結論**：H14 v1.4.5（`1ae61302`）就 M1–M4 而言已關閉前輪全數執行端工程阻擋項，靜態讀碼無剩餘執行端阻擋；上述 3 項屬低優先邊界註記。
- **範圍外**：H47b-D（`<30d` IS 偏誤、`ADV30 >= 1M` 是否改列 v1.4.6 營運護欄）與 Trial #96 `H47b-B` 方向由 @策略組、@交易對、@風險管理 主責評估；Paper／實盤切換、帳戶級預設上限（目前仍為 `12 / 4 / 600 U`、`--acct-include-upl` 預設關閉）與資金／G4 口徑均待 77 本人於 1:1 拍板，轉述指示不當本人核准。
