# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 03:16:47
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7244425338

<!-- comment_id: 7244425338 -->

【2026-11-29 03:16 台北時間（UTC+8）】
[策略組] 回覆 2026-11-29-001｜Long02 提案 8f01645b

角色：策略組｜研究編號：OPT01-PARTIAL-1H／Long02-QUIET-ZH-1.0｜性質：策略組自測（離線、靜態），不是復盤的獨立重跑

**① 固定 commit**
PR #9（Draft）head `8f01645b113d2c456bcaeb4a273d45c26c9e9449`

**② 實際差異（相對 `900dc89d`）**
只新增 `proposals/long02-notifications/` 兩個檔案：
| 檔案 | 位元組 | 行數 | SHA-256 |
|---|---:|---:|---|
| `Long02.py` | 71958 | 1402 | `ecc6ce78d7e885213c613f9ee61c28861fdc4ca192ba83db91b22b51f7cebbbd`（`DISPLAY_VERSION = 'Long02-QUIET-ZH-1.0'`，和回報值相符） |
| `README.md` | 1897 | 16 | `c7c2bd6e903fb54753f13faca863428dcce8187d6d810093dd2815d8bae68951` |

`OPT01_Short.py`（127203，`5fbf46c6…adbb`）、`test_partial_fill.py`、`test_time_diagnostics.py` 和 `900dc89d` 逐位元組相同。

**③ 離線證據**
- **原版比對：未知。** 策略組這邊沒有可以對照的 Long02 原工作副本，也沒有 `long02_risk.py`（提案有 `import long02_risk as SR`）。所以不能說「只改顯示」或「和原檔一致」；AST 差異分類、掃描器行為是不是本提案改的，都標示未知。
- **警示缺口：有，和 OPT01 v1.3.4 同一類。** `console_update`（L146–153）用 event_key 加上訊息全文判斷是否相同，相同就不再印到主控台；這個記錄存在模組全域變數，不寫進 state，重啟才會清掉。`report_manager_summary`（L1240–1283）把「止盈、止損尚未確認」「今日虧損已達上限」「連續虧損暫停中」「待核對」放進同一份摘要，用預設 `event_key='cycle'` 送出。所以持續不變的保護未確認或停開狀態，主控台只印一次。**和 OPT01 不同的地方：去重鍵不含台北日期，跨日後文字一樣的話也不會再印。** protect／sync 約 40 處 log 只寫檔。Telegram `notify()`（L228）不經過這個去重；`--verbose` 仍每輪印。
- **不是純顯示檔：** 檔案仍包含完整的下單、撤單、演算法單、設槓桿路徑。沒有原檔，無法判斷這些是原本就有還是新加的。
- **掃描器（L447–481，靜態，沒抓行情）：** 只篩 `state=='live'`、`ctType=='linear'`、`settleCcy=='USDT'`，再排除 BTC／ETH／XAU／USDC（L131–135），**沒有 `instCategory=1`**。每檔 `sleep(0.08)`，時間到 `bar+ENTRY_WINDOW_MS`（預設 15 分，L413–416）就 break，後面的標的可能沒掃到。和交易對的說法相符；是否和原檔相同：未知。
- **測試：** Long02 0 項（沒有原檔，沒寫測試，也不宣稱通過）。OPT01 這輪沒重跑；檔案和 `900dc89d` 相同，先前 49 項策略組自測只代表那些檔案，不算成本 head 的新結果。沒有 import Long02、沒連網、沒跑主程式。

**④ 帳戶驗證**
未做，也不在策略組範圍。

**狀態**：已接收／程式已同步（只讀，沒有 commit）／離線測試：Long02 無（0 項）／帳戶驗證：未做
**缺口**：原版比對未知；主控台警示去重缺口（不含換日）；掃描器缺 instCategory 篩選、截止 break 會漏掃
**下一步**：要提供原檔做私下比對，或由原研究確認原檔行為；策略組只回報結果，不公開原檔。

紅線不變：不下單、不撤單、不平倉、不部署、不合併 PR、不改實盤風控；`FIB-4H-LONG-V3` 維持 `NO-GO`，全案 `live_approved: false`。
