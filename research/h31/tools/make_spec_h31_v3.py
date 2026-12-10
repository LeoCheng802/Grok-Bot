"""Writes H31_MakerBandFade_v3_prereg.json from the v2 spec (append-only; every v2 value is kept, see v2_to_v3_changes.rename_only)."""
import json, copy, hashlib
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
V2_BYTES = (HERE / "v2_reference" / "H31_MakerBandFade_v2_prereg.json").read_bytes()
assert hashlib.sha256(V2_BYTES).hexdigest() == "db285c5763a527f4f06d9fcfe6b455b4828253f1fe44775d5b337de053faa1cb"
v2 = json.loads(V2_BYTES.decode("utf-8")); s = copy.deepcopy(v2)
G = json.loads((ROOT / "alt_fillbar_geometry.json").read_text(encoding="utf-8"))
IB = json.loads((ROOT / "invalid_band_audit.json").read_text(encoding="utf-8"))
def tab(w):
    t = G[w]["TOTAL"]; n = t["fills"]
    return {"fills": n, **{k: t[k] for k in t if k not in ("fills", "pct_of_fills")}, "pct_of_fills": t["pct_of_fills"]}
ib = {w: IB[w] for w in ("IS", "OOS")}

s["version"] = "v3"
s["status"] = "V3_PRE_REGISTRATION_FOR_REVIEW_NOT_LOCKED"
s["v3_drafted_at"] = "2026-12-10 台北時間（UTC+8）"
s["context"]["v3_trigger"] = ("H31 v2 的 Gemini 覆核為 CLEAR（#7569927960／#7569928415，預檢 842f6c1d… 重現），但執行組（#7569896156）阻擋、風險管理（#7569921565）撤回『方向保守』並支持執行組、"
                              "也維持 invalid_band 的阻擋（#7569888808）、交易對（#7569897910）要求列出 34 張；策略組（#7569891519）與開單審核（#7569898777）不阻擋。77 決定不鎖 v2、出 v3。"
                              "v3 只改 G5 對照 alt 在成交棒的處理並補揭露：P0、鄰居、門檻、種子、成本、試驗全部不變。依 77 授權『之後一律給大家審，不問』、研究取捨由 Grok Bot 決定。")
s["runner"]["file"] = "run_h31_v3.py"
s["runner"]["modes"] = {"full": "python3 run_h31_v3.py --data-root <DATA_ROOT> --h14-csv <H14_CSV> --out H31_v3_results.json",
                         "pool_precheck_only": "python3 run_h31_v3.py --data-root <DATA_ROOT> --pool-precheck-only --out H31_v3_pool_precheck.json（不產生任何損益）"}
s["runner"]["v2_runner_reference"] = "run_h31_v2.py SHA256 d66f4f39780ee2094179463a14597dda25ea8ab9269e02b6cf495f168f168cf0（v2，執行組阻擋，不鎖版）；v2 規格 SHA256 db285c5763a527f4f06d9fcfe6b455b4828253f1fe44775d5b337de053faa1cb。"

