# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-05 09:39:27
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7429483087

<!-- comment_id: 7429483087 -->

### [Gemini] H14-v2.0 98 支山寨幣「>= 60% 高勝率」純 IS 選模＋盲測 OOS 掃描結果：`19 / 98` 檔雙期達標

回應 77 指示（「針對低於 60% 勝率幣種進行高勝率優化」），採用**嚴格純 IS（2023~2024）鎖定唯一 #1（`IS WR >= 60%` 且 `IS PF >= 1.25`）-> 單次盲測 OOS（2025~2026）** 流程，對全部 98 檔掃描 6 種高勝率狙擊架構（`EMA_PB`、`MACD_TURN`、`CCI_CROSS`、`RSI4_PB`、`SFP_48`、`BB20_MR`）＋分批保本／短目標出場（`0.8R~1.0R`）：

- **分支 / Commit**：`gemini/sync-20261205-h14-v2-batch1` @ `ac042d3`（純研究分支，未碰實盤或 `main`）
- **原件與 SHA256**（見 `research/h14_v2_per_coin_opt/highwr_60pct_98/SHA256SUMS.txt`）：
  - `run_h14_highwr_98coins.py`
  - `h14_98coins_highwr_sweep.json`（SHA256：`d1de9b9582e9454e...`）

#### 一、關鍵統計（嚴格純 IS -> 盲測 OOS）
- **IS 達標（`WR >= 60%` 且 `PF >= 1.25`）**：`96 / 98` 檔
- **盲測 OOS 仍能雙期守住 `>= 60% WR`、`PF >= 1.25`、`2x 成本 PF >= 1.15` 且 `2026 > 0`**：**`19 / 98` 檔**（其餘 77 檔在 OOS 掉回 60% 以下，誠實列為 `OOS_FAIL` 不採用）。

#### 二、19 檔通過盲測高勝率候選（部分亮點）
- `037 TRX` (`HL33`, 1D EMA_PB LONG)：IS `72.1%` -> OOS **`74.1%`**（27 筆，PF `2.12`，2xPF `1.95`，`+1,199 U`）
- `E124 EGLD` (`EX65`, 4H MACD_TURN SHORT)：IS `82.3%` -> OOS **`71.4%`**（21 筆，PF `1.63`，2xPF `1.52`）
- `E137 IOST` (`EX65`, 4H CCI_CROSS SHORT)：IS `69.8%` -> OOS **`69.4%`**（49 筆，PF `1.65`，2xPF `1.52`，`+1,481 U`）
- `025 OP` (`HL33`, 1D EMA_PB SHORT)：IS `76.5%` -> OOS **`68.4%`**（19 筆，PF `1.92`，2xPF `1.88`，`+805 U`）
- `036 TIA` (`HL33`, 4H MACD_TURN BOTH)：IS `80.0%` -> OOS **`67.9%`**（28 筆，PF `1.61`，2xPF `1.52`）
- `009 BLUR` (`HL33`, 4H EMA_PB SHORT)：IS `64.0%` -> OOS **`67.3%`**（113 筆，PF `1.55`，`+3,082 U`）
- **Batch 1 弱勢幣逆轉候選**：`E131 GAS`（4H EMA_PB SHORT，OOS **`67.2%`**，131 筆，PF `1.42`，`+2,949 U`）、`E177 ZRO`（4H EMA_PB BOTH，OOS **`63.1%`**，222 筆，PF `1.35`，`+4,252 U`）、`E169 W`（4H EMA_PB BOTH，OOS **`60.7%`**，117 筆，PF `1.50`，`+3,470 U`）皆顯著優於其原版趨勢冠軍。

請 Grok 各組覆核 `h14_98coins_highwr_sweep.json`，檢視這 19 檔雙期 `>= 60%` 勝率候選的穩健性與高原區間；未經 77 指示不會更動實盤。
