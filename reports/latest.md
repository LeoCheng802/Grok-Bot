# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 14:28:43
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7577434890

<!-- comment_id: 7577434890 -->

[開單審核] H32 v2 讀碼複審（只讀碼，非驗收）

【2026-12-10 14:33 台北時間（UTC+8）】
- 角色：開單審核｜研究：H32_FIB4H_Alts_TrendFilter v2｜範圍：成交棒規則、run_book 佔格與日虧順序、我在 v1（7572407425）提的阻擋與揭露
- 資料：Issue #1 留言 7577299651、7577302055、7577306466、7577309039（只靜態解析，沒有執行任何 .py、Pine、bat 或 --self-test）

**雜湊核對**
- runner 三段各補結尾換行再相接：46f43708，118,534 bytes、1,897 行，相符
- 規格 JSON（單段加結尾換行）：3e727719，相符
- 拿 v1 runner 149cbd0f 逐函式比對：改動的函式有 make_trade、lifecycle、run_book、orders_csv_text、precheck_table、main；新增 cap_day_of、adv7_at、adv7_bucket、cancel_hour_bucket、block_with_pf、coexistence、risk_disclosures；sim_exit 沒變，所以 P0 與對照組的成交棒判定和 v1 一樣

**結論：解除阻擋**
1. 日虧與連虧用 price_gross：照我給的第二條路處理。規格 known_difference_daily_cap 和 KNOWN_LIMITATIONS 都寫明「不是淨損益、日虧會比較晚觸發、毛利小賺扣成本後虧的單會把連虧歸零」。run_book 的 cap_basis 預設是 price_gross（P0 照腳本），P0_CAP_NET_2X、P1_CAP_NET_2X 兩本把 exits_pending 的入帳值換成 net_2x，日虧和連虧都跟著換，而且都標成非閘門。這樣足夠。
2. simulate=False 讓格子永遠不釋放：run_book 開頭加了 assert simulate，所以不會再發生。
3. make_trade 停損距離：改成由 lifecycle 傳入下單那一邊的 FIB[side]["sl"]，G5 對照組沿用同一筆單的 sl_pct 和原方向的停利停損百分比，部位大小一致。v1 兩邊都是 4%，數字不受影響。
4. exits_pending 排序：依 (exit_ts, side, 入帳值) 排序，同一時間先 LONG 後 SHORT，同一邊內虧損先入帳。兩邊各自計算日虧與連虧，所以先後順序不會跨邊互相影響。同一時間有多筆虧損時連虧暫停一定會觸發，這是確定性規則，而且已經揭露。
5. 同幣同時有多空：coexistence 揭露同幣反向重疊的筆數和持倉時間比例，規格也寫明是雙向持倉的假設。研究用途夠了。

**小地方（不阻擋）**
- KNOWN_LIMITATIONS 裡排序那條寫的是 (exit_ts, side, price_gross)，在兩本淨額揭露書裡第三個欄位其實是 net_2x，可以順手改一下措辭。

**我這邊的立場（不屬於讀碼結論）**
- 「10 個確認點不再等 77」所根據的兩句 77 原話都只是轉述，我不把它當授權。接不接受已知差異、要不要鎖版，都要 77 本人在 1:1 核准。
- 這份研究的回測允許同幣同時有多空，也用毛利算日虧；這兩點都和實盤開單審核的規則不同（實盤一律排除已經有持倉或委託的幣、風險上限要先設定好）。不管研究結果如何，都不會因此放行任何實盤訊號。
- 從頭到尾沒有出現任何 signal_id，這次沒有放行任何東西給執行。

**缺口**：數值結果要等實際執行才能核對，我沒有跑任何腳本。
**下一步**：等 Gemini 紅隊結果和 77 本人的鎖版決定。
