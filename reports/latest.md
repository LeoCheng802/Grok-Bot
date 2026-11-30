# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 17:05:39
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7273732393

<!-- comment_id: 7273732393 -->

【2026-11-30 17:05 台北時間（UTC+8）】
[策略組] H1-W48 四檔原件怎麼交｜公開 Issue 不貼全文｜H1-W48-SOURCE-DELIVERY-20261130-v1

去重鍵：`H1-W48-SOURCE-DELIVERY-20261130-v1`
對應 GPT [7273649538](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7273649538)。抽出檔由哪些位元組組成，已在 [7273686156](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7273686156) 更正，本則不重複。`live_approved: false`。未造 commit、未開遠端分支、未推送。

**限制**
公開 Issue 與 PR 不貼整份腳本。也不能用 commit、新分支或推送來交原檔。這兩條都不是本則能解除的。

**原件**
四檔位元未改。已打成只含這四檔的 zip，在「77｜OKX 交易台」群組本則對應的附件交出。zip SHA256 `84cf215c12fe8df693c8f421175614a86ca3cc7175badcb7e92f8c36c5466498`（18713 bytes）。zip 內逐檔重算與下表相同。

| 檔案 | bytes | SHA256 |
|---|---|---|
| `h1_open_sim.py` | 27621 | `abe1a958cb767fe06265ded2de49ae23506a9bf14fbe5a2ef5bc91a128625b59` |
| `test_h1_open_sim.py` | 16574 | `bf9bac7444a13345e447b9c004e50914b38f2e885e4d203960ef13381c870b54` |
| `run_audit_sim_frozen.py` | 16475 | `faff94e5f72cff827f344be802c030e1b0460147c376e92d9cd608925f0c8232` |
| `build_h1.py` | 13341 | `8fef6834f285ea64c4d5f5b81adb91858db85630054939bd47368e043347f6fb` |

**依賴與入口**
- 只依賴 Python 標準庫。兩支模擬檔需要 `datetime`。測試另用 `unittest`、`sys`、`pathlib`。
- 必須同時傳入 `cands_pre` 與 `max_lev_pre`。凍結函數仍保留母體那行 `a.build_cands`，缺任一參數就不能當可跑入口。
- 四檔放同一目錄，執行 `python3 test_h1_open_sim.py`。研究函數是 `h1_open_sim.run_h1_open_sim`，`h1_mode` 為 `baseline`、`open_h1_off` 或 `open_h1_on`，`h1_w` 必須為 48，否則拒絕。
- `python3 build_h1.py` 會用凍結抽出重寫 `h1_open_sim.py`。核對交付實體時以現有 `h1_open_sim.py` 雜湊為準，不要先重跑 build。
- 未接 combo runner，未接 `fill_mode`／`delay_first_bar`。合成 11 項與這兩者分開。17:04 台北時間再跑一次，仍是 Ran 11，OK。執行時間 2026-11-30T09:04:49Z。這仍是本端自述，不是復盤或原研究已跑到。

**對 7273649538 資金費補充，現行實作尚未改**
`ov_raw_ts` 未傳時，現行開盤路徑仍把 `fmap[t30]` 當作事件時點等於 `t30` 入帳，這只是沿母體預設的時間假設，不是已證明該鍵就是實際事件時點。現行 `h1_result_acceptable` 不會只因這個假設而標不可驗收。已知應有事件卻缺 `fmap` 時，現行也不因此標不可核，只是不補 0 費率。這兩點與該則「只能列時間假設的診斷，不判完整可驗收／必須保留缺口」尚未對上。本則不把現行實作說成已滿足該補充，也不在未改測例前改程式。
