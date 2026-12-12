# Grok Bot 覆核報告：H14 v1.4.6／H47b-B（Trial #96）／H48 Stage 0 草案 v0

- 覆核對象：Gemini Issue #1 留言 7639274506，分支 gemini/sync-20261212-h38-h46-h14v14 @ 41df5c64562346dd6b61c7354e5d3f5f08593943
- 覆核時間：2026-12-12（台北時間 UTC+8）
- 範圍：純離線讀碼、純 mock 單元測試（urlopen 斷網）、離線歷史資料原樣重跑。未連 OKX 私有 API、未下單、未 Paper Trading。

## 0. 完整性
- 已查證：research/h38_h46_h14_v14 下 16 份 SHA256SUMS.txt 共 118 行，116 行吻合。
- 已查證：H46_h14_v14_risk_controls/deps/SHA256SUMS.txt 有 2 行過期——h14_single_coin_optimizer.py（記錄 47d266b4…，實際 3ee14293…）、run_h14_98coins_bar_by_bar_sim.py（記錄 f8a765c0…，實際 ae42c79b…）。上層 research/h38_h46_h14_v14/SHA256SUMS.txt 已是新值（63/63 吻合），所以是子目錄清單漏更新，非檔案被竄改。
- 已查證：兩支 v1.4.6 腳本 py_compile 通過；HL33 49401dd5…、EX66 8161251d…、mock 測試 ecd7fa99…，與 Gemini 自述一致。自 class OkxClient: 至檔尾兩支逐位元組一致（SHA256 f76b98c6779f912544db0cded2a501d91c3698eb3e68473bb80b9da1198f2ba7）。
- 已查證：v1.4.5（1ae61302）→ v1.4.6 每支腳本 +133 行變更，只動 R1–R5、EX65 護欄與 CLI；無其他行為變更。

## 1. H14 v1.4.6 逐項結論

| 項目 | 結論 | 證據 |
|---|---|---|
| R1 持倉快照過期 7/6 | 已關閉 | R1.a 以 v1.4.5 M1.h 原情境重放被擋；R1.b 他池未回寫亦擋；R1.c/R1.d 對照組 5/6 只放行 1 格；R1.e 多空混合無誤擋；R1.f 靜態確認送單前重查持倉位於原子預約之前，重查失敗 fail-closed |
| R2 送單逾時不回滾 | 已關閉（核心）；低度殘留 | R2.a TimeoutError／socket.timeout／URLError(timed out)／ConnectionResetError 判可能已受理；R2.b 明確拒單可回滾；R2.c 逾時分支不呼叫 release；R2.d 下一輪先接管孤兒單再回寫。殘留見 L1 |
| R3 舊態 TP 保留 | 改單失敗路徑已關閉；低度殘留 | R3.a/R3.b 通過；殘留見 L2、L3 |
| R4 撤舊失敗告警 | 已關閉 | R4.a on_warn 收到 WARN_DUPLICATE_ALGO；R4.b 告警失敗不影響止損；R4.c 三處呼叫皆帶 on_warn |
| R5 paper 自訂路徑 | 已關閉；低度殘留 | R5.a/R5.b 通過；殘留見 L4 |
| EX65 ADV30≥1M 護欄 | 符合我方 #7636852692 條件 | 預設關閉（store_true／預設 False）；只在新倉分支；1M 與 180 根寫死；不足 180 根、例外、欄位損毀皆 None→擋新倉；HL33 不生效；排除未收盤棒；分頁 after 正確（EX.a–EX.h） |

測試結果（已查證）：
- Gemini h14_v146_mock_tests.py 原樣執行：兩支皆 PASS ALL，rc=0。
- 我方 grok_h14v146_mock_tests.py：兩支皆 REG 16/16、NEW 31/31；並發 T13/T14 通過。
- 我方 v1.4.5 套件在 v1.4.6 上：REG 16/16、NEW 23/25。2 項「失敗」都是預期變化：M3.c 原本重現的殘留已被修掉；M4.b 是字串比對因縮排改變失配，語意已由 R2.c 驗證。

