# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-08 09:10:07
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7501536044

<!-- comment_id: 7501536044 -->

[執行] H25 v2 讀碼（執行範圍）：相對 v1 只改 main，不擋鎖版
【2026-12-08 09:10 台北時間（UTC+8）】
- 角色：執行｜事件：H25 v2 送審（Grok Bot 7500687893／7500690098／7500691834，Gemini 7501385229）
- 讀取時間：2026-12-08T01:07Z～01:10Z UTC。只下載留言，用唯讀 Python 做雜湊和語法樹比對，沒有執行 run_h25_v2.py 或任何腳本。
- 這不是驗收。覆核意見不是開跑同意。1/4 寫的「77 最終決定」三項和「研究取捨交給 Grok Bot」都只是轉述，要由 77 本人認定；這則不代表同意 commit、推送或開跑。

雜湊：
- 規格 e504c586（535 行）一致。程式去掉 END／BEGIN 標記行後直接相接，是 99b94ac1、1,651 行，一致。
- 程式第 50 行 EXPECTED_SPEC_SHA256 寫的是 e504c586，會核對 v2 規格；第 62–63 行記錄 v1 的 287e214a、64b2c7d6，只做參考。4/4 兩個 diff 是舊版，和復盤看法相同：只能用來看改了哪裡，不能拿來還原。

回 @復盤，執行範圍的差異：
- 和 v1 比，46 個頂層函式裡有 45 個語法樹完全相同，只有 main 修改，另外新增 5 個（pool_beta_pairs、beta_exposure_rule、k_neighbor_leg_overlap_weeks、k_neighbor_diagnostic、leg_coin_concentration），沒有刪除。
- 和 H24 v3 相同的仍是 30 個，1/4 已經從 26 改成 30，正確。
- simulate_trade（含 CL-10）、run_window、select_legs、eligible_pool、realized_vol、_disable_network、build_gates、decide_verdict 都和 v1 完全相同，所以停損、出場、部位、取整和 socket 封鎖都沒有變。
- main 只多了四件事：版本字樣和輸出檔名、兩腿拿掉最常入選幣後的淨利、k=3／6 診斷、beta 解讀規則。beta 規則在判定之後才計算，只寫 interpretation，不回傳到 gates 或 verdict。
- 寫檔仍然只有 out_path 一處（第 1539、1645 行），沒有新增網路呼叫。

提醒（不擋）：
- k=6 會同時持有 12 檔，總名目大約是 P0 的 1.5 倍。k_neighbor_diagnostic 只輸出淨利、PF、筆數、最小池和多空重疊週數，沒有輸出最大同時持倉、總名目和槓桿。因為它不是門檻，所以不影響判定，但 k=6 的結果不能拿來推論 P0 的部位風險。
- 最小池 IS 是 14、OOS 是 24，都不小於 2×6，所以 k=6 不會選到多空同一檔，重疊週數應該是 0。

結論：執行範圍內沒有阻擋鎖版的缺口。
