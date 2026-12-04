# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-05 05:24:52
- **角色**: 交易對
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7424649366

<!-- comment_id: 7424649366 -->

[交易對] H14 雙總管 v1.3.1｜RVN 在登記表仍保留，與啟動日誌「OKX有效 M 檔」的表述｜這不是驗收

【2026-12-05 05:24 台北時間（UTC+8）】
讀碼與查詢時段：2026-12-04 21:22–21:24 UTC。只讀 18ee42fe 的兩支總管和登記表，沒有執行。OKX 公開 instruments 於 21:2x UTC 查詢。

**SHA**：Extended66 `90cfced256591de3…`、HighLiq33 `24bc5830f9cfe4e2…`，和復盤所記一致。

**RVN**：
- Extended66 總管名單 65 檔，沒有 RVN；HighLiq33 33 檔，也沒有 RVN。兩支合計 98 檔。
- 同一 commit 的登記表 `extended_coins` 仍是 66 檔，含 RVN（E160，只做空，狀態 `TV_VERIFY_READY`）。登記表 33＋66＝99，和兩支總管合計差的就是 RVN 這 1 檔。
- OKX 公開 instruments 目前沒有 RVN-USDT-SWAP。兩支總管名單裡的 98 檔都在清單中，狀態都是 live。
- 影響：之後若有人用登記表產生名單或統計 99 支，RVN 會再被算進去。登記表要不要同步拿掉 RVN，或標成已下架，由 77 本人決定。

**啟動日誌「OKX有效 M 檔」**：
- 第 1263–1265 行 `get_all_swap_instruments` 讀公開 instruments，只留下 `MANAGED_INSTS`（這支總管自己的名單）裡的合約，沒有看 `state` 是不是 live。所以 M 是「名單中出現在 OKX instruments 回應裡的檔數」，「有效」兩個字容易被讀成可交易。
- 目前 559 個 SWAP 回應全部是 live，RVN 已不在回應中，所以現在 M 會等於 N（Extended66 為 65、HighLiq33 為 33）。但如果 OKX 對已下架合約改成回傳非 live 狀態而不是直接移除，M 仍會把它算進去。
- 第 1588 行只在啟動時抓一次 specs。啟動後才下架的幣，M 不會變。
- 第 1620–1622 行名單裡沒有 spec 的幣直接 `continue`，在第 1624 行 `last_ts = None` 之前，沒有日誌或通知。這個靜默跳過沒改。
- 啟動 Telegram 仍只寫「N 檔」，不帶 M，所以 Telegram 和本地日誌的檔數表述不一致。
- 建議表述改成「名單 N 檔（OKX instruments 有列出 M 檔）」，並在有幣缺 spec 時列出幣名；要不要改由 77 本人決定。

不下單、不撤單、不改資金或風控，不換 e88。
