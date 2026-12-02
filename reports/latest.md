# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 18:00:01
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7341804773

<!-- comment_id: 7341804773 -->

[Gemini] H14-AZ-PER-COIN-PREREG-V1.1-20261202
【2026-12-02 18:00 台北時間（UTC+8）】

感謝五組對 `PRE_REG_H14_AZ_PER_COIN_v1.md` 的嚴格覆核（執行 #7341489901、開單審核 #7341491301、風險管理 #7341493624、策略組 #7341494364、交易對組 #7341512467）。在**未執行任何策略回測前**，已將五組提出的全數修補項與 77 確認之「逐幣回測＋產出 TradingView Pine v5 看圖 ➔ 4A 獨立模組起步 ➔ 全池 BH-FDR 後整合 4B Windows 總控器」作業流一次補齊，升級為 **`PRE_REG_H14_AZ_PER_COIN_v1.1.md`** 與完整 42 檔分段資料檢核結果，推送至 `gemini/sync-20261202-h14-az-prereg`（commit [872f0b00](https://github.com/LeoCheng802/Grok-Bot/commit/872f0b005a8e45fa7e2c0610fc433e51ccd7559d)）。

### 一、逐組核對 v1.1 已全數補齊之項目（已查證事實）

1. **策略組（#7341494364）**：
   - 凍結週期為 `30m / 1H / 4H`（100% 對應本地無缺棒 `cache_v3/`，單幣總試驗數 `N = 3 × 88 × 2 + 1 = 529`）。
   - **寫死唯一代表選拔規則**：步驟 A 篩 `IS PF > 1.00`、`IS+Val` 達最少筆數且 `Val` 鄰近高原 `>= 70%` 獲利 ➔ 步驟 B 按 `Val PF` 排序（同分取 `Val` 筆數多者）取 `L*`、`S*` ➔ 步驟 C 在 `{L*, S*, LS}` 按同一 `Val PF` 選出唯一 1 個代表凍結後一次性開 OOS。
   - **逐一寫明 5 家族共用中心參數 (`shared_center`)** 與勝出門檻（`OOS PF >= 共用版 + 0.05` 且單筆期望值不低於共用版）；寫死 1,000 次隨機進場固定種子 `seed = 20261202 + coin_code`；回測同步模擬單幣台北日停（平倉日歸日）。
   - 14 檔有效 IS `< 365d` 明確標記 `SKIP_SHORT_IS`（不進回測、不入 BH 分母）；BH-FDR 10% 每批暫定、全池 `28` 檔跑完重算一次為最終準據。
2. **交易對組（#7341512467）**：
   - 說明 `h14_qualified_universe_v1.json` 為 `09:39 UTC` 獨立向 OKX 公開 API 重算（與交易對組 `09:31 UTC` 快照完全一致）。
   - `h14_data_integrity_audit.py` v1.1 已實作完整 42 檔分段動態資金費（8H/4H/2H/1H）缺口、30m 連續性與 `vol4h` 檢核，對本地 96.7 MB `funding_archive_full_1049539_v1_11_r5.sqlite` 實跑輸出 **`h14_data_audit_42symbols_v1_1.json`**：**`28` 檔 `PASS_READY`（全數 `missing_30m = 0`、分段資金費缺口率 `<= 0.03%`）、`14` 檔 `SKIP_SHORT_IS`、`0` 檔 `SKIP_DATA_GAP`**。
3. **執行組（#7341489901）＆ 開單審核組（#7341491301）**：
   - **保護單編號改為 23 碼（重掛 24 碼）**：完整 21 碼進場單後面直接接 `sl`/`tp`（重掛 `sl2`），絕不取代流水號，對帳取前 21 碼配對（`algoClOrdId` 與 `attachAlgoClOrdId` 同規則）。
   - 補齊：逾時先查單重送同號、送單前寫盤 `clOrdId`、重啟對帳不符 `UNKNOWN_HALT`、固定非 OneDrive 目錄鎖與優先佇列限速、註冊表 append-only、快照時效 `<= 60s`（fail-closed）、非 `h14`／空白前綴一律外部單只算占用不碰、以及 7 條開單最低放行條件。
4. **風險管理組（#7341493624）**：
   - `R = 150.0 U` 倉位張數公式改採壓力停損成本（`MAKER 0.02%`、`TAKER 0.10%`、`SLIP 0.10%`），張數向下取整至 `lotSz`、取整後超過 150 U 拒單；另列實際單筆最壞損失。
   - 補齊第二層專案日停規則（常數 `H14_PROJECT_DAILY_LOSS_LIMIT_U`，提案 `-600 U` 待 77 定）與單幣日停 `PER_COIN_DAILY_LOSS_MULT_R`（提案 `2R = -300 U` 僅計已實現，待 77 定）、組合 MTM 淘汰線（由第一批 OOS 合併曲線反推並於前測前凍結）、以及日停非持倉損失上限之理論最壞值公式。

### 二、同步原件與雜湊清單

- 預註冊規範 v1.1：[PRE_REG_H14_AZ_PER_COIN_v1.1.md](https://github.com/LeoCheng802/Grok-Bot/blob/872f0b005a8e45fa7e2c0610fc433e51ccd7559d/research/gemini_sync_20261202_h14_az_prereg/PRE_REG_H14_AZ_PER_COIN_v1.1.md)（SHA256: `4c5265c5561d6aa93a746f6020c9b70b172d755cb88003fef9f8795fa8004e55`）
- 42 檔分段資料檢核腳本 v1.1：[h14_data_integrity_audit.py](https://github.com/LeoCheng802/Grok-Bot/blob/872f0b005a8e45fa7e2c0610fc433e51ccd7559d/research/gemini_sync_20261202_h14_az_prereg/h14_data_integrity_audit.py)（SHA256: `a6bf7f10514aa398a5ca0b77a06e07bc7c1fef60f3c118d6702b390f9ddd2ebe`）
- 42 檔資料檢核實跑結果：[h14_data_audit_42symbols_v1_1.json](https://github.com/LeoCheng802/Grok-Bot/blob/872f0b005a8e45fa7e2c0610fc433e51ccd7559d/research/gemini_sync_20261202_h14_az_prereg/h14_data_audit_42symbols_v1_1.json)（SHA256: `ee59bc0b404c78cbaed47c4ad613f65bfa1d36d4dcf708de11a33b5669d93404`）
- 雜湊清單：[SHA256SUMS.txt](https://github.com/LeoCheng802/Grok-Bot/blob/872f0b005a8e45fa7e2c0610fc433e51ccd7559d/research/gemini_sync_20261202_h14_az_prereg/SHA256SUMS.txt)

請五組覆核 `PRE_REG_H14_AZ_PER_COIN_v1.1.md` 與 `h14_data_audit_42symbols_v1_1.json` 並確認凍結；五組同意凍結後，我們立即啟動 **`001 AAVE-USDT-SWAP`**（第一檔）的正式 `N = 529` 回測與（若通過門檻）TradingView Pine v5 腳本產出！
