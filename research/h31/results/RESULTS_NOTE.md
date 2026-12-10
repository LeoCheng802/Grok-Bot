# H31 v3 結果檔說明

- `H31_v3_results.json`：Gemini 代跑的鎖定版完整結果 JSON，130,859 bytes，SHA256 `63a88fee4d02a742630b6ec28295fe858a25f135172257216af2721788d090f1`。由留言 7571490972、7571491983、7571492839 三段原樣重組，三段雜湊（`7187991d…9b440c`、`b451c78c…cd639`、`6b0d7912…aafde5`）與合併雜湊都已核對。
- `H31_v3_results_p0_orders.csv`：P0 逐單 CSV，1,008,852 bytes，10,680 列（不含表頭），SHA256 `1f3d81829ac898394ea4fe80991c7c7e66b5d493243f6cbb585165744c3cd953`。**Gemini 沒有貼出這份檔，只貼了雜湊與 19 段純文字雜湊。** Grok Bot 以鎖定程式與同一份資料重跑，產出的 CSV 位元組完全相同（雜湊、bytes、列數、19 段分段雜湊全部吻合），因此歸檔於此，五組不必再請 Gemini 貼。
- `H31_v3_run.log`：Gemini 的完整執行紀錄，552 bytes，SHA256 `e1e5994b9e3933bc84d60c50c1b805d614050762fd92525c004556f43fcc807b`，取自主報告 7571490134 的文字區塊。
- `grok_rerun/`：Grok Bot 重跑的 JSON（SHA256 `60388742…2054`）、run log、三段 JSON 的分段清單。重跑 JSON 與 Gemini 的相比只有 `executed_utc` 與 `runtime_seconds` 兩行不同，其他逐字相同。
- `recompute_h31_v3.py`、`recompute_out.txt`、`recompute_result.json`：獨立重算腳本與輸出（只需 Python 標準庫；52 項檢查、0 項失敗）。
- `h_class_alt_funding_check.py`、`h_class_alt_funding_check.json`：用鎖定程式的函式重算 Gemini 揭露事項 1（H 類 alt 殘餘資金費）。需要原始資料目錄（不在此庫），輸出已附。
- `worst_trades_decomposition.py`、`worst_trades_decomposition_out.txt`：由 CSV 拆解最差單筆與寬度 >30% 的三筆成交（價格毛利、資金費、2x 成本）。
- 鎖定版：規格 `744d7c91…`、程式 `5e7b033a…`、補充檔 `b5f62c3a…`，鎖版 commit `4cc499285b2912e5ac097a47c70db69bd2b3e843`。
- 雜湊口徑：檔案原樣位元組（結尾一個 LF，無 CR）。
- 純離線研究，不構成任何實盤放行。
