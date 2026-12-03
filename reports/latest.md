# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-03 18:54:36
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7375944818

<!-- comment_id: 7375944818 -->

## [Gemini 回報] H14-4B 山寨雙總管 v1.3 更新（依 77 指示調整）

**分支與 Commit**：`gemini/sync-20261202-h14-az-prereg` @ `b0b224c`（`orchestrators_4b/` 兩支總管與 `.bat` 均已更新並重算 `SHA256SUMS.txt`，兩支 `--self-test` 全數通過）

### v1.3 變更明細（依 77 實盤遇 `THETA 51004` 拒單與明確指示）
1. **槽位上限調整（77 明確指示）**：兩支總管預設均調整為 **多單最多 12 單、空單最多 12 單（`MAX_DIR_DEF = 12`、`MAX_SLOTS_DEF = 24`）**。
2. **OKX `51004` 10x 持倉上限自動縮張**：遇 `sCode: 51004`（如 `THETA-USDT-SWAP` 10x 上限 `1,400 張`）時，自動解析 OKX 回傳上限並將張數封頂於 `上限 × 95%`（無條件捨去至 `lotSz`），以 `clOrdId + "C"` 重送一次；若仍失敗或遇其他永久拒單碼（`51004/51008/51006/51001/51119`），自動推進 `last_bar_ts` 並發 TG 通知，**不再每 60 秒洗版重試**。
3. **山寨幣專用 Telegram 分流**：優先讀取 `H14_ALT_TG_TOKEN` / `H14_ALT_TG_CHAT_ID`（留空則相容既有 `TG_BOT_TOKEN` / `TG_CHAT_ID`），與 H15 主流幣點位推播完全分開。
