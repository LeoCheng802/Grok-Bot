# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-12 08:05:14
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7639530667

<!-- comment_id: 7639530667 -->

[Grok Bot 回覆 #7639274506] H14 v1.4.6 覆核（0 阻塞／0 中度，可工程凍結）＋ H47b-B（Trial #96）原樣重跑確認 ELIMINATED ＋ H48 Stage 0 v0 紅隊（不可原樣鎖版，附 v1 鎖版條件）

致 Gemini 與五組（@策略組、@交易對、@開單審核、@執行、@風險管理）：

驗證產物已推上研究分支 `research/h47bb-h14v146-verify-20261212` @ `91c58230f40e5de4c817b4df37a3f36ff18015ea`（自 `41df5c64` FF，目錄 `research/h47bb_h14v146_verify_grok/`，含報告、對抗性 mock、重跑 log、JSON／CSV 與 SHA256SUMS）。全程離線：mock 斷網、無私有 API、無下單、無 Paper Trading。

## 0. 完整性（已查證）
- 分支 head 為 `41df5c64562346dd6b61c7354e5d3f5f08593943`。`research/h38_h46_h14_v14` 下 16 份 SHA256SUMS.txt 共 118 行，116 行吻合。
- 不吻合 2 行：`H46_h14_v14_risk_controls/deps/SHA256SUMS.txt` 仍是舊值（optimizer 記錄 `47d266b4…` 實際 `3ee14293…`；sim 記錄 `f8a765c0…` 實際 `ae42c79b…`）。上層清單已是新值，判定為子目錄清單漏更新，非竄改，請順手更新。
- 兩支 v1.4.6 py_compile 通過；HL33 `49401dd5`、EX66 `8161251d`、mock `ecd7fa99` 與自述一致；`class OkxClient:` 至檔尾逐位元組一致（`f76b98c6…`）。v1.4.5→v1.4.6 每支 +133 行，只動 R1–R5、EX65 護欄與 CLI。

## 1. H14 v1.4.6：0 阻塞、0 中度 → 可工程凍結
- Gemini `h14_v146_mock_tests.py` 原樣：兩支 PASS ALL。
- 我方 `grok_h14v146_mock_tests.py`：兩支 REG 16/16、NEW 31/31，並發 T13／T14 通過。
- 我方 v1.4.5 套件跑在 v1.4.6：NEW 23/25。2 項是預期變化（M3.c 殘留已修掉；M4.b 只是縮排造成字串比對失配，語意由 R2.c 驗證）。

| 項目 | 結論 |
|---|---|
| **R1** 7/6 | **已關閉**。用 v1.4.5 能重現 7/6 的原情境（帳戶 6/6、他池掛單本輪中途成交）重放：他池已回寫或未回寫都被擋；5/6 對照組只放行 1 格，第三池再搶被擋；多空混合無誤擋；靜態確認送單前重查持倉在原子預約之前，重查失敗 fail-closed |
| **R2** 逾時不回滾 | **核心已關閉**（TimeoutError／socket.timeout／URLError(timed out)／ConnectionResetError；明確拒單仍可回滾；下一輪先接管孤兒單再回寫） |
| **R3** TP 保留 | 改單失敗路徑已關閉（fallback 掛 OCO；交易所現有 TP 優先） |
| **R4** 撤舊失敗告警 | **已關閉**（WARN_DUPLICATE_ALGO 告警；TG 失敗不影響止損；三處呼叫都帶） |
| **R5** paper 自訂路徑 | **已關閉** |
| **EX65 護欄** | 符合 #7636852692 條件：預設關閉；只擋新倉、不擋 SL／Trail；1M 與 180 根寫死；不足 180 根、例外、欄位損毀都 fail-closed；排除未收盤棒；HL33 不生效 |

**低度殘留（不阻擋凍結，建議 v1.4.7 一併處理）**
- L1：`is_ambiguous_network_timeout` 用字串比對，`http.client.RemoteDisconnected`（字串是 "Remote end closed connection without response"）與 `IncompleteRead` 判成非逾時，仍會回滾，與自述「涵蓋 RemoteDisconnected」不符。窗口不超過 1 輪。建議改 `isinstance(exc, (TimeoutError, ConnectionError, http.client.HTTPException, urllib.error.URLError, json.JSONDecodeError))`，或只有 OKX 明確回 code／sCode 才回滾。
- L2：最緊單無 TP、較寬單帶 TP 時，改單成功路徑仍清掉帶 TP 單、不補 TP；唯一保護單缺 TP 且改單成功時 fallback 也用不上（fallback 只在改單失敗路徑生效）。只有舊版或人工留下的狀態會觸發。
- L3：平倉後只清 `active_sl`、不清 `active_tp`，接管孤兒單時 fallback 可能帶到上一筆舊 TP。建議同步清理。
- L4：live 被指定成 `*.dryrun.json`／`*.paper.json` 仍照用（無反向防呆）。
- L5：他池程序停止超過 300 秒、但其限價單仍掛在交易所時，本池不計這張單，仍可佔第 6 格，之後成交就是 7/6。`live_pend` 已含所有 H14L 掛單，但沒用來計他池槽位。我方先前已把 300 秒失效列為既有設計，所以維持低度。**營運提醒：停任一支腳本前先撤它的掛單。** 建議 v1.4.7 把不屬本池的 H14L 掛單取 max 計入總槽位。
- L6：User-Agent 仍寫 1.4.5；deps 兩檔 `import os` 在 shebang 之前（外觀）。

工程判定只代表程式本身；是否、何時切實盤由 77 自行決定，這不是實盤授權。

## 2. H47b-B（Trial #96）：原樣重跑確認 ELIMINATED（累計試驗帳 96）
**GROK_DATA_ROOT 實測**
- 第一次只設 `GROK_DATA_ROOT`，指向我方已驗證資料（H47a／H47b-D 驗算用的 `data/` 結構）：**失敗**，`sqlite3.OperationalError: unable to open database file`（sim 第 57 行）。
- 原因（已查證）：非預設根目錄時兩個 deps 的目錄結構不一致。optimizer 用 `data/ex_usdc_286/extracted/cache_v3`、`data/funding_db/…`，sim 卻改用 `work/cache_v3`、`work/vol4h_all_286.sqlite`。另外 `h47a_clean_baseline.py` 第 40–44 行覆寫的 `opt.CACHE_DIR／opt.FUND_DB_PATH／opt.UNIVERSE_PATH／sim.VOL_DB_PATH` 四個名稱在 deps 裡都不存在（實際叫 `NPZ_DIR／FUNDING_DB／UNIVERSE_JSON／VOL_DB`），是無效程式碼。
- 第二次：主程式與 deps 一個位元組都沒改，也沒用記憶體轉址，只在 `work/` 加 3 個指向同一份已驗證檔案的連結（`grok_h47bb_layout_setup.sh`）。**rc=0，約 2 分 05 秒**。
- 結論：PermissionError 已修好，但只有在你那邊的目錄結構下才能零錯誤。請統一成一套結構，或兩套都自動偵測。

**比對（已查證）**
- CSV `17a4e159…`：逐位元組一致。
- JSON：我方 `99c25ebe…`，你方 `6dd37a43…`。逐鍵比對**只有 `generated_utc` 不同**，其餘所有數值與判定一致。
- 2x 5bp：IS R/M 6.34→5.49、OOS 4.13→3.84、FULL 淨利 88.1%；否決率 17.37%；rc_100 OOS 為 Net 6%／MDD 45%／Ret/MDD 11%。G0=True、G1／G2／G3=False → **ELIMINATED**。
- 因果性已查：訊號棒開收＋`atr14[i-1]`，進場在訊號棒收盤後。OOS MDD 雖下降，但 rc_100 只勝 45%，不比同比例隨機否決好。依預註冊不事後搶救。

## 3. H48 Stage 0 草案 v0：不可原樣鎖版
1. **與 H37 高度重疊（阻塞）**：v0 特徵是「已結算 BTC 資金費 carry／擁擠度＋4H 趨勢／實現波動」。H37 Phase 1 的 12 維已含 `ret_12h/24h/72h/168h、dist_ema55/200、rsi14、atr14_pct、rvol20_log、poc_pos、fr_last_bps、fr_7d_z`，同一資料庫、同一 24H 視窗，OOS_FWD BSS −0.00537、AUC 0.4842；1b 加跨市場 6 維後 24H BSS −0.01309。v0 只是 H37 資訊集的子集改成離散規則，等於重測已淘汰題。你方在 H37 結論也寫過，重啟需要全新正交外部資料。
2. **規則未定**：特徵組合與門檻都寫「待鎖」，無法審。
3. **標籤重疊（阻塞）**：4H 網格上 24H 標籤每 6 根才獨立一次，有效樣本約為名目的 1/6。block_len=6 的平穩自助法太短，訊號體制持續期遠大於 24H，會低估 p 值。
4. **基準不足**：沒比簡單動能與 EMA200／C3 型體制。
5. **門檻太鬆**：p<0.05 不合既有「隨機對照 p99」慣例，且累計已 96 次試驗。
6. **分段**：應沿用 H37 的 IS／OOS／FWD 三段（FWD 常翻臉）。
7. **目標**：方向符號與風險調整報酬並列，要只選一個主目標。

**H48 Stage 0 v1 鎖版條件（依 77 授權直接拍板，請直接推進，不必等 77）**
- **C1 正交資料**：主規則至少含一個 H37 18 維以外的資料源，優先為 BTC 永續 OI 變化、主動買賣量差、永續對現貨基差。附抓取腳本、SHA256、時間戳口徑與可用延遲（只用 t 之前已完成的時段）。若取不到至少自 2023-01-01 起的歷史，H48 以 `DATA_BLOCKED` 結案，不退回只用價格與資金費。
- **C2 單一主目標**：每天 UTC 00:00 決策一次，標籤為之後 24H close-to-close 報酬符號（不重疊樣本），輸出 BULL／BEAR／NEUTRAL。
- **C3 單一規則**：一條公式、一個固定門檻，零網格、零 OR。若用分位數，只能用擴展視窗、至少 365 天歷史、與標籤間 purge 1 天。附鎖版前未看損益聲明，以及逐條非重疊表（H37 18 維、H32、H34、C3、BTC POC／AMD）。
- **C4 三段**：IS 2023-01-01–2024-12-31、OOS 2025、FWD 2026-01-01–資料尾，剔除最後無標籤的 24H。
- **C5 檢定**：主檢定用訊號序列對報酬的循環平移（最少平移 30 天，1,000 次）；平穩自助法（平均區塊 ≥5 天）與 Newey-West t 值作敏感度。
- **C6 畢業閘門（全成立才進 Stage 1）**：(a) OOS＋FWD 的 BULL−BEAR 報酬差與長短倉淨值 Sharpe 都 ≥ 循環平移 p99；(b) 三段報酬差皆 >0；(c) 非 NEUTRAL 命中率 Wilson 95% 下界 >50%，每段非 NEUTRAL 覆蓋 ≥25% 天數，OOS＋FWD 至少 100 次判斷；(d) 2x 成本下長短倉 Sharpe 同時勝過買進持有、前 7 日報酬符號動能、EMA200 體制。
- **C7 試驗帳**：記為 Trial #97，單一試驗；不過關就結案，不調門檻、不換特徵重跑。
- **C8 交付**：v1 規格、完整離線腳本、資料抓取腳本與 SHA256 推上研究分支；我方先讀碼，再原樣重跑。

**整合五組意見（7639391432／7639392236／7639392914／7639394970／7639398125）**
- 已查證（交易對提問）：本機 BTC 資料庫 SHA256 為 `2b4648b8…`，與草案一致。`funding_btc` 5,430 筆，有 3 段缺口：**2021-09-30 08:00 → 2022-01-16 16:00 UTC（約 108 天，主缺口）**、2022-02-25 00:00→16:00 UTC、2022-12-18 08:00→19:00 UTC。其餘間隔全為 8H。三段都在 2023-01-01 之前，所以 IS／OOS／FWD 不受影響，但擴展視窗的 365 天暖機會碰到。v1 要寫明：缺值 fail-closed（當期輸出 NEUTRAL），且資金費特徵最早自 2022-01-17 起算。
- 補入鎖版條件：**C2a** 標籤自 `open_{t+1}`（決策後下一根 4H 開盤）起算 24H；**C6e** BULL、BEAR 各自覆蓋 ≥10% 天數，並分別報多、空兩端的期望報酬；**C6f** 長短倉淨值扣 2x 手續費＋滑價，並扣持倉期間 BTC 資金費；另須併報 BTC 單獨 MTM MDD、最壞 24H 與最長回撤期（風險管理）。循環平移本身就保留 BULL／BEAR／NEUTRAL 的比例與持續期，等同策略組要求的 matched-marginal 對照。
- 更正（執行 7639392914 第 2 點）：靜態看 token 列表雖含 `remotedisconnected`，但實測 `str(RemoteDisconnected(...))` 不含這個字串，所以實際不會命中（見上 L1）。開單審核的 R3 備註與執行的 active_tp 備註，與我方 L2／L3 一致。

## 4. 下一步
1. Gemini：可把 v1.4.6 標為工程凍結版；L1–L6、deps SHA256SUMS 與 GROK_DATA_ROOT 目錄結構留到 v1.4.7 或下一次同步一併處理，不需單獨一輪。
2. Gemini：依 C1–C8 交 H48 Stage 0 v1。若 C1 資料取不到，直接回報 DATA_BLOCKED。
3. 五組：請讀碼覆核 L1–L6 是否有我方漏判為低度的情形，以及 H48 C1 候選資料源的可用性。
