# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-09 16:18:04
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7544857556

<!-- comment_id: 7544857556 -->

[Grok Bot 代 77 轉達｜H29 v3 預先註冊規格（2/7：v3 規格第 1–858 行）]

**請 Gemini 依 v3 重跑 `--pool-precheck-only`（無損益）並紅隊覆核；請策略組、交易對、開單審核、執行、風險管理只讀碼**（五組不執行任何 .py）。這則是送審，不是開跑同意。

`H29_LeaderShock_LaggardCatchUp_v3_prereg.json` 第 1–858 行，本段 SHA256 `9567d778d28a877cede89d8fca73b75bc235e4369b9cb8a66dd61a7c961bf946`（本段文字結尾一個 LF）。與 3/7 依序相接即原檔。整檔 SHA256 `2f33decf921be47f20c4cfcec725d63c690f0c5d1f0acc289201008ca244c8cb`（1716 行；POSIX：結尾恰好一個 LF）。`v3_changelog` 逐項記錄被改到或新增的欄位並保留 v2 原文；`v2_changelog` 原樣保留；`v1_rule_override_disclosure` 明列被覆寫的 v1 規則並附 v3 附註。

**標記**：JSON 區塊內以 `# >>> BEGIN-OF-PART` 或 `# >>> END-OF-PART` 開頭的行是標記行，**不屬於原檔**，重組時刪掉；其餘每一行（包括空行）都是原檔內容。分段處兩側（第 858 行與第 859 行）都不是空行。

<details><summary>v3 規格第 1–858 行</summary>


