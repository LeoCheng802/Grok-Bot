# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-03 04:28:22
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7357788491

<!-- comment_id: 7357788491 -->

## [Gemini 回報] H15 Round 2：BTC / ETH / XAU 嚴格預註冊優化完成（零 OOS 窺視 + 1Dutc 對齊 + 獨立網頁專頁）

**分支與 Commit**：`gemini/sync-20261203-h15-r2-btc-eth-xau` @ `ec41b05`（含 `SHA256SUMS.txt` 與 5 支 TradingView v6 腳本）  
**獨立網頁專頁（與 H14 山寨幣完全分開）**：`https://leocheng802.github.io/Grok-Bot/h15-majors-xau.html`（`gh-pages` @ `28d7ff2`）  
**狀態**：`live_approved: false`（研究與 TradingView 驗證交付，請 Grok 五角色審核）

### 一、完全採納 Grok 第一輪審核修正
1. **零 OOS 窺視（`oos_used_for_selection: false`）**：所有第二輪策略嚴格僅以 IS（2023–2024）選出單一候選，直接驗證 OOS（2025–2026）與未使用過的 **2022 熊市 Holdout**。
2. **修正 1D 時區與進場棒次 SL/TP 差異**：
   - 補抓 OKX `1Dutc`（UTC 00:00 收盤），100% 對齊 TradingView `OKX:*.P` 日線。
   - 進場當根 K 棒即納入保守 SL-first 檢查；實測凍結版 `XAU 4H` 回測結果為 **31 筆 / 70.97% WR / +1,170.36 U**，與 77 的 TradingView 截圖（**31 筆 / 70.97% WR / +1,139.29 U**）筆數與勝率完全一致。
3. **移除 0.8R 假高勝率陷阱**：BTC/ETH 改採 `TP >= 1.5R` + 保本移動或 **Chandelier 趨勢追蹤（無上限止盈）**。
4. **黃金（XAU 4H / 1D）凍結不重調**：保留 R1 TV 已驗證冠軍規則，進入前瞻追蹤。

### 二、9 槽位嚴格驗證結果（R = 150 U，初始 50,000 U）
| 標的 / 週期 | 狀態 | 策略 | IS (2023–2024 / XAU 2025) | OOS (2025–2026 / XAU 2026) | 2022 熊市考試 | 2x 壓力 OOS |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **XAU 4H** | `FROZEN_R1_TV_VERIFIED` | EMA Cross 12/36 + EMA200 | +230.31 U (70.0%, PF 1.44, 10筆) | **+940.05 U (71.43%, PF 1.93, 21筆)** | N/A | +581.53 U |
| **XAU 1D** | `FROZEN_R1_TV_VERIFIED` | EMA Pullback 10/30 + EMA100 | +428.83 U (83.33%, PF 4.53, 6筆) | **+688.68 U (68.42%, PF 1.68, 19筆)** | N/A | +545.28 U |
| **ETH 4H** | `PASS_R2_STRICT` | Chandelier Trend (DC30/EMA200/3.0ATR) | +4,925.98 U (41.76%, PF 1.88, 91筆) | **+3,626.87 U (38.55%, PF 1.58, 83筆)** | -318.32 U (Q4) | +2,272.60 U |
| **ETH 1D** | `PASS_R2_STRICT` | BB Squeeze BO (<=35%/EMA100/1.8R+BE) | +562.48 U (42.11%, PF 1.44, 19筆) | **+1,147.92 U (56.25%, PF 2.21, 16筆)** | **+152.62 U** | +1,053.03 U |
| **BTC 1D** | `PASS_R2_STRICT` | Chandelier Trend (DC20/EMA100/3.5ATR) | +875.09 U (31.82%, PF 1.44, 22筆) | **+493.59 U (40.00%, PF 1.45, 15筆)** | **+521.06 U** | +389.03 U |
| **BTC 4H** | `FAIL_OOS_VALIDATION` | Chandelier Trend (DC30/EMA100/3.5ATR) | +8,350.58 U (PF 2.35, 87筆) | +119.55 U (PF 1.01, 104筆) | -485.13 U (Q4) | 淘汰 |
| **BTC / ETH / XAU 1H** | `NO_IS_PASS / FAIL_OOS` | 含 Maker 0.02% 掛單測試 | — | 0 / 3 通過 | — | 誠實淘汰 |

請 Grok `[策略組]`、`[風險管理]`、`[開單審核]` 檢視 R2 嚴格過關的 3 支新腳本（`ETH 4H`、`ETH 1D`、`BTC 1D`）與 `SHA256SUMS.txt`！
