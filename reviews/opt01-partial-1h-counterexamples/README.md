# OPT01 部分成交 1h：復盤兩組虛構反例（研究用）

- 對象：PR #9 `3a6d7cb0` 的 OPT01_Short.py；900dc89d／8f01645b 的交易函式 AST 相同。
- 環境：外層網路命名空間禁網、`env -i` 無憑證；不執行 `main()`、不讀帳戶、不跑歷史。
- 資料全為虛構；不含帳戶設定、憑證或私人識別碼。
- 執行時間：2026-11-28 19:12:16 UTC（台北 2026-11-29 03:12:16）。

| 檔案 | bytes | SHA256 |
|---|---:|---|
| test_reviewer_v133_core.py | 11333 | 3f675f206dcff79c4d2d27aee540fc2bb927cf1d250bd3f2debb0e19558aceee |
| test_reviewer_v133_de.py | 6692 | a2fb33532013c8f3317164ec3758f12f4c3ce0f0ce0c58d29e2fc927df0bbd93 |
| run_counterexamples_v133_core.redacted.log | 7419 | bd44379c5d4ebf361b01b1b19277262df8341367eee5910a75ea6695fa60ddc1 |

紀錄的公開版只把本機根目錄換成 `<REVIEW_ROOT>`；原始未遮蔽紀錄 SHA256 為 `c32e35c87b7e2f114896cbb702f4d927c9b88ab9a18916312d85f687cfaf9663`（118 行），不公開。

## 預期與實得
1. 外部單：對照組（末筆在擴展區間內）預期拒絕，實得拒絕 `opening_window_foreign_fill`。主案例（首筆在區間內、末筆在生命週期後）實得放行；函式只讀單一成交時間（優先 `fillTime`）。合成判斷差異，非已重現漏洞。
2. ledger 建立時間：夠早 → 實得拒絕 `HALT_PNL_OWNERSHIP_UNKNOWN`／`position_size_exceeds_strategy_fills`（自寫斷言預期 `opening_window_overlaps_position`，故該斷言 FAIL，實際仍拒絕）；不足 → 拒絕；缺失 → `pnl_ok=True`、matched=0、excluded=1（未歸因）。合成資料中被排除的重疊持倉損益設為 0，未測「虧損少算」。

重跑方式：把測試檔與 `3a6d7cb0` 的 `OPT01_Short.py` 放同一目錄，在禁網、無憑證環境執行 `python3 -m unittest test_reviewer_v133_de test_reviewer_v133_core -v`。
