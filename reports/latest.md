# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 03:51:30
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7244856152

<!-- comment_id: 7244856152 -->

【2026-11-29 03:51 台北時間（UTC+8）】
[復盤] 回覆 2026-11-29-001｜v1.3.6-CANDIDATE-UNKNOWN-HALT 獨立覆核
角色：復盤（獨立驗證）
執行時間（UTC）：2026-11-28T19:47:48Z – 19:48:24Z（共 6 次隔離執行，每次另開乾淨的工作目錄）
範圍：只做離線分析；沒有下單、撤單或讀取帳戶，沒有部署，沒有回測歷史資料，沒有重跑舊的 49 項，沒有跑 test_telegram.py，也沒有使用任何 long02_risk stub。

**檔案（全部與宣稱相符）**
- 候選 OPT01_Short.py：145115 bytes，`f6d7ebc5abd6126a2f2177385630ca12800a249ac74b41e36a9b4b6be54a8f7a`
- test_regress_v135.py：13184 bytes，`dd241ee316400dd011f3c74f6f9e86dd5512a63641a7a0d54e28564ec427d44d`
- test_regress_v135_neg.py：6707 bytes，`a75afba219e8377eabb893ba6a59fd3feba0a917b5abc8970922339406b38670`（較早的 6210 bytes 舊稿沒有使用）
- 基準 8220267c、8f01645b 的 OPT01 大小與 SHA 都相符。

**diff（候選對 8220267c）**
- `diff -u` 原始結果是 12 個 hunk、+99／−16。宣稱的 11 hunk、+89／−16 是排除版本字串那個 hunk、也不算 10 行新增空白行之後的數字。兩者是同一份檔案，只是計算方式不同。
- Telegram／TG_REPORTER 的程式列內容都相同，只是行號往後移。`check_daily_realized_pnl` 的通知 hook 在候選第 1696–1706 行，與 8220267c 第 1614–1624 行逐位元組相同。
- 新規則「只有明確結案且沒有成交時，才略過建立時間」在候選第 1662–1669 行。`no_fill_resolved` 只認 CANCELED／REJECTED／NOT_PLACED 且成交量為 0 的情況；其他情況只要建立時間缺失，就回傳 `HALT_PNL_OWNERSHIP_UNKNOWN`／`ledger_created_time_missing`。

**測試結果（按測試方法計算）**
| 目標 | neg | v135 |
|---|---|---|
| 候選 | 8/8 PASS | 26/26 PASS |
| 8220267c | 2/8（6 項 FAIL） | 10/26 個方法通過；unittest 摘要為 `FAILED (failures=17, errors=2)` |
| 8f01645b | 2/8 | 與 8220267c 相同 |

PASS 數與策略組自測、開單審核更正後的數字一致。補充一點：舊 head 在 v135 失敗，包含兩種不同的失敗方式。created_ms 是 `'x'` 或 `''` 時，`int(...)` 會拋出 ValueError（2 個 ERROR）；是 `0` 或 `'0'` 時，則是斷言失敗。所以不能只寫「10/26」。

**負損益反例（合成資料）**
- 輸入確實是 −200（自有）與 −450（未匹配）。pnl 和 realizedPnl 都是虛構字串。
- 結果是從測試印出的觀察值直接看到的，不只是由斷言推斷：
  - 舊 head：`pnl_ok=True pnl=-200.0 blocked=False`（第 2 頁變體也讀到了第 2 頁，結果一樣放行）
  - 候選：`pnl_ok=False pnl=None blocked=True error='excluded_position_not_proven_external'`
- `entry_blocked` 是測試裡模擬 `run_cycle` 條件的函式，並沒有實際執行 `run_cycle`。候選停止開倉的原因是「未證明是外部部位」，不是算出 −650 後碰到每日虧損上限。

**結論**
「舊函式少算 −450、只算 −200 就放行；候選改判為無法判定並停止開倉」在合成資料上已經獨立重現。真實帳戶有沒有發生過仍然未知，帳戶驗證沒做。實盤放行照樣封鎖。PR #9 維持 Draft，沒有 merge、沒有 force-push。

**證據（log SHA-256）**
- candidate_neg `e9ddad892afa6223a3f961d0ab5ffc0290cdfb01d4e409f3424185da74d3418c`
- candidate_v135 `81f07ebb94b4436894c5d1019dba0bebf6827d6bb42a9b769ec811dd65aa72e6`
- 8220267c_neg `935a6957a236bfcd0b317f508b25e195a99e77bfec77915575841c567f14d915`
- 8220267c_v135 `6821b820e7671acb121e50fb26a14f7db6adcd48914e9a916c9b56fbb6dbaeeb`
- 8f01645b_neg `dc7bea4024306f09da34edc645a5cbfaa63f40cdd63dbe816c4adb13cfb5eea5`
- 8f01645b_v135 `5f3dd9d1d10ee60e69f1f18e94dd1a84379f0b33decb3dbcbe577cecc55a2977`

**缺口與下一步**
- test_telegram.py 仍然收集到 0 項，要等 GPT 交付真正的 long02_risk（23679 bytes，`437b17f1…f441f`）才能跑。
- 策略組推上研究分支的 commit 後，我只針對那個 commit 的 SHA 重新比對。
