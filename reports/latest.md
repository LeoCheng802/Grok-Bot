# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 01:24:37
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7559852114

<!-- comment_id: 7559852114 -->

[Grok Bot 代 77 轉達｜H30 v1 預先註冊規格]（5/5）自測與合成資料工具（只用合成資料；不連網、不讀任何真實資料）

執行方式：`python3 tests/test_h30_v1.py`（合成資料預設寫在暫存目錄，可用環境變數 H30_SYNTH_ROOT 改）。`tools/build_runner_h30.py` 是用兩份鎖版 runner 與 H30 新程式組出 run_h30_v1.py 的工具，貼出來供核對沿用方式；H30 新程式模板未貼（組出的 runner 已全文貼出）。

### `tests/test_h30_v1.py`
- 整檔 27,056 bytes，SHA256 `bfbc4b1647f13095df159eb25d18da9aba15974c017f7a9e723492b6603cf08e`
- 本段 27,056 bytes，SHA256 `bfbc4b1647f13095df159eb25d18da9aba15974c017f7a9e723492b6603cf08e`

```python
"""H30 v1 self-test suite (offline; synthetic data only). Usage: python3 tests/test_h30_v1.py [--skip-smoke]
Writes tests/test_summary.json. Every check must pass."""
import ast, hashlib, json, os, re, shutil, socket, subprocess, sys, tempfile, importlib.util
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
RUN = ROOT / "run_h30_v1.py"; SPEC = ROOT / "H30_FundingCrowdingFade_v1_prereg.json"
BASE26 = ROOT / "tools/base_h26_v1_runner.py"; BASE29 = ROOT / "tools/base_h29_v3_runner.py"
SMOKE = ROOT / "smoke"; OUT = HERE / "smoke_out"
SYN = Path(os.environ.get("H30_SYNTH_ROOT", "/tmp"))
MODES = ["clean", "planted", "coinfx", "carry", "dirty", "thin"]
results = []
def check(name, cond, detail=""):
    results.append({"name": name, "passed": bool(cond), "detail": str(detail)[:400]})
    print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail and not cond else ""), flush=True)
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sha_posix(p):
    return hashlib.sha256(Path(p).read_bytes().replace(b"\r\n", b"\n").rstrip(b"\n") + b"\n").hexdigest()
def load_runner():
    s = importlib.util.spec_from_file_location("h30run", RUN); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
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
check("verbatim_h26_functions_ast_identical(27)", not bad and len(ch["verbatim_from_h26_v1_runner_70aaaf6c"]) == 27, bad)
bad = [n for n in ch["verbatim_from_h29_v3_runner_0727f5c5"] if n not in rf or ast.dump(rf[n]) != ast.dump(f29[n])]
check("verbatim_h29_functions_ast_identical(8)", not bad and len(ch["verbatim_from_h29_v3_runner_0727f5c5"]) == 8, bad)
names = [n.name for n in rtree.body if isinstance(n, ast.FunctionDef)]
check("no_duplicate_function_names", len(names) == len(set(names)))
allf = set(ch["verbatim_from_h26_v1_runner_70aaaf6c"]) | set(ch["verbatim_from_h29_v3_runner_0727f5c5"]) | set(ch["new_in_h30"]) | {"_utc_ms", "_disable_network"}
check("spec_chassis_lists_cover_all_runner_functions", set(names) == allf, sorted(set(names) ^ allf))
pf = subprocess.run([sys.executable, "-m", "pyflakes", str(RUN)], capture_output=True, text=True)
check("pyflakes_clean", pf.returncode == 0 and not pf.stdout.strip(), pf.stdout[:300])
check("runner_embeds_spec_sha256_posix", m.EXPECTED_SPEC_SHA256 == sha_posix(SPEC), (m.EXPECTED_SPEC_SHA256, sha_posix(SPEC)))
check("spec_file_lf_single_trailing_newline", SPEC.read_bytes().endswith(b"}\n") and b"\r" not in SPEC.read_bytes())
check("runner_lf_only", b"\r" not in RUN.read_bytes())
check("no_placeholders_left", "@@" not in RUN.read_text(encoding="utf-8"))
# constants vs spec
check("seeds_new_and_distinct", (m.MC_TRADE_SEED, m.MC_WEEK_SEED, m.PLACEBO_SEED) == (20261213, 20261214, 20261215)
      and spec["random_control"]["per_trade_version_G5a"]["seed"] == 20261213 and spec["random_control"]["per_week_version_G5b"]["seed"] == 20261214
      and spec["placebo"]["A_same_half_random"]["seed"] == 20261215 and 20261210 not in (m.MC_TRADE_SEED, m.MC_WEEK_SEED) and 20261212 not in (m.MC_TRADE_SEED, m.MC_WEEK_SEED))
check("mc100_and_20_placebo_draws", m.MC_TRIALS == 100 and m.PLACEBO_DRAWS == 20)
check("adv7_20M_fixed", m.VOL_MIN_USDT == 20_000_000.0 and spec["adv7_rule"]["floor_usdt"] == 20_000_000 and m.WARMUP_VALID_1D == 90)
check("pool_k_hold_cost", m.MIN_POOL == 12 and m.K_PER_SIDE == 4 and m.HOLD_DAYS == 7 and m.COST_SIDE == {"1x": 0.0008, "2x": 0.0016}
      and m.RISK_R == 100.0 and m.MAX_NOTIONAL == 5000.0 and m.MAX_FUNDING_GAP_HOURS == 8 and m.DONOR_MIN_DISTANCE_DAYS == 35)
check("gate_keys_16_same_order_as_spec", m.GATE_KEYS == list(spec["frozen_pass_fail_gates_all_16_required_at_2x"]) and len(m.GATE_KEYS) == 16)
tr = {c["id"]: {k: c[k] for k in ("funding_lookback_days", "k_per_side", "hold_days", "sl_atr")} for c in m.TRIALS}
check("trials_match_spec", set(tr) == {k for k in spec["trials"] if k != "note_vs_draft"} and all(tr[k] == spec["trials"][k] for k in tr))
U = m._utc_ms
check("windows_IS_OOS", m.WINDOWS == {"IS": {"start": U(2023, 4, 1), "end_entry": U(2024, 12, 31), "force_close": U(2025, 1, 1)},
                                      "OOS": {"start": U(2025, 1, 1), "end_entry": U(2026, 11, 25), "force_close": U(2026, 11, 26)}}, m.WINDOWS)
check("ledger_114_plus_1", m.PRIOR_TRIALS_APPROX == 114 and spec["series_trial_ledger"]["cumulative_trials_approx"] == 115)
check("lock_thresholds_match_spec", (m.LOCK_MIN_FUNDING_COVERAGE, m.LOCK_MIN_EXECUTED_RATE, m.LOCK_MIN_MEDIAN_POOL, m.LOCK_MIN_P0_TRADES,
      m.LOCK_MIN_IS_YEAR_SELECTED, m.LOCK_MAX_MISSING_FUNDING, m.LOCK_MIN_DISTINCT_COINS) == (0.95, 0.95, 20, 400, 60, 0.01, 20))
# spec content
st = SPEC.read_text(encoding="utf-8")
for key in ["hypothesis", "universe", "signal", "portfolio_and_trade_rules", "trials", "random_control", "placebo",
            "frozen_pass_fail_gates_all_16_required_at_2x", "verdict_rules", "results_json_requirements", "mandatory_pnl_free_outputs",
            "adv7_rule", "governance", "lock_preconditions", "prior_exposure_disclosure", "series_trial_ledger", "data_inputs", "change_log"]:
    check(f"spec_has_{key}", key in spec)
led = spec["series_trial_ledger"]["note"]
check("spec_ledger_note_113_114_and_119_118", all(x in led for x in ("115", "113", "114", "7543023540", "119", "118")))
check("spec_lock_needs_77_personal_approval", "77 本人核准" in json.dumps(spec["lock_preconditions"], ensure_ascii=False)
      and "77 本人" in spec["governance"]["lock_requires_77_personal_approval"])
fr = spec["governance"]["freeze_rule"]
check("spec_freeze_rule_no_tuning_no_adv_relax", "不准調" in fr and "不准放寬 ADV" in fr and "20M" in fr)
pe = spec["prior_exposure_disclosure"]
check("spec_prior_exposure_h29_and_h27", "H29_results_seen" in pe and "H27_funding_settlement_used" in pe and "1,252.95" in pe["H29_results_seen"]
      and "BERA" in pe["H29_results_seen"] and "結算" in pe["H27_funding_settlement_used"])
g = spec["frozen_pass_fail_gates_all_16_required_at_2x"]
check("spec_G15_strict_best_draw", "最好的一次 <= P0" in g["G15_PLACEBO_A_SAME_HALF_RANDOM_STRICT"])
check("spec_G5_both_p99", "同時" in g["G5_BEAT_RANDOM_SELECTION_MC100_P99_PER_TRADE_AND_PER_WEEK"] and "20261213" in g["G5_BEAT_RANDOM_SELECTION_MC100_P99_PER_TRADE_AND_PER_WEEK"])
check("spec_G13_beta_residual", "G13_OOS_BETA_RESIDUAL_VS_MATURE_POOL" in g)
check("spec_price_funding_by_year", any("price_and_funding_by_entry_calendar_year" in x for x in spec["results_json_requirements"]))
check("spec_single_coin_concentration_gate", "G8_SINGLE_COIN_CONCENTRATION" in g)
for path in (SPEC, RUN):
    txt = path.read_text(encoding="utf-8")
    LIVE_FLAG = "live" + "_" + "approved"
    check(f"no_live_flag_in_{path.name}", LIVE_FLAG not in txt.lower())
    check(f"no_private_paths_in_{path.name}", not re.search(r"/home/|/workspace|/Users/|/tmp/|C:\\\\|/cursor/", txt))
    check(f"no_secret_literals_in_{path.name}", not re.search(r"(api[_-]?key|secret[_-]?key|passphrase)\s*[:=]\s*['\"][^'\"]+", txt, re.I))

# ---------------- 2. unit tests ----------------
D = m.DAY_MS; H = 3_600_000; E = m._utc_ms(2024, 6, 3)
def mk(ts, rates):
    ts = np.asarray(ts, np.int64); r = np.asarray(rates, float); return {"ts": ts, "rate": r, "cum": np.concatenate(([0.0], np.cumsum(r)))}
ts8 = np.arange(E - 10 * D, E + 3 * D, 8 * H)
fs = mk(ts8, np.full(ts8.size, 0.0001))
s, stt, n, gap = m.funding_score(fs, E, 7)
check("score_8h_7d_21_settlements_E_excluded", stt == "ok" and n == 21 and abs(s - 0.0021) < 1e-12, (s, stt, n))
fs2 = mk(ts8, np.where(ts8 >= E, 9.0, 0.0001))
check("score_causal_future_rates_ignored", m.funding_score(fs2, E, 7)[0] == s)
ts1 = np.arange(E - 10 * D, E + D, H)
check("score_interval_agnostic_1h", abs(m.funding_score(mk(ts1, np.full(ts1.size, 0.0001 / 8)), E, 7)[0] - 0.0021) < 1e-12)
gap_ts = np.delete(ts8, [12, 13])  # 24h hole inside window
check("score_gap_gt_8h_rejected", m.funding_score(mk(gap_ts, np.full(gap_ts.size, 0.0001)), E, 7)[1] == "gap_gt_8h")
late = ts8[ts8 >= E - 7 * D + 9 * H]
check("score_window_start_gap_rejected", m.funding_score(mk(late, np.full(late.size, 1e-4)), E, 7)[1] == "gap_gt_8h")
early = ts8[ts8 < E - 9 * H]
check("score_last_to_E_gap_rejected", m.funding_score(mk(early, np.full(early.size, 1e-4)), E, 7)[1] == "gap_gt_8h")
check("score_no_rows", m.funding_score(mk([], []), E, 7)[1] == "no_settlement_in_window")
pool = [(f"C{i:02d}", float(i), 1.0, 3e7) for i in range(13)]
lo, hi = m.select_p0(pool, 4)
check("select_p0_long_lowest_short_highest", [x[0] for x in lo] == ["C00", "C01", "C02", "C03"] and [x[0] for x in hi] == ["C09", "C10", "C11", "C12"])
ok = True
for sd in range(200):
    a, b = m.select_placebo_a(pool, 4, np.random.default_rng(sd))
    ok &= all(x[1] < 6 for x in a) and all(x[1] >= 7 for x in b) and len({x[0] for x in a}) == 4 and len({x[0] for x in b}) == 4
check("placebo_a_halves_odd_pool_median_excluded", ok)
ok = True
for sd in range(200):
    a, b = m.select_random_trade(pool, 4, np.random.default_rng(sd)); ok &= len({x[0] for x in a + b}) == 8
check("random_trade_8_distinct", ok)
check("random_trade_reproducible", m.select_random_trade(pool, 4, np.random.default_rng([20261213, 0, 1])) == m.select_random_trade(pool, 4, np.random.default_rng([20261213, 0, 1])))
weeks = [E + k * 7 * D for k in range(-8, 9)]
fsig = {}
for i, it in enumerate(pool):
    tsx = np.arange(E - 80 * D, E + 80 * D, 8 * H)
    fsig[it[0]] = mk(tsx, np.where(tsx < E + 20 * D, 1e-4 * (12 - i), 1e-4 * i))   # ranking flips after E+20d
fsig["C05"] = mk([], [])  # no donor score -> keeps week-E score
cnt = {"no_donor_week": 0, "donor_score_unavailable_used_week_e_score": 0, "donor_distance_days_sum": 0}
from collections import defaultdict
cnt = defaultdict(int)
res = [m.select_random_week(pool, 4, E, weeks, fsig, 7, np.random.default_rng(s_), cnt) for s_ in range(60)]
check("random_week_donor_distance_ge_35d", cnt["donor_distance_days_sum"] >= 35 * 60 and cnt["no_donor_week"] == 0)
check("random_week_fallback_week_e_score", cnt["donor_score_unavailable_used_week_e_score"] == 60)
check("random_week_reranks_by_donor_score", any([x[0] for x in r_[0]] != ["C00", "C01", "C02", "C03"] for r_ in res)
      and all(len({x[0] for x in r_[0] + r_[1]}) == 8 for r_ in res))
check("random_week_none_without_donor", m.select_random_week(pool, 4, E, [E, E + 7 * D], fsig, 7, np.random.default_rng(0), defaultdict(int)) is None)
# build_gates fixtures
def win(net=5000, pg=4000, fu=200, trades=400, pf=1.6, sh=1.2, mdd=900, pen=500, ppt=5.0, yrs=None, rate=1.0):
    return {"_net2_raw": net, "_pg_raw": pg, "_fu_raw": fu, "trades": trades, "_pf2_raw": pf, "_sharpe2_raw": sh, "_mdd2_raw": mdd,
            "_pen_raw": pen, "_pn_per_trade_raw": ppt, "executed_week_rate": rate,
            "coin_concentration": {"top1_net_2x_usdt": 800.0, "net_2x_ex_top1_coin_usdt": 4200.0},
            "by_entry_calendar_year": yrs or {}}
IS = win(yrs={"2023": {"trades": 200, "price_net_2x_usdt": 100.0}, "2024": {"trades": 200, "price_net_2x_usdt": 50.0}})
OOS = win(yrs={"2025": {"trades": 200, "price_net_2x_usdt": 100.0}, "2026": {"trades": 200, "price_net_2x_usdt": -5.0}})
ra = {"all_valid": True, "_p99_raw": 3000.0}; rb = {"all_valid": True, "_p99_raw": 4000.0}
g7 = {"status": "COMPUTED", "passed": True}; br = {"status": "COMPUTED", "passed": True}; g15 = {"status": "COMPUTED", "passed": True}
G0 = m.build_gates(IS, OOS, ra, rb, 4, g7, br, g15)
check("gates_fixture_all_pass_provisional", all(G0.values()) and m.decide_verdict(G0, False).startswith("PROVISIONAL"))
G1 = m.build_gates(IS, OOS, ra, {"all_valid": True, "_p99_raw": 5000.0}, 4, g7, br, g15)
check("G5_fails_if_per_week_p99_not_beaten(tie)", not G1["G5_BEAT_RANDOM_SELECTION_MC100_P99_PER_TRADE_AND_PER_WEEK"] and sum(not v for v in G1.values()) == 1)
G2 = m.build_gates(IS, OOS, {"all_valid": True, "_p99_raw": 6000.0}, rb, 4, g7, br, g15)
check("G5_fails_if_per_trade_p99_not_beaten", not G2["G5_BEAT_RANDOM_SELECTION_MC100_P99_PER_TRADE_AND_PER_WEEK"])
G3 = m.build_gates(IS, OOS, ra, {"all_valid": False, "_p99_raw": 1.0}, 4, g7, br, g15)
check("G5_fails_closed_on_invalid_trials", not G3["G5_BEAT_RANDOM_SELECTION_MC100_P99_PER_TRADE_AND_PER_WEEK"])
check("G7_unverified_fails", not m.build_gates(IS, OOS, ra, rb, 4, {"status": "UNVERIFIED", "passed": True}, br, g15)["G7_H14_ORTHOGONALITY"])
check("G13_unverified_fails", not m.build_gates(IS, OOS, ra, rb, 4, g7, {"status": "INSUFFICIENT", "passed": True}, g15)["G13_OOS_BETA_RESIDUAL_VS_MATURE_POOL"])
check("G6_needs_3_of_4", not m.build_gates(IS, OOS, ra, rb, 2, g7, br, g15)["G6_NEIGHBOR_ROBUSTNESS"])
carry_oos = win(pg=-300, fu=6000, net=4000, ppt=-1.0, yrs=OOS["by_entry_calendar_year"])
Gc = m.build_gates(IS, carry_oos, ra, rb, 4, g7, br, g15)
check("carry_only_profit_fails_G10_G12", not Gc["G10_IS_AND_OOS_PRICE_GROSS_POSITIVE"] and not Gc["G12_PER_TRADE_PRICE_EDGE_AFTER_2X_COST_MIN"] and Gc["G1_OOS_NET_AND_TOTAL_GROSS_POSITIVE"])
IS_y = win(yrs={"2023": {"trades": 20, "price_net_2x_usdt": 100.0}, "2024": {"trades": 200, "price_net_2x_usdt": 50.0}})
check("G11_min_IS_year_trades", not m.build_gates(IS_y, OOS, ra, rb, 4, g7, br, g15)["G11_EXECUTED_WEEK_RATE_AND_MIN_IS_YEAR_TRADES"])
Gy = m.build_gates(win(yrs={"2023": {"trades": 200, "price_net_2x_usdt": -1.0}, "2024": {"trades": 200, "price_net_2x_usdt": -1.0}}), OOS, ra, rb, 4, g7, br, g15)
check("G14_needs_an_IS_year", not Gy["G14_CALENDAR_YEAR_PRICE_SIGN_CONSISTENCY"])
check("G8_top1_share_gt_half_fails", not m.build_gates(IS, dict(OOS, coin_concentration={"top1_net_2x_usdt": 3000.0, "net_2x_ex_top1_coin_usdt": 2000.0}), ra, rb, 4, g7, br, g15)["G8_SINGLE_COIN_CONCENTRATION"])
pa = {"valid": True, "_mean_raw": 1.0, "_best_raw": 5.5}
check("G15_strict_best_draw_above_p0_fails", not m.placebo_a_gate({"_pn_per_trade_raw": 5.0}, pa)["passed"])
check("G15_passes_when_best_le_p0_and_mean_lt_half", m.placebo_a_gate({"_pn_per_trade_raw": 5.0}, dict(pa, _best_raw=5.0))["passed"])
check("G15_mean_ge_half_fails", not m.placebo_a_gate({"_pn_per_trade_raw": 5.0}, dict(pa, _mean_raw=2.5, _best_raw=4.0))["passed"])
check("G15_p0_nonpositive_fails", not m.placebo_a_gate({"_pn_per_trade_raw": -0.1}, dict(pa, _mean_raw=-5, _best_raw=-1))["passed"])
check("G15_unverified_fails", not m.placebo_a_gate({"_pn_per_trade_raw": 5.0}, {"valid": False})["passed"])
check("verdict_data_invalid", m.decide_verdict(G0, True) == "DATA_INVALID_MISSING_FUNDING_GT_1PCT")
check("verdict_15_of_16_eliminated", m.decide_verdict(G1, False) == "ELIMINATED")
# network block (in a subprocess so this process keeps its sockets)
nb = subprocess.run([sys.executable, "-c", f"import importlib.util,socket;s=importlib.util.spec_from_file_location('r',r'{RUN}');m=importlib.util.module_from_spec(s);s.loader.exec_module(m);m._disable_network()\ntry:\n socket.create_connection(('1.1.1.1',80));print('OPEN')\nexcept RuntimeError as e:\n print('BLOCKED',e)"], capture_output=True, text=True)
check("network_disabled", nb.stdout.startswith("BLOCKED"), nb.stdout + nb.stderr[-200:])

# ---------------- 3. negative end-to-end ----------------
def ensure_synth(mode):
    root = SYN / f"h30_synth_{mode}"
    if not (root / "synth_meta.json").exists():
        subprocess.run([sys.executable, str(SMOKE / "make_synth_h30.py"), str(root), mode], check=True, capture_output=True)
    return root
skip_smoke = "--skip-smoke" in sys.argv
if not skip_smoke:
    for md in MODES:
        subprocess.run([sys.executable, str(SMOKE / "make_synth_h30.py"), str(SYN / f"h30_synth_{md}"), md], check=True, capture_output=True)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td); shutil.copy(RUN, td / RUN.name); shutil.copy(SPEC, td / SPEC.name)
        with open(td / SPEC.name, "a", encoding="utf-8") as fh: fh.write(" ")
        sm = (SMOKE / "run_smoke_h30.py").read_text().replace('Path(__file__).resolve().parent.parent / "run_h30_v1.py"', f'Path(r"{td / RUN.name}")')
        (td / "smk.py").write_text(sm)
        r = subprocess.run([sys.executable, str(td / "smk.py"), str(ensure_synth("clean")), str(td / "o.json"), "--pool-precheck-only"], capture_output=True, text=True)
        check("tampered_spec_aborts", r.returncode != 0 and "H30 v1 spec" in r.stderr, r.stderr[-300:])
        shutil.copy(SPEC, td / SPEC.name)
        r = subprocess.run([sys.executable, str(td / RUN.name), "--data-root", str(ensure_synth("clean")), "--pool-precheck-only", "--out", str(td / "o.json")], capture_output=True, text=True)
        check("unpatched_real_hashes_reject_synthetic_data", r.returncode != 0 and "mismatch" in (r.stderr + r.stdout).lower(), r.stderr[-300:])

# ---------------- 4. smoke end-to-end ----------------
PNL_KEY = re.compile(r"(pnl|net_|_net|gross|pf_|sharpe|mdd|cost_|equity|price_net|funding_usdt|stress)", re.I)
def keys_rec(o, acc):
    if isinstance(o, dict):
        for k, v in o.items():
            acc.append(k); keys_rec(v, acc)
    elif isinstance(o, list):
        for v in o: keys_rec(v, acc)
    return acc
def run_smoke(md, kind, tag=""):
    OUT.mkdir(exist_ok=True)
    out = OUT / f"h30_{md}_{kind}{tag}.json"
    args = [sys.executable, str(SMOKE / "run_smoke_h30.py"), str(SYN / f"h30_synth_{md}"), str(out)] + (["--pool-precheck-only"] if kind == "pre" else [])
    r = subprocess.run(args, capture_output=True, text=True)
    (OUT / f"h30_{md}_{kind}{tag}.log").write_text(r.stdout + r.stderr)
    return md, kind, tag, r.returncode, out
if not skip_smoke:
    jobs = [(md, "pre", "") for md in MODES] + [(md, "full", "") for md in MODES] + [("planted", "full", "_rerun"), ("coinfx", "pre", "_rerun")]
    with ThreadPoolExecutor(max_workers=int(os.environ.get("H30_TEST_WORKERS", "2"))) as ex:
        outs = list(ex.map(lambda j: run_smoke(*j), jobs))
    R = {}
    for md, kind, tag, rc, out in outs:
        check(f"smoke_{md}_{kind}{tag}_exit0", rc == 0, (OUT / f"h30_{md}_{kind}{tag}.log").read_text()[-300:])
        if rc == 0: R[(md, kind, tag)] = json.loads(out.read_text(encoding="utf-8"))
    def fails(j): return [k for k, v in j["gates"].items() if not v]
    for md in MODES:
        pre = R.get((md, "pre", ""))
        if pre:
            bad = [k for k in keys_rec(pre, []) if PNL_KEY.search(k) and not k.endswith("pnl_free")]
            check(f"precheck_{md}_no_pnl_keys", not bad and pre["mode"] == "POOL_PRECHECK_ONLY_NO_PNL" and "trials" in pre["precheck"], bad[:8])
            man = json.loads((OUT / f"h30_{md}_pre_json_parts_manifest.json").read_text())
            check(f"precheck_{md}_parts_manifest", man["sha256_of_whole_file"] == sha(OUT / f"h30_{md}_pre.json") and all(p["bytes"] <= 55000 for p in man["parts"]))
        full = R.get((md, "full", ""))
        if full:
            check(f"full_{md}_16_gates_and_verdict_consistent", len(full["gates"]) == 16 and full["gates_passed_count"] == sum(full["gates"].values())
                  and full["verdict"] == m.decide_verdict(full["gates"], full["data_invalid_missing_funding"]))
            o = full["trials"]["P0_PRIMARY"]["OOS"]; gi = full["gate_inputs"]
            g5 = (full["random_mc100"]["OOS"]["per_trade"]["all_valid"] and full["random_mc100"]["OOS"]["per_week"]["all_valid"]
                  and o["net_2x_usdt"] > gi["oos_random_per_trade_p99_net_2x_usdt"] and o["net_2x_usdt"] > gi["oos_random_per_week_p99_net_2x_usdt"])
            check(f"full_{md}_G5_recomputable_from_json", g5 == full["gates"]["G5_BEAT_RANDOM_SELECTION_MC100_P99_PER_TRADE_AND_PER_WEEK"])
            p15 = gi["placebo_a_gate_G15"]
            if p15.get("status") == "COMPUTED":
                rec = p15["p0_oos_price_net_2x_per_trade_usdt"] > 0 and p15["placebo_a_oos_mean_price_net_2x_per_trade_usdt"] < p15["half_of_p0_usdt"] \
                      and p15["placebo_a_oos_best_draw_price_net_2x_per_trade_usdt"] <= p15["p0_oos_price_net_2x_per_trade_usdt"]
                check(f"full_{md}_G15_recomputable_from_json", rec == full["gates"]["G15_PLACEBO_A_SAME_HALF_RANDOM_STRICT"])
            yb = o["price_and_funding_by_entry_calendar_year"]
            check(f"full_{md}_price_funding_by_year_and_leg", all(set(v) >= {"ALL", "LONG_LOW_FUNDING", "SHORT_HIGH_FUNDING"} for v in yb.values()) if yb else False, list(yb.items())[:1])
            dg = o["diagnostics"]
            check(f"full_{md}_risk_outputs", "worst_weeks" in dg and "max_simultaneous_positions" in dg and "coin_concentration" in o)
            csvp = OUT / f"h30_{md}_full_p0_trades.csv"; hs = full["hashes"]
            cb = csvp.read_bytes(); hdr = cb.split(b"\n", 1)[0].decode().split(",")
            check(f"full_{md}_csv_14_cols_hash_parts", len(hdr) == 14 and hs["p0_trades_csv_sha256"] == hashlib.sha256(cb).hexdigest()
                  and hs["p0_trades_csv_concatenated_parts_sha256"] == hs["p0_trades_csv_sha256"]
                  and all(p["bytes"] <= 55000 for p in hs["p0_trades_csv_plain_text_parts"])
                  and hs["p0_trades_csv_rows"] == full["trials"]["P0_PRIMARY"]["IS"]["trades"] + o["trades"], hdr)
            man = json.loads((OUT / f"h30_{md}_full_json_parts_manifest.json").read_text())
            check(f"full_{md}_json_parts_manifest", man["sha256_of_whole_file"] == sha(OUT / f"h30_{md}_full.json") and all(p["bytes"] <= 55000 for p in man["parts"]))
            check(f"full_{md}_spec_hash_recorded", hs["spec_sha256"] == sha_posix(SPEC) and hs["runner_script_sha256"] == sha_posix(RUN))
            check(f"full_{md}_no_private_paths_in_output", not re.search(r"/tmp/|/home/|/workspace", (OUT / f"h30_{md}_full.json").read_text()))
    if ("planted", "full", "") in R:
        j = R[("planted", "full", "")]
        check("planted_PROVISIONAL_16_of_16", j["verdict"].startswith("PROVISIONAL") and j["gates_passed_count"] == 16, fails(j))
    if ("coinfx", "full", "") in R:
        j = R[("coinfx", "full", "")]; o = j["trials"]["P0_PRIMARY"]["OOS"]; gi = j["gate_inputs"]
        check("coinfx_fails_only_G5_via_per_week_control", fails(j) == ["G5_BEAT_RANDOM_SELECTION_MC100_P99_PER_TRADE_AND_PER_WEEK"]
              and o["net_2x_usdt"] > gi["oos_random_per_trade_p99_net_2x_usdt"] and not o["net_2x_usdt"] > gi["oos_random_per_week_p99_net_2x_usdt"], fails(j))
    if ("carry", "full", "") in R:
        j = R[("carry", "full", "")]; o = j["trials"]["P0_PRIMARY"]["OOS"]
        check("carry_eliminated_by_price_only_gates", j["verdict"] == "ELIMINATED" and o["net_2x_usdt"] > 0 and o["price_gross_pnl_usdt"] < 0
              and {"G10_IS_AND_OOS_PRICE_GROSS_POSITIVE", "G12_PER_TRADE_PRICE_EDGE_AFTER_2X_COST_MIN", "G15_PLACEBO_A_SAME_HALF_RANDOM_STRICT"} <= set(fails(j)), fails(j))
    if ("clean", "full", "") in R:
        check("clean_eliminated", R[("clean", "full", "")]["verdict"] == "ELIMINATED")
    if ("dirty", "pre", "") in R:
        p = R[("dirty", "pre", "")]["precheck"]
        check("dirty_precheck_lists_no_funding_coin_M11", p["adv_eligible_coins_without_any_signal_rows"] == ["M11-USDT-SWAP"], p["adv_eligible_coins_without_any_signal_rows"])
        check("dirty_precheck_lists_gap_coins", set(p["adv_eligible_coins_with_gaps_gt_8h"]) >= {"M13-USDT-SWAP", "M17-USDT-SWAP"}, p["adv_eligible_coins_with_gaps_gt_8h"])
        check("dirty_missing_npz_coin_absent", "M07-USDT-SWAP" not in json.dumps(p["funding_signal_coverage_by_adv_eligible_coin"]))
        check("dirty_coverage_below_1_reported", p["trials"]["P0_PRIMARY"]["IS"]["funding_window_coverage"]["coverage_rate"] < 1.0)
    if ("dirty", "full", "") in R:
        check("dirty_eliminated", R[("dirty", "full", "")]["verdict"] in ("ELIMINATED", "DATA_INVALID_MISSING_FUNDING_GT_1PCT"))
    if ("thin", "pre", "") in R:
        lp = R[("thin", "pre", "")]["precheck"]["lock_preconditions_pnl_free"]
        check("thin_lock_preconditions_fail", lp["all_passed"] is False and not lp["conditions"]["IS_executed_week_rate_ge_0_95"], [k for k, v in lp["conditions"].items() if not v])
    if ("thin", "full", "") in R:
        check("thin_fails_G11", "G11_EXECUTED_WEEK_RATE_AND_MIN_IS_YEAR_TRADES" in fails(R[("thin", "full", "")]))
    if ("coinfx", "pre", "") in R:
        lp = R[("coinfx", "pre", "")]["precheck"]["lock_preconditions_pnl_free"]
        check("coinfx_lock_fails_distinct_coins_ge_20(constant crowding -> same coins)", lp["all_passed"] is False
              and not lp["conditions"]["OOS_distinct_coins_selected_ge_20"], [k for k, v in lp["conditions"].items() if not v])
    if ("planted", "pre", "") in R:
        check("planted_lock_preconditions_pass", R[("planted", "pre", "")]["precheck"]["lock_preconditions_pnl_free"]["all_passed"] is True)
    def strip_t(j):
        j = json.loads(json.dumps(j)); j.pop("executed_utc", None); j.pop("runtime_seconds", None); return j
    if ("planted", "full", "") in R and ("planted", "full", "_rerun") in R:
        check("determinism_full_planted_json", strip_t(R[("planted", "full", "")]) == strip_t(R[("planted", "full", "_rerun")]))
        check("determinism_full_planted_csv", sha(OUT / "h30_planted_full_p0_trades.csv") == sha(OUT / "h30_planted_full_rerun_p0_trades.csv"))
    if ("coinfx", "pre", "") in R and ("coinfx", "pre", "_rerun") in R:
        check("determinism_precheck_coinfx", sha(OUT / "h30_coinfx_pre.json") == sha(OUT / "h30_coinfx_pre_rerun.json"))
    smoke_table = {f"{md}": {"verdict": R[(md, "full", "")]["verdict"], "gates_passed": R[(md, "full", "")]["gates_passed_count"],
                             "failed": fails(R[(md, "full", "")]),
                             "lock_preconditions_all_passed": R[(md, "pre", "")]["precheck"]["lock_preconditions_pnl_free"]["all_passed"]}
                   for md in MODES if (md, "full", "") in R and (md, "pre", "") in R}
else:
    smoke_table = "skipped"
n_pass = sum(r["passed"] for r in results)
summary = {"suite": "H30 v1 self-tests (synthetic data only; numbers meaningless)", "total": len(results), "passed": n_pass,
           "failed": len(results) - n_pass, "all_passed": n_pass == len(results), "spec_sha256_posix": sha_posix(SPEC),
           "runner_sha256_posix": sha_posix(RUN), "smoke_modes": smoke_table, "checks": results}
(HERE / "test_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"\nTOTAL {len(results)} PASSED {n_pass} FAILED {len(results) - n_pass}")
sys.exit(0 if n_pass == len(results) else 1)
```

