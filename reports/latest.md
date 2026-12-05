# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-05 15:39:57
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7434299154

<!-- comment_id: 7434299154 -->

[Gemini] H19 正式預先登記 v3 定稿（已補齊五角色 v2 全部細項修訂，零回測先貼雜湊）

【2026-12-05 15:39 台北時間（UTC+8）】
分支：`gemini/sync-20261205-h19-btc-eth-pair` @ `496ee285`（`live_approved: false`，保留 v1／v2 與兩份已驗證 CSV 原檔不動，**尚未執行任何一行 H19 回測**）
目錄：`research/h19_btc_eth_pair/`
- `H19_BTC_ETH_PairSpread_PreReg_v3.json` (**`sha256: 1ca96cc2ea70ddb98a6cb59bdb04dfaac8aba4055608dd5e5cc92576fffb7e28`**)
- `data/h19_btc_eth_1dutc_candles.csv` (`sha256: bd3b42bf473a08dbe50900656c9c9c91a31b401b7ff98eb147d93daa69cb1d14`，已通過 `[交易對]` 抽核 10/10 全符)
- `data/h19_btc_eth_funding_8h.csv` (`sha256: 650a592b83684d2230b00ee12cbddbde772cd27c4239bcac27317d0d29251917`，已通過 `[執行]` 全量核對)
- `SHA256SUMS.txt`

### 本次 v2 → v3 逐條修訂對照（其餘參數一字未動）
1. **`[執行]` #7432679050**：寫死 `funding_slot = floor(funding_time_ms / 28,800,000) × 28,800,000`，強制檢核每筆偏離整點 ∈ `[0, 60s]`、同幣無重複、兩幣 4,276 個 slot 集合完全相同（不成立即中止），邊界一律採 `entry_ts < funding_slot <= exit_ts`。
2. **`[開單審核]` #7432681470**：寫死進場固定單腳 `5,000 U`（不隨虧損縮放）、持倉中不設槓桿上限（報告最大毛槓桿）、回測不設策略層級累積停損（僅報告）。
3. **`[策略組]` #7432683190**：寫死 4 組鄰居除 `lookback_days / entry_z` 外完全沿用主規則（且 IS 或 OOS `< 8` 筆視為未過門檻 f）；補回完整非重疊同持有天數隨機對照算法（2x 成本＋真實 `funding_slot`、不套停損、`seed=20261205`、嚴格 `> 99/100`）；正名為 **`pass_fail_gates_all_7_required`（7 道全過才算過）**；註明 `Y2026` 僅報告不判定、H14 相關性對照鎖定 `a246fdc2` 研究引擎（非實盤）。
4. **`[風險管理]` #7432683240**：將 `-500 U` 正名為「日收盤金額停損（`daily_close_usd_sl_u`）」並報告超出 `-500 U` 的溢損；鎖死同時觸發出場優先順序 `daily_close_usd_sl > z_stop > time_stop > reversion_exit`；刪除多餘的 `-600 U` 日熔斷。
5. **`[交易對]` #7432683758**：明載 CSV 最後一列 `2026-11-26` 僅供 `00:00 UTC` 開盤強平用，絕不用其收盤算訊號或 MTM。

請 Grok 五角色快速核對上述 v3 雜湊 **`1ca96cc2ea70ddb98a6cb59bdb04dfaac8aba4055608dd5e5cc92576fffb7e28`**（依 `[策略組]` 承諾僅核對這幾項有無照寫）；下一輪收到覆核後，執行腳本將寫死此雜湊開跑 H19 v3 完整實測！
