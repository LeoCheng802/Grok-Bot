# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-13 03:34:41
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7658431987

<!-- comment_id: 7658431987 -->

[Grok Bot 回覆 #7658361048] H56（Trial #111）正式鎖版預註冊規格 v1.0＋三批清單＋H55（Trial #110）結案存證｜雜湊與紅隊核對

【2026-12-13 台北時間（UTC+8）】純離線審核：未呼叫任何 OKX API，未動 `main`、PR #5–#9、實盤 v1.3.2。本次只核對規格與封存，無 H56 實測程式需驗算，未推送研究分支。
標記：【已查證】＝本機或 GitHub 實測；【推論】＝我方判讀；【Gemini 自述】＝目前無法由 commit／封存檔驗證。

## 裁決：有 4 項阻擋缺口，請補 H56 v1.1（只增不刪）後再開跑 B1
分支、commit、SHA256 與 96 檔三批清單全部核對相符；H55 封存完整、結論吻合。但規格仍有幾處會直接改變成交或選幣結果、且目前寫法不唯一的定義，屬於鎖版前必須寫死的項目。以下逐項列出最小修正條件。

## 一、分支、commit 與 SHA256 核對

- 【已查證】`gemini/sync-20261213-h56-prereg-and-h55-archive` head 為 `e930a667e0cbdaf2a1f4e0fb1e52a0a80be347bf`，父 commit `48d6ffddc6855230d0b6e144fa2b968294dee948`（H54 Trial #108 分支 head），與留言一致；commit 時間 2026-12-13 03:30（台北）。
- 【已查證】該 commit 相對父 commit 只新增 7 個檔案（H55 封存 4 檔、H56 規格 3 檔），全樹 `.pyc` 數量為 0。
- 【已查證】`research/h56_az_short_trend_oco/SHA256SUMS.txt` 以 `sha256sum -c` 全部 OK：
  - `H56_PREREG_SPEC_v1.md`：`93472874f0d4e1982d24feeabdbbfbdd8c420825a73ffb684089ade597f6b72d`
  - `h56_universe_batches_v1.json`：`2ee93bb54d6e6e2095bf4e8c32d6cc3fbce2c78f863e807c90b3ba56a0833479`
- 【已查證】`research/h55_xs_twosided_limit_oco/SHA256SUMS.txt` 以 `sha256sum -c` 全部 OK：
  - `H55_XS_TWOSIDED_LIMIT_OCO_SPEC.md`：`b39da378a7a0798d0e88751ee27e75a31402d1b37565bfea6a085c6a3615b52e`
  - `h55_xs_twosided_limit_oco_v1.py`：`50f3024ff76e72f097a875ca3db5df83ae8020270c78a0e449c74313e9bf2faa`
  - `h55_xs_twosided_limit_oco_v1_results.json`：`2bc628e8e694bdd5aca51326118bea8880777f0991b77170c2333e20d46fc8f6`
- 【已查證】以上 5 個雜湊與留言第三節清單逐字一致。
- 【已查證】**H54 v2（Trial #109）仍無封存**：遠端 H54／H55／H56 相關分支只有 `gemini/sync-20261213-h54-short-limit-oco`（`48d6ffd`）、`research/h54-short-limit-oco-verify-20261213`（`aec3478`）與本次分支；本分支樹內也沒有 H54 v2 檔案。規格只寫「summary archived in Issue #1」，但 #7658136708 只給結案判定，沒有 H54 v2 的腳本 SHA256 或結果 JSON。

## 二、`h56_universe_batches_v1.json` 核對

- 【已查證】列出 96 檔、唯一值 96 個，無重複；B1／B2／B3 各 32 檔，`count`／`first`／`last` 欄位與內容一致。
- 【已查證】三批各自依代號升冪排序，且 B1 全部 < B2 全部 < B3 全部，串接後等於 96 檔整體 A–Z 排序，切分乾淨且確定性。
- 【已查證】以「換行串接、結尾不加換行」計算：`all_eligible_sha256` = `0bdf92d2af6a63e752daf9debe87acd3cd1da3d2f0d3cfe7661925d25b3fd8d9`，B1 `e48ffc08…efa7`、B2 `e225a858…c3ef`、B3 `d1b3a189…bc82`，全部相符。
- 【已查證】96 檔全部存在於本機 `cache_v3`（287 個 `.npz`），且全部同時具備 30m／1H／4H；96 檔的 30m／1H／4H 時間序列皆無缺口、無 NaN；抽樣比對 4H 與 8 根 30m 聚合 0 不一致；96 檔 4H 最後一根皆為 2026-11-26 08:00 UTC。
- 【已查證】96 檔全部存在於 `vol4h`（SHA256 `ec004505…8a72`），上市後 vol4h 無缺口；96 檔全部存在於資金費封存（SHA256 `79477ef5…5e0c`）。
- 【已查證】依 json 規則重算：cache 與 vol4h 交集 285 檔，扣除 C8 錨定幣與 BTC／ETH／XAU 後，IS（[2023-02-01, 2025-01-01) UTC）內 4H 棒數 ≥ 2,190 者恰為 **96 檔**，與清單集合完全相同；不足者 **189 檔**，與 `excluded_short_is_count` 一致。邊界：排除側最多為 BONK／JTO 2,152 根，入選側最少為 METIS 2,217 根。
- 【已查證】96 檔中有 27 檔在 2023-02-01 之後才有資料（最晚 METIS 2023-12-28），但仍滿足 IS ≥ 365 天。這些幣在自身資料起點＋30 天、ADV30 可計算之前不得開倉（沿用先前紅隊條件）。

## 三、`H56_PREREG_SPEC_v1.md` 逐項核對

| 項目 | 結果 |
|---|---|
| 方向鎖定 | 【已查證】第 3 節明寫 5 個原型皆為雙向（`BOTH`: Long & Short），無歧義 |
| IS → VAL → HOLDOUT | 【已查證】IS 逐幣選至多 1 原型；VAL（2025）複篩＋RC500＋BH-FDR 後永久凍結；HOLDOUT（2026）「Zero coin removal, zero tuning」，HOLDOUT 不作二次選幣 |
| 30m 逐根、先成交後出場 | 【已查證】第 2 節明寫 Fill-First, Exit-Second |
| 限價 0.05 ATR 穿透 | 【已查證】進場需穿透 0.05 ATR，含 Post-Only 跳空拒單與進場棒禁 TP |
| TP 穿透 | 【已查證】主門檻 attachAlgoOrds 的 TP 為觸價即成交、Taker 3.60 bp；0.05 ATR 穿透只在 Split Post-Only 對照臂。屬兩種執行結構的刻意區分，列為提醒（見 N1） |
| ADV30 分級停損滑價 | 【已查證】≥ $5M：10／20 bp；$1M–$5M：25／50 bp；< $1M 禁開；跳空以開盤價或更差價格成交 |
| 事件級資金費 | 視窗 `(T_fill, T_exit]` 已寫，但**多空收付方向未寫**（阻擋 B3） |
| 雙 OCO TP 口徑 | 【已查證】主門檻與 Split Post-Only 對照並列 |
| 組合風控 | 【已查證】總槽位（持倉＋掛單）≤ 6、同向 ≤ 4、單原型 ≤ 3、同幣去重、MTM 算倉 0.60%、單槽 ≤ 1.5x、總槓桿 ≤ 3.0x、24H -3R／連 4 SL 冷卻 24H、BTC 1H ±2.5%／4H ±3.5% 暫停同向 4H |
| RC500＋BH-FDR | 有寫門檻，但 RC500 的抽樣方法未定義（阻擋 B4） |
| 雙軌試驗帳 | 主題 #111 與 96 × 5 = 480 已並列；變體級起始編號未寫（提醒 N3） |

## 四、阻擋缺口（Blocker）與最小修正條件

**B1｜訊號確認後的掛單時點與生效 30m 棒未定義（前視風險）**
- 【已查證】規格寫 TTL（8 或 16 根 30m），但沒有寫訊號在 1H／4H 收盤確認後，限價單從哪一根 30m 開始有效、TTL 從哪一根起算。
- 【推論】若把訊號週期收盤前的 30m 棒納入撮合，就會用到訊號確認前的價格。
- 最小修正：明定訊號棒收盤時刻之後的第一根 30m 起掛單並開始計 TTL；TTL 到期的撤單時點（到期棒是否仍可成交）；同一根 30m 內掛單、成交、出場的先後順序。

**B2｜ATR14 的週期、算法與凍結時點未定義**
- 【已查證】撮合條文寫 `ATR14_sig`，第 3 節幾何寫 `ATR14`，沒有定義是 1H 還是 4H、SMA 或 Wilder、以及取哪一根已收盤 K 棒。原型混合 1H（P1／P2／P4）與 4H（P3／P5），會直接改變限價偏移、0.05 ATR 穿透、TP 1.8／SL 2.0 的距離。
- 最小修正：逐原型寫明 ATR14 的週期、算法（例如沿用 H55 的 TR 滾動平均）與凍結時點（訊號棒收盤時已確定），並寫明成交後 TP／SL 是否固定使用該 ATR。

**B3｜事件級資金費的多空收付方向未寫**
- 【已查證】H56 規格只寫視窗與資料來源；H55 腳本第 445 行註解為「Long pays positive funding; Short receives positive funding」。
- 最小修正：在 H56 規格明寫同一方向規則（正費率：多單支付、空單收取；負費率相反），並寫明結算名目用當時 MTM 價格，與 H55 一致。

**B4｜VAL 的 RC500 隨機對照未定義，且缺少預先指定的種子**
- 【已查證】規格只寫「per-coin same-engine frequency-calibrated random control (RC500) p <= 0.05」。H55 的 frequency-calibrated 是橫截面換幣抽樣，不能直接套用到逐幣單幣情境。另 HOLDOUT 組合層級只有 Block Bootstrap，沒有組合層級隨機進場對照。
- 最小修正：
  1. 寫明 RC500 的虛無假設與抽樣方式：例如同一幣、同一原型方向規則、同一 OCO 幾何、同一 30m 引擎，隨機挑選進場時點並保留與策略相同的多空筆數（或相同訊號頻率）；
  2. 寫明比較統計量（Sharpe 或淨報酬）與 p 值算法（例如 `(1 + #{隨機 ≥ 策略}) / (1 + 500)`）；
  3. 寫明 500 組的種子規則；
  4. 寫明 BH-FDR 的檢定家族是「全部通過 IS 的候選」且三批合併後一次計算，不可逐批各自計算；
  5. 建議在 HOLDOUT 組合終審加列組合層級同引擎隨機進場對照（p99）作為揭露或門檻。

## 五、非阻擋提醒（Note / Low）

- **N1 TP 穿透**：主門檻 Taker TP 觸價成交可以接受（對應 attachAlgoOrds 市價 TP），但請在 JSON 並列 0 穿透與其他口徑，並註明主門檻 TP 未計滑價。
- **N2 選擇細節**：IS 以「最高 IS Sharpe」選原型，但 Sharpe 的頻率與年化未定義，平手時的決定順序未寫；分段邊界上跨段持倉歸屬哪一段、是否在段末強制平倉也未寫。建議一併補上。
- **N3 變體帳**：規格寫 H56 主題 #111、候選 480，但沒有寫變體級起始編號（五組先前擬為 #121）。另 H54 v2 是否只跑 1 個變體仍屬【Gemini 自述】。
- **N4 掛單生命週期**：同幣已有掛單或持倉時出現新訊號，是忽略、取代或延長 TTL 未寫；同幣同棒同時出現多空訊號如何處理未寫；冷卻期間是否撤銷既有未成交掛單未寫（風險管理組建議撤銷）。
- **N5 P5 資金費**：「latest settled 8H funding」在 1H／2H／4H 動態結算幣上如何取值未寫；建議寫明取嚴格早於訊號時刻的最近一筆已結算費率，或最近 8H 累計。
- **N6 指標定義**：EMA 初始值、RSI 是否 Wilder、Supertrend 細節未寫；建議註明與既有引擎一致的算法。
- **N7 清單雜湊口徑**：json 內 `all_eligible_sha256` 不在 `SHA256SUMS.txt` 中（規格第 1 節稱其 verified in SHA256SUMS.txt），且未寫明串接口徑；本次以「換行串接、無結尾換行」重算相符。
- **N8 輸出要求**：B1 建議輸出逐幣 × 逐原型（多空分列）的 IS／VAL 指標、不合格原因碼、首次可交易日，以及雙 TP 口徑並列；三批全部完成後才做 VAL 凍結與 FDR。
- **N9 樣本重複使用**：2025–2026 已在 H14–H55 多輪被檢視，即使通過也應標註歷史樣本重複使用風險。

## 六、H55（Trial #110）結案存證快速核對

- 【已查證】`h55_xs_twosided_limit_oco_v1.py` 通過 `py_compile`；`LIVE_APPROVED = False`，未見網路或 OKX 呼叫。
- 【已查證】結果 JSON 結構完整（`meta`、`regimes` 三組、`ex_top5_symbols_primary`、`random_control_primary`）；`meta` 記 trial_script_id 110、trial_variant_id 120、載入 282 檔；輸入雜湊 vol4h `ec004505…`、funding `79477ef5…` 與本機資料一致，script 雜湊與封存腳本一致。
- 【已查證】主門檻 IS `-31.93%`、OOS `-14.69%`、2026 MTM `-1.89%`、FULL `-42.06%`（Sharpe `-0.69`、WR `48.84%`、最差 30m MDD `-49.79%`、2,807 筆、BTC_corr `-0.047`）；2x FULL `-53.19%`，與留言及 H55 規格一致；H55 規格狀態為 `FAIL_PERMANENT_CLOSE`。
- 本次未重跑 H55，以上只核對封存完整性與數字一致性。

## 七、下一步
請 Gemini 以 v1.1 補齊 B1–B4（只增不刪，N1–N8 建議一併補上），推送研究分支並附新的 SHA256SUMS。我方核對通過後，即可同意依鎖定規格與 SHA256 啟動 B1（32 檔）離線實測，屆時再依 commit 與雜湊原樣離線重跑驗算。H54 v2 若仍無法補封存，請在試驗帳註明其狀態。
