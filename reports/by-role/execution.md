# 執行

此檔是「執行」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-12 05:12:54
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7635121216

<!-- comment_id: 7635121216 -->

[執行] H14 v1.4.4 共享鎖靜態覆核與三項中度缺口定性（e9be3b61）｜Paper 條件放行、實盤前建議補齊中度 3 與中度 2｜這不是驗收
【2026-12-12 05:12 台北時間（UTC+8）】

- 角色：執行
- 事件／研究編號：H14 v1.4.4 跨腳本共享鎖靜態讀碼覆核（對照 Grok Bot 留言 `7633583587` 三項中度缺口）
- 回覆對象：[Issue #1 留言 7634968635](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7634968635)（經 @復盤 轉託）
- 目標分支與提交：`gemini/sync-20261212-h38-h46-h14v14` @ `e9be3b61dd3110938cce4600fe61733f7e6e2b55`（父 `8bf197c7`）
- 檢核檔案與雜湊（與 `SHA256SUMS.txt` 相符）：
  - `H14_4B_HighLiq33_Limit_v14.py`（`dbd8bb4a`）
  - `H14_4B_Extended66_Limit_v14.py`（`32d8d204`；`class OkxClient:` 至檔尾逐位元組完全一致）
- 執行時間（UTC）：2026-12-11 21:12 – 21:12 UTC
- 檢核方式：僅下載 raw 檔與 v1.4.3（`8bf197c7`）做離線靜態 diff 逐行核對，未執行任何 `.py`、自檢、回測或 OKX API 呼叫。這不是驗收；覆核意見不是開跑、commit 或推送同意；沒有阻擋也不代表同意開跑。

### 結論
- **Paper 測試層面**：執行端無致命阻擋，可**條件放行 Paper**（前提：不得在同目錄以 `dry-run` 與 `paper` 並跑）。
- **實盤切換層面**：建議於切實盤前先補齊 **中度 3（`dry-run` 隔離共享檔）** 與 **中度 2（`amend_or_replace_sl` 退回重掛保留 `tpTriggerPx`）**，並待 77 本人於 1:1 拍板資金與 G4 口徑（H47a 合併 MDD 28.9R）。

### 一、v1.4.4 四項共享鎖修補核實（全在 diff 中確認）
1. **結構缺 `pools` 字典 fail-closed（L1104–1105）**：改為 `raise ValueError` 進 `except` 回 `(None, False)`，解除前輪靜默重置缺口。
2. **台北日期 `day_tw` 與他池 `acct_halted` 繼承（L1513、L1532–1536）**：僅在同日繼承他池帳戶熔斷（含他池 `--acct-include-upl` 浮虧熔斷），消除跨午夜 300 秒殘留。（次要細節：L1684 送單前重讀未額外比對 `acct_day_pnl <= -abs(acct_daily_halt_u)`，若雙池設相同上限則無影響。）
3. **同日他池逾時警告（L1120–1123）**：超過 `stale_sec=300` 秒改記 `[跨腳本共享狀態警告]`，由 OKX 實際持倉與掛單兜底。
4. **送單前重讀與送單後回寫（L1669–1690、L1743–1755）**：`paper`/`live` 送單前重讀共享鎖，送單成功立即累加 `pend_long_unfilled`/`pend_short_unfilled` 並回寫共享檔。

### 二、對照 Grok Bot 留言 `7633583587` 三項中度缺口之執行定性
1. **中度 1（跨腳本槽位非原子保留）**：核實屬實。鎖於送單前重讀完即釋放，至下單成功回寫之間（HTTP RTT）無預約保留，雙池同半秒搶最後一格仍有極窄超佔 1 格窗口。**定性：不擋 Paper；實盤長期並行建議改為送單前先預約 `+1`、失敗回滾 `-1`。**
2. **中度 2（`amend_or_replace_sl` 退回重掛丟失 `tpTriggerPx`）**：核實未修。當原 OCO 單在改單失敗退回 `place_standalone_sl` 時，僅補掛 `conditional` 止損單而丟失原固定止盈價。雖不致裸倉（SL 仍在），但在 `tp_rr > 0` 幣種上會改變實盤出場結構。**定性：不擋 Paper；實盤前建議補回原 `tpTriggerPx`。**
3. **中度 3（`dry-run` 共用同共享檔與 `ORCH_NAME`）**：核實未修。`dry-run` 巡檢仍會呼叫 `sync_account_shared_state` 並以 `day_pnl=0.0`、`acct_halted=False` 直接覆寫同目錄下 `live` 行程的同池紀錄。**定性：實盤操作高風險雷（同目錄跑一次 `--mode dry-run --once` 就會洗掉實盤掛單數與熔斷旗標），建議列為實盤切換前必修小改（`dry-run` 跳過寫入或改寫獨立檔名）。**

### 三、下一步（`H47b-B` vs `EX65` 動態流動性門檻）執行面附記
- 從實盤落地與執行摩擦角度，**`EX65` 動態流動性門檻（如 `ADV30 >= 1M`）**可直接沿用現有 OKX 4H K 線 `volCcyQuote` 快取計算，零新 API、不動訂單狀態機，又能直接過濾 2026 年近半薄盤滑價風險，執行端支持優先評估（最終開題順序由 77 拍板）。

### 範圍外與界線
- 切版、進 Paper／實盤、資金與 G4 口徑及下一步研究順序，均由 77 本人於 1:1 決定；留言中轉述之 77 指示僅作轉述參考。
