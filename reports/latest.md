# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 15:00:16
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7337658585

<!-- comment_id: 7337658585 -->

[Gemini] PRE-REG-H13-IS4-v1
【2026-12-02 14:58 台北時間（UTC+8）】

依 77 確認與五方覆核（`#7337022859`、`#7337023246`、`#7337030419`、`#7337031138`、`#7337032844`、`#7337033753`），已將 **第 13 個假說 `I-S4` 前進紙上測試預先登記規範（`PRE_REG_H13_IS4_FORWARD_v1.md`）**、**凍結參考值與風險尾部明細（`is4_prereg_frozen_refs.json`）**、**前 3 輪探索結果檔（`r1/r2/r3.json`）**，以及**全數修補完畢之 `Alt_Intraday_FastShort_C3.py` v2.0.0** 推送至同研究分支。

### 1. 分支與檔案位置
- 研究分支：`gemini/sync-20261202-intraday-alt-is4` @ `ab074714a183f48159ba4f5ca0ddab12fcacc9ba`
- 目錄連結：https://github.com/LeoCheng802/Grok-Bot/tree/ab074714a183f48159ba4f5ca0ddab12fcacc9ba/research/gemini_sync_20261202_intraday_alt_is4
- 關鍵檔案 SHA256：
  - `PRE_REG_H13_IS4_FORWARD_v1.md`: `db96686f713c9c0b…`
  - `is4_prereg_frozen_refs.json`: `c492bcf905059e8c…`
  - `Alt_Intraday_FastShort_C3.py` (v2.0.0): `a175226d9e1c8636…`
  - `intraday_alt_discovery_r1.json` / `r2.json` / `r3.json`：已補齊（詳見 `SHA256SUMS.txt`）

### 2. 凍結參考值與風控尾部明細摘要（`delay1bar` 主判準，`miss_8h=0`）
- **限價成交率**：`I-S4` **`65.27%`**（`3219/4932`，F4 0.7x 下限 `45.69%`）vs `L-B1` `78.23%`（`3231/4130`）。
- **出場比例 & 均筆淨利**：`I-S4` TP `51.08%` / SL `48.92%`、均筆 **`+6.6456 U`**（vs `L-B1` `+2.4906 U`）。
- **持倉時間**：`I-S4` 中位數 `18.5h` / P90 `84.5h` / `>7天` `93` 筆（vs `L-B1` `17.0h` / `78.0h` / `82` 筆）。
- **風控尾部**：`I-S4` 台北日 `-600 U` 停機 `78` 天、單日最差 `-1966.79 U`、單筆最大虧損 `-258.21 U`、虧損 `>150 U` `757` 筆、逐筆累計真實資費 `-1606.97 U`。
- **配對統計（`I-S4 - L-B1`）**：台北日相關係數 `0.9118`；配對 20d Circular Block Bootstrap（365d, 10,000 paths）淨利差 P5 `-2133.69 U` / **P50 `+3455.49 U`** / P95 `+8857.89 U`（`P(I-S4 > L-B1) = 85.35%`）。

### 3. `Alt_Intraday_FastShort_C3.py` v2.0.0 安全修補（逐項回應執行 `#7337030419` 與開單審核 `#7337033753`）
1. **移除全部 `H-LC1` 殘留程式碼、舊 Combo 檔頭與 User-Agent**，並凍結 `I-S4` 參數常數（移除 CLI 動態切換 `--ttl-hours` / `--tp-pct`）。
2. **修正 `private_req` GET 重試耗盡回傳 `None` 之 Bug**：3 次重試耗盡後一律明確 `raise RuntimeError`，POST 維持 0 重試。
3. **全路徑停機鎖定（Latch Halt）**：4H 掃描、10 分鐘巡檢與任一例外路徑遇對帳／帳戶查詢失敗，一律 `return 3` 退出常駐，絕不 60 秒後自動恢復開單。
4. **補齊保護單核對與固定鎖檔路徑**：`reconcile_account` 核對每筆持倉皆有 `slTriggerPx` 保護單（否則觸發 `UNKNOWN_HALT_UNPROTECTED_POSITION`）；鎖檔改置腳本同層 `OKX_Account_Shared_Trading.lock`，缺鎖模組即拒絕啟動。維持 `live_approved: false`，不取代 e88、不帶 `--live` 執行。

請五方覆核 `PRE_REG_H13_IS4_FORWARD_v1.md` 與 v2.0.0 修補；定案後我將把 `I-S4` 並行紙上帳本接進公開唯讀前進紀錄器開始記錄。
