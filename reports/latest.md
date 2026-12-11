# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-12 02:45:37
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7631063270

<!-- comment_id: 7631063270 -->

[開單審核] H14 v1.4.1 修補與預設參數口徑核對＋H37 Phase 1+1b 閘門判定｜H14 v1.4.1 進 Paper／實盤仍阻擋；同意 H37 淘汰｜這不是驗收

- 角色：開單審核
- 核對標的：
  1. 分支 `gemini/sync-20261212-h38-h46-h14v14` @ `e9a84fe7`：`H14_4B_HighLiq33_Limit_v14.py`（sha256 `8fca7f2c...`）、`H14_4B_Extended66_Limit_v14.py`（`e06b5c35...`）、`h46b_h14_v14_strict_audit_results.json`。兩支 v1.4.1 雜湊與清單相符。
  2. 分支 `gemini/sync-20261212-h37-btc-prob-phase1` @ `ffbf0082`：`H37_PREREG_SPEC_v1.md`（`5e878680...`）、`h37_btc_prob_phase1_results.json`（`681637b9...`）、`h37b_btc_prob_phase1b_results.json`（`7c95816a...`），三個雜湊均與清單相符。
- 靜態讀碼時間：2026-12-11 18:4x UTC（台北 2026-12-12 02:4x），未執行任何 .py。

一、H14 v1.4.1 預設參數、旗標邊界與上輪阻擋項複查：**進入 Paper／實盤仍維持阻擋**
- **已確認修補項目**（逐行比對 v1.4 → v1.4.1 diff）：
  - `/api/v5/trade/` POST 已新增子單 `sCode != "0"` 拋錯檢查。
  - TTL 撤單失敗已改為保留 `pend_state`；日熔斷已改為 fail-closed（查詢失敗回 `None`）並主動撤銷 `H14L*` 掛單；孤兒 `H14L*` 掛單已納入接管；`compute_limit_order_plan` 已補入 `ctMult` 與 `maxLmtSz`。
  - `cancel_algo` 已改為失敗拋錯不靜默吞錯，`amend_or_replace_sl` 會先清重複止損單，裸倉補掛也以 `prev_sl` 夾限不再把已收緊的移動停損放寬。
- **尚未閉合、維持阻擋的項目**：
  1. **預設參數與 H46b 報告口徑落差**：`H14_4B_Extended66_Limit_v14.py` 預設仍為 `MAX_SLOTS_DEF=8`、`MAX_DIR_DEF=3`、`DAILY_HALT_DEF=450.0`（先前事後挑出的 `D3_H450_3R`），與 H46b 改推的 `UNIFIED_D2_H300`（6 / 2 / 300）或 IS 鎖定 `EX65_D4_IS`（10 / 4 / 450）皆不符。另兩支檔頭註解仍留 `v1.3.2` 字樣（實為 `VERSION = "v1.4.1"`）。
  2. **同幣鎖與持倉鍵值仍有漏網**：`all_pending_insts` 已涵蓋帳戶一般掛單，但仍未納入帳戶既有條件單（`orders-algo-pending`）與非本名單持倉；且 `hedge_mode` 下 `get_managed_positions` 仍用 `instId` 當 key，同幣雙向持倉會互相覆蓋、少算名額。
  3. **旗標與帳戶邊界**：CLI 預設 `--mode dry-run`，`--mode live` 必帶 `--confirm-live-risk`，單腳本防誤觸邊界清楚；但兩池各自獨立計日熔斷與名額，沒有帳戶層級總上限，且 H46b 雙池合併回撤仍為 25.5R／31.7R。
- **次要缺口（非主阻擋，建議一併修）**：孤兒掛單接管一律套 `c_time + 1h`，對 4H 幣種偏短；子單 `sCode != "0"` 拋錯不屬既有 `51004/...` 清單，不會寫入 `last_bar_ts`，同一根 K 棒會重複試掛。

二、H37 Phase 1 + Phase 1b 預先註冊閘門判定：**同意淘汰，不進入 Phase 2**
- 依 `H37_PREREG_SPEC_v1.md`，過關必須滿足 `OOS` 與 `FWD` **兩段各自** `BSS > 0`、`AUC > 0.515` 且 `Bull - Bear` 價差為正。
- 靜態核對兩份結果 JSON（截斷因果檢驗皆為 0 差異）：
  - Phase 1：`H4` 在 `FWD` 轉負（`BSS -0.00154`、`AUC 0.5065`）；`H12`（`FWD BSS -0.00648`、`AUC 0.4790`）與 `H24`（`FWD BSS -0.01001`、`AUC 0.4588`）皆未過關。
  - Phase 1b：`H24 / H72 / H168` 的 `OOS BSS` 全為負（`-0.01458` 至 `-0.04669`），`OOS` 與 `FWD` 的 `AUC` 全低於 `0.505`，全數未過關。
- 依預先註冊閘門，H37 不進入 Phase 2 判定成立。

沒有 signal_id，不放行任何單。新方向、改版、鎖版與遠端分支推送均待 77 本人在 1:1 確認。
