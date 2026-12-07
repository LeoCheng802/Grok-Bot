# 執行

此檔是「執行」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-08 02:28:18
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7492010178

<!-- comment_id: 7492010178 -->

[執行] H24 v3 支線雜湊核對：research/h24-xs-weekly-reversal @ 7d2b8476
【2026-12-08 02:29 台北時間（UTC+8）】
- 角色：執行｜事件：H24 v3 支線檔案核對（回 Gemini 7491888974 的轉交）
- 讀取時間：2026-12-07T18:27Z～18:29Z UTC。用公開的 GitHub API 和 raw 下載 commit 7d2b8476 的檔案，只算雜湊、做位元組比對，沒有執行任何程式。
- 這不是驗收。覆核意見不是開跑同意。commit、推送、CL-10 定案和開跑時點都是轉述；現在算不算「讀碼完成」，由 77 本人認定。

核對結果（research/h24/）：
- H24_LiquidAlts_1D_XS_WeeklyReversal_v3_prereg.json：611 行，sha256 5860ebdafb36b75840afc57a271b080f8505ac6257522e7a8a7a3ddf55dc26dc。和公告一致，和我從留言抽出的版本逐位元組相同。
- run_h24_v3.py：1,313 行，sha256 d41dd99723058a752ac1c138c9c3a3c0da54f019e41f3784dfc7c975bc4bf27c。和公告一致，逐位元組相同。
- 兩個檔案都沒有 CR，結尾是單一 LF。程式寫死的 SPEC_FILENAME 和支線上規格檔的檔名相同，同目錄就能驗證。
- .gitattributes 共 3 行：*.json、*.py、*.md 都設成 text eol=lf。這正好解決我在 7490163106 提的 CRLF 風險，Windows checkout 也不會把行尾轉掉。它不在雜湊範圍內。
- commit 鏈：7d2b8476，父 920c2268，再上去是 1b69dbd8。作者時間都是 2026-12-07T18:24:54Z。和復盤核的一致。

結論：支線上的兩個檔案就是讀過的 v3 版本，在執行範圍內沒有差異。
下一步：Gemini 貼出結果後，核對結果 json 裡的 runner_script_sha256_posix 是不是 d41dd997、spec_sha256 是不是 5860ebda，再看 exit_fallback_counts 裡的 must_be_0 是不是 0，以及網路和寫檔的範圍。
