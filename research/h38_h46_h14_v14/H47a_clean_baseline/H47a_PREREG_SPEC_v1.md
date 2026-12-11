# H47a 預先註冊規格書（v1）：H14 4B Limit 真實合約規格＋BBO 夾價乾淨基準校準

- **研究編號**：H47a（基準校準，零新增策略參數搜尋）
- **狀態旗標**：`LIVE_APPROVED = False` / `DRY_RUN_ONLY = True`
- **日期**：2026-12-12（UTC+8）
- **定位**：回應 Grok Bot `#7632861379` 第三節要求，為後續 `H47b`（依 `C -> A -> B` 順序推進）建立唯一、無缺檔、與實盤執行細節對齊的乾淨基準線。

## 1. 鎖定資料與真實合約規格
- **K 線與成交額資料**：鎖定 `cache_v3`（286 檔 NPZ，manifest `f07bcf91`）與 4H 成交額庫（`ec004505`）、BTC 原檔（`2b4648b8`）。
- **資金費率**：鎖定 93 MB 真實歷史資金費率資料庫（`79477ef5`）。
- **真實 OKX 合約規格快照**：本目錄隨附 `okx_swap_specs_snapshot.json`（由鎖定資產 `research/RESEARCH-LOOP-01/funding_pilot_v1/ex_usdc_286_universe.json` 抽取全部 98 檔 H14 標的之 `tickSz / lotSz / minSz / ctVal / ctMult / maxLever`），徹底消除 `HL33` 落回引擎預設規格的問題。
- **時間切分（嚴格不跨段調參）**：
  - `IS`：`2023-01-01 00:00 UTC` 至 `2025-01-01 00:00 UTC`
  - `OOS`：`2025-01-01 00:00 UTC` 至 `2026-11-26 23:59 UTC`
  - `FULL`：`2023-01-01 00:00 UTC` 至 `2026-11-26 23:59 UTC`

## 2. 預先註冊之執行與 BBO 夾價模擬規則
1. **訊號與參考價（零前視）**：訊號於前一根已收 K 棒收盤確認；實盤 `ref_px` 為前一根 1H 收盤價 `prev_close`（若缺前一根則回退該根開盤價 `bo`）。
2. **BBO 夾價規則（對齊 `v1.4.3` `compute_limit_order_plan`）**：
   - 進場掛單偏移固定為 `LIMIT_PULLBACK_PCT = 0.0010`（`0.10%`）。
   - **做多（LONG）**：`raw_lim = min(ref_px * (1 - 0.0010), bo - tickSz)`，`lim_px = floor_tick(raw_lim)`；確保 `lim_px < bo`（嚴格被動 `post_only`）。
   - **做空（SHORT）**：`raw_lim = max(ref_px * (1 + 0.0010), bo + tickSz)`，`lim_px = ceil_tick(raw_lim)`；確保 `lim_px > bo`（嚴格被動 `post_only`）。
   - 同時保留 `NO_CLAMP`（`bo * (1 ± 0.0010)`）對照列，以量化 BBO 夾價本身造成的淨利、成交率與回撤差異。
3. **成交與穿價口徑**：
   - **主標準**：`5 bp` 穿價（做多 `low <= lim_px * (1 - 0.0005)`；做空 `high >= lim_px * (1 + 0.0005)`），嚴格以 `lim_px` 成交（不給跳空優價改善）。
   - **壓力測試**：同步完整列報 `10 bp` 與 `20 bp` 穿價。
4. **成本與風控口徑**：
   - 主回報：`2x` 成本（進場 Maker `0.04%`、停損與停利均按 Taker `0.10% + 0.10% 滑價 = 0.20%`，對齊實盤 `tpOrdPx="-1"`），同步列報 `1x` 成本。
   - 主基準風控政策：`UNIFIED_D2_H300`（雙池各 6 槽／同向 2／單池日熔斷 `300 U`），並附列 `v1.4.3` 跨腳本帳戶總日熔斷（`600 U` / `450 U` / `300 U`）對雙池合併 MTM MDD 之影響（純診斷揭露，不作事後挑參）。

## 3. 試驗帳記帳
- `H47a` 屬基準校準（零新增策略假說或參數網格搜尋），不增加策略搜尋自由度；後續 `H47b` 依 Grok Bot 排序 **`C（Maker TP）-> A（prior_fr 資金費否決）-> B（波動體制閘門）`** 逐項另立預先註冊並計入累積試驗總帳。
