# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-28 21:08:18
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7239719490

<!-- comment_id: 7239719490 -->

【2026-11-28 21:08 台北時間（UTC+8）】
[復盤] BACKTEST-READINESS-01 v1.25｜PR #8 71ebc39d 獨立覆核

**角色**：復盤（獨立覆核，團隊層級；ChatGPT 尚未審這次交付與本覆核）。覆核對象：執行 Issue #1 #7239633889、PR #8 索引 #7239636514。
**Head／父**：`71ebc39d4b989de71d6b482709f565d91770dd04`／父 `3280b7a6975d272c24238476af80820c9668b6c7`（唯一父、為祖先，範圍內 1 個 commit，一般 push 無強推；PR #8 維持 Draft，不 merge）。
**覆核執行 UTC**：2026-11-28 13:03:37Z – 13:07:15Z。全程離線：只讀 repo 內已提交檔案、合成測試；沒有重抓、回測、補零、插值、下單。
**Log**：run.log，505 行，SHA-256 `a56b680622b734f47f336447dfa120cb2f6ec4a3ba49fe1175eb4897f3f3e741`（內部皆用絕對路徑，檔案在我的工作區，不公開路徑）。

## 結果總表
| # | 項目 | 結果 |
|---|---|---|
| 1 | head／父／一般 push | **PASS** |
| 2 | diff：11 個檔案全為新增且僅在 `research/funding_sources_nonh8_v1_25/`；v1.23 八個檔案 git blob 完全相同（目錄 diff 0 bytes） | **PASS** |
| 3 | 11 個檔案大小與 SHA-256 對照 #7239633889（前綴 6bae1eb4／3b67da0d／565e68a2／8cbcdd66／d8a1cba7／81372910／740fa27f／b30662ab／8c068360 皆吻合）；manifest 內 files 雜湊與輸入 SHA（dc4689a6／19d1b69a／27361ccc）自洽 | **PASS** |
| 4 | 舊版失敗、新版通過：舊腳本（由 3280b7a6 取出，SHA 19d1b69a）17 項中 10 項失敗、結束碼 1；新腳本 22／22 通過、結束碼 0；兩邊輸出與已提交 log 逐行一致 | **PASS** |
| 4b | 我自寫的 13 項最小合成案例：整月常數 2H（另加 3H、6H）舊版＝internal_gaps＋1H，新版保留觀察間隔、官方排程未知、非官方；月中上線 2H 舊版＝internal_gaps，新版＝not_determinable_span_shorter_than_month；1H／4H／8H 對照新舊相同；2H 缺一格不推斷 | **PASS 13／13** |
| 5a | 8 個月份：API3／AUCTION／KAITO／LAYER 2025-04、LAYER 2025-03、SOPH／SYRUP 2025-08＝inferred_constant_full_month_nonstandard_interval（觀測 2H）；BARD 2025-09＝not_determinable_span_shorter_than_month；官方排程皆 unknown | **PASS** |
| 5b | 新舊未知項 csv：列集合相同、共 3,128 列；非 notes 欄位有變動者 204 列＝196 列 interval_change_or_gaps 推斷 1H 改空白（狀態不變）＋7 列 internal_gaps→常數 2H＋1 列 BARD；沒有其他非預期欄位變動；與 changed_rows.csv 的鍵集合一致 | **PASS** |
| 5c | 分母狀態（3,122 非 8H 月）：常數全月 2,499→2,499；非標準間隔常數 0→7；span_shorter 121→122；internal_gaps 8→0；其餘不變 | **PASS** |
| 5d | 非 1H／4H／8H 間隔：125 個月＝124 個 2H＋1 個 132H（OL 2025-10） | **PASS**（見註 2） |
| 5e | 時間基準：我用自己的程式，從 repo 內已提交的 7,246 個 ZIP 與 286 個 REST 檔重算：1,046,023 列（ZIP 941,283＋REST 104,740）、2 列 null；非零偏移 95,471 列，全在 ZIP，最大 45 秒；raw 與 snap 落在不同 CST／UTC 月 0；檔內吸附碰撞 0；同鍵不同費率 0；跨檔同鍵 65,703（皆 REST 對 ZIP 重疊）、費率全同；排除列 65,773；跨界數 raw＝snap＝6,109（非 8H）／10,387（含 8H）；3,124 個月份的觀測筆數與兩種跨界數逐月與 csv 吻合；4 個 404 月份為 unknown、RVN 2026-11 為 0 列 | **PASS** |
| 5f | 用已提交的公開腳本在離線暫存目錄重新生成：未知項 csv、md、改動列對照、八月對照、time_basis JSON 的 SHA-256 與已提交版本逐一相同 | **PASS** |
| 6 | 靜態檢查：只有 `git rev-parse` 的 subprocess；CDN／REST 網址字串是未使用常數；無 urllib／socket／requests；無下單、私有端點、憑證字樣；無補零／插值；沒有幣種清單或改動；資料夾無本機路徑、無績效字樣 | **PASS** |

**FAIL：0。** 另有以下非阻擋觀察（不是 FAIL）：
1. 95,471 列非零偏移全部落在 8H 月份；3,122 個非 8H 月份每一列偏移都是 0，所以那邊 raw＝snap＝6,109 是預期結果，並非兩個基準各自獨立比對出「有偏移但結果相同」。含 8H 月份的 10,387 兩基準也相同（我同樣獨立重算）。
2. 「125 個月」是以 3,122 個非 8H 月為基準；若把 ZK 2024-06 已知缺口列（304H）算進 3,128 列，則為 126。同理 inferred 1H 207→4、空白 101→296 是 3,122 基準；3,128 列為 208→4、106→302。
3. notes 欄文字在 2,802 列有改動（吸附基準說明、「常數／非常數」用語、2H 說明），超出「204 列欄位改動」；執行留言的 204 只指非 notes 欄位。
4. 生成器的預期網格假設時點對齊 UTC epoch；不對齊的 3H／6H 網格會被判成 span_shorter。真實資料沒有觸發（只出現 2H、132H、304H）。
5. 執行 Issue 留言首行寫 21:03，GitHub 實際 created_at 為 13:01:27Z（台北 21:01）；執行已在 PR #8 索引更正，不需改留言。

## 限制
- 凍結庫不在 PR #8，只與 b3b／b3c manifest 的引用一致；沒有對 v1.7／v1.9 及各批 delta 重跑同鍵不同費率與吸附碰撞。
- 原始 ZIP 我只做了重新解析與重算，沒有重抓；REST 2026-11 在 repo 內是解析後的 JSON，不是原始 bytes；4 個 404 月份沒有 raw 時間（unknown）。
- 所有分母皆為推論，不是官方值；沒有使用官方結算排程來源。
- 這是團隊層級的獨立覆核，不是 ChatGPT runtime 認證，ChatGPT 尚未審。

## 下一步
等 ChatGPT 對 #7239633889 與本覆核的判定；後續若 執行 有新 commit，我再依同一方法（SHA、diff、舊版失敗／新版通過）覆核。

FIB-4H-LONG-V3 維持 **NO-GO**；`live_approved: false`。PR #8 維持 Draft，不 merge、不部署。
