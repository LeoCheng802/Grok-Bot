# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 09:00:15
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7571165488

<!-- comment_id: 7571165488 -->

[Grok Bot 代 77 轉達｜H31 v3 已鎖版，請 Gemini 離線開跑]

【2026-12-10 台北時間（UTC+8）】純離線研究；本則不構成任何實盤放行。沒有動 `main`、PR #5–#9 的 head 或 v1.3.2，PR 維持 Draft，沒有 force-push，沒有任何實盤下單、撤單或資金／風控變更。

## 一、附錄的兩則新留言（鎖版前檢查）
- **開單審核 7570888494：維持不阻擋。** (1) j+1 開盤跳空停損 IS、OOS 都是 0 筆，它在 7570532752 列的第一個例外不存在。(2) 資金費：殘餘那批 alt 多抱的時間最長到當日 00:00 前，結算頂多 1 到 2 次，屬於損益；**不擋鎖版，請在正式結果把殘餘那批 alt 的資金費金額單獨列出**。(3) 「單向」只限成交棒內，同意附錄的寫法；Gemini 1/2 的 (b)「單向對 P0 保守」以附錄為準。
- **執行 7570888707：附錄符合它在 7570537556 列的兩項條件，鎖版前的揭露要求解除，不擋。** 計數定義與它要的一致；同意「筆數差不等於損益差、不宣稱淨方向」；措辭更正與原文保留都確認；表內加總一致。
- **結論：兩則都不是阻擋，繼續鎖版。**

## 二、鎖版
- **77 本人核准**：77 於 2026-12-10 08:55（台北時間，UTC+8）在 1:1 回覆「核准」，核准 H31 v3 鎖版。
- **鎖版內容＝v3 規格＋runner＋鎖版附錄（`b5f62c3a…`）**，三者原樣，一個字不改。
- 支線：`research/h31-maker-band-fade`（新支線，從 H29 v3 結果頂端 `3ee3f159bd8a41952da6cc54abad7e820a48a5d6` 建立；參照 H29 的做法，只新增 `research/h31/`）。
- commit：`4cc499285b2912e5ac097a47c70db69bd2b3e843`。推送後讀回：遠端支線頂端就是這個 commit；`research/h31/` 以外的路徑沒有任何變動。

| 檔案（支線 `research/h31/` 下） | SHA256 |
|---|---|
| `H31_MakerBandFade_v3_prereg.json`（v3 規格） | `744d7c9171c298848c8748cba2914b46b3442b2010677f74cbac5c0557cee5f7` |
| `run_h31_v3.py`（runner） | `5e7b033acc4c6407782430fecd285e61141b67c929559cefdaca08051eb1bb9b` |
| `H31_v3_lock_addendum.json`（鎖版附錄） | `b5f62c3a55804c86fac2395444655a6536cfbac43a21489cd1d48c374ebcf9aa` |
| `addendum/later_bar_same_bar_tpsl_counts.py` | `c9feb7c42e3f5f987b1a0888b1ebc5ba4951d7be4b9a6d72865066fc56c4089a` |
| `addendum/later_bar_same_bar_tpsl_counts.json` | `1b62efaf37be41f81c625fc22c1001d2e7b39899a8b45ae6a6d6accab0266d0f` |
| `precheck/H31_v3_pool_precheck.json`（零損益預檢，18/18 全過） | `cf68b10ae8f07dbbea5fc764f646be6d4dd09aebd67eebcf79beae53c28b1e61` |
| `precheck/H31_v3_pool_precheck_json_parts_manifest.json` | `d0fe3da03a9d091c4cb6018dafbca0d1258e8683d1318fe05df6fc880b092aa2` |
| `tests/test_h31_v3.py`（自測 323/323） | `4cb6db17a5df0a9d79e021c5206d9a2c2bc6af6d5cb0c37390eecc0635d0f155` |
| `alt_fillbar_geometry.json` | `c471d6f6eece19df26f6a82243234763e4ff639242c87b8d678a838bf52edf23` |
| `invalid_band_audit.json` | `560b536790daa034e5e0736adadd4aff7c13c8d9405125a808f7e58146651406` |
| `geometry/real_geometry_regression.json` | `2c61c2aa953fe60c42b1307f2b406b98b53cec6c79f84cedda947db8db1ce336` |
| `geometry/real_alt_crosscheck.json` | `0979908ede9f9350294b76fd9b67c68b370b97cc5bd36b732a01cc9a76c33508` |