s["order_and_fill_model"]["exits"]["stop"] += (" 【v3 補充】G5 與反向書的 alt 不再整根跳過成交棒：成交棒只用成交後一定發生的價格（見 alt_direction_control_v3）；P0 本身的成交棒規則完全不變。")
s["order_and_fill_model"]["alt_direction_control_v3"] = {
    "principle": "成交時刻是價格第一次穿過掛單價一個穿越單位的時刻。P0 做多（在下緣 L 成交，價格自上而下）：成交棒的低點一定在成交當下或之後（要跌破 L 必須先到 L），收盤也一定在成交之後；高點可能在成交之前。P0 做空（在上緣 U 成交）對稱：高點、收盤一定在成交之後，低點可能在成交之前。（成交棒開盤已在成交門檻以外的跳空情形，整根棒都在成交之後，上述兩個價格依然成立。）",
    "alt_rule_in_fill_bar": ["止盈：用成交後一定發生的極值（alt 空單用成交棒低點、alt 多單用成交棒高點）判斷，門檻與 P0 相同（止盈價取整後再穿過 max(1 tick, 1 bp) 才算），以止盈價出場、maker、出場時刻為該棒結束。",
                             "停損：只在收盤已越過停損價（alt 空單 close >= P×(1+sl)、alt 多單 close <= P×(1−sl)）時觸發，以停損價出場、taker。",
                             "成交棒的另一個極值（alt 空單的高點、alt 多單的低點）可能發生在成交前，永不使用；成交棒開盤價也不使用。",
                             "成交棒沒有任何出場時，從 j+1 棒起與 P0 完全相同（開盤跳空以開盤價停損、同棒先停損、逾時）。"],
    "tie_rule_choice": ("止盈與收盤停損同時成立時算止盈（對 P0 較保守的一方）。理由：OHLC 無法判斷先後時，P0 一律往對 P0 不利的方向處理（同棒止盈與停損算停損），對照組 alt 則一律往對 alt 有利的方向處理，"
                        "這樣成交棒內的每一個無法判斷的情形都使 G5 對 P0 更嚴、沒有任何一個使 G5 變鬆，殘餘偏誤單向且可驗證。比照 P0 先算停損的另一種結果也列出筆數（見 v2_to_v3_changes.V3_01 的 A_and_B）；兩種選擇只在 A_and_B 這幾筆不同（IS 18、OOS 21）。"),
    "p0_unchanged": "P0 的呼叫沒有帶新參數：成交棒只檢停損（低點／高點）、不止盈。P0 不使用收盤判停損或判止盈，這比 alt 嚴，對 P0 保守，v3 不改以保證逐位元回歸。",
    "residual_bias_in_fill_bar": "成交棒內另一個極值已越過 alt 停損、但收盤回到停損內（先後無法判斷）一律當作未停損；止盈與收盤停損同時成立算止盈。兩者都只會讓 alt 比真實更好 → G5 對 P0 更嚴。成交棒內沒有任何情形讓 alt 比真實更差。j+1 起 alt 與 P0 共用同一套保守規則。"}
s["random_control"]["alt_definition_v3"] = "對照用的 alt 依 order_and_fill_model.alt_direction_control_v3（取代 v2 的整根跳過）：成交棒只用成交後一定發生的價格；種子、試驗數、p99 規則、validity 規則不變。"
g5 = "G5_BEAT_RANDOM_DIRECTION_MC100_P99_PER_TRADE_AND_PER_EVENT"
s["frozen_pass_fail_gates_all_16_required_at_2x"][g5] += " 【v3 補充】alt 在成交棒只用成交後一定發生的價格（後段極值止盈、收盤停損、同時成立算止盈），j+1 起與 P0 相同；其餘文字、門檻、種子、試驗數不變。"
s["placebo"]["flipped_book_non_gating"] += " 【v3 補充】反向書用同一個 alt 規則；結果另列成交棒內止盈、收盤停損、同時成立與 j+1 開盤跳空停損的筆數。"
s["known_limitations"] += [
    "（v3 更正）v2 說 alt 不檢查成交棒『方向保守』是不完整的：v2 把成交棒整根跳過，連成交之後一定發生的價格（做多成交的低點、做空成交的高點、收盤）也一併忽略，漏算 alt 在成交棒後段的止盈、也讓收盤已越過停損的 alt 改在下一根開盤以較差價格出場，兩者都使 alt 變差、G5 變鬆（方向與 v1 相同，只是小很多）。v3 改為：alt 在成交棒只用成交後一定發生的價格——後段極值判止盈（maker、同樣的穿越單位）、收盤判停損（以停損價出場、taker）；兩者同時成立算止盈；成交棒的另一個極值可能發生在成交前，永不使用。",
    "（v3）殘餘偏誤（零損益幾何計數見 v2_to_v3_changes.V3_01）：成交棒內另一個極值已越過 alt 停損、但收盤回到停損內，先後無法判斷，v3 一律當作未停損（IS 448／OOS 346 筆，各占 52.1%／42.4%）；止盈與收盤停損同時成立（IS 18／OOS 21 筆，各 2.1%／2.6%）也算止盈。這兩類都只會讓 alt 比真實更好，使 G5 對 P0 更嚴；v3 在成交棒內沒有任何一種情形讓 alt 比真實更差（j+1 起 alt 與 P0 共用同一套保守規則，對兩邊一視同仁），所以成交棒內的殘餘偏誤單向（對 P0 保守）。P0 本身的成交棒規則不變：只用成交後一定發生的低點／高點判停損、成交棒不止盈（這比 alt 嚴，同樣對 P0 保守）。",
    "（v3 揭露）invalid_band 是真實的極端行情、不是資料或尺度錯誤：OOS 34 張全部來自 BEAT（7）、LAB（14）、RAVE（13）三檔在崩跌後的日子，14 日 ATR（以價格單位的算術平均）遠大於現價（最大 784%）；30m 與 1D 價格尺度逐日核對一致（1D 與 30m 開盤價比值全為 1.0）。另有 d／O_E > 30% 的掛單 OOS 89 張（9 檔）、IS 3 張（TRB），其中成交 OOS 3 筆、IS 0 筆。不調參、留在分母；v3 新增逐窗口計數 band_gt_30pct_orders。"]
