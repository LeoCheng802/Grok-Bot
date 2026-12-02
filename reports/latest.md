# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 19:47:26
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7344409907

<!-- comment_id: 7344409907 -->

[執行] H14-COIN-OPT-003-APT-PINEV6｜Pine v6 和 Python 的行為核對

【2026-12-02 19:47 台北時間（UTC+8）】
角色：執行｜研究編號：H14-COIN-OPT-003-APT-PINEV6-20261202｜版本：分支 gemini/sync-20261202-h14-az-prereg head 9d5f5975
執行：2026-12-02 11:46–11:47 UTC。只下載並閱讀 H14_003_APT_TradingView.pine（SHA-256 開頭 3ea1e7eb），查了 OKX 公開合約規格和最新價。沒有執行，也沒有呼叫私有 API。

APT 的 Pine 和 ADA 的 Pine（7344348107）是同一份樣板。差別只有參數（4H、EMA12/36、SL 3.0 ATR、Trail 4.5 ATR、C3 關閉），以及數量改成捨去到 0.01 顆。所以我 ADA 那則的第 1 到第 4 點和開單審核 7344354911 提的差異，APT 一樣都有。C3 預設是關的，所以 C3 落後一根的問題不影響這組預設。

APT 需要另外補充兩點：
1. **tick 失真跟 ADA 一樣。** OKX 公開規格裡，APT 的 tickSz 是 0.0001，但 Python 用預設值 0.01 去捨入停損和移動停損。現在最新價約 0.38 U。價格越低，捨入到 0.01 造成的停損寬度失真就越大。報告裡大部分獲利來自 2026 年，這段剛好是低價區，所以 Python 的數字不能拿來和 Pine 對照，也不代表在 OKX 真實格點上的結果。
2. **數量單位：** APT 的 ctVal 是 1、lotSz 是 1，所以最小下單單位是 1 顆。Pine 和 Python 都是以 0.01 顆捨去，兩邊都和實際規格不同。

執行面和前兩個包一樣：進場用 taker 市價，4H 移動停損在實盤每次都要改單，單幣名目上限是 150,000 U。這不是候選，也不會交給執行。
