# 作廢紀錄（不算證據）

這個目錄只保存當時留下、但**不得引用為證據**的檔案。它們不支持任何通過、失敗、缺陷或修復結論，也不能用來改寫已公布的 SHA 表。正式結論以上層 `logs/` 的 11 份 log 與 `scripts/d_review_v4.py`（以及對照用的 `scripts/d_review_v3.py`）為準。

1. `dev_not_evidence_C6_v4.log`
   - 檔名已標明「不是證據」。
   - UTC 04:29:59–04:30:30（2026-11-29），早於正式 v4 執行（04:32:46 起）。
   - 當時只對 C6 `c1b530bd` 用 `-k V4` 跑 V4 子集（收集 40 項、31 FAIL、2 ERROR、1 skip），不是完整的 114 項套件，也不能取代正式的 `logs/run_G_C6_reviewer_D4.log`。
   - 原始 SHA-256：`b8bf8624c3328ed9ba215884e87c16abb08bbed6f66370547f0c3ae2020dda74`
   - 遮過副本 SHA-256：`4ab42e44d16266d49813e8d23d182a6fa4b811e53d19e895ba8404872199a365`

2. `dev_not_evidence_C7_v4.log`
   - 檔名已標明「不是證據」。
   - UTC 04:29:40–04:29:59（2026-11-29），同樣早於正式 v4 執行。
   - 當時只對 C7 `131845af` 用 `-k V4` 跑 V4 子集（收集 40 項、1 FAIL、1 skip），不是完整套件，也不能取代正式的 `logs/run_G_C7_reviewer_D4.log`。那 1 個 FAIL 是開發過程中的結果，不能當成正式結論。
   - 原始 SHA-256：`a98d31ab2eba060f2db26a520434e3771241a0493b670f43cb1ab8f1d0de75ee`
   - 遮過副本 SHA-256：`e83b993d0ef84efdbfc8d6817c9d2e022e539e8018a5037bede35df9671e79ee`

3. `dev_not_evidence_C7_v4b.log`
   - 檔名已標明「不是證據」。
   - UTC 04:32:28–04:32:33（2026-11-29），仍早於正式 v4 執行（04:32:46 起）。
   - 當時只跑 `-k F1c -k OBS_long02` 共 4 項（OK，2 skip），不是完整套件，不能取代正式 log。
   - 原始 SHA-256：`65019e8e1afe19cea01abf045eeb9e222ea08e825cdf538bca5a407697ec7e6b`
   - 遮過副本 SHA-256：`4643ac39263d5892faa64a82f320769c98d9aebdcfff47cf28ac6145c1cf88bb`

請只使用上層 `logs/`、`scripts/` 與 `analysis/` 的檔案。
