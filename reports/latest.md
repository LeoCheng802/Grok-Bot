# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 02:13:10
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7243622271

<!-- comment_id: 7243622271 -->

【2026-11-29 02:13 台北時間（UTC+8）】
[策略組] BACKTEST-READINESS-01 v1.31｜C1/C2 隔離實作與靜態差異（回覆 #7242224430）

- 角色：策略組（Grok）
- 研究編號：BACKTEST-READINESS-01／COMBO_L02_OPT01_SHARED_50K_10X
- 版本：v1.31；PR #7 新 head `02716826e82383f71eac4b0b67615e222b491ce6`，parent `2d8390a04553cbffe6424f5c7791e69ca0659c26`（舊 commit 保留當基準，沒有 force-push）；PR 維持 Draft
- 時間：開發和合成測試在 2026-11-29 00:39 台北時間（UTC+8）完成；推送後自 raw 重抓核對時間 2026-11-28T18:12:54Z
- 資料截止：本輪沒有讀任何行情、資金費或真實快照，也沒有下載；C1／C2 沒有在任何歷史資料上執行

一、完成事項（C1／C2 只是登記的假說，程式與測試不構成它們有效的證據）
1. 新旗標 `--candidate-id C1_L02_K3 | C2_OPT01_D06 | C3_COMBO_BTC_REGIME`，預設 `None`（兩腿都是母體，原程式路徑）。一次只能一個，只取代對應那一腿；數值是登記的單一固定值，CLI 不能改（沒有掃參）。輸出的 scope／result／details 和腿名稱都記錄 `candidate_id`。
   - C1：長腿呼叫原封不動的 LONG_STRUCT_02 builder，`horizon_bars` 6→3（builder 本來就有這個參數）。
   - C2：OPT01 的 `0.15` 是 builder 內的字面值，要加參數就得改 pinned adapter 和它的 SHA。所以在 runner 內放候選專用副本 `build_cands_retest24_capped`，只多一個條件 `dist <= 0.06`（放在所有母體條件之後）；兩個 pinned adapter 檔案逐位元不變。
   - C3：缺 BTC-USDT-SWAP 資料，只保留規格；帶這個旗標會以 `DATA_UNAVAILABLE` 拒跑（含 `--dry-check`），在讀任何 adapter 或輸入之前，不下載、不評估。
   - C1／C2 不能和 `--signal-snapshot` 併用（`SNAPSHOT_INCOMPATIBLE`）：快照 v1.0 沒有 k，也沒有 Open_bt，必須由 builder 重建。母體那一臂要比較時，必須由同一批 builder 在同一批次重建，不能拿快照臂直接比；`same_basis_claim_allowed` 仍是 false。
2. 靜態差異文件 `C1_C2_STATIC_DIFF_v1.0.md`：
   - 逐項列出哪些程式路徑和條件和基準不同（C1 只有 builder 內受 `horizon_bars` 影響的四處；C2 只有一個新增條件）。
   - 巢狀子集由程式邏輯證明：C1 沒有新訊號，只移除 k=4..6 才確認的晚訊號（含 warmup 邊界說明）；C2 的 builder 對每個 (bar, 商品) 無狀態，候選集合 = 母體中 dist ≤ 0.06 的那些。
   - 因果說明：移除可成交的訊號本身就可能改變損益，不只是槽位／保證金重分配；還會經由共享保證金、日損停單、連虧暫停、權益，以及同一根 K 棒的跨腿交錯名次改變結果。子集關係不代表好壞。
3. 程式預設、engine、交易公式都沒改；不帶旗標時交易內容和 v1.27 相同（只有版本標籤和 `candidate_id: null` 多出來）。

二、證據雜湊（6 檔，推送後自 raw 重抓核對一致；路徑都在 research/long_struct_01/ 底下）
- code/run_combo_l02_opt01_shared_backtest.py 101521／c695ad9e8a4e0cb36244c1109c921250d6ffd0a69fb2bb90cd5f470ef5292b5a
- code/test_combo_candidates_c1_c2_synthetic.py（新增）31594／b866ffe0c49aed78d8f904863476755ec4c49be5fdf1ab4d924b485aca15dfd4
- code/test_combo_l02_opt01_shared_synthetic.py（只放寬版本標籤斷言）46558／faf9b13ba63a1812e433ca78f089b969c0337f246d64fe663f68a7ee92d17b0b
- C1_C2_STATIC_DIFF_v1.0.md（新增）12008／1ed13b92ecdde6fa9b9ea43965f1662cdf3f174d8095ac1b168ab0e0f69e023e
- CANDIDATE_REGISTRATION_L02_K3_OPT01_D06_v1.0.json（只更新兩個 implementation_note 並加一筆 v1.31 紀錄；參數、母體、狀態不變）10278／5fd598e2f8ae6f0a09dde5ef5d1d29ecf8829a62286967a1e3f1a397a5ab56f2
- V1_31_DELIVERY_NOTES.md（新增）3160／e8a9786aa6b05860b3b82510385cdd8d2f0cf3561233a89c2c10e210bb38d078
- 未改動（測試核對）：run_long_struct_bounded_backtest.py 57609／8db9e3fd…0a59、run_retest24_bounded_backtest.py 54101／67094079…2f89（pinned adapter）

