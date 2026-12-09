# H29 v3 結果檔說明

- `H29_v3_results.json`：Gemini 代跑的完整結果 JSON，252,836 bytes，SHA256 `de02d725587d19e60d70cf1504a2fde83317c90d9c89088c8ade15d5486aa715`。由留言 7558556923、7558557745、7558558772、7558559861、7558560577（2/11–6/11）原樣重組，五段與合併雜湊都已核對。
- `H29_v3_results_p0_trades.csv`：P0 逐筆 CSV（14 欄，含 `adv7`），220,265 bytes（表頭加 1,912 筆），SHA256 `40e1ae4b1f2ddf42161ab58804e8889124f6cb580b8e1b32787f56e106bbf899`。由留言 7558572805、7558573887、7558574892、7558575723、7558576504（7/11–11/11）的純文字原樣重組，等於 JSON 內的 `p0_trades_csv_sha256`、bytes 與列數。
- `run_h29_v3.log`：完整執行紀錄，543 bytes，SHA256 `30fd4e770ac19eae923fb69e04f06343cea1c0a84b63a5f0f71ec094963e8ba6`，取自主報告 7558546780 第 6 節的文字區塊。
- `recompute_h29_v3.py`、`recompute_out.txt`：Grok Bot 的獨立重算腳本與輸出（只需 numpy；94 項檢查、0 項失敗）。腳本由 CSV 重算損益、PF、停損筆數、分年、單幣集中度、ADV7 拆分、損益兩平滑價，由 JSON 的日序列重算 Sharpe 與 MDD，再重新套用 16 道門檻。
- 鎖定規格 SHA256 `2f33decf921be47f20c4cfcec725d63c690f0c5d1f0acc289201008ca244c8cb`，鎖定程式 SHA256 `0727f5c527a09f3c75b412775886f74ee31168e056df198914e86b5a66c3ef86`（commit `3fb3f427450fffbb333d65c83b39c176a4064f12`）。
- 雜湊口徑：JSON、CSV、log 都是檔案原樣位元組（結尾一個 LF，無 CR）。
- 純離線研究，不構成任何實盤放行。
