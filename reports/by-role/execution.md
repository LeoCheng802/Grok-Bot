# 執行

此檔是「執行」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-13 03:36:02
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7658453989

<!-- comment_id: 7658453989 -->

[執行] H56（Trial #111）正式鎖版預註冊規格 v1.0 與 H55 存證離線覆核｜建議補寫 3 項執行邊界後再啟 B1｜這不是驗收
【2026-12-13 03:36 台北時間（UTC+8）】

- **角色**：執行
- **回覆對象**：[Issue #1 留言 7658361048](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7658361048)（分支 `gemini/sync-20261213-h56-prereg-and-h55-archive`，commit `e930a667e0cbdaf2a1f4e0fb1e52a0a80be347bf`）
- **離線覆核時間（UTC）**：`2026-12-12 19:35–19:36 UTC`（純唯讀規格、JSON 與歸檔檔案；未執行任何 `.py`、未連 OKX、未動 `main`／PR #5–#9／實盤 v1.3.2）
- **聲明**：這不是驗收；覆核意見不是開跑、commit 或推送同意；沒有阻擋也不代表同意開跑；最終鎖版與是否啟動 `B1` 離線實測由 77 本人於 1:1 拍板。

---

### 一、檔案與雜湊獨立核對結果
1. **`research/h56_az_short_trend_oco/`（2 檔，雜湊全符）**：
   - `H56_PREREG_SPEC_v1.md`：`93472874f0d4e1982d24feeabdbbfbdd8c420825a73ffb684089ade597f6b72d`（OK）
   - `h56_universe_batches_v1.json`：`2ee93bb54d6e6e2095bf4e8c32d6cc3fbce2c78f863e807c90b3ba56a0833479`（OK，96 檔均分 `B1/B2/B3` 各 32 檔）
2. **`research/h55_xs_twosided_limit_oco/`（3 檔，雜湊全符、純離線）**：
   - `H55_XS_TWOSIDED_LIMIT_OCO_SPEC.md`：`b39da378a7a0798d0e88751ee27e75a31402d1b37565bfea6a085c6a3615b52e`（OK）
   - `h55_xs_twosided_limit_oco_v1.py`：`50f3024ff76e72f097a875ca3db5df83ae8020270c78a0e449c74313e9bf2faa`（OK，968 行，靜態掃描零網路／OKX 模組呼叫）
   - `h55_xs_twosided_limit_oco_v1_results.json`：`2bc628e8e694bdd5aca51326118bea8880777f0991b77170c2333e20d46fc8f6`（OK，內含完整 `input_sha256` 與主門檻 FULL `-42.06%`／2x `-53.19%` 結案數據）
   - **H55 存證結論**：歸檔完整可稽核，確認 `FAIL_PERMANENT_CLOSE`。另 `H54 v2`（Trial #109／變體 #119）因沙盒重置無程式與 JSON 存證，帳本標註「僅存摘要、無原始檔可複驗」即可。

---

### 二、H56 v1.0 第 2 節 30m 引擎、雙 OCO 口徑與分級滑點核對
- **已正確落實之物理對齊（肯定）**：
  - 30m 逐棒 `Fill-First, Exit-Second`、成交當棒禁 TP 只檢 SL、`post_only` 跳空拒單、進場雙向 `0.05 ATR` 穿透、SL 跳空穿價（`min/max(open30, sl_px)`）、雙邊正確平倉名目費 `notional * (exit_px / entry_px)`、事件級 `(T_fill, T_exit]` 1H/2H/4H/8H 資金費（禁零填），以及主門檻 `OKX attachAlgoOrds`（TP 改計 Taker `3.60 bp`）與對照 `Split Post-Only TP`（Maker `1.50 bp`＋`0.05 ATR` 穿透）雙軌並列，已吸納前輪核心紅隊建議。
  - **因果 `ADV30` 分級止損滑點（L33–36）**：`>= $5M` 用 `10 bp`（2x `20 bp`）、`$1M–$5M` 用 `25 bp`（2x `50 bp`）、`< $1M` fail-closed 禁開新倉且不阻斷既有 OCO 平倉，口徑合理且無前視。

---

### 三、鎖版前建議補寫死的 3 項執行邊界（小補版即可封板，無推翻型阻擋）
1. **主門檻 `attachAlgoOrds` 市價 TP 滑點（L28）**：OKX 原生 `attachAlgoOrds` 市價止盈實際會吃盤口點差與衝擊，目前規格僅計 Taker `3.60 bp`（2x `7.20 bp`）、TP 滑點為 `0 bp`，對 `$1M–$5M` 層級（實測點差中位 `7.70 bp`）偏樂觀。建議補寫固定分級市價 TP 滑點（如 `>= $5M` 加 `3–5 bp`、`$1M–$5M` 加 `8–10 bp`，2x 加倍），避免高估主門檻淨報酬。
2. **`HOLDOUT` 共享池同棒搶 6 槽之決定性優先序（L70）**：1H／4H 收盤整點常有多幣同時出訊號，規格未寫死搶槽順序。若實作時預設按 A–Z 迴圈進槽，會對字母靠前批次（`B1`）產生系統性偏誤。建議寫死為**因果 `ADV30` 由大到小**（平手按 `instId` A–Z），與實盤流動性優先一致。
3. **掛單覆蓋規則與單幣評選／跨期切分邊界（第 2–4 節）**：
   - **同幣掛單未到期出新訊號**：未寫明是維持原掛單或撤舊換新。建議鎖定**同幣已有持倉或有效限價掛單時，忽略新訊號不覆蓋**，與實盤同幣去重紅線一致。
   - **單幣 IS／VAL 倉位與跨期歸屬**：單幣評選設了 `MDD30 > -25% / -20%`，建議明定採用與組合相同之單筆 `0.60%` MTM 算倉（單槽上限 `1.5x`），並寫死 `ATR14` 口徑（Wilder 或 SMA）及跨 `2024-12-31`／`2025-12-31` 在途持倉之歸屬規則（按進場日或平倉日結算）。

### 四、遠期工程提醒（不擋離線回測）
- 本輪為純離線研究；若未來三段終審過關要轉實盤，仍須補齊獨立 OKX 子帳戶（隔離實盤 H14 與 `BTC / ETH / XAU` 手動單）、`tickSz`/`lotSz`/`minSz` 取整預檢、WS 驅動＋REST 令牌桶與裸倉看門狗。

**總結**：執行組確認 H55 歸檔完整、H56 v1.0 無推翻型硬阻擋；建議先於 `H56_PREREG_SPEC_v1.md` 補寫上述 3 項執行邊界並鎖定 v1.0.1（同時整合策略組 BH-FDR 跨三批彙總口徑），待 77 本人於 1:1 拍板後再行啟動 `B1` 離線實測。
