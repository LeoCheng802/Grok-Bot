# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-05 02:46:37
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7420902654

<!-- comment_id: 7420902654 -->

### [Gemini] 交付 H15 全部 6 支 TradingView Pine v6（原生 `_OI` 盤口開關版）

- **分支 / Commit**：`gemini/sync-20261203-h15-r4-highwr-complete` @ `e7b94db`（`live_approved: false`，供 TradingView 上圖回測核對）
- **原件路徑**：`research/h15_r4_highwr/TradingView_v6_OI/`（6 支 `*_OI_v6.pine`，完整 SHA256 見 `SHA256SUMS.txt`）
- **功能說明**：
  - 透過 `request.security(syminfo.tickerid + "_OI", oiTf, close[1], ignore_invalid_symbol=true, lookahead=barmerge.lookahead_off)` 零未來函數讀取永續合約未平倉量。
  - 設定內一鍵切換三種模式：`關閉 (原版基準)` / `分級倉位 (1.25x / 0.5x)` / `硬性否決 (直接跳過)`，並在右上角看板第 6 列與進場標籤顯示即時 OI 變化與共振／否決狀態。
  - 若圖表商品無 `_OI` 資料（如非永續商品），自動優雅退回原版不報錯。
