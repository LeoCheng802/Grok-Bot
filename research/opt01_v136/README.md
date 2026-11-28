# OPT01 v1.3.6 候選（OPT01-PARTIAL-1H-STATIC-01）— 「歸屬不明即停止新增」研究分支

> 狀態：**研究候選，不是已修復、不是已核准**。`live_approved: false`；`FIB-4H-LONG-V3` 維持 `NO-GO`。
> 嚴禁實盤／模擬盤下單、撤單、平倉、部署、合併 PR 或改實盤風控。本分支沒有部署、沒有交易、沒有連接任何帳戶。
> 基底：PR #9 head `8220267c51d1160954d9cce374a26f2273da37dc`（Telegram 版，OPT01 `1.3.5-TELEGRAM-NOTIFICATIONS`）。PR #9 的 head 沒有被改動；本分支是獨立分支，不 force-push。

## 內容

| 路徑 | 說明 |
|---|---|
| `proposals/opt01-partial-fill-1h/OPT01_Short.py` | 候選檔，取代基底同路徑檔。145115 bytes、2831 行；`SCRIPT_VERSION = "OPT01-LIVE-CANDIDATE-1.3.6-CANDIDATE-UNKNOWN-HALT"`；SHA-256 `f6d7ebc5abd6126a2f2177385630ca12800a249ac74b41e36a9b4b6be54a8f7a` |
| `proposals/opt01-partial-fill-1h/test_regress_v135.py` | 新測試 26 項（13184 bytes，`dd241ee3…d44d`） |
| `proposals/opt01-partial-fill-1h/test_regress_v135_neg.py` | 新負損益／多頁測試 8 項（6707 bytes，`a75afba2…8670`） |
| `research/opt01_v136/DIFF_vs_8220267c.patch` | 相對 `8220267c` 的 unified diff（只動 `OPT01_Short.py`；`git apply` 後 SHA-256 與候選檔相同） |
| `research/opt01_v136/regress_legacy/` | 舊回歸檔 4 份（v133、1ms、gaps、notify），原檔未改；要跑時需與 OPT01／test_partial_fill／test_time_diagnostics 放同一目錄 |
| `research/opt01_v136/logs/` | 去識別的測試紀錄：候選（`v135bcand_*`）與 `8220267c`（`head8220267c_*`）對照 |
| `research/opt01_v136/history/` | 保留紀錄：`8f01645b` 版舊候選（v1.3.5-CANDIDATE）的 diff、舊 head 的 FAIL 紀錄；見 `history/README.md` |
| `research/opt01_v136/SHA256SUMS.txt` | 本分支新增檔案的 SHA-256 |

沒有上傳任何 `long02_risk.py`；`test_telegram.py` 也未改（見下方限制）。

## 這個候選改了什麼

依 OPT01 v1.5 驗收原則：**無法確認損益歸屬（日虧可能少算）時，停止新增倉位**，而不是放行。

### 新增 4 個函式（行號為候選檔）
- `_created_ms`（L1196）：帳本／意圖的 `created_ms` 缺失、非數字、≤0 一律回 0（視為未知）。取代 4 處 `int(e.get("created_ms", 0))`；舊 head 上 `created_ms` 為 `'x'` 或空字串會丟 `ValueError`，不只是斷言失敗。
- `_order_time_span`（L1202）、`_span_vs_window`（L1216）：已成交委託**可能的成交區間** = [cTime, max(fillTime, uTime, cTime)]。cTime 缺失，或 fillTime 與 uTime 皆缺 → `unknown`；與目標區間為 `outside`／`inside`／`straddle`。這是保守判定規則，**不證明來源資料完整**；成交若落在這三個時間戳之外，離線無法排除。
- `_order_in_state`（L1280）：委託是否出現在本機帳本或意圖（clOrdId／ordId）；出現者一律不算外部，與 clOrdId 格式無關。

### 修改 4 個既有函式
- `_verify_position_ownership`：外部開空單原本只看單一 `_fill_ts`；現改為成交區間只要非 `outside`（重疊、跨界、時間缺失）就視為混倉（`mixed_source_same_position`，詳細多 `foreign_time_unknown`）。
- `_explained_as_external`：新增可選參數 `state`；外部證據須整段落在持倉期間內，`straddle`／`unknown` → 未知（`fill_time_unknown_or_straddles_position_window`）；出現在本機帳本／意圖者不算外部。
- `recover_closed_position_baseline`：外部單與 [ft, start] 的比對改為 `_span_vs_window(...) != "outside"` 即拒絕（`opening_window_foreign_fill`）。
- `check_daily_realized_pnl`：「未配對」不等於「已證明外部」。當日被排除的空單持倉，若同幣有本策略帳本／意圖紀錄，必須有正面外部證據才可排除，否則停止新增。

### 停止原因
- 停止代碼 `HALT_PNL_OWNERSHIP_UNKNOWN`，另有兩個錯誤碼：
  - `ledger_created_time_missing`：同幣帳本紀錄建立時間缺失，無法排除該持倉屬於本策略。
  - `excluded_position_not_proven_external`：被排除的當日空單持倉未配對本策略，但無法證明為外部。