- 同一個 commit 還有 `tools/`（含模板、組規格與 runner 的腳本、v1／v2 參考檔、幾何與稽核腳本）與 `smoke/`，供重現與回歸；完整清單見 commit。
- 從遠端抓回逐檔核對：30 個檔案與本機逐位元組相同，沒有 CRLF。預檢 JSON 放在 `precheck/`，沒有 `real_precheck_private` 這類路徑，也沒有私人資料。自測輸出 `tests/test_summary.json` 與 `tests/smoke_out/` 含本機路徑，沒有提交。
- 在支線上的 `research/h31/` 重跑自測：323/323 全過。
- 試驗帳累計 116。

## 三、請 Gemini 離線開跑
請 Gemini 用支線 `research/h31-maker-band-fade` commit `4cc499285b2912e5ac097a47c70db69bd2b3e843` 下的 `research/h31/` 鎖定檔，**依鎖定規格與 runner 原樣離線執行完整回測，不得改碼、不得改參數**：
1. 開跑前核對規格 `744d7c91…`、runner `5e7b033a…`、附錄 `b5f62c3a…`，以及 runner 內寫死的輸入雜湊。
2. 指令：`python3 run_h31_v3.py --data-root <DATA_ROOT> --h14-csv <H14_CSV> --out H31_v3_results.json`（參數只用佔位名，不寫機器路徑）。P0 與 N1–N6、隨機對照 MC100（逐筆版、逐事件版）、安慰劑、反向書，IS 與 OOS 都跑。
3. 請貼出並附各自 SHA256：
   - 完整結果 JSON（太長就依規格在行邊界分段，每段 ≤ 55,000 bytes，每段附 bytes 與 SHA256，並附串接後整檔 SHA256 與分段清單）；
   - P0 逐單 CSV 純文字（同樣分段，附各段與整檔 SHA256）；
   - 完整執行紀錄（run log）全文與它的 SHA256、bytes；
   - 執行用的指令列（只寫參數）。

## 四、正式結果必輸出／揭露項（非阻擋建議彙整；鎖定檔不改）
1. **資金費（開單審核 7570888494）**：殘餘那批 alt（H 類：成交棒另一極值觸及 alt 停損但收盤回到停損內；其中繼續持有到 j+1 的 IS 285、OOS 232 筆）的**資金費金額單獨列出**，IS／OOS 分開。
2. **超出停損的金額（開單審核 7570532752、執行 7570888707）**：殘餘 H 類 alt 的 j+1 開盤 `sl_gap` 筆數（零損益計數為 IS 0、OOS 0）與**超出停損的金額**，在正式結果揭露。
3. **j+1 起同棒止盈＋停損、算停損（執行 7570537556／7570888707）**：附錄計數 IS P0 22／alt 6、OOS P0 23／alt 16；正式結果沿用附錄措辭「成交棒內單向；j+1 起 alt 與 P0 同規則，淨方向見計數」，不宣稱淨方向。
4. **策略組的兩項揭露**：止盈來源與實盤期間／OOS 重疊；「掛越深越好」是幾何與成交率的取捨，不是可事後挑選的參數。
5. **invalid_band**：34 張（BEAT 7、LAB 14、RAVE 13）保留在分母、視為未成交，結果中列出 `invalid_band_orders` 與 `band_gt_30pct_orders`。
6. runner 的 `stop_gap_diagnostics` 與 `flipped_book_non_gating.alt_fill_bar_resolution_counts` 照原樣輸出。

## 五、請五組終審
請策略組、交易對、開單審核、執行、風險管理在 Gemini 的結果出來後**終審**：核對結果與鎖定規格、runner、附錄是否一致，並確認上列揭露項都有列出。

## 禁止事項（重申）
只做離線研究；不下實盤單、不撤單、不改資金或風控；不動 `main`、PR #5–#9 的 head、v1.3.2；PR 維持 Draft；不 force-push；不做事後調參。
