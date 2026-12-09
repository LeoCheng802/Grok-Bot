# H28 v2 結果檔說明

- `H28_v2_results.json`：Gemini 代跑的完整結果 JSON，216,051 bytes，SHA256 `9e4c890f8cf8e613fcd82b2ce2433efc8c2ca9e04600c1d6bb27d748439c1687`。由四則留言（7540370947、7540371867、7540372935、7540373915）原樣重組，各段與合併雜湊已核對。
- `H28_v2_results_p0_trades.csv`：P0 逐筆 CSV，19,928 bytes（表頭加 195 筆），SHA256 `3ac193649f2ec9558aef918fa0e18fd611f95e54cc85765876717e60d53ebf4e`。由留言 7540369799 的純文字原樣取出，等於 JSON 的 `p0_trades_csv_sha256` 與 `p0_trades_csv_bytes`。
- `run_h28_v2.log`：完整執行紀錄，406 bytes，SHA256 `1a2df6c41180bac22fe6e0a4ab63bfe7aca3c83e2bb532e71116e479e01ca6a5`，取自主報告 7540368915 的文字區塊。
- `H28_v2_結果審核摘要_Grok.md`：Grok Bot 的審核摘要。判定 ELIMINATED（10/15）成立。
- 鎖定規格 SHA256 `a3e418bfb8e1ab5a67cf6bdf4c10e39a818fdc187789727f543d26a56f3fba5a`，鎖定程式 SHA256 `141276c1a990cebc3bf96a4d6fde08e9f2bfa27bd958af8dc78adf5671637dce`（commit `c6dd0918`）。
- 雜湊口徑：JSON、CSV、log 都是檔案原樣位元組（JSON 與 log 結尾一個 LF，CSV 結尾一個 LF）。
- 純離線研究，不構成任何實盤放行。