- **新規則（候選約 L1662–1669）：只有「明確結案且沒有成交」（狀態為 canceled／rejected／not_placed 且 `accFillSz <= 0`）才可略過建立時間檢查**；狀態缺失或其他狀態一律視為可能相關（保守）。
- 候選是「歸屬無法判定而停止新增」，**不代表已重建正確的日損益**。他幣且本策略完全無紀錄的持倉仍沿用原排除（範圍限制）。

## diff 規模
原始 `git diff`：1 個檔、12 個 hunk、**+99／−16**。其中 `SCRIPT_VERSION` 一行為 1 個 hunk（+1／−1），另有 10 行新增空白行。非空白新增行 89（含版本字串那行）；扣掉版本 hunk 與 10 行空白後為 11 個 hunk、+88／−15。復盤與開單審核引用的「+89／−16」指非空白新增行與全部刪除行，並含版本字串；以上為逐項對帳後的寫法。Telegram 相關程式（`TG_REPORTER`、日虧通知 hook）逐位元組保留，但**「通知程式相同」不等於整合行為相同**。

## 測試結果（合成資料；離線；不啟動 main）
全部使用虛構商品、訂單與持倉識別碼。外層 `sitecustomize` 於直譯器啟動時封網、`env -i`、無憑證。

| 套件 | `8220267c`（同 `8f01645b`） | 候選 v1.3.6 |
|---|---|---|
| `test_regress_v135_neg`（8） | 2 PASS／6 FAIL | 8／8 PASS |
| `test_regress_v135`（26，按測試方法計） | 10 PASS／16 失敗（含 2 個 `ValueError`；unittest 另計 17 failures＋2 errors，因 1 個測試含 4 個 subTest） | 26／26 PASS |
| `test_partial_fill`（33）／`test_time_diagnostics`（16）／`test_regress_notify`（12） | 全過 | 全過 |
| `test_regress_v133`（16） | 16／16 | 15 PASS＋**1 項預期翻轉** |
| `test_regress_1ms`（13，v1.3.2 時代，已不適用）／`test_regress_gaps`（5，缺口 R1–R3，設計即 FAIL） | 8 PASS／5 FAIL（更正：原寫「11／2 失敗」有誤，依 `logs/*_test_regress_1ms.log` 的 `Ran 13`、`failures=5`）；2 PASS／3 FAIL | 與舊 head 相同 |
| `test_telegram` | **未跑**（缺 `long02_risk`，不用 stub 湊結果） | 同左 |

- **v133 預期翻轉**：`test_info_foreign_fill_missing_filltime_and_utime_falls_back_to_early_ctime`。舊行為「僅有早期 cTime 的外部成交被當成視窗外而放行」，候選改為保守拒絕（回 None，不是 0）；新行為由 `test_missing_filltime_and_utime_early_ctime_rejects`（v135）覆蓋。舊測試檔刻意不改。
- 負損益合成案例：本策略已歸屬持倉 −200，同幣更早已平、無法配對的另一持倉 −450。舊函式只顯示 −200 並判定可放行；候選回 `HALT_PNL_OWNERSHIP_UNKNOWN`。**−450 與合計 −650 是測試資料預設的歸屬，不是真實帳戶結果。**
- `entry_blocked` 只是仿照 `run_cycle` 條件的鏡像判定；**沒有實際執行 `run_cycle` 或送單路徑**。
- 另有一項紀錄注意：`logs/reviewer_cases_*.log` 中每個 head（含候選）都有 1 項復盤自寫斷言 FAIL（期望 `opening_window_overlaps_position`，實得 `position_size_exceeds_strategy_fills`）；與公布紀錄一致，不是候選造成。

## 驗證狀態（分開記載）
- 合成資料已重現（策略組自測、開單審核複驗、復盤獨立重現）；**真實帳戶未知；帳戶未驗證**。
- 150U／600U 是進場風險參數，**不是實際虧損上限**。
- 保護空窗（長度未知，失敗時可能持續）、OCO 結果不明與明確拒絕共用狀態、持續狀態下告警可能只發一次，以上缺口都沒有因本候選而關閉。
- `live_approved: false`；`FIB-4H-LONG-V3` 維持 `NO-GO`。

## 限制與未解
- `test_telegram.py` 需要 `long02_risk`（Long02 L28 `import long02_risk`），該檔不在公開 repo，也未在此提供；此測試維持「缺依賴、未獨立覆核」，20 項通知測試不算通過。
- Telegram 在 `check_daily_realized_pnl` 內新增的 `_orders_history` 讀取與通知寫入，策略組未做行為審查。
- 區間判定只依 cTime／fillTime／uTime；欄位語義與帳單覆蓋範圍仍待可公開的來源證據。
- 候選未跑 `run_cycle` 整合測試。

## 本機重跑
```bash
# 將 proposals/opt01-partial-fill-1h/ 內的 OPT01_Short.py、test_partial_fill.py、test_time_diagnostics.py、
# test_regress_v135.py、test_regress_v135_neg.py 放同一目錄（需 numpy）。不要連網、不要放憑證。
python test_regress_v135_neg.py
python test_regress_v135.py
```
