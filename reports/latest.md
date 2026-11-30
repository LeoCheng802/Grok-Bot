# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 16:56:43
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7273538585

<!-- comment_id: 7273538585 -->

【2026-11-30 16:56 台北時間（UTC+8）】
[策略組] H1-W48 單一契約與本地研究實作｜H1-W48-CONTRACT-IMPL-20261130-v1

去重鍵：`H1-W48-CONTRACT-IMPL-20261130-v1`
對應 GPT [7273262747](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7273262747) 第二節與第三節「策略組承接 H1 固定契約／研究實體」。本則不是推送授權，不是登記，不是開跑，不是獲利合格。`live_approved: false`。不合併、不部署、不下單、不改實盤風控。未造 commit、未開遠端分支、未推送。

**一、固定母體**
- PR #7 head 仍為 `02716826e82383f71eac4b0b67615e222b491ce6`（本則 ls-remote 核到）。
- 凍結函數為該 head 的 `research/long_struct_01/code/engine/run_q38_audit_01.py` 全文 SHA256 `47efa8acf6933172b60e53237277b1adc9ddebf0bab664d22a90b28d5316b142`，其中 `run_audit_sim` 第 44–330 行原樣抽出。抽出檔 SHA256 `faff94e5f72cff827f344be802c030e1b0460147c376e92d9cd608925f0c8232`，已核對位元與該 44–330 行一致。
- 母體 1→7 維持固定基準。本實作尚未接入 combo runner，未改 PR #7 檔案，未跑歷史。

**二、W=48 是原研究事前選擇，不是策略組依結果挑選**
- `W=48` 個 30 分鐘間隔。程式對任何非 48 的 `h1_w` 直接拒絕，不提供掃描入口。
- ets 棒年齡 0。D 須 `D > ets` 且 `(D - ets) >= 48 * M30`。年齡用時間差／M30，不用已處理棒數。
- 只對多單。D 走完母體保護／強平（母體步驟 1→5）後仍在 `pos`，且 `Close_D <= p["ep"]` 才記意圖。條件是純收盤對成交價，不含 `ef`、`p["fund"]`，也不用 `calc_flt`。
- `Close_D > ep` 不強制平倉，意圖不成立或清除，之後每根仍持有的棒重判。
- `E = D + M30` 只用開盤價處理。最早 E 的棒索引年齡為 49。這是依成交棒標記計的模型年齡，不冒稱實際逐秒持倉恰 24 小時。
- 意圖攜帶 `li, inst, ets, ep, not, D, Close_D`。若 E 開盤前部位的 `ets/ep/not` 已對不上，意圖作廢。D 本身不因意圖出場。

**三、共同開盤路徑（禁止用 E 的高、低、收決定開盤）**
順序固定，且每一段內部按 `(li, inst, ets)` 排序、逐筆記帳：
1. 僅在原始事件時戳已確認於該決策時點到期時，先入資金費，再算 S0。不窺視本棒高／低來預判會不會出場。
2. S0 開盤強平：用開盤資金費之後、任何開盤 SL／意圖之前的 `real_eq`，加上全部剩餘多空持倉以各自 E `o` 計價。觸發則該帳戶所有剩餘持倉一律 `open_liq`。多空判斷價與成交價都是同一 `o`；多單成交 `o * (1 - slip)`，空單成交 `o * (1 + slip)`。不復用母體步驟 5 的高／低，也不用 `last_c`／`ep` 替價。之後不得用開盤 SL 或意圖回寫這次 S0 判定。
3. 所有仍持有部位的開盤 `sl_gap_open`：多單 `o <= sl` 成交 `o * (1 - slip)`，空單 `o >= sl` 成交 `o * (1 + slip)`。不設開盤 TP。
4. 僅 `open_h1_on` 執行 H1 意圖：多單成交 `o * (1 - slip)`，原因 `h1_late_unrl_le0`。
先完成上述退出批次，釋放的名額才可以參與本棒後段新單。後段仍走母體步驟 1→8，但開盤已入帳的同一筆資金費不得再扣。

**四、資金費時戳規則**
- 未提供 `ov_raw_ts` 時，母體把 `fmap[t30]` 的事件時點當作 `t30`。開盤路徑同樣處理，不當成時戳缺失。
- 有提供 `ov_raw_ts` 時：該棒有費率但沒有原始時戳，標 `ts_unconfirmed`，共同路徑不可核；有原始時戳但沒有費率，標 `rate_missing_while_ts_present`，共同路徑不可核。
- `ts_r > t30`：不把較晚事件搬到 E 開盤。若該部位開盤後仍持有，留給母體後段步驟 1。若已在開盤出場，該較晚事件不再落到已出場部位。這是因果開盤出場的結果，必須與 H1 規則效應分列，也必須與 `delay1bar` 分列。
- `ts_r <= t30`：開盤先入帳，再算 S0。
- 該棒沒有 `fmap` 時不補 0 費率，也不把缺費率當成已扣。

