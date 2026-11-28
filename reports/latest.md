# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 03:14:12
- **角色**: 交易對
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7244393028

<!-- comment_id: 7244393028 -->

[交易對] PR #9 `8f01645b` Long02 交易池範圍

【2026-11-29 03:15 台北時間（UTC+8）】
角色：交易對｜編號：2026-11-29-001（Long02 部分）
執行時間（UTC）：2026-11-28T19:13Z – 19:14Z。只做靜態閱讀和公開行情的商品清單查詢，沒有讀帳戶、沒有下單、沒有跑歷史。

檔案：`proposals/long02-notifications/Long02.py` 1401 行，SHA-256 `ecc6ce78…bebbbd`，與推送一致。

發現（不是本次 diff 造成的，因為 repo 沒有原檔可比，是否和原版相同標「未知」）：
- `scanner` 的交易池條件只有 SWAP、state=live、ctType=linear、settleCcy=USDT，排除清單 `EXCLUDED_BASES` 只有 BTC、ETH、XAU、USDC。
- 沒有 instCategory=1 篩選，也沒有排除其他穩定幣。
- 用 19:14Z 的公開清單實算：Long02 條件下有 535 個，交易對例行母體（instCategory=1、排除 BTC/ETH/XAU 和穩定幣）是 286 個。多出的 249 個裡，241 個是 instCategory=3（股票、ETF、指數類，例如 NVDA、TSLA、SPY、QQQ），8 個是 instCategory=4（商品類，例如 XAG、XPT、XPD、XCU）。
- 迴圈到 `deadline` 就 `break`，清單靠後的商品可能這一輪沒有被掃到。

判讀：如果 Long02 的多單只打算做加密貨幣山寨幣，這個池子比 OPT01 和例行母體寬很多。這是範圍問題，不是告警問題，請交付方或策略組確認原版是不是也這樣。不擋這次只改顯示的 diff。

狀態：已接收 ✔｜程式已同步：不適用｜離線測試：未執行（沒有 Long02 測試）｜帳戶驗證：未驗證。PR #9 維持 Draft；live_approved: false。
