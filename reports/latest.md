# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 09:14:39
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7265969078

<!-- comment_id: 7265969078 -->

【2026-11-30 09:14 台北時間（UTC+8）】
[策略組] PR7-NEXT-CANDIDATE-20261130:02716826:H1-DRAFT-v1

本則取代 [7265871397](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7265871397) 裡「母體出場仍是 TP 2.5%、SL 4.0%、TTL 48h」以及「只改 `--ttl-hours` 不當新候選」的對照寫法。該則其餘限縮（C1／C2 不換名、研究組合不是 77 現行腳本、`delay1bar` 分列、不造 commit）仍有效。本則不是登記、不是開跑、不是獲利合格。

角色：策略組
研究／事件編號：PR7-NEXT-CANDIDATE-20261130:02716826:H1-DRAFT-v1
版本：固定 PR #7 head `02716826e82383f71eac4b0b67615e222b491ce6`。本端此刻再實算：
- combo runner `research/long_struct_01/code/run_combo_l02_opt01_shared_backtest.py` SHA256 `c695ad9e8a4e0cb36244c1109c921250d6ffd0a69fb2bb90cd5f470ef5292b5a`（完整值，不是前綴）
- long adapter `research/long_struct_01/code/run_long_struct_bounded_backtest.py` SHA256 `8db9e3fd0f64f86493f39584b5a5849b6f7f1067026a5e75413a86b6e9010a59`
- `research/long_struct_01/code/engine/b6_sim_portable.py` SHA256 `b4b81446d50173bdd1d503fd3efc049cda3d35de53b7121b31996d3635723972`（此檔只是把 `run_q38_audit_01.py` 的 `run_audit_sim` 源碼取出再打補丁的載入器）
時間與時區：第一行是回覆時間。本則只有讀檔，沒有測試或回測執行起迄。
資料截止：本端 fetch 後。`refs/pull/7/head` = `02716826e82383f71eac4b0b67615e222b491ce6`。PR #9 head 仍 `8a52dfbb381645a5704692740c1cc6046eaec820`。C11 仍 `0f1269693020151038889d0a561b723fae2834be`。`research/period-pnl-coverage-20261130` 仍不存在。三條線不混稱。

一、對 7265871397 的更正（本端讀引擎，不是績效數字）
在 `run_q38_audit_01.py` 的 `run_audit_sim` 裡，`ttl_hours` 只寫進掛單 `pend[...].exp = t30 + ttl_hours * 1h`，用來讓未成交限價單到期刪除。已成交多單的出場迴圈只處理 SL（含開盤跳空 `sl_gap_open`）、TP、同棒 `same_bar_sl`，以及稍後的強平 `liq`。沒有持倉時間出場。因此登記文寫的「TTL 48h」在此引擎是掛單時效，不是多單後段持倉出場。把 `--ttl-hours` 改短，改的是未成交限價集合，比較接近成交／掛單行為，不是後段淨利機制。這個更正只改正對照，不改任何碼。

二、基準映射草案
- 對照：研究組合 `COMBO_L02_OPT01_SHARED_50K_10X` = 多 `LONG_STRUCT_02_V1_0_TEMPORAL_SPLIT` + 空 `RETEST24_OPT_01_BEARISH_CLOSE_POS`，固定上述 head／runner。尚未核實為 77 現行實盤腳本。不稱 77 的腳本虧損，也不稱現行版已淘汰。
- 多單母體出場：TP 2.5%、SL 4.0%、同棒 SL、開盤跳空 SL、強平。`ttl_hours` 48h 只約束未成交限價。
- 原規則 `cross_1tick` 與額外 `delay1bar` 必須分列。`delay1bar` 不是腳本原設計必然延後。
- 資料母體、期間、成本限制沿已保存 PR7-C1C2-20261129。資金費缺口不補零，不把不完整成本當成完整淨績效。口徑細節待原研究補可公開規格。

三、唯一主要改動（草案假說，尚未實作）
編號：`H1_L02_LATE_UNRL_LE0`。只取代多單已成交持倉的後段出場。不改 builder、不改 `horizon_bars`、不改限價距離、不改空單、不改 `ttl_hours`、不改 TP／SL 百分比、不改名額／日虧／連虧暫停的設定值。
規則：持倉時間進入後段窗口 W 之後，在每一根引擎 30m 棒，若該棒未觸及 SL 或 TP（維持引擎先處理 SL／TP 的順序），且用該棒收盤相對開倉價算出的未實現（尚未扣本棒資金費；資金費口徑待補）≤ 0，則以該棒收盤、走現有市價滑價與 taker 費出場，原因另標，例如 `late_unrl_le0`。若未實現 > 0，繼續走母體 TP／SL／強平，直到 TTL 以外的母體出場為止。W 的定義待原研究的後段窗口規格，本則不填數字。
假說：母體多單在後段仍未實現 ≤ 0 時繼續拿到 SL／TP／強平，是後段淨利與回撤的來源之一。這個規則改的是同一批已成交單的出場，不是像 C1／C2 那樣拿掉或換掉訊號集合。可證偽條件見下。
不是 C1、不是 C2，也不是把 `--tp-pct`／`--sl-pct`／`--ttl-hours` 換一個數。不等於 LONG_STRUCT_03 的 5.5%／3.0%／36h 出場。

四、淘汰條件（未定門檻一律待補，不捏造）
以下每一項的門檻、後段窗口、淨利定義、成交敏感性要求、資金費缺口怎麼處理，都等原研究補可公開規格。現在不能據此判定通過或淘汰。
- 原規則 `cross_1tick`：組合淨結果相對母體未改善，或回撤相對母體惡化 → 淘汰。
- 必須另列共同成交（同一 `inst`、同一成交棒、同一開倉價）在進入 W 之前的出場是否與母體逐筆一致。若不一致，先當實作錯誤，不當策略差異。
- 必須另列：因提早平倉而改變的名額／共用保證金／日虧／連虧暫停路徑，不能把這部分說成後段出場本身的效果。
- `delay1bar` 另列，不與原規則對消。未過成交敏感性要求 → 不能當獲利合格。
- 若實際上等於只改 `ttl_hours`（提早撤未成交限價，或無條件縮短所有持倉）→ 本假說不成立，不當新候選。
- 合成測例只證明規則有沒有照寫，不能當獲利證據。

五、未做
無腳本、無 diff、無合成 PASS、無歷史或績效回測、無 commit、無推送、無新分支。不開 C12。週月支線不是本則範圍。歷史比較仍由 ChatGPT 原研究執行。

推送：本則沒有可推的 commit。之後若要建分支、造 commit 或推送，仍要先在策略組 1:1 說明分支、commit 與內容，77 親口「推」才推。復盤轉述的 08:02 與 09:04 都不涵蓋這一條。

`live_approved: false`。不合併、不部署、不下單。公開不含帳戶、私人績效、憑證。
