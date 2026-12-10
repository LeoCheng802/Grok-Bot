"""H31 v3 self-test suite (offline; synthetic data only). Usage: python3 tests/test_h31_v3.py [--skip-smoke]
Writes tests/test_summary.json. Every check must pass."""
import ast, hashlib, json, os, re, shutil, subprocess, sys, tempfile, importlib.util
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
RUN = ROOT / "run_h31_v3.py"; SPEC = ROOT / "H31_MakerBandFade_v3_prereg.json"
V2REF = ROOT / "tools/v2_reference"; V2RUN = V2REF / "run_h31_v2.py"; V2SPEC = V2REF / "H31_MakerBandFade_v2_prereg.json"
V1REF = ROOT / "tools/v1_reference"; V1RUN = V1REF / "run_h31_v1.py"; V1SPEC = V1REF / "H31_MakerBandFade_v1_prereg.json"
BASE26 = ROOT / "tools/base_h26_v1_runner.py"; BASE29 = ROOT / "tools/base_h29_v3_runner.py"
SMOKE = ROOT / "smoke"; OUT = HERE / "smoke_out"
SYN = Path(os.environ.get("H31_SYNTH_ROOT", tempfile.gettempdir()))
MODES = ["clean", "planted", "common", "dirty", "thin"]
results = []
def check(name, cond, detail=""):
    results.append({"name": name, "passed": bool(cond), "detail": str(detail)[:400]})
    print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail and not cond else ""), flush=True)
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sha_posix(p):
    return hashlib.sha256(Path(p).read_bytes().replace(b"\r\n", b"\n").rstrip(b"\n") + b"\n").hexdigest()
def load_runner():
    s = importlib.util.spec_from_file_location("h31run", RUN); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
m = load_runner()
spec = json.loads(SPEC.read_text(encoding="utf-8"))

# ---------------- 1. static / provenance ----------------
check("base_h26_sha256_70aaaf6c", sha_posix(BASE26).startswith("70aaaf6c") or sha(BASE26).startswith("70aaaf6c"))
check("base_h29_sha256_0727f5c5", sha_posix(BASE29).startswith("0727f5c5") or sha(BASE29).startswith("0727f5c5"))
def fdefs(path):
    t = ast.parse(Path(path).read_text(encoding="utf-8")); return {n.name: n for n in t.body if isinstance(n, ast.FunctionDef)}, t
rf, rtree = fdefs(RUN); f26, _ = fdefs(BASE26); f29, _ = fdefs(BASE29)
ch = spec["chassis_inherited"]
bad = [n for n in ch["verbatim_from_h26_v1_runner_70aaaf6c"] if n not in rf or ast.dump(rf[n]) != ast.dump(f26[n])]
check("verbatim_h26_functions_ast_identical(20)", not bad and len(ch["verbatim_from_h26_v1_runner_70aaaf6c"]) == 20, bad)
bad = [n for n in ch["verbatim_from_h29_v3_runner_0727f5c5"] if n not in rf or ast.dump(rf[n]) != ast.dump(f29[n])]
check("verbatim_h29_functions_ast_identical(8)", not bad and len(ch["verbatim_from_h29_v3_runner_0727f5c5"]) == 8, bad)
names = [n.name for n in rtree.body if isinstance(n, ast.FunctionDef)]
check("no_duplicate_function_names", len(names) == len(set(names)))
allf = set(ch["verbatim_from_h26_v1_runner_70aaaf6c"]) | set(ch["verbatim_from_h29_v3_runner_0727f5c5"]) | set(ch["new_in_h31"]) | {"_utc_ms", "_disable_network"}
check("spec_chassis_lists_cover_all_runner_functions", set(names) == allf, sorted(set(names) ^ allf))
pf = subprocess.run([sys.executable, "-m", "pyflakes", str(RUN)], capture_output=True, text=True)
check("pyflakes_clean", pf.returncode == 0 and not pf.stdout.strip(), pf.stdout[:300])
check("runner_embeds_spec_sha256_posix", m.EXPECTED_SPEC_SHA256 == sha_posix(SPEC), (m.EXPECTED_SPEC_SHA256, sha_posix(SPEC)))
check("spec_file_lf_single_trailing_newline", SPEC.read_bytes().endswith(b"}\n") and b"\r" not in SPEC.read_bytes())
check("runner_lf_only", b"\r" not in RUN.read_bytes())
check("no_placeholders_left", "@@" not in RUN.read_text(encoding="utf-8"))
# frozen data hashes = same frozen release as H23-H30 + tick manifest
check("frozen_input_hashes", (m.EXPECTED_NPZ_MANIFEST_SHA256, m.EXPECTED_VOL4H_DB_SHA256, m.EXPECTED_FUNDING_DB_SHA256, m.EXPECTED_H14_CSV_SHA256,
      m.EXPECTED_TICK_MANIFEST_SHA256, m.EXPECTED_NPZ_COUNT, m.EXPECTED_FUNDING_ROWS, m.EXPECTED_FUNDING_COINS) ==
      ("cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5", "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72",
       "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c", "36da5984510c12d53df6c3c6d6f6f4d11c5c7923912f4b59b4579ec70b78fd07",
       "b6b4fde6dc84cc26d72258a38e4b6059ca1fe2fa24bea369f9a792e5e36d71b8", 286, 960245, 286))
fi = spec["data_inventory"]["frozen_inputs"]
check("spec_inventory_hashes_match_runner", fi["npz_manifest_sha256"] == m.EXPECTED_NPZ_MANIFEST_SHA256 and fi["cache_v3_manifest_sha256"] == m.EXPECTED_TICK_MANIFEST_SHA256
      and fi["vol4h_db_sha256"] == m.EXPECTED_VOL4H_DB_SHA256 and fi["funding_db_sha256"] == m.EXPECTED_FUNDING_DB_SHA256
      and fi["listing_table"]["sha256"] == m.EXPECTED_NEW_LISTING_TABLE_SHA256 and fi["funding_pnl_range_rows"] == m.EXPECTED_FUNDING_ROWS)
# constants vs spec
rc = spec["random_control"]
check("seeds_new_distinct_and_match_spec", (m.MC_TRADE_SEED, m.MC_EVENT_SEED, m.PLACEBO_SEED) == (20261216, 20261217, 20261218)
      and rc["per_trade_version_G5a"]["seed"] == 20261216 and rc["per_event_version_G5b"]["seed"] == 20261217
      and spec["placebo"]["A_random_band_depth"]["seed"] == 20261218
      and not ({m.MC_TRADE_SEED, m.MC_EVENT_SEED, m.PLACEBO_SEED} & {20261210, 20261212, 20261213, 20261214, 20261215}))
check("mc100_and_20_placebo_draws", m.MC_TRIALS == 100 and m.PLACEBO_DRAWS == 20 and rc["per_trade_version_G5a"]["trials"] == 100
      and spec["placebo"]["A_random_band_depth"]["draws"] == 20)
check("adv7_20M_fixed_k8_pool12", m.VOL_MIN_USDT == 20_000_000.0 and m.WARMUP_VALID_1D == 90 and m.K_TOP_ADV == 8 and m.MIN_POOL == 12
      and spec["trials"]["fixed_for_all"]["adv7_floor_usdt"] == 20000000 and spec["universe"]["min_pool"] == 12)
check("costs_maker_taker", m.MAKER_SIDE == {"1x": 0.0002, "2x": 0.0004} and m.TAKER_SIDE == {"1x": 0.0008, "2x": 0.0016}
      and spec["data_inventory"]["fees"]["h31_cost_model"]["maker_side"]["1x"] == 0.0002 and spec["data_inventory"]["fees"]["h31_cost_model"]["taker_side"]["2x"] == 0.0016)
check("order_life_8x30m_pen_1bp_risk", m.ENTRY_WINDOW_BARS == 8 and m.PEN_MIN_BP == 0.0001 and m.RISK_R == 100.0 and m.MAX_NOTIONAL == 5000.0
      and m.ADVERSE_BARS == (1, 2, 4, 8) and spec["trials"]["fixed_for_all"]["order_life_bars_30m"] == 8)
check("gate_keys_16_same_order_as_spec", m.GATE_KEYS == list(spec["frozen_pass_fail_gates_all_16_required_at_2x"]) and len(m.GATE_KEYS) == 16)
tr = {c["id"]: {k: c[k] for k in ("band_atr", "tp", "sl")} for c in m.TRIALS}
st_tr = {k: v for k, v in spec["trials"].items() if k[:2] in ("P0", "N1", "N2", "N3", "N4", "N5", "N6")}
check("trials_match_spec_P0_N1_N6", tr == st_tr and len(tr) == 7, (tr, st_tr))
check("p0_tp_1_5pct_neighbors_1_0_and_2_0", tr["P0_PRIMARY"]["tp"] == 0.015 and tr["N1_TP_1_0PCT"]["tp"] == 0.010 and tr["N2_TP_2_0PCT"]["tp"] == 0.020
      and m.TP_NEIGHBORS == ("N1_TP_1_0PCT", "N2_TP_2_0PCT"))
check("tp_source_77_habit_in_advance_no_pick", "77" in spec["trials"]["tp_source"] and "事前給定" in spec["trials"]["tp_source"]
      and "不准事後" in spec["trials"]["tp_source"] and "01:40" in spec["trials"]["tp_source"] and "待 77 提供" not in SPEC.read_text(encoding="utf-8"))
U = m._utc_ms
check("windows_IS_OOS", m.WINDOWS == {"IS": {"start": U(2023, 4, 1), "end_entry": U(2024, 12, 31), "force_close": U(2025, 1, 1)},
                                      "OOS": {"start": U(2025, 1, 1), "end_entry": U(2026, 11, 25), "force_close": U(2026, 11, 26)}}, m.WINDOWS)
check("ledger_115_plus_1_eq_116", m.PRIOR_TRIALS_APPROX == 115 and spec["series_trial_ledger"]["cumulative_trials_approx"] == 116
      and spec["series_trial_ledger"]["prior_trials_approx_through_h30_v1"] == 115
      and spec["series_trial_ledger"]["h31_v2_additions"] == 0 and m.H31_V2_TRIAL_ADDITIONS == 0
      and spec["series_trial_ledger"]["h31_v3_additions"] == 0 and m.H31_V3_TRIAL_ADDITIONS == 0
      and m.PRIOR_TRIALS_APPROX + m.H31_TRIAL_ADDITIONS + m.H31_V2_TRIAL_ADDITIONS + m.H31_V3_TRIAL_ADDITIONS == 116)
check("lock_thresholds_match_spec", (m.LOCK_MIN_30M_COVERAGE, m.LOCK_MIN_EXECUTED_RATE, m.LOCK_MIN_MEDIAN_POOL, m.LOCK_MIN_P0_FILLS, m.LOCK_MIN_IS_YEAR_FILLS,
      m.LOCK_MAX_OCO_AMBIGUOUS_SHARE, m.LOCK_MAX_MISSING_FUNDING, m.LOCK_MIN_DISTINCT_FILLED_COINS, m.LOCK_MAX_TICK_MISSING_SHARE)
      == (0.99, 0.95, 20, 400, 60, 0.05, 0.01, 20, 0.01) and len(spec["lock_preconditions"]["pnl_free_from_precheck"]) == 9)
