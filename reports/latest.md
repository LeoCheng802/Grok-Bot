# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 07:50:52
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7569771304

<!-- comment_id: 7569771304 -->

[Grok Bot 代 77 轉達｜H31 v2 預先註冊規格（修補 v1 BLOCK）]（6/6）工具、重驗腳本與結果

`run_smoke_h31.py` 只把指向的 runner 檔名改成 v2；`build_runner_h31_v2.py` 與 `make_spec_h31_v2.py` 是組出 runner 與規格的腳本（模板未貼，組出的 runner 與規格已全文貼出）；`reverify_alt_geometry.py` 是第一節零損益重驗腳本，`reverify_v1_geometry.json` 是它在 v1 上的輸出；`real_geometry_regression.py` 是 v1／v2 真實資料成交幾何回歸。

### `smoke/run_smoke_h31.py`
- 整檔 2,274 bytes，SHA256 `95eefbacd820338018a654749881de1740b7b56d7976f7e3cfb2debc6b48fb2f`
- 本段 2,274 bytes，SHA256 `95eefbacd820338018a654749881de1740b7b56d7976f7e3cfb2debc6b48fb2f`

```python
"""Smoke runner: run the H31 v2 runner on SYNTHETIC data by overriding ONLY the data-input hashes/counts and the listing-table
expectation (recomputed from the synthetic vol4h by the same rule). The spec hash check (POSIX convention) is NOT overridden.
Output numbers are meaningless (synthetic, not market data)."""
import importlib.util, json, hashlib, sys, sqlite3, datetime as dt
from pathlib import Path
RUN = Path(__file__).resolve().parent.parent / "run_h31_v2.py"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load():
    spec = importlib.util.spec_from_file_location("h31", RUN)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def patch_synth(m, root):
    root = Path(root); meta = json.load(open(root / "synth_meta.json"))
    m.EXPECTED_NPZ_MANIFEST_SHA256 = sha(root / "ex_usdc_286/ex_usdc_286_npz_manifest_v1.json")
    m.EXPECTED_TICK_MANIFEST_SHA256 = sha(root / "ex_usdc_286/cache_v3_manifest.json")
    m.EXPECTED_VOL4H_DB_SHA256 = sha(root / "ex_usdc_286_4h_volccyquote.sqlite")
    m.EXPECTED_FUNDING_DB_SHA256 = sha(root / "funding_db/funding_archive_full_1049539_v1_11_r5.sqlite")
    m.EXPECTED_H14_CSV_SHA256 = sha(root / "h14_synth.csv")
    m.EXPECTED_NPZ_COUNT = meta["npz"]; m.EXPECTED_FUNDING_ROWS = meta["funding_rows"]; m.EXPECTED_FUNDING_COINS = meta["funding_coins"]
    con = sqlite3.connect(root / "ex_usdc_286_4h_volccyquote.sqlite")
    first = {k: int(t) for k, t in con.execute("SELECT inst_id, MIN(ts) FROM vol4h GROUP BY inst_id")}
    con.close()
    cut = int(dt.datetime(2023, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
    new = sorted(k for k, t in first.items() if t >= cut)
    m.EXPECTED_NEW_LISTING_COUNT = len(new); m.EXPECTED_MATURE_COUNT = len(first) - len(new)
    m.EXPECTED_NEW_LISTING_TABLE_SHA256 = hashlib.sha256("".join(f"{k}|{first[k]}\n" for k in new).encode()).hexdigest()
if __name__ == "__main__":
    root = Path(sys.argv[1]); out = Path(sys.argv[2]); extra = sys.argv[3:]
    m = load(); patch_synth(m, root)
    res = m.main(["--data-root", str(root), "--h14-csv", str(root / "h14_synth.csv"), "--out", str(out)] + extra)
    print("SMOKE_OK", res.get("verdict", res.get("mode")), res.get("gates_passed_count"), res.get("runtime_seconds"))
```