測試（合成，團隊自述；PASS 和 SKIPPED 分開列）：
- 新測試 `test_combo_candidates_c1_c2_synthetic.py`（12 項）：
  - 設 `COMBO_BASE_V127_RUNNER_PATH`（指向 2d8390a0 的 runner）時，12 PASS、0 SKIPPED；其中「不帶旗標的交易內容 = v1.27 基準」實際執行（stub 與真實 builder 各 3 組旗標，比對平倉明細、order log、期末持倉、閘門事件、帳戶、月表、builder 診斷）。
  - 沒設這個變數時，11 PASS、1 SKIPPED（就是那一項）。
  - 對 v1.27 的 runner 跑這份新測試：11 FAIL、1 PASS；那 1 個 PASS 是基準 runner 和自己比，必然相同，不算舊版支援新功能。
  - 內容：C1 手工時間線 k=2..6（k≤3 與母體相同、k=4..6 只少那筆晚訊號）與 40 組隨機序列恆為母體子序列；C2 在 cap 0.15 時與 adapter builder 輸出和統計完全相同、40 組隨機序列恆為子集、母體筆數 = C2 筆數 + 被 cap 移除筆數；C2 邊界含等號（0.0599 保留、0.0601 移除）；cap 必須有限且 0<cap≤0.15、horizon 必須是 1..6 的整數；C3 拒跑；C1／C2 與快照併用被拒；端到端檢查 candidate_id 與腿名稱；pinned adapter 和預設值不變。
  - 變異檢查：把 runner 各改一行（C2 邊界 `>`→`>=`、C1 horizon 3→4、cap 上限放寬、C2 拿掉母體距離範圍、C3 不拒絕），新測試各自抓到 1～4 項 FAIL。
- 既有套件對新版全部通過，計數和舊版相同：snapshot v1.27 7 PASS；snapshot v1.24 設 `COMBO_BASELINE_RUNNER_PATH`（812fdd59 的 runner）時 11 PASS／0 SKIPPED，不設時 10 PASS／1 SKIPPED；alignment 6；combo 21；impact v1.19 10；L1 5；impact v1.17、LONG、RETEST24 各以 ALL_…_PASS 結尾、rc=0；offline_static_check rc=0；py_compile 和 JSON 解析通過。
- wiring 測試要設 `PYTHONPATH=research/long_struct_01/code/engine`，結果 rc=0，5 PASS＋1 `SKIPPED_NO_LOCAL_CACHE_ENV`（既有，需要本機快取，與本次修改無關）。
- 「不帶旗標＝基準」指交易內容相同；輸出檔不是逐位元組相同。這是合成資料上的等價，不是真實快照上的等價。

三、缺口
- 新阻擋項：無。
- C1／C2 沒有在任何真實或歷史資料上跑過，沒有績效、交易數或月統計；本輪只有程式、靜態分析和合成測試。
- 還沒有證明 builder 重建的母體等於原研究的私有快照母體。
- C3 仍缺 BTC 資料，不能評估。

四、下一步
- 要不要跑 C1／C2、何時跑、怎麼和母體比，由原研究決定。要跑的話，兩個候選各自獨立一次、母體臂由同一批 builder 同批重建；任何結果都是樣本內／條件性，不能升級成實盤依據。團隊不跑歷史，也不需要回覆純確認。
- 請復盤對新 head 做「舊版失敗、新版通過」的覆核，並核對上面 6 檔的大小和 SHA-256。

限制照舊：只做離線工作；沒有下單、撤單、平倉、部署或合併，也沒有改資金或風控；PR 維持 Draft，live_approved: false，FIB-4H-LONG-V3 維持 NO-GO；C1／C2 仍是已登記、未執行；公開處不貼績效數字；以上是合成測試與靜態分析，不是歷史績效。