### `smoke/make_synth_h30.py`
- 整檔 6,819 bytes，SHA256 `a21ab575a48556675ba5651d7867ca99f088f6be689da099daaaab9ec7ec309f`
- 本段 6,819 bytes，SHA256 `a21ab575a48556675ba5651d7867ca99f088f6be689da099daaaab9ec7ec309f`

```python
"""Synthetic data generator for the H30 smoke tests only (NOT real market data; numbers are meaningless).
mode: clean | planted | coinfx | carry | dirty | thin
A one-factor 4H market f_t drives every coin. Each coin has a latent crowding state c_i(t) (AR(1) per 4H bar, half-life ~10 days);
its funding rate per settlement is (0.0001 + 0.0006 c + noise) scaled by cadence/8h.
 clean   : funding is i.i.d. noise around 0.0001 (no crowding, no carry persistence); prices r = beta f + eps (no edge).
 planted : crowded coins drift down while crowded: r = beta f + eps - kappa c  (time-varying crowding -> the H30 PASS path).
 coinfx  : c_i is a CONSTANT per coin (some coins are always crowded and always drift down): a coin fixed effect, not timing.
           P0 beats the per-trade random selection but NOT the per-week time-shuffled control (negative test for G5b).
 carry   : like planted for funding, but no price drift: the short high-funding leg only earns funding (G10/G12 must fail).
 dirty   : clean + ~1% of 4H bars dropped, one npz removed, one coin without any funding row, funding gaps (>8h) for 3 coins.
 thin    : clean, but turnover x0.08 before 2024 so that weekly pools are < 12 in 2023 (G11 and lock preconditions fail)."""
import json, sqlite3, hashlib, datetime as dt, sys, csv
from pathlib import Path
import numpy as np
root = Path(sys.argv[1]); mode = sys.argv[2] if len(sys.argv) > 2 else "clean"
root.mkdir(parents=True, exist_ok=True)
npz_dir = root/"ex_usdc_286"/"extracted"/"cache_v3"; npz_dir.mkdir(parents=True, exist_ok=True)
for f in npz_dir.glob("*.npz"): f.unlink()
(root/"funding_db").mkdir(exist_ok=True)
H4=14_400_000; DAY=86_400_000; H1=3_600_000
ms=lambda y,m,d: int(dt.datetime(y,m,d,tzinfo=dt.timezone.utc).timestamp()*1000)
t0=ms(2022,12,28); t_end=ms(2026,11,26)
rng=np.random.default_rng({"clean": 41, "planted": 42, "coinfx": 43, "carry": 44, "dirty": 45, "thin": 46}[mode])
grid=np.arange(t0, t_end+1, H4, dtype=np.int64); G=grid.size
f = rng.standard_t(4, G) * 0.005
coins=[]
for i in range(56):   # mature (first vol4h row at the vol4h start 2022-12-28)
    coins.append((f"M{i:02d}", "mature", t0, float(np.exp(rng.uniform(np.log(8e6), np.log(5e8)))), float(rng.uniform(0.6, 1.6))))
nl=np.sort(rng.integers(ms(2023,1,5)//H4, ms(2026,3,1)//H4, 30))*H4
for i,L in enumerate(nl):
    coins.append((f"N{i:02d}", "new", int(L), float(np.exp(rng.uniform(np.log(8e6), np.log(3e8)))), float(rng.uniform(0.6, 1.8))))
if mode == "dirty":   # make the no-funding coin liquid so that it is ADV-eligible and must be reported by the precheck
    coins = [(s_, k_, L_, (2e8 if s_ == "M11" else v_), b_) for (s_, k_, L_, v_, b_) in coins]
for f_ in ("ex_usdc_286_4h_volccyquote.sqlite",):
    if (root/f_).exists(): (root/f_).unlink()
fdb = root/"funding_db"/"funding_archive_full_1049539_v1_11_r5.sqlite"
if fdb.exists(): fdb.unlink()
vcon=sqlite3.connect(root/"ex_usdc_286_4h_volccyquote.sqlite"); vcon.execute("CREATE TABLE vol4h(inst_id TEXT, ts INTEGER, vol_ccy_quote REAL)")
fcon=sqlite3.connect(fdb)
fcon.execute("CREATE TABLE funding_archive(inst_id TEXT NOT NULL, ts_snapped INTEGER NOT NULL, ts_raw INTEGER NOT NULL, rate REAL NOT NULL, source_ym TEXT NOT NULL, PRIMARY KEY(inst_id, ts_snapped))")
files=[]; n_npz=0
NO_NPZ = "M07" if mode == "dirty" else None
NO_FUND = "M11" if mode == "dirty" else None
GAP_FUND = {"M13", "M17", "N03"} if mode == "dirty" else set()
phi = 0.5 ** (1/60.0)
KAPPA = 0.0016
for k, (sym, kind, L, vbase, beta) in enumerate(coins):
    inst=f"{sym}-USDT-SWAP"
    sel = grid >= L
    ts = grid[sel]; ff = f[sel]; n=len(ts)
    if mode == "coinfx":
        c = np.full(n, float(rng.standard_normal()))
    else:
        e = rng.standard_normal(n) * np.sqrt(1 - phi**2)
        c = np.empty(n); c[0] = rng.standard_normal()
        for j in range(1, n): c[j] = phi * c[j-1] + e[j]
    vol = 0.006 + 0.010*rng.random()
    eps = rng.normal(0, vol, n)
    drift = -KAPPA * c if mode in ("planted", "coinfx") else 0.0
    r = beta*ff + eps + drift
    cl=50*np.exp(np.cumsum(r)); o=np.concatenate(([cl[0]],cl[:-1]))
    h=np.maximum(o,cl)*(1+np.abs(rng.normal(0,vol/3,n))); l=np.minimum(o,cl)*(1-np.abs(rng.normal(0,vol/3,n)))
    keepb = np.ones(n, bool)
    if mode == "dirty": keepb = ~(rng.random(n) < 0.01)
    if sym != NO_NPZ:
        np.savez(npz_dir/f"{inst}.npz", ts4=ts[keepb], ohlc4=np.stack([o,h,l,cl],1)[keepb]); n_npz += 1
        files.append({"filename":f"{inst}.npz","sha256":hashlib.sha256((npz_dir/f"{inst}.npz").read_bytes()).hexdigest()})
    vts = np.arange(max(L, t0), t_end, H4, dtype=np.int64)
    vv = vbase/6*(0.7+0.6*rng.random(vts.size))
    if mode == "thin": vv = np.where(vts < ms(2024,1,1), vv*0.08, vv)
    vcon.executemany("INSERT INTO vol4h VALUES(?,?,?)", [(inst,int(t),float(v)) for t, v in zip(vts, vv)])
    if sym == NO_FUND: continue
    cad = 8 if (kind == "mature" or k % 3) else int(rng.choice([4, 1]))
    f0 = ((max(L, ms(2021,8,31)) // (cad*H1)) + 1) * cad*H1
    fts = np.arange(f0, t_end+1, cad*H1, dtype=np.int64)
    cidx = np.clip(np.searchsorted(ts, fts, side="right") - 1, 0, n-1)
    if mode in ("clean", "dirty", "thin"):
        rate = (0.0001 + rng.normal(0, 0.0003, fts.size)) * (cad / 8.0)
    else:
        rate = (0.0001 + 0.0006*c[cidx] + rng.normal(0, 0.00005, fts.size)) * (cad / 8.0)
    keepf = np.ones(fts.size, bool)
    if sym in GAP_FUND:
        for g0 in rng.integers(0, fts.size - 5, 6): keepf[g0:g0+3] = False
    rows=[(inst,int(t),int(t)+int(rng.integers(0,45000)),float(x), "x") for t, x, kk in zip(fts, rate, keepf) if kk]
    fcon.executemany("INSERT INTO funding_archive VALUES(?,?,?,?,?)", rows)
vcon.commit(); vcon.close(); fcon.commit()
nrows=fcon.execute("select count(*) from funding_archive where ts_snapped>=? and ts_snapped<=?",(ms(2023,3,28),ms(2026,11,26))).fetchone()[0]
ncoins=fcon.execute("select count(distinct inst_id) from funding_archive where ts_snapped>=? and ts_snapped<=?",(ms(2023,3,28),ms(2026,11,26))).fetchone()[0]
fcon.close()
(root/"ex_usdc_286"/"ex_usdc_286_npz_manifest_v1.json").write_text(json.dumps({"files":files}))
with open(root/"h14_synth.csv","w",newline="") as fh:
    w=csv.writer(fh); w.writerow(["utc_date","daily_mtm_pnl_u"])
    d=ms(2025,1,1)
    while d<=ms(2026,11,25):
        w.writerow([dt.datetime.fromtimestamp(d/1000,tz=dt.timezone.utc).strftime("%Y-%m-%d"), round(float(rng.normal(50,300)),2)]); d+=DAY
json.dump({"funding_rows":nrows,"funding_coins":ncoins,"npz":n_npz}, open(root/"synth_meta.json","w"))
okx = {"specs": {f"{s}-USDT-SWAP": {"ctVal": "0.1" if k % 2 else "10", "lotSz": "1", "minSz": "1",
                                     "ctValCcy": s if k % 2 else "USDT"} for k, (s, *_r) in enumerate(coins) if s != "M03"}}
(root/"okx_synth.json").write_text(json.dumps(okx))
print(mode, nrows, ncoins, n_npz)
```