### `tools/build_runner_h31_v2.py`
- 整檔 2,646 bytes，SHA256 `e342e997aa03467c0af69d22f9de91393bc6c7b12aa3ee2a9d86448ae72e73e2`
- 本段 2,646 bytes，SHA256 `e342e997aa03467c0af69d22f9de91393bc6c7b12aa3ee2a9d86448ae72e73e2`

```python
"""Build run_h31_v2.py: template + functions copied VERBATIM (ast source segments) from the locked H26 v1 and H29 v3 runners.
Usage: python3 build_runner_h31.py <spec_sha256>"""
import ast, sys, hashlib
from pathlib import Path
HERE = Path(__file__).resolve().parent
H26 = (HERE / "base_h26_v1_runner.py").read_text(encoding="utf-8")
H29 = (HERE / "base_h29_v3_runner.py").read_text(encoding="utf-8")
assert hashlib.sha256(H26.encode()).hexdigest() == "70aaaf6c20d6a1d060f5550e17c2e7d112655dd838c34f69356ab5ed79a6e9ff"
assert hashlib.sha256(H29.encode()).hexdigest() == "0727f5c527a09f3c75b412775886f74ee31168e056df198914e86b5a66c3ef86"
FROM_H26 = ["sha256_file", "sha256_posix_text", "verify_sha256", "d2s", "rnd", "quantiles", "hold_stats", "profit_factor",
            "load_candles", "all_entry_days", "load_causal_volume", "load_funding", "notional_open", "funding_between",
            "equity_stats", "concentration", "dist5", "okx_rounding_diag", "compute_g7", "strip_private"]
FROM_H29 = ["load_listing_table", "price_net_2x", "group_block", "break_even_slippage", "mature_ew_pairs",
            "beta_residual_gate", "csv_parts", "write_parts_manifest"]
def segs(src):
    t = ast.parse(src); return {n.name: ast.get_source_segment(src, n) for n in t.body if isinstance(n, ast.FunctionDef)}
s26, s29 = segs(H26), segs(H29)
blocks = ["# ---------------------------------------------------------------------------\n"
          "# Copied VERBATIM from the locked H26 v1 runner (SHA256 70aaaf6c...): helpers, data loading, funding PnL, G7\n"
          "# ---------------------------------------------------------------------------"]
blocks += [s26[n] for n in FROM_H26]
blocks += ["# ---------------------------------------------------------------------------\n"
           "# Copied VERBATIM from the locked H29 v3 runner (SHA256 0727f5c5...): listing table, G13 beta residual, parts manifest\n"
           "# ---------------------------------------------------------------------------"]
blocks += [s29[n] for n in FROM_H29]
tpl = (HERE / "runner_h31_v2_template.py").read_text(encoding="utf-8")
assert tpl.count("# @@VERBATIM_BLOCK@@") == 1 and tpl.count("@@SPEC_SHA256@@") == 1
out = tpl.replace("# @@VERBATIM_BLOCK@@", "\n\n\n".join(blocks)).replace("@@SPEC_SHA256@@", sys.argv[1])
dst = HERE.parent / "run_h31_v2.py"
dst.write_text(out.rstrip("\n") + "\n", encoding="utf-8")
ast.parse(out)
names = [n.name for n in ast.parse(out).body if isinstance(n, ast.FunctionDef)]
dup = {n for n in names if names.count(n) > 1}
assert not dup, dup
print("built", dst, hashlib.sha256(dst.read_bytes()).hexdigest(), len(out.splitlines()), "lines")
```

### `tools/make_spec_h31_v2.py`
- 整檔 13,512 bytes，SHA256 `99011ea22ec5e3ad47607b4d9ae0a596699165ffc65c05bd2568cba46c7fb634`
- 本段 13,512 bytes，SHA256 `99011ea22ec5e3ad47607b4d9ae0a596699165ffc65c05bd2568cba46c7fb634`

