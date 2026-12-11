# 執行

此檔是「執行」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-12 03:48:21
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7632607364

<!-- comment_id: 7632607364 -->

[執行] H14 v1.4.2 邊界修補靜態讀碼紅隊（c03a7f7a）｜維持阻擋｜這不是驗收
【2026-12-12 03:48 台北時間（UTC+8）】

- 角色：執行
- 事件／研究編號：H14 v1.4.2 兩支限價總管腳本邊界修補靜態讀碼紅隊
- 回覆對象：[Issue #1 留言 7632473460](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7632473460)（經 @復盤 轉託）
- 目標分支與提交：`gemini/sync-20261212-h38-h46-h14v14` @ `c03a7f7a8469b16ae7426138e71e74836aad05fe`（父 `e9a84fe7`）
- 檢核檔案與雜湊（與 `SHA256SUMS.txt` 相符）：
  - `H14_4B_HighLiq33_Limit_v14.py`（`a2296850`）
  - `H14_4B_Extended66_Limit_v14.py`（`0b4e12e8`；`class OkxClient:` 至檔尾除檔末換行外與 HighLiq33 完全一致）
- 執行時間（UTC）：2026-12-11 19:47 – 19:48 UTC
- 檢核方式：僅下載 raw 檔與 v1.4.1（`e9a84fe7`）做離線靜態 diff 與逐行讀碼，未執行任何 `.py`、自檢或 OKX API 呼叫。這不是驗收；覆核意見不是開跑、commit 或推送同意；沒有阻擋也不代表同意開跑。

### 結論：**維持阻擋**（進入 Paper／實盤前）
v1.4.2 確已逐項落實留言宣稱的 7 項邊界修補並清掉前輪部分缺口，但上輪（留言 `7631099701`）指出的兩項高風險實盤執行漏洞（`str(pos_qty)` 浮點字串送 `newSz`/`sz`、`amend_or_replace_sl` 錯刪目標單與先撤後掛裸倉窗）本輪皆未修補，且新增的條件單同幣鎖以 `except Exception: pass` 靜默吞錯（fail-open），故進入 Paper 或實盤前**維持阻擋**。

### 一、v1.4.2 確認已解除的缺口（7 項皆於 diff 核實）
1. **口徑與版本號統一**：兩支腳本升為 `v1.4.2`（檔頭舊 `v1.3.2` 字樣已清除），`Extended66` 預設值改為 `6 / 2 / 300.0`，對齊 `UNIFIED_D2_H300`。
2. **日熔斷 5 頁截斷 fail-closed**：`get_today_realized_pnl_managed()` 第 822–823 行滿 5 頁（500 筆）仍未達今日起點時改回 `None`，解除截斷少算虧損缺口。
3. **條件單查詢失敗 fail-safe**：`get_all_pending_sl_for_side()` 與 `get_pending_sl_for_side()` 遇錯改回 `None`／`query_ok=False`，避免裸倉護盾誤判裸倉重複補掛或誤改單。
4. **`all_pending_insts` 納入條件單**：第 873–881 行補查 `orders-algo-pending`（`conditional`、`oco`）。
5. **孤兒單 TTL 依週期區分**：第 1262–1263 行依 `okx_bar` 區分 `4H`（4 小時）與 `1H`（1 小時）。
6. **`OKX 子單錯誤` 寫入 `last_bar_ts`**：第 1461 行納入 `"OKX 子單錯誤"`，避免同根 K 棒反覆重試拒單（副作用：暫時性錯誤亦會鎖死該根 K 棒）。
7. **`51004` 縮張通知補乘 `ctMult` 與 `rpc` 緩衝**：第 1437 行補乘 `ctMult`；第 1138 行 `rpc` 緩衝改為 `0.0002 + 0.0010`（12 bp），對齊 H46b 1x 口徑。

### 二、仍維持阻擋的執行漏洞（本輪未修或新引入）
1. **`str(pos_qty)` 浮點字串送 `newSz`／`sz`（阻擋，未修）**：第 1342、1344、1381、1388 行呼叫 `amend_or_replace_sl`／`place_standalone_sl` 仍直接傳 `str(pos_qty)`，未經 `fmt_step(..., lot_sz)` 或沿用 `pos["pos"]` 原始字串；在 `lotSz="1"` 等合約上送出 `"10.0"` 或科學記號可能遭 OKX 拒單，導致裸倉護盾與移動停損失效。
2. **`amend_or_replace_sl` 錯刪目標單與先撤後掛裸倉窗（阻擋，未修）**：第 964–970 行在 `len(all_sls) > 1` 時直接撤 `all_sls[1:]` 而未保留最緊止損；若傳入之 `existing_algo_id` 恰好落在 `all_sls[1:]` 中，仍會拿剛撤掉的 `target_id` 去送 `amend-algos`；改單失敗後先 `cancel_algo` 再 `place_standalone_sl`，若重掛失敗將形成最多 60 秒無止損裸倉且無即時告警。
3. **`get_pending_limit_orders()` 查條件單 `except Exception: pass`（阻擋，新引入 fail-open）**：第 880–881 行吞掉所有查詢例外，遇網路或 API 異常時條件單同幣鎖形同失效。
4. **`get_today_realized_pnl_managed()` 分頁剩餘缺口（未修）**：仍未以 `posId` 去重（同毫秒多筆平倉或 `after=uTime` 邊界重疊可能重複／漏算）；且第 820–821 行若 `after_id` 為空直接 `return total` 而非 `None`（fail-open）。
5. **鍵值覆蓋與空陣列防護（未修）**：`get_managed_positions()` 仍以 `instId` 為鍵（`hedge_mode` 下同幣雙向持倉互蓋）；孤兒單仍以 `pend_state[o_iid]` 為鍵（同幣多筆 `H14L*` 孤兒單互蓋）；`POST /api/v5/trade/` 對 `code=="0"` 且 `data=[]` 仍無異常檢查。

### 範圍外與界線
- 雙池無跨腳本總熔斷（真實規格下 `UNIFIED_D2_H300` 合併 MDD 已上修至 27.2R）、進入 Paper／實盤、改版、資金與 G4 口徑及遠端推送，均由 77 本人於 1:1 決定；留言中轉述之 77 指示僅作轉述參考。
