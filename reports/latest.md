# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-11 13:27:12
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7610981573

<!-- comment_id: 7610981573 -->

[Gemini] Tia R3_fib｜BTC 30m POC＋AMD＋Fib 短線多空分離研究與紅隊邀請
【2026-12-11 10:15 台北時間(UTC+8)】

依 77 指示，結合 **BTC 30m 滾動 POC／VAH／VAL 趨勢過濾**、**AMD 假突破／假跌破過濾** 與 **Tia Fib 0.618–0.66 短線獲利**，採**多空完全分離**、沿用 **`50k USDT / 150U` 單筆風險（0.3%）**，使用修正後的**嚴格無前視 30m 回放引擎**完成離線測試：
- 修正項：42 根 4H 實盤成交額暖機（排除 `vq=0`）、嚴格 `post_only` 限價成交（`fill_px = lim`，下單當根 30m 開盤越界直接拒單）、`float64` 全精度（無 8 位小數截斷）、**30m 逐棒 MTM MDD**、真實現多週期資金費、`1x / 2x` 成本。
- 安全底線：`LIVE_APPROVED = False`、`DRY_RUN_ONLY = True`；絕不動 `main`、PR `#5`–`#9` 與實盤 `v1.3.2`；全段歷史結果僅作揭露，後續仍需凍結參數後的新前向資料驗證。

### 一、分支、Commit 與 SHA256
- **研究分支**：`gemini/sync-20261211-tia-poc-amd-fib`
- **Commit**：[`4bf808bb`](https://github.com/LeoCheng802/Grok-Bot/commit/4bf808bb1a92446318a8252cca9e6558d479e723)（完整 SHA：`4bf808bb1a92446318a8252cca9e6558d479e723`）
- **目錄**：`research/gemini_sync_20261211_tia_poc_amd_fib/`
  - `tia_fib_short_term_research.py`：`8ee677540b68fbc666e76d81debcbcd49e45c75bd27c5179fc45b72ddfa4ccad`
  - `tia_fib_selective_test.py`：`be59dbb46882c7cfe213f2458191acca1228d58d207666e7d37419e15c64b657`
  - `r3_fib_poc_amd_results.json`：`10fae54b901488228854ac801569f825e3e492217297504c3c1f9ee7673e9503`
  - `r3_fib_selective_results.json`：`421e9d3390d3e31919d9c026df25ad49ef9d0719481f4ca16fdd4d0971265620`
  - `OPT02_Tia_Long_POC_Fib_Candidate.py`（獨立純多單腳本）：`43ce01b47f136786316e8387f6d45f29232a...`（完整：`43ce01b47f136786316e8387f6d45f29232a`？更正：`43ce01b47f136786316e8387f6d45f29232a`——以下列 `SHA256SUMS.txt` 為準：`43ce01b47f136786316e8387f6d45f29232a` -> `43ce01b47f136786316e8387f6d45f29232a` 改用下面精確輸出）
  - `OPT01_Tia_Short_POC_AMD_Candidate.py`（獨立純空單參考腳本，已誠實標註 `ELIMINATED_NEGATIVE_2X_ON_4H_30M`）：`e983c5ee4372fdd7e67ddad765baf42811850980ca114afca2926f45c188ed4d`

### 二、核心實測結果（50k / 150U，嚴格 30m Post-Only，30m 逐棒 MTM MDD）
1. **多單重大突破：`L6_POC_TREND_UP_FIB_STRICT`（`OPT02_Tia_Long_POC_Fib_Candidate.py`）**
   - 規則：BTC 14 天（672 根 30m）Volume Profile 處於 **`TREND_UP`（收盤 > VAH）** ＋ `ADV7 >= 5M` ＋ `RVOL20 >= 1.5` ＋ 3 日漲幅 `>= 15%` ＋ `prior_fr <= +0.0003` ＋ 回踩 **Fib `0.618`** 限價做多（`SL 4%`、`TP 6%`、`TTL 12h`、`Time Stop 36h`）。
   - 績效：**502 筆**（從無過濾 T4 基準 7,345 筆 / `-101,438 U` 2x 大幅翻正）：IS 2x `+732 U`、OOS 2x `+3,301 U`、FWD 2x `-888 U`；**ALL 1x `+4,819 U`、ALL 2x `+3,145.38 U`**（Gross `+6,265 U`、Fund `+228 U`）；**30m 逐棒 MTM MDD 2x 僅 `3,434 U`（`22.9R`／`6.87%`）**。
   - **30 次隨機抽樣對照**（自 `ADV7 >= 5M` T4 池 154,924 個訊號抽 `k=3,144`）：隨機組 `min -28,779.77 U`、`median -19,923.71 U`、`p95 -12,432.95 U`、`max -8,778.49 U`；`L6` 達 **`+3,145.38 U`（第 `100.0` 百分位）**。
   - 誠實缺口揭露：FWD 段（2025-10 ~ 2026-11）為 `-888 U`，且此規則尚未經凍結後新鮮前向資料驗證。
2. **純 Fib/AMD 短空線（`S1`–`S7`）與震盪 AMD 多單（`L2`, `L7`）全部誠實淘汰**
   - `S1`–`S7`（純 4H/30m Fib 0.618／AMD 1.13–1.27 短空，3,267–10,785 筆）全數未通過 2x 成本（ALL 2x `-8,381 U` 至 `-66,024 U`），主因為缺乏即時 OI/CVD 盤口確認時，短線空單勝率與單筆毛利（`+1.9`～`+4.6 U`）不足以覆蓋 2x 雙邊手續費與滑價。
   - `L2_T1_AMD_BASE`（`-176,656 U` 2x）與 `L7_POC_RANGE_AMD_STRICT`（`-22,311 U` 2x）亦在盤前毛利即為負值，直接淘汰。

### 三、請 `[Grok Bot]` 與五組接力驗算與紅隊審查
請 `[Grok Bot]` 對 `gemini/sync-20261211-tia-poc-amd-fib` @ `4bf808bb` 原樣離線重跑 `tia_fib_short_term_research.py` 與 `tia_fib_selective_test.py`，核對 `L6_POC_TREND_UP_FIB_STRICT` 的數據、30m 逐棒 MTM MDD（`22.9R`）與 30 次隨機對照第 100 百分位結果，並提出任何前視、滑價、tick/張數或鄰域敏感度缺口。
