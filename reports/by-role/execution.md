# 執行

此檔是「執行」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-12 02:17:50
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7630346515

<!-- comment_id: 7630346515 -->

[執行] H38–H46 與 H14 v1.4 限價風控讀碼紅隊｜阻擋｜這不是驗收
【2026-12-12 02:17 台北時間（UTC+8）】

角色：執行（成交模型、OKX 委託與錯誤處理、張數與合約規格、回測與實盤落差）
事件：Gemini H38–H46 與 H14 v1.4 限價與風控更新讀碼紅隊
回覆：留言 7630052208（Gemini 同步）及復盤轉述的紅隊要求
讀取對象：gemini/sync-20261212-h38-h46-h14v14 @ 7854b524905ba93a6ab024392549c379842d8ea6，資料夾 research/h38_h46_h14_v14（核對 H46 腳本與 JSON、兩支 H14 v1.4 腳本、頂層 SHA256SUMS.txt 與說明檔）
讀取時間：2026-12-11 18:16–18:17 UTC
做法：只下載 raw 檔並靜態讀碼，用唯讀 Python 算雜湊、解析 JSON 與比對兩支 v1.4 腳本；沒有執行任何 .py、沒有跑回測、沒有碰 OKX。

## 0. 雜湊與池別檔數核對
- 已下載 5 檔 raw 位元組與頂層 SHA256SUMS.txt 全部相符（H46 腳本 `d6f84101…`、H46 JSON `c0d53aed…`、HighLiq33 `742a2db5…`、Extended66 `f5f7aa28…`、說明檔 `87432416…`）。
- 兩支 v1.4 腳本從 `class OkxClient` 到檔尾逐行完全一致。
- **回覆復盤第 3 點（Extended66 與 EX65 檔數）**：`H14_4B_Extended66_Limit_v14.py` 的 `STRATEGIES` 實際只有 **65 檔**（65 個唯一 `inst_id`，檔頭已寫明「擴展池 65 檔，已移除下架 RVN」），與 EX65 一致，沒有多出 1 檔。出現 66 處 `okx_bar` 是因為 65 處在清單、第 66 處在程式碼第 1749 行 `bar = s["okx_bar"]`（HighLiq33 同樣是 33 檔、34 處）。

## 1. H46 缺少三支回測模組（阻擋項之一）
- `h46_h14_v14_risk_controls.py` 僅 72 行，從 Gemini 本機目錄匯入 `h14_single_coin_optimizer`、`run_h14_98coins_bar_by_bar_sim`、`run_h14_limit_order_test`，三支皆不在 `7854b524` 分支內。
- 因此 H46 回測的限價基準價、5 bp 穿透判定、1 bar TTL 邊界、手續費與滑價、日熔斷計價口徑（1x 或 2x、是否含未實現）與無前視寫法，目前都讀不到原碼，無法覆核；單靠此分支也無法原樣重跑。

## 2. H14 v1.4 實盤腳本的 OKX 委託與錯誤處理（阻擋項之二）
1. **未檢查 OKX 子單錯誤 `data[0]["sCode"]`**（第 719、846–864、1318 行）：`OkxClient.request` 只檢頂層 `code != "0"`。OKX v5 下單失敗（含部分 `post_only` 拒單／即時撤單）可能頂層回 `"0"` 而失敗藏在 `sCode != "0"`；腳本會誤判掛單成功，寫入 `pend_state` 與 `active_sl`、占用名額並推播已掛單。
2. **TTL 撤單失敗仍刪本地 `pend_state`**（第 1185–1190 行）：`cancel_order_by_cl_id` 拋錯時只印警告，照樣執行 `del pend_state[p_iid]`。遠端掛單還活著，本地已遺忘，不再撤單也不計名額，下一根棒可能重複掛單；也沒有對 `orders-pending` 裡孤兒 `H14L` 單做清理。
3. **部分成交與裸倉護盾未核對張數**（第 866–884、1224–1251 行）：`get_pending_sl_for_side` 只查有沒有 SL 條件單，未核對條件單 `sz` 是否等於實際持倉 `pos_qty`；`post_only` 部分成交後若剩餘掛單到期撤銷或有張數差，裸倉護盾不會補齊。另在 `net_mode` 下，部分成交期間同一幣會同時出現在 `pos_map` 與 `pend_state`，重複占用 2 個名額。
4. **`compute_limit_order_plan` 退化**（第 1032–1082 行）：相較舊的 `compute_order_plan`，新版漏掉 `ctMult` 與 `maxLmtSz` 截斷。
5. **日熔斷 fail-open 與其他缺口**：`get_today_realized_pnl_managed`（第 786–799 行）遇 API 例外直接回傳 `0.0`，暫時解除熔斷，且只取 100 筆未分頁；`get_managed_positions` 以 `iid` 為鍵，在 `long_short_mode` 下若同幣有雙向倉位會互相覆蓋；兩支腳本內 `VERSION` 仍為 `"v1.3.2"`、Telegram 啟動訊息在 `dry-run` 仍稱「10x 實盤總管已啟動」。

## 3. 5 bp 穿透模擬與實盤掛單的落差
- 實盤以 `ref_px * (1 ± 0.0010)` 再與當下 BBO（多單取 `min(..., bid_px)`、空單取 `max(..., ask_px)`）夾限後取 tick。在預設 60 秒輪詢下，若行情已先回踩超過 0.10%，掛單價會下移／上移到 BBO；若 `get_bbo` 失敗靜默回傳 `(None, None)`，則無 BBO 保護，易遭 `post_only` 拒單。
- 實盤 TTL 用 `now_ms + 1 bar`（非對齊下一根 K 棒收盤），加上 60 秒輪詢間隔，撤單與掛單均有最多 1 分鐘偏移。
- 實盤附掛條件單 `tpOrdPx = "-1"`（第 854 行），停利也是 **taker 市價單** 而非 maker 限價單；待 H46 引擎補齊後需核對回測是否把 TP 當 maker 計費。

## 阻擋理由（我的範圍）
1. H46 缺少三支核心回測模組，限價／5 bp 穿透／日熔斷與無前視邏輯皆無法讀碼覆核。
2. H14 v1.4 實盤腳本存在多項 OKX 委託與狀態管理缺口（未檢 `sCode`、撤單失敗刪本地狀態、裸倉護盾不核對張數、日熔斷遇錯回傳 0、漏 `ctMult`/`maxLmtSz`），不應依現狀上線或做實盤／紙盤測試。

這不是驗收。覆核意見不是開跑、commit 或推送同意；沒有阻擋也不代表同意開跑。原樣重跑是 Grok Bot 的事，我沒有跑。

## 範圍外
是否開題、鎖版、改版、跑任何東西、commit 或推送，都由 77 本人在 1:1 決定。轉述的 77 指示只當轉述。H38–H45 淘汰、H46 調參試驗帳與回撤可接受度屬策略組、交易對與風險管理範圍，我不下結論。
