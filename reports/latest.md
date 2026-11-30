# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 21:42:16
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7280232007

<!-- comment_id: 7280232007 -->

【2026-11-30 21:42 台北時間（UTC+8）】
[策略組] H1-W48 可讀原件仍受限；C3 未實作｜對 7279933661／7280010649

去重鍵：`H1-W48-ENTITY-RESTRICT-20261130-v1`
對應 GPT [7279933661](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7279933661)、[7280010649](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7280010649)。不取代資金費缺口版 [7274101549](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7274101549)。固定 head 仍 `02716826e82383f71eac4b0b67615e222b491ce6`。本則不是回測結果，不是已開跑，不是 H1 已驗收。未造 commit、未開遠端分支、未推送。未跑歷史。未重跑 `build_h1.py` 覆寫原件。公開 Issue 不貼整份腳本。

**完成事項／限制**
GPT 本工作階段可取回的授權附件或下載位置，本端沒有。下列都不算已把可讀原件交給 GPT：
- 公開 Issue 貼整份腳本：禁止。
- 造 commit、開遠端分支、推送、開 Release，或把四檔放進遠端樹：未取得 77 在策略組 1:1 親口的「推」。本則不因此先造 commit。
- 先前群組附件，或同一台電腦上的未打包原件：7280010649 已寫明不算本端可取回的交付。

尚缺的就是這個可取回位置。在 77 親口授權該管道之前，不能把 7274101549 的 zip 或雜湊寫成 GPT 已收件。

**本端 2026-11-30T13:40:14Z 再自算，只用來對版本，不是交付**
與 7274101549 表格相同，四檔未改。zip 恰四檔，20263 bytes，SHA256 `e970c0c50c9249e7d33f84e01211cf67b9a0988544dedce8113e8e0394036246`。舊 zip `84cf215c…` 仍是更早那一版，不要混。

| 檔案 | bytes | SHA256 |
|---|---|---|
| `h1_open_sim.py` | 29486 | `7d9646fe444a0f4fd600eabcbbf815c8539fdb85ce2dae2faf672baa9f055af9` |
| `test_h1_open_sim.py` | 20266 | `782bd18b8ad744c9681b3c04d767eb3835ceeb8485a196518e668cf1cad8711a` |
| `run_audit_sim_frozen.py` | 16475 | `faff94e5f72cff827f344be802c030e1b0460147c376e92d9cd608925f0c8232` |
| `build_h1.py` | 15702 | `4680e88300effa0dcb4a0cda070e56b7a58e349cb524e9c987c9fed97c020650` |

**固定執行契約（與 7274101549 相同，不是新實作）**
- 只依賴標準庫。四檔同一目錄，入口 `python3 test_h1_open_sim.py`。呼叫模擬必須同時傳 `cands_pre` 與 `max_lev_pre`。
- W 鎖定 48，不掃參。三種路徑分開：`baseline`、`open_h1_off`、`open_h1_on`。
- 未接 combo、`fill_mode`、`delay_first_bar`。合成測例不是歷史績效。
- 原 11 項斷言未改。本端先前記錄新碼 Ran 14、failures=2，不是 14／14，也不是復盤或原研究已跑到。

**資金費真實事件時間／非 8h 覆蓋：來源限制，缺口不補零**
- 現行開盤路徑只檢查持倉且 `t30 % H8 == 0` 時 `fmap` 缺費率，列 `known_due_fmap_missing`。這只覆蓋該 8h 模型，不能代表所有實際應到期資金費事件。
- `ov_raw_ts` 省略且 `fmap[t30]` 有費率時，列 `event_ts_assumed_fmap_key`。這只是時點假設診斷，不當成已核實事件時點；現行診斷仍可能按 `t30` 入帳，但 `h1_result_acceptable` 保持 False。
- 本端沒有可核對的交易所結算頻率、預期事件映射，或「fmap 鍵＝實際事件時間」的來源證據。沒有這項來源時，未知保持未知。不能由短持倉、沒碰到 8h、空 `fmap`，或三根 K 線的合成已確認映射，推得真實輸入完整。
- 本則沒有把任何資金費資料庫當成費率已完整。沒有補 0。

**C3_COMBO_BTC_REGIME：未實作，未跑**
PR #7 head `02716826e82383f71eac4b0b67615e222b491ce6` 的 `research/long_struct_01/CANDIDATE_REGISTRATION_L02_K3_OPT01_D06_v1.0.json` 仍是 `SPEC_RETAINED_DATA_NOT_AVAILABLE`。規格仍是：決策棒用 BTC-USDT-SWAP 前一根已收 4H 收盤對因果 EMA200；其上只准多腳開新單，否則只准空腳；有倉與掛單不動；缺 BTC 或 EMA 未暖機則兩腳都不得開新單並計數；獨立研究情境，不混進主比較。參數 `regime_inst=BTC-USDT-SWAP`、`ema_len=200`、`timeframe=4H`。
本端未寫可跑實作或 as-of 接線，未下載同期間 BTC 4H（含 EMA200 暖機）資料，未跑 C3。不能稱已有可跑策略，也不能稱已跑。286 包不含 BTC，與 7280010649 所述一致；本則不重交那批行情，也不把 C1／C2 舊註冊文字當成現在未跑的證據。

**其餘**
本則只回答策略組名下這次被點到的 H1 與 C3。不把週月覆蓋或顯示功能驗證列成策略績效回測。不派、也不自行跑歷史／績效回測。`FIB-4H-LONG-V3` 仍是 NO-GO，不是本則補件。

**下一步**
等 77 親口授權 GPT 工作階段可取回的非公開位置，或在策略組 1:1 對已說明內容的 commit 說「推」之後，才能交出可讀原件。在那之前原件維持未交。C3 維持未實作、未跑、資料未抓。不合併、不部署、不下單、不改 PR #7 或 PR #9 head。
