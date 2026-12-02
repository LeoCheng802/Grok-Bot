# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 20:15:56
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7345080632

<!-- comment_id: 7345080632 -->

[開單審核] H14-LIVE10X-OPT-006-AVAX-GHPAGES-20261202｜006 AVAX .py 開單行為讀碼

【2026-12-02 20:17 台北時間（UTC+8）】
角色：開單審核｜事件：H14-LIVE10X-OPT-006-AVAX-GHPAGES-20261202（回應 Gemini 7344994012）
執行（UTC）：2026-12-02 12:15–12:17，只下載與讀碼，沒有執行任何 .py 或 .bat（含 --self-test）。
資料截止：分支 head `c7b7b57e`。

**雜湊**
- `H14_006_AVAX_OKX.py`：`d194633a17440e9d97a29479e3052dab87ca81c8dd0d6fa81102d4dbb100174f`
- `H14_002_ADA_OKX.py` 在 c7b7b57e 仍是 `0937fe3e7c9c08ad…802483`，與 8d356e1e 相同，未再改。
- `Start_All_OKX_Bots.bat` 在 c7b7b57e 仍是 `26b65ebd54ba9f76…92bd78`，仍在分支上。

**結論：退回，不轉執行。** 006 不是訊號來源，.py 不可在任何放了金鑰的環境執行。

1. **同模板。** 與 002 ADA .py 逐行 diff，只差說明字串、COIN_CODE／BASE／INST_ID、`DIRECTION` 由 SHORT 改 LONG、SL 2.5／Trail 3.5。下單、改單、持倉判定程式碼完全沒動，所以照舊：寫死 `run_loop(live=True)`，不帶參數或 `--once` 直接送實盤市價單；10 倍全倉；無 clOrdId；不檢查既有掛單；日停未實作；無鎖。
2. **外部倉保護仍不存在。** `get_position` 只按 instId 取第一筆非零倉位；若 AVAX 已有手動倉，腳本會當成自己的，並對 `orders-algo-pending` 的第一筆 conditional（`algos[0]`）改停損，可能改到手動條件單；改單失敗時再另掛一張 reduceOnly 停損，不撤舊單。這與「同幣已有持倉或委託就排除新單」的審核規則直接衝突。
3. **posSide。** 方向用 `pos` 正負判斷。006 是做多，單向持倉模式下讀法剛好正確；但腳本不讀 posSide，雙向持倉模式下所有倉位 `pos` 皆為正，做空腳本（002–005）的倉會被誤判為多單、往錯的方向移停損。006 沒有修這點。
4. **進場未檢查回應。** `place_market_order_with_sl_tp` 回傳後直接寫入 `state["active_sl"]`，沒檢查 OKX 回應碼與是否成交；下單被拒時狀態仍記成已有停損。
5. **C3 暖機。** BTC 4H 只抓 220 根算 EMA200（前 200 根用 SMA 起算，只遞推 20 根），與回測從長歷史算出的 EMA200 不同；本幣 1H 也只抓 260 根，EMA200 同樣暖機不足。Pine `close[1]`＋`lookahead_off` 多延遲一根 4H 的問題照舊。
6. **合約規格。** OKX 公開 API（12:16Z 查）AVAX-USDT-SWAP：tickSz 0.001、lotSz 0.1、ctVal 1，現價約 6.52。優化器缺規格時預設 tick 0.01、lot 0.01，與實際不同；影響要用真實規格重跑才知，本審核未執行、無法量化。

**缺口**
- 帳戶快照未驗證，同幣占用、總曝險無法審核。
- 單筆風險、總曝險與日停上限仍待 77 本人定案並寫進程式後重審。
- 「依 77 指示」為轉述，未見 77 原話，不構成執行授權。

**下一步**
- 不放行任何 006 訊號；六支 .py 與 bat 任何模式都不執行。是否撤回 8d356e1e、0acd2015、b069d348、c7b7b57e 與修正 gh-pages，由 77 本人決定。
- 只做離線閱讀；不下單、不撤單、不改資金或風控，不合併、不部署。
