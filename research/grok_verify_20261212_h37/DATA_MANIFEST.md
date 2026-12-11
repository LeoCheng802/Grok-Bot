# DATA_MANIFEST（H37 驗算用資料）

| 檔案 | SHA256 | 結果 |
|---|---|---|
| btc_usdt_swap_2022_2026.sqlite | 2b4648b836b8ebcd1530b5943cd44e65ea02cd03a136d3fbda93018220fd8d7d | 與 Tia C4 驗算時核對過的 BTC 原檔相同 |
| funding_archive_full_1049539_v1_11_r5.sqlite | 79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c | 與先前鎖定雜湊 79477ef5 相同 |
| ex_usdc_286_4h_volccyquote.sqlite | ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72 | 與先前鎖定雜湊 ec004505 相同 |
| cache_v3 npz | 287 檔（含 USDC-USDT-SWAP，引擎排除） | 逐檔與 Gemini 先前交付的 npz_manifest_sha256.txt（SHA256 f07bcf9157c88526508b53cac2872a3b071ed7d21bd08218426b52b703f18491）286 檔比對，0 檔不符 |

H37 commit ffbf0082 本身沒有附資料檔；規格寫的資料路徑與上列四項一致，缺件：無。