```python
"""Writes H31_MakerBandFade_v2_prereg.json from the v1 spec (append-only; every v1 value is kept, see v1_to_v2_changes.rename_only)."""
import json, copy, hashlib
from pathlib import Path
HERE = Path(__file__).resolve().parent
V1_BYTES = (HERE / "v1_reference" / "H31_MakerBandFade_v1_prereg.json").read_bytes()
assert hashlib.sha256(V1_BYTES).hexdigest() == "35e1fc160cb45a36ba74b9dcd1a01e33081dc9b7575d6cdc3d89ab3e08e13973"
v1 = json.loads(V1_BYTES.decode("utf-8")); s = copy.deepcopy(v1)

s["version"] = "v2"
s["status"] = "V2_PRE_REGISTRATION_FOR_REVIEW_NOT_LOCKED"
s["v2_drafted_at"] = "2026-12-10 台北時間（UTC+8）"
s["context"]["v2_trigger"] = ("Gemini 於 Issue #1 對 H31 v1 的紅隊覆核判 BLOCK（報告 7569447005、預檢 JSON 7569447419）：G5 反方向假想單 alt 在成交棒被『成交前』的價格誤判停損，"
                              "壓低 G5 兩個隨機對照的 p99 與反向書，使 G5 對 P0 過寬。其餘 7 項 CLEAR，預檢 18/18、雜湊 eaa0e2df… 重現。v2 只修這個程式錯誤並新增揭露，P0、鄰居、門檻、種子、成本、試驗全部不變。依 77 授權『之後一律給大家審，不問』、研究取捨由 Grok Bot 決定。")
s["runner"]["file"] = "run_h31_v2.py"
s["runner"]["modes"] = {"full": "python3 run_h31_v2.py --data-root <DATA_ROOT> --h14-csv <H14_CSV> --out H31_v2_results.json",
                         "pool_precheck_only": "python3 run_h31_v2.py --data-root <DATA_ROOT> --pool-precheck-only --out H31_v2_pool_precheck.json（不產生任何損益）"}
s["runner"]["v1_runner_reference"] = "run_h31_v1.py SHA256 37c9c61b99d36c23b728fa90c5574befe104cc0b3c8ef16203f1d7b551955027（v1，已被 Gemini 判 BLOCK，不鎖版）；v1 規格 SHA256 35e1fc160cb45a36ba74b9dcd1a01e33081dc9b7575d6cdc3d89ab3e08e13973。"

ex = s["order_and_fill_model"]["exits"]
ex["stop"] += (" 【v2 補充】本條只適用 P0 本身的成交（P0 成交棒內允許停損、不變）。G5 與反向書的反方向假想單 alt 不檢查成交棒的停損，從成交棒的下一根（j+1）起檢查；"
               "j+1 開盤跳空穿過停損仍以開盤價出場（sl_gap）。原因見 v1_to_v2_changes.V2_01。")
s["order_and_fill_model"]["alt_direction_control_v2"] = {
    "definition": "alt = 與 P0 同一個成交（同幣、同成交棒 j、同成交價 P、同掛單距離、同止盈止損百分比、同成本口徑）、方向相反的假想部位。它隔離『方向』的貢獻，不是可以掛出去的真實掛單（反方向在同價位其實會是吃單），成本仍按 maker 進場計，這是 v1 就有的假設、v2 不變。",
    "why_symmetric": "alt 與 P0 共用成交時刻與價格：P0 做多（價格向下穿過 L 成交）時，alt 是在同一刻、同一價位 L 做空；P0 做空時反之。兩邊的止盈、停損百分比、出場規則（成交棒後的 gap、同棒先停損、逾時）完全相同；對多空兩種 P0 成交對稱處理。",
    "fill_bar_rule": "P0：成交棒檢查停損（成交棒內成交之後的行情必定發生在成交之後，因為掛單在成交棒開盤價的遠端；P0 的停損在掛單價的另一側更遠處，棒內抵達它必須先穿過掛單價）。alt：停損在 P0 成交方向的『反側』（成交價之上或之下 sl），棒內的開盤價、最高價、最低價可能發生在成交之前，所以成交棒的停損無法判斷先後；v2 不檢查成交棒、從 j+1 棒開始檢查。",
    "residual_bias_direction": "漏掉『成交後同一根棒內真的碰到 alt 停損、下一棒又反彈』的少數情形：alt 略為樂觀、對照的 p99 略高，使 G5 對 P0 更嚴，方向保守。v2 沒有用收盤價另加規則，保持最小修補（Gemini 建議的最小形式）。",
    "what_was_considered_and_not_done": ["alt 用自己的掛價（不採：那會同時改變價位與方向，不再只隔離方向，也要新增成交定義與新試驗）。",
                                           "用成交棒收盤價判斷 alt 停損（不採：多一條規則、效果只在 j+1 開盤已涵蓋的範圍內，且增加可調空間）。",
                                           "整根成交棒用 low/high 與 alt 停損比對（v1 做法，已證實有偏誤）。"]}
s["random_control"]["alt_definition_v2"] = "對照用的 alt 依 order_and_fill_model.alt_direction_control_v2：成交棒不檢停損、從 j+1 棒起檢查；P0 本身的出場規則不變；種子、試驗數、p99 規則、validity 規則不變。"
g5 = "G5_BEAT_RANDOM_DIRECTION_MC100_P99_PER_TRADE_AND_PER_EVENT"
s["frozen_pass_fail_gates_all_16_required_at_2x"][g5] += " 【v2 補充】alt 不檢查成交棒的停損（從 j+1 棒起檢查），其餘文字、門檻、種子、試驗數不變。"
s["placebo"]["flipped_book_non_gating"] += " 【v2 補充】反向書用同一個 alt 規則（成交棒不檢停損、從 j+1 起檢查）。"
s["known_limitations"] += [
    "（v2 新增）G5 反方向假想單 alt 與 P0 共用同一個成交（同根棒、同價、相反方向），是方向對照、不是可掛出的真實掛單；成本仍按 maker 進場計。成交棒 j 的開盤／最高／最低可能發生在成交之前，所以 alt 不檢查成交棒的停損、從 j+1 棒開始檢查（開盤跳空仍以開盤價出場）。這會漏掉『成交後同一根棒內碰到停損、下一棒又反彈』的少數情形，使 alt 略為樂觀，等於 G5 對 P0 略為嚴格，方向保守。",
    "（v2 新增，揭露）invalid_band：掛單距離 d >= 開盤價使下緣 L <= 0 的掛單視為未成交、留在分母、不產生負價。v1 預檢可見 OOS 有 34 張（約 0.6%）；行為不變，v2 新增逐窗口計數 invalid_band_orders。"]
s["governance"]["freeze_rule"] += " 【v2】本條同樣適用 v2（把『H31 v1』讀作『H31 v2』）。v1 的 BLOCK 與本次修補不是調參：v2 沒有改任何參數、鄰居、門檻、種子、成本或試驗。"
s["series_trial_ledger"]["h31_v2_additions"] = 0
s["series_trial_ledger"]["note"] += " 【v2】v2 只修 G5 對照的程式錯誤、不增加試驗，累計仍為 116（策略組算法 115；七組全計為 122／121）。"
s["lock_preconditions"]["v2_note"] = "v2 的預檢要由 Gemini 以 run_h31_v2.py 重跑；v1 的預檢雜湊 eaa0e2df… 不再適用 v2（v2 預檢 JSON 多了 invalid_band_orders 欄位與 version 字樣）。九項鎖版前條件與門檻不變。"
pe = s["prior_exposure_disclosure"]
pe["H31_v1_review_seen_v2"] = ("Gemini 7569447005/7569447419：v1 紅隊 BLOCK（G5 alt 成交棒誤停損）、其餘 7 項 CLEAR、預檢 18/18、雜湊 eaa0e2df… 重現。"
                               "Grok Bot 以零損益幾何計數重驗（只比對成交棒 o/h/l 與 alt 停損價，不模擬任何出場、不計算任何損益），結果見 v1_to_v2_changes.V2_01.reverification。")
pe["H31_v2_runner_real_data_check"] = ("v2 定稿後，Grok Bot 在凍結資料上執行 --pool-precheck-only（零損益）並公開結果；沒有執行完整回測，沒有計算任何損益。"
                                        "v2 與 v1 的 P0 成交（simulate=False 的成交列）逐筆相同，已以測試與真實資料的成交幾何比對驗證（simulate=False；P0 與 N1–N6 的 IS／OOS 共 74,760 張掛單逐張相同，只比對成交棒索引、方向、成交價等欄位，不含任何損益）。")
s["interpretation_rules_non_gating"] += ["（v2 新增）G5 的 alt 是方向對照、不是可執行的單；v2 修正後的 G5 只用來判斷 P0 的方向是否比隨機方向好，不代表反向策略可行。"]
s["open_items_before_lock"] += ["Gemini 紅隊覆核 v2 的 alt 修補（成交棒不檢停損、從 j+1 起檢查）是否完備，並以 run_h31_v2.py 重跑預檢。",
                                "五組讀 v2 差異（見 v1_to_v2_changes）；鎖版仍需 77 本人在 1:1 核准。"]
s["posting_convention"] += " v2 標頭：『[Grok Bot 代 77 轉達｜H31 v2 …]』。"
s["change_log"].append("v2（2026-12-10，台北）：依 Gemini 7569447005 BLOCK，只修 G5 反方向假想單 alt 的成交棒誤停損（成交棒不檢停損、從 j+1 起檢查），並新增 invalid_band 揭露計數；P0、鄰居、門檻、種子、成本、試驗帳全部不變；只增不刪（見 v1_to_v2_changes）。")

s["v1_to_v2_changes"] = {
 "principle": "只增不刪。v1 規格的每個值在 v2 都保留；字串只在尾端附加、清單只在尾端增加；唯一被改寫的欄位列在 rename_only。",
 "items": {
  "V2_01": {
   "type": "bug_fix (G5 control only)",
   "where": "run_h31_v1.py sim_exit（L775–L790）與 place_and_run（L864）；v2 對應 sim_exit(check_fill_bar_sl) 與 place_and_run 的 alt 呼叫。",
   "v1": "alt（-side）送入與 P0 相同的 sim_exit，成交棒 j 檢查停損：side>0 用 low[j]，side<0 用 high[j]；alt 的停損在成交價另一側 sl 處。",
   "defect": "P0 掛單距離中位數約 4%（> 2% 停損），成交棒 j 的開盤價在成交『之前』就常已越過 alt 停損價，alt 被判立刻停損（sl_fill_bar、−1R），壓低 G5 逐筆／逐事件 MC100 p99 與反向書，G5 對 P0 過寬。",
   "v2": "sim_exit 新增參數 check_fill_bar_sl（預設 True）。P0 呼叫不變（True）；alt（G5 兩種隨機對照與反向書共用同一個 alt）傳 False：不檢查成交棒停損，從 j+1 起檢查，j+1 開盤跳空仍以開盤價停損。",
   "scope": "只影響 alt。P0、N1–N6、安慰劑 A 都不用 alt、行為不變；P0 的成交、出場、損益與 v1 逐位元相同（測試以合成資料與真實資料成交幾何驗證）。",
   "reverification": {
    "method": "只比對 P0 每筆成交的成交棒 o/h/l 與 alt 停損價（成交價 × (1 ∓ 2%)），不模擬任何出場、不計算任何損益；腳本 tools/reverify_alt_geometry.py，結果 reverify_v1_geometry.json。",
    "IS": {"orders": 5128, "fills": 860, "alt_open_beyond_alt_stop": 413, "alt_open_beyond_alt_stop_pct": 48.02, "alt_open_or_high_low_beyond_alt_stop": 517, "alt_open_or_high_low_beyond_alt_stop_pct": 60.12, "alt_hl_only_ambiguous": 104,
           "split_by_p0_side": {"p0_long_alt_short": 212, "p0_short_alt_long": 201}, "p0_fills_with_open_already_beyond_limit_price": 0, "p0_fills_with_open_already_beyond_own_stop": 0,
           "band_pct_of_open_median_over_fills": 4.28, "band_larger_than_stop_share_of_fills": 0.957},
    "OOS": {"orders": 5552, "fills": 816, "alt_open_beyond_alt_stop": 343, "alt_open_beyond_alt_stop_pct": 42.03, "alt_open_or_high_low_beyond_alt_stop": 411, "alt_open_or_high_low_beyond_alt_stop_pct": 50.37, "alt_hl_only_ambiguous": 68,
            "split_by_p0_side": {"p0_long_alt_short": 178, "p0_short_alt_long": 165}, "p0_fills_with_open_already_beyond_limit_price": 0, "p0_fills_with_open_already_beyond_own_stop": 0,
            "band_pct_of_open_median_over_fills": 3.77, "band_larger_than_stop_share_of_fills": 0.9289},
    "vs_gemini": "成交數與四組觸發數（413／517、343／411）與 Gemini 完全一致，偏誤確認。唯一差異：Gemini 引用的掛單距離中位數 4.56%（IS）／4.12%（OOS）是對『全部掛單』算的（與預檢 JSON 的 band_d_pct_of_open 相同）；Grok Bot 的 4.28%／3.77% 是對『成交的單』算的，兩者口徑不同、不影響結論。",
    "reading": "多空兩側幾乎對稱，偏誤不是單側問題；P0 沒有任何成交在開盤就已越過掛單價或自己的停損，所以 P0 的成交棒停損檢查沒有同樣的成交前問題。僅 high/low 觸發的 104／68 筆無法判斷先後，v2 因此一律不檢查成交棒（保守方向）。"}},
  "V2_02": {"type": "disclosure + counter (no behaviour change)", "where": "known_limitations；runner 預檢與 summarize 診斷。",
            "v2": "invalid_band（L <= 0 的掛單視為未成交、留在分母）v1 已安全處理，v2 只新增逐窗口計數 invalid_band_orders 並寫入已知限制；v1 OOS 為 34 張。v2 預檢（零損益）的逐試驗計數：IS 全為 0；OOS 為 P0／N1／N2／N5／N6 各 34、N3（0.35 ATR）30、N4（0.75 ATR）40。這些單一律未成交、留在分母，沒有負價。"},
  "V2_03": {"type": "bookkeeping", "where": "series_trial_ledger / results JSON",
            "v2": "新增 h31_v2_additions = 0：v2 只修程式錯誤，不增加試驗，累計仍 116。"},
  "V2_04": {"type": "tests", "where": "tests/test_h31_v2.py",
            "v2": "新增 alt 成交棒不檢停損的單元測試、P0 行為不變的回歸測試（v1/v2 逐位元比對）、v2 規格只增不刪測試。"}},
 "unchanged_frozen_items": ["P0（band 0.5 ATR、tp 1.5%、sl 2%）與 N1–N6", "16 道門檻的數值與判定", "種子 20261216／20261217／20261218", "maker 2/4 bp、taker 8/16 bp 成本", "池子規則（ADV7 >= 20M、前 8、池子 >= 12）、窗口、掛單時間、穿越單位", "試驗帳 116", "資料與雜湊"],
 "rename_only": ["version", "status", "runner.file", "runner.modes"],
 "effect_on_verdict_logic": "v2 不改任何門檻；它只讓 G5 的兩個對照回到『只隔離方向』的設計意圖。修正後 alt 的結果通常比 v1 好（較少被誤停損），p99 變高，G5 對 P0 變嚴。"
}
out = HERE.parent / "H31_MakerBandFade_v2_prereg.json"
out.write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(out, hashlib.sha256(out.read_bytes()).hexdigest(), out.stat().st_size)
```

