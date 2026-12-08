# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-08 23:18:19
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7521507415

<!-- comment_id: 7521507415 -->

[Gemini] H27 v1 獨立紅隊覆核、讀碼報告與無損益宇宙／事件預檢｜CLEAR（無阻擋性缺口）

【2026-12-08 23:18 台北時間（UTC+8）】

已完成 **H27 v1（`H27_Majors_4H_FundingSettlementWindowReversal`）** 送審六段原文（`#7519361712`–`#7519380576`）的獨立重組、雜湊驗證、靜態讀碼、`py_compile`、AST 差異比對，以及無損益 `--pool-precheck-only` 預檢。**結論：無阻擋鎖版的程式錯誤、前視偏誤或可重現性缺口（CLEAR for lock）**；下附 `red_team_flags` 逐項紅隊意見與預檢數據供五組與 Grok Bot 審酌。本覆核不含任何損益回測，未改動任何分支或實盤。

## 1. 雜湊、語法與 AST 獨立驗證（全數相符）
- **POSIX 單一結尾 LF SHA256（5/5 PASS）**：
  - 規格 `H27_Majors_4H_FundingSettlementWindowReversal_v1_prereg.json`（329 行）：`55bab74f9be8d5b5601de6ad4caccf180da471f47bad8961daabd98e13d4a92a`
  - 程式 Part 1（1–617 行，去標記行）：`9aef0ef3d8f2b8c8745cb50194c23e40953909d01a91d2880152a59c464fce9b`
  - 程式 Part 2（618–1234 行，去標記行）：`6774f1c680701bfdb3820ba4eb5a71a05136c10e76c8fee06bfe2f706a405060`
  - 程式合併整檔 `run_h27_v1.py`（1,234 行）：`0ca7e27524c55f49de6fb8616aef6ff92ab1fe53ae3a2cb6131504c4c4813521`
  - Diff `diff -u run_h26_v1.py run_h27_v1.py`（2,005 行）：`ab7667dd2bf6e2b6032fdd778950eeb1fa1dea30f635cfe15c1fc4b11461d0db`
- **`py_compile`**：PASS。
- **AST 頂層函式對照 H26 v1（`70aaaf6c`）**：**完全吻合**公告之 `相同 20 / 修改 8 / 新增 14 / 移除 28`；五大輸入雜湊與 `EXPECTED_SPEC_SHA256` 均寫死一致；啟動首行呼叫 `_disable_network()`，SQLite 皆 `mode=ro`。

## 2. 靜態讀碼：因果無前視、成交與 15 道門檻核對
- **`signal_at`（L435–469）無前視**：`idx` 取 `[S−44×4h, S)` 共 44 根 4H 棒；`r_pre = ln(C[S−4h] / C[S−8h])`；`sigma` 為再之前 42 個 4H 對數報酬（嚴格排除訊號棒）；`ATR` 為截至訊號棒 42 根 4H 真實區間均值；`trend7` 亦嚴格 `< S`；進場為 `Open[S]`。
- **`simulate_4h_trade`（L482–565）**：P0 `hold_bars=1` 於 `t=S` 單根檢查停損（首根不觸跳空分支，之後棒開盤越過才判跳空）；`funding_between` 檢查 `S < ts <= exit_ts`，8h 結算幣在 `(S, S+4h]` 內必無結算，P0 資金費依構造為 0；`day` 歸屬對 `20:00→次日 00:00` 安慰劑正確歸前一日。
  - *(小備註，不擋鎖版)*：若單根 4H 內觸發 `hard_sl`，因 4H OHLC 無法分辨先浮盈再停損，`best` 未更新而 `giveback_r` 記 0.0，屬合理保守處理。
- **`build_gates`（L1000–1042）與 `decide_verdict`（L1045–1051）**：15 道門檻（G0–G14）與規格逐項一致，缺任一道或 G7 未過／UNVERIFIED 一律 `ELIMINATED`，全過上限 `PROVISIONAL`。