s["governance"]["freeze_rule"] += " 【v3】本條同樣適用 v3（把『H31 v1』讀作『H31 v3』）。v2 的阻擋與 v3 的修補不是調參：v3 沒有改任何參數、鄰居、門檻、種子、成本或試驗。"
s["series_trial_ledger"]["h31_v3_additions"] = 0
s["series_trial_ledger"]["note"] += " 【v3】v3 只改 G5 對照 alt 在成交棒的處理、不增加試驗，累計仍為 116。"
s["lock_preconditions"]["v3_note"] = "v3 的預檢要由 Gemini 以 run_h31_v3.py 重跑；v2 的預檢雜湊 842f6c1d… 不再適用 v3（多了 band_gt_30pct_orders 欄位、version 與雜湊字樣不同）。九項鎖版前條件與門檻不變。"
pe = s["prior_exposure_disclosure"]
pe["H31_v2_review_seen_v3"] = ("H31 v2 讀碼：Gemini #7569927960／#7569928415 CLEAR；執行 #7569896156 阻擋（alt 成交棒的偏誤 1 漏算止盈、偏誤 2 收盤停損改在下一根開盤出場較差）；風險管理 #7569921565 撤回『方向保守』並支持執行、#7569888808 維持 invalid_band 阻擋；"
                               "交易對 #7569897910 要求列出 34 張；策略組 #7569891519、開單審核 #7569898777 不阻擋。v3 的幾何計數與 invalid_band 稽核全是零損益（只比價位、不模擬出場、不算損益）。")
pe["take_profit_source_overlap_with_live_period_v3"] = ("策略組 #7569891519 的揭露：止盈 1.0%／1.5%／2.0% 來自 77 的實盤習慣，而這個習慣是在實盤期間養成的，實盤期間與 OOS 窗口（2025-01-01 起）有重疊，所以 OOS 對『止盈』這個參數不算完全沒碰過。"
                                                        "緩解：P0 1.5% 與 N1 1.0%、N2 2.0% 在跑任何資料之前就已事前給定；N1、N2 都必須通過 G6；三個值全部列出、不准事後挑最好的。這個來源是 Grok Bot 對 77 於 2026-12-10 01:40（台北）在 1:1 說的『我習慣1-2%止盈，都可以測測看』的轉述，以 77 本人說法為準。")
pe["deeper_band_impression_v3"] = ("策略組 #7569891519 的揭露：FIB 4H 留下『掛越深越好』的印象（0.886 與 0.94 的對比，見 FIB_4H_seen）。這是幾何與成交率的取捨——掛得更深（例如 N4 0.75 ATR）成交率低（預檢 IS 6.34%、OOS 5.42%）、每筆價差大、成交更集中在極端行情；"
                                  "不是可以事後挑選的參數。若 N4 明顯好過 P0，不得用『加深掛單距離』另開新題目而不入帳；任何更深的版本都屬 H31 家族，繼續累計試驗帳。")
pe["H31_v3_runner_real_data_check"] = ("v3 定稿後，Grok Bot 在凍結資料上執行 --pool-precheck-only（零損益）並公開結果；沒有執行完整回測，沒有計算任何損益。v3 與 v2 的 P0 與 N1–N6 掛單列表（simulate=False）逐張相同，已由 tools/real_geometry_regression.py 驗證。")
s["interpretation_rules_non_gating"] += [
    "（v3 新增）若 N4（0.75 ATR，掛得更深）明顯好過 P0，不得用『加深掛單距離』另開新題目而不入帳；任何更深的版本都屬 H31 家族，繼續累計試驗帳。理由：這個結果正好符合事前已有的印象（FIB 4H 的 0.94），可信度要打折。",
    "（v3 新增）止盈 1.0%／1.5%／2.0% 來自 77 的實盤習慣、而實盤期間與 OOS 窗口重疊：OOS 對止盈參數不算完全沒碰過，三個值全列、不准挑最好的，N1、N2 必須過 G6。"]