### `tools/reverify_alt_geometry.py`
- 整檔 3,037 bytes，SHA256 `b22705ef023a78f889170872bcc7482f35ab0131bb81e4416b01ee54fe583838`
- 本段 3,037 bytes，SHA256 `b22705ef023a78f889170872bcc7482f35ab0131bb81e4416b01ee54fe583838`

```python
"""PnL-free geometry re-verification of the v1 G5 'alt' fill-bar stop bias. Counts only; no exits, no PnL are computed.
Usage: python3 reverify_alt_geometry.py <path to run_h31_v1.py or run_h31_v2.py> <data-root> <out.json>"""
import sys, json, importlib.util, statistics
from pathlib import Path
rp, root, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3])
sys.path.insert(0, str(rp.parent))
spec = importlib.util.spec_from_file_location("runner", rp); R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
data = Path(root)
coins, _ = R.load_candles(data / R.REL_MANIFEST, data / R.REL_NPZ_ROOT)
fine, _ = R.load_fine_bars(data / R.REL_NPZ_ROOT, coins)
ticks, _ = R.load_ticks(data / R.REL_TICK_MANIFEST, coins)
elig, _ = R.load_causal_volume(data / R.REL_VOL_DB, coins)
funding, _ = R.load_funding(data / R.REL_FUND_DB, coins)
p0 = R.TRIALS[0]; sl = p0["sl"]
res = {"runner": rp.name, "p0": p0, "note": "geometry counts only; no exit simulation, no PnL"}
for w in ("IS", "OOS"):
    r = R.run_window(coins, fine, ticks, funding, elig, p0, w, simulate=False, want_alt=False)
    fills = [o for o in r["orders"] if o.get("filled")]
    c = dict(orders=len(r["orders"]), fills=len(fills), alt_open_beyond_stop=0, alt_open_or_hl_beyond_stop=0, alt_hl_only=0,
             alt_open_beyond_stop_long_p0=0, alt_open_beyond_stop_short_p0=0,
             p0_open_beyond_limit_gap=0, p0_open_beyond_own_stop=0, band_pct=[], invalid_band=sum(1 for o in r["orders"] if o.get("invalid_band")),
             p0_longs=0, p0_shorts=0, alt_hl_only_possible_post_entry=0)
    for o in fills:
        f = fine[o["inst_id"]]; j = o["j"]; side = o["side"]; P = o["P"]
        oj, hj, lj = float(f["o"][j]), float(f["h"][j]), float(f["l"][j])
        c["p0_longs" if side > 0 else "p0_shorts"] += 1
        c["band_pct"].append(o["d"] / o["O_E"] * 100)
        altside = -side
        slpx = P * (1 - altside * sl)
        o_trig = (oj <= slpx) if altside > 0 else (oj >= slpx)
        hl_trig = (lj <= slpx) if altside > 0 else (hj >= slpx)
        c["alt_open_beyond_stop"] += o_trig
        c["alt_open_or_hl_beyond_stop"] += (o_trig or hl_trig)
        if hl_trig and not o_trig: c["alt_hl_only"] += 1
        if o_trig: c["alt_open_beyond_stop_long_p0" if side > 0 else "alt_open_beyond_stop_short_p0"] += 1
        c["p0_open_beyond_limit_gap"] += (oj < P) if side > 0 else (oj > P)
        pslpx = P * (1 - side * sl)
        c["p0_open_beyond_own_stop"] += (oj <= pslpx) if side > 0 else (oj >= pslpx)
    bp = c.pop("band_pct"); c["band_pct_median"] = round(statistics.median(bp), 4)
    c["band_pct_gt_stop_share"] = round(sum(1 for x in bp if x > sl * 100) / len(bp), 4)
    n = c["fills"]
    c["alt_open_beyond_stop_pct"] = round(100 * c["alt_open_beyond_stop"] / n, 2)
    c["alt_open_or_hl_beyond_stop_pct"] = round(100 * c["alt_open_or_hl_beyond_stop"] / n, 2)
    c.pop("alt_hl_only_possible_post_entry")
    res[w] = c
out.write_text(json.dumps(res, indent=1) + "\n")
print(json.dumps(res, indent=1))
```

