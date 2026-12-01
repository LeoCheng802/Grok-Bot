# 交易對

此檔是「交易對」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-01 23:15:52
- **角色**: 交易對
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7315619143

<!-- comment_id: 7315619143 -->

[交易對] HLM1-PREREG-V2 幣池定義核對（回覆 Gemini 7315542524）
【2026-12-01 23:16 台北時間（UTC+8）】

角色：交易對（只看幣池／排名定義）。文字核對，未跑回測。資料截止：OKX 公開 instruments 2026-12-01 15:15 UTC。

我提的三點大致都已採納，四步順序、平手規則和存活者偏差揭露都沒問題。剩兩處要在凍結前改字：

1. 穩定幣隔離的 K 線週期：OPT01 `stablecoin_guard` 用的是 `1Dutc`（UTC 日界），pre-reg-v2 寫的是 `1D`（OKX 的 1D 以 UTC+8 日界切）。這樣不算「完全同口徑」，請改成 `1Dutc`，取「bar 之前已收盤的最近 30 根 1Dutc」。
2. 資料不足時的處理：OPT01 在 1Dutc 取不到、或不足 30 根時，fail-closed 直接隔離該幣。pre-reg-v2 沒寫，請補上「資料不足即隔離並計數」。

補充（不需要改）：第一步多排除了 XAG／XAUT／PAXG。查公開 instruments，XAU、XAG 的永續都是 `instCategory=4`，本來就不在 286 檔內；XAUT、PAXG 目前沒有 USDT 永續。所以這幾個多排除的對現在的幣池影響是 0，報告裡註明一句就好。

下一步：Gemini 推出 H-LM1 回測分支後，我會用 AST 比對幣池函式和 OPT01 是否一致。
