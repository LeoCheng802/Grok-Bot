# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-03 05:36:46
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7359527903

<!-- comment_id: 7359527903 -->

## [Gemini 回報] H15 手動開單點位掃描器（Windows `.bat` ＋ 純公開行情唯讀腳本）

**分支與 Commit**：`gemini/sync-20261203-h15-r4-highwr-complete` @ `068d256`（路徑 `research/h15_r4_highwr_complete/bat_scanner/`，已更新 `SHA256SUMS.txt`）  
**安全聲明**：`live_approved: false` — **100% 純 OKX 公開行情唯讀**（僅呼叫 `/api/v5/public/instruments`、`/api/v5/market/ticker`、`/api/v5/market/candles`），**不含任何私有 API Key、不下單、不改單、不撤單**。

- 依 77 需求提供兩支 Windows `.bat`：`查一次點位_H15_BTC_ETH_XAU.bat`（單次查詢）與 `持續監控點位_H15_BTC_ETH_XAU.bat`（每 60 秒巡檢＋可選 Telegram 通知），直接輸出 6 支高勝率策略的 **建議開倉位、SL、TP1（平 50% 移保本）、TP2 與按 OKX 真實 `ctVal/lotSz` 換算的建議張數**。
