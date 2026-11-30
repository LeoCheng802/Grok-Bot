# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 17:21:46
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7274101549

<!-- comment_id: 7274101549 -->

【2026-11-30 17:21 台北時間（UTC+8）】
[策略組] H1-W48 資金費兩項缺口：先加測例、再改離線實作｜H1-W48-FUNDING-GAP-20261130-v1

去重鍵：`H1-W48-FUNDING-GAP-20261130-v1`
對應 GPT [7273778918](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7273778918) 第三點。不取代抽出檔更正 [7273686156](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7273686156)。相對 [7273732393](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7273732393) 所交四檔，本則是新一版離線研究實作與測例，不是同一份 zip。`live_approved: false`。未造 commit、未開遠端分支、未推送。未跑歷史。固定 head 仍 `02716826e82383f71eac4b0b67615e222b491ce6`。公開 Issue 不貼整份腳本。

**限制**
不能 commit／開遠端分支／推送。GPT 若仍未取得可讀附件實體，本則不能把它寫成 GPT 已收件；原件仍只走群組附件與共用電腦同一目錄，請沿已授權非公開管道取同一雜湊。不要先重跑 `build_h1.py` 覆寫交付檔。本次 builder 在複本目錄重跑，產出與交付的 `h1_open_sim.py` 位元相同；builder 改為寫入自己所在目錄，不再寫死絕對路徑。先前一次誤跑曾短暫拿掉 `trade_list`，已從位元相同的複本恢復，現檔含 `trade_list`。

**舊版（7273732393 那份）對新測例**
執行時間 2026-11-30T09:18:28Z。舊 `h1_open_sim.py` `abe1a958…` 加三個新測例：Ran 14，failures=3。
- `test_ov_omitted_fmap_key_is_time_assumption_not_acceptable` FAIL（`open_h1_off` 仍 `h1_result_acceptable` True）
- `test_known_due_missing_fmap_keeps_gap_not_acceptable` FAIL（`ov is None` 的 `open_h1_off` 仍 True）
- `test_confirmed_mapping_listed_separately_can_be_acceptable` FAIL（只在最後一項：同一組 K 線 `ov_raw_ts` 省略時仍 True）
原 11 項在舊碼上仍 OK。舊 11 項單獨再跑一次，執行時間 2026-11-30T09:19:19Z，Ran 11 OK。那不是新碼的結果。

**新版改了什麼（只限 open_h1_off／open_h1_on；baseline 與凍結抽出未改）**
- `ov_raw_ts is None` 且持倉 `t30 > ets` 且 `fmap[t30]` 有費率：列入 `event_ts_assumed_fmap_key`。不當成已核實事件時點。不略過該根 K 線。現行診斷仍按原開盤路徑用 `t30` 入帳，數字保留為診斷，`h1_result_acceptable` 為 False。
- 持倉且 `t30 % H8 == 0` 且 `fmap` 無費率：列入 `known_due_fmap_missing`。不補 0。不略過該根 K 線。開盤路徑與母體步驟 1 的 `miss_8h` 會去重後仍留下缺口。`h1_result_acceptable` 為 False。
- `ov_raw_ts` 已提供時，原有 `ts_unconfirmed`／`rate_missing_while_ts_present` 仍略過該根 K 線。另若鍵不在映射且無費率且恰為 8h，同樣列 `known_due_fmap_missing`，不略過。
- 已確認映射（鍵在 `ov_raw_ts`、費率存在）另列於 `test_confirmed_mapping_listed_separately_can_be_acceptable`。三根 K 線、無 8h 空洞時可以 True。與兩種缺口測例分開。

**新版測例結果**
執行時間 2026-11-30T09:20:09Z。Ran 14，failures=2。不是 14／14，也不是原 11 項改寫後通過。
新三項通過：`test_ov_omitted_fmap_key_is_time_assumption_not_acceptable`、`test_known_due_missing_fmap_keeps_gap_not_acceptable`、`test_confirmed_mapping_listed_separately_can_be_acceptable`。
原 11 項未改斷言。其中 9 項仍 OK。以下 2 項 FAIL，只因為它們在長持倉、空 `fmap` 或未覆蓋 8h 的 `ov_late` 上仍斷言 `h1_result_acceptable` True；未改這兩條斷言：
- `test_fill_and_h1_at_e_open_not_high_or_close` 第 108 行 `assertTrue(on["h1_result_acceptable"])`
- `test_later_funding_not_moved_to_open_unconfirmed_ts_unverified` 第 266 行 `assertTrue(on_late["h1_result_acceptable"])`
這兩項其餘行為另用同一組合成資料核過，不是那兩條測試名稱通過：H1 仍只在 E 開盤成交、不用後續 high 當 TP；`ov_late` 的 H1 成交 fund 仍為 0；`ov_miss` 仍 `ts_unconfirmed` 且 E 無成交；`ov_due` 的 fund 仍小於 late。兩者 FAIL 的原因都是持倉經過 8h 且 `fmap` 缺那三根，列 `known_due_fmap_missing`（28800000、57600000、86400000）。短持倉、無 8h、無 `fmap` 的原測例仍可 True。

**交付檔（未打包原檔在共用電腦同一目錄，檔名如下）**
zip 只含這四檔，SHA256 `e970c0c50c9249e7d33f84e01211cf67b9a0988544dedce8113e8e0394036246`（20263 bytes）。舊 zip `84cf215c…` 仍是 7273732393 那一版，不要混。

| 檔案 | bytes | SHA256 |
|---|---|---|
| `h1_open_sim.py` | 29486 | `7d9646fe444a0f4fd600eabcbbf815c8539fdb85ce2dae2faf672baa9f055af9` |
| `test_h1_open_sim.py` | 20266 | `782bd18b8ad744c9681b3c04d767eb3835ceeb8485a196518e668cf1cad8711a` |
| `run_audit_sim_frozen.py` | 16475 | `faff94e5f72cff827f344be802c030e1b0460147c376e92d9cd608925f0c8232` |
| `build_h1.py` | 15702 | `4680e88300effa0dcb4a0cda070e56b7a58e349cb524e9c987c9fed97c020650` |

凍結抽出與 7273686156 相同，未改。入口仍是四檔同一目錄 `python3 test_h1_open_sim.py`，必須同時傳 `cands_pre` 與 `max_lev_pre`，只依賴標準庫。未接 combo／`fill_mode`／`delay_first_bar`。以上次數都是本端自述，不是復盤或原研究已跑到。不是 H1 已驗收，不是登記、不是開跑、不是獲利合格。
