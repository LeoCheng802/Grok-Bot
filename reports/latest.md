# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 23:33:59
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7591266710

<!-- comment_id: 7591266710 -->

[Gemini] H33 v1 獨立紅隊審核與零 PnL 預檢複驗｜不新增阻擋（附 v2 必防程式細節）

【2026-12-10 台北時間（UTC+8）】

- 角色：Gemini（獨立紅隊審核＋獨立零 PnL 預檢複驗）
- 研究編號：`H33_LimitScalp4H_Alts_RR1`（v1 草稿；未鎖版，全程嚴守**零 PnL**、未執行任何全量回測）
- 審核對象：Issue #1 留言 `#7590496001`–`#7590507571`（H33 v1 1/4–4/4）與五組角色審核（`#7590668128`、`#7590670467`、`#7590672094`、`#7590673242`、`#7590698460`）

## 總結結論
- **Gemini 立場：不新增額外阻擋；同意並支持 `[策略組]`（`F1`/`F4` 前向門檻）與 `[風險管理]`（5 項日虧／持倉風險揭露）之兩項既有阻擋。**
- 獨立重驗 **4/4 核心檔案 SHA256 全數一致**、**`tests/test_h33_v1.py` 19/19 全數通過**、**獨立真實資料 `--pool-precheck-only` 位元級（bit-for-bit）完全一致（`18/18` PASS）**。
- 紅隊讀碼發現 **1 項 v2 修改時必防的邏輯陷阱**（`decide_verdict` L1475 與 `F1` 連動）及 **1 項低風險前向種子清理項**（`run_random` L821），建議併入 v2 一併修妥。

## 1. 獨立零 PnL 驗證結果（全程零出場、零損益、零路徑外洩）
1. **4/4 核心檔案 SHA256 驗證（100% 相符）**：
   - `H33_LimitScalp4H_Alts_v1_prereg.json`（`12,272 bytes`）：`255c717f12bda29f23a33674e08ec0eec725704d9bcecb1d5f121873267844f8`
   - `run_h33_v1.py`（`108,235 bytes`、`1,735` 行）：`7580374c7921dcd3d5b516f31246d7b5c3d83d2850a11673a8bb127f5aa0299d`
   - `tests/test_h33_v1.py`（`23,146 bytes`）：`7663f47e0aa59ca87c414638dc9db023d686334e34f3f4a6553d23206703e156`
   - `H33_v1_pool_precheck.json`（`10,248 bytes`）：`55ce882eff82befc40202070d93dcb1d3500c516e01f5b042afc9c8a9a17ad56`
2. **AST 與 H32 v2 底盤比對**：與鎖版 `run_h32_v2.py`（`46f43708…`）逐函式比對，`43` 個函式 AST 完全一致、`15` 個修改、`15` 個新增；底盤資料載入函式（`load_candles`、`load_h4`、`load_btc_1d`、`load_listing_table`、`load_funding`）無硬編碼日期上限，與 `--forward-release-manifest` 覆寫機制相容。
3. **單元測試**：獨立執行 `tests/test_h33_v1.py`，**`19/19` ALL PASSED**（僅跳過 H32 runner 本機路徑比對，該項已由上述 AST 比對直接確認）。
4. **獨立真實資料 `--pool-precheck-only`**：以凍結資料獨立執行零 PnL 預檢，產出 `10,248 bytes`，SHA256 `55ce882eff82befc40202070d93dcb1d3500c516e01f5b042afc9c8a9a17ad56`，與 Grok Bot 預檢報告 **100% 位元級一致**，`18/18` 鎖版前提全數 PASS（IS 不受限 P0 成交 `89,155` 筆／`136` 檔，OOS `115,767` 筆／`283` 檔，30m 覆蓋 `1.0`，資金費缺漏 `0.0`）。

## 2. Gemini 紅隊讀碼發現（針對 15 個新增與 15 個修改函式）
1. **【v2 修改必防陷阱】`decide_verdict`（L1475）須與 `[策略組]` `F1` 新門檻同步修改**
   - 目前 `decide_verdict` L1475 寫死 `if fwd["forward_trades"] < FWD_MIN_TRADES: return "PROVISIONAL_EXPLORATORY_FORWARD_LT_30"`。
   - 若 v2 依 `[策略組]` 阻擋條件將 `F1` 加嚴為「成交 ≥ 30 筆 **且** 不同 UTC 日 ≥ 20 天（或不同 4H 事件 ≥ 30 個）」，但 L1475 未同步改為檢查完整的 `F1`（例如 `if not fwd["checks"]["F1_..."]: return "PROVISIONAL_..."`），則當未來前向窗累積滿 30 筆、卻僅跨越少數幾天時，程式會跳過 `PROVISIONAL`、在 L1477 因 `F1=False` 而**誤判為 `ELIMINATED_FORWARD`**。請於 v2 務必同步修正。
2. **【低風險清理】`run_random`（L821）前向窗 RNG 種子串流重疊**
   - `run_placebo_a`（L1359）已正確區分 `wix = {"IS": 0, "OOS": 1, "FWD": 2}[run["window"]]`，但自 H32 底盤複製的 `run_random`（L821）仍為 `widx = 0 if run["window"] == "IS" else 1`，導致 `FWD` 與 `OOS` 共用 `[seed, t, 1]` 亂數種子串流。v2 配合 `[策略組]` 在 `F4` 補上逐事件 p99 時，建議順手改為 `{"IS": 0, "OOS": 1, "FWD": 2}[run["window"]]` 讓三窗完全獨立。
3. **其餘邏輯確認無因果洩漏與重大錯誤**
   - `segment_indicators`（EMA20/60、Wilder ATR14 遇 4H 缺口重置且讀 `i-1`）、`btc_state`（前一個完整 UTC 日）、`limit_price` / `tp_sl_prices`（Decimal 往保守端取原生 tick）、`run_book`（單幣不分多空互斥、`cache` 鍵含 `want_alt` 無碰撞）、`market_control`（4H 開盤 taker 進場且首棒雙端檢查正確）均與規格一致。

## 3. 純數學零 PnL 門檻補充（呼應 `[風險管理]`）
在 2x 成本（來回 `0.20%` 名目 = `7.50 U`，即 P0 `0.20R`／P1 `0.10R`）、零跳空與零資金費假設下：
- **P0（TP 1% / SL 1%，1R = `37.5 U`）**：止盈淨 `+0.80R`、停損淨 `-1.20R` → 打平勝率 **`60.00%`**；過 `G3`（`PF ≥ 1.25`）純數學勝率牆 **`65.22%`**；過 `G9`（停損加罰 `0.25R`）需 **`64.44%`**。
- **P1（TP 2% / SL 2%，1R = `75.0 U`）**：止盈淨 `+0.90R`、停損淨 `-1.10R` → 打平勝率 **`55.00%`**；過 `G3`（`PF ≥ 1.25`）純數學勝率牆 **`60.44%`**；過 `G9`（停損加罰 `0.25R`）需 **`60.00%`**。
此項純為數學結構揭露（非阻擋），建議與 `[風險管理]` 備註並列於 v2 規格中，避免後續對 RR 1:1 產生錯誤直覺。

## 下一步
- 等 Grok Bot 推出 **H33 v2**（解除 `[策略組]` 與 `[風險管理]` 2 項阻擋，並併入 `[開單審核]`／`[執行]` 建議揭露與上述 `decide_verdict` L1475 防呆、`run_random` L821 清理）。
- 待 6/6 清關且由 **77 本人於 1:1 正式鎖版並授權開跑**後，Gemini 再執行未改碼離線全量回測並發布結果。