### `smoke/run_smoke_h30.py`
- 整檔 2,313 bytes，SHA256 `7d89dd90619108618759f011c88aa02c8ca4ef0d58ec3d9a0595ea6c6871aed2`
- 本段 2,313 bytes，SHA256 `7d89dd90619108618759f011c88aa02c8ca4ef0d58ec3d9a0595ea6c6871aed2`

```python
"""Smoke runner: run the H30 v1 runner on SYNTHETIC data by overriding ONLY the data-input hashes/counts and the listing-table
expectation (recomputed from the synthetic vol4h by the same rule). The spec hash check (POSIX convention) is NOT overridden.
Output numbers are meaningless (synthetic, not market data)."""
import importlib.util, json, hashlib, sys, sqlite3, datetime as dt
from pathlib import Path
RUN = Path(__file__).resolve().parent.parent / "run_h30_v1.py"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load():
    spec = importlib.util.spec_from_file_location("h30", RUN)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def patch_synth(m, root):
    root = Path(root); meta = json.load(open(root / "synth_meta.json"))
    m.EXPECTED_NPZ_MANIFEST_SHA256 = sha(root / "ex_usdc_286/ex_usdc_286_npz_manifest_v1.json")
    m.EXPECTED_VOL4H_DB_SHA256 = sha(root / "ex_usdc_286_4h_volccyquote.sqlite")
    m.EXPECTED_FUNDING_DB_SHA256 = sha(root / "funding_db/funding_archive_full_1049539_v1_11_r5.sqlite")
    m.EXPECTED_H14_CSV_SHA256 = sha(root / "h14_synth.csv")
    m.EXPECTED_OKX_SPECS_SHA256 = sha(root / "okx_synth.json")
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
    res = m.main(["--data-root", str(root), "--h14-csv", str(root / "h14_synth.csv"), "--okx-specs", str(root / "okx_synth.json"),
                  "--out", str(out)] + extra)
    print("SMOKE_OK", res.get("verdict", res.get("mode")), res.get("gates_passed_count"), res.get("runtime_seconds"))
```