check("gate_thresholds", (m.MIN_FILLS_IS, m.MIN_FILLS_OOS, m.G11_MIN_EXECUTED_RATE, m.MIN_IS_YEAR_FILLS, m.MIN_PER_FILL_EDGE_USDT, m.MIN_PER_ORDER_EDGE_USDT,
      m.G14_MIN_YEAR_TRADES, m.G14_MIN_POSITIVE_YEARS, m.G6_PASS_PF) == (100, 100, 0.90, 60, 3.0, 1.0, 30, 3, 1.15))
# spec content
st = SPEC.read_text(encoding="utf-8")
for key in ["context", "data_inventory", "known_limitations", "hypothesis", "universe", "order_and_fill_model", "trials", "random_control", "placebo",
            "frozen_pass_fail_gates_all_16_required_at_2x", "verdict_rules", "results_json_requirements", "mandatory_pnl_free_outputs",
            "governance", "lock_preconditions", "prior_exposure_disclosure", "series_trial_ledger", "change_log"]:
    check(f"spec_has_{key}", key in spec)
check("spec_h30_shelved_not_locked", "依 77 指示 H30 v1 擱置、不鎖版" in spec["context"]["h30_v1_status"] and "7560139281" in spec["context"]["h30_v1_status"])
di = spec["data_inventory"]
check("spec_inventory_no_1m_5m_15m_no_book", di["bars_absent"] == ["1m", "5m", "15m"] and "沒有訂單簿" in di["trades_or_orderbook"]
      and len(di["fees"]["sources"]) >= 2 and "0.02%" in di["fees"]["okx_regular_usdt_perp"])
check("spec_known_limitation_sl_first", "算先停損" in spec["known_limitations"][0])
led = spec["series_trial_ledger"]["note"]
check("spec_ledger_note_113_114_115_122_121", all(x in led for x in ("116", "113", "114", "115", "7543023540", "122", "121")))
check("spec_lock_needs_77_personal_approval", "77 本人核准" in json.dumps(spec["lock_preconditions"], ensure_ascii=False)
      and "77 本人" in spec["governance"]["lock_requires_77_personal_approval"])
fr = spec["governance"]["freeze_rule"]
check("spec_freeze_rule_no_tuning_no_adv_relax", "不准調" in fr and "不准放寬 ADV" in fr and "20M" in fr)
pe = spec["prior_exposure_disclosure"]
check("spec_prior_exposure_h29_h30_correction", "1,252.95" in pe["H29_results_seen"] and "BERA" in pe["H29_results_seen"]
      and "7560139281" in pe["H30_precheck_seen"] and "盒子上沒有鎖定資料" in pe["H30_prereg_correction"] and "H31_inventory_seen" in pe)
g = spec["frozen_pass_fail_gates_all_16_required_at_2x"]
check("spec_G15_strict_best_draw_per_order", "最好的一次 <= P0" in g["G15_PLACEBO_A_RANDOM_BAND_DEPTH_STRICT"] and "含未成交" in g["G15_PLACEBO_A_RANDOM_BAND_DEPTH_STRICT"])
check("spec_G5_both_p99_same_fills", "同時" in g["G5_BEAT_RANDOM_DIRECTION_MC100_P99_PER_TRADE_AND_PER_EVENT"] and "20261217" in g["G5_BEAT_RANDOM_DIRECTION_MC100_P99_PER_TRADE_AND_PER_EVENT"])
check("spec_G6_tp_neighbors_required", "N1" in g["G6_NEIGHBOR_ROBUSTNESS_TP_NEIGHBORS_REQUIRED"] and "N2" in g["G6_NEIGHBOR_ROBUSTNESS_TP_NEIGHBORS_REQUIRED"] and "都必須過" in g["G6_NEIGHBOR_ROBUSTNESS_TP_NEIGHBORS_REQUIRED"])
check("spec_G12_unfilled_in_denominator", "不得從分母剔除" in g["G12_PRICE_EDGE_AFTER_2X_COST_PER_FILL_AND_PER_ORDER"])
check("spec_G13_and_G8_present", "G13_OOS_BETA_RESIDUAL_VS_MATURE_POOL" in g and "G8_SINGLE_COIN_CONCENTRATION" in g)
for path in (SPEC, RUN):
    txt = path.read_text(encoding="utf-8")
    LIVE_FLAG = "live" + "_" + "approved"
    check(f"no_live_flag_in_{path.name}", LIVE_FLAG not in txt.lower())
    check(f"no_private_paths_in_{path.name}", not re.search(r"/home/|/workspace|/Users/|/tmp/|C:\\\\|/cursor/", txt))
    check(f"no_secret_literals_in_{path.name}", not re.search(r"(api[_-]?key|secret[_-]?key|passphrase)\s*[:=]\s*['\"][^'\"]+", txt, re.I))
src = RUN.read_text(encoding="utf-8")
check("runner_no_network_or_env_modules", not re.search(r"^\s*(import|from)\s+(urllib|requests|http|subprocess|ssl)\b", src, re.M) and "os.environ" not in src)

# ---------------- 2. unit tests: fill / exit model ----------------
E = m._utc_ms(2024, 6, 3); M30 = m.M30_MS; D = m.DAY_MS
def bars(n=96, px=100.0):
    ts = E + np.arange(n, dtype=np.int64) * M30
    o = np.full(n, px); c = np.full(n, px); h = np.full(n, px + 0.05); l = np.full(n, px - 0.05)
    return {"ts": ts, "o": o, "h": h, "l": l, "c": c}
def setbar(f, k, o=None, h=None, l=None, c=None):
    for key, v in (("o", o), ("h", h), ("l", l), ("c", c)):
        if v is not None: f[key][k] = v
tick = 0.01; L, Uq = 98.0, 102.0; WE = E + 8 * M30
f = bars(); setbar(f, 2, l=98.0)
check("fill_touch_is_not_fill", m.find_fill(f, 0, 48, WE, L, Uq, tick) is None)
f = bars(); setbar(f, 2, l=97.995)
check("fill_less_than_one_unit_not_fill", m.find_fill(f, 0, 48, WE, L, Uq, tick) is None)
f = bars(); setbar(f, 2, l=97.99)
check("fill_one_tick_through_fills_long", m.find_fill(f, 0, 48, WE, L, Uq, tick) == (2, 1, False))
f = bars(); setbar(f, 3, h=102.01)
check("fill_short_needs_1bp_when_1bp_gt_tick", m.find_fill(f, 0, 48, WE, L, Uq, tick) is None)
f = bars(); setbar(f, 3, h=102.0102)
check("fill_short_at_upper", m.find_fill(f, 0, 48, WE, L, Uq, tick) == (3, -1, False))
f = bars(); setbar(f, 2, l=97.995)
check("fill_1bp_floor_when_tick_tiny", m.find_fill(f, 0, 48, WE, L, Uq, 0.0001) is None and m.pen_unit(98.0, 0.0001) == 98.0 * 0.0001)
f = bars(); setbar(f, 8, l=97.0)
check("fill_after_4h_window_ignored", m.find_fill(f, 0, 48, WE, L, Uq, tick) is None)
f = bars(); setbar(f, 1, l=97.0, h=103.0, c=99.0)
check("oco_same_bar_close_below_mid_long_ambiguous", m.find_fill(f, 0, 48, WE, L, Uq, tick) == (1, 1, True))
f = bars(); setbar(f, 1, l=97.0, h=103.0, c=100.5)
check("oco_same_bar_close_above_mid_short_ambiguous", m.find_fill(f, 0, 48, WE, L, Uq, tick) == (1, -1, True))
check("tick_rounding", m.floor_tick(98.0049, 0.01) == 98.0 and m.ceil_tick(101.991, 0.01) == 102.0 and m.ceil_tick(102.0, 0.01) == 102.0)
P = 100.0; tp = 0.015; sl = 0.02; EN = E + D
f = bars(); setbar(f, 2, h=101.6)
r = m.sim_exit(f, 2, 1, P, tp, sl, tick, 48, EN)
check("no_tp_in_fill_bar", r["reason"] == "timeout" and r["exit_px"] == f["o"][48] and r["exit_ts"] == EN)
f = bars(); setbar(f, 2, l=97.9)
check("sl_allowed_in_fill_bar", m.sim_exit(f, 2, 1, P, tp, sl, tick, 48, EN)["reason"] == "sl_fill_bar")
f = bars(); setbar(f, 5, h=101.51016)
r = m.sim_exit(f, 2, 1, P, tp, sl, tick, 48, EN)
check("tp_one_unit_through_hits_at_tp_price", r["reason"] == "tp" and r["exit_px"] == 101.5 and r["tp_px"] == 101.5)
f = bars(); setbar(f, 5, h=101.51)
check("tp_less_than_one_unit_not_filled", m.sim_exit(f, 2, 1, P, tp, sl, tick, 48, EN)["reason"] == "timeout")
f = bars(); setbar(f, 5, h=101.6, l=97.9)
r = m.sim_exit(f, 2, 1, P, tp, sl, tick, 48, EN)
check("same_bar_tp_and_sl_resolves_to_sl", r["reason"] == "sl" and r["same_bar_tp_sl"] is True and abs(r["exit_px"] - 98.0) < 1e-12)
f = bars(); setbar(f, 6, o=97.0, l=96.5)
r = m.sim_exit(f, 2, 1, P, tp, sl, tick, 48, EN)
check("gap_through_sl_exits_at_open", r["reason"] == "sl_gap" and r["exit_px"] == 97.0)
f = bars(); setbar(f, 6, l=98.49)
r = m.sim_exit(f, 2, -1, P, tp, sl, tick, 48, EN)
check("short_tp_rounded_away_and_hit", r["reason"] == "tp" and r["exit_px"] == 98.5)
fs = {k: v[:48] for k, v in bars().items()}
r = m.sim_exit(fs, 2, 1, P, tp, sl, tick, 48, EN)
check("data_end_when_no_bar_after", r["reason"] == "data_end" and r["exit_px"] == fs["c"][47])
fg = bars(); fg = {k: np.concatenate([v[:48], v[48:] if k != "ts" else v[48:] + 8 * D]) for k, v in fg.items()}
check("data_end_when_next_bar_beyond_7d", m.sim_exit(fg, 2, 1, P, tp, sl, tick, 48, EN)["reason"] == "data_end")
fund = {"X": {"obs_ts": np.zeros(0, np.int64), "obs_rate": np.zeros(0), "miss_ts": np.zeros(0, np.int64), "unit_cum": np.zeros(1)}}
t_tp = m.make_trade(fund, "X", 1, 100.0, int(E), {"exit_px": 101.5, "exit_ts": int(E + 3 * M30), "reason": "tp", "tp_px": 101.5, "sl_px": 98.0, "same_bar_tp_sl": False}, 0.02)
t_sl = m.make_trade(fund, "X", 1, 100.0, int(E), {"exit_px": 98.0, "exit_ts": int(E + 3 * M30), "reason": "sl", "tp_px": 101.5, "sl_px": 98.0, "same_bar_tp_sl": False}, 0.02)
check("qty_risk_100_and_notional_cap", abs(t_tp["qty"] - 50.0) < 1e-9 and abs(m.make_trade(fund, "X", 1, 100.0, int(E), dict(t_tp, exit_ts=int(E + M30)), 0.015)["qty"] - 50.0) < 1e-9)
check("cost_maker_entry_maker_tp", abs(t_tp["cost_2x"] - 50 * (100 + 101.5) * 0.0004) < 1e-9 and abs(t_tp["price_gross"] - 75.0) < 1e-9)
check("cost_maker_entry_taker_stop", abs(t_sl["cost_2x"] - (50 * 100 * 0.0004 + 50 * 98 * 0.0016)) < 1e-9 and abs(t_sl["price_gross"] + 100.0) < 1e-9)
fa = bars(); fa["c"][3] = 99.0; fa["c"][4] = 101.0
adv = m.adverse_moves(fa, 2, 1, 100.0)
check("adverse_moves_signed_bp", abs(adv[1] + 100.0) < 1e-9 and abs(adv[2] - 100.0) < 1e-9 and m.adverse_moves(fa, 2, -1, 100.0)[1] == 100.0)
# controls on hand-made runs
def fake_order(Eo, side, net, alt_net, pg=None, apg=None):
    tr_ = {"net_2x": net, "price_gross": net if pg is None else pg}; al = {"net_2x": alt_net, "price_gross": alt_net if apg is None else apg}
    return {"E": Eo, "side": side, "trade": tr_, "alt": al, "filled": True}