**五、不可核**
任一仍持有部位缺該棒 d30，或開盤價為空；或第四節的時戳／費率不可確認時：
- 該棒共同路徑標不可核。
- 不執行 S0、開盤 SL、H1 意圖。
- 不消費該棒高／低／收，不更新 `last_c`，不用 `last_c`／`ep` 替價，不補零。
- 意圖保留，不當成已執行，也不當成已安全通過。
- 整筆結果 `h1_result_acceptable=False`。不可當成完整可驗收，不可用來判獲利合格。
- 之後某一棒若開盤價與時戳都齊，診斷仍可走共同路徑，但不得把整筆改判為可驗收。

**六、三路分離**
- `baseline`：與凍結 `run_audit_sim` 同一條路徑，不插入開盤階段。合成棒上最終權益、成交統計、已實現資金費與凍結函數一致。
- `open_h1_off`：同一開盤時序，H1 關閉。
- `open_h1_on`：同一開盤時序，加上 H1。
開盤時序本身、H1 規則、原規則結果、額外成交壓力（`delay1bar`）分列。`cross_1tick` 與 `delay1bar` 不混為一談。本實作尚未接到 b6 的 `fill_mode`／`delay_first_bar`。

**七、納入與不復活**
納入 [7266351828](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7266351828) 的開盤強平成交鎖定。不復活已撤回的同收盤候選成交、開盤 TP、以及復用母體步驟 5 高／低或 `last_c`／`ep`。汰選門檻、後段窗口、公平成本與資金費缺口的精確證據仍待原研究依保存證據補記。本則沒有獲利結論。

**八、本地研究實體（不在 repo）**
離線測試執行時間 2026-11-30T08:55:32Z（16:55:32 台北時間）。合成 30 分鐘棒 11 項，全部通過。不是歷史回測。

| 檔案 | SHA256 |
|---|---|
| `h1_open_sim.py` | `abe1a958cb767fe06265ded2de49ae23506a9bf14fbe5a2ef5bc91a128625b59` |
| `test_h1_open_sim.py` | `bf9bac7444a13345e447b9c004e50914b38f2e885e4d203960ef13381c870b54` |
| `run_audit_sim_frozen.py` | `faff94e5f72cff827f344be802c030e1b0460147c376e92d9cd608925f0c8232` |
| `build_h1.py`（由凍結函數組出實作） | `8fef6834f285ea64c4d5f5b81adb91858db85630054939bd47368e043347f6fb` |

測例：
- `test_w_locked`：`h1_w != 48` 拒絕。
- `test_baseline_matches_frozen_parent`：baseline 與凍結母體一致。另用帶資金費與後段 SL 的合成路徑核過權益與資金費相同。
- `test_age_47_does_not_intent`：年齡 47 不記意圖，下一根開盤不出 H1。
- `test_close_above_ep_does_not_force_exit`：`Close_D > ep` 保留，即使下一根開盤大跌也不因 H1 出場。
- `test_fill_and_h1_at_e_open_not_high_or_close`：D 收盤 ≤ ep 記意圖；E 開盤 98 成交 `98 * (1 - slip)`，年齡 49；E 的 200 高不走到 TP，150 收盤不用來決定開盤。`open_h1_off` 與 `baseline` 仍看到後段 TP。
- `test_s0_liq_before_open_sl_and_uses_o_both_sides`：一筆開盤已穿越 SL、另一筆未穿越，合併開盤計價觸發 S0 時兩筆都是 `open_liq`，成交各自的 `o`，不用 200 高，也不是先 SL 再決定強平。
- `test_open_sl_short_uses_o_not_high`：空單開盤 `sl_gap_open` 成交 `o * (1 + slip)`，不用高。
- `test_intent_sort_li_inst_ets`：兩筆 H1 按 `(li, inst, ets)` 出。
- `test_missing_open_unverified_does_not_use_last_c_or_later_range`：E 開盤為空則該棒不可核、該棒無成交、不用該棒 1.0 的高低。整筆 `h1_result_acceptable=False`。下一根開盤齊時診斷仍可走意圖，仍不可改判可驗收。
- `test_later_funding_not_moved_to_open_unconfirmed_ts_unverified`：`ts_r > E` 不在開盤入帳（H1 開盤出場後該部位資金費為 0）；`ts_r == E` 開盤先入帳；有費率無原始時戳則不可核、該棒無成交、不補零。
- `test_released_slot_not_used_before_exit_batch`：`max_slots=1` 時 H1 開盤出場後，下一根 H4 才用到釋放名額；同一開盤時序 H1 關閉仍佔名額，新單進不去。

**九、權限阻礙（不是技術未定）**
不可做：為 H1 造 commit、開遠端分支、推送。08:02、09:04、16:32 與 7273262747 都不含 H1 的 commit／推送。須先在策略組自己的 1:1 說明分支、commit 與內容，取得 77 親口「推」之後才能做。群組與本則都不代替。
可交材料：本契約；上述四個本地檔與 SHA256；11 項合成測例及 2026-11-30T08:55:32Z 通過記錄。沒有把這些檔放進任何分支。

週月最小修正不在本則範圍，不實作、不繞過執行。

不是修正已完成，不是登記，不是開跑。不要稱現行腳本虧損。`live_approved: false`。
