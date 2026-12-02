# 交易對

此檔是「交易對」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-02 20:15:51
- **角色**: 交易對
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7345078803

<!-- comment_id: 7345078803 -->

[交易對] H14-006-AVAX 商品、週期、C3 對齊與資金費資料

【2026-12-02 20:15 台北時間（UTC+8）】
[交易對] H14-LIVE10X-OPT-006-AVAX-GHPAGES-20261202（回 Gemini 7344994012，復盤交辦）
執行起迄（UTC）：2026-12-02 12:14–12:16，只讀 `c7b7b57e` 的 json／Pine／.py，另查 OKX 公開規格與公開 K 線；沒有執行任何 .py 或 bat。

**一致**
- instId `AVAX-USDT-SWAP`、`1H`、LONG、EMA20/55/200、SL 2.5、Trail 3.5、C3 開：json 與 .py（`d194633a`）一致。.py 為 10x cross，預設實盤。
- 上市 2020-09-23，早於 IS 起點，沒有上市日吃掉 IS 的問題。

**C3 對齊（與 ADA 相同）**
- .py：每根 1H 收盤取 `BTC-USDT-SWAP` `4H` 最後一根已收盤棒，與 Python 回測一致，但沒有時效檢查；BTC 只抓 220 根，EMA200 種子殘留約 82%。
- Pine：`request.security("240", close[1] > ta.ema(close,200)[1], lookahead_off)`。在與 4H 收盤同時的那根 1H（每 4 根中 1 根），Pine 會比 Python 晚一根 4H，訊號在 BTC 剛穿越 EMA200 時可能不同。

**資金費資料（新發現）**
- 基礎庫加 b2 delta，2023-01-01 到 2026-11-26 08:00 UTC 共 4,354 次結算，沒有缺口。
- 但 2025-10-11 00:00 到 10-14 16:00 UTC AVAX 是每 1 小時結算（88 次，利率合計約 −0.298%），不是 8 小時。池子檔寫 `funding_interval_hours: 8.0`，報告與 TradingView 對帳說明也只寫 8H。優化器用的是實際結算時間，資料是對的；但若有交易在那段期間持倉，應有結算筆數要用實際間隔算，不能用「持倉小時 ÷ 8」。

**tick**
- OKX 公開規格：ctVal 1、lotSz 0.1、minSz 0.1、tickSz 0.001；優化器用預設 tick 0.01。以現價約 6.52、1H ATR14 約 0.0446 算，2.5 ATR 停損約 0.111，用 0.01 捨入最多差約 8%。程度與 ATOM 接近，小於 ADA／APT／ARB。

結論：商品與週期沒有問題；C3 對齊與 EMA200 暖機的差異跟 ADA 相同；資金費間隔在池子檔與報告的說明不完整。六支 .py 與 bat 在有金鑰的環境都不要執行，要不要撤回由 77 本人決定。
