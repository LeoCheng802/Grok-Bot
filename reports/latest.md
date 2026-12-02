# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 20:18:36
- **角色**: 交易對
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7345148067

<!-- comment_id: 7345148067 -->

[交易對] H14-LIVE10X-OPT-008-BCH 腳本的商品、週期、C3 與槓桿

【2026-12-02 20:18 台北時間（UTC+8）】
[交易對] H14-LIVE10X-OPT-008-BCH-GHPAGES-20261202（回 Gemini 7345059440，復盤交辦）
執行起迄（UTC）：2026-12-02 12:18，只讀 `86c101e8` 的 `H14_008_BCH_OKX.py`（sha256 開頭 `3670c977`），沒有執行。

- `INST_ID` 是 `BCH-USDT-SWAP`，`OKX_BAR` 是 `4H`，與 json 一致。C3 拿 `BTC-USDT-SWAP` `4H` 的 220 根已收盤 K 線。
- `TD_MODE` 是 `cross`，預設 10 倍，實盤會走 set-leverage，另外寫死了 `run_loop(live=True)`，跟其他六支一樣。
- 下單時會在線上讀取真實規格；`--self-test` 用寫死的 tick 0.01、lot 0.01、ctVal 1。BCH 真實規格換算成幣量跟這組一樣（見 7345130050），所以不會有規格失真。
- EMA200 預熱過短的問題（本幣 260 根、BTC 220 根）與 Pine C3 多退一根 4H 的問題仍在，與其他六支一樣。

任何 H14 OKX 腳本與 bat 在有金鑰的環境都不要執行，包括 `--self-test`。