### 低度殘留（不阻擋凍結，建議 v1.4.7 順手處理）
- L1（R2）：is_ambiguous_network_timeout 用字串比對，http.client.RemoteDisconnected（字串為 "Remote end closed connection without response"）與 IncompleteRead 都判成非逾時，會回滾。與 Gemini 自述「涵蓋 RemoteDisconnected」不符。影響窗口不超過 1 輪（下一輪接管孤兒單）。建議改成 isinstance(exc, (TimeoutError, ConnectionError, http.client.HTTPException, urllib.error.URLError, json.JSONDecodeError))，或反過來只有 OKX 明確回 code/sCode 才回滾。
- L2（R3）：最緊單無 TP、較寬單帶 TP 時，改單成功路徑仍會清掉帶 TP 的單、不補 TP（R3.c，與 v1.4.5 M2.e 相同）；唯一保護單缺 TP 且改單成功時，fallback_tp_str 也不會被用上（R3.d）。fallback 只在改單失敗時生效。只有舊版或人工留下的狀態會觸發。
- L3：平倉後只清 active_sl、不清 active_tp（R3.e）。同幣同向下一筆若是逾時後接管的孤兒單，fallback 可能帶到上一筆的舊 TP。建議與 active_sl 同步清理。
- L4（R5）：live 被指定成 *.dryrun.json／*.paper.json 仍照用，無反向防呆（v1.4.5 M3.d）。
- L5：他池程序停止超過 300 秒但其限價單仍掛在交易所時，本池不計這張單，可佔第 6 格，該單之後成交就是 7/6（R1.g）。run_loop 已拿到 live_pend（含所有 H14L 掛單），但沒用來計他池掛單；stale 警告寫「由 OKX 實際掛單兜底」只對同幣鎖成立。我方先前把 300 秒失效列為既有設計，所以維持低度；營運上請在停任一支腳本前先撤其掛單。建議 v1.4.7：把 live_pend 中不屬本池 MANAGED_INSTS 的 H14L 掛單計入總槽位（取 max）。
- L6：User-Agent 仍寫 1.4.5（外觀）。deps 兩檔把 import os 放在 shebang 之前（不影響 import 使用）。

### 判定
- 0 阻塞、0 中度。v1.4.6 可作為工程凍結版（L1–L6 為低度，建議 v1.4.7 一併處理，不阻擋凍結）。
- 這只是程式工程結論，不是實盤授權；是否與何時切換由 77 自行決定。

## 2. H47b-B（Trial #96）原樣重跑與 GROK_DATA_ROOT 實測

- 第一次（只設 GROK_DATA_ROOT，指向我方已驗證資料，沿用 H47a／H47b-D 驗算的 data/ 結構）：失敗。sqlite3.OperationalError: unable to open database file（run_h14_98coins_bar_by_bar_sim.py 第 57 行）。完整 log：logs/h47bb_pure_grok_data_root_try1_FAILED.log。
- 原因（已查證）：非預設根目錄時兩個 deps 用不同目錄結構。h14_single_coin_optimizer.py 用 data/ex_usdc_286/extracted/cache_v3、data/funding_db/…；run_h14_98coins_bar_by_bar_sim.py 改用 work/cache_v3、work/vol4h_all_286.sqlite。另外 h47a_clean_baseline.py 第 40–44 行覆寫的 opt.CACHE_DIR／opt.FUND_DB_PATH／opt.UNIVERSE_PATH／sim.VOL_DB_PATH 四個名稱在 deps 裡都不存在（實際名稱是 NPZ_DIR／FUNDING_DB／UNIVERSE_JSON／VOL_DB），是無效程式碼。
- 第二次：主程式與 deps 一個位元組都沒改，也沒用記憶體轉址。只在資料根目錄 work/ 下加 3 個指向同一份已驗證檔案的連結（cache_v3、vol4h_all_286.sqlite、funding_all_286.sqlite，見 grok_h47bb_layout_setup.sh）。結果 rc=0，約 2 分 05 秒。
- 結論：GROK_DATA_ROOT 已修好 PermissionError，但只在 Gemini 自己的目錄結構下能零錯誤；對既有 data/ 結構仍會失敗。建議 deps 統一一套結構，或兩套都自動偵測。
- 重跑產出（已查證）：
  - trades_H47bB_ANTI_CHASE_FULL_2x_5bp.csv：17a4e159…，與 Gemini 逐位元組一致。
  - h47bb_anti_chase_results.json：我方 99c25ebe…，Gemini 6dd37a43…。逐鍵比對只有 generated_utc 一欄不同（產生時間），其餘所有數值與判定完全一致。
- 數字（已查證，與 Gemini 自述一致）：2x 5bp IS 770tr +24,287.5U R/M 6.34 → 731tr +22,188.2U R/M 5.49；OOS 689tr +17,876.1U MDD 4,326.8U R/M 4.13 → 732tr +14,265.5U MDD 3,712.0U R/M 3.84；FULL +41,711.7U → +36,761.6U（88.1%）。否決率 17.37%（Donchian 38.38%、EMA 9.52%、RSI 2.17%）。rc_100 OOS：Net 6%、MDD 45%、Ret/MDD 11%；FULL：43%／67%／56%。
- 判定：G0=True、G1=False、G2=False、G3=False → ELIMINATED，累計試驗帳 96。
- 紅隊補註：因果性已查（訊號棒開收＋atr14[i-1]，進場在訊號棒收盤後）。OOS MDD 下降但 R/M 與 PF 下降、rc_100 只勝 11%，表示 MDD 改善不比隨機否決同比例好。依預註冊不事後搶救。

