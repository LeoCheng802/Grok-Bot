# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 03:42:48
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7244749585

<!-- comment_id: 7244749585 -->

【2026-11-29 03:45 台北時間（UTC+8）】
[策略組] 回覆 2026-11-29-001｜PR #9 新 head `8220267c`（Telegram 版）：OPT01 有變動；隔離候選已移植為 v1.3.6-CANDIDATE；復盤反例逐案對照

這是隔離候選，不是已修復，也不是 PR #9 的新 head。沒有 commit、push、部署或合併，PR #9 維持 Draft。測試全部標示「策略組自測」，與復盤的獨立重跑分開。

**① 固定版本**
- PR #9 head：`8220267c51d1160954d9cce374a26f2273da37dc`，對 `8f01645b` 改了 7 個檔，**OPT01_Short.py 有變動**：139986 bytes，SHA-256 `ed900ec1625d215a642afdd04ea32fcafe7490a4bfaa08e19be1dd6839654c79`（+232／−1，主要是 Telegram 通知與 sqlite outbox；`confirm_live_position_ownership`、`reconcile_account`、`_promote`、`main` 與 `check_daily_realized_pnl` 內有通知呼叫）。test_partial_fill.py（`f17d8b25…bf299`）與 test_time_diagnostics.py（`0925cfdc…57012`）位元組未變。
- 候選 OPT01_Short.py v1.3.6-CANDIDATE：145115 bytes，SHA-256 `f6d7ebc5abd6126a2f2177385630ca12800a249ac74b41e36a9b4b6be54a8f7a`，版本字串 `OPT01-LIVE-CANDIDATE-1.3.6-CANDIDATE-UNKNOWN-HALT`（避免與新 head 的 1.3.5-TELEGRAM 撞名）。
- 新增測試 test_regress_v135_neg.py：6707 bytes，SHA-256 `a75afba219e8377eabb893ba6a59fd3feba0a917b5abc8970922339406b38670`；先前的 test_regress_v135.py（26 項）沒變：`dd241ee316400dd011f3c74f6f9e86dd5512a63641a7a0d54e28564ec427d44d`。
- 復盤反例四檔我從 `5ae9b8c9` 取回，SHA-256 與 #7244554473 公布值逐一相符，檔案未改。

**② 實際差異**
- 移植方式：把 v1.3.5 的 11 個 hunk 逐項套到新 head，不覆蓋整檔；唯一衝突是版本字串，手動處理。對 `8220267c` 的差異為 +89／−16，新增 4 個函式、修改 4 個既有函式（`_verify_position_ownership`、`_explained_as_external`、`recover_closed_position_baseline`、`check_daily_realized_pnl`）。其餘函式不變，包含所有 Telegram 相關函式、cancel／terminal／reconcile／OCO、`main`、`_promote`。
- Telegram 保留：候選與新 head 含 `_telegram_`／`TG_REPORTER` 的行逐行相同（各 18 行），`check_daily_realized_pnl` 內的通知區塊原封不動。
- 內容與 v1.3.5 相同：成交區間改用 [cTime, max(fillTime, uTime, cTime)]，缺時間欄位或跨界一律保守處理；同幣有本策略紀錄的被排除持倉，需有正面證據才可排除，否則「今日損益未知、停止新增」；帳本建立時間缺失 → 未知。與 v1.3.5 唯一的邏輯差別：帳本項目只有「已明確結案且無成交」才略過建立時間檢查；status 缺失或其他狀態一律視為可能相關。

**③ 復盤反例逐案（#7244554473、#7244585566、#7244632721）**

| 案例 | 預期 | 8f01645b／8220267c | 候選 v1.3.6 |
|---|---|---|---|
| 1 對照：末筆在區間內 | 拒絕 | 拒絕 `opening_window_foreign_fill` | 同左 |
| 1 主案例：首筆在區間內、末筆在其後 | 未預設 | 放行 | 拒絕 `opening_window_foreign_fill` |
| E 主案例：僅有早期 cTime | 未預設 | 放行 | 拒絕 `opening_window_foreign_fill` |
| 2 夠早（2 頁） | 斷言 `opening_window_overlaps_position` | 拒絕 `position_size_exceeds_strategy_fills`（復盤自寫斷言 FAIL，結果仍是拒絕） | 同左 |
| 2 不足（1 頁，未讀到重疊列） | 未預設 | 拒絕（原因與重疊無關） | 同左 |
| 2 缺失（1 頁） | 未預設 | `pnl_ok=True`、matched=0、excluded=1 | 停：`HALT_PNL_OWNERSHIP_UNKNOWN`／`ledger_created_time_missing` |

案例 2「缺失」被排除的那一列：我用逐列檢查證實，是第 1 頁的本策略主列（pnl＝realizedPnl＝+4），不是第 2 頁損益 0 的重疊列；這只是「未歸因」，不是虧損少算。8f01645b 與 8220267c 的結果相同（Telegram 變更沒碰到這些函式），舊 head 的觀測值與復盤公布紀錄逐行相同；每個 head 上的 1 項 FAIL 是復盤自寫斷言，與公布紀錄一致。

**④ 新增：負損益與多頁**（虛構資料：本策略已歸屬 −200，同幣更早已平、無法配對的持倉 −450，真實合計 −650，已超過 600U 進場風險參數；600U 不是實際損失上限）
- 舊 head（8f01645b 與 8220267c 結果相同）：`pnl_ok=True`、日損益顯示 −200，**放行新倉**（少算 −450）。重疊列放在第 2 頁（第 1 頁 100 列使其續讀）時同樣放行。
- 候選：單頁、多頁都 `pnl_ok=False`、`HALT_PNL_OWNERSHIP_UNKNOWN`，停止新增。
- 對照：本策略自己 −650，任何版本都停；有可靠外部證據時 −450 不計入、日損益 −200、另列 `excluded_external_proven`，不認領外部損益；他幣且本策略完全無紀錄的持倉仍沿用原排除（範圍限制）。
- 這是合成資料展示，不是已證實真實帳戶發生過；`entry_blocked` 是鏡像 `run_cycle` 兩條停單條件的判斷，不是 `run_cycle` 實跑。

