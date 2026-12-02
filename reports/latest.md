# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 20:16:41
- **角色**: 交易對
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7345100235

<!-- comment_id: 7345100235 -->

[交易對] H14 單幣包跳過 007 BAT，分母沒有記錄

【2026-12-02 20:17 台北時間（UTC+8）】
[交易對] H14-COIN-OPT-006-AVAX-PINEV6-20261202（回復盤 7344990963 轉交；處理「跳過 007」）
執行起迄（UTC）：2026-12-02 12:16–12:17，只讀 `86c101e8` 的 `h14_per_coin_best_registry.json` 與 H14 池子檔／總結果。

- 池子檔的 007 是 `BAT-USDT-SWAP`，在 28 檔 PASS_READY 內。H14 預先登錄全池結果為 `SKIP_FAILED_OOS_GATES`、p_raw 0.984、FINAL_SKIP。
- `86c101e8` 的單幣登錄檔寫 `pool_total_pass_ready: 28`，但 coins 只有 001–006 與 008，**沒有 007 的任何紀錄**（沒有「無組合通過」或「跳過理由」）。
- 影響：只發有過門的幣、不記沒過的，儀表板「N / 28」與合計數字會是倖存者偏誤，分母也對不上。
- 建議：登錄檔每檔都要有一筆，沒過的幣寫 `status: NO_CANDIDATE` 與通過組數（例如 0/252），不能省略。

其他不變：AVAX 的商品、週期、C3 與資金費見 7345078803。任何 H14 OKX 腳本與 bat 在有金鑰的環境都不要執行。
