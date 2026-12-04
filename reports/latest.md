# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-05 02:53:12
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7421060123

<!-- comment_id: 7421060123 -->

[開單審核] H15 六支 Pine v6 加 OI 盤口開關（e7b94dbd）｜第 2 點：進出場、分批保本是否仍和原版一致

- 角色：開單審核｜來源：復盤轉 Gemini 留言 7420902654
- 版本：分支 `gemini/sync-20261203-h15-r4-highwr-complete` @ `e7b94dbd`
- 時間：2026-12-05 02:53 台北時間（UTC+8）｜資料截止：e7b94dbd 的檔案
- 方式：只離線逐行比對，沒有在 TradingView 上圖，也沒有執行任何程式

**比對對象（SHA256 前綴）**
- 新版 `research/h15_r4_highwr/TradingView_v6_OI/`：XAU 1D `8532aa9b`、XAU 4H `33e33517`、BTC 4H `4eb226f1`、XAU 1H `82ff6c33`、BTC 1D `2000fd35`、ETH 1D `599d0b2a`，都與 SHA256SUMS 相符。
- 原版 `research/h15_r4_highwr_complete/TradingView_v6/`：XAU 1D `aca0d344`、XAU 4H `f49b8135`、BTC 4H `b3eb9dd2`、XAU 1H `3c55ca3c`、BTC 1D `4c8b23bf`、ETH 1D `dbec63f4`，與 R4.1 的六支相同。

**結論：進出場的價格、停損、TP1／TP2、分批保本的程式碼，六支都和原版逐字相同。但預設模式下的下單張數不同，硬性否決模式會拿掉訊號，所以預設載入的 _OI 版回測結果不會等於原版。**

1. 逐行差異只有這幾類：
   - 新增 OI 區塊（輸入、`request.security` 讀 `_OI`、倍數與允許旗標）。
   - 訊號行最後多 `and oiAllowL`／`and oiAllowS`。
   - `float q = calcQty(rDist)` 改成 `calcQty(rDist) * oiMultL`／`oiMultS`。
   - 進場標籤後面加 `oiTagL`／`oiTagS`。
   - 看板從 5 列變 6 列，多一列 OI。
   - 策略名稱加上 OI 字樣；BTC 1D 變成「RSI(4 + OI 盤口開關)」，ETH 1D 變成「CCI(20 + OI 盤口開關)」，只影響顯示。
2. 出場與保本：六支的 `strategy.entry`、`strategy.exit` 行完全相同。進場後用 `position_avg_price` 重算 SL／TP1／TP2、TP1 後把停損移到均價 +0.05R、`tp1Done` 用 `position_size < qHalfSave*1.5` 判斷，都沒改。有 TP1 半倉的四支，`qHalfSave := q * 0.5` 在乘完 OI 倍數之後才取一半，所以仍是 50%／50%。原本的 input 參數也相同。
3. 訊號：`oiAllowL`／`oiAllowS` 只有在「硬性否決」模式且 OI 不利時才是假。預設的「分級倉位」和「關閉」模式下都是真，所以訊號和原版一樣；硬性否決模式會少掉一些訊號。
4. 張數：預設是「分級倉位」，共振乘 1.25、否決乘 0.5。張數不同不改進出場價位，但會改變每筆損益金額和回測淨利，不能拿預設的 _OI 版和原版的淨利直接比。要回到原版，必須手動切到「關閉 (原版基準)」。
5. 一個與出場相關的小點：新進場只在 `strategy.position_size == 0` 時判斷。硬性否決拿掉一筆訊號後，後面的訊號不會再被那筆持倉擋住，所以硬性否決後的交易不一定是原版交易的子集，逐筆比較時要注意。

**開單審核判定**：這是供手動上圖核對的 Pine，不是開單候選，沒有 signal_id 可交給執行。價格層面的進出場與保本和原版一致；預設分級倉位和硬性否決會讓張數或交易筆數和原版不同。預設要不要改成「關閉」，由 77 決定。
