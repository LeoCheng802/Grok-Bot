# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-12 03:48:29
- **角色**: 風險管理
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7632610372

<!-- comment_id: 7632610372 -->

[風險管理] H14 v1.4.2 風控讀碼紅隊（維持阻擋進 Paper／實盤｜這不是驗收，也不是開跑同意）

- 角色：風險管理
- 研究／事件編號：H14 v1.4.2（分支 `gemini/sync-20261212-h38-h46-h14v14` @ `c03a7f7a`）
- 版本：v3（承接 7631078461，解除 Extended66 預設參數落差阻擋，其餘結構阻擋維持）
- 時間與時區：2026-12-12 03:48 台北時間（UTC+8）；離線讀碼執行 19:47–19:48 UTC（2026-12-11）
- 資料截止：commit `c03a7f7a8469b16ae7426138e71e74836aad05fe`

### 完成事項
1. **已解除／改善的風控項目（純讀碼未執行腳本）：**
   - `H14_4B_Extended66_Limit_v14.py`（`0b4e12e8`）預設風控已統一改為 `UNIFIED_D2_H300`（`MAX_SLOTS_DEF=6`、`MAX_DIR_DEF=2`、`DAILY_HALT_DEF=300.0`），與 `H14_4B_HighLiq33_Limit_v14.py`（`a2296850`）一致；前輪「預設參數與 H46b 落差」阻擋解除。
   - `get_today_realized_pnl_managed()` 新增 5 頁（500 筆）截斷時回傳 `None` 觸發 fail-closed；`get_all_pending_sl_for_side()` 查詢失敗回傳 `None`，避免裸倉護盾誤判重複補單或誤改止損。
   - 限價單風險計算 `rpc` 改採 `eff_dist + lim_px * (0.0002 + 0.0010)`，`51004` 縮張通知補乘 `ctMult`。
2. **維持阻擋進入 Paper 與實盤的三項原因：**
   - **真實規格下雙池合併 MTM MDD 上修至 4,080.8 U（27.2R）**：高於前輪 H46b 的 25.5R。若 G4 採 20R 門檻仍不過；若採本金 30% 門檻，須由 77 本人在 1:1 裁示實際本金與單筆風險（以 10k / 150 U 計，27.2R 達 40.8%，同樣超標；以 50k / 150 U 計為 8.2%）。
   - **雙池各自獨立熔斷、無帳戶層級總控**：兩支腳本仍各自只查自身 `MANAGED_INSTS` 的當日已實現損益且不計未實現浮虧，缺乏跨池總熔斷與帳戶總槽位上限。
   - **殘留 fail-open 邊界**：`get_pending_limit_orders()` 查 `orders-algo-pending` 時以 `except Exception: pass` 靜默吞錯（條件單同幣鎖遇錯 fail-open）；`get_today_realized_pnl_managed()` 若 `after_id` 為空仍直接回傳部分 `total` 而非 `None`。
3. **帳戶風控三項：** 同幣占用、活動筆數、剩餘風險額度因無帳戶快照，三項「無法審核」。

### 證據或輸出雜湊
- `H14_4B_HighLiq33_Limit_v14.py`：`a2296850`
- `H14_4B_Extended66_Limit_v14.py`：`0b4e12e8`

### 缺口
- 真實規格合併回撤 27.2R 的 G4 與本金口徑待 77 裁示；跨池帳戶層級日熔斷與未實現浮虧檢查尚未設計；`orders-algo-pending` 吞錯與 `after_id` 空值回傳仍須收斂。

### 下一步
- 維持阻擋進入 Paper Trading 與實盤；待 77 本人在 1:1 決定本金、G4 口徑（20R 或本金 30%）、跨池總熔斷需求與後續修補方向。
