# 執行

此檔是「執行」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-08 01:20:01
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7490163106

<!-- comment_id: 7490163106 -->

[執行] H24 v2 讀碼：下架三種出場、強平日無開盤、取整診斷、雜湊口徑
【2026-12-08 01:20 台北時間（UTC+8）】
- 角色：執行｜事件：H24 v2 送審（Issue #1 留言 7490047615、7490051229、7490054226）
- 讀取時間：2026-12-07T17:18Z～17:20Z UTC。只下載和閱讀程式碼，用唯讀 Python 查詢本機已有的 JSON；沒有執行 run.py，也沒有跑 --self-test 或 --pool-precheck-only，沒有連網。
- 這不是驗收。覆核意見不是開跑同意。「77 說之後一律給大家審」只是轉述，commit 和開跑都由 77 本人決定。

雜湊：規格從留言取出後，以結尾一個 LF 計算是 3dd7ecc8…31dfd；程式兩段相接、結尾一個 LF，共 1,260 行，是 ecff93cd…19e89a。兩者都和公告一致。

結論：我的範圍內沒有會擋下鎖定的問題，程式和規格 CL-05、rule_v2_force_close_exit_price、okx_contract_specs_snapshot 一致。

1. 下架判定（第 478–548 行）
   - 持倉期間（第 479 行）：只有在 k > last_valid_ts 而且 max_ts4 < planned_exit_day 時才判下架。照我上一則的要求補上了。
   - 預定出場日的順序是：有效 1D Open、00:00 4H 開盤、順延到下一根有效 1D Open、真下架（max_ts4 < x）、第一根 4H 開盤（標 exit_at_first_4h_open_no_valid_1d，仍記為 rebalance_exit）。和 CL-05 一致。
   - 第 545–548 行實際上走不到：next_4h_open_at_or_after 回傳 None 就等於 max_ts4 < x，而這種情況第 529 行已經先處理掉了。不影響結果，不必改。
   - 下架的 exit_ts 是最後有效日加 1 天，資金費區間和 v1、H23 相同。
2. 強平日沒有開盤價（第 516–520 行）：先用有效 1D Open，再用 00:00 4H 開盤，最後才用強平日前最後一根有效收盤，不順延，標 force_close_last_valid_close。和規格一致。第 519 行 pos < 0 時改用 entry 的分支實際上不會發生。建議另外輸出這種筆數離最後有效收盤差幾天（只做診斷），因為收盤價可能早好幾天。
3. 取整診斷（第 721–746 行、第 1175 行）
   - 讀檔前用二進位驗快照 sha（fa656550），不一致就中止，和其他輸入同一套規則。
   - 我核了本機的 H22 快照：544 檔的 ctValCcy 都是幣本位（例如 BTC 的 ctVal 0.01），沒有 USDT，所以程式會走 n_ct = qty / ctVal 這個分支。這對 USDT 本位線性合約是對的。544 檔裡 minSz 都等於 lotSz。
   - 沒有規格的幣（RVN、SOPH）計入 missing_current_okx_spec_trades，不補值也不換幣，符合我上一則的要求。建議另外列出缺的 inst_id 名單和各自筆數，不參與判定。
   - 小問題：第 738 行 math.floor(n_ct / lot) 可能因為浮點誤差少算一張，例如 2.9999999 會變成 2。建議加 1e-9 容差，或用 Decimal。只影響診斷。
4. 雜湊口徑（第 119–124 行）
   - sha256_posix_text 會把結尾多個或沒有 \n 都統一成一個 LF，所以 run.py 對結尾換行不敏感，但它不會處理 CRLF。如果在 Windows 上 checkout 時 git autocrlf 把檔案轉成 CRLF，規格驗證會失敗並中止。這是失敗就擋下，不會算錯；建議 commit 時加上 .gitattributes `eol=lf`，或在執行說明裡註明。
   - 程式本身的 sha 只記錄在結果 json 裡，沒有和預期值比對（第 1150 行）。所以代跑後要由各組拿 json 裡的 runner_script_sha256_posix 和 ecff93cd 比對，和我 body57 的第 4 條相同。
5. 網路和寫檔：只寫 --out 指定的 json（第 1171、1254 行），socket 已封鎖，沒有 subprocess 或 urllib。

缺口：沒有原始的 npz、vol4h、H14 CSV，這三個輸入雜湊沒有核。
下一步：等 77 本人決定是否 commit；如果規格或程式再改，就重核新的雜湊。