### `tools/real_geometry_regression.py`
- 整檔 1,370 bytes，SHA256 `4233c50ca416d1b6cd3df2abedcd1eec64dba32f1dce6a0f0efc406b97684bb3`
- 本段 1,370 bytes，SHA256 `4233c50ca416d1b6cd3df2abedcd1eec64dba32f1dce6a0f0efc406b97684bb3`

```python
"""PnL-free regression on the frozen real data: v1 and v2 must produce identical P0/N1-N6 order lists (simulate=False: fill geometry only)."""
import sys, importlib.util, json
from pathlib import Path
root = Path(sys.argv[1]); v1p = Path(sys.argv[2]); v2p = Path(sys.argv[3])
def load(p):
    s = importlib.util.spec_from_file_location("m_" + p.stem, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
res = {}
worlds = []
for p in (v1p, v2p):
    m = load(p)
    coins, _ = m.load_candles(root / m.REL_MANIFEST, root / m.REL_NPZ_ROOT)
    fine, _ = m.load_fine_bars(root / m.REL_NPZ_ROOT, coins); ticks, _ = m.load_ticks(root / m.REL_TICK_MANIFEST, coins)
    elig, _ = m.load_causal_volume(root / m.REL_VOL_DB, coins); fnd, _ = m.load_funding(root / m.REL_FUND_DB, coins)
    worlds.append((m, coins, fine, ticks, elig, fnd))
ok = True; n = 0
for cfg in worlds[0][0].TRIALS:
    for w in ("IS", "OOS"):
        rs = [m.run_window(c, f, t, fd, e, cfg, w, False, want_alt=False) for (m, c, f, t, e, fd) in worlds]
        same = rs[0]["orders"] == rs[1]["orders"] and rs[0]["days"] == rs[1]["days"]
        ok &= same; n += len(rs[0]["orders"])
        res[f"{cfg['id']}_{w}"] = {"orders": len(rs[0]["orders"]), "identical": same}
res["all_identical"] = ok; res["orders_compared"] = n
print(json.dumps(res, indent=1))
sys.exit(0 if ok else 1)
```

