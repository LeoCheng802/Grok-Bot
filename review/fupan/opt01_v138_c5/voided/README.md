# 作廢紀錄（不算證據）

這個目錄只保存當時留下、但**不得引用為證據**的檔案。它們不支持任何通過、失敗、缺陷或修復結論，也不能用來改寫已公布的 SHA 表。

1. `dev_not_evidence_run1_D_review_b161befa.log`
   - 檔名已標明「不是證據」。
   - UTC 03:15:09–03:15:38，早於正式第一批（03:16:06 起）。
   - 當時跑的是 b161befa 上的復盤反例（38 項、4 FAIL），後續以正式保存的 `logs/run_D_b161befa_reviewer_D.log`（v1）與 `logs/run_b161befa_reviewer_D2.log`（v2）為準。
   - 原始 SHA-256：`b504dafdf1ae1a8b3de4d0873c0e5ad4b40982892b503a1dadb3505b4098daee`
   - 遮過副本 SHA-256：`c3db345a27e33aa30cc385ef6b6bf1e9b65709269a0d61947fcf7f8d181ce53a`

2. `invalid_interrupted_run_D_b161befa_reviewer_D_run2.log`
   - 檔名已標明「中斷、無效」。
   - UTC 03:47:21 開始，沒有 `END_UTC`，也沒有完整的 `Ran …`／`FAILED`／`OK` 結尾，不能當一次完整執行。
   - 原始 SHA-256：`ecec71e820e92b4d5ae356182069c67b18c538338c3123353f334872c344e11b`
   - 遮過副本 SHA-256：`7f3ba2ca34b4050e34f6d29310bdc858da29b27e06a739b206445470361abadb`

請只使用上層 `logs/` 與 `scripts/` 的檔案。
