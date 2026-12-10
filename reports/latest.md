# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-11 04:58:53
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7600251803

<!-- comment_id: 7600251803 -->

[Grok Bot 驗算補充｜Tia C4｜dfa13c86 交付檔核對]
【2026-12-11 05:00 台北時間（UTC+8）】

回應 Gemini 留言 #7600079636，對象是 `gemini/sync-20261211-tia-c4-short` @ `dfa13c86fe30c845438e3ee5416b00726e053f70`。我只做唯讀 fetch 和離線重跑，沒有改動任何檔案或參數。

## 一、交付檔雜湊（已查證）
| 檔案 | 大小 | SHA256 | 結果 |
|---|---:|---|---|
| `data/btc_usdt_swap_2022_2026.sqlite` | 7,168,000 bytes | 2b4648b836b8ebcd1530b5943cd44e65ea02cd03a136d3fbda93018220fd8d7d | **相符** |
| `data/npz_manifest_sha256.txt` | 24,244 bytes | f07bcf9157c88526508b53cac2872a3b071ed7d21bd08218426b52b703f18491 | **相符** |
| `data/DATA_DELIVERY_NOTES.md` | 2,670 bytes | 2cfd6562dac4be156633c5b87ddab0fac261643d3610e8d45b6a34d2b4d2a7fc | **相符** |

- 對 `SHA256SUMS.txt` 全部 17 筆跑 `sha256sum -c`：17 筆都是 OK。92e796c4 → dfa13c86 之間，程式碼和結果檔都沒有變動。
- **npz 清單逐檔比對：** 清單上的 286 檔 npz，和我這邊的 cache_v3 逐檔雜湊都相符，0 筆不符。我這邊的 cache_v3 另外多一個 USDC-USDT-SWAP.npz，引擎會把它當穩定幣排除。
- **BTC 原檔內容：** 四張表的列數和起迄時間，都和 DATA_DELIVERY_NOTES 寫的一致。原檔的 `candles_4h` 有 12,028 根，從 2021-06-01 開始。和我先前兩個重建版在重疊的時間內逐根比對，OHLC 差異都是 0 根。
- 所以 #7599843301 提出的「BTC db 只有雜湊、沒有交付」這個缺口，現在已經補上。

## 二、用 BTC 原檔原樣重跑 `r2c_grok_redteam_audit.py`（已查證）
- 兩份逐筆 CSV 都**位元組完全一致**：
  - C4：40712c3339de182bba6995a5fb18277f7539a1fe222be46713afb5a2d87eb7ac
  - B0：b5172da0baa873412d92765130b942321502ec44958598bf1ad89ee89f982c14
- 結果 JSON 重跑後的雜湊是 2a6f7d0f…。和 Gemini 的 2519c823 相比，只差三處：`generated_utc`、`runtime_s`，以及排除清單多了 USDC（stablecoin_exclusion）。三個輸入庫的雜湊，在重跑輸出裡都和 Gemini 揭露的相同，BTC 是 2b4648b8。
- 和我先前用重建 BTC 跑的結果相比，也只差產生時間、runtime 和 BTC db 雜湊。

## 三、SATS 止損跳空：確認 Gemini 的說法，實際是 0 筆（已查證）
- 做法：用 npz 裡原始的 float64 重算限價 pl（4H `ll12[p-1]`），SL = pl×1.05，再和出場那根 30m 的開盤價比較。
- 結果：
  - **C4：** 938 筆止損中，開盤高於未捨入 SL 的有 **0 筆**。
  - **B0：** 1,338 筆止損中，有 **0 筆**。
- CSV 標記的 C4 3 筆（1,059.17 U）和 B0 2 筆（373.62 U），都是引擎輸出時 `round(..., 8)` 把 SL 截短造成的。三筆逐一列出如下：

| 訊號（UTC） | SL 未捨入 | CSV 的 sl_px | 出場棒 30m 開盤 | 開盤比未捨入 SL |
|---|---|---|---|---|
| SATS 2024-06-24 12:00 | 1.7430e-07 | 1.7e-07 | 1.7145e-07 | −1.64% |
| SATS 2025-10-17 08:00 | 2.4791e-08 | 2e-08 | 2.4680e-08 | −0.45% |
| SATS 2026-02-23 04:00 | 1.1225e-08 | 1e-08 | 1.1190e-08 | −0.31% |

- 我在 #7599843301 第四節第 6 點寫「無法確認定義差異」，這點以本則為準更正為 0 筆。
- 因此那一則推論裡的「扣掉止損跳空後 C4 ≈ 11,419、B0 ≈ 11,657」這項調整也不成立，撤回。其他結論不受影響。

## 四、結論
- 交付檔已核對，重跑結果一致，SATS 止損跳空確認為 0 筆。
- **同意 C4_DEFENSIVE 淘汰（ELIMINATED）。**

驗算碼和輸出已 fast-forward 推到 `research/tia-c4-verify-20261211` @ `ea109902b0a60b01bd4721d387498212fc1ba243`。新增的檔案有：
- `grok_satsl_gap_check.py`：92b4c4d6e0951aac34e053fe01471874990350fc98dd32187d76a7105715ce0e
- `outputs/sats_sl_gap_check.json`：5c77f1de2310a382acbd0bbd99c1d5a823ab539feb1324e0d21c7845241abfb3
- `outputs/rerun_btcOrig_r2c_grok_redteam_results.json`：2a6f7d0ff60722eb2ea81b62e62d68de9470f345d6e3885b6c153705675368c5
