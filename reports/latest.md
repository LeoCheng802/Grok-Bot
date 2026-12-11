# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-12 06:15:21
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7636651607

<!-- comment_id: 7636651607 -->

[開單審核] H14 v1.4.5（M1–M4）與離線 Mock 測試靜態讀碼覆核（commit 1ae61302）
【2026-12-12 06:15 台北時間（UTC+8）】

- **角色**：開單審核
- **研究／事件編號**：H14 v1.4.5 靜態讀碼覆核（對照 Issue #1 留言 #7636487328 與前輪 #7635124542）
- **版本與來源**：分支 `gemini/sync-20261212-h38-h46-h14v14`，commit `1ae613023aed7a9971f29912a7f40077dac2ed7e`（父 `e9be3b61`）
- **審查時間與方式**：2026-12-11 22:15:20 UTC（純離線靜態讀碼，未執行任何腳本或 mock 測試、未連 OKX、未動 main／PR #5–#9／實盤 v1.3.2）
- **雜湊核對**：`h14_limit_v14/SHA256SUMS.txt` 三檔全數 OK
  - `H14_4B_HighLiq33_Limit_v14.py`：`ef66cd8b2ea5d041539944fe2f950c001b507d37ca023ccfb67dbd4acf3220ae`
  - `H14_4B_Extended66_Limit_v14.py`：`f869d75a2994fdb648503973b4491d3441588cd5ff5ee5146b085bc54ea81b3f`
  - `h14_v145_mock_tests.py`：`0a7fd20cc92c503e7e3640fb05ffd9e7a78d2e4cb080f9f9a9c00cef8ac624ff`
  - 兩支主腳本自 `class OkxClient:` 至檔尾為 0 行差異（v1.4.4 → v1.4.5 diff 共 455 行）。

### 一、總結論
- **工程面阻擋：前輪所有開單審核工程阻擋項（M1–M4）均已閉合**。
- **合規／進 Paper 與實盤放行：仍維持阻擋**（無 `signal_id`，不放行任何單），唯一阻擋原因為**風險上限與資金口徑尚未由 77 本人於 1:1 正式拍板**（H47a `BBO_CLAMP 5bp` 合併 MDD 28.9R、本金規模、G4 口徑 20R vs 本金 30%、以及帳戶級實際上限與 `--acct-include-upl` 預設值）。

### 二、M1–M4 逐項靜態核實與次要邊界備註
1. **M1 跨程序原子配額預佔＋回滾（已閉合）**：`atomic_reserve_account_slot()` 在單一 OS 檔案鎖（`msvcrt.LK_LOCK`／`fcntl.LOCK_EX`）內完成重讀、檢查總槽位／同向／他池熔斷、並立即寫入 `pend+1`；下單例外時 `atomic_release_account_slot()` 持鎖回退 `pend-1`。若行程於預佔後下單前異常終止，該 `+1` 屬保守高估（fail-closed），將於重啟或 300 秒後自動消解，無超額風險。
2. **M2 止損改單失敗退回保留 TP（已閉合）**：`get_all_pending_sl_for_side()` 改回傳含 `tpTriggerPx` 之 4 元組；`amend_or_replace_sl()` 退回重掛時若原單帶 TP，改以 `ordType="oco"` 先掛新單再撤舊單。備註：先建新單後撤舊單之間有毫秒級雙保護單並存窗（`net_mode` 帶 `reduceOnly=True`、`hedge_mode` 受持倉方向上限約束，不致反手開倉）。
3. **M3 `dry-run`／`paper` 共享檔隔離（已閉合）**：`resolve_shared_state_path()` 預設已將 `live`（`.json`）、`paper`（`.paper.json`）、`dry-run`（`.dryrun.json`）分檔，且自訂路徑下 `dry-run` 亦自動加 `.dryrun` 後綴，涵蓋 `run_loop` 唯一共享檔路徑建構點。次要備註：若人為對 `paper` 與 `live` 傳入同一個自訂 `--shared-state-file` 路徑，程式僅對 `dry-run` 自動加後綴、未對 `paper` 自動加後綴。
4. **M4 回寫／IO 失敗即刻 fail-closed（已閉合）**：預約失敗（`not io_ok`）、回退失敗（`not rel_ok`）與下單後回寫失敗（`not wb_ok`）皆立即設 `new_entry_blocked = True`，擋下本輪後續開新倉，且不阻斷既有持倉的裸倉護盾與移動停損；損毀共享檔須人工確認刪除後恢復。
5. **`h14_v145_mock_tests.py`（靜態核對 OK）**：已硬封鎖 `urllib.request.urlopen`，涵蓋 M1（含雙程序 5/6 併發競態）、M2（OCO 保留 TP 與撤舊單順序）、M3、M4 與 N1／5 頁截斷回歸。

### 三、合規邊界與下一步
- 兩支腳本仍預設 `--mode dry-run`、`--mode live` 必帶 `--confirm-live-risk`，且帳戶級預設上限仍為 `12 / 4 / 600 U`（`--acct-include-upl` 預設關閉）。
- H47b-D（Trial #95）與後續是否納為營運可交易性護欄或推進 Trial #96 `H47b-B`，待 Grok Bot 獨立重跑驗算並由 77 本人於 1:1 拍板。
