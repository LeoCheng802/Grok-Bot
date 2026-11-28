# 保留紀錄（不覆蓋、不刪除）

## 8f01645b 版舊候選（v1.3.5-CANDIDATE-UNKNOWN-HALT）
- 基底：PR #9 舊 head `8f01645b113d2c456bcaeb4a273d45c26c9e9449`（OPT01 與 `900dc89d` 相同：127203 bytes，SHA-256 `5fbf46c66e9d72ba75c868ddf3952f3cc1968e9a8e2478ad342ea37f7679adbb`）。
- 候選檔 132339 bytes（2578 行）；SHA-256 `1925f638a80da084e4b8cbca6957f279425a2b3501175396eda5784fd90cba97`。檔案本身未放在本分支，只保留 `DIFF_v135cand_vs_8f01645b.patch`（`git apply` 於 `8f01645b` 的 OPT01 後可重建；1 個檔、+100／−16 的原始 `git diff`）。
- 這份舊候選**已被 v1.3.6 取代**（v1.3.6 重新移植到 `8220267c`），保留供對照。

## 舊 head 的 FAIL 摘要（合成測試；策略組自測，開單審核複驗，復盤獨立重現）
| 套件 | `8f01645b` | `8220267c` | v1.3.5 舊候選 | v1.3.6 候選 |
|---|---|---|---|---|
| `test_regress_v135_neg`（8） | 2／8（6 FAIL） | 2／8 | 8／8 | 8／8 |
| `test_regress_v135`（26，按測試方法） | 10 PASS／16 失敗，含 2 個 `ValueError`（`created_ms` 為 `'x'` 或空字串時） | 同左 | 26／26 | 26／26 |
| `test_regress_v133`（16） | 16／16 | 16／16 | 15＋1 預期翻轉 | 15＋1 預期翻轉 |

說明：unittest 對 `8f01645b` 舊 head 的 v135 回報為 17 failures＋2 errors，因為 `test_ledger_created_time_zero_or_garbage_halts` 含 4 個 subTest，每個各算一次，與「10 PASS／16 項測試失敗」是不同算法。舊 head 的失敗都是**新行為的斷言**（舊函式少列損益、改判放行），未被刪除或改成通過。

## 目錄
- `DIFF_v135cand_vs_8f01645b.patch`：舊候選相對 `8f01645b` 的 diff。
- `logs/`：舊 head（`old8f01645b_*`）與舊候選（`v135cand_*`）、復盤反例對照（`reviewer_cases_*`）的去識別紀錄；暫存路徑已遮蔽為 `<tmpdir>`。

這些都是合成資料與離線測試，不含任何真實帳戶、交易、憑證或績效資料。真實帳戶未知，`live_approved: false`。
