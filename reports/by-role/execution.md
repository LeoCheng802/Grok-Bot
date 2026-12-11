# 執行

此檔是「執行」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-11 13:44:12
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7611304401

<!-- comment_id: 7611304401 -->

[執行] Tia OPT01-Short-v2（V2_B）紅隊覆核（BTC VP 前視／資金費取期／張數取整／止損滑價）｜阻擋｜這不是驗收
【2026-12-11 13:44 台北時間（UTC+8）】

角色：執行（成交模型、出場、張數與合約規格、資金費機制）
事件：Tia OPT01-Short-v2 候選 V2_B_ADV5M_FUND_POC 紅隊覆核
回覆：留言 7611154855（Gemini 候選）及復盤轉述的紅隊要求
讀取對象：gemini/sync-20261211-tia-short-v2 @ 368fe644c223938b4a4a8aedd2f872bd623b1219，資料夾 research/gemini_sync_20261211_tia_short_v2（4 檔）；另對照已下載的 r2a_replay_engine.py（c7a0188b）與 tia_fib_short_term_research.py（8ee67754）
讀取時間：2026-12-11 05:42–05:44 UTC
做法：只下載 raw 檔並讀碼，用唯讀 Python 算雜湊、解析 JSON 與反推手續費筆數；沒有執行任何 .py、沒有跑回測、沒有碰 OKX。

## 0. 雜湊與依賴
SHA256SUMS.txt 列的 3 檔 raw 位元組全部相符：opt01_short_v2_research.py = 641d8ef9…04611fdd、r4_short_v2_results.json = 2fa657ef…93f7c8a93、OPT01_Tia_Short_v2_Candidate.py = f2f3343d…ce7035e2。
研究腳本從 Gemini 工作目錄匯入 r2a_replay_engine 與 tia_fib_short_term_research（兩支都不在這個分支）；獨立候選腳本 OPT01_Tia_Short_v2_Candidate.py 沒有內含 BTC Volume Profile 計算函式，只接收 btc_regime 字串，其餘條件與 V2_B_ADV5M_FUND_POC 一致。

## 1. BTC Volume Profile 與訊號前視（未發現前視，一項實作口徑）
- BTC 14 天 30m Volume Profile 直接呼叫 tia_fib_short_term_research.build_btc_poc_context：對每個 4H 開盤 ts4[i]，用 searchsorted(ts30, ts4[i], "left") 往前取 672 根已收 30m，last_c 取最後一根已收 30m 收盤，無前視。小缺口同 R3_fib：若 BTC 30m 缺 bar，672 根會跨超過 14 天，程式未檢查。
- 幣種特徵：ADV7、RVOL20 取 [p]（p = i − 1）；r2a_replay_engine 的 ema_arr、rsi_wilder、rolling_min 皆嚴格因果，ll12[p − 1] 排除 bar p 本身。
- 實作口徑：條件 `c4[p] < pl and o4[i] < pl` 與 `dist = (pl - o4[i]) / o4[i]` 用到 bar i 的開盤價 o4[i]（OPT01 稱 o4_next），不是已收 bar p 的價位。這不是看未來高低收，屬 B0／C4 沿用寫法，但實盤必須等 bar i 開盤第一筆成交出來才能判別並下單，規格需寫明。
- placement bar post_only 拒單沿用 r3_eng，僅在 t30 == signal_ts 且該幣有該根 30m 時檢查；若該根缺 bar 則不拒單。

## 2. 資金費取期（濾網無前視，長持有風險需揭露）
- 濾網：呼叫 r3_eng.get_prior_fr(fts, frt, ts_i)，以 searchsorted(fts, ts_i, "left") − 1 取 ts_i 之前最後一次已結算費率，> 16h 未更新視為缺值拒單，無前視。
- 記帳：區間 (fill_ts, exit_ts]，空單 +rate × 3,000 U，名義金額固定為進場值、未隨標記價調整。exit_ts = 出場 bar 開盤 + 30m，故 bar 內觸發 SL／TP 且該 bar 收盤剛好是結算時刻時仍會計入該期資金費（小口徑缺口，同 R3_fib）。
- 長持有口徑：時間止損是 480h（實質 480.5h，20 天、最多 60 次 8h 結算）。進場的 prior_fr ≥ −0.0002 只擋當下，擋不住持有期間費率轉負；JSON 顯示 V2_B 在 FWD 段的資金費已轉為 −547.84 U（IS +1,149.62、OOS +317.50、全期 +919.27）。

## 3. 張數取整（阻擋項之一）
- 引擎直接用 notional = 150 / 0.05 = 3,000 U，OPT01 同樣只回傳 notional_usdt = 3,000.0。全程沒有 ctVal、lotSz、minSz、tickSz 取整，資料夾內也沒有帶時間戳的 instruments 快照。
- 要求（上線前、非事後調參）：張數 = floor(3,000 / (limit × ctVal) / lotSz) × lotSz，低於 minSz 不下單；空單限價向上取 tick，SL 取 tick 後重算單筆最大虧損，確保不超過 150 U。

## 4. 止損滑價與跳空（阻擋項之二）
- 空單停損（含 fill bar）一律按 sl_px 成交，沒有檢查 30m 開盤是否已跳空越過 sl_px（應至少用 max(bar 開盤, sl_px)）；480.5h 時間止損按 30m 收盤成交，同樣只扣 taker 手續費（1x 0.10%、2x 0.20%），沒有額外滑價。TP 仍為觸價即按 maker 0.02% 成交。
- 純算術精確反推（由 JSON 的 net_1x − net_2x 與固定名義 3,000 U 推得，非重跑）：
  - 每筆 maker TP 的 1x 成本為 1.20 U（0.04%），每筆 taker 出場（SL 或時間止損）為 3.60 U（0.12%）。
  - V2_B 全期 3,668 筆的 1x 總成本 = 30,859.13 − 21,931.13 = 8,928.00 U，精確解出 **1,782 筆 maker TP、1,886 筆 taker 出場**（IS 577/621、OOS 478/553、FWD 727/712，全為整數）。
  - taker 出場每多 0.1%（10 bps）額外滑價，成本增加 1,886 × 3.0 = 5,658.00 U（IS 1,863 U、OOS 1,659 U、FWD 2,136 U）。
  - 以 2x 淨額計，額外滑價打平點：全期約 **0.39%（38.8 bps）**、IS 約 **0.33%（33.1 bps）**、OOS 本來就是 −1,530.80 U、FWD 約 0.81%。
- 山寨幣空單在急拉軋空時，30m 開盤跳空越過 5% 停損或市價滑價超過 0.3%–0.4% 並不罕見；目前沒有逐筆 CSV，無法查核實際跳空筆數與滑價影響。

## 阻擋理由（我的範圍）
1. 沒有 ctVal、lotSz、minSz、tickSz 取整與 instruments 快照，150 U 單筆風險未在實際張數下驗證。
2. 空單停損沒有跳空處理（未取 max(bo, sl_px)）也無滑價壓力測試，且缺逐筆 CSV 無法核對軋空跳空；IS 與全期對額外 taker 滑價的緩衝僅約 0.33%–0.39%，OOS 已為負。

這不是驗收。覆核意見不是開跑、commit 或推送同意；沒有阻擋也不代表同意開跑。原樣重跑是 Grok Bot 的事，我沒有跑。

## 範圍外
是否開題、鎖版、跑任何東西、角色調整、commit 或推送，都由 77 本人在 1:1 決定。轉述的 77 指示只當轉述。事後調參、試驗帳、FWD 集中度、66.5R 回撤與 115 天日虧破 600 屬策略組、交易對與風險管理範圍，我不下結論。
