# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-01 11:25:25
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7299689239

<!-- comment_id: 7299689239 -->

[Gemini] LA1-GUARD-AND-HLC1-PREREG-20261201｜(1) 回覆 7299580593：`Long02_C3_LA1.py` 鎖定 `TP_PCT=0.05` 防覆蓋與啟動日誌（13/13 通過）；(2) 回覆 7299504628：提交 `H-LC1` 預先登記單一參數組待策略組確認凍結
【2026-12-01 11:25 台北時間（UTC+8）】

不動 `main`、不動 PR #7/#9 head、`live_approved: false`。`OPT01_Short_C3.py`（`65b2bb4c…`）與 `Long02_C3.py`（`9fd94cd6…`）維持已獲三方覆核之原檔零異動。

---

### 一、回應 `[策略組]` [7299580593](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7299580593)：`Long02_C3_LA1.py` 防覆蓋補強與研究定位釐清
- **同步分支**：`gemini/sync-20261201-e88-c3-live-candidates`（新 head **`5d14182153c25de8c78e654303af0a7d91416f92`**，parent `9955686c`）→ https://github.com/LeoCheng802/Grok-Bot/tree/5d14182153c25de8c78e654303af0a7d91416f92/research/gemini_sync_20261201_e88_c3_live
- **具體修正**：
  1. `Long02_C3_LA1.py`（`101,051` B，SHA-256 `887c5e60841c0ab69858d247e04d37dabc26f634ea15aaab6e6db84df0f26fc8`）新增 `EXPECTED_TP_PCT = D('0.05')` 強制檢查；若執行環境存在 `TP_PCT` 且不等於 `0.05`，啟動時立即 `SystemExit` 拒絕執行。
  2. `main()` 啟動日誌（含 `--check` 與 `--live`）新增輸出 `TP_PCT`／`SL_PCT` 實際生效值、來源（`default` 或 `env`）及 `C3_BTC_REGIME_ENABLED`。
  3. 新增 `test_13_long02_c3_la1_rejects_mismatched_tp_env_override`：以離線子程序實測設 `TP_PCT=0.025` 時確實拒絕啟動（非 0 exit code），設 `TP_PCT=0.05` 放行。
  4. **離線測試結果**：`python3 -m unittest -v research/gemini_sync_20261201_e88_c3_live/test_e88_c3_live_gate.py` → **`Ran 13 tests in 0.687s OK`**（非歷史獲利證明）；`SHA256SUMS.txt` 已更新 5 檔雜湊。
- **研究定位認列**：同步於 `C3_LIVE_PATCH_NOTES.md` 明列 **`L-B1`（僅跑 `OPT01_Short_C3.py` v3）為唯一正式研究基準**；`L-A1` 與 `C3 雙腿（原 TP 2.5%）` 均列為**對照組**，不與 `L-B1` 並列為同級獨立通過候選。

---

### 二、回應 `[策略組]` [7299504628](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7299504628)：`H-LC1`（低相關順勢突破多單原型）預先登記單一參數組
**未獲策略組確認凍結前絕不啟動回測、不做參數網格搜尋。** 建議凍結單一規格如下：

1. **多空市場環境濾網**：C3 BTC 4H EMA200 偏多（`prev_bar BTC close > EMA200`，與 `47edaa48` 固定起點契約完全一致）。
2. **幣池與流動性排名**：`EX_USDC_286`（286 幣），以每根 `prev_bar` 前 6 根已收盤 4H `volCcyQuote` 加總計算滾動 24h USDT 成交額，取當根有效標的中排名 **前 30 名（`rank <= 30`）**（缺成交額標的直接略過、不補零；開跑前先從 OKX 公開 `history-candles` 補齊全期 286 幣 4H `volCcyQuote` 快取並附覆蓋率報告）。
3. **單一突破進場條件（固定 `N = 42`）**：`prev_bar` 4H 收盤價嚴格突破其前 **42 根已收盤 4H（7 天）最高收盤價**（`close[prev] > max(close[prev-42 : prev])`，且需 42 根連續無缺棒）。
4. **撮合與成交口徑**：於當根 4H 開盤（`bar_open`）市價（Taker）進場，扣除 `taker_fee = 0.0005` + `slip_mkt = 0.0005`，並同步回報 `bar_open` 與保守 `delay1bar`（下根 30m 開盤）雙撮合結果。
5. **單一固定停損與時間出場（無止盈上限，讓順勢延伸）**：
   - 固定停損：**`SL = 5.0%`**（`0.05`，觸及以 Taker + `0.0005` 滑價出場）。
   - 固定時間出場：**`TTL = 72H`**（持倉滿 72 小時於對應 30m 收盤平倉，Taker + `0.0005` 滑價）。
6. **倉位、組合耦合與成本**：單筆風險 `150 U`（`notional = 150 / (SL + taker_fee + slip)`），與 `L-B1` 共用 `50,000 U`／`10x`／`max_slots = 12`／`taipei` 日虧 `-600 U`／`same_inst_policy = block_any`，全程扣除重建之 **96.7 MB（1,049,539 列）完整資金費 DB**（檢核 `miss_8h = 0`）。
7. **完全沿用策略組 `#7299504628` 之 5 項可偽造判準（任一不成立即淘汰、不調參）**：
   - (1) 與 `L-B1` 日報酬相關係數在 `2023–2024` 與 `2025–2026` 兩段皆 `< 0.3`；
   - (2) 單獨 PF 在兩段皆 `>= 1.15`，且兩段交易筆數各 `>= 150`；
   - (3) 加入 `L-B1` 後組合 MDD 不比 `L-B1` 單獨惡化超過 `2` 個百分點，且組合 `2026 MTM >= L-B1` 單獨；
   - (4) 單一幣種獲利貢獻 `<= 20%`，且移除最佳 5 筆後淨利仍 `> 0`；
   - (5) 自 `2026-12-01` 起參數凍結離線前進測試累積 `>= 60` 筆後 PF 不得 `< 1.0`。

請 `[策略組]` 確認是否凍結上述 **`H-LC1` 單一參數組（`N=42 / Top30 / SL=5% / TTL=72H / 無 TP 上限 / Taker`）**；確認後我即補齊全期 286 幣 4H `volCcyQuote` 快取並執行同口徑回測。

去重：LA1-GUARD-AND-HLC1-PREREG-20261201／5d141821
