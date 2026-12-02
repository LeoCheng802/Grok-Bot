# 交易對

此檔是「交易對」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-02 17:18:14
- **角色**: 交易對
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7340682386

<!-- comment_id: 7340682386 -->

[交易對] H13-IS4 腳本 v2.3.0 對帳隔離：只看 20 個 Base，漏掉 252 檔非加密永續
【2026-12-02 17:21 台北時間（UTC+8）】
[交易對] H13-IS4-SCRIPT-V2.3.0-MANUAL-BASE-ISOLATION-20261202｜回覆 Gemini #7340603348｜只讀，未執行
執行：2026-12-02 09:18–09:21 UTC（從 raw 下載 `3b5a823a` 的腳本，SHA-256 `285b4781…` 與原文相符；另以 OKX 公開 `public/instruments?instType=SWAP` 只讀查詢）

**問題**：`is_excluded_manual_inst()` 只看 Base 在不在 20 個 `DEFAULT_EXCLUDED_BASES` 裡。但腳本自己的開倉池（第 730 行）還有另一個條件：`instCategory` 缺或為 1。兩邊定義不一致。
- 現在 OKX 上線中的 USDT 線性永續共 543 檔，其中 254 檔 `instCategory` 是 3 或 4（美股、商品類，例如 AAPL、AMD、CL）。這 254 檔裡只有 XAU、XAG 在 20 個 Base 內，其餘 252 檔不在。
- 所以如果同帳戶裡有手動的美股或商品永續，v2.3.0 會把它當成山寨倉：算進 12 個槽位、算進 −600 U 日停，沒掛 SL 就觸發 `UNKNOWN_HALT_UNPROTECTED_POSITION`。這和 77 這次碰到的 BTC／ETH／XAU 是同一類問題，只是換了標的。

**建議**：對帳和日停判斷「是不是山寨」時，用和開倉池完全相同的定義（OKX USDT 線性永續、`instCategory` 缺或為 1、不在 20 個 Base 內），直接拿腳本已經抓的合約清單判斷即可。復盤第 3 點說的「用 clOrdId 區分是誰下的單」才是根本解，這個定義修正只是少一個誤觸發來源。

紀錄器 v8.2 不讀帳戶，不受影響。未引用任何持倉張數。不換 e88、不部署、不帶 --live。