ords = [fake_order(E + (i // 4) * D, 1 if i % 2 else -1, 10.0, -12.0) for i in range(40)] + [{"E": E, "filled": False}]
run = {"window": "OOS", "orders": ords}
ra = m.run_random(run, "RAND_TRADE", 20261216); rb = m.run_random(run, "RAND_EVENT", 20261217)
check("random_uses_same_fills_unfilled_stay_unfilled", ra["fills_per_trial"] == 40 and rb["fills_per_trial"] == 40 and ra["all_valid"] and rb["events_with_fills"] == 10)
check("random_reproducible", m.run_random(run, "RAND_TRADE", 20261216)["_p99_raw"] == ra["_p99_raw"])
check("random_p99_below_all_p0_side", ra["_p99_raw"] < 400.0 and rb["_p99_raw"] < 400.0)
check("random_fails_closed_without_alt", not m.run_random({"window": "OOS", "orders": [{"E": E, "side": 1, "trade": {"net_2x": 1.0}}]}, "RAND_TRADE", 1)["all_valid"])
ords_c = []
for dd in range(30):
    for i in range(8):
        sd = 1 if (dd % 2) else -1
        ords_c.append(fake_order(E + dd * D, sd, 5.0 + 50.0 * sd, 5.0 - 50.0 * sd))
runc = {"window": "OOS", "orders": ords_c}
check("per_event_p99_wider_than_per_trade_when_clustered", m.run_random(runc, "RAND_EVENT", 20261217)["_p99_raw"] > m.run_random(runc, "RAND_TRADE", 20261216)["_p99_raw"])
# build_gates fixtures
def win(net=5000, pg=4000, fu=200, fills=400, pf=1.6, sh=1.2, mdd=900, pen=500, pfill=5.0, pord=2.0, yrs=None, rate=1.0):
    return {"_net2_raw": net, "_pg_raw": pg, "_fu_raw": fu, "filled_trades": fills, "_pf2_raw": pf, "_sharpe2_raw": sh, "_mdd2_raw": mdd,
            "_pen_raw": pen, "_pn_fill_raw": pfill, "_pn_order_raw": pord, "executed_event_rate": rate,
            "coin_concentration": {"top1_net_2x_usdt": 800.0, "net_2x_ex_top1_coin_usdt": 4200.0}, "by_event_calendar_year": yrs or {}}
IS = win(yrs={"2023": {"trades": 200, "price_net_2x_usdt": 100.0}, "2024": {"trades": 200, "price_net_2x_usdt": 50.0}})
OOS = win(yrs={"2025": {"trades": 200, "price_net_2x_usdt": 100.0}, "2026": {"trades": 200, "price_net_2x_usdt": -5.0}})
rA = {"all_valid": True, "_p99_raw": 3000.0}; rB = {"all_valid": True, "_p99_raw": 4000.0}
nb_all = {k: True for k in m.TP_NEIGHBORS + m.OTHER_NEIGHBORS}
g7 = {"status": "COMPUTED", "passed": True}; br = {"status": "COMPUTED", "passed": True}; g15 = {"status": "COMPUTED", "passed": True}
G0 = m.build_gates(IS, OOS, rA, rB, nb_all, g7, br, g15)
check("gates_fixture_all_pass_provisional", all(G0.values()) and m.decide_verdict(G0, False).startswith("PROVISIONAL"))
G1 = m.build_gates(IS, OOS, rA, {"all_valid": True, "_p99_raw": 5000.0}, nb_all, g7, br, g15)
k5 = "G5_BEAT_RANDOM_DIRECTION_MC100_P99_PER_TRADE_AND_PER_EVENT"
check("G5_fails_if_per_event_p99_not_beaten(tie)", not G1[k5] and sum(not v for v in G1.values()) == 1)
check("G5_fails_if_per_trade_p99_not_beaten", not m.build_gates(IS, OOS, {"all_valid": True, "_p99_raw": 6000.0}, rB, nb_all, g7, br, g15)[k5])
check("G5_fails_closed_on_invalid_trials", not m.build_gates(IS, OOS, rA, {"all_valid": False, "_p99_raw": 1.0}, nb_all, g7, br, g15)[k5])
k6 = "G6_NEIGHBOR_ROBUSTNESS_TP_NEIGHBORS_REQUIRED"
check("G6_fails_if_N1_tp_neighbor_fails", not m.build_gates(IS, OOS, rA, rB, dict(nb_all, N1_TP_1_0PCT=False), g7, br, g15)[k6])
check("G6_fails_if_N2_tp_neighbor_fails", not m.build_gates(IS, OOS, rA, rB, dict(nb_all, N2_TP_2_0PCT=False), g7, br, g15)[k6])
check("G6_passes_with_3_of_N3_N6", m.build_gates(IS, OOS, rA, rB, dict(nb_all, N4_BAND_0_75ATR=False), g7, br, g15)[k6])
check("G6_fails_with_2_of_N3_N6", not m.build_gates(IS, OOS, rA, rB, dict(nb_all, N4_BAND_0_75ATR=False, N6_SL_3_0PCT=False), g7, br, g15)[k6])
check("G6_neighbor_pass_rule", m.neighbor_pass({"_net2_raw": 1.0, "_pf2_raw": 1.15}) and not m.neighbor_pass({"_net2_raw": 1.0, "_pf2_raw": 1.149})
      and not m.neighbor_pass({"_net2_raw": -1.0, "_pf2_raw": 3.0}) and not m.neighbor_pass({"_net2_raw": 1.0, "_pf2_raw": None}))
check("G7_unverified_fails", not m.build_gates(IS, OOS, rA, rB, nb_all, {"status": "UNVERIFIED", "passed": True}, br, g15)["G7_H14_ORTHOGONALITY"])
check("G13_unverified_fails", not m.build_gates(IS, OOS, rA, rB, nb_all, g7, {"status": "INSUFFICIENT", "passed": True}, g15)["G13_OOS_BETA_RESIDUAL_VS_MATURE_POOL"])
Gc = m.build_gates(IS, win(pg=-300, fu=6000, net=4000, pfill=-1.0, pord=-0.5, yrs=OOS["by_event_calendar_year"]), rA, rB, nb_all, g7, br, g15)
check("funding_only_profit_fails_G10_G12", not Gc["G10_IS_AND_OOS_PRICE_GROSS_POSITIVE"] and not Gc["G12_PRICE_EDGE_AFTER_2X_COST_PER_FILL_AND_PER_ORDER"] and Gc["G1_OOS_NET_AND_TOTAL_GROSS_POSITIVE"])
check("G12_per_order_edge_required_even_if_per_fill_ok", not m.build_gates(IS, win(pord=0.9, yrs=OOS["by_event_calendar_year"]), rA, rB, nb_all, g7, br, g15)["G12_PRICE_EDGE_AFTER_2X_COST_PER_FILL_AND_PER_ORDER"])
IS_y = win(yrs={"2023": {"trades": 20, "price_net_2x_usdt": 100.0}, "2024": {"trades": 200, "price_net_2x_usdt": 50.0}})
check("G11_min_IS_year_fills", not m.build_gates(IS_y, OOS, rA, rB, nb_all, g7, br, g15)["G11_EXECUTED_EVENT_RATE_AND_MIN_IS_YEAR_FILLS"])
check("G11_executed_rate", not m.build_gates(win(rate=0.89, yrs=IS["by_event_calendar_year"]), OOS, rA, rB, nb_all, g7, br, g15)["G11_EXECUTED_EVENT_RATE_AND_MIN_IS_YEAR_FILLS"])
Gy = m.build_gates(win(yrs={"2023": {"trades": 200, "price_net_2x_usdt": -1.0}, "2024": {"trades": 200, "price_net_2x_usdt": -1.0}}), OOS, rA, rB, nb_all, g7, br, g15)
check("G14_needs_an_IS_year", not Gy["G14_CALENDAR_YEAR_PRICE_SIGN_CONSISTENCY"])
check("G8_top1_share_gt_half_fails", not m.build_gates(IS, dict(OOS, coin_concentration={"top1_net_2x_usdt": 3000.0, "net_2x_ex_top1_coin_usdt": 2000.0}), rA, rB, nb_all, g7, br, g15)["G8_SINGLE_COIN_CONCENTRATION"])
check("G9_stop_penalty", not m.build_gates(IS, dict(OOS, _pen_raw=5000.0), rA, rB, nb_all, g7, br, g15)["G9_OOS_STOP_PLUS_0_25R_STRESS"])
pa = {"valid": True, "_mean_raw": 1.0, "_best_raw": 5.5}
check("G15_strict_best_draw_above_p0_fails", not m.placebo_a_gate({"_pn_order_raw": 5.0}, pa)["passed"])
check("G15_passes_when_best_le_p0_and_mean_lt_half", m.placebo_a_gate({"_pn_order_raw": 5.0}, dict(pa, _best_raw=5.0))["passed"])
check("G15_mean_ge_half_fails", not m.placebo_a_gate({"_pn_order_raw": 5.0}, dict(pa, _mean_raw=2.5, _best_raw=4.0))["passed"])
check("G15_p0_nonpositive_fails", not m.placebo_a_gate({"_pn_order_raw": -0.1}, dict(pa, _mean_raw=-5, _best_raw=-1))["passed"])
check("G15_unverified_fails", not m.placebo_a_gate({"_pn_order_raw": 5.0}, {"valid": False})["passed"])
check("verdict_data_invalid", m.decide_verdict(G0, True) == "DATA_INVALID_MISSING_FUNDING_GT_1PCT")
check("verdict_15_of_16_eliminated", m.decide_verdict(G1, False) == "ELIMINATED")
nb = subprocess.run([sys.executable, "-c", f"import importlib.util,socket;s=importlib.util.spec_from_file_location('r',r'{RUN}');m=importlib.util.module_from_spec(s);s.loader.exec_module(m);m._disable_network()\ntry:\n socket.create_connection(('1.1.1.1',80));print('OPEN')\nexcept RuntimeError as e:\n print('BLOCKED',e)"], capture_output=True, text=True)
check("network_disabled", nb.stdout.startswith("BLOCKED"), nb.stdout + nb.stderr[-200:])


# ---------------- 2b. v2 legacy mode + v3: alt (G5 direction control) fill-bar handling ----------------
import inspect
check("v1_reference_hashes", sha_posix(V1RUN) == "37c9c61b99d36c23b728fa90c5574befe104cc0b3c8ef16203f1d7b551955027"
      and sha_posix(V1SPEC) == "35e1fc160cb45a36ba74b9dcd1a01e33081dc9b7575d6cdc3d89ab3e08e13973")
check("sim_exit_flag_default_true_P0_unchanged", inspect.signature(m.sim_exit).parameters["check_fill_bar_sl"].default is True)
pr = rf["place_and_run"]; calls = [n for n in ast.walk(pr) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "sim_exit"]
kw = [{k.arg: ast.unparse(k.value) for k in c.keywords} for c in calls]
check("only_alt_call_passes_alt_post_fill_only_true", len(calls) == 2 and kw.count({}) == 1 and {"alt_post_fill_only": "True"} in kw
      and any(ast.unparse(c.args[2]) == "-side" for c in calls if "alt_post_fill_only" in {k.arg for k in c.keywords})
      and any(ast.unparse(c.args[2]) == "side" and not c.keywords for c in calls))
check("sim_exit_alt_post_fill_only_default_false", inspect.signature(m.sim_exit).parameters["alt_post_fill_only"].default is False)
check("sim_exit_only_called_in_place_and_run", sum(1 for fn in rf.values() if fn.name != "place_and_run" and any(isinstance(n, ast.Call) and getattr(n.func, "id", "") == "sim_exit" for n in ast.walk(fn))) == 0)
# alt of a P0 LONG fill is a SHORT at P: stop at P*1.02; bar j high/open above it BEFORE the fill must not stop it
f = bars(px=98.0); setbar(f, 2, o=100.0, h=100.5, l=97.0, c=97.5)
a_short_v1 = m.sim_exit(f, 2, -1, 98.0, tp, sl, tick, 48, EN)                         # default True (= v1 behaviour)
check("legacy_flag_true_reproduces_v1_fill_bar_stop_for_alt_short", a_short_v1["reason"] == "sl_fill_bar")
f = bars(px=98.0); setbar(f, 2, o=100.0, h=100.5, l=97.0, c=97.5)
r = m.sim_exit(f, 2, -1, 98.0, tp, sl, tick, 48, EN, check_fill_bar_sl=False)        # stop = 99.96 <= o[j]=100 -> was a false stop
check("legacy_v2mode_alt_short_open_above_stop_in_fill_bar_not_stopped", r["reason"] == "timeout" and r["exit_px"] == f["o"][48])
f = bars(px=98.0); setbar(f, 2, o=100.0, h=100.5, l=97.0, c=97.5)
r = m.sim_exit(f, 2, -1, 98.0, tp, sl, tick, 48, EN, check_fill_bar_sl=False)
check("legacy_v2mode_alt_short_fill_bar_high_alone_not_stopped", r["reason"] != "sl_fill_bar" and r["exit_bar"] != 2)
f = bars(px=98.0); setbar(f, 2, o=100.0, h=100.5, l=97.0, c=97.5); setbar(f, 3, o=100.5, h=100.6, l=99.0, c=99.5)
r = m.sim_exit(f, 2, -1, 98.0, tp, sl, tick, 48, EN, check_fill_bar_sl=False)
check("legacy_v2mode_alt_short_gap_at_next_open_exits_at_open", r["reason"] == "sl_gap" and r["exit_px"] == 100.5 and r["exit_bar"] == 3)
f = bars(px=98.0); setbar(f, 2, o=100.0, h=100.5, l=97.0, c=97.5); setbar(f, 4, o=98.0, h=100.0)
r = m.sim_exit(f, 2, -1, 98.0, tp, sl, tick, 48, EN, check_fill_bar_sl=False)
check("legacy_v2mode_alt_short_stop_checked_from_next_bar_intrabar", r["reason"] == "sl" and r["exit_bar"] == 4 and abs(r["exit_px"] - 98.0 * 1.02) < 1e-12)
# symmetric: alt of a P0 SHORT fill is a LONG; low[j] / open[j] below its stop before the fill
f = bars(px=102.0); setbar(f, 2, o=100.0, h=103.0, l=99.5, c=102.5)
check("legacy_flag_true_reproduces_v1_fill_bar_stop_for_alt_long", m.sim_exit(f, 2, 1, 102.0, tp, sl, tick, 48, EN)["reason"] == "sl_fill_bar")
f = bars(px=102.0); setbar(f, 2, o=100.0, h=103.0, l=99.5, c=102.5)
r = m.sim_exit(f, 2, 1, 102.0, tp, sl, tick, 48, EN, check_fill_bar_sl=False)        # stop = 99.96 >= o[j]=100? no: 99.96 < 100, l=99.5 <= stop
check("legacy_v2mode_alt_long_fill_bar_low_alone_not_stopped", r["reason"] != "sl_fill_bar" and r["exit_bar"] != 2)
f = bars(px=102.0); setbar(f, 2, o=100.0, h=103.0, l=99.5, c=102.5); setbar(f, 3, o=99.0, l=98.5)
r = m.sim_exit(f, 2, 1, 102.0, tp, sl, tick, 48, EN, check_fill_bar_sl=False)
check("legacy_v2mode_alt_long_gap_at_next_open_exits_at_open", r["reason"] == "sl_gap" and r["exit_px"] == 99.0 and r["exit_bar"] == 3)
# alt still gets no take-profit in the fill bar, and TP works from j+1 (same rule as P0)
f = bars(px=98.0); setbar(f, 2, o=100.0, h=100.5, l=96.0, c=97.5)
r = m.sim_exit(f, 2, -1, 98.0, tp, sl, tick, 48, EN, check_fill_bar_sl=False)
check("legacy_v2mode_alt_no_tp_in_fill_bar", r["reason"] == "timeout")
f = bars(px=98.0); setbar(f, 2, o=100.0, h=100.5, l=96.0, c=97.5); setbar(f, 3, o=97.5, l=96.0)
r = m.sim_exit(f, 2, -1, 98.0, tp, sl, tick, 48, EN, check_fill_bar_sl=False)
check("legacy_v2mode_alt_tp_from_next_bar", r["reason"] == "tp" and r["exit_bar"] == 3 and r["exit_px"] == m.floor_tick(98.0 * (1 - tp), tick))
# flag does not alter any exit when the fill bar has no stop touch / later bars identical
base = bars(); setbar(base, 5, h=101.6, l=97.9); setbar(base, 9, o=97.0, l=96.5)
same = all(m.sim_exit(base, 2, sd, P, tp, sl, tick, 48, EN) == m.sim_exit(base, 2, sd, P, tp, sl, tick, 48, EN, check_fill_bar_sl=False) for sd in (1, -1))
check("legacy_flag_is_noop_when_fill_bar_has_no_stop_touch", same)
# ---- v3 unit tests: alt_post_fill_only ----
def _load(path, name):
    mm = importlib.util.module_from_spec(importlib.util.spec_from_file_location(name, path)); mm.__spec__.loader.exec_module(mm); return mm
vm = _load(V1RUN, "h31v1ref"); v2m = _load(V2RUN, "h31v2ref")
check("v1_v2_reference_hashes", sha_posix(V2RUN) == "d66f4f39780ee2094179463a14597dda25ea8ab9269e02b6cf495f168f168cf0" and sha_posix(V2SPEC) == "db285c5763a527f4f06d9fcfe6b455b4828253f1fe44775d5b337de053faa1cb")
AP = {"alt_post_fill_only": True}
tp_s = m.floor_tick(98.0 * (1 - tp), tick); tp_l = m.ceil_tick(102.0 * (1 + tp), tick)
f = bars(px=98.0); setbar(f, 2, o=100.0, h=100.5, l=96.51, c=97.5)
r = m.sim_exit(f, 2, -1, 98.0, tp, sl, tick, 48, EN, **AP)
check("v3_alt_short_post_fill_low_through_tp_takes_profit_in_fill_bar", r["reason"] == "tp" and r["exit_bar"] == 2 and r["exit_px"] == tp_s and r["exit_ts"] == int(f["ts"][2]) + M30 and r["same_bar_tp_sl"] is False, r)
check("v3_alt_tp_in_fill_bar_is_maker_cost", m.make_trade(fund, "X", -1, 98.0, int(f["ts"][2]), r, sl)["cost_2x"] < m.make_trade(fund, "X", -1, 98.0, int(f["ts"][2]), dict(r, reason="sl", exit_px=99.96), sl)["cost_2x"])
for lo_, nm in ((96.53, "touch_only"), (96.525, "half_unit")):
    f = bars(px=98.0); setbar(f, 2, o=100.0, h=100.5, l=lo_, c=97.5)
    check(f"v3_alt_short_tp_{nm}_not_filled", m.sim_exit(f, 2, -1, 98.0, tp, sl, tick, 48, EN, **AP)["reason"] == "timeout")
f = bars(px=98.0); setbar(f, 2, o=105.0, h=110.0, l=97.0, c=97.5)
r = m.sim_exit(f, 2, -1, 98.0, tp, sl, tick, 48, EN, **AP)
check("v3_alt_short_pre_fill_open_and_high_never_stop", r["reason"] == "timeout" and r["exit_bar"] == 48)
f = bars(px=98.0); setbar(f, 2, o=100.0, h=100.5, l=97.0, c=99.97)
r = m.sim_exit(f, 2, -1, 98.0, tp, sl, tick, 48, EN, **AP)
check("v3_alt_short_close_at_stop_exits_at_stop_price_in_fill_bar", r["reason"] == "sl_fill_bar" and r["exit_bar"] == 2 and abs(r["exit_px"] - 98.0 * 1.02) < 1e-12 and r["exit_ts"] == int(f["ts"][2]) + M30)
f = bars(px=98.0); setbar(f, 2, o=100.0, h=100.5, l=97.0, c=99.95)
check("v3_alt_short_close_below_stop_not_stopped", m.sim_exit(f, 2, -1, 98.0, tp, sl, tick, 48, EN, **AP)["reason"] == "timeout")
f = bars(px=98.0); setbar(f, 2, o=100.0, h=100.5, l=96.51, c=100.5)
r = m.sim_exit(f, 2, -1, 98.0, tp, sl, tick, 48, EN, **AP)
check("v3_alt_short_tp_and_close_stop_both_true_takes_profit", r["reason"] == "tp" and r["same_bar_tp_sl"] is True and r["exit_px"] == tp_s)
f = bars(px=102.0); setbar(f, 2, o=100.0, h=103.55, l=90.0, c=101.0)
r = m.sim_exit(f, 2, 1, 102.0, tp, sl, tick, 48, EN, **AP)
check("v3_alt_long_post_fill_high_through_tp_takes_profit_in_fill_bar", r["reason"] == "tp" and r["exit_bar"] == 2 and r["exit_px"] == tp_l and r["same_bar_tp_sl"] is False, r)
for hi_, nm in ((103.53, "touch_only"), (103.54, "less_than_one_unit")):
    f = bars(px=102.0); setbar(f, 2, o=100.0, h=hi_, l=90.0, c=101.0)
    check(f"v3_alt_long_tp_{nm}_not_filled", m.sim_exit(f, 2, 1, 102.0, tp, sl, tick, 48, EN, **AP)["reason"] == "timeout")
f = bars(px=102.0); setbar(f, 2, o=90.0, h=102.5, l=85.0, c=99.96)
r = m.sim_exit(f, 2, 1, 102.0, tp, sl, tick, 48, EN, **AP)
check("v3_alt_long_close_at_stop_exits_at_stop_price_pre_fill_low_ignored", r["reason"] == "sl_fill_bar" and abs(r["exit_px"] - 102.0 * 0.98) < 1e-12 and r["exit_bar"] == 2)
f = bars(px=102.0); setbar(f, 2, o=90.0, h=102.5, l=85.0, c=99.97)
check("v3_alt_long_pre_fill_low_and_open_alone_never_stop", m.sim_exit(f, 2, 1, 102.0, tp, sl, tick, 48, EN, **AP)["reason"] == "timeout")
f = bars(px=102.0); setbar(f, 2, o=100.0, h=103.55, l=90.0, c=99.0)
r = m.sim_exit(f, 2, 1, 102.0, tp, sl, tick, 48, EN, **AP)
check("v3_alt_long_tp_and_close_stop_both_true_takes_profit", r["reason"] == "tp" and r["same_bar_tp_sl"] is True)
f = bars(px=98.0); setbar(f, 2, o=100.0, h=100.5, l=97.0, c=97.5); setbar(f, 3, o=100.5, h=100.6, l=99.0, c=99.5)
r = m.sim_exit(f, 2, -1, 98.0, tp, sl, tick, 48, EN, **AP)
check("v3_alt_next_bar_gap_stop_unchanged", r["reason"] == "sl_gap" and r["exit_px"] == 100.5 and r["exit_bar"] == 3)
f = bars(px=98.0); setbar(f, 2, o=100.0, h=100.5, l=97.0, c=97.5); setbar(f, 3, o=97.5, l=96.0)
r = m.sim_exit(f, 2, -1, 98.0, tp, sl, tick, 48, EN, **AP)
check("v3_alt_tp_from_next_bar_unchanged", r["reason"] == "tp" and r["exit_bar"] == 3 and r["exit_px"] == tp_s)
# property tests on random fixtures: (1) P0 default call identical to v1 and v2 reference; (2) alt never reads pre-fill prices; (3) alt matches an independent oracle
rng = np.random.default_rng(31); n_prop = 400; ok_p0 = ok_pre = ok_orc = True; n_tp = n_sl = n_none = 0
for _ in range(n_prop):
    sd = int(rng.choice([1, -1])); Pq = 100.0
    f = bars(px=Pq)
    for k in range(3, 48):
        step = rng.normal(0, 0.004)
        f["o"][k] = f["c"][k - 1] if k > 3 else Pq; f["c"][k] = f["o"][k] * (1 + step)
        f["h"][k] = max(f["o"][k], f["c"][k]) * (1 + abs(rng.normal(0, 0.002))); f["l"][k] = min(f["o"][k], f["c"][k]) * (1 - abs(rng.normal(0, 0.002)))
    o_, c_ = Pq * (1 + rng.uniform(-0.04, 0.04)), Pq * (1 + rng.uniform(-0.04, 0.04))
    post = Pq * (1 - sd * rng.uniform(0.0, 0.04))
    # alt side sd: alt short (sd=-1) <-> P0 long: post-fill extreme is the LOW; alt long (sd=1) <-> P0 short: post-fill extreme is the HIGH
    if sd < 0:
        lo_, hi_ = min(o_, c_, post), max(o_, c_) * (1 + abs(rng.normal(0, 0.02)))
    else:
        lo_, hi_ = min(o_, c_) * (1 - abs(rng.normal(0, 0.02))), max(o_, c_, post)
    setbar(f, 2, o=o_, h=hi_, l=lo_, c=c_)
    ok_p0 &= all(m.sim_exit(f, 2, s_, Pq, tp, sl, tick, 48, EN) == vm.sim_exit(f, 2, s_, Pq, tp, sl, tick, 48, EN) == v2m.sim_exit(f, 2, s_, Pq, tp, sl, tick, 48, EN) for s_ in (1, -1))
    r = m.sim_exit(f, 2, sd, Pq, tp, sl, tick, 48, EN, **AP)
    g = {k: v.copy() for k, v in f.items()}
    g["o"][2] = Pq * (1 + rng.uniform(-0.08, 0.08))
    if sd < 0: g["h"][2] = max(g["h"][2], g["o"][2], c_) * (1 + abs(rng.normal(0, 0.05)))
    else: g["l"][2] = min(g["l"][2], g["o"][2], c_) * (1 - abs(rng.normal(0, 0.05)))
    ok_pre &= (r == m.sim_exit(g, 2, sd, Pq, tp, sl, tick, 48, EN, **AP))
    tpx = m.ceil_tick(Pq * (1 + tp), tick) if sd > 0 else m.floor_tick(Pq * (1 - tp), tick); pt_ = m.pen_unit(tpx, tick)
    A = (float(f["h"][2]) >= tpx + pt_) if sd > 0 else (float(f["l"][2]) <= tpx - pt_)
    B = (float(f["c"][2]) <= Pq * (1 - sl)) if sd > 0 else (float(f["c"][2]) >= Pq * (1 + sl))
    if A: ok_orc &= r["reason"] == "tp" and r["exit_bar"] == 2 and r["exit_px"] == tpx and r["same_bar_tp_sl"] is B; n_tp += 1
    elif B: ok_orc &= r["reason"] == "sl_fill_bar" and r["exit_bar"] == 2 and abs(r["exit_px"] - Pq * (1 - sd * sl)) < 1e-9; n_sl += 1
    else: ok_orc &= r["exit_bar"] > 2; n_none += 1
check("v3_property_P0_default_call_identical_v1_v2_v3", ok_p0)
check("v3_property_alt_ignores_prefill_open_and_adverse_extreme", ok_pre)
check("v3_property_alt_matches_independent_oracle_and_all_three_branches_hit", ok_orc and n_tp > 10 and n_sl > 10 and n_none > 10, (n_tp, n_sl, n_none))
# end-to-end place_and_run: P0 long fill at L=96
fund_x = {"X": fund["X"]}
def pr(mod, fx, atr=8.0):
    return mod.place_and_run({}, {"X": fx}, {"X": 0.01}, fund_x, "X", 5e7, atr, E, 0.5, tp, sl, True, True)
def mk(px_after, **bar2):
    fx_ = bars(px=px_after)
    for k_ in (0, 1): setbar(fx_, k_, o=100.0, h=100.05, l=99.95, c=100.0)
    setbar(fx_, 2, **bar2); return fx_
fxA = mk(96.0, o=100.0, h=100.05, l=94.5, c=96.0)
oA = [pr(mod, fxA) for mod in (vm, v2m, m)]
check("e2e_fill_and_P0_trade_identical_v1_v2_v3", all(all(a[k] == oA[0][k] for k in ("filled", "j", "side", "P", "L", "U", "oco_ambiguous", "fill_bar_ts")) and a["trade"] == oA[0]["trade"] and a["adverse_bp"] == oA[0]["adverse_bp"] for a in oA[1:]) and oA[2]["filled"] and oA[2]["side"] == 1 and oA[2]["P"] == 96.0)
check("e2e_alt_tp_in_fill_bar_v1_false_stop_v2_timeout_v3_tp", (oA[0]["alt"]["reason"], oA[1]["alt"]["reason"], oA[2]["alt"]["reason"]) == ("sl_fill_bar", "timeout", "tp")
      and oA[2]["alt"]["exit_px"] == m.floor_tick(96.0 * (1 - tp), 0.01) and oA[2]["alt"]["exit_ts"] == oA[2]["alt"]["fill_bar_ts"] + M30, [a["alt"]["reason"] for a in oA])
check("e2e_alt_same_fill_price_time_opposite_side_qty", all(a["alt"]["fill_bar_ts"] == a["trade"]["fill_bar_ts"] and a["alt"]["entry_px"] == a["trade"]["entry_px"] and a["alt"]["side"] == -a["trade"]["side"] and a["alt"]["qty"] == a["trade"]["qty"] for a in oA))
fxB = mk(98.0, o=100.0, h=100.05, l=95.9, c=98.0)
oB = [pr(mod, fxB) for mod in (vm, v2m, m)]
check("e2e_alt_close_beyond_stop_v2_exits_worse_at_next_open_v3_at_stop_price", oB[1]["alt"]["reason"] == "sl_gap" and oB[1]["alt"]["exit_px"] == 98.0
      and oB[2]["alt"]["reason"] == "sl_fill_bar" and abs(oB[2]["alt"]["exit_px"] - 96.0 * 1.02) < 1e-12 and oB[1]["alt"]["exit_px"] > oB[2]["alt"]["exit_px"] and oB[1]["trade"] == oB[2]["trade"] == oB[0]["trade"])
fxC = bars(px=104.0)
for k_ in (0, 1): setbar(fxC, k_, o=100.0, h=100.05, l=99.95, c=100.0)
setbar(fxC, 2, o=100.0, h=105.6, l=100.0, c=104.1)
oC = [pr(mod, fxC) for mod in (vm, v2m, m)]
check("e2e_short_side_symmetric_alt_long_tp_in_fill_bar", oC[2]["side"] == -1 and oC[0]["trade"] == oC[1]["trade"] == oC[2]["trade"] and oC[2]["alt"]["side"] == 1 and oC[2]["alt"]["reason"] == "tp"
      and oC[2]["alt"]["exit_px"] == m.ceil_tick(104.0 * (1 + tp), 0.01) and oC[0]["alt"]["reason"] == "sl_fill_bar" and oC[1]["alt"]["reason"] == "timeout", [a["alt"]["reason"] for a in oC])
fxD = mk(96.0, o=100.0, h=100.05, l=95.9, c=96.0)
oD = [pr(mod, fxD) for mod in (vm, v2m, m)]
check("e2e_nothing_resolvable_in_fill_bar_v3_equals_v2", oD[1]["alt"] == oD[2]["alt"] and oD[1]["alt"]["reason"] == "timeout")
ib = m.place_and_run({}, {"X": bars()}, {"X": 0.01}, fund_x, "X", 5e7, 250.0, E, 0.5, tp, sl, True, True)
check("invalid_band_unfilled_flagged_no_negative_price", ib.get("invalid_band") is True and ib["filled"] is False and "trade" not in ib and ib["L"] <= 0)
check("v3_known_limitations_and_notes_added", any("v3 更正" in x for x in m.KNOWN_LIMITATIONS) and any("invalid_band 是真實的極端行情" in x for x in m.KNOWN_LIMITATIONS)
      and m.KNOWN_LIMITATIONS[:len(v2m.KNOWN_LIMITATIONS)] == v2m.KNOWN_LIMITATIONS and m.INTERPRETATION_NOTES[:len(v2m.INTERPRETATION_NOTES)] == v2m.INTERPRETATION_NOTES
      and any("止盈 1.0%" in x and "實盤" in x for x in m.INTERPRETATION_NOTES) and any("掛越深越好" in x for x in m.INTERPRETATION_NOTES))
check("v1_v2_v3_trials_gates_constants_identical", all(m.TRIALS == x.TRIALS and m.GATE_KEYS == x.GATE_KEYS and m.WINDOWS == x.WINDOWS and m.MAKER_SIDE == x.MAKER_SIDE and m.TAKER_SIDE == x.TAKER_SIDE
      and (m.MC_TRADE_SEED, m.MC_EVENT_SEED, m.PLACEBO_SEED, m.MC_TRIALS, m.PLACEBO_DRAWS) == (x.MC_TRADE_SEED, x.MC_EVENT_SEED, x.PLACEBO_SEED, x.MC_TRIALS, x.PLACEBO_DRAWS)
      and (m.K_TOP_ADV, m.MIN_POOL, m.VOL_MIN_USDT, m.ENTRY_WINDOW_BARS, m.PEN_MIN_BP, m.RISK_R, m.MAX_NOTIONAL) == (x.K_TOP_ADV, x.MIN_POOL, x.VOL_MIN_USDT, x.ENTRY_WINDOW_BARS, x.PEN_MIN_BP, x.RISK_R, x.MAX_NOTIONAL) for x in (vm, v2m)))
vf, _ = fdefs(V1RUN); v2f, _ = fdefs(V2RUN)
diff_v2 = sorted(n for n in rf if n in v2f and ast.dump(rf[n]) != ast.dump(v2f[n]))
diff_v1 = sorted(n for n in rf if n in vf and ast.dump(rf[n]) != ast.dump(vf[n]))
check("v3_runner_changed_functions_vs_v2_are_only_the_expected", set(diff_v2) == {"sim_exit", "place_and_run", "summarize", "precheck_table", "main", "flipped_book"}, diff_v2)
check("v3_runner_changed_functions_vs_v1_are_only_the_expected", set(diff_v1) == {"sim_exit", "place_and_run", "summarize", "precheck_table", "main", "flipped_book"}, diff_v1)
check("v3_runner_has_no_new_or_removed_functions", set(rf) == set(vf) == set(v2f))
RENAME = {("version",), ("status",), ("runner", "file"), ("runner", "modes")}
def append_only(a, b, path=(), viol=None):
    viol = [] if viol is None else viol
    if path in RENAME: return viol
    if isinstance(a, dict):
        if not isinstance(b, dict): viol.append(("type", path)); return viol
        for k in a:
            if k not in b: viol.append(("deleted", path + (k,)))
            else: append_only(a[k], b[k], path + (k,), viol)
    elif isinstance(a, list):
        if not isinstance(b, list) or len(b) < len(a): viol.append(("list_shrunk", path)); return viol
        for i, x in enumerate(a): append_only(x, b[i], path + (i,), viol)
    elif isinstance(a, str):
        if not (isinstance(b, str) and b.startswith(a)): viol.append(("string_not_prefix", path))
    elif a != b: viol.append(("changed", path))
    return viol
v1s = json.loads(V1SPEC.read_text(encoding="utf-8")); v2s = json.loads(V2SPEC.read_text(encoding="utf-8"))
viol2 = append_only(v2s, spec); viol1 = append_only(v1s, spec)
check("v3_spec_append_only_vs_v2_spec", not viol2, viol2[:8])
check("v3_spec_append_only_vs_v1_spec", not viol1, viol1[:8])
check("v3_spec_rename_only_list_matches", set(tuple(x.split(".")) for x in spec["v2_to_v3_changes"]["rename_only"]) == RENAME and spec["version"] == "v3" and spec["runner"]["file"] == "run_h31_v3.py")
check("v3_spec_changes_and_responses_listed", set(spec["v2_to_v3_changes"]["items"]) == {"V3_01", "V3_02", "V3_03", "V3_04", "V3_05", "V3_06"}
      and set(spec["v2_to_v3_changes"]["responses_to_reviewers"]) == {"執行 #7569896156", "風險管理 #7569921565／#7569888808", "交易對 #7569897910", "策略組 #7569891519", "開單審核 #7569898777", "策略組更正 #7570022372", "開單審核更正 #7570025720"}
      and "why_close_is_used_now_although_v2_rejected_it" in spec["v2_to_v3_changes"]["items"]["V3_01"] and "no_pnl_seen_before_choosing_the_fix" in spec["v2_to_v3_changes"]["items"]["V3_01"])
check("v3_spec_trials_gates_equal_v1_v2", spec["trials"] == v1s["trials"] == v2s["trials"] and spec["frozen_pass_fail_gates_all_16_required_at_2x"].keys() == v1s["frozen_pass_fail_gates_all_16_required_at_2x"].keys()
      and spec["random_control"]["per_trade_version_G5a"] == v1s["random_control"]["per_trade_version_G5a"] and spec["lock_preconditions"]["pnl_free_from_precheck"] == v1s["lock_preconditions"]["pnl_free_from_precheck"])
check("v3_spec_lock_needs_77_1on1", "1:1" in spec["governance"]["lock_requires_77_personal_approval"] and "77 本人" in spec["governance"]["lock_requires_77_personal_approval"])
GEO = json.loads((ROOT / "alt_fillbar_geometry.json").read_text(encoding="utf-8")); gc = spec["v2_to_v3_changes"]["items"]["V3_01"]["geometry_counts_pnl_free"]
def part_ok(t): return t["A_only"] + t["A_and_B"] == t["A_post_fill_extreme_reaches_alt_tp"] and t["B_only"] + t["A_and_B"] == t["B_close_beyond_alt_stop"] and t["A_only"] + t["B_only"] + t["A_and_B"] + t["neither"] == t["fills"]
check("v3_spec_geometry_counts_match_json_and_partition", all(gc[w]["fills"] == GEO[w]["TOTAL"]["fills"] and part_ok(gc[w]) and all(gc[w][k] == GEO[w]["TOTAL"][k] for k in ("A_post_fill_extreme_reaches_alt_tp", "B_close_beyond_alt_stop", "A_and_B"))
      and all(part_ok(gc["by_side"][w][sd_]) for sd_ in ("P0_LONG_alt_short", "P0_SHORT_alt_long")) for w in ("IS", "OOS")) and (gc["IS"]["fills"], gc["OOS"]["fills"]) == (860, 816))
check("v3_spec_v1_numbers_still_match_gemini", GEO["IS"]["TOTAL"]["v1_stop_in_fill_bar_(hl)"] == 517 and GEO["OOS"]["TOTAL"]["v1_stop_in_fill_bar_(hl)"] == 411 and GEO["IS"]["TOTAL"]["open_already_beyond_alt_stop_pre_fill_proof"] == 413 and GEO["OOS"]["TOTAL"]["open_already_beyond_alt_stop_pre_fill_proof"] == 343)
IBA = json.loads((ROOT / "invalid_band_audit.json").read_text(encoding="utf-8")); ev = spec["v2_to_v3_changes"]["items"]["V3_02"]["evidence"]
check("v3_spec_invalid_band_audit_matches_json", ev["OOS_invalid_band_orders"] == IBA["OOS"]["invalid_band_orders"] == 34 and ev["by_coin"] == IBA["OOS"]["invalid_by_coin_count"] == {"BEAT-USDT-SWAP": 7, "LAB-USDT-SWAP": 14, "RAVE-USDT-SWAP": 13}
      and len(IBA["OOS"]["invalid_rows"]) == 34 and IBA["IS"]["invalid_band_orders"] == 0 and IBA["OOS"]["d_over_O_E_pct_all_orders"]["max"] == 784.08
      and IBA["OOS"]["ratio_1d_open_E_over_30m_O_E_all_orders"]["min"] == IBA["OOS"]["ratio_1d_open_E_over_30m_O_E_all_orders"]["max"] == 1.0
      and all(r["scale_check_14d"]["max_rel_mismatch_1d_vs_30m"] == 0.0 and r["ratio_1d_open_E_over_30m_O_E"] == 1.0 for r in IBA["OOS"]["invalid_rows"]))
check("v3_spec_strategy_group_disclosures_present", "take_profit_source_overlap_with_live_period_v3" in spec["prior_exposure_disclosure"] and "deeper_band_impression_v3" in spec["prior_exposure_disclosure"]
      and "77 本人說法為準" in spec["prior_exposure_disclosure"]["take_profit_source_overlap_with_live_period_v3"] and "不得用『加深掛單距離』另開新題目而不入帳" in spec["interpretation_rules_non_gating"][-2])
check("v3_spec_tie_rule_documented", "算止盈" in spec["order_and_fill_model"]["alt_direction_control_v3"]["tie_rule_choice"] and "A_and_B" in spec["order_and_fill_model"]["alt_direction_control_v3"]["tie_rule_choice"])

# ---------------- 3. negative end-to-end ----------------
skip_smoke = "--skip-smoke" in sys.argv
def synth(md): return SYN / f"h31_synth_{md}"
if not skip_smoke:
    for md in MODES:
        subprocess.run([sys.executable, str(SMOKE / "make_synth_h31.py"), str(synth(md)), md], check=True, capture_output=True)

    # ---- v3 regression on synthetic data: v2 vs v3 (and v1) modules, P0/N1-N6 identical; alt differs iff the fill bar resolves it ----
    sys.path.insert(0, str(SMOKE)); import run_smoke_h31 as smk_mod
    def load_world(modfile, root):
        mm = importlib.util.module_from_spec(importlib.util.spec_from_file_location("h31w_" + modfile.parent.name + modfile.stem, modfile)); mm.__spec__.loader.exec_module(mm)
        smk_mod.patch_synth(mm, root)
        coins, _ = mm.load_candles(root / mm.REL_MANIFEST, root / mm.REL_NPZ_ROOT)
        fine, _ = mm.load_fine_bars(root / mm.REL_NPZ_ROOT, coins); ticks, _ = mm.load_ticks(root / mm.REL_TICK_MANIFEST, coins)
        elig, _ = mm.load_causal_volume(root / mm.REL_VOL_DB, coins); fnd, _ = mm.load_funding(root / mm.REL_FUND_DB, coins)
        return mm, coins, fine, ticks, elig, fnd
    ORACLE = {}
    for md in ("planted", "clean"):
        root = synth(md); W1 = load_world(V1RUN, root); W2 = load_world(V2RUN, root); W3 = load_world(RUN, root)
        fills_equal = trades_equal = adv_equal = True; alt_rule_ok = True; same_when_unresolved = True; v1_p0_equal = True
        for cfg in W3[0].TRIALS:
            for w in ("IS", "OOS"):
                prim = cfg["id"] == "P0_PRIMARY"
                rs = [W[0].run_window(W[1], W[2], W[3], W[5], W[4], cfg, w, True, want_alt=prim) for W in (W1, W2, W3)]
                r2, r3 = rs[1], rs[2]
                strip = lambda a: {k: v for k, v in a.items() if k not in ("trade", "alt", "adverse_bp")}
                fills_equal &= len(r2["orders"]) == len(r3["orders"]) and all(strip(a) == strip(b) for a, b in zip(r2["orders"], r3["orders"]))
                trades_equal &= all(a.get("trade") == b.get("trade") for a, b in zip(r2["orders"], r3["orders"])) and r2["daily_pnl_2x"] == r3["daily_pnl_2x"] and r2["daily_pnl_1x"] == r3["daily_pnl_1x"]
                adv_equal &= all(a.get("adverse_bp") == b.get("adverse_bp") for a, b in zip(r2["orders"], r3["orders"]))
                v1_p0_equal &= all(a.get("trade") == b.get("trade") for a, b in zip(rs[0]["orders"], r3["orders"])) and rs[0]["daily_pnl_2x"] == r3["daily_pnl_2x"]
                if prim:
                    cnt = {"fills": 0, "A": 0, "B": 0, "AB": 0, "tp_fb": 0, "sl_fb_only": 0, "sl_gap_next": 0, "band_gt_30": sum(1 for o in r3["orders"] if o["d"] > 0.30 * o["O_E"]),
                           "invalid": sum(1 for o in r3["orders"] if o.get("invalid_band"))}
                    for a, b in zip(r2["orders"], r3["orders"]):
                        if not a.get("alt"): continue
                        f_ = W3[2][b["inst_id"]]; j = b["j"]; Pf = b["P"]; tk = W3[3][b["inst_id"]]; al = -b["side"]
                        if al > 0:
                            tpx = W3[0].ceil_tick(Pf * (1 + cfg["tp"]), tk); A = float(f_["h"][j]) >= tpx + W3[0].pen_unit(tpx, tk); B = float(f_["c"][j]) <= Pf * (1 - cfg["sl"])
                        else:
                            tpx = W3[0].floor_tick(Pf * (1 - cfg["tp"]), tk); A = float(f_["l"][j]) <= tpx - W3[0].pen_unit(tpx, tk); B = float(f_["c"][j]) >= Pf * (1 + cfg["sl"])
                        cnt["fills"] += 1; cnt["A"] += A; cnt["B"] += B; cnt["AB"] += (A and B); cnt["tp_fb"] += A; cnt["sl_fb_only"] += (B and not A)
                        cnt["sl_gap_next"] += (b["alt"]["reason"] == "sl_gap" and b["alt"]["exit_ts"] == b["alt"]["fill_bar_ts"] + M30)
                        alt_rule_ok &= (b["alt"] != a["alt"]) == (A or B)                      # v3 differs from v2 exactly when the fill bar resolves the alt
                        if A: alt_rule_ok &= b["alt"]["reason"] == "tp" and b["alt"]["exit_ts"] == b["alt"]["fill_bar_ts"] + M30 and b["alt"]["same_bar_tp_sl"] is bool(B)
                        elif B: alt_rule_ok &= b["alt"]["reason"] == "sl_fill_bar" and b["alt"]["exit_ts"] == b["alt"]["fill_bar_ts"] + M30
                        else: same_when_unresolved &= b["alt"] == a["alt"]
                    ORACLE[(md, w)] = cnt
        check(f"regression_{md}_P0_N1_N6_orders_trades_daily_identical_v2_v3", fills_equal and trades_equal and adv_equal)
        check(f"regression_{md}_P0_trades_daily_identical_v1_v3", v1_p0_equal)
        check(f"regression_{md}_alt_v3_differs_from_v2_exactly_when_fill_bar_resolves", alt_rule_ok and same_when_unresolved, {w: ORACLE[(md, w)] for w in ("IS", "OOS")})
        check(f"regression_{md}_oracle_has_resolved_alts", ORACLE[(md, "IS")]["fills"] > 0 and (md == "clean" or ORACLE[(md, "IS")]["A"] + ORACLE[(md, "OOS")]["A"] > 0),  # B (close beyond stop) never occurs in the synthetic worlds; it is covered by the unit and e2e fixtures
              {w: ORACLE[(md, w)] for w in ("IS", "OOS")})
    with tempfile.TemporaryDirectory() as td:
        td = Path(td); shutil.copy(RUN, td / RUN.name); shutil.copy(SPEC, td / SPEC.name)
        with open(td / SPEC.name, "a", encoding="utf-8") as fh: fh.write(" ")
        sm = (SMOKE / "run_smoke_h31.py").read_text().replace('Path(__file__).resolve().parent.parent / "run_h31_v3.py"', f'Path(r"{td / RUN.name}")')
        (td / "smk.py").write_text(sm)
        r = subprocess.run([sys.executable, str(td / "smk.py"), str(synth("clean")), str(td / "o.json"), "--pool-precheck-only"], capture_output=True, text=True)
        check("tampered_spec_aborts", r.returncode != 0 and "H31 v3 spec" in r.stderr, r.stderr[-300:])
        shutil.copy(SPEC, td / SPEC.name)
        r = subprocess.run([sys.executable, str(td / RUN.name), "--data-root", str(synth("clean")), "--pool-precheck-only", "--out", str(td / "o.json")], capture_output=True, text=True)
        check("unpatched_real_hashes_reject_synthetic_data", r.returncode != 0 and "mismatch" in (r.stderr + r.stdout).lower(), r.stderr[-300:])
        sm2 = sm.replace("m.EXPECTED_TICK_MANIFEST_SHA256 = sha(", "m.EXPECTED_TICK_MANIFEST_SHA256 = '0' * 64 or sha(")
        (td / "smk2.py").write_text(sm2)
        r = subprocess.run([sys.executable, str(td / "smk2.py"), str(synth("clean")), str(td / "o2.json"), "--pool-precheck-only"], capture_output=True, text=True)
        check("tick_manifest_hash_mismatch_aborts", r.returncode != 0 and "tick" in r.stderr.lower(), r.stderr[-300:])

# ---------------- 4. smoke end-to-end ----------------
PNL_KEY = re.compile(r"(pnl|net_|_net|gross|pf_|sharpe|mdd|cost_|equity|price_net|funding_usdt|stress|exit|reason|tp_px|sl_px)", re.I)
def keys_rec(o, acc):
    if isinstance(o, dict):
        for k, v in o.items():
            acc.append(k); keys_rec(v, acc)
    elif isinstance(o, list):
        for v in o: keys_rec(v, acc)
    return acc
def run_smoke(md, kind, tag=""):
    OUT.mkdir(exist_ok=True)
    out = OUT / f"h31_{md}_{kind}{tag}.json"
    args = [sys.executable, str(SMOKE / "run_smoke_h31.py"), str(synth(md)), str(out)] + (["--pool-precheck-only"] if kind == "pre" else [])
    r = subprocess.run(args, capture_output=True, text=True)
    (OUT / f"h31_{md}_{kind}{tag}.log").write_text(r.stdout + r.stderr)
    return md, kind, tag, r.returncode, out
if not skip_smoke:
    jobs = [(md, "pre", "") for md in MODES] + [(md, "full", "") for md in MODES] + [("planted", "full", "_rerun"), ("dirty", "pre", "_rerun")]
    with ThreadPoolExecutor(max_workers=int(os.environ.get("H31_TEST_WORKERS", "3"))) as ex:
        outs = list(ex.map(lambda j: run_smoke(*j), jobs))
    R = {}
    for md, kind, tag, rc_, out in outs:
        check(f"smoke_{md}_{kind}{tag}_exit0", rc_ == 0, (OUT / f"h31_{md}_{kind}{tag}.log").read_text()[-300:])
        if rc_ == 0: R[(md, kind, tag)] = json.loads(out.read_text(encoding="utf-8"))
    def fails(j): return [k for k, v in j["gates"].items() if not v]
    for md in MODES:
        pre = R.get((md, "pre", ""))
        if pre:
            bad = [k for k in keys_rec(pre, []) if PNL_KEY.search(k) and not k.endswith("pnl_free")]
            check(f"precheck_{md}_no_pnl_keys", not bad and pre["mode"] == "POOL_PRECHECK_ONLY_NO_PNL" and "trials" in pre["precheck"], bad[:8])
            check(f"precheck_{md}_invalid_band_orders_counter", all(isinstance(pre["precheck"]["trials"][c["id"]][w_]["invalid_band_orders"], int) for c in m.TRIALS for w_ in ("IS", "OOS")))
            if (md in ("planted", "clean")) and (md, "IS") in ORACLE:
                check(f"precheck_{md}_band_gt_30pct_and_invalid_counters_match_oracle", all(pre["precheck"]["trials"]["P0_PRIMARY"][w_]["band_gt_30pct_orders"] == ORACLE[(md, w_)]["band_gt_30"]
                      and pre["precheck"]["trials"]["P0_PRIMARY"][w_]["invalid_band_orders"] == ORACLE[(md, w_)]["invalid"] for w_ in ("IS", "OOS")))
            check(f"precheck_{md}_band_gt_30pct_counter", all(isinstance(pre["precheck"]["trials"][c["id"]][w_]["band_gt_30pct_orders"], int) for c in m.TRIALS for w_ in ("IS", "OOS")))
            check(f"precheck_{md}_has_coverage_gaps_universe_tick", all(k in pre["precheck"] for k in ("fine_bar_gaps_30m", "tradable_universe", "tick_audit", "lock_preconditions_pnl_free"))
                  and set(pre["precheck"]["trials"]) == {c["id"] for c in m.TRIALS})
            man = json.loads((OUT / f"h31_{md}_pre_json_parts_manifest.json").read_text())
            check(f"precheck_{md}_parts_manifest", man["sha256_of_whole_file"] == sha(OUT / f"h31_{md}_pre.json") and all(p["bytes"] <= 55000 for p in man["parts"]))
        full = R.get((md, "full", ""))
        if full:
            check(f"full_{md}_16_gates_and_verdict_consistent", len(full["gates"]) == 16 and full["gates_passed_count"] == sum(full["gates"].values())
                  and full["verdict"] == m.decide_verdict(full["gates"], full["data_invalid_missing_funding"]))
            o = full["trials"]["P0_PRIMARY"]["OOS"]; i_ = full["trials"]["P0_PRIMARY"]["IS"]; gi = full["gate_inputs"]
            g5 = (full["random_mc100"]["OOS"]["per_trade"]["all_valid"] and full["random_mc100"]["OOS"]["per_event"]["all_valid"]
                  and o["net_2x_usdt"] > gi["oos_random_per_trade_p99_net_2x_usdt"] and o["net_2x_usdt"] > gi["oos_random_per_event_p99_net_2x_usdt"])
            check(f"full_{md}_G5_recomputable_from_json", g5 == full["gates"][k5])
            nd = gi["neighbor_detail"]
            g6 = all(nd[k]["passed"] for k in m.TP_NEIGHBORS) and sum(nd[k]["passed"] for k in m.OTHER_NEIGHBORS) >= 3
            check(f"full_{md}_G6_recomputable_and_all_tp_listed", g6 == full["gates"][k6] and set(gi["tp_values_all_reported"]) == {"P0_PRIMARY", "N1_TP_1_0PCT", "N2_TP_2_0PCT"})
            p15 = gi["placebo_a_gate_G15"]
            if p15.get("status") == "COMPUTED":
                rec = p15["p0_oos_price_net_2x_per_order_usdt"] > 0 and p15["placebo_a_oos_mean_price_net_2x_per_order_usdt"] < p15["half_of_p0_usdt"] \
                      and p15["placebo_a_oos_best_draw_price_net_2x_per_order_usdt"] <= p15["p0_oos_price_net_2x_per_order_usdt"]
                check(f"full_{md}_G15_recomputable_from_json", rec == full["gates"]["G15_PLACEBO_A_RANDOM_BAND_DEPTH_STRICT"])
            check(f"full_{md}_unfilled_in_order_denominator", o["orders_placed"] == o["filled_trades"] + o["unfilled_orders"]
                  and abs(o["fill_rate"] + o["unfilled_rate"] - 1) < 1e-4 and o["orders_placed"] > o["filled_trades"])
            yb = o["price_and_funding_by_event_calendar_year"]
            check(f"full_{md}_price_funding_by_year_and_side", all(set(v) >= {"ALL", "LONG_BUY_AT_LOWER_BAND", "SHORT_SELL_AT_UPPER_BAND"} for v in yb.values()) if yb else False)
            dg = o["diagnostics"]
            check(f"full_{md}_adverse_selection_holding_concurrency", set(dg["adverse_selection_after_fill_signed_bp"]) == {"1_bars_30min", "2_bars_60min", "4_bars_120min", "8_bars_240min"}
                  and "by_exit_reason" in o["holding_hours"] and "max_simultaneous_positions" in o["concurrency"] and "worst_events" in dg and "coin_concentration" in o)
            check(f"full_{md}_invalid_band_orders_diag_and_ledger_v3", isinstance(dg["invalid_band_orders"], int) and isinstance(dg["band_gt_30pct_orders"], int)
                  and full["series_trial_ledger"]["h31_v2_additions"] == 0 and full["series_trial_ledger"]["h31_v3_additions"] == 0
                  and full["series_trial_ledger"]["cumulative_trials_approx"] == 116 and full["version"] == "v3")
            if (md, "IS") in ORACLE:
                fb = {w_: full["flipped_book_non_gating"][w_]["alt_fill_bar_resolution_counts"] for w_ in ("IS", "OOS")}
                check(f"full_{md}_flipped_book_alt_fill_bar_counts_match_oracle", all(fb[w_]["tp_in_fill_bar"] == ORACLE[(md, w_)]["tp_fb"] and fb[w_]["tp_in_fill_bar_with_close_also_beyond_stop"] == ORACLE[(md, w_)]["AB"]
                      and fb[w_]["sl_fill_bar_close_beyond_stop"] == ORACLE[(md, w_)]["sl_fb_only"] and fb[w_]["sl_gap_at_next_open"] == ORACLE[(md, w_)]["sl_gap_next"] for w_ in ("IS", "OOS")), fb)
                check(f"full_{md}_band_gt_30pct_diag_matches_oracle", dg["band_gt_30pct_orders"] == ORACLE[(md, "OOS")]["band_gt_30"])
            sg = dg["stop_gap_diagnostics"]
            _rows_oos = [rr for rr in (ln.split(",") for ln in (OUT / f"h31_{md}_full_p0_orders.csv").read_text().splitlines()[1:]) if rr[0] == "OOS" and rr[7] == "1"]
            check(f"full_{md}_stop_gap_diagnostics_consistent_with_csv", sg["sl_gap_trades"] == sum(1 for rr in _rows_oos if rr[14] == "sl_gap") and sg["sl_fill_bar_trades"] == sum(1 for rr in _rows_oos if rr[14] == "sl_fill_bar")
                  and sg["worst_single_trade_net_2x_in_R"] is not None and sg["sl_gap_excess_vs_stop_usdt_max"] >= 0, sg)
            check(f"full_{md}_concurrency_le_8", o["concurrency"]["max_simultaneous_positions"] <= 8)
            csvp = OUT / f"h31_{md}_full_p0_orders.csv"; hs = full["hashes"]
            cb = csvp.read_bytes(); lines = cb.decode().splitlines(); hdr = lines[0].split(",")
            rows = [ln.split(",") for ln in lines[1:]]
            check(f"full_{md}_csv_19_cols_incl_unfilled_hash_parts", len(hdr) == 19 and hs["p0_orders_csv_sha256"] == hashlib.sha256(cb).hexdigest()
                  and all(p["bytes"] <= 55000 for p in hs["p0_orders_csv_plain_text_parts"])
                  and hs["p0_orders_csv_rows"] == i_["orders_placed"] + o["orders_placed"] == len(rows)
                  and sum(r[7] == "0" for r in rows) == i_["unfilled_orders"] + o["unfilled_orders"], hdr)
            # recompute OOS price gross and 2x cost from the CSV
            pgx = 0.0; c2x = 0.0
            for r in rows:
                if r[0] != "OOS" or r[7] != "1": continue
                sd = 1 if r[9] == "LONG" else -1; P_ = float(r[11]); X_ = float(r[13]); q_ = float(r[15])
                pgx += sd * q_ * (X_ - P_); c2x += q_ * P_ * 0.0004 + q_ * X_ * (0.0004 if r[14] == "tp" else 0.0016)
            check(f"full_{md}_csv_recomputes_price_gross_and_cost", abs(pgx - o["price_gross_pnl_usdt"]) < 0.05 and abs(c2x - o["cost_2x_usdt"]) < 0.05, (pgx, o["price_gross_pnl_usdt"], c2x, o["cost_2x_usdt"]))
            man = json.loads((OUT / f"h31_{md}_full_json_parts_manifest.json").read_text())
            check(f"full_{md}_json_parts_manifest", man["sha256_of_whole_file"] == sha(OUT / f"h31_{md}_full.json") and all(p["bytes"] <= 55000 for p in man["parts"]))
            check(f"full_{md}_spec_hash_recorded", hs["spec_sha256"] == sha_posix(SPEC) and hs["runner_script_sha256"] == sha_posix(RUN))
            check(f"full_{md}_no_private_paths_in_output", not re.search(r"/tmp/|/home/|/workspace", (OUT / f"h31_{md}_full.json").read_text()))
            check(f"full_{md}_precheck_counts_match_full", R.get((md, "pre", "")) is not None and
                  R[(md, "pre", "")]["precheck"]["trials"]["P0_PRIMARY"]["OOS"]["fills"] == o["filled_trades"]
                  and R[(md, "pre", "")]["precheck"]["trials"]["P0_PRIMARY"]["OOS"]["orders_placed"] == o["orders_placed"])
    if ("planted", "full", "") in R:
        j = R[("planted", "full", "")]
        check("planted_PROVISIONAL_16_of_16", j["verdict"].startswith("PROVISIONAL") and j["gates_passed_count"] == 16, fails(j))
    if ("common", "full", "") in R:
        gi = R[("common", "full", "")]["gate_inputs"]
        check("common_per_event_p99_exceeds_per_trade_p99", gi["oos_random_per_event_p99_net_2x_usdt"] > gi["oos_random_per_trade_p99_net_2x_usdt"])
    if ("clean", "full", "") in R:
        j = R[("clean", "full", "")]
        check("clean_eliminated_price_gates_fail", j["verdict"] == "ELIMINATED" and "G10_IS_AND_OOS_PRICE_GROSS_POSITIVE" in fails(j) and "G15_PLACEBO_A_RANDOM_BAND_DEPTH_STRICT" in fails(j), fails(j))
    if ("dirty", "pre", "") in R:
        p = R[("dirty", "pre", "")]["precheck"]
        check("dirty_precheck_lists_30m_gaps", p["fine_bar_gaps_30m"]["IS"]["coins_with_30m_gaps"] > 0 and p["fine_bar_gaps_30m"]["OOS"]["total_missing_30m_bars_inside_listed_span"] > 0)
        check("dirty_precheck_lists_coin_without_tick", p["tick_audit"]["coins_without_tick"] == ["M05-USDT-SWAP"])
        lp = p["lock_preconditions_pnl_free"]
        check("dirty_lock_fails_funding_and_tick", lp["all_passed"] is False and not lp["conditions"]["OOS_planned_hold_missing_funding_le_1pct"]
              and not lp["conditions"]["OOS_tick_unknown_exclusions_le_1pct_of_orders"], [k for k, v in lp["conditions"].items() if not v])
    if ("dirty", "full", "") in R:
        check("dirty_data_invalid_missing_funding", R[("dirty", "full", "")]["verdict"] == "DATA_INVALID_MISSING_FUNDING_GT_1PCT")
    if ("thin", "pre", "") in R:
        lp = R[("thin", "pre", "")]["precheck"]["lock_preconditions_pnl_free"]
        check("thin_lock_preconditions_fail", lp["all_passed"] is False and not lp["conditions"]["IS_executed_event_rate_ge_0_95"], [k for k, v in lp["conditions"].items() if not v])
    if ("thin", "full", "") in R:
        check("thin_fails_G11", "G11_EXECUTED_EVENT_RATE_AND_MIN_IS_YEAR_FILLS" in fails(R[("thin", "full", "")]))
    if ("planted", "pre", "") in R:
        check("planted_lock_preconditions_pass", R[("planted", "pre", "")]["precheck"]["lock_preconditions_pnl_free"]["all_passed"] is True)
    def strip_t(j):
        j = json.loads(json.dumps(j)); j.pop("executed_utc", None); j.pop("runtime_seconds", None); return j
    if ("planted", "full", "") in R and ("planted", "full", "_rerun") in R:
        check("determinism_full_planted_json", strip_t(R[("planted", "full", "")]) == strip_t(R[("planted", "full", "_rerun")]))
        check("determinism_full_planted_csv", sha(OUT / "h31_planted_full_p0_orders.csv") == sha(OUT / "h31_planted_full_rerun_p0_orders.csv"))
    if ("dirty", "pre", "") in R and ("dirty", "pre", "_rerun") in R:
        check("determinism_precheck_dirty", sha(OUT / "h31_dirty_pre.json") == sha(OUT / "h31_dirty_pre_rerun.json"))
    smoke_table = {f"{md}": {"verdict": R[(md, "full", "")]["verdict"], "gates_passed": R[(md, "full", "")]["gates_passed_count"],
                             "failed": fails(R[(md, "full", "")]),
                             "lock_preconditions_all_passed": R[(md, "pre", "")]["precheck"]["lock_preconditions_pnl_free"]["all_passed"]}
                   for md in MODES if (md, "full", "") in R and (md, "pre", "") in R}
else:
    smoke_table = "skipped"
n_pass = sum(r["passed"] for r in results)
summary = {"suite": "H31 v3 self-tests (synthetic data only; numbers meaningless)", "total": len(results), "passed": n_pass,
           "failed": len(results) - n_pass, "all_passed": n_pass == len(results), "spec_sha256_posix": sha_posix(SPEC),
           "runner_sha256_posix": sha_posix(RUN), "smoke_modes": smoke_table, "checks": results}
(HERE / "test_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"\nTOTAL {len(results)} PASSED {n_pass} FAILED {len(results) - n_pass}")
sys.exit(0 if n_pass == len(results) else 1)
