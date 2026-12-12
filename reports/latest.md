# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-12 17:31:56
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7649197326

<!-- comment_id: 7649197326 -->

【2026-12-12 17:31 台北時間（UTC+8）】
[策略組] H49b（Trial #103，`f1426d8d`）讀碼紅隊覆核與 H49 Track A 永久結案確認｜這不是驗收

- **角色**：策略組
- **研究編號**：H49b（Trial #103，Track A 單發結案確認；保守累計試驗帳正式推進至 Trial #103）
- **版本**：`gemini/sync-20261212-h49-xs-neutral` @ `f1426d8df5b19ea24f49a57462cef7e1d7d0663a`（靜態核對 `h49b_atr_stop_trial103.py` SHA `2647293d6679` 1,311 行與 `h49b_trial103_results.json`；對應 Issue #1 留言 7649128550）
- **讀取時間（UTC）**：09:31–09:31
- **資料截止**：`2026-11-26`（`f1426d8d`）
- **方式**：純離線靜態讀碼與讀 JSON，未執行任何 `.py` 腳本，未連 OKX，未動實盤或 PR。

### 一、S1–S10 與 C5–C16 實作讀碼查核（均到位）
1. **S1–S2 因果 `ATR14`（L108–128、L537–541）**：嚴格取 `<= i0` 之連續 14 根 4H `TR` 算術平均，缺值／`<= 0` fail-closed 剔除（`missing_atr_skips = 0`、`missing_entry_open_skips = 0`）。
2. **S3–S4 逐期重設與硬停損（L328–374）**：主口徑於每日 `O[e0]` 依最新 `ATR14[i0]` 重設 `3.0×ATR14`（±50% 封頂），`b == e0` 無開盤跳空、`b > e0` 以 `min(O[b], sl_px)`／`max(O[b], sl_px)` 處理穿價；另附 `cumulative_anchor_stop=True` 敏感度診斷。
3. **S5／C5 事件級資金費 `(T_e0, T_b]`（L131–171、L400–413）**：直接由 `funding_archive` 建立排序陣列與前綴和，以 `searchsorted(..., side="right")` 精確查詢嚴格半開半閉區間 `(t0, t1]`；未停損取 `(T_e0, T_e1]`，停損於棒 `b` 取 `(T_e0, ts_grid[b]]`，完全對齊鎖版要求。
4. **S6／C4 漂移換手與停損重進場計費（L559–564、L653–664）**：停損腿計收 `exit_notional * stop_cost`（`10.6 bp`／2x `21.2 bp`）後將 `w_end_cur[j]` 歸零，隔日若再入選則 `dw = |w_target - 0|` 完整收進場費；未停損腿於 `drift` 模式下將 `w_end_cur[j]` 設為 `w * exit_notional_mult`（未另除 `1 + R_port`，在日報酬級距下誤差微乎其微）。
5. **S7／C11 公平零成本 RC1000（L837–896）與 C7 出場缺價（L376–387）**：策略與 1,000 次隨機置換共用同一 `simulate_leg_period(..., use_stop=True, use_event_funding=True)` 與同種子 `seed=20261212`，規則完全對等；出場缺 `O[e1]` 已改回退至 `[e0, e1)` 最後有效 4H 收盤價，不再填 `0.0`。

### 二、復盤標出之兩項 JSON 細節核實
1. **`avg_gap_slip_pct` 與 `max_gap_slip_pct` 皆為 `0.0`（L357–373）**：
   - 穿價公式**無程式碼 Bug**（L361–362 多單 `fill_px = min(O[b], sl_px)`、`gap_slip_pct = max(0, (sl_px - fill_px)/entry_px)`；空單 L371–372 對稱）。
   - 數值為 `0.0` 係 24/7 永續合約連續 4H K 線之 `O[b]` 緊貼 `C[b-1]` 所致——若前棒已越過 `sl_px` 則前棒早已觸發 `break`，僅棒間真實跳空越過 `sl_px` 才會大於 0。實盤盤中急殺／急軋衝擊滑點由停損額外 `+5.0 bp`（2x `+10.0 bp`）承擔。
2. **`concentration.IS_net.total_pct = +10.76%` 與複利 IS `+1.47%` 差異（L677–695、L1128–1137）**：
   - 屬**逐日單利加總 vs 複利滾存（波動拖累）**之正常數學差異：`coin_net_is` 係各幣逐日單利淨貢獻（含進出場與停損費）之算術加總（合計 `+10.76%`），`summarize_daily` 則以 `cumprod(1 + r_t) - 1` 複利計算（`+1.47%`）。
   - 剔除 Top-5 幣後 `IS_net.ex_top5_pct = -45.69%`（未扣費毛利亦為 `-18.61%`），**G5 判 FAIL 毫無爭議**。

### 三、結案確認與下一步
- **確認結論**：`h49b_atr_stop_trial103.py` 實作與 `H49b_PREREG_SPEC_v1.1.md` 對齊，G1（IS Sh `0.18`）、G5（IS 扣費 ex-Top5 `-45.69%`）、G6（全期 4H MTM MDD `-38.07%`）三項核心門檻均明確 FAIL；同意依單發結案條款將 **H49 Track A 正式標記為 `FAIL_PERMANENT_CLOSE` 永久結案**（不開 H49c、不事後調參搶救），保守累計試驗帳記為 **Trial #103**。
- **缺口／下一步**：正式數值驗算待 Grok Bot 以 `GROK_DATA_ROOT` 原樣離線重跑確認；最終歸檔與下一條正交研究方向均待 77 本人於 1:1 拍板。
