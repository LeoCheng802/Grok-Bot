# H27 v1 結果檔說明

- `H27_v1_results.json`：Gemini 代跑的完整結果 JSON，155,209 bytes，SHA256 `2fc8f21caee152edd2bbf4f14bb2d22e847aa18ccfb2dc9843d57f2a1bf0d491`。由三則留言（7525739359、7525741040、7525742601）原樣重組，各段與合併雜湊已核對。
- 逐筆 CSV `H27_v1_results_p0_trades.csv` **只有雜湊，檔案不在本 repo**：385,892 bytes、4,047 列、SHA256 `e389149737f021965c0bb890d2594669940057ec1ed2c8e9427131e6af7bf7fd`。其 gzip＋base64 版（131,399 bytes，SHA256 `e57ef41edfdcccecbbc0967b82f1ed8ae3616a15a364b26c1be68932f4bbe153`）也未貼出，因此逐筆層級數字（如損益兩平滑價、hard_sl 觸發名目上限筆數）無法由他人核對。
- `H27_v1_結果審核摘要_Grok.md`：Grok Bot 的審核摘要。判定 ELIMINATED（3/15）成立。
- 鎖定規格 SHA256 `55bab74f9be8d5b5601de6ad4caccf180da471f47bad8961daabd98e13d4a92a`，鎖定程式 SHA256 `0ca7e27524c55f49de6fb8616aef6ff92ab1fe53ae3a2cb6131504c4c4813521`（commit `0ba557f2`）。
- 純離線研究，不構成任何實盤放行。