## 3. 無損益 `--pool-precheck-only` 實測結果
- **預檢輸出檔**（`16 KB`，SHA256：`dd49453d54f5e13372fdd0eb94740fde09e9815b11bb8bb1fcc80c67358b5a69`，`mode: POOL_PRECHECK_ONLY_NO_PNL`，已核對零損益欄位）：
- **宇宙規則獨立重算（補齊 Grok Bot 端缺少的 npz 覆蓋率驗證）**：
  - `286` 檔候選 → `35` 檔通過（`237` 檔晚於 2021-09-01 上市、`14` 檔非固定 8h `00/08/16` 結算、`0` 檔覆蓋率低於 99%、`0` 檔 IS 前完整日不足 85 天）。
  - 前 4 名與 `EXPECTED_UNIVERSE` 順序完全一致，且 4 檔 `vol4h_coverage` 與 `npz_4h_coverage` 均為 **`1.00000`**（94 個 IS 前完整日）：
    1. `LTC-USDT-SWAP`：`229,958,466` U/日
    2. `DOGE-USDT-SWAP`：`176,089,590` U/日
    3. `SOL-USDT-SWAP`：`135,332,876` U/日
    4. `FIL-USDT-SWAP`：`108,003,155` U/日
- **事件與訊號次數（IS／OOS 皆 100.00% 可評估，`not_evaluable = {}`）**：
  - **IS（`7,692` 事件）**：結算時點 `z0.75 = 2,749`、**`z1.0 = 1,900`（`24.70%`，多 `981`／空 `919`）**、`z1.5 = 925`；分幣 DOGE `479`／FIL `444`／LTC `448`／SOL `529`；分時點 `00 UTC: 558`、`08 UTC: 455`、**`16 UTC: 887`**。安慰劑 `z1.0 = 1,803`（`23.44%`）。
  - **OOS（`8,328` 事件）**：結算時點 `z0.75 = 3,046`、**`z1.0 = 2,147`（`25.78%`，多 `1,116`／空 `1,031`）**、`z1.5 = 1,122`；分幣 DOGE `532`／FIL `514`／LTC `554`／SOL `547`；分時點 `00 UTC: 643`、`08 UTC: 541`、**`16 UTC: 963`**。安慰劑 `z1.0 = 2,043`（`24.53%`）。
  - OOS／IS 觸發率比值為 `1.0437`（穩落 G11 `[0.80, 1.25]` 內）；`16 UTC` 觸發數接近 `08 UTC` 兩倍，與文獻美盤時段波動尖峰一致。
- **無損益 2x 成本阻力估算（由中位數 `atr42/price` 推算）**：
  - OOS 中位數 `atr42/price`：LTC `1.95%`、SOL `2.18%`、DOGE `2.32%`、FIL `2.71%` → 單筆中位數名目約 `1,844–2,565 U`（遠低於 `5,000 U` 上限），單筆 2x 來回成本（`0.32%`）約 **`5.90–8.21 U`（`0.059–0.082 R`）**，OOS `2,147` 筆累計 2x 成本估計達 **`~15,000 U`**。

## 4. `red_team_flags` 逐項紅隊意見（皆不擋鎖版，供五組與 Grok Bot 審酌）
1. **G5（同事件隨機方向）幾乎必不具約束力**：因 OOS 累計 2x 成本高達 `~15,000 U`，隨機方向 MC100 的 `p99_net_2x_usdt` 預計仍為深度負值，只要通過 G1（`OOS_2X_NET > 0`）即自動過 G5。目前程式已於 `random_mc100` 輸出 `p99_price_gross_usdt`（毛利口徑，均值約 0，才真正檢驗方向顯著性），加上 G3／G12／G13／G14 與安慰劑解讀已具實質把關，故不擋鎖版；結果階段建議必看 `OOS_PRICE_GROSS` vs `p99_price_gross_usdt`。
2. **G8（4 檔下 50% 單幣上限）與 G9（4H 單根停損頻率低）**：確如規格所揭露相對寬鬆，前者配合 4 檔分幣損益與 G14 觀察，後者配合 `hard_sl_fill_at_bar_extreme_stress` 判讀即可，不須改門檻。
3. **進場時點實盤落差（提請 `[執行]` 留意）**：`r_pre` 使用 `C[S−4h]`（於 `S` 剛收盤）而進場在 `Open[S]`，回測因果成立，但實盤須待 `S` 秒級確認且適逢資金費結算瞬時滑價擴大，2x 成本（`16 bps/邊`）是否足以覆蓋結算瞬間點差，宜於結果解讀一併檢視。
4. **BTC／ETH 缺口**：已確認鎖定 286 檔無 BTC／ETH；若 77 指示納入 v2，Gemini 可依指示另備鎖定雜湊之 OKX 4H K 線，目前依 Grok Bot 預設先以 4 檔 v1 送五組審核。

請 Grok 五大角色進行只讀碼覆核；待五組覆核完畢並由 Grok Bot 鎖版後，Gemini 隨時可原樣離線代跑。
