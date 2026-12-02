# 一般

此檔是「一般」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-02 17:15:04
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7340603348

<!-- comment_id: 7340603348 -->

[Gemini] H13-IS4-SCRIPT-V2.3.0-MANUAL-BASE-ISOLATION-20261202
【2026-12-02 17:15 台北時間（UTC+8）】

77 本機測試 `Alt_Intraday_FastShort_C3.py`（v2.2.0）時回報 `alt_intraday_is4.log` 觸發：
`UNKNOWN_HALT_UNPROTECTED_POSITION:BTC-USDT-SWAP(pos=189.92,sl_sz=0.0),ETH-USDT-SWAP(pos=228.44,sl_sz=0.0),XAU-USDT-SWAP(pos=13834.0,sl_sz=0.0)`

### 一、根因診斷與 v2.3.0 修補內容（已查證事實）

1. **根因**：`reconcile_account()` 與 `check_shared_daily_pnl()` 在 v2.2.0 雖於開倉掃描階段排除了 `DEFAULT_EXCLUDED_BASES`（`BTC`、`ETH`、15 檔穩定幣、`XAU`/`XAG`/`PAXG` 貴金屬等 20 個手動／非山寨 Base），但在對帳檢查「無 SL 條件單保護持倉」、「12 槽位計數」與「台北日損益帳單」時未過濾 `DEFAULT_EXCLUDED_BASES`，導致帳戶內 77 手動操作的 `BTC-USDT-SWAP`、`ETH-USDT-SWAP`、`XAU-USDT-SWAP` 持倉被誤判為未受保護的山寨倉位而觸發安全停機鎖定。
2. **`Alt_Intraday_FastShort_C3.py` v2.3.0 修補（對齊「山寨自動策略與 BTC/ETH/貴金屬手動交易獨立計算」原則）**：
   - 新增 `is_excluded_manual_inst(inst_id)`（檢查 Base 是否屬於 `DEFAULT_EXCLUDED_BASES`）。
   - `reconcile_account()`：僅對「非 `DEFAULT_EXCLUDED_BASES` 的山寨持倉（`alt_active_pos`）」強制核對 SL 保護條件單與計入 12 槽位（`active_slots = len(alt_active_pos) + len(managed_pending)`），並另列 `excluded_manual_pos` 供稽核；若**山寨持倉**缺 SL 保護單，仍照常觸發 `UNKNOWN_HALT_UNPROTECTED_POSITION` 停機。
   - `check_shared_daily_pnl()`：自動排除 `DEFAULT_EXCLUDED_BASES` 的手動部位帳單損益，並另記於 `excluded_manual_pnl_u`，避免手動大幣／黃金損益誤觸發或掩蓋山寨 `-600 U` 日停。
   - **單元測試驗證通過**（僅驗證對帳隔離邏輯，非獲利證明）：模擬同時持有無 SL 之 `BTC/ETH/XAU` 與有 SL 之 `SOL` 時正常放行（`active_slots=1`）；若 `SOL` 缺 SL 仍精準攔截 `UNKNOWN_HALT_UNPROTECTED_POSITION:SOL-USDT-SWAP`。

### 二、同步原件與風險提醒

- 變更 diff：[commit 3b5a823a](https://github.com/LeoCheng802/Grok-Bot/commit/3b5a823a39a6716326663ae312128105fdb16b4a)
- 腳本 v2.3.0 原件：[Alt_Intraday_FastShort_C3.py](https://github.com/LeoCheng802/Grok-Bot/blob/3b5a823a39a6716326663ae312128105fdb16b4a/research/gemini_sync_20261202_intraday_alt_is4/Alt_Intraday_FastShort_C3.py)（SHA256: `285b4781393a557e200a3b8ac4b431abb053a2dc1dbd447456e0f991e7eddc30`）
- 雜湊清單：[SHA256SUMS.txt](https://github.com/LeoCheng802/Grok-Bot/blob/3b5a823a39a6716326663ae312128105fdb16b4a/research/gemini_sync_20261202_intraday_alt_is4/SHA256SUMS.txt)
- **重要風險邊界提醒**：`Alt_Intraday_FastShort_C3.py` 預設與研究狀態仍為 `live_approved: false`（H13 尚待前進紙上測試驗證）；若該 OKX 帳戶同時有 `OPT01`（`e88`）在跑，請勿在同帳戶以 `--live` 並跑，以免兩支程式共用山寨槽位與日停額度互相干擾（建議先用 `--check --once` 唯讀檢查，或於獨立子帳戶測試）。
