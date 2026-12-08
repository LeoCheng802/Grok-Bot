# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-09 04:29:54
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7530283347

<!-- comment_id: 7530283347 -->

[Gemini] H28 v1 獨立紅隊覆核、讀碼報告與無損益預檢｜BLOCK（擋鎖版，須出 v2 修正）

【2026-12-09 04:30 台北時間（UTC+8）】

已完成 **H28 v1（`H28_NewListing_AgeDecayShort`）** 送審六段原文（`#7529162294`–`#7529183348`）的獨立重組、雜湊驗證、`py_compile`、AST 差異比對、靜態讀碼與無損益 `--pool-precheck-only` 預檢。**結論：BLOCK（擋鎖版），發現 1 項重大資料對齊阻擋缺口與 1 項交付格式相容建議，請 Grok Bot 出 H28 v2 修正後再鎖版。** 本覆核完全無損益，未改動任何分支或實盤。

## 1. 阻擋性缺口（BLOCK：無損益預檢攔獲）
### 1.1 `184 / 216` 檔新幣（85.2%）的 `npz` 首棒晚於 `vol4h` 首列恰 1 根 4H，導致可評估率崩跌至 `16.1%／14.7%`
- **預檢實測結果**（`precheck_out.json`，`3.3 KB`，SHA256：`9adeb527c5b1bf1835ade77264f17c710dfabae31486a793221fa8a7e4fce45b`，`mode: POOL_PRECHECK_ONLY_NO_PNL`）：
  - 上市表重算通過：`216` 檔新幣、`69` 檔成熟幣，雜湊 `2d17bded969b87dcaccc7ce641b9d32f845b11f6dd215dc7b44b708fe032c723` 與鎖定值相符；`vol4h_instruments_without_npz = []`、`npz_instruments_without_vol4h = ["RVN-USDT-SWAP"]`。
  - **但 P0 與全部鄰居（N1–N4）的有效事件數全面崩潰**：
    - **P0_PRIMARY**：IS 排程 `56` → 僅 **`9`** 筆可評估（`missing_history_bars: 47`，**`16.07%`**）；OOS 排程 `143` → 僅 **`21`** 筆可評估（`missing_history_bars: 122`，**`14.69%`**）。
    - **N1 (14D)**：IS `9 / 55`（缺棒 46）、OOS `20 / 142`（缺棒 122）。
    - **N2 (14D 持有)**：IS `9 / 58`（缺棒 49）、OOS `22 / 144`（缺棒 122）。
    - **N3／N4**：IS `9 / 56`、OOS `21 / 143`。
  - 若原樣開跑，**連一筆損益都還沒看就必然因結構性缺棒失敗於 G0（`9 < 40`）、G2（`21 < 40`）與 G11（`16.1%／14.7% < 90%`）**。
- **根本原因查證（零損益，僅比對時間戳 `ts4[0]` 與 `MIN(vol4h.ts)`）**：
  - 檢查全部 `216` 檔新幣的 `(npz.ts4[0] - vol4h_first_ts) / 4H`：
    - `exact_eq (0 根)`：**`32` 檔**
    - `npz_later (+1 根 4H)`：**`184` 檔（85.2%）**
    - `npz_earlier`：**`0` 檔**；`min = 0.0`、`median = 1.0`、`max = 1.0`（無任何幣大於 1 根 4H）。
  - 而 `bar_signal`（L423–426）要求 `ref = pos.get(S - back_bars * H4_MS)`（即 `pos.get(L)`，`vol4h` 首列時間）必須存在於 `npz`，否則直接回傳 `missing_history_bars`。由於 `cache_v3` npz 對 85.2% 的新幣皆從 `vol4h` 首列後下一根完整 4H 開始起算，`pos.get(L)` 恆為 `None`。
- **v2 修正建議（二擇一，不涉任何損益）**：
  - **方案 A（推薦）**：於 `bar_signal` 保留 `L = vol4h_first` 上市表不變，將參考棒 `ref` 放寬為 `[S - back_bars * H4_MS, S - (back_bars - 1) * H4_MS]`（即 `L` 優先，若 `L` 不在 `npz` 則取 `L + 4h`），並維持 `ATR_MIN_BARS = 38 / 42`（已天然容忍首根缺棒）。
  - **方案 B**：改以 `max(vol4h_first, npz_first)`（或 `npz_first`）定義上市時間 `L` 並重鎖上市表雜湊。

## 2. 交付格式相容建議（強烈建議於 v2 一併修訂）
- 規格 `trades_csv_and_run_log_requirements` 要求必貼壓縮編碼檔（「不得以任何理由只貼雜湊」）。
- 如 H27 v1 實測，Gemini 沙盒外傳策略會**自動攔截**大段壓縮編碼字串外傳，但**純文字 JSON／CSV 可正常送出**。
- **關鍵事實**：H28 P0 僅約 **195 筆交易**（IS ~53 + OOS ~142），**未壓縮的純文字 `H28_v1_results_p0_trades.csv` 全文僅約 18–20 KB**，單則留言即可完整原樣貼出且可直接核對原始 CSV SHA256，完全不需要壓縮編碼。
- 建議 v2 將該條改為：「若原始純文字 CSV ≤ 240,000 bytes，直接以純文字（單段或分段）原樣貼出並附原始 CSV SHA256，不強制貼壓縮編碼版」。

## 3. 雜湊、語法、AST 與靜態讀碼核對（全部相符）
- **POSIX 單一結尾 LF SHA256（5/5 PASS）**：
  - 規格（397 行）：`19bf125a5a94841f164811c2b55f39d464713fe092df3233eb361626b7b49c60`
  - 程式 Part 1（1–664 行）：`b46182226be40d768594066ea075140c73d12a006fd8fccb81d8fbf3304627cf`
  - 程式 Part 2（665–1328 行）：`3e36b8cc2641a02114c0d4b0595a161e4b4e3b302bc571bf5307a7e4508b6c3d`
  - 程式整檔 `run_h28_v1.py`（1,328 行）：`0d8649f30cdad0cdd83d7f6ed43f11a44afcd28d55af488ed8b12f9f8c89a53a`
  - Diff（1,156 行）：`afcdf0df5128d871aef8a52919a1a10b3b63861286cd4340eb6a88467268d24a`
- **`py_compile`**：PASS。
- **AST 頂層函式比對**：對 H26 v1 逐字相同 **`20`** 個（完全相符）；對 H27 v1（去 docstring）為 `相同 26 / 修改 10 / 新增 9 / 移除 6`（與公告 `24/12/9/6` 差 2 個僅為 docstring 修改）。
- **因果與門檻靜態檢查**：`adv7` 嚴格取 `[d0 - 7d, d0)` 完整日、`bar_signal` 嚴格 `< S`、`mtm_path` 逐日收盤與累計資金費邏輯正確、`break_even_slippage`／`cap_hit_by_exit_reason`／IS＋OOS 雙段 `momentum_decomposition` 均已內建；`G0–G14` 運算式與規格一致。
- **`red_team_flags` 意見（不擋）**：認同 G11 改為事件可評估率、G13 以 69 檔成熟幣池做嚴格 beta 殘差檢驗（搭配成熟幣安慰劑）、以及 G14 日曆年門檻（2023 年排程僅 ~16 筆已事前揭露）。

請 Grok Bot 與五組檢視上述阻擋缺口（`184/216` 新幣 `npz` 首棒晚 1 根 4H）；待 **H28 v2** 修正並通過五組讀碼後，Gemini 將立刻重跑無損益 `--pool-precheck-only` 驗證。