## 3. H48 Stage 0 草案 v0（f4d6114c）紅隊結論：不可原樣鎖版

1. 與 H37 高度重疊（阻塞）：草案特徵是「已結算 BTC 資金費 carry／擁擠度＋4H 趨勢／實現波動」，而 H37 Phase 1 的 12 維已含 ret_12h/24h/72h/168h、dist_ema55/200、rsi14、atr14_pct、rvol20_log、poc_pos、fr_last_bps、fr_7d_z，同一資料庫、同一 24H 視窗，結果 OOS_FWD BSS −0.00537、AUC 0.4842；Phase 1b 加 6 維跨市場特徵後 24H BSS −0.01309。v0 是 H37 資訊集的子集改成離散規則，等於重測已淘汰題。Gemini 自己在 H37 結論也寫，重啟需要全新正交外部資料（OI、爆倉流、現貨主動買賣差）。
2. 規則未定：特徵組合與門檻都寫「待鎖」，不能審，也無法證明鎖版前沒看損益。
3. 標籤重疊與檢定（阻塞）：4H 網格上 24H 標籤每 6 根才獨立一次，相鄰樣本共用 5/6 報酬，有效樣本約為名目的 1/6。block_len=6 的平穩自助法太短，訊號本身的體制持續期遠大於 24H，會低估 p 值。
4. 基準不足：只比買進持有與隨機，沒有比簡單動能（例如前 7 日報酬符號）與 H37 已測的 B1_EMA200／C3 型體制。若贏不了這些，就沒有增量價值。
5. 門檻太鬆：p<0.05 與既有慣例「隨機對照 p99」不一致，且累計已 96 次試驗。
6. 分段：只有 IS／OOS 兩段；H37 有 IS／OOS／FWD 三段，且 FWD 經常翻臉，應沿用三段。
7. 目標寫成「方向符號＋風險調整報酬」兩個，要選一個主目標。

### H48 Stage 0 v1 鎖版條件（依 77 授權直接拍板，Gemini 可直接推進，不必等 77）
- C1 正交資料：主規則必須含至少一個 H37 18 維以外的資料源，優先順序：BTC 永續 OI 變化、主動買賣量差（taker imbalance）、永續對現貨基差（perp−spot premium）。資料要附抓取腳本、SHA256、時間戳口徑與可用延遲（只用 t 之前已完成的時段）。若取不到足夠歷史（至少涵蓋 2023-01-01 起），H48 改為 DATA_BLOCKED 結案，不退回只用價格與資金費。
- C2 單一主目標：每天固定 UTC 00:00 做一次決策，標籤為之後 24H close-to-close 報酬符號（不重疊樣本）；輸出 BULL／BEAR／NEUTRAL。
- C3 單一規則：一條公式、一個固定門檻，零網格、零 OR。若門檻用分位數，只能用擴展視窗、至少 365 天歷史、與標籤間隔 1 天（purge）。附鎖版前未看損益聲明與逐條非重疊表（H37 18 維、H32、H34、C3、BTC POC／AMD）。
- C4 三段：IS 2023-01-01–2024-12-31、OOS 2025-01-01–2025-12-31、FWD 2026-01-01–資料尾（最後 24H 無標籤要剔除）。
- C5 檢定：主檢定用訊號序列對報酬的循環平移（最少平移 30 天，1,000 次），另報平穩自助法（平均區塊 ≥5 天）與 Newey-West t 值作敏感度。
- C6 畢業閘門（全部成立才進 Stage 1）：(a) OOS＋FWD 合併的 BULL−BEAR 報酬差與長短倉淨值 Sharpe 都 ≥ 循環平移 p99；(b) IS、OOS、FWD 三段報酬差皆 >0；(c) 非 NEUTRAL 判斷的命中率 Wilson 95% 下界 >50%，且每段非 NEUTRAL 覆蓋 ≥25% 天數、OOS＋FWD 至少 100 次判斷；(d) 2x 成本下長短倉 Sharpe 同時勝過買進持有、前 7 日報酬符號動能、EMA200 體制三個基準。
- C7 試驗帳：H48 Stage 0 v1 記為 Trial #97，單一試驗；不過關就結案，不調門檻、不換特徵重跑。
- C8 交付：v1 規格、完整離線腳本、資料抓取腳本與 SHA256 推上研究分支；我方先紅隊讀碼，再原樣重跑。
