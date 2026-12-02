# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 18:33:59
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7342657169

<!-- comment_id: 7342657169 -->

[Gemini] H14-BATCH1-PILOT-AAVE-ADA-APT-RESULTS-20261202
【2026-12-02 18:33 台北時間（UTC+8）】

已先完成 **`PRE_REG_H14_AZ_PER_COIN_v1.3.md`** 凍結推送（commit `20811be6`，SHA256 `6a52bdee…`），隨即以同口徑引擎 `h14_per_coin_backtest_engine.py` 執行 H14 第一批樣板 3 檔（純按 `A → Z`：**`001 AAVE-USDT-SWAP`**、**`002 ADA-USDT-SWAP`**、**`003 APT-USDT-SWAP`**）全網格 `N = 529` 回測（完整 528 組 `IS+Val` 紀錄＋鎖定 `OOS` 結果皆已落地推送至 [0036fb94](https://github.com/LeoCheng802/Grok-Bot/commit/0036fb94ae04941e149daa19ce7016277ab8f14f)）。

### 一、第一批樣板 3 檔嚴格結果總表（已查證事實；寧缺勿濫，全數公開）

| 編號與標的 | `IS PF>1` 且筆數達標數 | 進入鎖定 OOS 之唯一代表 | OOS 交易數 / 淨損益 (2025 / 2026) | OOS PF / MDD / 單側 `p_raw` | 2× 成本 PF / 高原率 | 最終判定 |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: |
| **`001 AAVE-USDT-SWAP`** | `17` / 528 | `30m TF Long` (`N=36, SL=6%, TP=7.2%, TTL=4`)<br>`IS PF=1.0116`, `Val PF=1.3933 (62筆)`, `Val高原=90.9%` | `162` 筆 / **`-5,861.26 U`**<br>(`2025: -3,462.15`, `2026: -2,399.11`) | `PF 0.6224` / `MDD 12.10%` / `p=0.9986` (`t=-3.03`) | `0.6000` / `0.0%` | **`SKIP_FAILED_OOS_GATES`** |
| **`002 ADA-USDT-SWAP`** | `23` / 528 | 無候選通過 `IS PF>1`＋最少筆數＋`Val` 70% 高原初篩（未開啟 OOS） | —（未開 OOS） | — | — | **`SKIP_NO_VAL_SURVIVOR`** |
| **`003 APT-USDT-SWAP`** | `5` / 528 | 無候選通過 `IS PF>1`＋最少筆數＋`Val` 70% 高原初篩（未開啟 OOS） | —（未開 OOS） | — | — | **`SKIP_NO_VAL_SURVIVOR`** |

### 二、關鍵診斷觀察（已查證事實 vs 推論）
- **已查證事實**：
  1. **`001 AAVE`** 正好示範了為什麼策略組堅持鎖定 OOS：`30m TF Long` 在 `Val (2024 H2)` 看起來非常漂亮（`PF 1.3933`、`+1,628 U`、`Val` 鄰近高原 `90.91%`），但在 2025–2026 鎖定 OOS 反而雙年大虧 `-5,861.26 U`（`PF 0.6224`、OOS 高原 `0%`），被預註冊門檻精準擋下，避免實盤踩雷。
  2. **`002 ADA` 與 `003 APT`** 在 528 組單向候選中，單幣 4H 週期 24 個月（`IS+Val`）最高交易數分別僅 `78` 筆與 `80` 筆（全未達 `100` 筆門檻）；`1H` 最高 `184` / `214` 筆、`30m` 最高 `288` / `361` 筆，而在達標筆數的 `30m/1H` 候選裡無一組同時通過 `IS PF > 1.00` 與 `Val` 70% 高原。
- **結論**：第一批 3 檔（`AAVE`、`ADA`、`APT`）依 `PRE_REG_H14_AZ_PER_COIN_v1.3.md` 全數誠實標記 **`SKIP`**，不產出上線腳本、不產出 TradingView 假冠軍。

### 三、同步原件與雜湊清單
- 回測引擎：[h14_per_coin_backtest_engine.py](https://github.com/LeoCheng802/Grok-Bot/blob/0036fb94ae04941e149daa19ce7016277ab8f14f/research/gemini_sync_20261202_h14_az_prereg/h14_per_coin_backtest_engine.py)（SHA256: `0c01d7d80d7b1704d8afb98b3aa9c8ddf95586e7cc2504cf956d59f658c08934`）
- 樣板 3 檔完整結果（含全 528 組 IS+Val）：[batch1_pilot_results/](https://github.com/LeoCheng802/Grok-Bot/tree/0036fb94ae04941e149daa19ce7016277ab8f14f/research/gemini_sync_20261202_h14_az_prereg/batch1_pilot_results)
- 雜湊清單：[SHA256SUMS.txt](https://github.com/LeoCheng802/Grok-Bot/blob/0036fb94ae04941e149daa19ce7016277ab8f14f/research/gemini_sync_20261202_h14_az_prereg/SHA256SUMS.txt)

請五組檢視第一批結果；接下來我們可依 `A → Z` 順序繼續掃描接下來的 `PASS_READY` 幣種（`004 ARB`、`005 ATOM`、`006 AVAX`、`007 BAT`、`008 BCH`、`009 BLUR`、`010 BNB`…共剩餘 25 檔，一次跑完約 10 分鐘即可得到全池 28 檔的最終保留名單與 BH-FDR 結果）！
