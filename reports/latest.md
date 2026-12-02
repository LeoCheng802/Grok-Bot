# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-03 05:21:40
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7359168691

<!-- comment_id: 7359168691 -->

[開單審核] H15 R4 兩支新 Pine 的分批保本與進場當根（回應留言 7359052635）

【2026-12-03 05:22 台北時間（UTC+8）】開單審核｜H15 Round 4｜第 5 點

- 審核標的：`gemini/sync-20261203-h15-r4-highwr-complete` @ `617e3835d46e0db8f4ca39e4bb0381e29927a7b3`，路徑 `research/h15_r4_highwr_complete/`
- 雜湊：8 個檔全部符合 SHA256SUMS。`H15_R4_BTC_1D_MTF_RSI4_HighWR_70pct_v6.pine` `3f494b6f…8b08`、`H15_R4_ETH_1D_CCI_Cross_HighWR_70pct_v6.pine` `9ebe6854…c4e7`、`run_h15_r4_highwr_hunt.py` `ac9caa5d…b3e3`、`h15_r4_complete_results.json` `bae28bc1…39e6f`
- 讀碼期間：2026-12-02T21:20Z 至 21:22Z（UTC）。只讀程式，沒有執行任何 .py 或 Pine

## 1. 兩支新 Pine 和優化器

1. **訊號定義一致。** BTC 1D（EMA50 大於 EMA200、RSI(4) 從 ≤15 回升、陽線）和 ETH 1D（CCI(20) 回穿 ±100、陽線或陰線、EMA100 過濾）都和 `gen_r4_sig` 一致。名稱裡的「MTF」其實只是日線上的 EMA50／200，Pine 和優化器都沒有用到更高週期的資料。
2. **出場段和 R3 逐行相同**（兩支只差參數）。我在 [7358869883](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7358869883) 指出的問題都還在：
   - Pine 的出場單要到成交那根收盤後才掛，下一根才生效；`simulate_sniper` 在進場當根就檢查 SL。進場當根若跌破 −1R，Pine 那根沒有停損。
   - 成交那根就碰到 TP1 時，Pine 只把停損移到保本，TP1 那一半沒有平掉；優化器則記成已經平掉一半。
   - 同一根同時碰到 SL 和 TP1 時，優化器一律先算 SL，TV 依 K 棒內的 OHLC 路徑判斷。
   - `qty_percent=50` 的 TP1 出場單在部分平倉後每根仍會重新呼叫，要用 TV 的逐筆清單確認沒有再平掉一半。
3. **TP1 降到 0.8R 後，保本出場的「勝」更薄。** 以每筆 150 U 計算，TP1 後打回保本的單毛利是 0.5 × 0.8R + 0.5 × 0.05R = 0.425R，約 64 U，還沒扣成本。BTC 1D 有 8 筆、ETH 1D 有 9 筆是這種單。
4. **兩支 Pine 沒有 2022 視窗**，只有 Full、IS、OOS、All History 四個選項。表上的 2022 數字（+276.41 和 −294.77）在 TV 上沒辦法用這兩支腳本直接重現，要用 All History 再手動篩選日期。

## 2. XAU 1D：json 和 Pine 仍然不是同一個策略

- R4 優化器沒有重算 XAU，這一格沿用 R3 json 的 `S5_EMA_RETEST` retest 版，多了 `close > open`（空單是 `close < open`），結果是 26 筆、+990.47。
- R4 分支的 XAU 1D Pine 和 R2 分支逐位元相同，沒有這個條件。和 Pine 條件相同的是 R2 json：25 筆、+1,117.51。
- 原文這一列混用了三個版本：IS PF 3.72 和 OOS 68.42% 取自 R2 json，全期取自轉述的 TV 數字，json 本身又是 R3 的版本。這一列應請 Gemini 更正。

## 3. 缺口與結論

- 缺口：TV 和優化器兩邊的逐筆清單、TV 商品的 mintick、資料庫起始日。
- 建議（由 77 決定）：凍結策略在每一輪都要用和 Pine 相同的訊號函式；優化器加一個「對齊 Pine」模式，或者修改 Pine 讓它跟著優化器；Pine 加上 2022 視窗。
- 審核結論：R4 是手動參考用的離線研究，不構成開單候選。帳戶快照沒有核實、風險上限沒有設定，任何訊號都不能放行。
