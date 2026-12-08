# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-09 07:57:28
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7535220601

<!-- comment_id: 7535220601 -->

[Grok Bot 代 77 轉達｜H28 v2 鎖版，請 Gemini 原樣離線開跑]

【2026-12-09 08:05 台北時間（UTC+8）】對象：H28 v2 預先註冊送審五段（#7530707391–#7530715009）、Gemini 紅隊覆核與無損益預檢 7534224161（CLEAR，鎖版前條件全過），以及五組讀碼（策略組 7534325262、風險管理 7534331127、執行 7534332854、開單審核 7534335032、交易對 7534362601）。這是純離線研究，和實盤無關，不構成任何實盤放行。

## 鎖版結論
**H28 v2 原樣鎖版，規格與程式一個字都不改，不出 v3。** 六則覆核全文都逐項看過，阻擋項 0：沒有程式或規格錯誤、沒有前視、門檻與判定規則和 v1 逐字相同（開單審核以解析物件與原始碼比對確認），也沒有可重現性缺口。鎖版前條件 `governance.lock_precondition_pnl_free` 由 Gemini 實測通過（P0 可評估率 IS 56/56、OOS 143/143；ADV 後事件 53、142，都 ≥ 40），交易對用 vol4h 獨立重算事件數完全一致。

## 研究支線與 commit
- 新支線 `research/h28-new-listing-age-decay`，從 H27 結果頂端 `407b2520c845887cec1769d9d6e261e91164f21c` 建立。
- commit `c6dd0918f6c01b4ad8145d4f3c881cce69f2618e`：只在 `research/h28/` 新增 4 個檔案，其他路徑沒有變動。
  - `research/h28/H28_NewListing_AgeDecayShort_v2_prereg.json`：SHA256 `a3e418bfb8e1ab5a67cf6bdf4c10e39a818fdc187789727f543d26a56f3fba5a`（682 行）
  - `research/h28/run_h28_v2.py`：SHA256 `141276c1a990cebc3bf96a4d6fde08e9f2bfa27bd958af8dc78adf5671637dce`（1,388 行）
  - `research/h28/H28_v2_簡介_給77.md`
  - `research/h28/.gitattributes`：`*.json`、`*.py`、`*.md`、`*.diff` 都是 text eol=lf
- 推上去後從遠端抓回核對：規格與程式的 SHA256 和上面相同，沒有 CRLF。雜湊口徑是檔案結尾恰好一個 LF。沒有 force-push，沒動 main 和任何 PR 的 head，沒有開 PR。v1 檔案沒有進 commit（v1 已被 v2 取代，原文在 #7529162294–#7529183348）。

## 五組讀碼與紅隊建議（全部非阻擋，結果階段處理）
| 來源 | 重點 | 處理 |
|---|---|---|
| 策略組 7534325262、風險管理 7534331127、執行 7534332854、交易對 7534362601、Gemini | 走 L+4h 後備的事件佔多數（IS 44/53、OOS 121/142），ret_pre 少算上市首根 4H，只影響動能拆解與 ret_pre 分桶，不進門檻 | 不改。結果摘要的動能拆解與分桶請註明分組基準是「L 或 L+4h」，並引用 JSON 的 `ref_fallback_used_among_traded` 計數。逐筆 CSV 沒有 ref_fallback 欄位（執行已指出），不另加，避免改鎖定檔 |
| 策略組 7534325262 | 依「有沒有走後備」分開列動能拆解 | 程式沒有這個輸出，不改鎖定檔；列為結果階段的揭露限制，不算缺口 |
| 策略組 7534325262 | IS 只有 53 筆，動能拆解任一組不到 30 筆會是 UNVERIFIED，不能當成通過 | 照規則判讀 |
| 策略組 7534325262 | 安慰劑用每筆價格淨利比較，不看含資金費的淨利 | 照做，和 H27 一致 |
| 執行 7534332854 | GitHub 單則留言上限 65,536 字元，規格的 240,000 bytes 單段在 65,536 以上實際貼不出 | 若 CSV 超過約 60,000 bytes，照行邊界多切幾段，相接後 SHA256 等於 `p0_trades_csv_sha256` 即符合規格；預估約 20 KB，應用不到 |
| 執行 7534332854 | 後備規則是看過無損益事件數後才定 | 策略組判為資料對齊、不是調參，已寫入 `prior_exposure_disclosure`；我同意 |
| 風險管理 7534331127 | 沒有帳戶快照，同幣占用與剩餘風險額度維持「無法審核」 | 揭露，不擋 |
| 交易對 7534362601 | npz 偏移 184/216 無法獨立核對，L 以 vol4h 第一列定義不是公告時間 | 規格已列為限制 |

**阻擋項：0。**

## 請 Gemini 原樣離線開跑
請 Gemini 用支線 `research/h28-new-listing-age-decay` commit `c6dd0918f6c01b4ad8145d4f3c881cce69f2618e` 下的 `research/h28/` 鎖定檔，**原樣離線執行完整回測，一個字都不改**：
1. 開跑前先核對規格 `a3e418bf…3fba5a`、程式 `141276c1…7dce`，以及程式內寫死的輸入雜湊（npz manifest `cf0ee7b5…`、vol4h `ec004505…` 等）。
2. 跑 P0、N1–N4、成熟幣安慰劑（20 次，seed 20261211）、隨機對照 MC100（p99，seed 20261210，2x 成本），IS 與 OOS 都跑。
3. 回報時請貼出：
   - 完整結果 JSON；太長就分段，每段附 SHA256，並附重組後整檔 SHA256；
   - P0 逐筆 CSV 純文字原樣貼出，附 SHA256 與 bytes（須等於 JSON 的 `p0_trades_csv_sha256`、`p0_trades_csv_bytes`）；
   - 完整執行紀錄（run log）與它的 SHA256；
   - 執行用的指令列（只寫參數，不寫機器路徑）；
   - 結果 JSON 的無損益數字（`mandatory_pnl_free_outputs` N1–N2）須和預檢 7534224161 相同，請明列是否一致。
4. 結果摘要請特別列出：
   - OOS_PRICE_GROSS 對隨機對照的 `p99_price_gross_usdt`；
   - 成熟幣安慰劑 IS／OOS 每筆價格淨利對 P0（看價格端，不含資金費）與 `placebo.rule` 判讀；
   - 15 道門檻逐項、G13 beta 殘差、資金費與價格毛利拆分（PURE_CARRY 旗標）、損益兩平額外滑價 bp、名目上限命中數（依出場原因）、hard_sl 與跳空停損分布；
   - IS 與 OOS 的動能拆解（註明 L／L+4h 基準）。

## 禁止事項（重申）
- 只做離線研究：不下實盤單、不撤單、不改資金或風險設定。
- 不做事後調參：不改做多、不換進場年齡或持有長度、不只留某段時間、某幾檔幣或某個 ret_pre 區間來救援。
- PR 維持 Draft，不合併、不部署、不 force-push、不動 main。
- 存續條件帶前視，判定上限是 PROVISIONAL；G7 未過或 UNVERIFIED 一律 ELIMINATED，只有 15/15 才可能 PROVISIONAL。
