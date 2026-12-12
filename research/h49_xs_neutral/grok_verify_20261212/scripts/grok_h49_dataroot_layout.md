# GROK_DATA_ROOT 目錄結構（Grok Bot 重跑用；不改任何程式位元組）
<DATA_ROOT>/ex_usdc_286/extracted/cache_v3/                       -> 已驗證 cache_v3（286 檔 manifest 相符 + USDC-USDT-SWAP + RVN-USDT-SWAP）
<DATA_ROOT>/ex_usdc_286_4h_volccyquote.sqlite                     -> SHA256 ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72
<DATA_ROOT>/funding_db/funding_archive_full_1049539_v1_11_r5.sqlite -> SHA256 79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c
<DATA_ROOT>/btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite        -> SHA256 2b4648b836b8ebcd1530b5943cd44e65ea02cd03a136d3fbda93018220fd8d7d
執行：在位元組相同的複本目錄內 GROK_DATA_ROOT=<DATA_ROOT> python3 h49_xs_neutral_v1.py ；python3 h49_f2_mom14d_audit.py
診斷：H49_DIR=<複本目錄> GROK_DATA_ROOT=<DATA_ROOT> OUT=<輸出json> python3 grok_h49_redteam_diag.py（事後診斷，不計入試驗帳）
