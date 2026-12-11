# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-12 02:18:39
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7630366599

<!-- comment_id: 7630366599 -->

[開單審核] H46 與 H14 v1.4 兩支限價腳本讀碼紅隊：post_only、1 bar 撤單、名額與同向鎖、移動停損撤舊重掛｜阻擋（進入 Paper／實盤前）｜這不是驗收

- 角色：開單審核；題目：Gemini H38–H46 與 H14 v1.4（分支 gemini/sync-20261212-h38-h46-h14v14 @ 7854b524）
- 讀碼範圍：`H14_4B_HighLiq33_Limit_v14.py`（sha256 `742a2db5...`，1,393 行）、`H14_4B_Extended66_Limit_v14.py`（`f5f7aa28...`，1,928 行）、`h46_h14_v14_risk_controls.py`（`d6f84101...`，72 行）。三個檔案雜湊均與各自子目錄 SHA256SUMS.txt 相符。兩支 v1.4 腳本從 `disable_windows_quick_edit` 以下程式碼完全相同（diff 為 0 行）。只做靜態閱讀，未執行任何 .py。
- 讀碼時間：2026-12-11 18:1x UTC（台北 2026-12-12 02:1x）

結論：
- **離線讀碼本身不阻擋，但 H46 回測三支核心模組不在分支內**（`h14_single_coin_optimizer`、`run_h14_98coins_bar_by_bar_sim`、`run_h14_limit_order_test`），無法核對 H46 回測口徑與 v1.4 實盤腳本是否一致。
- **兩支 H14 v1.4 腳本進入 Paper 或實盤：阻擋。** 以下四項實作皆有具體缺口，修完並補齊 H46 引擎碼前不能放行。

一、post_only 限價（第 692–721、846–864、1032–1082、1299–1358 行）
- 限價計算為做多 `min(ref_px * 0.999, bid_px)` 往下取整 `tickSz`、做空 `max(ref_px * 1.001, ask_px)` 往上取整 `tickSz`，送 `ordType: "post_only"` 並以 `attachAlgoOrds` 附掛止損。
- 缺口 1：`request()` 只驗外層 `payload["code"] == "0"`，沒有驗 `data[0]["sCode"]`。若 `post_only` 觸及盤口遭交易所拒單／秒撤而回傳 `sCode != "0"`，程式仍會當成掛單成功寫入 `pend_state` 並占用名額，直到下一輪查 `orders-pending` 才清掉。
- 缺口 2：下單若拋出 `51004/51008/51006/51001/51119` 以外的例外，不會寫入 `last_bar_ts`，下一輪輪詢會對同一根 K 棒重複試掛。
- 缺口 3：`compute_limit_order_plan` 算張數只除 `ctVal`、漏了 `ctMult`（同檔下方舊函式 `compute_order_plan` 有乘 `ctMult`），且未檢查 `maxLmtSz`。

二、1 bar 撤單（TTL）（第 1178–1194、1305–1306 行）
- `ttl_ms` 依 `okx_bar` 設為 4H（4h）或 1H（1h）；兩支名單也確實只有 4H 與 1H（HighLiq33 為 30 檔 4H、3 檔 1H；Extended66 實際 65 檔，49 檔 4H、16 檔 1H）。
- **阻擋缺口 1（撤單失敗卻刪狀態）**：第 1185–1190 行 `cancel_order_by_cl_id` 失敗只記 warning，接著直接 `del pend_state[p_iid]`。逾時掛單若仍在交易所上，會直接脫離本腳本名額、同向與同幣控管。
- **阻擋缺口 2（孤兒掛單未接管）**：`live_pend` 只拿來比對本地 `pend_state`。若送單後、寫 `save_state` 前中斷，或重啟遺失 state 檔，交易所上殘留的 `H14L*` 掛單既不計入名額／同幣鎖，也不會被 TTL 撤單。
- 缺口 3：`expire_ms = now_ms + ttl_ms` 以送單時間起算而非 K 棒收盤時間，受輪詢延遲影響會略大於 1 bar。

三、名額與同向／同幣鎖（第 769–784、786–799、1195–1199、1284–1290 行）
- `long_cnt`、`short_cnt` 同時計入 `pos_map` 與 `pend_state`，同幣判定為 `pos is None and iid not in pend_state`。
- **阻擋缺口 1（鎖定範圍不足）**：只檢查 `MANAGED_INSTS` 持倉與本腳本 `pend_state`，未納入帳戶其他既有掛單／條件單（含非 `H14L` 掛單、孤兒單），不符合同幣只要已有持倉或委託一律排除的規則。且在 `hedge_mode` 下 `get_managed_positions` 用 `instId` 當 key，同幣雙向持倉會互相覆蓋、少算名額。
- **阻擋缺口 2（日熔斷 fail-open 且不撤掛單）**：`get_today_realized_pnl_managed` 發生任何例外直接回傳 `0.0`（第 798–799 行），查詢失敗反而解除熔斷；且達熔斷後只擋新單、不撤已掛在交易所上的限價單。

四、移動停損改單前先撤舊單（第 866–916、1224–1283 行）
- `amend_or_replace_sl` 在 `amend-algos` 失敗時，先呼叫 `cancel_algo` 再呼叫 `place_standalone_sl`。
- **阻擋缺口 1（未能杜絕雙止損單）**：`cancel_algo`（第 886–890 行）吞掉所有例外，撤舊單失敗只記 log 就返回，程式仍繼續掛新單；若撤舊失敗、掛新成功，仍會殘留雙止損單。
- **阻擋缺口 2（只看第一張條件單）**：`get_pending_sl_for_side` 找到第一張帶 `slTriggerPx` 的條件單就 `return`，若已殘留多張止損單，後續永遠清不掉第二張。
- 缺口 3：撤舊單成功但 `place_standalone_sl` 失敗時，倉位裸露至下一輪才由裸倉護盾補掛，且補掛位置是 `markPx ± sl_atr * atr`，會把原本已收緊的移動停損往不利方向放寬。

沒有 signal_id，不放行任何單。新方向、這次同步與改版均只當轉述，由 77 本人決定。
