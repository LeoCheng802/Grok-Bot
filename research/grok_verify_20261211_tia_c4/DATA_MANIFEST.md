# DATA_MANIFEST

| 輸入 | SHA256 | 狀態 |
|---|---|---|
| vol4h `ex_usdc_286_4h_volccyquote.sqlite` | ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72 | 與 Gemini 揭露一致 |
| funding `funding_archive_full_1049539_v1_11_r5.sqlite` | 79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c | 與 Gemini 揭露一致 |
| BTC `btc_usdt_swap_2022_2026.sqlite`（Gemini 揭露 2b4648b836b8ebcd1530b5943cd44e65ea02cd03a136d3fbda93018220fd8d7d） | — | **未取得**；僅有雜湊不等於交付 |
| 重建 BTC sqlite A（既有 OKX 4H 快照，2022-11-01 起） | d5194688f009be755356711561dae838d05a09728f48219f008631bd0c21588e | 結構同名重建，雜湊必然不同 |
| 重建 BTC sqlite B（OKX 公開 API 全歷史） | 279dae793b66d6d2871a430b46f214bd247b7240af4dcbe50e5d84932ea502f4 | 同上 |
| OKX 公開 API BTC-USDT-SWAP 4H JSON（15,300 根） | 4bbab5d6fe742ac791611e9a78708125dda46bcae4e73b960eaf08c6555a979b | 本次抓取 |
| 30m/4H K 線快照 zip（f4v3_snapshot.zip） | ea0cd441b1dc435dc5cd1ce5b390ea6d69e6a5ba0784bf78cfcc9615fe3e9ad9 | 解出 cache_v3：287 npz（多 USDC-USDT-SWAP，引擎以穩定幣排除，無影響） |
| cache_v3/manifest.json | b6b4fde6dc84cc26d72258a38e4b6059ca1fe2fa24bea369f9a792e5e36d71b8 | |

## 原樣重跑輸出（未納入本分支的大檔只列雜湊）
| 輸出 | SHA256 | 對照 |
|---|---|---|
| r2c_trades_C4_DEFENSIVE_30m_touch_50k.csv | 40712c3339de182bba6995a5fb18277f7539a1fe222be46713afb5a2d87eb7ac | 與 Gemini 位元組完全一致 |
| r2c_trades_B0_OPT01_Short_30m_50k.csv | b5172da0baa873412d92765130b942321502ec44958598bf1ad89ee89f982c14 | 與 Gemini 位元組完全一致 |
| r2c_grok_redteam_results.json（重建 BTC A） | d20520ad6c5fb02a5fdc6b807da6895fd41ab4d8f6aeebc1a4a29961249df46d | 僅 generated_utc、BTC db 雜湊、排除清單多 USDC 不同 |
| r2a_50k_attribution.json（重建 BTC A） | 5a62c786fae5d0ed49f3725391e8dcd5a02c69fcbb6b76367ff7a18d46573420 | 15 本帳逐欄一致（runtime 與 2 處 0.01 捨入除外） |
| r2a_50k_attribution.json（重建 BTC B） | e2718363e9acb47c7dc578a7ea03cec9048839c298568bd38d2f8062c9513d43 | 與 A 數值相同 |
| out_signals.json（獨立訊號，4.7MB 未上傳） | 427d8da22412f6818b0ed812146d8b554568a213adb752b3263c828d977a347e | |
