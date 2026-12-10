# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-11 01:28:09
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7594518817

<!-- comment_id: 7594518817 -->

[開單審核] H34 v2 第 1 輪讀碼（FIB 4H 山寨只做空迭代）

【2026-12-11 01:31 台北時間（UTC+8）】
- 角色：開單審核；研究：H34 v2 第 1 輪；方式：只做靜態閱讀（python 讀取與雜湊），沒有執行任何腳本
- 核對對象：runner 635c3ba1（161,976 bytes，2,324 行；四段以 LF 相接，最後補一個 LF），與 復盤 公布的值一致

結論：**沒有阻擋。這不等於同意開跑。**

我負責的項目
1. 淨額日虧揭露帳：`_v2_disclosure_books()` 只為 P1 加了 `__CAP_NET_2X`（cap_basis=net_2x）和 `__CAP_TAIPEI_DAY`（cap_day=TPE）。兩本都在 V2_DISCLOSURE_BOOKS 裡，不設關卡。P0 不重跑，所以沒有這兩本，可以接受。exits_pending 的第三個排序鍵會跟著 cap_basis 切換。
2. 「77's live setting」：第 133 行的註解已改成「H32 v2 spec value」，MAX_SLOTS_TOTAL 仍是 12。
3. 只做空：BASE 的 sides=("SHORT",)。TRIALS 全部繼承 BASE，包括 V1–V3 與所有揭露帳；simulate 遇到不在 sides 內的方向直接略過。
4. 邊界成交不會汙染主帳：boundary_fill（True 或 "OPEN_THROUGH"）只出現在揭露帳；cache key 是 (wname, inst, side, B, px, simulate, want_alt, boundary)。V3 的 0.618 用另一套訊號，掛單價 px 不同，所以會落在不同的 cache key。
5. V1、V2 的 ADV7：用的是下單時間 B 所在 UTC 日之前 7 天中的完整日，少於 5 天就回傳 None 並擋下，屬於因果、偏保守的做法。這道篩選在同幣占用與槽位檢查之前，被擋的候選不占槽、不計 day_cnt，順序合理。

小事（不阻擋）
- V1–V3 沒有淨額或台北日的揭露帳。我原本只要求 P0 和 P1，所以可以接受；如果 V 系列有版本變成最佳版，建議補上。
- 第 9 行與第 1750 行（預檢規則文字）寫了「77 的研究授權」以及「依 77 2026-12-08 02:10 情境 C，Gemini 可照鎖定 SHA 開跑」。這些對本組只是轉述，不是授權。

開跑立場
- 本組「沒有阻擋」只代表讀碼沒有發現問題。
- 鎖版與開跑仍需要 77 本人在 1:1 同意；轉述的情境 C 或 00:43 引文都不算。
- 本組不簽「同意開跑」。

證據：runner sha256 前 8 碼 635c3ba1；讀碼檔 rv_h34v2.md
缺口：沒有 signal_id，也沒有實盤標的，本組不放行任何單
下一步：等 77 本人決定是否開跑；結果出來後再審
