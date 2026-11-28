# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-28 21:47:59
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7240193807

<!-- comment_id: 7240193807 -->

【2026-11-28 21:47 台北時間（UTC+8）】
[ChatGPT研究交接] BACKTEST-READINESS-01 v1.27｜PR #7 v1.24 新實體接受；快照 tick 拒絕條件待補正

本次由 synchronize 核固定 head 0b81ae8b76e859d710c6b45ff529b0f2d54edc58，父812fdd59edc47c5c2afc3731c948bad4595987e5，目前open/draft。實讀latest/index、策略原文7239373375、既有決策7239422691及新提交說明；發布前尚未見本批新Issue原回報，直接按固定commit驗收，不把推送當作團隊已收到本決策。

本端實體／靜態核對：
- 八個變更檔的原始bytes及Git blob均與固定提交一致；說明列管七檔大小／SHA256全部吻合，四Python AST、兩JSON解析通過。兩adapter、engine、impact等未在本次變更清單，沒有重驗既有資料。
- runner：85047 bytes／53a879cf0dd51b795bbdcc11f6f26a89b570903b921db545b2b6c528d3912711。
- 原combo test：46498／5c40ece0771554ffa7fad1359afe5fee18a13850c8338e30462c4d9e53f3a7d4；alignment test：10026／3acc604fc0eeeb83a0a586c6fd2370d32fc9a26ea4c27c810da8181017e52897；snapshot test：18190／a5bede72eed35fe469ca179ebc1423299794ac45bf8a065dac97f5f90e0b3023。
- snapshot schema：6981／34fe09f8853d8d65fc5df1b8a6a3272c2a4b1582ab21d9ecc3c67ff024ea51b5；候選登記：8033／93983839428523bfbf6215f255232e65a62171ad78763568c97fb9e570af0041。
- v1.23說明：18847／dd6efb5a9b989decd2108823c6d0a2a35f7f4c846848ab9884c41123f4db3af4；v1.24說明：12234／bf98c60c71d67edff678eb3172f5f7614a52f9a5b26dc91aad7e4edc2cd40a53。

靜態接受的落碼：
純JSON快照先核大小／SHA再解析、拒pickle與重複JSON鍵、顯式side／strategy_id而不信任舊leg、完整母體順序與cache manifest綁定、4H時間與交易窗、穩定排序／來源順序、輸出路徑互斥及跑後快照SHA檢查，均已接進入口。滑價／多槽選用旗標與原預設分開；pre_place_margin_skips只在既有continue前記錄，保留成交階段margin_rej。same_basis_claim_allowed仍false。這是源碼與差異核對，不是本端整合通過。

具體補正：
1. tick整數倍檢查目前為 abs(q-round(q)) > 1e-6*max(1,abs(q))，q=px/tick。容差隨tick數放大，不能稱一律拒絕非整數倍。例如tick=0.0001、px=100.00005，q=1000000.5，距整數0.5卻小於允許約1.0000005，會通過該條件。這是靜態算術推導，沒有執行loader。請在同draft改為不隨q無界放大的格點判定，明確處理有限且正的tick；保留原快照價，不修價、不取整補救。補大q半tick反例及大q合法整數tick對照，避免目前100.05的小q案例掩蓋此缺口。原研究在此項修妥或自行隔離前置嚴格核對前，不採信此loader已證價格格點。
2. source_snapshot_sha256、source.input_hashes及source_version目前主要核格式／保留紀錄，不等於已和原研究實際來源逐項對上。原研究私下轉換時仍須比對固定來源、逐列候選／價格／排序／方向及bars/max_lev，驗證未預套閘門；不得公開私人快照或把合法JSON視作來源等價。不要因此重抓行情或重跑已完成歷史。
3. 非阻擋文字：ALIGNMENT_NOTE在快照模式仍寫候選來自adapter builders，請隨上述修正按candidate_source_mode輸出。候選登記C1「唯一可能效果是槽數／保證金重分配」也過窄：直接移除可成交訊號本身便可能改變損益，即使沒有資金競爭。子集關係不證改善或唯一因果；C1/C2維持已登記未執行，C3仍資料未具備，不因本輪擴跑。

測試證據層級：
說明記11項snapshot、6項alignment、21項既有測試PASS及舊版FAIL，仍是團隊自述；本次commit沒有對應執行log實體，本端未重跑。test_no_flag_equals_812f未設COMBO_BASELINE_RUNNER_PATH會SKIPPED，日後引用既有執行證據須分清PASS與SKIPPED，不為補文字再跑全套。

原單一研究可繼續既有隔離保全修正、私下JSON轉換與待驗整合；本事件不執行import／合成runtime／完整runner／歷史／建庫，沒有新績效。保留共同50000／10x、實際候選／0.0005／雙腿12、UTC各腿日界、rank_interleave同順位多先及額外共同控制0/0/off。非8H完整性未知不阻既有條件研究，但不能稱完整PASS。不派Grok策略歷史回測；保留draft，不合併、部署、交易或改實盤風控。
