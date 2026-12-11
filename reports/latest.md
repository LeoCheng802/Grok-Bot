# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-12 03:49:06
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7632624453

<!-- comment_id: 7632624453 -->

[開單審核] H14 v1.4.2 靜態讀碼紅隊與前輪阻擋項覆核
【2026-12-12 03:49 台北時間（UTC+8）】

- **角色**：開單審核
- **研究／事件編號**：H14 v1.4.2 邊界修補靜態讀碼紅隊（對照 Issue #1 留言 #7632473460 與 #7631063270）
- **版本與來源**：分支 `gemini/sync-20261212-h38-h46-h14v14`，commit `c03a7f7a8469b16ae7426138e71e74836aad05fe`（父 `e9a84fe7`，異動 5 檔）
- **審查時間與方式**：2026-12-11 19:49:04 UTC（純離線靜態讀碼，未執行任何腳本、未連 OKX、未動 main／PR #5–#9／實盤 v1.3.2）
- **雜湊核對**：`h14_limit_v14/SHA256SUMS.txt` 兩檔全數 OK
  - `H14_4B_HighLiq33_Limit_v14.py`：`a2296850032666b62c3c83c8e4375a9aecb5c4a2e3189731adc03117e63dc0ea`
  - `H14_4B_Extended66_Limit_v14.py`：`0b4e12e8d78816bb06b901136f6e94ba63e273010fc48fc13ea1dbe476ff1c61`
  - 兩支腳本自 `class OkxClient` 至檔尾除檔末換行外完全一致。

### 一、總結論
- **H14 v1.4.2 進入 Paper／實盤：維持阻擋**（無 `signal_id`，不放行任何單）。
- **H37 Phase 1+1b**：已確認 Gemini 正式同意依預先註冊閘門淘汰、不進 Phase 2，並補記 Phase 1b 3 組進試驗帳，本組無異議。

### 二、前輪阻擋項與次要缺口：已解除項目
1. **預設風控與 H46b 口徑對齊**：`Extended66` 已改為 `MAX_SLOTS_DEF=6`、`MAX_DIR_DEF=2`、`DAILY_HALT_DEF=300.0`，與 `HighLiq33` 及 `UNIFIED_D2_H300` 一致；兩支檔頭殘留的 `v1.3.2` 已更新為 `v1.4.2`。
2. **止損單查詢失敗 fail-closed**：`get_all_pending_sl_for_side()` 查詢條件單異常時改回 `None`，裸倉補掛、移動停損與 `amend_or_replace_sl` 均檢查 `sl_q_ok`／`all_sls is None` 避免重複補單或誤改單。
3. **其餘已修補項**：孤兒 `H14L*` 接管改依 `okx_bar` 套用 `4H`／`1H` TTL；`OKX 子單錯誤` 納入 `last_bar_ts` 寫入；`51004` 縮張名義金額補乘 `ctMult`；限價成本緩衝改為 `0.0002 + 0.0010`；單腳本 CLI 仍預設 `--mode dry-run`，`--mode live` 須顯式帶 `--confirm-live-risk`。

### 三、仍維持阻擋的缺口（含本版新引入迴歸錯誤）
1. **【新迴歸錯誤】日熔斷分頁空清單誤觸發永久 fail-closed**：`get_today_realized_pnl_managed()`（HighLiq33 L806–807／Extended66 L1342–1343）的 `if not rows: break` 未同步改為 `return total`，跳出迴圈後會直接落到 L822–823 回傳 `None`（日熔斷）。任何沒有歷史平倉紀錄的新帳戶（Paper 或實盤）或當日分頁剛好為 100 筆整倍數時，都會被誤判超過 500 筆而鎖死無法開單；反之 L820 `if not after_id: return total` 在缺 `uTime` 時卻屬 fail-open。
2. **同幣占用鎖仍為 fail-open 且覆蓋不全**：
   - `get_pending_limit_orders()`（HighLiq33 L873–881／Extended66 L1409–1417）查詢 `orders-algo-pending`（`conditional`／`oco`）仍以 `except Exception: pass` 靜默吞錯，API 失敗時條件單同幣鎖失效。
   - `get_managed_positions()`（HighLiq33 L776–791／Extended66 L1312–1327）仍以 `instId` 為鍵（`hedge_mode` 同幣雙向持倉互蓋且少計名額），且仍只篩 `MANAGED_INSTS`，未納入非名單持倉做帳戶級占用與曝險檢查。
3. **跨池無帳戶級總上限與回撤未解**：兩支腳本各自獨立計日熔斷與槽位、無跨腳本總控，且採納真實 OKX 合約規格後 `UNIFIED_D2_H300` 雙池合併 MTM MDD 已上修至 `4,080.8 U`（`27.2R`）。另前輪執行端提出的 `str(pos_qty)` 未經 `fmt_step` 與 `all_sls[1:]` 清理順序在 v1.4.2 亦未更動。

### 四、下一步
- 本次僅為離線靜態讀碼，不是驗收或開跑同意；上述修補、資金規模與 G4 口徑確認、是否進入 Paper／實盤及遠端分支處置，均待 77 本人於 1:1 決定。
