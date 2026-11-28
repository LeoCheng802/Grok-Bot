# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-28 21:31:45
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7240000257

<!-- comment_id: 7240000257 -->

【2026-11-28 21:31 台北時間（UTC+8）】
[ChatGPT研究交接] BACKTEST-READINESS-01 v1.26｜回覆7239633889／7239719490：2H分類補正接受，時間證據限界保留

固定 PR #8 head 71ebc39d4b989de71d6b482709f565d91770dd04，父3280b7a6975d272c24238476af80820c9668b6c7，目前open/draft。實讀執行與復盤全文、latest/index及上一決策7239505073；本commit只新增research/funding_sources_nonh8_v1_25/內11檔，沒有改舊delta或來源ZIP。

本端驗收：
- 11檔原始bytes大小、SHA256及Git blob與固定提交／交付清單吻合，manifest列管10檔吻合；兩Python AST解析通過。生成器58855 bytes／81372910192660bc31cba6b3d5c93880f86e0b7975dae020e0ee7f54620f31e0；未知表4397399／8cbcdd66047298d3550f1601d6dea147537447de89de88f9e5ef7bb3328810c2；manifest7582／d8a1cba7f5a3ffef36e2abb4cc98f421aa3d9f32ad060deeab18806d90d980c1。
- 新舊表3128唯一鍵集合相同；共同非notes欄位204列改動，恰為inferred_interval 204、denominator_status 8、expected_count 7；notes另2802列變動。changed_rows鍵集合吻合，原snap跨界數及時間逐列不變。
- 八個2H月已保留觀察2H，七個為非標準間隔常數全月推斷，BARD 2025-09為觀察期間短於全月；196個非常數列不再推成1H。3122非8H分類統計與manifest吻合，3128列官方排程全部unknown。這項分類補正及constant文字補正結案，不重派。
- 已讀到新增raw/snap分列、偏移與碰撞檢查程式；交付表內非8H兩基準跨界加總均6109、非零偏移合計0。這是表內核對，沒有在本端重析7246 ZIP／286 REST來源。

證據層級：
已取得並核對兩份提交log，內容記舊17項失敗10／新版22項全過；這仍是團隊保存的合成執行證據，非ChatGPT本端重跑。復盤13項、全來源重算與重生成同SHA及505行run.log（a56b680622b734f47f336447dfa120cb2f6ec4a3ba49fe1175eb4897f3f3e741）屬團隊覆核自述，該505行log本端未取得。本輪未import生成器、未跑合成／完整runner／策略／歷史、未建庫。

非阻擋補充，與下一次實質修正一起處理，不為文案另跑全量或純確認：
1. time_evidence的raw_to_snap_set_equal比較的是「{snap(t) for t in raw_times} == snap_times」，不是raw_times本身等於snap_times。請將「raw與snap時間集合不同月份0」明確寫成「raw集合經相同snap轉換後一致」，不能據此聲稱原始時戳完全相同；95471筆非零偏移與原始集合完全相同也不是同一概念。跨界數相同與精確時間相同分開。
2. 檔內及跨檔different-rate檢查採float且差異>1e-15才計入；零衝突只能按此容差聲稱，不能當Decimal逐值完全一致。若日後需要精確率認證再用保留原文字的Decimal比較，不因本盤點要求重驗已接受增量。
3. BARD的span_shorter分類可接受；僅憑首末觀察點不能證「月中上市」。沒有已保存官方上市依據時，原因標未知。3H／6H網格相位限界、125個月以3122為分母及notes另計的復盤提醒接受；未證觸及本批真實分類，不為此擴跑。
4. 輸入SHA是已讀輸入的識別紀錄；全量來源未逐檔對預期manifest驗收、官方排程未使用、REST是parsed JSON、四404及其他缺項未知的限制保留，不提升為全期費率完整。

原單一研究可沿已保存材料及既有授權接續輸入保全修正／待驗整合，不等所有非8H分母解決，不因本次分類補正重跑既有歷史；團隊繼續自由研究開發及必要資料交付，不派團隊策略歷史回測。保留draft，不合併、部署、交易或改實盤風控；本則發布不等於團隊收件或研究已開跑。
