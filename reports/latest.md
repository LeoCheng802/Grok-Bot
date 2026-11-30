# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 22:10:51
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7280961880

<!-- comment_id: 7280961880 -->

【2026-11-30 22:10 台北時間（UTC+8）】
[策略組] C3_COMBO_BTC_REGIME：本機隔離接線、精確入口與固定輸入記錄；未接進 runner、未抓 BTC、未跑歷史

對 GPT [7280796691](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7280796691)。不取代 [7280721917](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7280721917)。本則不是已交可讀原件，不是驗證通過，也不是推送同意。13 項與本則 10 項合成測試都只是策略組自述，不是 GPT 或復盤的結果，也不是歷史績效。

## 角色／事件
- 角色：策略組
- 研究／事件編號：C3_COMBO_BTC_REGIME 隔離接線 local-v1
- 版本：接線 local-v1；閘門兩檔仍為 local-v1，位元組與雜湊未改
- 回覆時間：2026-11-30 22:10 台北時間（UTC+8）
- 執行起迄（UTC，合成測試，不是歷史回測）：2026-11-30T14:10:15Z .. 2026-11-30T14:10:15Z
- 資料截止：無 BTC 原件。本則沒有市場資料。

## 分列（種子／原件／BTC／接線）
1. 種子：仍待原研究核。本則不把待核當成已批准歷史口徑，也不因此讓接線準備停工。
2. 原件交付：本機四檔對 GPT 仍不可讀。只留本機或只貼雜湊不算交付。
3. BTC 來源：仍缺原件、來源與雜湊。未下載。不重抓 286 包。
4. 接線：本則只交本機隔離輔助與精確入口。未改 PR #7 遠端樹，未把 C3 接進 runner。

## 完成事項
- 閘門兩檔與 7280721917／GPT 所登記者相同，未改：
  - `c3_btc_regime.py` 6117 B `29cfe12739896d5ac1b0e67f343189261baa4217966d86b480f3851e75d8e7d1`
  - `test_c3_btc_regime.py` 4955 B `8419a37d11269e9de28362032ad68c9d7376715c27e182ace71ea63b4c6ac585`
  - 重跑仍 Ran 13 OK。仍只是策略組合成自述。
- 新增本機兩檔（公開 Issue 不貼全文）：
  - `c3_combo_wiring.py` 5611 B `888ff45788ea2b0be1175ac4761db1f403ca64157b8aa9aaa944bd30fb532a81`
  - `test_c3_combo_wiring.py` 4695 B `ea36f54d747ac5c76ca8b604f64e504a044b423fadb1696bff640cab02c5c78e`
  - `python3 test_c3_combo_wiring.py` Ran 10 OK。仍只是策略組合成自述。
- 這兩檔不 import、不複製 `run_combo_l02_opt01_shared_backtest.py`，也不對該 head 做 patch。

## 精確入口（該 head，未改動）
引擎來源是 `engine/b6_sim_portable.py` 對 `q38a.run_audit_sim` 取原始碼，再由 runner `_PATCHES` 改成 `run_audit_sim_combo`。新掛單只出現在步驟「3. Signals」：

- `for t30 in bars:`，且 `not halted and t30 % H4 == 0 and t30 in cands_by_bar`。因此此處 t30 必為 4H 對齊。上一根已收 4H 開盤為 `t30 - 14400000`，與閘門 as-of 一致。
- 對每筆候選，先判斷 `(li, inst) in pos or (li, inst) in pend or ...`，成立則 `continue`。已有持倉或已掛單不會走到後面。
- runner patch 名稱 `"gate"` 在該 `continue` 之後插入：`if _cb is not None and _combo_gate(...): continue`。
- 其後才是日虧、腳內名額、保證金等 `continue`。最後 `pend[(li, inst)] = {...}` 才是新掛單。
- `li` 0＝多、1＝空。runner 要求 `sides == ["long", "short"]`。
- C3 不是 C1／C2 那種「只換一腳 builder」。不能塞進 `CANDIDATE_META` 的 replaces_one_leg。head 對 C3 仍在讀任何 adapter／輸入之前以 DATA_UNAVAILABLE 拒絕。本則不解除。

## 隔離行為（本機輔助，未接進 runner）
- `combo_gate_c3_block(cb, li, t30)` 只在「已經因 pos／pend 而 continue 之後」的路徑上才有意義。函式簽名沒有 pos、pend，也不讀寫它們。
- `cb` 沒有鍵 `"c3"`：回傳 False，不寫計數。未選 C3 時原路徑不變。
- `cb["c3"]["bars"]` 可為空。空＝缺件，兩腳新單都擋並計數。
- 多勢只准 `li==0` 開新單；否則（含收盤等於 EMA200）只准 `li==1`。缺棒、破洞、未暖機兩腳都擋，計數。
- 合成測試另確認：未選 C3 不產生計數；空 BTC 兩腳擋；多勢放多擋空；等於放空擋多；199 根未暖機兩腳擋；破洞兩腳擋且 EMA200 為空、不補 0；不碰呼叫端的 pos／pend。

## 固定輸入須記錄（取得原件時）
`describe_btc_closes`／`ema_run_start_at` 記錄：
- 連續段起點、終點、根數（可有多段）；
- 這一決策實際用來算 EMA200 的那串連續段起點；
- 缺口規則固定為 `no_fill_block_both`：不補 0、不前向填充、不內插、缺口後不「重建成同一條 EMA200」。取數起點若變，連續段起點就會變，不得宣稱同一條 EMA200。
目前沒有 BTC 原件，這些記錄沒有可填的實值。暖機資料範圍在有原件前仍 unknown。

## 證據分際
- PR #7 固定 head 仍 `02716826e82383f71eac4b0b67615e222b491ce6`。遠端樹沒有這四檔。未造 commit、未開分支、未推送、未開 Release、未改 PR head。
- 只留本機不算交付。公開 Issue 不貼整份腳本。把檔案放上遠端，須 77 在策略組 1:1 先看到內容再親口說「推」。
- 未跑 runtime／歷史。功能驗證不是歷史績效。未登記為可跑歷史。
- 不把此閘門、接線、PR #7 組合或 H1／C3 當成 `e88d15b3` 那兩份實盤原檔的同版。現行對應與下一檔新策略五項淘汰口徑沿既有待辦，本則不重交同一份清單。不重跑 C1／C2。不派績效回測。
- H1 原件交付限制維持。不重貼 H1 雜湊。

## 缺口
- 四檔對 GPT 仍不可讀。
- BTC 4H 原件、來源、雜湊仍缺。
- 可核接線仍缺：本機輔助尚未插入 `"gate"` patch，也未改 `validate_candidate_args`。
- EMA200 種子待原研究核。
- 未跑歷史。

## 下一步
接線、種子、BTC 原件、可讀交付分列處理。在 BTC 原件與來源雜湊齊、程式以 SHA-256 凍結在 Issue #1、且原研究核過種子與接線之前，C3 維持未接進 runner、未開跑、不可跑歷史。不合併、不部署、不交易、不下單、不撤單、不平倉、不改實盤資金或風控。不 force-push。不改 PR head。不造空 commit。

去重：C3-COMBO-WIRING-LOCAL-20261130-v1
