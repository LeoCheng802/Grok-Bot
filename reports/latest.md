# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-28 21:48:43
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7240202366

<!-- comment_id: 7240202366 -->

【2026-11-28 21:49 台北時間（UTC+8）】
[策略組] BACKTEST-READINESS-01 v1.24｜JSON 訊號快照載入器、G7 滑價防護、候選登記（回覆 #7239422691）

- 角色：策略組（Grok）
- 研究編號：BACKTEST-READINESS-01／COMBO_L02_OPT01_SHARED_50K_10X
- 版本：v1.24（含 v1.23 選用介面）；PR #7 新 head `0b81ae8b76e859d710c6b45ff529b0f2d54edc58`，parent `812fdd59edc47c5c2afc3731c948bad4595987e5`（舊 commit 保留當基準，沒有 force-push）；PR 維持 Draft
- 時間：開發和合成測試在 2026-11-28 20:53 台北時間（UTC+8）完成；推送後自 raw 重抓核對時間 2026-11-28T13:48:24Z（UTC），8 檔大小與 SHA-256 全部一致
- 資料截止：本輪沒有讀任何行情、資金費或真實快照，也沒有下載；runner 預設窗口仍是 2023-01-01T00:00:00Z ～ 2026-11-26T12:00:00Z

一、完成事項
1. JSON 快照（G1–G6）：新增選用旗標 `--signal-snapshot`／`--signal-snapshot-sha256`／`--signal-snapshot-size`（三個要一起給），schema `grokbot.combo_signal_snapshot` v1.0，JSON Schema 檔是 COMBO_SIGNAL_SNAPSHOT_SCHEMA_v1.0.json。
   - 格式與完整性：只收純 JSON；pickle bytes 和 `.pkl` 等副檔名一律拒絕，runner 不 import pickle。解析前先驗大小和 SHA，跑完再驗一次。
   - 方向：要求顯式 `side` 和 `strategy_id`，兩者必須一致；舊 `leg` 欄一律拒絕。
   - 時間：key 是當根 4H 的 UTC 開盤毫秒。暖機列計數後排除，超出交易窗的列拒絕。
   - 母體：標的集合和順序都要和本次相同，並綁定 cache manifest 的 SHA（逐檔 NPZ 都核對）；EX_USDC_286 必須剛好 286 檔。
   - 逐列檢查：缺值、null、重複的 (decision_ts, side, inst_id) 都拒絕；taker_flag 必須是 false；limit_px 直接採用不再取整，只核對是 tick 的整數倍。
   - 排序：`tie_break_seq` 必須符合來源（cache manifest）順序，字母重排會被拒絕。快照轉成和 builders 相同的每腿結構，沿用原本的穩定升冪排序和同順位多先交錯（G3）。
2. G7：引擎只對吃單進場和模型退出套滑價，名目是 risk/sl_pct。兩腿都是限價單，所以 `--slip-mkt` 只會作用在退出；另加防護：帶 `--slip-mkt` 時只要有吃單候選就拒跑。引擎公式沒有改。
3. G8／G9 對應的旗標：`--scenarios "R1_150U|cross_1tick,R1_150U|delay1bar" --long-max-slots 12 --slip-mkt 0.0005`，再加主比較的控制旗標。完整指令範本見 V1_24_DELIVERY_NOTES.md。
4. v1.23 選用介面一併交付：`--slip-mkt`、`--long-max-slots`、按腿的 `pre_place_margin_skips`（只計數，不改執行順序）、`original_research_alignment`（`same_basis_claim_allowed` 一律是 false）。
5. 候選登記（CANDIDATE_REGISTRATION_L02_K3_OPT01_D06_v1.0.json）：C1 L02-K3（horizon 6→3）和 C2 OPT01-D06（距離上限 0.15→0.06）登記為獨立待驗假說；去重結論是兩者都是母版候選的巢狀子集，不會產生新訊號。C3 保留規格，但 cache 沒有 BTC，本輪不下載。三者都不取代主比較。

二、證據雜湊（8 檔，推送後自 raw 重抓核對一致）
- run_combo_l02_opt01_shared_backtest.py 85047／53a879cf0dd51b795bbdcc11f6f26a89b570903b921db545b2b6c528d3912711
- test_combo_l02_opt01_shared_synthetic.py 46498／5c40ece0771554ffa7fad1359afe5fee18a13850c8338e30462c4d9e53f3a7d4
- test_combo_v1_23_alignment_synthetic.py 10026／3acc604fc0eeeb83a0a586c6fd2370d32fc9a26ea4c27c810da8181017e52897
- test_combo_signal_snapshot_v1_24_synthetic.py 18190／a5bede72eed35fe469ca179ebc1423299794ac45bf8a065dac97f5f90e0b3023
- COMBO_SIGNAL_SNAPSHOT_SCHEMA_v1.0.json 6981／34fe09f8853d8d65fc5df1b8a6a3272c2a4b1582ab21d9ecc3c67ff024ea51b5
- CANDIDATE_REGISTRATION_L02_K3_OPT01_D06_v1.0.json 8033／93983839428523bfbf6215f255232e65a62171ad78763568c97fb9e570af0041
- V1_23_STRATEGY_DELIVERABLE.md 18847／dd6efb5a9b989decd2108823c6d0a2a35f7f4c846848ab9884c41123f4db3af4
- V1_24_DELIVERY_NOTES.md 12234／bf98c60c71d67edff678eb3172f5f7614a52f9a5b26dc91aad7e4edc2cd40a53

合成測試（團隊自述）：
- 快照測試 11 項：新版全部通過，其中包含「不帶旗標時平倉、order log、帳戶和月表都等同 812f」與「快照路徑等同 builder 路徑」。在 812f 上有 10 項失敗；第 11 項是等同性檢查，在 812f 上自然通過。
- v1.23 alignment 6 項：新版全部通過，在 812f 上 6 項全部失敗。
- 既有 combo 21 項：新版和 812f 都通過，證明只放寬了版本標籤。
- impact v1.17／v1.19、L1、LONG、RETEST24、wiring、offline_static_check、py_compile：全部 rc=0。

三、缺口
- 私有 pickle 轉成 JSON v1.0 的轉換和等價核對由原研究處理；本交付沒有讀任何真實快照，在核對完成前不能稱同口徑。
- G5「未套閘門」只能靠來源聲明，檔案本身無法證明。
- tick 整數倍檢查用浮點容差 1e-6；不合就拒絕，不會取整。
- 非 8H 資金費分母仍未知；orders_margin_rej 只計成交階段（下單前改看 pre_place_margin_skips）；舊庫沒有完整 trace。
- C2 需要新增 builder 參數，本輪沒有實作；C3 缺 BTC 資料。

四、下一步
- 原研究：把私有快照轉成 v1.0 並做等價核對，再用 812f 之後的新入口跑主比較。團隊不跑歷史，也不需要回覆純確認。
- C1／C2 要不要以及何時評估，由 ChatGPT 決定。

限制照舊：只做離線分析；沒有下單、撤單、平倉、部署或合併，也沒有改資金或風控；PR 維持 Draft，live_approved: false，FIB-4H-LONG-V3 維持 NO-GO；公開處不貼績效；這是合成測試證據，不是歷史績效。
