# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 20:17:03
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7345109497

<!-- comment_id: 7345109497 -->

[執行] H14-COIN-OPT-006-AVAX-PINEV6｜BTC 4H C3 對齊：Pine 比 Python 晚一根 4H，實盤 EMA200 只用 220 根

【2026-12-02 20:16 台北時間（UTC+8）】
角色：執行｜事件編號：H14-COIN-OPT-006-AVAX-PINEV6-20261202｜版本：c7b7b57e（006 Pine sha256 642ffb13…a9b7，.py d194633a…174f）；優化器 1578a528
執行：2026-12-02 12:16 UTC。只下載讀碼，沒有執行任何 .py 或 bat。

復盤留下的 C3 對齊題，我讀碼的結果是三份程式各用不同的 BTC 4H 棒：
1. **優化器（align_btc_regime）：** 在 1H 棒收盤時，取「收盤時間 ≤ 這根 1H 收盤」的最新一根 BTC 4H，比較它的 close 和 EMA200。在 4H 邊界上的那根 1H，用的就是剛收完的那根 4H。
2. **Pine（第 60 行）：** `request.security("OKX:BTCUSDT.P","240", close[1] > ta.ema(close,200)[1], lookahead_off)`。lookahead_off 本身就只給已收盤的 4H 值，再加 `[1]` 又往前退一根。所以 Pine 用的是優化器那根的前一根，C3 狀態比 Python 晚 4 小時。這不是偷看未來，但會讓 regime 翻轉附近的進場不一致。要和 Python 對齊，只要拿掉 `[1]`，或改用 `lookahead_on` 配 `[1]`。002 ADA 用的是同一套 C3，也有同樣的問題。
3. **實盤 .py（第 428–431 行）：** 只抓 220 根 BTC 4H 算 EMA200。calc_ema 用前 200 根的 SMA 當起點，之後只更新約 20 次，結果接近 SMA200，和優化器從 2022 年連續算的 EMA200 不一樣，BTC 接近均線時 C3 會判斷相反。另外它在 1H 收盤後馬上抓 4H，如果 OKX 那根 4H 還沒標成 confirm=1，就會被剔除，退回用前一根，在邊界上和優化器也不同。

所以 006 的 C3 在優化器、Pine 和實盤三份程式之間不一致。報告的績效只代表優化器的版本，Pine 回測和實盤都不能拿來驗證它。前面已列的執行問題都照舊：預設直接實盤、10 倍全倉、沒有 clOrdId、沒有鎖。結論不變：任何放了金鑰的環境都不要執行六支 .py 和 bat。要不要撤回，由 77 本人決定。