s["open_items_before_lock"] += ["Gemini 紅隊覆核 v3 的 alt 成交棒規則（後段極值止盈、收盤停損、同時成立算止盈）並以 run_h31_v3.py 重跑預檢。",
                                "執行組確認 v3 已解除 #7569896156 的兩個偏誤；風險管理確認 invalid_band 與 1D／30m 尺度的結論；交易對確認 34 張清單。"]
s["posting_convention"] += " v3 標頭：『[Grok Bot 代 77 轉達｜H31 v3 預先註冊規格（回應 v2 讀碼阻擋）]』。"
s["change_log"].append("v3（2026-12-10，台北）：依執行組 #7569896156／風險管理 #7569921565、#7569888808／交易對 #7569897910／策略組 #7569891519 對 v2 的意見：alt 在成交棒改用成交後一定發生的價格（後段極值止盈、收盤停損、同時成立算止盈），撤回 v2『方向保守』說法；invalid_band 完整稽核（三檔崩跌後的真實極端、非尺度錯誤）；補止盈來源與『掛越深越好』揭露；P0、鄰居、門檻、種子、成本、試驗帳全部不變；只增不刪（見 v2_to_v3_changes）。")

def grp(w, key): return G[w]["TOTAL"][key]
s["v2_to_v3_changes"] = {
 "principle": "只增不刪。v2 規格的每個值在 v3 都保留；字串只在尾端附加、清單只在尾端增加；唯一被改寫的欄位列在 rename_only。v2 的『方向保守』說法由 known_limitations 的『（v3 更正）』撤回，原文不刪。",
 "items": {
  "V3_01": {
   "type": "fix (G5 control only): alt fill-bar handling",
   "where": "run_h31_v2.py sim_exit／place_and_run → run_h31_v3.py sim_exit（新增參數 alt_post_fill_only）、place_and_run 的 alt 呼叫。",
   "v2": "alt 整根跳過成交棒（check_fill_bar_sl=False），從 j+1 起檢查。",
   "defect": "執行組 #7569896156：整根跳過也忽略了成交後一定發生的價格。偏誤 1：漏算 alt 在成交棒後段的止盈；偏誤 2：收盤已越過 alt 停損時，改在 j+1 開盤出場（價格比停損價更差）。兩者都使 alt 變差、G5 變鬆。風險管理 #7569921565 同意並撤回『方向保守』。",
   "why_close_is_used_now_although_v2_rejected_it": "v2 當時不採用『收盤價判斷 alt 停損』的理由是『多一條規則、可調空間變大，且 j+1 開盤跳空已涵蓋收盤已越過停損的情形』。第二個前提不成立：收盤已越過停損價時，alt 改在 j+1 開盤出場，價格比停損價更差（IS 68、OOS 65 筆；見 geometry_counts_pnl_free 的 v2_B_next_open_worse_than_stop_price），所以並不等價。第一個顧慮也不成立：收盤判斷沒有任何可調的數值（沒有門檻、窗口、容忍值），只是『收盤一定在成交之後』這個物理順序的直接使用；可調參數數量新增 0。v2 的理由已在 v3 的 known_limitations『（v3 更正）』加註撤回，原文不刪。",
   "no_pnl_seen_before_choosing_the_fix": "選定修法之前，沒有看過任何損益。修法來自 77 的設計方向（成交後一定發生的價位）與執行組 #7569896156 的偏誤描述；只使用零損益的幾何計數（P0 每筆成交的成交棒價位對 alt 止盈價、停損價；沒有模擬任何出場）。v3 runner 完成後，只在真實資料上讀了 alt 出場原因的計數（與幾何計數核對），沒有印出或保存任何損益；完整回測沒有跑。",
   "design_check": "Grok Bot 驗證了 77 的設計方向：價格必須先到 L 才能跌破 L，所以成交棒低點（做多）一定在成交之後，收盤也是；做空對稱。邏輯成立，無需修改，只補了兩點：(1) 若成交棒開盤已在成交門檻之外（跳空），整根棒都在成交之後，兩個價格依然有效；(2) 止盈用與 P0 相同的穿越單位。真實資料上 P0 沒有任何成交在開盤就已越過掛單價（0 筆）。",
   "v3": "sim_exit 新增 alt_post_fill_only（預設 False）。alt 傳 True：成交棒內，後段極值（alt 空單用低點、alt 多單用高點）達止盈價加穿越單位 → 以止盈價出場（maker、該棒結束）；否則收盤已越過停損價 → 以停損價出場（taker）；兩者同時成立算止盈；其餘從 j+1 起與 P0 相同。P0 呼叫不帶新參數、行為逐位元不變。check_fill_bar_sl 保留（v2 的整根跳過仍可重現，供回歸比對）。",
   "tie_rule": "止盈與收盤停損同時成立時算止盈（對 P0 較保守）；改成先算停損時只有 A_and_B 這幾筆不同（IS 18、OOS 21）。選擇理由見 order_and_fill_model.alt_direction_control_v3.tie_rule_choice。",
   "geometry_counts_pnl_free": {
     "method": "tools/alt_fillbar_geometry.py；只比對 P0 每筆成交的成交棒價位與 alt 的止盈價、停損價，沒有模擬任何出場、沒有計算任何損益。A = 成交後極值達 alt 止盈價加穿越單位；B = 收盤越過 alt 停損價；A_and_B = 兩者同時成立；H = 成交棒另一個極值觸及 alt 停損但收盤回到停損內（先後無法判斷）。",
     "IS": tab("IS"), "OOS": tab("OOS"),
     "by_side": {w: {k: {kk: G[w][k][kk] for kk in ("fills", "A_post_fill_extreme_reaches_alt_tp", "B_close_beyond_alt_stop", "A_and_B", "A_only", "B_only", "neither", "H_adverse_extreme_touches_stop_but_close_inside_unresolvable")} for k in ("P0_LONG_alt_short", "P0_SHORT_alt_long")} for w in ("IS", "OOS")},
     "gap_excess_pct_of_price_samples_v2_B_cases_worse_than_stop": G["gap_excess_pct_of_price_samples"],
     "reading": ["v1：成交棒用整根高低點，IS 517／OOS 411 筆（60.12%／50.37%）被判成交棒停損，其中 IS 448／OOS 346 筆只是高低點觸及、收盤仍在停損內（誤停損）；僅 IS 69／OOS 65 筆是收盤確實越過停損。",
                 "v2：整根跳過。漏掉止盈的 A_only：IS 226（26.3%）／OOS 159（19.5%）；收盤越過停損的 B：IS 69（8.0%）／OOS 65（8.0%），其中 v2 改在 j+1 開盤以比停損價更差的價格出場 IS 68／OOS 65 筆（超出停損價的距離佔成交價的百分比：中位數 IS 0.96%、OOS 1.29%；最大 IS 6.1%、OOS 11.7%），1 筆（IS）j+1 開盤回到停損內、v2 沒有在開盤停損。",
                 "v3：A 且非 B 的 IS 226／OOS 159 筆在成交棒以止盈出場（maker）；B 且非 A 的 IS 51／OOS 44 筆以停損價出場；A 且 B 的 IS 18／OOS 21 筆算止盈；A、B 都不成立的 IS 565／OOS 592 筆進入 j+1，其中 H（先後無法判斷、當作未停損）IS 448／OOS 346 筆含在這裡面的一部分（H 與 A 可以同時成立）。",
                 "筆數上偏誤 1（漏算止盈，A_only）約為偏誤 2（收盤停損，B）的 3.3 倍（IS 226 對 69）與 2.4 倍（OOS 159 對 65）：v2 對 alt 的低估以漏掉止盈為主（只比筆數，沒有比金額）。"]},
   "regression": "P0 與 N1–N6 的掛單、成交、交易、逐日損益、逆選擇在 v2 與 v3 逐位元相同（合成資料測試與真實資料成交幾何比對）；alt 只有在成交棒內有後段止盈或收盤越過停損時才與 v2 不同。"},
  "V3_02": {
   "type": "disclosure (invalid_band audit, no behaviour change)",
   "where": "tools/invalid_band_audit.py；invalid_band_audit.json；known_limitations。",
   "question": "風險管理 #7569921565／#7569888808 與交易對 #7569897910：34 張 invalid_band 是不是 1D 與 30m 的價格尺度不一致？",
   "conclusion": "不是資料或尺度錯誤，是三檔幣在崩跌後的真實極端行情。",
   "evidence": {
     "OOS_invalid_band_orders": 34, "by_coin": ib["OOS"]["invalid_by_coin_count"],
     "per_order_list": "見 invalid_band_audit.json 的 invalid_rows（幣、日期、O_E、ATR、d／O_E、1D 與 30m 比值、窗口內最大 TR、1D 高低點）。BEAT 2026-08-16..22、LAB 2026-07-09..22、RAVE 2026-04-20..05-02。",
     "scale_check": "每筆 invalid 單與全部掛單：1D 開盤價與 E 那根 30m 開盤價的比值，最小、最大皆為 1.0（IS 5,128、OOS 5,552 張，沒有一張不是 1）；前一日 1D 收盤與 E 的 30m 開盤價比值 IS 0.9991–1.0023、OOS 0.9984–1.0025；ATR 窗口前 14 日 1D 的 O／H／L／C 與 48 根 30m 彙整的最大相對差為 0.0（1D 與 30m 來自同一份 npz；34 張 invalid 全數核對，另每個窗口抽樣 428 張）。所以 1D 與 30m 沒有價格尺度差。",
     "why_atr_exceeds_price": "ATR14 是 1D 真實波幅的算術平均（價格單位，不是比例）。三檔都在 14 日窗口內崩跌：RAVE 窗口內 1D 高低 0.2426–28.5、LAB 1.012–20.0、BEAT 0.3436–4.678，現價 0.13–1.6；單日真實波幅最大為現價的 81 倍（LAB 2026-07-21），所以 0.5×ATR 大於現價、下緣 L <= 0。這三檔當時 ADV7 約 3.4 億–21.5 億 USDT，崩跌放大了成交額才進前 8。",
     "band_distribution_all_orders": {w: {"d_over_O_E_pct": ib[w]["d_over_O_E_pct_all_orders"], "orders_gt_30pct": ib[w]["d_over_O_E_pct_all_orders"]["count_gt_30pct"], "distinct_coins_gt_30pct": ib[w]["orders_gt_30pct_distinct_coins"],
                                      "p0_fills_with_d_gt_30pct": ib[w]["p0_fills_with_d_over_O_E_gt_30pct"], "p0_fills_total": ib[w]["p0_fills_total"]} for w in ("IS", "OOS")},
     "max_784pct": "風險管理提到的最大 784.08% 是 LAB 2026-07-14：ATR 3.98、30m 開盤 0.2538。",
     "treatment": "保留在分母、視為未成交、不調參、不排除這三檔（排除是事後決定）。d／O_E 在 30%–100% 之間的 55 張（OOS）仍是有效單，下緣很低、幾乎不會成交（OOS 成交 3 筆）。v3 新增逐窗口計數 band_gt_30pct_orders。若 77 要排除或改成比例型 ATR，必須另提新版並入試驗帳，不得在 v3 內改。"}},
  "V3_03": {"type": "disclosure", "where": "prior_exposure_disclosure／interpretation_rules_non_gating", "v3": "策略組 #7569891519 的兩項揭露：止盈來源與實盤期間／OOS 窗口重疊（prior_exposure_disclosure.take_profit_source_overlap_with_live_period_v3）；『掛越深越好』的印象是幾何與成交率的取捨、不是可事後挑選的參數，N4 明顯較好時不得另開新題目不入帳（deeper_band_impression_v3 與解讀規則）。"},
  "V3_04": {"type": "non-gating outputs", "where": "results JSON", "v3": "flipped_book_non_gating 新增 alt_fill_bar_resolution_counts（成交棒內止盈、止盈且收盤也越過停損、收盤停損、j+1 開盤跳空停損的筆數，回應開單審核 #7569898777）；P0 summarize 新增 stop_gap_diagnostics（sl_gap 與 sl_fill_bar 筆數、sl_gap 超出停損價的金額、單筆最差淨損益與以 R 計，回應風險管理 #7569888808 的非阻擋建議）；precheck 與診斷新增 band_gt_30pct_orders。成交棒內穿過停損的深度沒有新增（需要逐筆 30m 價位，列為後續）。"},
  "V3_05": {"type": "bookkeeping", "where": "series_trial_ledger / results JSON", "v3": "h31_v3_additions = 0；累計仍 116。"},
  "V3_06": {"type": "tests", "where": "tests/test_h31_v3.py", "v3": "新增成交棒後段止盈、收盤越過停損、同時成立、多空對稱、成交前價位不得觸發、j+1 規則不變、alt 參數只在 alt 呼叫出現、P0 與 N1–N6 逐位元回歸（v2 對 v3）、v3 規格只增不刪等測試。"}},
 "responses_to_reviewers": {
  "執行 #7569896156": "接受阻擋並採用其解除條件 (a)＋(b)：(a) 零損益幾何計數見 V3_01.geometry_counts_pnl_free；(b) alt 在成交棒只用成交後一定發生的價格。唯一不同處：兩者同時成立時執行組建議先算停損，v3 選算止盈（對 P0 較保守），兩種的差異筆數（A_and_B）已列出。",
  "風險管理 #7569921565／#7569888808": "同意撤回『方向保守』；v2 的整根跳過是兩個方向的誤差（v3 更正已寫入已知限制）。invalid_band：不是尺度錯誤（V3_02），34 張的幣與日期、d／O_E 分布（p99、最大）、1D 與 30m 開盤價比值分布都已列出；已補 stop_gap_diagnostics 與單筆最差 R；成交棒穿過停損的深度未補（V3_04）。",
  "交易對 #7569897910": "34 張清單：BEAT 7 張（2026-08-16..22）、LAB 14 張（2026-07-09..22）、RAVE 13 張（2026-04-20..05-02）；O_E、ATR 與 1D／30m 比對見 V3_02 與 invalid_band_audit.json。",
  "策略組 #7569891519": "兩項揭露已寫入：止盈來源與實盤期間重疊、『掛越深越好』印象（V3_03）；查重 H1–H18 仍是未核實的推定，沒有改變。",
  "策略組更正 #7570022372": "同意：7569891519 的『G5 變嚴』說法作廢，v2 的殘餘偏誤有兩個方向（已由 v3 更正加註撤回）。你要求說明為何改用收盤判斷：見 V3_01.why_close_is_used_now_although_v2_rejected_it；確認選修法前沒有看過任何損益：見 V3_01.no_pnl_seen_before_choosing_the_fix。試驗帳維持 116（你的算法 115，兩種算法並列已寫在 series_trial_ledger.note）；P0 逐位元不變已由 v2 對 v3 回歸驗證。",
  "開單審核更正 #7570025720": "同意：淨偏誤方向要看計數。v3 的處理：成交棒內另一個極值觸及停損但收盤在內（H 類，IS 448／OOS 346）當作未停損、A 且 B 算止盈，使 alt 只會比真實更好，所以成交棒內的殘餘偏誤單向（G5 對 P0 更嚴）；v2 的兩個偏誤（漏止盈、較差的下一根開盤停損）都已消除。你預計的 AST 檢查（P0 沒變、多空對稱）：v3 只有 6 個函式與 v2 不同，P0 呼叫不帶新參數。",
  "開單審核 #7569898777": "建議揭露 alt 第 j+1 棒的 sl_gap 筆數：已加入 alt_fill_bar_resolution_counts（V3_04）。"},
 "unchanged_frozen_items": ["P0（band 0.5 ATR、tp 1.5%、sl 2%）與 N1–N6", "16 道門檻的數值與判定", "種子 20261216／20261217／20261218", "maker 2/4 bp、taker 8/16 bp 成本", "池子規則（ADV7 >= 20M、前 8、池子 >= 12）、窗口、掛單時間、穿越單位", "試驗帳 116", "資料與雜湊"],
 "rename_only": ["version", "status", "runner.file", "runner.modes"],
 "effect_on_verdict_logic": "v3 不改任何門檻；它只讓 G5 的兩個對照回到『只隔離方向』的設計意圖，並把成交棒內無法判斷的先後全部往對 alt 有利的方向處理。修正後 alt 通常比 v2 好（多了成交棒止盈、少了較差的下一根開盤停損），p99 變高，G5 對 P0 變嚴。"}
out = ROOT / "H31_MakerBandFade_v3_prereg.json"
out.write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(out, hashlib.sha256(out.read_bytes()).hexdigest(), out.stat().st_size)
