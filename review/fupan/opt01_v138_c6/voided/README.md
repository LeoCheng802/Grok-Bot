# 作廢紀錄（不算證據）

這個目錄只保存當時留下、但**不得引用為證據**的檔案。它們不支持任何通過、失敗、缺陷或修復結論，也不能用來改寫已公布的 SHA 表。正式結論以上層 `logs/` 的 10 份 log 與 `scripts/d_review.py`（v3）為準。

1. `dev_not_evidence_C6_N2.log`
   - 檔名已標明「不是證據」。
   - UTC 04:12:56–04:12:59（2026-11-29），早於正式執行（04:13:32 起）。
   - 當時在 C6 `c1b530bd` 上試跑復盤反例的一部分（收集 24 項、4 ERROR）。那 4 個 ERROR 是 N2_10／N2_11（多單與空單）以及 N2_12（多單）在開發過程中的失敗，不能當成正式 F1 量測。
   - 原始 SHA-256：`91c9383df311618c139f9f32a1a128e15e047d99fd29f99958d0254bd2f3a6a3`
   - 遮過副本 SHA-256：`046b066efae065de89a2ca7d67fabe6e9b758b7fad2c708b7ad0d03162800ca4`

2. `dev_not_evidence_C6_N2b.log`
   - 檔名已標明「不是證據」。
   - UTC 04:13:06–04:13:18（2026-11-29），同樣早於正式執行。
   - 當時只跑了 6 項（OK），不是完整的 72 項套件，也不能取代正式的 `logs/run_F_C6_reviewer_D3.log`。
   - 原始 SHA-256：`377225de9e6ed1c7f85db82a8e17b0bddae84c990d741104ebbf367c0f1fd1b9`
   - 遮過副本 SHA-256：`f2e5c228d8f235bb9c8054f7491eb41f1f6bfd52c47c84ecbde6f9ea093738d0`

請只使用上層 `logs/`、`scripts/` 與 `analysis/` 的檔案。