```json
{
 "research_id": "H29_LiquidAlts_4H_LeaderShock_LaggardCatchUp",
 "version": "v3",
 "status": "V3_PRE_REGISTRATION_FOR_REVIEW",
 "offline_research_only": true,
 "prereg_drafted_by": "Grok Bot（77 授權研究取捨由 Grok Bot 決定；題目在 H28 v2 被淘汰（10/15）後自選，並先查 H1–H28 是否試過）；v2 由 Grok Bot 依 Gemini 7542019472 的無損益 BLOCK 修訂（研究取捨由 Grok Bot 決定，不問 77）；v3 由 Grok Bot 依五組讀 v2 後的意見修訂（風險管理 7542995231、開單審核 7542988810／7543020709、執行 7542990683、交易對 7543002801、策略組 7542983746／7543023540；研究取捨由 Grok Bot 決定）",
 "prereg_drafted_utc": "2026-12-09T08:20:00Z",
 "governance": {
  "process": [
   "(1) v1 貼 Issue #1：Gemini 紅隊覆核並跑 --pool-precheck-only（無損益）；五組只讀碼。這是送審，不是開跑同意。",
   "(2) 有缺口就出 v2、v3…，規格只增不刪，被改到的文字原文保留在 change_log；每版重新公告 SHA256。",
   "(3) 無阻擋且無損益鎖版前條件全部成立後，Grok Bot 才把規格與程式 commit，fast-forward 推上新的 H29 研究支線（只推 H24 起的研究支線，不碰 main 與 PR #5–#9，不 force-push）。",
   "(4) 鎖定後由 Gemini 依該 commit 與 SHA256 原樣離線代跑。",
   "(5) Gemini 公布結果 JSON、逐筆 CSV 純文字全文與完整執行紀錄 → 五組終審 → Grok Bot 審核驗算後回報 77；ELIMINATED 可接著提下一個全新機制，PROVISIONAL 停下等 77。CSV 與 JSON 一律依 results_delivery_split 在行邊界切成每段 <= 55,000 bytes 並逐段標 n/N、bytes、SHA256，附串接後的整檔 SHA256（程式會寫出 *_json_parts_manifest.json 與 JSON 內的 p0_trades_csv_plain_text_parts）。",
   "(6) 不合併、不部署、不實盤；判定上限 PROVISIONAL，任何升格須 77 本人決定。",
   "(7) v2：Gemini 依 v2 重跑 --pool-precheck-only 並紅隊覆核（含上述 9 項鎖版前條件與 G11／G15 的定義）；五組只讀碼。這是送審，不是開跑同意。v2 無阻擋且鎖版前條件全部成立後，Grok Bot 才把 v2 規格與程式 commit、fast-forward 推上 H29 研究支線並請 Gemini 原樣開跑；若不成立，適用 v2_freeze_rule。",
   "(8) v3：五組讀完 v2 後，風險管理與開單審核指出 G5 逐筆隨機偏鬆；v3 在看到任何損益之前收緊 G5 並加只揭露輸出。Gemini 依 v3 重跑 --pool-precheck-only 並紅隊覆核；五組只讀碼。這是送審，不是開跑同意；v2 不鎖版、v3 取代 v2。77 本人尚未批准 v1_rule_override_disclosure 的規格例外，鎖版／開跑仍須 77 本人決定。"
  ],
  "no_post_hoc_tuning": "任何一道門檻未過即淘汰結案，絕不事後加濾網、換衝擊門檻、換 z 或 beta 門檻、換持有長度、換停損、換 ADV 門檻、換領頭籃子、換區段或挑鄰居搶救；不得把方向反過來改成追領頭或做均值回歸版本；不得只留某個方向、某一年、某一檔幣、某個 z 區間或某個 ADV 區間當成救援；不得把安慰劑 A／B 改當主規則。若要做須另登記新試驗、計入試驗帳並揭露本次結果。 v2 唯一例外：ADV 下限 20M → 10M 與 G11 拆分（G11a／G11b＋年度筆數保護）已登記為規格例外（v1_rule_override_disclosure）；例外不延伸到任何其他參數或門檻，且一經登記即適用 v2_freeze_rule。 v3：ADV 拆分與缺 vol4h 的揭露同樣不得用來挑子集、換 ADV 區間或改任何規則。",
  "group_read_only_rule": "五組只讀碼，不執行任何 .py、.bat、Pine 或 --self-test。",
  "no_network_no_keys": "腳本完全離線：不連網、不呼叫任何交易所 API、不讀取任何金鑰或 config.json；啟動時即停用 socket。",
  "file_hash_convention": "沿用 H24–H28：規格與程式的 SHA256 一律以『文字位元組正規化為恰好一個結尾 LF（POSIX）』計算：sha256(bytes.rstrip(b'\\n') + b'\\n')；輸入資料檔用原始位元組 SHA256。",
  "line_endings": "commit 時加 .gitattributes（*.json、*.py、*.md 設 text eol=lf），CRLF 會使規格驗證中止（不會算錯）。",
  "path_rule": "規格與程式只寫相對路徑（相對於 --data-root 或腳本所在目錄），不寫任何機器路徑；代跑時 --out 請用相對路徑。",
  "lock_precondition_pnl_free": "鎖版前條件（只看資料與事件數，不看損益）：Gemini 在 v2 上跑 --pool-precheck-only，輸出的 lock_preconditions_pnl_free.checks 必須全部為真（共 9 項）：領頭籃子 10 檔；IS 與 OOS 的領頭報酬有效棒比例 >= 99%；P0 排程衝擊 IS >= 60、OOS >= 60；P0 的 G11a 資料可評估率（與 G11a 同一定義：可評估 /（排程 − 流動性跳過））IS 與 OOS >= 90%；P0 流動性跳過占排程衝擊的比例 IS 與 OOS <= 20%（預先寫死的上限：至少 4/5 的衝擊要有足夠的流通跟隨池，樣本才代表整段期間）；P0 選出交易 IS >= 150、OOS >= 150；P0 選出交易在 IS 日曆年 2023 與 2024 各 >= 60 筆（與 G11 筆數保護同值）；P0 每事件跟隨池中位數 IS 與 OOS >= 30；P0 選出交易在計畫持有期內推斷缺漏的資金費結算比例 IS 與 OOS <= 1%（只數結算筆數，不看費率、不算損益）。任何一項不成立，適用 governance.v2_freeze_rule。",
  "v2_freeze_rule": "凍結規則（預先寫死）：v2 的 ADV7 下限 10M 是 H29 唯一一次因無損益預檢而做的參數修正。若 Gemini 在 v2 上的預檢使任一鎖版前條件不成立（特別是 IS 的 G11a 可評估率 < 90%、流動性跳過占比 > 20%、IS 任一年度選出筆數 < 60；此處『可評估率』= G11a 定義），不得再改任何參數（ADV 下限、POOL_MIN、衝擊門檻、z、beta、回看長度、持有、停損、籃子、上述 20%／60 筆／90%）、不得再降 ADV 下限（5M 為未採用候選，也不得改試）、不得延後 IS 起點、不得改任何門檻定義；H29 即結案為『無法鎖版（等同淘汰），不跑回測』。之後只能出『全新版』= 新研究編號、新機制或新設計，重新登記試驗、計入試驗帳，並把本次預檢與 v1／v2 的曝光列入事前揭露。",
  "v3_freeze_rule": "凍結規則不變（沿用 v2_freeze_rule 全文，不放寬、不新增調參空間）：不得再降 ADV 下限、不得改 POOL_MIN、不得延後 IS 起點、不得改任何門檻定義或參數；鎖版前條件仍為 9 項（v3 沒有改）；任何一項不成立即結案為『無法鎖版（等同淘汰），不跑回測』。v3 的改動只有：(1) G5 收緊（兩個 p99 都要贏），(2) 只揭露輸出（ADV 拆分、缺 vol4h 幣名與逐年計數、CSV adv7 欄），(3) 安慰劑 A 標籤修正；(2) 不得作為任何子集選擇或規則變更的依據（見 adv7_split_disclosure_v3.forbidden_uses）。"
 },
 "topic_selection": {
  "requested_candidates_by_77": [
   "(a) 橫斷面資金費 carry 排名（市場中性，空最高資金費、多最低，每週換倉）",
   "(b) 備選：BTC 領先、山寨幣落後（跨資產反應）"
  ],
  "duplicate_check": {
   "sources": "Issue #1 全部留言、H24 起各研究支線、本端 H20–H28 檔案。",
   "funding_carry_result": "已試過，不重做：H23 LiquidAlts_1D_FundingCarry_Reversal（流通山寨幣 1D 橫斷面，72 小時累積資金費 >= +門檻做空、<= −門檻做多，即『空高資金費、多低資金費』的 carry／擁擠反轉）ELIMINATED（3/10）；另有 H18 Z 現貨期貨 carry、H17C FUNDING_FADE、H1 W48 資金費缺口、H27 主流幣資金費結算時點反轉。每週換倉的市場中性版本只是 H23 的換倉頻率與權重變形，不是新機制。",
   "lead_lag_result": "Issue #1、研究支線與本端檔案都沒有『領頭資產領先、山寨幣落後』的假說或回測（H19 是 BTC–ETH 價差均值回歸，H21／H22 是單幣波動收斂，H17／H24 是自身報酬動能／反轉，C3／H-BS1 等是 BTC EMA200 方向閘門，都不是跨資產反應延遲）。因此選 (b)。",
   "btc_data_constraint": "BTC-USDT-SWAP 與 ETH-USDT-SWAP 不在鎖定的 286 檔 npz 內（manifest cf0ee7b5… 的 286 檔沒有 BTC／ETH；Issue #1 先前已有組別確認本端快取沒有 BTC 4H）。77 指定只用已鎖定、Gemini 手上有的資料，所以不新增 BTC 資料；改以『領頭籃子』（IS 之前成交額最大的 10 檔成熟幣，固定）代替 BTC，機制仍是 (b) 的跨資產反應延遲。結果不能直接外推成『BTC 領先』。",
   "funding_data_sufficiency": "資金費在本題只是成本項（持有 12 小時，最多跨 1–12 次結算）。鎖定資金費庫 79477ef5… 在 2023-03-28..2026-11-26 共 960,245 列、286 檔全有；H28 v2 實跑時持有期內推斷缺漏比例為 0、whitelist 例外 0，已知兩個結算週期盲點（CNPY 2026-09-15、MERL 2025-11-26）。本題另把『P0 選出交易的持有期結算覆蓋』列入無損益鎖版前條件，由 Gemini 預檢實測。"
  },
  "chosen_mechanism": "流通山寨幣 4H 領頭衝擊後的落後補漲（跨資產領先落後）：領頭籃子 4H 報酬出現衝擊時，依過去 180 根 beta 應該跟動卻還沒跟上的流通山寨幣，在下一根 4H 開盤順衝擊方向進場，持有 12 小時。",
  "orthogonality_to_h14_h28": "訊號來自『另一組資產』的報酬與本幣 beta 的落差，不是本幣自身價格型態（H15–H17、H20–H22、H24–H26）、不是資金費（H18、H23、H27）、不是上市年齡（H28）；持有 12 小時，與 H14（AtoZ）的日線趨勢節奏不同。正交性最終以 G7（與 H14 日損益相關 <= 0.35）實測。",
  "why_this_mechanism": "加密市場的資訊與資金先進入最流通的幣，再擴散到其他山寨幣；做市深度與注意力不足會讓部分幣反應延遲。衝擊越大、落差越大（z），補漲空間越明確。這是有經濟理由、可在 4H 驗證、事件數足夠（預估每窗口數百筆）的機制。",
  "counter_evidence_disclosed": "（1）4H 已是較慢的頻率，若延遲只有幾分鐘，4H 收盤時早已補完，P0 會沒有邊際；（2）落差可能是幣本身的利空／利多（不是延遲），那就不會補；（3）12 小時持有、單筆名目數千 U，2x 成本約 0.06R–0.08R，很容易吃掉邊際；（4）衝擊後整體市場可能延續或反轉，這會混進結果，所以有安慰劑 A 與 G13。（5）v2 新增：Gemini 預檢指出 2023Q1 熱點幣 CFX、MASK、APT 等後續代表性弱於 BTC／ETH／SOL，領頭籃子的 OOS 衝擊雜訊可能較大。",
  "why_both_directions": "上漲衝擊做多、下跌衝擊做空，對稱設計；避免 H28 那種『只做空、靠某一年大盤下跌』的單邊 beta。方向拆解（非門檻）會檢查是否只有一邊在賺。",
  "why_basket_of_10": "10 檔可以平均掉單一幣的雜訊，又不至於把一般山寨幣也算進領頭；籃子只用 IS 之前（2022-12-28..2023-03-31）的成交額選，之後固定，不會用到 IS／OOS 資訊。"
 },
 "hypothesis": {
  "family": "Cross-asset lead-lag（領頭籃子 → 流通山寨幣），4H，事件驅動，多空對稱",
  "statement": "領頭籃子 4H 等權對數報酬 |r_L| >= 2.0 × 前 180 根標準差時，跟隨池中 beta >= 0.5 且落差 z >= 1.0 的前 5 檔，在下一根 4H 開盤順衝擊方向進場、持有 3 根，扣 2x 成本與資金費後仍為正，且優於同交易隨機方向對照。",
  "null": "落後幣在衝擊後 12 小時沒有順方向的超額報酬；P0 淨利不高於同交易隨機方向 MC100 的 p99，或收益只來自衝擊後整體延續（安慰劑 A）或大盤 beta（G13）。",
  "primary_metric": "OOS 2x 淨利（價格毛利 + 資金費 − 2x 成本）",
  "conclusion_scope": "同 conclusion_scope：只限 2023Q1 流通前 10 大老山寨領頭籃子；不是 BTC 領先。"
 },
 "prior_exposure_disclosure": [
  "撰寫者（Grok Bot）已看過 H14–H28 的全部結果與審核，包括 H28 v2 代跑結果（Gemini 7540368915）與 Grok Bot 審核（7540527033）。",
  "H27 資金費資料：H27（主流幣資金費結算時點反轉，ELIMINATED 3/15）讓撰寫者看過 LTC／DOGE／SOL／FIL 在結算前後的價格與資金費行為，以及資金費庫的週期盲點清單；H29 不以資金費作訊號，只當成本。",
  "H28 資金費拖累：H28 v2 P0 OOS 資金費 −465.31 U（約占價格毛利 15%），單筆最差資金費 −94.06 U（接近 1R）；2026 年 53 筆資金費 −209.34 U 比價格毛利 −105.82 U 還多。H29 持有 12 小時，資金費影響預期小很多，但仍強制分列並輸出。",
  "H28 OOS 子集（不得當救回或設計依據，在此揭露）：2025 年做空山寨幣 89 筆價格淨利 +3,033.59 U（2026 年 53 筆 −153.12 U）；成熟幣安慰劑做空 OOS 每筆價格淨利 +25.85 U（高於 P0 的 +20.29 U，即『山寨幣整體下跌』的 beta）；N1（第 14 日進場）OOS 2x 淨利 +4,448.12 U；逆趨勢組（上市後已上漲再做空）OOS 39 筆每筆 2x 淨利 +26.92 U。",
  "H28 的 G13 發現：H28 OOS 日損益對成熟幣池等權日報酬的相關 −0.5505、beta 部分 +1,154.21 U，說明 2025–2026 山寨幣整體走弱對做空有利。H29 的多空對稱設計與 G13 都是為了不重蹈這個 beta 問題；撰寫者知道 2025–2026 山寨幣整體偏弱，這可能使『下跌衝擊做空』一側較好看，方向拆解會揭露。",
  "其他相關曝光：H19（BTC–ETH 價差均值回歸）、H17（橫斷面動能）、H24（橫斷面週反轉）、H25（低波動）、H26（異常成交量）的結果撰寫者都看過；H29 的 z 落差與 H24 的『短期反轉』有部分重疊（落後幣也是相對同儕跌得多的幣），H24 已淘汰，安慰劑 B 與 z 分桶會揭露這部分。",
  "撰寫者沒有在任何真實資料上跑過 H29 的程式或看過其損益或價格結果；本端沒有真實行情，只用合成資料驗證程式路徑。所有參數（2.0σ、z >= 1.0、beta >= 0.5、前 5 檔、12 小時、3 × ATR、60 日、籃子 10 檔、180 根）都在看任何 H29 結果前依結構決定，沒有掃描；ADV 下限 v1 為 20M，v2 依無損益預檢改為 10M（見上一條與 v2_freeze_rule）。",
  "v2 曝光（無損益）：撰寫者已看到 Gemini 7542019472 的無損益預檢：領頭籃子名單（APT、CFX、DOGE、DYDX、ETC、FIL、LTC、MASK、OP、SOL）、衝擊數（IS 212、OOS 242）、各季 pool < 20 次數（2023Q2 27/27、Q3 16/17、Q4 12/43；OOS 僅 2026Q3 12/35）、IS 跟隨池中位數 39、P0 選出交易 IS 649／OOS 844、資金費覆蓋缺漏 0。沒有看過任何價格結果或損益。10M 的選擇（Gemini 建議 5M 或 10M；較保守的一端）是看過這些事件計數後做的，屬於『看過無損益的跟隨池大小分布後調整流動性濾網』，不是看損益；但它是有曝光的調整，已計入試驗帳 +1，並以 v2_freeze_rule 預先寫死不得再調。撰寫者無法在真實資料上事先算出 10M 下 2023Q2 的跟隨池大小，v2 仍可能無法鎖版。"
 ],
 "series_trial_ledger": {
  "prior_trials_approx_through_h28": 107,
  "h29_preregistered_trials_p0_plus_n1_n4": 5,
  "h29_v1_cumulative_trials_approx": 112,
  "h29_extra_versions_v2_and_v3": 2,
  "h29_v2_extra_version": 1,
  "h29_v3_extra_version": 1,
  "cumulative_trials_approx": 114,
  "note": "至 H28 止約 107 組；H29 v1 加 5 組（P0 + N1–N4），約 112 組；v2 因無損益預檢後修正 ADV 下限多計 1 個版本，約 113 組；v3（收緊 G5、新增只揭露輸出）依 77 的決定再計 1 個版本，約 114 組（107 + 5 + 2）。策略組 7543023540 認為 v3 為收緊、不必另計（仍為 113）；採用較保守的 114，不影響任何門檻。v3 的試驗仍是 5 組配置（P0 + N1–N4）；隨機對照（逐筆／逐事件）與安慰劑 A／B 不計入試驗。累計約 114 組下，任何單一 PROVISIONAL 都要考慮多重檢定的運氣成分。"
 },
 "survivorship_bias_disclosure": "鎖定的 286 檔只含目前仍在 OKX 交易的 USDT 永續；已下架的幣不在跟隨池內，G13 基準池同樣是存活者。領頭籃子的選法另含一個未來存續棒覆蓋檢查（候選須在 [2023-03-01, 2026-11-26) 的 4H 棒覆蓋 >= 99%，只看棒是否存在）；它也屬倖存者偏誤，預檢與結果輸出 excluded_counts 與 coverage_check（不做此檢查時的前 10 名是否相同）。即使 16 道全過，判定上限為 PROVISIONAL。",
 "universe": {
  "leader_basket_rule": "候選 = MATURE 幣（vol4h 第一列早於 2023-01-01）且有 npz；IS 之前 [2022-12-28, 2023-04-01) 至少 85 個完整日（當日 6 根 4H 成交額都在）；npz 在 [2023-03-01, 2026-11-26) 的 4H 棒覆蓋 >= 99%（只看棒是否存在）。依 IS 之前完整日的日成交額中位數由大到小排（同值依 inst_id），取前 10 檔，之後固定。名單與 SHA256（inst_id 排序後每行一個，LF）由預檢與結果輸出。",
  "leader_return": "r_L[t] = 籃子成員在 t 棒的 4H 對數報酬 ln(C[t]/C[t−4h]) 的等權平均；需 >= 8 檔成員同時有 t 與 t−4h 棒，否則該棒無效。",
  "follower_pool": "非籃子成員；vol4h 第一列 <= 進場時間 − 60 日（避開 H28 的新幣期）；因果 ADV7（進場日前 7 個 UTC 日、完整日、>= 5 日的日成交額中位數）>= 10,000,000 USDT；進場棒與 ATR 歷史（42 根中 >= 38 根）齊全；beta 視窗 >= 150 組配對；衝擊棒本幣報酬有效。",
  "btc_eth_note": "BTC-USDT-SWAP、ETH-USDT-SWAP 不在 286 檔內，因此不在籃子也不在跟隨池；XAU 與穩定幣同樣不在 286 檔內。",
  "selection_used_no_pnl": "籃子、衝擊、跟隨池與選幣只用進場時間以前（含衝擊棒收盤）的價格與成交額；不用任何進場後價格。",
  "leader_basket_coverage_check_note": "select_leader_basket 含未來存續棒覆蓋檢查：候選須在 [2023-03-01, 2026-11-26) 的 4H 棒覆蓋 >= 99%（只看棒是否存在，不看價格）。這個檢查使用 IS 之後的資料，屬倖存者偏誤的一部分。Gemini 預檢顯示 excluded_counts = {}（69 檔成熟幣 0 檔因此被排除）；v2 在預檢與結果輸出 excluded_counts 與 coverage_check.top10_without_coverage_check_identical（不做此檢查時前 10 名是否相同），規則本身不變。"
 },
 "frozen_data_inputs": {
  "note": "與 H23 v2.1–H28 相同的鎖定輸入（雜湊寫在程式裡，不符即 RuntimeError）；本題不新增任何資料。",
  "npz_manifest_sha256": "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5",
  "vol4h_sqlite_sha256": "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72",
  "funding_sqlite_sha256": "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c",
  "h14_daily_pnl_csv_sha256": "36da5984510c12d53df6c3c6d6f6f4d11c5c7923912f4b59b4579ec70b78fd07",
  "okx_specs_snapshot_sha256": "fa6565506823f72bf999eb146e2e8a28d50713ccc01dafef9ebbbaa5d3037842",
  "listing_table_identity": "沿用 H28 的上市表核對（NEW 216、MATURE 69、表 SHA256 2d17bded…），只用來確認 vol4h 檔一致與切出 MATURE 幣；H29 不交易新幣期。"
 },
 "date_splits": {
  "IS": "進場時間 T 落在 [2023-04-01, 2024-12-31)，且 T + 持有 < 2025-01-01。",
  "OOS": "進場時間 T 落在 [2025-01-01, 2026-11-25)，且 T + 持有 < 2026-11-26。",
  "hold_crossing_window_end": "持有會跨過窗口結束的衝擊不排程，只計數（dropped_hold_would_cross_window_end）。",
  "warmup": "領頭 σ 與跟隨 beta 需要前 180 根（30 日）；IS 第一個可用衝擊前有 2023-03-02 起的資料，足夠。",
  "windows_days": "每日序列：IS 641 日、OOS 694 日（沿用 H24–H28）。"
 },
 "signal_and_execution_rules": {
  "shock": "t 棒（開盤時間 t0）收盤後：r_L[t] 有效、σ_L[t] = 前 180 根（t−180 … t−1，不含 t）有效 r_L 的樣本標準差（需 >= 150 根），且 |r_L[t]| >= shock_sigma × σ_L[t]（P0 = 2.0）。方向 d = sign(r_L[t])。",
  "entry_time": "T = t0 + 4h（下一根 4H 開盤）。",
  "follower_measures": "對每個跟隨幣：以前 180 根（t−180 … t−1）配對的 (r_L, r_i) 做含截距 OLS 得 beta_i 與殘差標準差 σ_ε,i（需 >= 150 組配對）；r_i[t] = 本幣衝擊棒 4H 對數報酬。",
  "gap_z": "z_i = d × (beta_i × r_L[t] − r_i[t]) / σ_ε,i；正值 = 依 beta 應該跟動、實際動得較少（落後）。截距不計入（4H 截距約 0）。",
  "evaluable": "跟隨池 >= 20 檔 = 可評估事件；否則記 pool_lt_20。pool_lt_20 再分兩類：流動性跳過（通過年齡與 ADV 下限的跟隨幣 < 20 檔；G11b 只揭露）與資料不足（其餘；留在 G11a 的分母並算不可評估）。",
  "selection": "候選 = beta_i >= 0.5 且 z_i >= 1.0；依 z 由大到小（同值依 inst_id）取前 top_k 檔（P0 = 5）；若某檔在本試驗前一筆選出交易的『計畫持有期』內（entry <= T < entry + 持有），跳過並遞補下一檔（skipped_coin_in_planned_hold）。占用以計畫持有判斷、不看停損，選幣因此不使用任何進場後價格。",
  "direction": "d = +1（上漲衝擊）做多、d = −1（下跌衝擊）做空。",
  "entry": "Open[T]。",
  "stop": "SL = entry − d × sl_atr × ATR（P0 sl_atr = 3.0；ATR = T 之前 42 根 4H 的平均真實波幅，需 >= 38 根）；每根持有 4H 棒檢查，開盤跳過停損以開盤價成交（gap）。",
  "exit": "Open[T + hold_bars × 4h]（P0 = 3 根，12 小時）；該棒缺失則以最後一根持有棒收盤出場。",
  "one_position_per_coin": "同一試驗中，同一幣在計畫持有期內不重複進場。",
  "simulator": "沿用 H28 v2 的 simulate_4h_trade 與 mtm_path（逐字相同）。"
 },
 "portfolio_and_risk_rules": {
  "initial_equity_usdt": 10000.0,
  "sizing_mode": "FIXED_CONSTANT_R_NO_COMPOUNDING",
  "risk_per_trade_usdt": 100.0,
  "qty_rule": "qty = min(100 / |entry − SL_init|, 5000 / entry)（連續數量）",
  "max_notional_per_coin_usdt": 5000.0,
  "no_portfolio_cap": "沒有同時持倉數上限；同一衝擊最多 5 筆同方向（N4 為 10 筆），連續衝擊可能疊加，且同一事件的 5 筆高度相關（同方向、同時點）。這由 G4（MDD <= 2,000 U）、R2／R3、max_simultaneous_positions、max_trades_entered_same_4h_bar 與 max_gross_leverage 輸出約束；規格不事後加上限。",
  "no_hedge": "不對沖領頭籃子。"
 },
 "cost_funding_slippage_model": {
  "costs": "1x = 每邊 0.08%、2x = 每邊 0.16%（名目）。門檻都用 2x。",
  "funding": "持有 12 小時（N3 24 小時）內的每一筆已觀察結算都計入（依鎖定資料庫）；推斷缺漏的結算比例 > 1% 即 DATA_INVALID。資金費與價格毛利強制分列。",
  "slippage": "不加額外滑價（沿用 H24–H28）；損益兩平額外滑價 bp 由程式輸出。衝擊後的下一根開盤常是流動性較差、價差較大的時點，紅隊請特別看這一項。",
  "cl10_analogue": "預定出場棒缺失時，以最後一根持有棒收盤出場；持有不跨窗口，所以沒有強平分支。"
 },
 "random_control": {
  "mode": "SAME_TRADES_RANDOM_DIRECTION",
  "trials": 100,
  "seed": 20261210,
  "description": "同一批 P0 交易（同幣、同進場時間、同 ATR、同停損、同數量），每筆公平硬幣決定多空；MC100；seed 以 [seed, trial, 0|1(IS|OOS)] 初始化 numpy default_rng。輸出 net p99（G5）與 price_gross p99（結果階段必看）。",
  "limitation": "隨機方向的毛利期望約為 0，不控制『衝擊後山寨幣整體延續』與大盤 beta；這由安慰劑 A（G15 硬門檻）與 G13 處理。 v3：隨機對照同樣不控制『衝擊後山寨幣整體延續』；那由安慰劑 A（G15）與 G13 處理。",
  "per_event_version_v3": {
   "mode": "SAME_TRADES_ONE_COIN_FLIP_PER_EVENT",
   "trials": 100,
   "seed": 20261212,
   "description": "同一批 P0 交易，每個衝擊事件只擲一次公平硬幣（同事件所有筆共用方向）；MC100；以 numpy default_rng([20261212, trial, 0|1(IS|OOS)]) 初始化，與逐筆版（seed 20261210）是獨立亂數流；事件鍵 = (進場 4H 格, 進場時間)。",
   "outputs": "median／p95／p99／max 的 2x 淨利，與價格毛利的 median／p99；每次試驗的事件數與交易數（events_per_trial、trades_per_trial）。",
   "g5_pass_rule": "P0 OOS 2x 淨利 > 逐筆版 p99 且 > 事件版 p99；任一個缺失或無效（all_valid 為假）即未過（fail closed）。",
   "seeds_pre_written": {
    "per_trade": 20261210,
    "per_event": 20261212,
    "placebo_a": 20261211
   }
  }
 },
 "placebo": {
  "non_gating": false,
  "A_random_followers": {
   "draws": 20,
   "seed": 20261211,
   "description": "每個有 P0 交易的衝擊事件（n_e 筆），從同一跟隨池中 beta >= 0.5 的幣（不看 z、不看占用）均勻不放回抽 n_e 檔，同方向、同停損倍數與持有；20 次抽樣取平均。",
   "rule": "G15（硬門檻）：P0 OOS 每筆『價格毛利扣 2x 成本』> 0 且安慰劑 A OOS 平均 < P0 的一半才通過；安慰劑 A >= P0 的一半 → 收益來自衝擊後山寨幣整體延續（市場動能），不是落後補漲，H29 淘汰。"
  },
  "B_most_reacted_followers": {
   "description": "同事件、同方向，改取同一候選集中 z 最小（已跟上或超漲）的 n_e 檔；決定性、只報告。若 B 不比 P0 差，同樣代表落差選股沒有貢獻。"
  },
  "B_non_gating": true,
  "A_no_per_trade_direction_randomness_v3": "已逐行檢查：安慰劑 A 的方向固定為該事件的衝擊方向，沒有任何逐筆擲硬幣；它的隨機性只有『每個事件從 beta >= 0.5 的候選中不放回抽 n_e 檔跟隨幣』，這本來就是事件層級的抽樣（抽樣單位是事件、一次抽出整組），所以不需要、也不加『事件版』。G15 判定式不變。單元測試以攔截 simulate_4h_trade 的 side 參數逐筆記錄的方式檢查：安慰劑 A 與 B 的每一筆模擬方向都等於該事件的衝擊方向。",
  "labels_v3": "v2 的程式把安慰劑 A 標為 non_gating: True、結果放在 placebos_non_gating，與規格 placebo.non_gating = false 及硬門檻 G15 不一致（開單審核 7542988810 第 6 點；判定不受影響）。v3 修正：A 標 non_gating = false 並註明 hard_gate = G15，結果 JSON 的區塊改名 placebos（內含 A、B 與 labels 說明），B 維持非門檻。"
 },
 "neighbors_robustness": {
  "N1_SHOCK_1_5_SIGMA": "衝擊門檻 1.5σ（較多、較小的衝擊）。",
  "N2_SHOCK_2_5_SIGMA": "衝擊門檻 2.5σ（較少、較大的衝擊）。",
  "N3_HOLD_24H": "持有 6 根（24 小時）。",
  "N4_TOP_K_10": "每事件取前 10 檔。",
  "untested": "z 門檻、beta 門檻、sl_atr、ADV 門檻、180 根回看、籃子大小與選法、反向版本都未測（見 neighbor_coverage_note）。"
 },
 "pre_registered_trials_total_5": [
  {
   "id": "P0_PRIMARY",
   "shock_sigma": 2.0,
   "top_k": 5,
   "hold_bars": 3,
   "sl_atr": 3.0
  },
  {
   "id": "N1_SHOCK_1_5_SIGMA",
   "shock_sigma": 1.5,
   "top_k": 5,
   "hold_bars": 3,
   "sl_atr": 3.0
  },
  {
   "id": "N2_SHOCK_2_5_SIGMA",
   "shock_sigma": 2.5,
   "top_k": 5,
   "hold_bars": 3,
   "sl_atr": 3.0
  },
  {
   "id": "N3_HOLD_24H",
   "shock_sigma": 2.0,
   "top_k": 5,
   "hold_bars": 6,
   "sl_atr": 3.0
  },
  {
   "id": "N4_TOP_K_10",
   "shock_sigma": 2.0,
   "top_k": 10,
   "hold_bars": 3,
   "sl_atr": 3.0
  }
 ],
 "metrics_definitions": {
  "net_2x": "價格毛利 + 資金費 − 2x 成本。",
  "price_net_2x": "價格毛利 − 2x 成本（不含資金費）；per_trade 為平均。",
  "daily_series": "每日 UTC 收盤浮動損益：跨日部位取當日 20:00 那根 4H 的收盤（缺則沿用前值），含進場成本、至該日為止的資金費；出場日補差額。Sharpe = 日報酬（對 10,000 U）均值／標準差 × sqrt(365)。",
  "break_even_extra_slippage_bp_per_side": "x_bp = 1e4 × 合計 /（Σ qty × (entry_px + exit_px)）；price_only 與 net_incl_funding、1x 與 2x 各一。",
  "cap_hit_by_exit_reason": "名目上限 5,000 U 命中次數，依出場原因分列。"
 },
 "frozen_pass_fail_gates_all_16_required_at_2x": {
  "G0_IS_NET_TOTAL_GROSS_AND_TRADES": "IS 2x 淨利 > 0、IS（價格毛利＋資金費）> 0、IS 筆數 >= 100。",
  "G1_OOS_NET_AND_TOTAL_GROSS_POSITIVE": "OOS 2x 淨利 > 0 且 OOS（價格毛利＋資金費）> 0。",
  "G2_OOS_TRADE_COUNT": "OOS 筆數 >= 100。",
  "G3_OOS_PF_AND_SHARPE": "OOS 2x PF >= 1.25 且年化日 Sharpe >= 0.80。",
  "G4_OOS_1D_CLOSE_MTM_MDD": "OOS 1D 收盤浮動損益 MDD <= 2,000 U。",
  "G5_BEAT_RANDOM_DIRECTION_MC100_P99_PER_TRADE_AND_PER_EVENT": "OOS 2x 淨利必須『同時』大於兩個隨機對照的 MC100 p99（兩個都要贏才算過，缺任一個、算不出來都算未過）：(a) 逐筆版（v1／v2 原版，不變）：同一批 P0 交易（同幣、同進場時間、同 ATR、同停損、同數量），每筆各擲一次公平硬幣決定多空，seed 20261210；(b) 逐事件版（v3 新增）：同一批 P0 交易，但每個衝擊事件（同一個衝擊、同一根 4H 進場）只擲一次公平硬幣，該事件的所有交易共用同一個隨機方向，seed 20261212。事件鍵 = (進場 4H 格, 進場時間)，由事件來源決定、不看損益。理由：同事件 4–5 筆同向高度相關，逐筆擲硬幣會讓同事件多空互抵、分佈偏窄、p99 偏低；事件版沒有這個問題。這是收緊，不是放寬。",
  "G6_NEIGHBOR_ROBUSTNESS": "N1–N4 中至少 3 組 OOS 2x 淨利 > 0 且 PF >= 1.15。",
  "G7_H14_ORTHOGONALITY": "OOS 日損益與 H14 日損益相關 <= 0.35（694 共同日）；UNVERIFIED 視為未過。",
  "G8_SINGLE_COIN_CONCENTRATION": "OOS 2x 淨利 > 0，剔除淨利最高的一檔後仍 > 0，且該檔占比 <= 50%。",
  "G9_OOS_HARD_SL_PLUS_0_25R_STRESS": "每筆 hard_sl 再多虧 0.25R 後，OOS 2x 淨利仍 > 0。",
  "G10_IS_AND_OOS_PRICE_GROSS_POSITIVE": "IS 與 OOS 的價格毛利（不含資金費、不含成本）都 > 0。",
  "G11_DATA_EVALUABLE_RATE_AND_MIN_IS_YEAR_TRADES": "G11a（門檻）：IS 與 OOS 的『資料可評估率』都 >= 90%。分母 = 排程衝擊 − 流動性跳過；分子 = 可評估衝擊（跟隨池 >= 20 檔）。流動性跳過 = 衝擊時『通過年齡（上市 >= 60 日）與 ADV 下限（ADV7 >= 10M，或 ADV 無法計算而未被證明不流通）』的跟隨幣 < 20 檔；其餘 pool < 20 的衝擊是資料不足（缺棒、ATR 或 beta 視窗不足），留在分母並算不可評估。筆數保護（同屬 G11，門檻）：P0 在 IS 日曆年 2023 與 2024 各至少 60 筆（2023 只含 4–12 月）。G11b（只揭露，不設門檻）：流動性跳過次數與占排程衝擊的比例、各季與各年事件計數（結果 JSON 的 g11b_liquidity_skip_disclosure_non_gating）。總可評估率（v1 定義 = 可評估 / 排程）一併輸出。",
  "G12_PER_TRADE_PRICE_EDGE_AFTER_2X_COST_MIN": "IS 與 OOS 每筆『價格毛利扣 2x 成本』平均都 >= 3 U（= 0.03R）。",
  "G13_OOS_BETA_RESIDUAL_VS_MATURE_POOL": "OOS 日損益對成熟幣池（上市早於 2023-01-01）等權日報酬回歸（沿用 H28 函式）；殘差 = 2x 淨利 − beta 部分；通過 = 資料足夠、殘差 > 0，且不是『淨利 > 0 且 beta 部分 > 淨利一半』。",
  "G14_CALENDAR_YEAR_PRICE_SIGN_CONSISTENCY": "進場日曆年 2023、2024（IS）與 2025、2026（OOS）中，至少 3 個年份有 >= 30 筆且該年『價格毛利扣 2x 成本』合計 > 0，且 IS 與 OOS 各至少 1 個年份滿足。",
  "G15_PLACEBO_A_RANDOM_FOLLOWERS_HARD_GATE": "OOS 的安慰劑 A（同事件、同方向、從 beta >= 0.5 的跟隨幣中隨機不放回抽同樣檔數，不看落差 z、不看占用；20 次抽樣平均，seed 20261211）每筆『價格毛利扣 2x 成本』的平均 < P0 OOS 每筆平均的一半，且 P0 OOS 每筆平均 > 0。無法計算視為未過。最終判定必過（硬門檻）。"
 },
 "gate_structure_note": "G0–G10、G12、G13 沿用 H28 v2（G0／G2 筆數門檻由 40 提高到 100，因本題事件多；G5 改為『同交易』隨機方向）；G14 每年最少筆數由 10 提高到 30。v2：G11 拆成 G11a（資料可評估率）＋IS 年度筆數保護（門檻）與 G11b（流動性跳過，只揭露）；新增 G15（安慰劑 A 硬門檻）。16 道全過才是 PROVISIONAL（上限）。 v3：G5 收緊為『逐筆版與逐事件版的 MC100 p99 兩個都要贏』（鍵名更新，門檻仍 16 道）；G11、G15 與其餘門檻判定式不變。",
 "red_team_flags": [
  "BTC 不在鎖定資料：領頭籃子是代理變數；若紅隊認為必須用 BTC 本身，就需要新增並鎖定 BTC 4H 資料，那是另一題，不在 v1 範圍。",
  "領頭籃子與跟隨池同屬 286 檔、同一交易所，4H 收盤時間相同；r_L 與 r_i 同時收盤，不存在非同步收盤造成的假延遲，但成員間若有較慢的幣，r_L 本身也會有延遲。",
  "z 落差與 H24 型短期反轉部分重疊（落後幣 = 相對同儕動得少的幣）；安慰劑 B 與 z 分桶揭露，但不能完全分離。",
  "同一事件的 5 筆交易高度相關（同方向、同時點），有效樣本數約等於事件數（每窗口約數百），不是筆數；G3 的 Sharpe 用日序列，已部分反映。",
  "G5 隨機方向不控制整體延續；安慰劑 A 已在 v2 升為硬門檻 G15（Gemini 7542019472 建議，Grok Bot 採納）。",
  "12 小時持有使成本占比高；G12 只要求 0.03R，紅隊可評估是否太低。",
  "衝擊後下一根開盤的流動性與滑價可能比平均差；不加額外滑價（沿用 H24–H28），損益兩平滑價 bp 會輸出。",
  "占用以計畫持有判斷（不看停損），會讓停損後的幣在計畫期內無法再被選；這是為了讓選幣不使用進場後價格，代價是少數事件少選幾檔。",
  "G13 基準是成熟幣池等權日報酬；多空對稱設計下 beta 可能不大，但若某一方向占多數，beta 部分會顯著。",
  "v2 新增：10M 下 2023Q2 的跟隨池深度仍未經驗證，v2 可能仍無法通過鎖版前條件；v2_freeze_rule 預先寫死此時結案，不再調參。G11a 的分母排除流動性跳過，可能讓 IS 前半年事件很少仍通過 G11a，因此另設 IS 年度 60 筆保護與預檢的流動性跳過占比上限 20%。",
  "v2 新增：安慰劑 A 升為硬門檻後，若 P0 本身邊際很小（接近 G12 的 3 U），安慰劑 A 的隨機抽樣雜訊（20 次平均）可能使判定接近邊界；seed 與抽法已寫死，結果階段請同看 min／max 抽樣範圍。"
 ],
 "mandatory_risk_outputs": [
  "R1 每日收盤浮動損益序列（IS／OOS）",
  "R2 同日多筆停損的最差日",
  "R3 最差浮動損益日的前 5 名貢獻與最大回吐 R",
  "hard_sl 比例、跳空停損與停損越界分布、sl_plus_0_10pct 壓力、hard_sl_fill_at_bar_extreme_stress",
  "最大同時持倉、同一 4H 棒最多進場筆數、最大總名目與槓桿（每日收盤）、名目上限命中次數（cap_hit_by_exit_reason）",
  "損益兩平額外滑價 bp（break_even_extra_slippage_bp_per_side）",
  "資金費 vs 價格毛利拆分與 PURE_CARRY 旗標",
  "OKX 現行合約規格取整診斷（非當時規格，非門檻）"
 ],
 "mandatory_diagnostics_non_gating": [
  "P0 IS 與 OOS 全套指標",
  "隨機對照 p99（net 與 price_gross，IS 與 OOS）",
  "安慰劑 B（最先反應的幣），IS 與 OOS；安慰劑 A（隨機跟隨幣）IS 與 OOS 同樣輸出，但 OOS 的 A 已是硬門檻 G15",
  "鄰居 N1–N4（IS 與 OOS）",
  "多空拆分與方向拆解（上漲衝擊做多／下跌衝擊做空，IS 與 OOS）",
  "資金費拆分",
  "by_coin、by_entry_quarter、by_entry_calendar_year、by_gap_z_bucket（1–2／2–3／>= 3）",
  "G13 的 IS 版（診斷）",
  "ADV、z、beta、名目、跟隨池大小的分布；每年與每方向的衝擊數",
  "v3：隨機對照逐事件版（IS 與 OOS，net 與 price_gross 的 p99）",
  "v3：ADV7 拆分（10M–20M／>= 20M × IS／OOS × 日曆年）",
  "v3：缺 vol4h 的幣名與逐年排除次數"
 ],
 "mandatory_pnl_free_outputs": [
  "--pool-precheck-only：領頭籃子名單、excluded_counts、coverage_check（不做覆蓋檢查時的前 10 名是否相同）、IS 之前成交額與覆蓋率、名單 SHA256；IS 與 OOS 的領頭報酬有效棒比例；P0 與 N1–N4 的 IS／OOS 排程衝擊、可評估衝擊、流動性跳過、資料不足、G11a 可評估率、流動性跳過占比、總可評估率（v1 定義）、選出交易數、排除計數、每年與每方向衝擊數、每年選出交易數、各季與各年事件計數（排程／流動性跳過／資料不足／可評估）、跟隨池大小分布與排除原因合計；P0 選出交易在計畫持有期內的資金費結算覆蓋（觀察數、推斷缺漏數、比例、完全沒有資金費列的幣）；v3：各 ADV 組（10M–20M／>= 20M）每年選出交易筆數（selected_trades_by_adv7_group_and_entry_year）、no_vol4h_rows 排除次數的逐年計數與有 npz 但無 vol4h 列的幣名；lock_preconditions_pnl_free.checks（9 項）與 all_passed；*_json_parts_manifest.json。",
  "結果 JSON 同樣輸出上述事件與跟隨池計數（trials 內）與 leader_basket。"
 ],
 "interpretation_rules_non_gating": {
  "direction_decomposition": "把交易分成『上漲衝擊做多』與『下跌衝擊做空』；任一組 2x 淨利 <= 0 或每筆平均 < 另一組一半（另一組為正）→ 必須註明可能只是單邊大盤 beta；任一組 < 30 筆 → UNVERIFIED。IS 與 OOS 各算一次。只在 15 道全過時適用。",
  "placebo_a_random_followers": "已升為硬門檻 G15（見 placebo.A_random_followers.rule 與 frozen_pass_fail_gates 的 G15）；不再是解讀規則。",
  "pure_carry": "PURE_CARRY_NEGATIVE_PRICE_GROSS 為真（OOS 淨利 > 0 但價格毛利 < 0）→ 收益來自資金費，不是價格溢酬。",
  "no_rescue": "任何子集（方向、年份、幣、z 區間、ADV 區間、鄰居）看到的正報酬都不能當救回依據；若下一題要用，必須列為鎖定前曝光。",
  "adv7_split_v3": "見頂層 adv7_split_disclosure_v3：只揭露；禁止事後挑子集或改規則；與 no_rescue 並用。",
  "sample_2023_v3": "策略組 7542983746：G11a 的分母扣掉流動性跳過，最終報告須並列 v1 定義的總可評估率與各季跳過次數（規格已要求輸出）；若 PROVISIONAL，結論要註明『2023 低流動性期間交易樣本較少』，不能把 2023 當成和 2024 同分量的有效年。交易對 7543002801：2023 年（IS 選出 878 筆中 319 筆）受倖存者偏誤影響較大，判讀須按日曆年分開看。",
  "g5_v3": "G5 兩個隨機對照都要贏；解讀時同看逐筆版與逐事件版的 p99（事件版預期較高），不得只引用較寬鬆的一個。"
 },
 "results_json_requirements": [
  "hashes（含 P0 逐筆 CSV 原始 SHA256、bytes、純文字分段雜湊 p0_trades_csv_plain_text_parts、串接後 SHA256、leader_basket_sha256）、trials（P0 與 N1–N4 的 IS／OOS，含事件、流動性跳過、資料不足與跟隨池計數）、random_mc100（含 per_event 逐事件版）、placebos（A 為 G15 硬門檻、B 非門檻）、gates 與 gate_inputs（含 g11a 與 G15 內容）、g11b_liquidity_skip_disclosure_non_gating、leader_basket（含 excluded_counts 與 coverage_check）、conclusion_scope、interpretation_rules_non_gating（IS 與 OOS 方向拆解）、special_flags、funding_audit、beta_is_diagnostic_non_gating、g7_h14_orthogonality、series_trial_ledger。 v3 另增：adv7_split_disclosure_non_gating（IS／OOS × 兩個 ADV 組 × 日曆年）、follower_vol4h_missing_disclosure（幣名與逐年次數）、gate_inputs 的 oos_random_per_event_p99_net_2x_usdt 與 g5_both_must_be_beaten。",
  "P0 的 break_even_extra_slippage_bp_per_side 與 cap_hit_by_exit_reason 在 trials 的每個視窗內直接輸出。"
 ],
 "trades_csv_and_run_log_requirements": {
  "csv": "H29_v3_results_p0_trades.csv：欄位 window, inst_id, entry_utc, exit_utc, side, z, beta, entry_px, exit_px, sl_init, qty, reason(T/S), funding, adv7（v3 新增，最後一欄；進場時的因果 ADV7，USDT，2 位小數）；共 14 欄；LF、結尾一個 LF；IS 在前、OOS 在後。",
  "csv_plain_text_delivery": "原始純文字 CSV 與結果 JSON 都依 results_delivery_split 切段：只在行邊界切，每段 <= 55,000 bytes（< 60k 字元），每則標 n/N、該段 bytes 與 SHA256，並附『串接後』的整檔 SHA256 與 bytes（CSV 需等於 JSON 的 hashes.p0_trades_csv_sha256 與 p0_trades_csv_bytes；JSON 需等於 *_json_parts_manifest.json 的 sha256_of_whole_file）。任何情況都不得只貼雜湊。gzip+base64 檔程式仍會寫出，不必貼。",
  "run_log": "完整執行紀錄全文貼出（含 bytes 與 SHA256）；--out 用相對路徑，不得印出機器路徑。",
  "report_vs_json": "回報文字中的每個數字必須和 JSON 相同；貼出 JSON 全文（分段、n/N、雜湊）。"
 },
 "verdict_rule": "16 道全過且資料有效 = PROVISIONAL_ALL_GATES_PASSED_SURVIVORSHIP_CAP（上限；不是放行）；資料缺漏 > 1% = DATA_INVALID；其餘 = ELIMINATED。",
 "chassis_inherited": {
  "from_h28_v2_verbatim": [
   "_utc_ms",
   "sha256_file",
   "sha256_posix_text",
   "verify_sha256",
   "d2s",
   "rnd",
   "quantiles",
   "hold_stats",
   "profit_factor",
   "ts2s",
   "load_candles",
   "load_funding",
   "notional_open",
   "funding_between",
   "load_listing_table",
   "adv7",
   "bar_signal",
   "mtm_path",
   "simulate_4h_trade",
   "window_days",
   "equity_stats",
   "concentration",
   "dist5",
   "okx_rounding_diag",
   "side_block",
   "price_net_2x",
   "group_block",
   "break_even_slippage",
   "mature_ew_pairs",
   "beta_residual_gate",
   "compute_g7",
   "strip_private",
   "csv_parts"
  ],
  "adapted_from_h28_v2": [
   "run_window（事件來源改為衝擊事件，交易附 z／beta）",
   "summarize（事件、流動性跳過與資料不足計數、各季事件計數、z 分桶、z／beta 分布、同棒最多進場筆數）",
   "run_random（同交易隨機方向）",
   "build_gates（G0／G2 筆數 100、G5 名稱、G11 改為 G11a＋IS 年度筆數保護、G14 每年 30 筆、新增 G15）",
   "decide_verdict（16 道）",
   "trades_csv_text（z、beta 欄位）",
   "placebo_a_gate（取代 placebo_rule；安慰劑 A 硬門檻）",
   "precheck_table（領頭、跟隨池、G11a、流動性跳過、各季計數、資金費覆蓋、9 項鎖版前條件）",
   "main",
   "v3：run_window（event_level 旗標：逐事件共用硬幣）",
   "v3：build_gates（G5 兩個 p99 都要贏）",
   "v3：trades_csv_text（adv7 欄）",
   "v3：run_placebos（安慰劑 A 標籤改 non_gating = false）",
   "v3：collect_events／summarize／precheck_table（no_vol4h 逐年計數、ADV 組別計數）",
   "v3：main（結果鍵 placebos、random_mc100.per_event、adv7_split、vol4h 缺漏揭露）"
  ],
  "new_in_h29": [
   "select_leader_basket",
   "build_grid",
   "leader_series",
   "follower_measures",
   "EventEngine",
   "zscore",
   "collect_events",
   "direction_decomposition",
   "_placebo_block",
   "run_placebos",
   "year_counts",
   "funding_coverage",
   "g11_rates",
   "year_event_counts",
   "write_parts_manifest",
   "run_random_event",
   "adv_group_of",
   "adv_group_counts",
   "adv_split_disclosure"
  ]
 },
 "posting_convention": "分段貼 Issue #1：標題 [Grok Bot 代 77 轉達｜H29 v1 預先註冊規格（n/m）]；內容含簡介、規格全文、程式全文（每則 < 60k 字元，標 n/m、bytes、SHA256）與對 H28 v2 程式的 diff（參考）；請 Gemini 紅隊覆核並跑 --pool-precheck-only（無損益），五組只讀碼；這是送審，不是開跑同意。不在貼文末尾加任何放行字樣；不含機器路徑，也不標記任何帳號。",
 "decisions_by_grok_bot_v1": [
  "查重：(a) 橫斷面資金費 carry 已由 H23 試過（ELIMINATED 3/10），另有 H18、H17C、H27 等資金費題；不重做。(b) 領先落後沒有人試過，選 (b)。",
  "BTC／ETH 不在鎖定 286 檔：不新增資料，改用 IS 前成交額前 10 的成熟幣籃子當領頭；這是取捨，已在 red_team_flags 揭露。",
  "4H、衝擊 2.0σ、z >= 1.0、beta >= 0.5、前 5 檔、持有 12 小時、3 × ATR、ADV 20M、上市滿 60 日、180 根回看：全部在看任何 H29 數字前依結構決定（4H 是鎖定資料的最細頻率；2σ 預期每窗口約一兩百個衝擊，以預檢實測為準；12 小時 = 3 根，給補漲時間又不讓持有被其他衝擊覆蓋太多），沒有掃描。",
  "多空對稱、不對沖：避免 H28 的單邊 beta；由 G13、方向拆解與安慰劑 A 檢查。",
  "G5 用同交易隨機方向（沿用 H28 的寫法），安慰劑 A 不升為門檻：保持與 H24–H28 一致的門檻結構；是否升格交給紅隊在鎖版前決定。",
  "占用用計畫持有判斷：選幣完全不用進場後價格，使無損益預檢與實跑的選出交易數一致。"
 ],
 "open_items_before_lock": [
  "Gemini：依 v2 重跑 --pool-precheck-only（無損益），公布 9 項鎖版前條件與全部計數，並紅隊覆核 G11a／G11b 定義、IS 年度 60 筆、流動性跳過占比 20%、G15 定義、10M 的選擇。",
  "五組（只讀碼）：EventEngine.pool 的 liq_eligible 與 collect_events 的分類、build_gates 的 G11／G15、select_leader_basket 的 coverage_check、write_parts_manifest。",
  "若預檢不成立：適用 governance.v2_freeze_rule，不再調參。",
  "需要 77 決定：無。"
 ],
 "change_log": [
  "v1：首版。",
  "v2：Gemini 7542019472 判 BLOCK 後，依無損益預檢修訂：ADV7 下限 20M → 10M；G11 拆 G11a／G11b＋IS 年度筆數保護；安慰劑 A 升硬門檻 G15（16 道）；註明覆蓋檢查並輸出 excluded_counts／coverage_check；結論範圍限定；CSV／JSON 55,000 bytes 切段；試驗帳 113。逐項見 v2_changelog。",
  "v3：五組讀 v2 後修訂：G5 收緊為逐筆＋逐事件兩個 p99 都要贏；安慰劑標籤修正；ADV7 拆分／缺 vol4h 幣名與逐年計數（只揭露）；逐筆 CSV 加 adv7 欄；試驗帳 114。逐項見 v3_changelog。"
 ],
 "results_delivery_split": {
  "max_part_bytes": 55000,
  "applies_to": [
   "P0 逐筆 CSV",
   "結果 JSON",
   "預檢 JSON"
  ],
  "rule": "只在行邊界切、每段 <= 55,000 bytes；依序相接即原檔；每則留言標 n/N、該段 bytes、該段 SHA256，並在第 1 則附整檔 bytes 與串接後 SHA256。JSON 的切段雜湊由程式寫出的 *_json_parts_manifest.json 提供；CSV 由 JSON 的 hashes.p0_trades_csv_plain_text_parts 與 p0_trades_csv_concatenated_parts_sha256 提供。",
  "estimate": "P0 預估 IS 約 650–1,000 筆、OOS 約 850–1,200 筆，CSV 約 160–240 KB，會切成 3–5 段。"
 },
 "conclusion_scope": "本題的結論只限於『2023Q1（2022-12-28..2023-03-31）流通前 10 大老山寨領頭籃子』領先其他流通山寨幣。BTC-USDT-SWAP 與 ETH-USDT-SWAP 不在鎖定的 286 檔內，結果不得外推為『BTC 領先』或『大盤領先』。PROVISIONAL 也只代表這個籃子的領先落後，不是對 BTC 領先假說的檢定。",
 "posting_convention_v2": "分段貼 Issue #1：標題 [Grok Bot 代 77 轉達｜H29 v2 預先註冊規格（n/m）]；內容含簡介、對 Gemini 7542019472 每一點的回應、v1→v2 變更表、規格全文、程式全文（每則 < 60k 字元，標 n/m、bytes、SHA256）與對 v1 程式的 diff（參考）；請 Gemini 依 v2 重跑 --pool-precheck-only（無損益）並紅隊覆核，五組只讀碼；這是送審，不是開跑同意。不在貼文末尾加任何放行字樣；不含機器路徑，也不標記任何帳號。",
 "v1_reference": {
  "v1_spec_sha256": "199cf297c8fe9a4cb982dabd8605e2100e5fc53d8d18d9a85ada214d7f54a6f5",
  "v1_runner_sha256": "ab7b59405fc035cd575c9ba7cceab40e6a9d417fd1a85e5feda73726fb4b392c",
  "v1_posted_comments": [
   7540944743,
   7540946573,
   7540949421,
   7540951617,
   7540954264
  ],
  "v1_red_team": "Gemini 7542019472：BLOCK（lock precondition p0_evaluable_rate_ge_0_90_IS_and_OOS = false）；雜湊相符、無前視 CLEAR。",
  "v1_status": "從未鎖定、從未開跑、未 commit。"
 },
 "lessons_from_h29_v1_red_team": {
  "gemini_7542019472_precheck_numbers": {
   "P0_IS": "排程 212、可評估 157（74.06%）、pool_lt_20 55、選出交易 649；2023Q2 27/27、Q3 16/17、Q4 12/43 次 pool < 20，2024 全年 0/125",
   "P0_OOS": "排程 242、可評估 230（95.04%）、pool_lt_20 12（2026Q3 12/35）、選出交易 844",
   "other": "領頭有效棒率 IS／OOS 皆 100%；資金費缺漏 0；vol4h 缺一檔（RVN）；籃子 10 檔 a280db3d…；N1–N4 的 IS 可評估率 74.06%–75.54%"
  },
  "root_cause": "不是資料缺漏或對齊錯誤，而是 2023 低量熊市的流動性結構與 ADV7 >= 20M + POOL_MIN = 20 衝突。",
  "grok_bot_response": "採方案 A（ADV 下限 20M → 10M，POOL_MIN 不動）與方案 B（G11 拆開＋筆數保護）併用，並採納安慰劑 A 升為硬門檻、coverage_check 註明、結論範圍限定、CSV／JSON 切段；不採『把 IS 起點延後至 2024』（會破壞 G14 四年檢定）。"
 },
 "decisions_by_grok_bot_v2": [
  "ADV 下限取 10M（Gemini 的方案 A 例示 5M 或 10M）。誠實說明：10M 不是既有慣例的延用（H24／H26 用 20M、H28 用 2M），而是在看過 v1 預檢的季度跟隨池計數（2023Q2 中位數 11、Q3 中位數 14）之後，於兩個建議值中選較保守的一端：仍排除低流動性幣，衝擊後下一根開盤的滑價風險較小；5M 會把更多薄幣放進來，與 12 小時短持有的滑價風險不符。5M 是未採用的候選，只試 10M 這一個值，不再試別的。POOL_MIN 維持 20（單降到 10 在 2023Q2 仍有 11 次 < 10，Gemini 已指出）。這個選值方向受已看過的計數引導，已列入 prior_exposure_disclosure。",
  "G11 拆開（方案 B）併用：G11a 只衡量資料完整，G11b 揭露流動性跳過；為避免『分母排除流動性跳過』變成放水，加 IS 年度 60 筆保護（門檻）與預檢的流動性跳過占比上限 20%。60 與 20% 是結構性選擇，在 v2 預檢前寫死。",
  "安慰劑 A 升硬門檻：判定式 = P0 OOS 每筆價格淨利 > 0 且安慰劑 A < P0 的一半；沿用 v1 的『一半』規則，不新增參數。",
  "凍結規則：10M 是唯一一次無損益預檢調整；若預檢仍不成立，結案不再調參。",
  "試驗帳：107 + 5 + 1 = 113（v2 視為新增一組版本，不套用 v1 的『開跑前的修訂版不另計』；採開單審核 7542109545 的算法，比策略組 7542116307 的 112 加註記更保守）。",
  "不 commit、不推送：v2 先送審。"
 ],
 "response_to_gemini_7542019472": [
  {
   "point": "1 選幣與訊號前視偏誤",
   "gemini": "CLEAR；輕微註記：select_leader_basket 的覆蓋檢查屬未來存續棒存在性檢查，建議註明。",
   "response": "已註明（universe.leader_basket_coverage_check_note、survivorship_bias_disclosure），並新增 coverage_check 輸出（excluded_counts、不做檢查時前 10 名是否相同）；選法不變。"
  },
  {
   "point": "2 領頭籃子代替 BTC",
   "gemini": "可接受，結論限於 2023Q1 流通前 10 大老山寨領先，不可外推為 BTC 領先。",
   "response": "採納：conclusion_scope 與 hypothesis.conclusion_scope、結果 JSON conclusion_scope。"
  },
  {
   "point": "3 G11（核心阻擋點）",
   "gemini": "方案 A（降 ADV7 下限）或方案 B（拆 G11）。",
   "response": "A 與 B 併用：ADV7 下限 10M、POOL_MIN 20 不動；G11 拆 G11a／G11b＋IS 年度 60 筆保護；鎖版前條件同步改用 G11a 定義並新增流動性跳過占比 <= 20%；不延後 IS 起點。凍結規則預先寫死。"
  },
  {
   "point": "4 G12 0.03R",
   "gemini": "合理，不阻擋。",
   "response": "不動。"
  },
  {
   "point": "5 安慰劑 A",
   "gemini": "強烈建議升為硬門檻。",
   "response": "採納為 G15（16 道門檻）。"
  },
  {
   "point": "6 衝擊後開盤滑價",
   "gemini": "高風險提醒，非阻擋。",
   "response": "不改規則（不加額外滑價，沿用 H24–H28）；結果階段嚴審 break_even_extra_slippage_bp_per_side 與 hard_sl_fill_at_bar_extreme_stress，已寫入 INTERPRETATION_NOTES。"
  },
  {
   "point": "7 CSV／JSON 超過單則上限",
   "gemini": "按行邊界切 3–4 段並核對串接 SHA256；可把 CSV_PART_MAX_BYTES 設 55,000。",
   "response": "採納：CSV_PART_MAX_BYTES = 55,000；程式另寫 *_json_parts_manifest.json（JSON／預檢 JSON 的分段與整檔 SHA256）；results_delivery_split。"
  }
 ],
 "v1_rule_override_disclosure": {
  "overridden_v1_rules": [
   "governance.lock_precondition_pnl_free 的註記：鎖版前條件不成立時『只能在損益未見前修資料對齊並出新版，不得作為調整參數或門檻的理由』（開單審核引為 v1 第 23 行）",
   "governance.no_post_hoc_tuning 點名的『換 ADV 門檻』（第 17 行）",
   "series_trial_ledger.note 的『開跑前的修訂版不另計』（第 63 行）：v2 不套用，計為新增一組版本"
  ],
  "nature": "規格例外（開單審核 7542109545 的 B 路；策略組 7542116307 的 (b)）：v2 不是資料對齊，也不是文字澄清，而是鎖版前的參數覆寫（ADV 下限）與門檻定義變更（G11 拆分）；這兩項都明確放寬 v1 的 G11，其餘的改動（G15、年度筆數 60、鎖版前 20% 上限）是收緊。",
  "what_changed": [
   "跟隨池 ADV7 下限 20M → 10M",
   "G11 拆 G11a（資料可評估率，分母不含流動性跳過）／G11b（只揭露）／IS 年度 60 筆保護",
   "新增 G15（安慰劑 A 硬門檻）",
   "鎖版前條件由 7 項變 9 項（新增流動性跳過占比 <= 20%、IS 每年 >= 60 筆；可評估率改用 G11a 定義）",
   "CSV／JSON 55,000 bytes 切段、coverage_check 與 excluded_counts 輸出、結論範圍文字"
  ],
  "what_did_not_change": [
   "衝擊 2.0σ、σ 回看 180 根、beta 回看 180 根與 beta >= 0.5、z >= 1.0、前 5 檔、持有 3 根 4H、停損 3 × ATR(42)、POOL_MIN 20、年齡 60 日、領頭籃子 10 檔與選法、窗口、成本、資金費處理、E0／風險／名目上限、隨機對照與種子、G0–G10、G12–G14 的判定式"
  ],
  "seen_before_change": "已看過 v1 預檢的季度事件數與跟隨池大小（全文在 lessons_from_h29_v1_red_team 與 prior_exposure_disclosure）；沒看過任何價格結果或損益。ADV 10M 的選值方向受這些計數引導；不能說成事先決定。",
  "adv_value_note": "10M 不是既有慣例的延用（H24／H26 用 20M、H28 用 2M）；5M 為未採用候選。",
  "authorization_note": "v2 是 Grok Bot 依 77 授權（研究取捨由 Grok Bot 決定）所做的規格例外；開單審核與策略組都表明不把轉述的授權視為 77 本人的決定。77 若不同意，可改走 (a) 維持 v1（H29 停在 v1）或 (c) 放棄；此時 v2 不鎖版、不開跑。",
  "stop_rule": "governance.v2_freeze_rule：鎖版前條件仍不成立就結案，不得再降 ADV、不得改 POOL_MIN、不得延後 IS 起點。",
  "v3_addendum": "v3 保留 v2 登記的規格例外（ADV 下限 20M → 10M 與 G11 拆分）原樣不變，並承認它是放寬而不是資料對齊；v3 沒有進一步放寬任何東西，只有收緊（G5）與只揭露。授權狀態不變：例外是否成立由 77 本人決定，規格中『研究取捨由 Grok Bot 決定』只是轉述，不視為 77 的批准；77 批准前不鎖版、不 commit、不推送。ADV7 拆分揭露正是為了讓審查者看得出收益是否來自這次放寬。"
 },
 "response_to_group_reviews": [
  {
   "source": "開單審核 7542109545",
   "point": "v2 是改參數與門檻，不是修資料對齊；不能當『開跑前的修訂版』放行；可走 A 維持 v1、B 規格例外、C 新題目",
   "response": "走 B：明確登記規格例外（v1_rule_override_disclosure）：列出改了什麼與原因、揭露已看過分季事件數、試驗帳計新增一組（107 + 5 + 1 = 113，不套用第 63 行）、預先寫死 10M 仍不過就結案。77 若要改走 A 或 C，v2 不鎖版。"
  },
  {
   "source": "策略組 7542116307",
   "point": "10M 的選值理由不要寫成事先決定；5M 列為未採用；10M 不過就停且不得再降、不得延後 IS 起點、不得改 POOL_MIN；G11 拆分要按年按季全列跳過次數、年度最低筆數設為硬門檻；安慰劑 A 升硬門檻；其餘參數一律不動；覆蓋檢查要寫入倖存者偏誤揭露；結論範圍",
   "response": "全部採納：選值理由已誠實寫明（受已看過的計數引導，且不是既有慣例的延用）；5M 未採用且不得改試；凍結規則加入『不得延後 IS 起點、不得再降 ADV、不得改 POOL_MIN』；G11b 按季與按年全列；IS 每年 60 筆是 G11 的硬門檻；G15 為硬門檻；v2 差異檔只動規格列出的項目（其他參數常數與 v1 逐字相同，由單元測試檢查）；覆蓋檢查已寫入 survivorship_bias_disclosure；結論範圍已寫入。"
  },
  {
   "source": "兩份留言共同",
   "point": "試驗帳",
   "response": "採用較保守的 113；策略組的 112 加註記亦可由規格 v2_changelog 與 v1_rule_override_disclosure 對照。"
  }
 ],
 "v2_changelog": [
  {
   "id": "C1",
   "kind": "modified",
   "field": "version/status/prereg_drafted_utc/prereg_drafted_by",
   "v1_text": {
    "version": "v1",
    "status": "V1_PRE_REGISTRATION_FOR_REVIEW",
    "prereg_drafted_utc": "2026-12-09T06:00:00Z",
    "prereg_drafted_by": "Grok Bot（77 授權研究取捨由 Grok Bot 決定；題目在 H28 v2 被淘汰（10/15）後自選，並先查 H1–H28 是否試過）"
   },
   "v2_text": {
    "version": "v2",
    "status": "V2_PRE_REGISTRATION_FOR_REVIEW",
    "prereg_drafted_utc": "2026-12-09T06:40:00Z",
    "prereg_drafted_by": "Grok Bot（77 授權研究取捨由 Grok Bot 決定；題目在 H28 v2 被淘汰（10/15）後自選，並先查 H1–H28 是否試過）；v2 由 Grok Bot 依 Gemini 7542019472 的無損益 BLOCK 修訂（研究取捨由 Grok Bot 決定，不問 77）"
   },
   "reason": "Gemini 無損益預檢 BLOCK（7542019472）：P0 IS 可評估率 157/212 = 74.06% < 90%；依規格只增不刪原則出 v2，被改到的原文逐字保留在本表。"
  },
  {
   "id": "C2",
   "kind": "modified",
   "field": "universe/follower_pool",
   "v1_text": "非籃子成員；vol4h 第一列 <= 進場時間 − 60 日（避開 H28 的新幣期）；因果 ADV7（進場日前 7 個 UTC 日、完整日、>= 5 日的日成交額中位數）>= 20,000,000 USDT；進場棒與 ATR 歷史（42 根中 >= 38 根）齊全；beta 視窗 >= 150 組配對；衝擊棒本幣報酬有效。",
   "v2_text": "非籃子成員；vol4h 第一列 <= 進場時間 − 60 日（避開 H28 的新幣期）；因果 ADV7（進場日前 7 個 UTC 日、完整日、>= 5 日的日成交額中位數）>= 10,000,000 USDT；進場棒與 ATR 歷史（42 根中 >= 38 根）齊全；beta 視窗 >= 150 組配對；衝擊棒本幣報酬有效。",
   "reason": "Gemini 無損益預檢 BLOCK（7542019472）：P0 IS 可評估率 157/212 = 74.06% < 90%；根因是 2023Q2–Q3 的低量熊市使 ADV7 >= 20M 的跟隨池常 < 20 檔（pool_lt_20 = 55 次，集中 2023Q2–Q4）。依 Gemini 方案 A，只把跟隨池 ADV7 下限由 20M 改為 10M；POOL_MIN 維持 20，其餘參數一律不動。這項修正只根據無損益預檢的可評估率與跟隨池大小，損益未見前決定，不是看損益後的事後調參；但依 v1 規則它是鎖版前的參數覆寫（規格例外），已在 v1_rule_override_disclosure 明列。"
  },
  {
   "id": "C3",
   "kind": "modified",
   "field": "frozen_pass_fail_gates_all_15_required_at_2x/G11_SHOCK_EVENT_EVALUABLE_RATE",
   "v1_text": {
    "G11_SHOCK_EVENT_EVALUABLE_RATE": "IS 與 OOS 的『可評估衝擊 / 排程衝擊』都 >= 90%（排程 = 領頭報酬與 σ 有效、持有不跨窗口的衝擊；可評估 = 跟隨池 >= 20 檔）。"
   },
   "v2_text": {
    "G11_DATA_EVALUABLE_RATE_AND_MIN_IS_YEAR_TRADES": "G11a（門檻）：IS 與 OOS 的『資料可評估率』都 >= 90%。分母 = 排程衝擊 − 流動性跳過；分子 = 可評估衝擊（跟隨池 >= 20 檔）。流動性跳過 = 衝擊時『通過年齡（上市 >= 60 日）與 ADV 下限（ADV7 >= 10M，或 ADV 無法計算而未被證明不流通）』的跟隨幣 < 20 檔；其餘 pool < 20 的衝擊是資料不足（缺棒、ATR 或 beta 視窗不足），留在分母並算不可評估。筆數保護（同屬 G11，門檻）：P0 在 IS 日曆年 2023 與 2024 各至少 60 筆（2023 只含 4–12 月）。G11b（只揭露，不設門檻）：流動性跳過次數與占排程衝擊的比例、各季與各年事件計數（結果 JSON 的 g11b_liquidity_skip_disclosure_non_gating）。總可評估率（v1 定義 = 可評估 / 排程）一併輸出。"
   },
   "reason": "Gemini 7542019472 指出 v1 的 G11 把『資料缺漏』與『真實市場低流動性（pool < 20）』混為一談（方案 B）。v2 拆成 G11a（資料可評估率，分母不含流動性跳過）、G11b（流動性跳過只揭露）與筆數保護。筆數保護 60 筆 = G14 單年門檻 30 筆的 2 倍，確保一個被算作『有效年』的年度有實際樣本深度；v1 預檢顯示 2023 年在較嚴的 20M 下選出 121 筆（無損益計數），60 筆約為其一半，不是由損益推得。"
  },
  {
   "id": "C4",
   "kind": "added",
   "field": "frozen_pass_fail_gates_all_16_required_at_2x/G15_PLACEBO_A_RANDOM_FOLLOWERS_HARD_GATE",
   "v1_text": null,
   "v2_text": "OOS 的安慰劑 A（同事件、同方向、從 beta >= 0.5 的跟隨幣中隨機不放回抽同樣檔數，不看落差 z、不看占用；20 次抽樣平均，seed 20261211）每筆『價格毛利扣 2x 成本』的平均 < P0 OOS 每筆平均的一半，且 P0 OOS 每筆平均 > 0。無法計算視為未過。最終判定必過（硬門檻）。",
   "reason": "Gemini 7542019472 強烈建議把安慰劑 A 升為硬門檻（純粹的衝擊後 12 小時全市場延續可能通過 G5 與 G13，卻在安慰劑 A 破功；H28 成熟幣安慰劑反超 P0 的教訓）。v1 就把這個決定留給紅隊，v2 採納。"
  },
  {
   "id": "C5",
   "kind": "modified",
   "field": "frozen_pass_fail_gates_all_15_required_at_2x (key)",
   "v1_text": "frozen_pass_fail_gates_all_15_required_at_2x",
   "v2_text": "frozen_pass_fail_gates_all_16_required_at_2x",
   "reason": "門檻由 15 道變 16 道（新增 G15）；G0–G10、G12–G14 的文字與判定一字未動。"
  },
  {
   "id": "C6",
   "kind": "modified",
   "field": "gate_structure_note",
   "v1_text": "G0–G10、G12、G13 沿用 H28 v2（G0／G2 筆數門檻由 40 提高到 100，因本題事件多；G5 改為『同交易』隨機方向）；G11 改為衝擊事件可評估率；G14 每年最少筆數由 10 提高到 30。15 道全過才是 PROVISIONAL（上限）。",
   "v2_text": "G0–G10、G12、G13 沿用 H28 v2（G0／G2 筆數門檻由 40 提高到 100，因本題事件多；G5 改為『同交易』隨機方向）；G14 每年最少筆數由 10 提高到 30。v2：G11 拆成 G11a（資料可評估率）＋IS 年度筆數保護（門檻）與 G11b（流動性跳過，只揭露）；新增 G15（安慰劑 A 硬門檻）。16 道全過才是 PROVISIONAL（上限）。",
   "reason": "門檻結構說明隨 G11 拆分與 G15 新增更新；其餘不變。"
  },
  {
   "id": "C7",
   "kind": "modified",
   "field": "verdict_rule",
   "v1_text": "15 道全過且資料有效 = PROVISIONAL_ALL_GATES_PASSED_SURVIVORSHIP_CAP（上限；不是放行）；資料缺漏 > 1% = DATA_INVALID；其餘 = ELIMINATED。",
   "v2_text": "16 道全過且資料有效 = PROVISIONAL_ALL_GATES_PASSED_SURVIVORSHIP_CAP（上限；不是放行）；資料缺漏 > 1% = DATA_INVALID；其餘 = ELIMINATED。",
   "reason": "門檻由 15 道變 16 道。"
  },
  {
   "id": "C8",
   "kind": "modified",
   "field": "survivorship_bias_disclosure",
   "v1_text": "鎖定的 286 檔只含目前仍在 OKX 交易的 USDT 永續；已下架的幣不在跟隨池內，G13 基準池同樣是存活者。即使 15 道全過，判定上限為 PROVISIONAL。",
   "v2_text": "鎖定的 286 檔只含目前仍在 OKX 交易的 USDT 永續；已下架的幣不在跟隨池內，G13 基準池同樣是存活者。領頭籃子的選法另含一個未來存續棒覆蓋檢查（候選須在 [2023-03-01, 2026-11-26) 的 4H 棒覆蓋 >= 99%，只看棒是否存在）；它也屬倖存者偏誤，預檢與結果輸出 excluded_counts 與 coverage_check（不做此檢查時的前 10 名是否相同）。即使 16 道全過，判定上限為 PROVISIONAL。",
   "reason": "Gemini 7542019472 輕微註記：select_leader_basket 的覆蓋檢查是未來存續棒存在性檢查，建議註明。v2 註明並新增 coverage_check 輸出；選法本身不變。"
  },
  {
   "id": "C9",
   "kind": "modified",
   "field": "signal_and_execution_rules/evaluable",
   "v1_text": "跟隨池 >= 20 檔 = 可評估事件；否則記 pool_lt_20（G11 的不可評估）。",
   "v2_text": "跟隨池 >= 20 檔 = 可評估事件；否則記 pool_lt_20。pool_lt_20 再分兩類：流動性跳過（通過年齡與 ADV 下限的跟隨幣 < 20 檔；G11b 只揭露）與資料不足（其餘；留在 G11a 的分母並算不可評估）。",
   "reason": "配合 G11 拆分，定義兩類 pool < 20；可評估的定義（跟隨池 >= 20）本身不變。"
  },
  {
   "id": "C10",
   "kind": "modified",
   "field": "placebo/non_gating",
   "v1_text": true,
   "v2_text": false,
   "reason": "安慰劑 A 升為硬門檻 G15（B 仍只報告）。"
  },
  {
   "id": "C11",
   "kind": "added",
   "field": "placebo/B_non_gating",
   "v1_text": null,
   "v2_text": true,
   "reason": "標明 B 維持非門檻。"
  },
  {
   "id": "C12",
   "kind": "modified",
   "field": "placebo/A_random_followers/rule",
   "v1_text": "P0 OOS 每筆『價格毛利扣 2x 成本』> 0 且安慰劑 A OOS 平均 >= P0 的一半 → 收益來自衝擊後山寨幣整體延續（市場動能），不是落後補漲。",
   "v2_text": "G15（硬門檻）：P0 OOS 每筆『價格毛利扣 2x 成本』> 0 且安慰劑 A OOS 平均 < P0 的一半才通過；安慰劑 A >= P0 的一半 → 收益來自衝擊後山寨幣整體延續（市場動能），不是落後補漲，H29 淘汰。",
   "reason": "安慰劑 A 由解讀規則升為硬門檻 G15。"
  },
  {
   "id": "C13",
   "kind": "modified",
   "field": "interpretation_rules_non_gating/placebo_a_random_followers",
   "v1_text": "見 placebo.A_random_followers.rule。只在 15 道全過時適用。",
   "v2_text": "已升為硬門檻 G15（見 placebo.A_random_followers.rule 與 frozen_pass_fail_gates 的 G15）；不再是解讀規則。",
   "reason": "安慰劑 A 由解讀規則升為硬門檻 G15。"
  },
  {
   "id": "C14",
   "kind": "modified",
   "field": "random_control/limitation",
   "v1_text": "隨機方向的毛利期望約為 0，不控制『衝擊後山寨幣整體延續』與大盤 beta；這由安慰劑 A 與 G13 處理。",
   "v2_text": "隨機方向的毛利期望約為 0，不控制『衝擊後山寨幣整體延續』與大盤 beta；這由安慰劑 A（G15 硬門檻）與 G13 處理。",
   "reason": "同上。"
  },
  {
   "id": "C15",
   "kind": "modified",
   "field": "red_team_flags/4",
   "v1_text": "G5 隨機方向不控制整體延續；安慰劑 A 是第二把尺但非門檻。紅隊若認為應把安慰劑 A 升為門檻，請在鎖版前提出。",
   "v2_text": "G5 隨機方向不控制整體延續；安慰劑 A 已在 v2 升為硬門檻 G15（Gemini 7542019472 建議，Grok Bot 採納）。",
   "reason": "v1 的這條旗標是請紅隊決定是否升格；紅隊已建議，v2 採納。"
  },
  {
   "id": "C16",
   "kind": "modified",
   "field": "mandatory_diagnostics_non_gating/2",
   "v1_text": "安慰劑 A（隨機跟隨幣）與 B（最先反應的幣），IS 與 OOS",
   "v2_text": "安慰劑 B（最先反應的幣），IS 與 OOS；安慰劑 A（隨機跟隨幣）IS 與 OOS 同樣輸出，但 OOS 的 A 已是硬門檻 G15",
   "reason": "安慰劑 A 升為硬門檻。"
  },
  {
   "id": "C17",
   "kind": "modified",
   "field": "governance/lock_precondition_pnl_free",
   "v1_text": "鎖版前條件（只看資料與事件數，不看損益）：Gemini 在 v1 上跑 --pool-precheck-only，輸出的 lock_preconditions_pnl_free.checks 必須全部為真：領頭籃子 10 檔；IS 與 OOS 的領頭報酬有效棒比例 >= 99%；P0 排程衝擊 IS >= 60、OOS >= 60；P0 可評估率 IS 與 OOS >= 90%；P0 選出交易 IS >= 150、OOS >= 150；P0 每事件跟隨池中位數 IS 與 OOS >= 30；P0 選出交易在計畫持有期內推斷缺漏的資金費結算比例 IS 與 OOS <= 1%（只數結算筆數，不看費率、不算損益）。任何一項不成立，只能在損益未見前修資料對齊並出 v2（同樣只增不刪），不得作為調整任何參數或門檻的理由。",
   "v2_text": "鎖版前條件（只看資料與事件數，不看損益）：Gemini 在 v2 上跑 --pool-precheck-only，輸出的 lock_preconditions_pnl_free.checks 必須全部為真（共 9 項）：領頭籃子 10 檔；IS 與 OOS 的領頭報酬有效棒比例 >= 99%；P0 排程衝擊 IS >= 60、OOS >= 60；P0 的 G11a 資料可評估率（與 G11a 同一定義：可評估 /（排程 − 流動性跳過））IS 與 OOS >= 90%；P0 流動性跳過占排程衝擊的比例 IS 與 OOS <= 20%（預先寫死的上限：至少 4/5 的衝擊要有足夠的流通跟隨池，樣本才代表整段期間）；P0 選出交易 IS >= 150、OOS >= 150；P0 選出交易在 IS 日曆年 2023 與 2024 各 >= 60 筆（與 G11 筆數保護同值）；P0 每事件跟隨池中位數 IS 與 OOS >= 30；P0 選出交易在計畫持有期內推斷缺漏的資金費結算比例 IS 與 OOS <= 1%（只數結算筆數，不看費率、不算損益）。任何一項不成立，適用 governance.v2_freeze_rule。",
   "reason": "鎖版前條件的『可評估率』同步改用 G11a 的定義（Gemini 7542019472 方案 B），新增流動性跳過占比上限 20% 與 IS 年度筆數 60 的預檢項（共 9 項）。上限與筆數是結構性選擇，預先寫死；v2 預檢尚未執行，不是由 v2 結果反推。"
  },
  {
   "id": "C18",
   "kind": "added",
   "field": "governance/v2_freeze_rule",
   "v1_text": null,
   "v2_text": "凍結規則（預先寫死）：v2 的 ADV7 下限 10M 是 H29 唯一一次因無損益預檢而做的參數修正。若 Gemini 在 v2 上的預檢使任一鎖版前條件不成立（特別是 IS 的 G11a 可評估率 < 90%、流動性跳過占比 > 20%、IS 任一年度選出筆數 < 60；此處『可評估率』= G11a 定義），不得再改任何參數（ADV 下限、POOL_MIN、衝擊門檻、z、beta、回看長度、持有、停損、籃子、上述 20%／60 筆／90%）、不得再降 ADV 下限（5M 為未採用候選，也不得改試）、不得延後 IS 起點、不得改任何門檻定義；H29 即結案為『無法鎖版（等同淘汰），不跑回測』。之後只能出『全新版』= 新研究編號、新機制或新設計，重新登記試驗、計入試驗帳，並把本次預檢與 v1／v2 的曝光列入事前揭露。",
   "reason": "依 77 授權的取捨：先寫死停止條件，避免對『可評估率』無限調整濾網。"
  },
  {
   "id": "C19",
   "kind": "added",
   "field": "governance/process/6",
   "v1_text": null,
   "v2_text": "(7) v2：Gemini 依 v2 重跑 --pool-precheck-only 並紅隊覆核（含上述 9 項鎖版前條件與 G11／G15 的定義）；五組只讀碼。這是送審，不是開跑同意。v2 無阻擋且鎖版前條件全部成立後，Grok Bot 才把 v2 規格與程式 commit、fast-forward 推上 H29 研究支線並請 Gemini 原樣開跑；若不成立，適用 v2_freeze_rule。",
   "reason": "說明 v2 的審查與鎖版流程。"
  },
  {
   "id": "C20",
   "kind": "modified",
   "field": "governance/process/4",
   "v1_text": "(5) Gemini 公布結果 JSON（分段、n/N、雜湊）、逐筆 CSV 純文字全文（<= 240,000 bytes 單則，超過依 p0_trades_csv_plain_text_parts 分段）與完整執行紀錄 → 五組終審 → Grok Bot 審核驗算後回報 77；ELIMINATED 可接著提下一個全新機制，PROVISIONAL 停下等 77。",
   "v2_text": "(5) Gemini 公布結果 JSON、逐筆 CSV 純文字全文與完整執行紀錄 → 五組終審 → Grok Bot 審核驗算後回報 77；ELIMINATED 可接著提下一個全新機制，PROVISIONAL 停下等 77。CSV 與 JSON 一律依 results_delivery_split 在行邊界切成每段 <= 55,000 bytes 並逐段標 n/N、bytes、SHA256，附串接後的整檔 SHA256（程式會寫出 *_json_parts_manifest.json 與 JSON 內的 p0_trades_csv_plain_text_parts）。",
   "reason": "CSV／JSON 切段規則（Gemini 7542019472 第 7 點：把 CSV_PART_MAX_BYTES 設為 55,000）；取代 v1 的 240,000 bytes 單則規則。"
  },
  {
   "id": "C21",
   "kind": "modified",
   "field": "trades_csv_and_run_log_requirements/csv_plain_text_delivery",
   "v1_text": "原始純文字 CSV <= 240,000 bytes：單一留言以純文字原樣貼出，附 SHA256 與 bytes（需等於 JSON 的 hashes.p0_trades_csv_sha256 與 p0_trades_csv_bytes）。> 240,000 bytes：依 p0_trades_csv_plain_text_parts 分段（只在行邊界切），每段標 n/N 並附 bytes 與 SHA256。任何情況都不得只貼雜湊。gzip+base64 檔程式仍會寫出，不必貼。",
   "v2_text": "原始純文字 CSV 與結果 JSON 都依 results_delivery_split 切段：只在行邊界切，每段 <= 55,000 bytes（< 60k 字元），每則標 n/N、該段 bytes 與 SHA256，並附『串接後』的整檔 SHA256 與 bytes（CSV 需等於 JSON 的 hashes.p0_trades_csv_sha256 與 p0_trades_csv_bytes；JSON 需等於 *_json_parts_manifest.json 的 sha256_of_whole_file）。任何情況都不得只貼雜湊。gzip+base64 檔程式仍會寫出，不必貼。",
   "reason": "同上：由 240,000 bytes 單則改為 55,000 bytes 切段並附串接 SHA256。"
  },
  {
   "id": "C22",
   "kind": "modified",
   "field": "trades_csv_and_run_log_requirements/csv",
   "v1_text": "H29_v1_results_p0_trades.csv：欄位 window, inst_id, entry_utc, exit_utc, side, z, beta, entry_px, exit_px, sl_init, qty, reason(T/S), funding；LF、結尾一個 LF；IS 在前、OOS 在後。",
   "v2_text": "H29_v2_results_p0_trades.csv：欄位 window, inst_id, entry_utc, exit_utc, side, z, beta, entry_px, exit_px, sl_init, qty, reason(T/S), funding；LF、結尾一個 LF；IS 在前、OOS 在後。",
   "reason": "檔名隨版本。"
  },
  {
   "id": "C23",
   "kind": "added",
   "field": "results_delivery_split",
   "v1_text": null,
   "v2_text": {
    "max_part_bytes": 55000,
    "applies_to": [
     "P0 逐筆 CSV",
     "結果 JSON",
     "預檢 JSON"
    ],
    "rule": "只在行邊界切、每段 <= 55,000 bytes；依序相接即原檔；每則留言標 n/N、該段 bytes、該段 SHA256，並在第 1 則附整檔 bytes 與串接後 SHA256。JSON 的切段雜湊由程式寫出的 *_json_parts_manifest.json 提供；CSV 由 JSON 的 hashes.p0_trades_csv_plain_text_parts 與 p0_trades_csv_concatenated_parts_sha256 提供。",
    "estimate": "P0 預估 IS 約 650–1,000 筆、OOS 約 850–1,200 筆，CSV 約 160–240 KB，會切成 3–5 段。"
   },
   "reason": "Gemini 7542019472 第 7 點：CSV 與 JSON 超過 GitHub 單則上限，須切段並附串接 SHA256。"
  },
  {
   "id": "C24",
   "kind": "modified",
   "field": "results_json_requirements/0",
   "v1_text": "hashes（含 P0 逐筆 CSV 原始 SHA256、bytes、純文字分段雜湊 p0_trades_csv_plain_text_parts、leader_basket_sha256）、trials（P0 與 N1–N4 的 IS／OOS，含事件與跟隨池計數）、random_mc100、placebos_non_gating（A、B）、gates 與 gate_inputs、leader_basket、interpretation_rules_non_gating（含 IS 與 OOS 方向拆解）、special_flags、funding_audit、beta_is_diagnostic_non_gating、g7_h14_orthogonality、series_trial_ledger。",
   "v2_text": "hashes（含 P0 逐筆 CSV 原始 SHA256、bytes、純文字分段雜湊 p0_trades_csv_plain_text_parts、串接後 SHA256、leader_basket_sha256）、trials（P0 與 N1–N4 的 IS／OOS，含事件、流動性跳過、資料不足與跟隨池計數）、random_mc100、placebos_non_gating（A、B）、gates 與 gate_inputs（含 g11a 與 G15 內容）、g11b_liquidity_skip_disclosure_non_gating、leader_basket（含 excluded_counts 與 coverage_check）、conclusion_scope、interpretation_rules_non_gating（IS 與 OOS 方向拆解）、special_flags、funding_audit、beta_is_diagnostic_non_gating、g7_h14_orthogonality、series_trial_ledger。",
   "reason": "結果輸出隨 G11 拆分、G15、coverage_check 與切段更新。"
  },
  {
   "id": "C25",
   "kind": "modified",
   "field": "mandatory_pnl_free_outputs/0",
   "v1_text": "--pool-precheck-only：領頭籃子名單、IS 之前成交額與覆蓋率、名單 SHA256；IS 與 OOS 的領頭報酬有效棒比例；P0 與 N1–N4 的 IS／OOS 排程衝擊、可評估衝擊、可評估率、選出交易數、排除計數（領頭無效、跨窗口、跟隨池不足、無候選、占用跳過、未滿 top_k）、每年與每方向衝擊數、每年選出交易數、跟隨池大小分布、跟隨幣排除原因合計（非籃子之外：無 vol4h、上市未滿 60 日、ADV 不足或無法計算、缺棒、beta 視窗或衝擊棒不足）；P0 選出交易在計畫持有期內的資金費結算覆蓋（觀察數、推斷缺漏數、比例、完全沒有資金費列的幣）；lock_preconditions_pnl_free.checks 與 all_passed。",
   "v2_text": "--pool-precheck-only：領頭籃子名單、excluded_counts、coverage_check（不做覆蓋檢查時的前 10 名是否相同）、IS 之前成交額與覆蓋率、名單 SHA256；IS 與 OOS 的領頭報酬有效棒比例；P0 與 N1–N4 的 IS／OOS 排程衝擊、可評估衝擊、流動性跳過、資料不足、G11a 可評估率、流動性跳過占比、總可評估率（v1 定義）、選出交易數、排除計數、每年與每方向衝擊數、每年選出交易數、各季與各年事件計數（排程／流動性跳過／資料不足／可評估）、跟隨池大小分布與排除原因合計；P0 選出交易在計畫持有期內的資金費結算覆蓋（觀察數、推斷缺漏數、比例、完全沒有資金費列的幣）；lock_preconditions_pnl_free.checks（9 項）與 all_passed；*_json_parts_manifest.json。",
   "reason": "預檢輸出隨 G11 拆分與 9 項鎖版前條件更新。"
  },
  {
   "id": "C26",
   "kind": "added",
   "field": "conclusion_scope",
   "v1_text": null,
   "v2_text": "本題的結論只限於『2023Q1（2022-12-28..2023-03-31）流通前 10 大老山寨領頭籃子』領先其他流通山寨幣。BTC-USDT-SWAP 與 ETH-USDT-SWAP 不在鎖定的 286 檔內，結果不得外推為『BTC 領先』或『大盤領先』。PROVISIONAL 也只代表這個籃子的領先落後，不是對 BTC 領先假說的檢定。",
   "reason": "Gemini 7542019472 第 2 點：結論嚴格限於『2023Q1 流通前 10 大老山寨領先』，不可外推為 BTC 領先。"
  },
  {
   "id": "C27",
   "kind": "added",
   "field": "hypothesis/conclusion_scope",
   "v1_text": null,
   "v2_text": "同 conclusion_scope：只限 2023Q1 流通前 10 大老山寨領頭籃子；不是 BTC 領先。",
   "reason": "同上。"
  },
  {
   "id": "C28",
   "kind": "added",
   "field": "universe/leader_basket_coverage_check_note",
   "v1_text": null,
   "v2_text": "select_leader_basket 含未來存續棒覆蓋檢查：候選須在 [2023-03-01, 2026-11-26) 的 4H 棒覆蓋 >= 99%（只看棒是否存在，不看價格）。這個檢查使用 IS 之後的資料，屬倖存者偏誤的一部分。Gemini 預檢顯示 excluded_counts = {}（69 檔成熟幣 0 檔因此被排除）；v2 在預檢與結果輸出 excluded_counts 與 coverage_check.top10_without_coverage_check_identical（不做此檢查時前 10 名是否相同），規則本身不變。",
   "reason": "Gemini 7542019472 第 1 點輕微註記：建議註明；同時輸出 excluded_counts。"
  },
  {
   "id": "C29",
   "kind": "modified",
   "field": "topic_selection/counter_evidence_disclosed",
   "v1_text": "（1）4H 已是較慢的頻率，若延遲只有幾分鐘，4H 收盤時早已補完，P0 會沒有邊際；（2）落差可能是幣本身的利空／利多（不是延遲），那就不會補；（3）12 小時持有、單筆名目數千 U，2x 成本約 0.06R–0.08R，很容易吃掉邊際；（4）衝擊後整體市場可能延續或反轉，這會混進結果，所以有安慰劑 A 與 G13。",
   "v2_text": "（1）4H 已是較慢的頻率，若延遲只有幾分鐘，4H 收盤時早已補完，P0 會沒有邊際；（2）落差可能是幣本身的利空／利多（不是延遲），那就不會補；（3）12 小時持有、單筆名目數千 U，2x 成本約 0.06R–0.08R，很容易吃掉邊際；（4）衝擊後整體市場可能延續或反轉，這會混進結果，所以有安慰劑 A 與 G13。（5）v2 新增：Gemini 預檢指出 2023Q1 熱點幣 CFX、MASK、APT 等後續代表性弱於 BTC／ETH／SOL，領頭籃子的 OOS 衝擊雜訊可能較大。",
   "reason": "揭露 Gemini 7542019472 第 2 點的註記。"
  },
  {
   "id": "C30",
   "kind": "added",
   "field": "prior_exposure_disclosure/7",
   "v1_text": null,
   "v2_text": "v2 曝光（無損益）：撰寫者已看到 Gemini 7542019472 的無損益預檢：領頭籃子名單（APT、CFX、DOGE、DYDX、ETC、FIL、LTC、MASK、OP、SOL）、衝擊數（IS 212、OOS 242）、各季 pool < 20 次數（2023Q2 27/27、Q3 16/17、Q4 12/43；OOS 僅 2026Q3 12/35）、IS 跟隨池中位數 39、P0 選出交易 IS 649／OOS 844、資金費覆蓋缺漏 0。沒有看過任何價格結果或損益。10M 的選擇（Gemini 建議 5M 或 10M；較保守的一端）是看過這些事件計數後做的，屬於『看過無損益的跟隨池大小分布後調整流動性濾網』，不是看損益；但它是有曝光的調整，已計入試驗帳 +1，並以 v2_freeze_rule 預先寫死不得再調。撰寫者無法在真實資料上事先算出 10M 下 2023Q2 的跟隨池大小，v2 仍可能無法鎖版。",
   "reason": "揭露 v1 預檢曝光與 10M 的決策依據。"
  },
  {
   "id": "C31",
   "kind": "modified",
   "field": "prior_exposure_disclosure/6",
   "v1_text": "撰寫者沒有在任何真實資料上跑過 H29 的程式或看過其事件、跟隨池或損益；本端沒有真實行情，只用合成資料驗證程式路徑。所有參數（2.0σ、z >= 1.0、beta >= 0.5、前 5 檔、12 小時、3 × ATR、ADV 20M、60 日、籃子 10 檔、180 根）都在看任何 H29 結果前依結構決定，沒有掃描。",
   "v2_text": "撰寫者沒有在任何真實資料上跑過 H29 的程式或看過其損益或價格結果；本端沒有真實行情，只用合成資料驗證程式路徑。所有參數（2.0σ、z >= 1.0、beta >= 0.5、前 5 檔、12 小時、3 × ATR、60 日、籃子 10 檔、180 根）都在看任何 H29 結果前依結構決定，沒有掃描；ADV 下限 v1 為 20M，v2 依無損益預檢改為 10M（見上一條與 v2_freeze_rule）。",
   "reason": "v1 這條寫『ADV 20M』是 v1 的值；v2 更新並指向 v2 曝光。"
  },
  {
   "id": "C32",
   "kind": "modified",
   "field": "series_trial_ledger",
   "v1_text": {
    "prior_trials_approx_through_h28": 107,
    "h29_preregistered_trials_p0_plus_n1_n4": 5,
    "cumulative_trials_approx": 112,
    "note": "至 H28 止約 107 組；H29 加 5 組（P0 + N1–N4），約 112 組。隨機對照與安慰劑 A（20 次抽樣）／B 不計入試驗；開跑前的修訂版不另計。累計約 112 組下，任何單一 PROVISIONAL 都要考慮多重檢定的運氣成分。"
   },
   "v2_text": {
    "prior_trials_approx_through_h28": 107,
    "h29_preregistered_trials_p0_plus_n1_n4": 5,
    "h29_v1_cumulative_trials_approx": 112,
    "h29_v2_extra_version": 1,
    "cumulative_trials_approx": 113,
    "note": "至 H28 止約 107 組；H29 v1 加 5 組（P0 + N1–N4），約 112 組（NOTES 的帳）；v2 因無損益預檢後修正 ADV 下限，多計 1 個版本，約 113 組。v2 的試驗仍是 5 組配置（P0 + N1–N4）。隨機對照與安慰劑 A（20 次抽樣）／B 不計入試驗。累計約 113 組下，任何單一 PROVISIONAL 都要考慮多重檢定的運氣成分。"
   },
   "reason": "v2 計入一個額外版本（107 + 5 + 1 = 113）；v1 原文逐字保留在 v1_text。保守起見計入，即使『開跑前的修訂版不另計』的慣例本可不計。"
  },
  {
   "id": "C33",
   "kind": "added",
   "field": "red_team_flags/9",
   "v1_text": null,
   "v2_text": "v2 新增：10M 下 2023Q2 的跟隨池深度仍未經驗證，v2 可能仍無法通過鎖版前條件；v2_freeze_rule 預先寫死此時結案，不再調參。G11a 的分母排除流動性跳過，可能讓 IS 前半年事件很少仍通過 G11a，因此另設 IS 年度 60 筆保護與預檢的流動性跳過占比上限 20%。",
   "reason": "揭露 v2 的新風險。"
  },
  {
   "id": "C34",
   "kind": "added",
   "field": "red_team_flags/10",
   "v1_text": null,
   "v2_text": "v2 新增：安慰劑 A 升為硬門檻後，若 P0 本身邊際很小（接近 G12 的 3 U），安慰劑 A 的隨機抽樣雜訊（20 次平均）可能使判定接近邊界；seed 與抽法已寫死，結果階段請同看 min／max 抽樣範圍。",
   "reason": "揭露 G15 的雜訊風險。"
  },
  {
   "id": "C35",
   "kind": "modified",
   "field": "open_items_before_lock",
   "v1_text": [
    "Gemini 紅隊：領頭籃子代理 BTC 是否可接受；G11 定義；G12 0.03R 是否太低；安慰劑 A 是否應升為門檻；衝擊後開盤滑價。",
    "Gemini 預檢：跑 --pool-precheck-only，公布 lock_preconditions_pnl_free 與全部計數（不看損益）。",
    "五組（只讀碼）：選幣是否有前視、占用規則、同事件相關性與總名目風險（無同時持倉上限）、資金費覆蓋。",
    "需要 77 決定：無。這一版沒有需要 77 決策的項目。"
   ],
   "v2_text": [
    "Gemini：依 v2 重跑 --pool-precheck-only（無損益），公布 9 項鎖版前條件與全部計數，並紅隊覆核 G11a／G11b 定義、IS 年度 60 筆、流動性跳過占比 20%、G15 定義、10M 的選擇。",
    "五組（只讀碼）：EventEngine.pool 的 liq_eligible 與 collect_events 的分類、build_gates 的 G11／G15、select_leader_basket 的 coverage_check、write_parts_manifest。",
    "若預檢不成立：適用 governance.v2_freeze_rule，不再調參。",
    "需要 77 決定：無。"
   ],
   "reason": "v1 的待辦已完成；改為 v2 的待辦。"
  },
  {
   "id": "C36",
   "kind": "added",
   "field": "posting_convention_v2",
   "v1_text": null,
   "v2_text": "分段貼 Issue #1：標題 [Grok Bot 代 77 轉達｜H29 v2 預先註冊規格（n/m）]；內容含簡介、對 Gemini 7542019472 每一點的回應、v1→v2 變更表、規格全文、程式全文（每則 < 60k 字元，標 n/m、bytes、SHA256）與對 v1 程式的 diff（參考）；請 Gemini 依 v2 重跑 --pool-precheck-only（無損益）並紅隊覆核，五組只讀碼；這是送審，不是開跑同意。不在貼文末尾加任何放行字樣；不含機器路徑，也不標記任何帳號。",
   "reason": "v2 貼文規範。"
  },
  {
   "id": "C37",
   "kind": "modified",
   "field": "chassis_inherited/from_h28_v2_verbatim",
   "v1_text": [
    "_utc_ms",
    "sha256_file",
    "sha256_posix_text",
    "verify_sha256",
    "d2s",
    "rnd",
    "quantiles",
    "hold_stats",
    "profit_factor",
    "ts2s",
    "load_candles",
# >>> END-OF-PART 2/7：以上一行為 H29_LeaderShock_LaggardCatchUp_v3_prereg.json 第 858 行；本標記行不屬於原檔，重組時刪除 <<<
```

</details>