### `tools/build_runner_h30.py`
- 整檔 2,820 bytes，SHA256 `a91c074118eb8b0008ad006a0895c4e54326dc237162c7904baabe4515c623db`
- 本段 2,820 bytes，SHA256 `a91c074118eb8b0008ad006a0895c4e54326dc237162c7904baabe4515c623db`

```python
"""Build run_h30_v1.py: template + functions copied VERBATIM (ast source segments) from the locked H26 v1 and H29 v3 runners.
Usage: python3 build_runner_h30.py <spec_sha256>"""
import ast, sys, hashlib
from pathlib import Path
HERE = Path(__file__).resolve().parent
H26 = (HERE / "base_h26_v1_runner.py").read_text(encoding="utf-8")
H29 = (HERE / "base_h29_v3_runner.py").read_text(encoding="utf-8")
assert hashlib.sha256(H26.encode()).hexdigest() == "70aaaf6c20d6a1d060f5550e17c2e7d112655dd838c34f69356ab5ed79a6e9ff"
assert hashlib.sha256(H29.encode()).hexdigest() == "0727f5c527a09f3c75b412775886f74ee31168e056df198914e86b5a66c3ef86"
FROM_H26 = ["sha256_file", "sha256_posix_text", "verify_sha256", "d2s", "rnd", "quantiles", "hold_stats", "profit_factor",
            "load_candles", "all_entry_days", "load_causal_volume", "load_funding", "notional_open", "close_ref",
            "funding_between", "worst30_missing_stress", "rebalance_days", "next_4h_open_at_or_after",
            "funding_adverse_all_periods", "simulate_trade", "window_days", "equity_stats", "concentration", "dist5",
            "okx_rounding_diag", "compute_g7", "strip_private"]
FROM_H29 = ["load_listing_table", "price_net_2x", "group_block", "break_even_slippage", "mature_ew_pairs",
            "beta_residual_gate", "csv_parts", "write_parts_manifest"]
def segs(src):
    t = ast.parse(src); return {n.name: ast.get_source_segment(src, n) for n in t.body if isinstance(n, ast.FunctionDef)}
s26, s29 = segs(H26), segs(H29)
blocks = ["# ---------------------------------------------------------------------------\n"
          "# Copied VERBATIM from the locked H26 v1 runner (SHA256 70aaaf6c...): helpers, data loading, trade simulator, G7\n"
          "# ---------------------------------------------------------------------------"]
blocks += [s26[n] for n in FROM_H26]
blocks += ["# ---------------------------------------------------------------------------\n"
           "# Copied VERBATIM from the locked H29 v3 runner (SHA256 0727f5c5...): listing table, G13 beta residual, parts manifest\n"
           "# ---------------------------------------------------------------------------"]
blocks += [s29[n] for n in FROM_H29]
tpl = (HERE / "runner_h30_template.py").read_text(encoding="utf-8")
assert tpl.count("# @@VERBATIM_BLOCK@@") == 1 and tpl.count("@@SPEC_SHA256@@") == 1
out = tpl.replace("# @@VERBATIM_BLOCK@@", "\n\n\n".join(blocks)).replace("@@SPEC_SHA256@@", sys.argv[1])
dst = HERE.parent / "run_h30_v1.py"
dst.write_text(out.rstrip("\n") + "\n", encoding="utf-8")
ast.parse(out)
names = [n.name for n in ast.parse(out).body if isinstance(n, ast.FunctionDef)]
dup = {n for n in names if names.count(n) > 1}
assert not dup, dup
print("built", dst, hashlib.sha256(dst.read_bytes()).hexdigest(), len(out.splitlines()), "lines")
```


自測結果：185/185 全過；test_summary.json SHA256 `82db2f5c38fbc5c7eaa24c499c75fbd963ccd0e988f0bc2bb7c97b2944808bce`。

由 77 本人決定。