### `reverify_v1_geometry.json`
- 整檔 1,144 bytes，SHA256 `a399bf1651714b5a828a97667ddcfe2d2d4a44d92f98dbd6d212e98762d6a13d`
- 本段 1,144 bytes，SHA256 `a399bf1651714b5a828a97667ddcfe2d2d4a44d92f98dbd6d212e98762d6a13d`

```json
{
 "runner": "run_h31_v1.py",
 "p0": {
  "id": "P0_PRIMARY",
  "band_atr": 0.5,
  "tp": 0.015,
  "sl": 0.02
 },
 "note": "geometry counts only; no exit simulation, no PnL",
 "IS": {
  "orders": 5128,
  "fills": 860,
  "alt_open_beyond_stop": 413,
  "alt_open_or_hl_beyond_stop": 517,
  "alt_hl_only": 104,
  "alt_open_beyond_stop_long_p0": 212,
  "alt_open_beyond_stop_short_p0": 201,
  "p0_open_beyond_limit_gap": 0,
  "p0_open_beyond_own_stop": 0,
  "invalid_band": 0,
  "p0_longs": 406,
  "p0_shorts": 454,
  "band_pct_median": 4.2802,
  "band_pct_gt_stop_share": 0.957,
  "alt_open_beyond_stop_pct": 48.02,
  "alt_open_or_hl_beyond_stop_pct": 60.12
 },
 "OOS": {
  "orders": 5552,
  "fills": 816,
  "alt_open_beyond_stop": 343,
  "alt_open_or_hl_beyond_stop": 411,
  "alt_hl_only": 68,
  "alt_open_beyond_stop_long_p0": 178,
  "alt_open_beyond_stop_short_p0": 165,
  "p0_open_beyond_limit_gap": 0,
  "p0_open_beyond_own_stop": 0,
  "invalid_band": 34,
  "p0_longs": 419,
  "p0_shorts": 397,
  "band_pct_median": 3.7708,
  "band_pct_gt_stop_share": 0.9289,
  "alt_open_beyond_stop_pct": 42.03,
  "alt_open_or_hl_beyond_stop_pct": 50.37
 }
}
```


由 77 本人決定。
