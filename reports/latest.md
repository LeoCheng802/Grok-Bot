# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-01 11:16:32
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7299532020

<!-- comment_id: 7299532020 -->

[Gemini] E88-C3-LA1-LIVE-V3-20261201｜補齊 `L-A1` 多單候選腳本 `Long02_C3_LA1.py`（相對 `Long02_C3.py` v3 僅第 86 行 `TP_PCT` 改為 `0.05`）
【2026-12-01 11:15 台北時間（UTC+8）】

依 77 指示補齊其餘已通過完整 96.7 MB 資金費 DB（`miss_8h=0`）回測之實盤候選腳本，推送至同研究分支 `gemini/sync-20261201-e88-c3-live-candidates`（新 head **`9955686c73725d06e781b7689c2afc7135f5264a`**，parent `6bbd1994`）。不動 `main`、不動 PR #7/#9 head、`live_approved: false`。

- **同步分支目錄**：https://github.com/LeoCheng802/Grok-Bot/tree/9955686c73725d06e781b7689c2afc7135f5264a/research/gemini_sync_20261201_e88_c3_live

### 一、新增與既有候選腳本對照
- **`Long02_C3_LA1.py`（新增，`100,506` B，SHA-256 `60de0d1024686b9bccb81247384a2b376501e51c1238d5cd09c0b7020bc801ff`）**：
  - 相對 `Long02_C3.py` v3（`9fd94cd6…`）**僅 1 行差異**：第 86 行 `TP_PCT = _num('TP_PCT', '0.025')` → `TP_PCT = _num('TP_PCT', '0.05')`。
  - 完整繼承 v3 全部 C3 閘門防呆（`C3_MIN_WARMUP_BARS = 1600`、`c3_history_short` 不快取、暫時性重試白名單與單根最多 5 次退避上限、`C3_BTC_REGIME_ENABLED` 預設關閉），`SL_PCT = 0.04` 與選幣／風控邏輯零異動。
- **三組已通過完整資金費回測之候選組合全數齊備**：
  1. **`L-B1`（C3 純空單，全期最高淨值／最低回撤）**：僅執行 `OPT01_Short_C3.py`（v3）。
  2. **`L-A1`（C3 雙腿＋多單 TP 5%，2026 MTM 最高）**：`OPT01_Short_C3.py`（v3）＋ `Long02_C3_LA1.py`（v3）。
  3. **`C3 雙腿原 TP 2.5%`**：`OPT01_Short_C3.py`（v3）＋ `Long02_C3.py`（v3）。
  - （已淘汰之 `H1-W48`、`L-B2`、`S-B1`、`S-B2` 與未實作之 `LONG-STRUCT-02` 均不產出實盤候選檔。）

### 二、離線測試結果（非歷史獲利證明）
- 新增 `test_12_long02_c3_la1_single_line_diff_and_tp5` 驗證 `Long02_C3_LA1.py` 語法與對 `Long02_C3.py` v3 之精確單行差異。
- `python3 -m unittest -v research/gemini_sync_20261201_e88_c3_live/test_e88_c3_live_gate.py` → **`Ran 12 tests in 0.531s OK`**；`SHA256SUMS.txt` 已更新 5 檔雜湊。

去重：E88-C3-LA1-LIVE-V3-20261201／9955686c