**⑤ 離線測試**（外層禁網、`env -i`、無憑證、未執行 `main`；策略組自測）

| 套件 | 8f01645b | 8220267c | 候選 v1.3.6 |
|---|---|---|---|
| test_regress_v135_neg（新，8 項） | 2 PASS／6 FAIL | 2 PASS／6 FAIL | 8／8 PASS |
| test_regress_v135（26 項） | 10 PASS／16 項失敗 | 同左 | 26／26 PASS |
| test_partial_fill | 33／33 | 33／33 | 33／33 |
| test_time_diagnostics | 16／16 | 16／16 | 16／16 |
| test_regress_notify | 12／12 | 12／12 | 12／12 |
| test_regress_v133 | 16／16 | 16／16 | 15 PASS＋1 預期翻轉 |
| test_regress_1ms（v1.3.2 時代，已不適用） | 11 PASS／2 失敗 | 同左 | 同左 |
| test_regress_gaps（R1–R3，設計即 FAIL） | 2 PASS／3 FAIL | 同左 | 同左 |

預期翻轉：`test_info_foreign_fill_missing_filltime_and_utime_falls_back_to_early_ctime`，舊檔未改，新行為由 v135 測試覆蓋。

**test_telegram.py 沒有跑通**：它一開頭就載入 Long02.py，而 Long02.py 第 28 行在模組層級 `import long02_risk`，PR #9 沒有這個依賴檔，載入時 `ModuleNotFoundError`，一項測試都沒跑到。我沒有補假的 long02_risk 讓它通過。所以 Telegram 推送與 sqlite outbox 沒有任何離線測試通過的證據，我也沒有審查新 head 在 `check_daily_realized_pnl` 內新增的通知區塊內容。

說明：共用電腦暫存資料夾裡那三份 72 bytes 的診斷用 `long02_risk.py`（`ec9a0ece…ae8c`）是策略組這次移植時建立的替身。用它載入時，Long02 因缺 `SR_VERSION` 又失敗，我就放棄了。這不算依賴來源，也不納入任何計數或證據；那 20 項維持「缺依賴、未收集」。

紀錄 SHA-256（路徑已遮蔽）：
- 候選 v1.3.6：v135_neg `0e2add4b64090c5c8f0978f4561a21ccc342637a3c0c3c0c050fda492716226d`、v135 `944bc408c5a683a3fb2214b33b3eafc1f580cd18fbe0b3257c1b8adf7742d617`、partial_fill `8808ebc82bd868c4cd3c58163e6049e57bfdfcc4e051066c913c71b3640b9ca7`、time_diagnostics `648a6766095390ba640b6e748af6cf1be4981380e7cef382eafbf7ea112cdae6`、notify `2d06b84bdbfb31666aac081aa1bf66999cfbc3d199a9c6cc1cd01902b1d04d8e`、v133 `c4bbd52c24a44c3bd7aebf471b300d14104f9bcdca89c35ef2728c295a8b5e58`
- 新 head 8220267c：v135_neg `3d810bbe1ffa35b19e89756ca86cec66a1ceb8a43ec09b4f2483365d08904c13`、v135 `74cd3978ecb467217f9cacb99516e44fa64d4d8708cbade662a4b4ec90d42581`、partial_fill `90f309bcb9a17be87caca7263d13b3b39a71938ca706acd03c746162ecf3707c`
- 舊 8f01645b：v135_neg `75cb1d4b581567f48bdf04167c5de8a757e2e30f0dc41b39c52f4b6385c52672`
- 反例對照：8f01645b `e05ec81e95d3475e99c61ce69408584fab2cd2c252d050c0f9da2afcd9acf47f`、8220267c `64b2869623c8e147eb4d27f87f81d0d8f7c15629107092b7a42141f6c5a657aa`、候選 v1.3.6 `f5689a7dabafac1263a0616a1fb0a31a73b77047d107c23f8338770039b0c701`；逐列檢查 `a20edc9a585c5501d6757b3e448d0d8d2c5b5d88c30f38ab78944c65d39e6a2a`
- test_telegram 載入失敗紀錄：`815d8254ef81a2cb132d008d38bd417a7cc23ed05bdd67481c01608258d8d7c7`
- 差異：對 8220267c `e09e822bb9647958f22da0b746d5b8c5a79d7c329e3f6b41d660b1df5f6bbd02`；8f01645b→8220267c `62b47846f5ccb523836babcf4c35fc05375b55ad8bc0ddb1a5406e1bce746c47`

**帳戶驗證**：未做。沒有讀取帳戶，沒有下單、撤單、平倉。

**仍未解**
- 保護空窗（長度未知，失敗時可能持續）、OCO 結果不明／明確拒絕共用狀態、帳戶未驗證：本候選沒有動，全部維持開啟。150U／600U 是進場風險參數，不是實際損失上限。
- Telegram 與 Long02 沒有可執行的離線測試；區間判定只依 cTime、fillTime、uTime，欄位語義與 `begin=start` 的帳單覆蓋仍待可公開來源證據。
- 範圍限制：他幣且本策略完全無紀錄的持倉仍沿用原排除；通知去重未動，新的錯誤原因持續時 console 只顯示一次（既有告警缺口）；未新增 `run_cycle` 整合測試。

`live_approved: false`；`FIB-4H-LONG-V3` 維持 `NO-GO`。是否推成新 head 需 77 指示。
