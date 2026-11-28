#!/usr/bin/env python3
"""100% synthetic tests for BACKTEST-READINESS-01 v1.31: opt-in registered candidates C1_L02_K3 / C2_OPT01_D06 and the C3 refusal
(ChatGPT Issue #1 v1.30 #7242224430; registration CANDIDATE_REGISTRATION_L02_K3_OPT01_D06_v1.0.json).

Zero real market data, zero network, zero live/demo trading, no historical or performance backtest, no candidate evaluation: every
series is a hand-made or seeded pseudo-random (random.Random) OHLC array. Nothing here is evidence that C1 or C2 is valid.
Covers: C1 = LONG_STRUCT_02 builder with horizon 3 (nested subset of the horizon-6 parent, strict at k = 4..6); C2 = OPT01 builder
copy with a distance cap 0.06 (parity with the adapter builder at the parent cap 0.15, nested subset, inclusive boundary, exact
accounting parent = candidate + removed); frozen single values and parent-bounded validation; C3 refusal (DATA_UNAVAILABLE) before
anything is read; --signal-snapshot incompatibility; candidate_id in scope / result / details / leg names; unchanged adapters;
no-flag trade content equal to the v1.27 base runner (needs COMBO_BASE_V127_RUNNER_PATH, otherwise SKIPPED).
COMBO_RUNNER_PATH may point at another runner (old-fails / new-passes evidence).
"""
import ast
import difflib
import importlib.util
import inspect
import json
import math
import os
import random
import sys
import tempfile
import traceback
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_combo_l02_opt01_shared_synthetic as base  # noqa: E402  (honours COMBO_RUNNER_PATH)
import test_combo_signal_snapshot_v1_24_synthetic as snap  # noqa: E402

mod = base.mod
S0, M30, H4, H8, DAY = base.S0, base.M30, base.H4, base.H8, base.DAY
SC = "R1_150U|cross_1tick"
MAIN = list(snap.MAIN)
SKIPPED = []
SHORT_MODE = "RETEST24_OPT_01_BEARISH_CLOSE_POS"


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, str(path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


LM = _load(HERE / "run_long_struct_bounded_backtest.py", "c1c2_long_adapter")
SM = _load(HERE / "run_retest24_bounded_backtest.py", "c1c2_short_adapter")
T0 = 1_735_689_600_000


def _check(cond, msg):
    if not cond:
        raise AssertionError("SYNTHETIC_TEST_FAIL: " + msg)


def _refuses(fn, needle):
    try:
        fn()
    except RuntimeError as e:
        _check(needle in str(e), "refusal should mention %r, got %r" % (needle, str(e)))
        return
    raise AssertionError("SYNTHETIC_TEST_FAIL: expected a refusal mentioning " + needle)


# ---------------------------------------------------------------------------------------------
# synthetic series (random.Random streams are stable across Python versions; numpy Generator streams are not guaranteed)
# ---------------------------------------------------------------------------------------------
def rw_series(seed, n, drift, vol=0.01, gap_p=0.02, gap_lo=0.05, gap_hi=0.2):
    rng = random.Random(seed)
    o4 = np.zeros((n, 4))
    px = 100.0
    for i in range(n):
        g = 0.0
        if rng.random() < gap_p:
            g = rng.uniform(gap_lo, gap_hi) * rng.choice([-1, 1])
        op = px * (1 + g)
        r0, r1, r2 = rng.gauss(drift, vol), rng.gauss(0, vol), rng.gauss(0, vol)
        cl = op * (1 + r0)
        hi = max(op, cl) * (1 + abs(r1) * 0.5)
        lo = min(op, cl) * (1 - abs(r2) * 0.5)
        o4[i] = [op, hi, lo, cl]
        px = cl
    return o4


def d1_set_for(first_bt, last_days=200):
    b = (first_bt + H8) // DAY * DAY - H8
    return {b + d * DAY for d in range(-70, last_days)}


def raw_for(series_by_inst, tick="0.01", with_short=True):
    n = len(next(iter(series_by_inst.values())))
    ts4 = np.array([T0 + i * H4 for i in range(n)], dtype=np.int64)
    d1 = d1_set_for(int(ts4[0]))
    raw = {}
    for inst, o4 in series_by_inst.items():
        raw[inst] = {"ts4": ts4, "o4": o4, "d1_set": d1, "tickSz_str": tick, "tickSz": float(tick), "maxLever": 10.0}
        if with_short:
            e, r = SM.indicators_ema55_rsi14(o4[:, 3])
            raw[inst].update(ema=e, rsi=r)
    return raw, ts4


def long_timeline(k):
    """Hand-made LONG_STRUCT_02 timeline: structure event on bar 70, confirmation jump bar 70 + k, decision bar 71 + k."""
    n = 90
    ts4 = np.array([T0 + i * H4 for i in range(n)], dtype=np.int64)
    o4 = np.zeros((n, 4))
    for i in range(70):
        px = 104.0 - 0.05 * i
        o4[i] = [px, px + 0.5, max(100.0, px - 0.5), px - 0.02]
    o4[60] = [101.0, 101.5, 100.0, 100.8]
    o4[70] = [100.2, 101.2, 99.2, 101.0]
    jb = 70 + k
    for j in range(71, jb):
        o4[j] = [100.5, 101.0, 100.1, 100.4]
    o4[jb] = [103.0, 106.0, 98.8, 104.5]
    for j in range(jb + 1, n):
        o4[j] = [105.0, 105.5, 104.5, 105.2]
    raw = {"SYN-USDT-SWAP": {"ts4": ts4, "o4": o4, "d1_set": d1_set_for(int(ts4[0])), "tickSz_str": "0.1", "maxLever": 10.0}}
    return raw, ts4


def flat(cands):
    return [(int(bt), c) for bt in sorted(cands) for c in cands[bt]]


def is_subsequence(sub, full):
    it = iter(full)
    return all(any(x == y for y in it) for x in sub)


def nested(child, parent):
    """child candidates are a per-bar subsequence of the parent's list (same tuples, same order)."""
    for bt, lst in child.items():
        if bt not in parent or not is_subsequence(lst, parent[bt]):
            return False
    return True


# ---------------------------------------------------------------------------------------------
# C1
# ---------------------------------------------------------------------------------------------
def test_c1_timelines_nested_strict_for_late_confirmation():
    for k in (2, 3, 4, 5, 6):
        raw, ts4 = long_timeline(k)
        st, en = int(ts4[70]), int(ts4[-1])
        parent, _, pd = LM.build_cands_long_struct_02_temporal_split(raw, ["SYN-USDT-SWAP"], st, en)
        c1, _, cd = mod.build_cands_c1(LM, raw, ["SYN-USDT-SWAP"], st, en)
        _check(nested(c1, parent), "k=%d: C1 must be a subset of the parent" % k)
        _check(cd["candidate_id"] == "C1_L02_K3" and cd["horizon_bars"] == 3 and cd["parent_horizon_bars"] == 6, "C1 diag records candidate_id / horizons")
        orig = int(ts4[71 + k])  # decision bar of the ORIGINAL structure event
        if k <= 3:
            _check(c1 == parent and c1, "k=%d (<= 3): C1 equals the parent and is non-empty" % k)
        else:
            _check(orig in parent and orig not in c1, "k=%d (4..6): the late-confirmation signal exists in the parent only" % k)
            _check(sum(map(len, c1.values())) == sum(map(len, parent.values())) - 1, "k=%d: C1 removes exactly the late signal" % k)
    print("C1: k<=3 identical to parent; k=4..6 late signal removed; always a subset (no new signal)")


def test_c1_horizon6_is_the_parent_and_validation():
    raw, ts4 = long_timeline(5)
    st, en = int(ts4[70]), int(ts4[-1])
    parent, plev, _ = LM.build_cands_long_struct_02_temporal_split(raw, ["SYN-USDT-SWAP"], st, en)
    same, slev, sd = mod.build_cands_c1(LM, raw, ["SYN-USDT-SWAP"], st, en, horizon_bars=6)
    _check(same == parent and slev == plev, "horizon 6 through the C1 wrapper equals the parent builder")
    _check(mod.C1_HORIZON_BARS == 3 and mod.PARENT_HORIZON_BARS == 6, "frozen registered values")
    for bad in (7, 0, -1, True, 3.0, "3", None):
        _refuses(lambda b=bad: mod.build_cands_c1(LM, raw, ["SYN-USDT-SWAP"], st, en, horizon_bars=b), "horizon_bars")
    print("C1: horizon 6 == parent; horizon > 6 / <1 / bool / non-int refused (would not be a subset)")


def test_c1_fuzz_subset():
    tot_p = tot_c = strict = 0
    for seed in range(40):
        series = {"I%d" % j: rw_series(seed * 10 + j, 500, d) for j, d in enumerate((0.002, -0.002, 0.0))}
        raw, ts4 = raw_for(series, with_short=False)
        syms = list(series)
        st, en = int(ts4[100]), int(ts4[-1])
        parent, _, _ = LM.build_cands_long_struct_02_temporal_split(raw, syms, st, en)
        c1, _, _ = mod.build_cands_c1(LM, raw, syms, st, en)
        _check(nested(c1, parent), "seed %d: C1 subset of parent" % seed)
        tot_p += sum(map(len, parent.values()))
        tot_c += sum(map(len, c1.values()))
        strict += 1 if sum(map(len, c1.values())) < sum(map(len, parent.values())) else 0
    _check(tot_c > 0 and tot_p > tot_c and strict > 0, "fuzz must be non-trivial (parent %d, C1 %d, strict seeds %d)" % (tot_p, tot_c, strict))
    print("C1 fuzz: 40 seeds x 3 instruments, always subset; parent %d signals, C1 %d (non-trivial)" % (tot_p, tot_c))


# ---------------------------------------------------------------------------------------------
# C2
# ---------------------------------------------------------------------------------------------
def short_fixture(target_dist, seed_start=0):
    """Series with exactly one OPT01 short candidate whose raw distance is ~target_dist: the decision-bar open is re-set after the fact
    (it does not enter EMA / RSI / previous-bar conditions). Returns (raw, ts4, bt, index)."""
    for seed in range(seed_start, seed_start + 400):
        o4 = rw_series(seed, 90, -0.004, gap_p=0.0)
        raw, ts4 = raw_for({"SYN-USDT-SWAP": o4})
        v = raw["SYN-USDT-SWAP"]
        for i in range(60, len(ts4)):
            c, e, r = float(o4[i - 1, 3]), float(v["ema"][i - 1]), float(v["rsi"][i - 1])
            if math.isnan(e) or math.isnan(r) or c >= e or not (20.0 <= r <= 40.0):
                continue
            pl = float(np.min(o4[i - 1 - 12:i - 1, 2]))
            if not (c < pl):
                continue
            rng_ = float(o4[i - 1, 1]) - float(o4[i - 1, 2])
            if rng_ <= 0 or (c - float(o4[i - 1, 2])) / rng_ > 0.35:
                continue
            raw_px = pl * 0.9995
            o4[i, 0] = raw_px / (1.0 + target_dist)
            return raw, ts4, int(ts4[i]), i
    raise AssertionError("SYNTHETIC_TEST_FAIL: no short fixture series found")


def dist_of(raw, bt_index, ts4):
    o4 = raw["SYN-USDT-SWAP"]["o4"]
    i = bt_index
    pl = float(np.min(o4[i - 1 - 12:i - 1, 2]))
    op = float(o4[i, 0])
    return (pl * 0.9995 - op) / op


def test_c2_parity_with_adapter_builder_at_parent_cap():
    n_sig = 0
    for seed in range(25):
        series = {"I%d" % j: rw_series(seed * 10 + j, 500, d, gap_p=0.04) for j, d in enumerate((-0.002, -0.002, 0.0))}
        raw, ts4 = raw_for(series)
        st, en = int(ts4[100]), int(ts4[-1])
        for mode in SM.CANDIDATE_MODES:
            pc, pl_, ps = SM.build_cands_retest24(raw, st, en, mode)
            cc, cl_, cs = mod.build_cands_retest24_capped(SM, raw, st, en, mode, 0.15)
            _check(cc == pc and cl_ == pl_, "seed %d %s: output at cap 0.15 equals the adapter builder" % (seed, mode))
            _check(cs["filtered_by_c2_distance_cap"] == 0, "nothing removed at the parent cap")
            for k, v in ps.items():
                _check(cs[k] == v, "stat %s equal to the adapter builder's" % k)
            n_sig += sum(map(len, pc.values()))
    _check(n_sig > 100, "parity run must be non-trivial (%d signals)" % n_sig)
    print("C2: builder copy at cap 0.15 equals the adapter builder (%d signals, all modes, all stats)" % n_sig)


def test_c2_subset_and_exact_accounting():
    tot_p = tot_c = removed = 0
    for seed in range(40):
        series = {"I%d" % j: rw_series(seed * 10 + j, 500, d, gap_p=0.04) for j, d in enumerate((-0.002, -0.002, 0.0))}
        raw, ts4 = raw_for(series)
        st, en = int(ts4[100]), int(ts4[-1])
        pc, _, ps = SM.build_cands_retest24(raw, st, en, SHORT_MODE)
        cc, _, cs = mod.build_cands_retest24_capped(SM, raw, st, en, SHORT_MODE, mod.C2_MAX_LIMIT_DISTANCE)
        _check(nested(cc, pc), "seed %d: C2 subset of the parent (same tuples, same order)" % seed)
        _check(cs["baseline_candidates_in_window"] == ps["baseline_candidates_in_window"], "baseline count unchanged")
        _check(cs["filtered_by_opt01_close_pos"] == ps["filtered_by_opt01_close_pos"], "OPT01 filter count unchanged")
        _check(ps["final_candidates_in_window"] == cs["final_candidates_in_window"] + cs["filtered_by_c2_distance_cap"],
               "parent final = C2 final + removed by the cap")
        _check(cs["final_candidates_in_window"] == sum(map(len, cc.values())), "final count equals emitted")
        tot_p += ps["final_candidates_in_window"]
        tot_c += cs["final_candidates_in_window"]
        removed += cs["filtered_by_c2_distance_cap"]
    _check(removed > 0 and tot_c > 0 and tot_p == tot_c + removed, "non-trivial fuzz (parent %d, C2 %d, removed %d)" % (tot_p, tot_c, removed))
    print("C2 fuzz: 40 seeds, always subset; parent %d = C2 %d + removed %d" % (tot_p, tot_c, removed))


def test_c2_boundary_inclusive_and_frozen_values():
    _check(mod.C2_MAX_LIMIT_DISTANCE == 0.06 and mod.PARENT_MAX_LIMIT_DISTANCE == 0.15, "frozen registered values")
    for target, parent_ok, c2_ok in ((0.0599, True, True), (0.0601, True, False), (0.1499, True, False), (0.1501, False, False)):
        raw, ts4, bt, i = short_fixture(target)
        st, en = int(ts4[60]), int(ts4[-1])
        pc, _, _ = SM.build_cands_retest24(raw, st, en, SHORT_MODE)
        cc, _, cs = mod.build_cands_retest24_capped(SM, raw, st, en, SHORT_MODE, mod.C2_MAX_LIMIT_DISTANCE)
        _check((bt in pc) == parent_ok, "dist %.4f: parent accepts=%s" % (target, parent_ok))
        _check((bt in cc) == c2_ok, "dist %.4f: C2 (cap 0.06) accepts=%s" % (target, c2_ok))
        if parent_ok and not c2_ok:
            _check(cs["filtered_by_c2_distance_cap"] == 1, "removed one counted at dist %.4f" % target)
    # inclusive boundary: cap == dist accepted, one ulp below refused
    raw, ts4, bt, i = short_fixture(0.05)
    d = dist_of(raw, i, ts4)
    st, en = int(ts4[60]), int(ts4[-1])
    acc, _, _ = mod.build_cands_retest24_capped(SM, raw, st, en, SHORT_MODE, d)
    ref, _, rs = mod.build_cands_retest24_capped(SM, raw, st, en, SHORT_MODE, float(np.nextafter(d, 0.0)))
    _check(bt in acc and bt not in ref and rs["filtered_by_c2_distance_cap"] == 1, "cap == dist accepted (<=), next float below refused")
    for bad in (0.0, -0.01, 0.1501, 0.2, float("nan"), float("inf"), True, None, "0.06"):
        _refuses(lambda b=bad: mod.build_cands_retest24_capped(SM, raw, st, en, SHORT_MODE, b), "max_limit_distance")
    _refuses(lambda: mod.build_cands_retest24_capped(SM, raw, st, en, "NOT_A_MODE", 0.06), "unsupported candidate_mode")
    print("C2: 0.0599 kept, 0.0601 removed, boundary inclusive; caps <= 0 / > 0.15 / non-finite / bool refused")


def _norm_src(text):
    text = text.replace("short_mod.", "").replace("H4_", "H4").replace("H8_", "H8").replace("DAY_", "DAY")
    return [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]


def test_c2_builder_copy_differs_from_adapter_only_as_documented():
    adapter_src = ast.get_source_segment(Path(SM.__file__).read_text(encoding="utf-8"),
                                         next(n for n in ast.parse(Path(SM.__file__).read_text(encoding="utf-8")).body
                                              if isinstance(n, ast.FunctionDef) and n.name == "build_cands_retest24"))
    copy_src = inspect.getsource(mod.build_cands_retest24_capped)
    a, b = _norm_src(adapter_src), _norm_src(copy_src)
    removed, added = [], []
    for ln in difflib.unified_diff(a, b, lineterm="", n=0):
        if ln.startswith(("---", "+++", "@@")):
            continue
        (removed if ln.startswith("-") else added).append(ln[1:].strip())
    # docstring lines of the copy are the only prose; compare the code deltas only
    code_added = [x for x in added if not x.startswith(('"""', "(1)", "(2)", "OPT01 close", "nothing is dropped", "the adapter builder"))]
    expected_removed = ["def build_cands_retest24(raw: dict, start_ts: int, end_ts: int, candidate_mode: str):",
                        "if not (0.0 <= dist <= 0.15):"]
    _check(sorted(removed) == sorted(expected_removed), "lines removed vs the adapter builder: %r" % removed)
    must_have = ["def build_cands_retest24_capped(short_mod, raw, start_ts, end_ts, candidate_mode, max_limit_distance=PARENT_MAX_LIMIT_DISTANCE):",
                 "if not (0.0 <= dist <= PARENT_MAX_LIMIT_DISTANCE):",
                 "if dist > max_limit_distance:",
                 'stats["filtered_by_c2_distance_cap"] += 1',
                 "if bar_range <= 0.0 or ((c - l_prev) / bar_range) > OPT_01_MAX_CLOSE_POS:"]
    for x in must_have:
        _check(x in code_added or x in b or x in [y.strip() for y in b], "copy contains: " + x)
    # everything else added is validation / bookkeeping; the trade-relevant lines (indicators, gate, price, sort key) are unchanged
    for line in ("c, e, r = float(c4[i - 1]), float(ema[i - 1]), float(rsi[i - 1])", "pl = float(np.min(o4[i - 1 - lb:i - 1, 2]))",
                 "raw_px = pl * offset_mult", "dist = (raw_px - op) / op", "sk = -r",
                 "cands_by_bar.setdefault(bt, []).append((sk, 0, inst, epx, False))"):
        _check(line in a and line in b, "unchanged trade-relevant line: " + line)
    print("C2: builder copy differs from the adapter builder only by signature / validation / the cap condition / bookkeeping")


# ---------------------------------------------------------------------------------------------
# refusals and wiring
# ---------------------------------------------------------------------------------------------
def test_c3_refuses_data_unavailable_before_anything_is_read():
    with tempfile.TemporaryDirectory() as td:
        env = base.make_env(Path(td))
        out = env["root"] / "out_c3"
        argv = list(env["argv"])
        argv[argv.index("--out-dir") + 1] = str(out)
        for extra in ([], ["--dry-check"]):
            _refuses(lambda e=extra: mod.main(argv + ["--scenarios", SC, "--candidate-id", "C3_COMBO_BTC_REGIME"] + e), "DATA_UNAVAILABLE")
            _check(not out.exists(), "C3 refusal creates no output directory")
        # refusal happens before adapters are read: bogus adapter path is never opened
        bogus = [a if a != env["argv"][env["argv"].index("--long-adapter") + 1] else str(env["root"] / "no_such_adapter.py") for a in argv]
        _refuses(lambda: mod.main(bogus + ["--candidate-id", "C3_COMBO_BTC_REGIME"]), "DATA_UNAVAILABLE")
        _check("BTC-USDT-SWAP" in mod.C3_REFUSAL and "no data is downloaded" in mod.C3_REFUSAL, "message explains the missing BTC data")
    print("C3: refuses with DATA_UNAVAILABLE (also --dry-check), before any adapter / input is read, no output created")


def test_candidate_incompatible_with_snapshot_and_unknown_id():
    with tempfile.TemporaryDirectory() as td:
        env = base.make_env(Path(td), long_cands=snap.LONGS, short_cands=snap.SHORTS)
        for cid in ("C1_L02_K3", "C2_OPT01_D06"):
            _refuses(lambda c=cid: snap.run_to(env, MAIN + snap.write_snap(env, snap.make_doc(env, snap.LONGS, snap.SHORTS)) + ["--candidate-id", c], "out_x"),
                     "SNAPSHOT_INCOMPATIBLE")
        try:
            snap.run_to(env, MAIN + ["--candidate-id", "C9_NOPE"], "out_y")
        except SystemExit:
            pass
        else:
            raise AssertionError("SYNTHETIC_TEST_FAIL: unknown candidate id must be refused by argparse")
    print("candidate: --candidate-id with --signal-snapshot refused (SNAPSHOT_INCOMPATIBLE); unknown id refused; one candidate per run")


def _flags_stripped(argv):
    skip = {"--long-adapter", "--short-adapter", "--long-adapter-size", "--long-adapter-sha256", "--short-adapter-size", "--short-adapter-sha256"}
    out, i = [], 0
    while i < len(argv):
        if argv[i] in skip:
            i += 2
            continue
        out.append(argv[i])
        i += 1
    return out


# seeds (random.Random) for the end-to-end window fixture; chosen once by tools/search_e2e_seeds_v131.py and re-asserted in the test
E2E_SHORT_SEEDS = {"BBB-USDT-SWAP": (27, -0.004), "CCC-USDT-SWAP": (146, -0.004), "DDD-USDT-SWAP": (11, -0.004)}


def e2e_series():
    """6 instruments on a common 4H axis: AAA carries the hand-made long timeline (k=4); BBB..DDD seeded down-walks with gap-downs;
    EEE / FFF seeded flat walks."""
    n = 88
    t4 = S0 - 71 * H4
    out = {}
    rawL, _ = long_timeline(4)
    o4 = rawL["SYN-USDT-SWAP"]["o4"][:n].copy()
    out[base.SYMS[0]] = o4
    for inst, (seed, drift) in E2E_SHORT_SEEDS.items():
        out[inst] = rw_series(seed, n, drift, gap_p=0.10, gap_lo=0.04, gap_hi=0.17)
    out[base.SYMS[4]] = rw_series(101, n, 0.0, gap_p=0.0)
    out[base.SYMS[5]] = rw_series(102, n, 0.0, gap_p=0.0)
    return out, t4, n


def make_e2e_env(root):
    env = base.make_env(root)
    series, t4, n = e2e_series()
    ts4 = np.array([t4 + i * H4 for i in range(n)], dtype=np.int64)
    ts30 = np.array([int(ts4[0]) + j * M30 for j in range(n * 8)], dtype=np.int64)
    ts1 = np.array([int(ts4[0]) + j * 3600000 for j in range(n * 4)], dtype=np.int64)
    day0 = (S0 + H8) // DAY * DAY - H8  # Taipei-midnight aligned day opens (the builders' causal 60-day gate keys)
    d1 = np.arange(day0 - 80 * DAY, day0 + 4 * DAY, DAY, dtype=np.int64)
    cache = root / "cache"
    mf = json.loads((cache / "manifest.json").read_text(encoding="utf-8"))
    for inst, o4 in series.items():
        np.savez(cache / (inst + ".npz"), ts30=ts30, ohlc30=np.repeat(o4, 8, axis=0), ts4=ts4, ohlc4=o4,
                 ts1=ts1, ohlc1=np.repeat(o4, 4, axis=0), d1_ts=d1)
        fp = cache / (inst + ".npz")
        mf["symbols"][inst]["npz_sha256"] = mod.sha(fp)
        mf["symbols"][inst]["npz_size_bytes"] = fp.stat().st_size
    (cache / "manifest.json").write_text(json.dumps(mf), encoding="utf-8")
    env["argv"] = _flags_stripped(env["argv"]) + ["--long-adapter", str(HERE / "run_long_struct_bounded_backtest.py"),
                                                  "--short-adapter", str(HERE / "run_retest24_bounded_backtest.py")]
    return env


def test_end_to_end_candidate_id_recorded_and_counts_nested():
    with tempfile.TemporaryDirectory() as td:
        env = make_e2e_env(Path(td))
        runs = {}
        for cid in (None, "C1_L02_K3", "C2_OPT01_D06"):
            extra = MAIN + ([] if cid is None else ["--candidate-id", cid])
            rc, res, det = snap.run_to(env, extra, "out_" + str(cid))
            _check(rc == 0, "rc")
            runs[cid] = (res, det)
        r0, d0 = runs[None]
        _check(r0["candidate_id"] is None and r0["scope"]["candidate"]["candidate_id"] is None and d0["candidate_id"] is None, "parents run records candidate_id null")
        _check(r0["scope"]["legs"]["0"]["name"] == "LONG_STRUCT_02_V1_0_TEMPORAL_SPLIT" and r0["scope"]["legs"]["1"]["name"] == SHORT_MODE, "parent leg names")
        pl, ps = r0["candidates"]["long"], r0["candidates"]["short"]
        _check(pl["signals"] >= 2 and ps["final_candidates_in_window"] >= 2, "parent run has signals on both legs (%r / %r)" % (pl["signals"], ps["final_candidates_in_window"]))
        # C1
        r1, d1 = runs["C1_L02_K3"]
        _check(r1["candidate_id"] == "C1_L02_K3" and r1["scope"]["candidate"]["candidate_id"] == "C1_L02_K3" and d1["candidate_id"] == "C1_L02_K3", "C1 recorded in result / scope / details")
        _check(r1["scope"]["candidate"]["replaces_leg"] == "long" and r1["scope"]["candidate"]["parent"] == "LONG_STRUCT_02_V1_0_TEMPORAL_SPLIT", "C1 block")
        _check(r1["scope"]["candidate"]["sole_difference"] == {"parameter": "horizon_bars", "parent_value": 6, "candidate_value": 3}, "C1 sole difference")
        _check(r1["candidates"]["long"]["horizon_bars"] == 3 and r1["candidates"]["long"]["signals"] < pl["signals"], "C1 removes the late signal (%r < %r)" % (r1["candidates"]["long"]["signals"], pl["signals"]))
        _check(r1["candidates"]["short"] == ps, "C1 leaves the short leg diag identical")
        _check(r1["scope"]["legs"]["0"]["name"] == "C1_L02_K3" and r1["scope"]["legs"]["1"]["name"] == SHORT_MODE, "C1 leg names")
        _check(all(t["leg_name"] == "C1_L02_K3" for t in d1["scenarios"][SC]["closed_trades"] if t["leg"] == 0), "C1 trade leg_name")
        _check(any("NOT evidence" in x or "nested subset" in x for x in r1["limitations"]), "C1 result carries the evidence caveat")
        _check(r1["scope"]["original_research_alignment"]["same_basis_claim_allowed"] is False and "candidate_id is set" in r1["scope"]["original_research_alignment"]["note"], "alignment note")
        # C2
        r2, d2 = runs["C2_OPT01_D06"]
        _check(r2["candidate_id"] == "C2_OPT01_D06" and d2["candidate_id"] == "C2_OPT01_D06" and r2["scope"]["candidate"]["replaces_leg"] == "short", "C2 recorded")
        s2 = r2["candidates"]["short"]
        _check(s2["max_limit_distance"] == 0.06 and s2["filtered_by_c2_distance_cap"] >= 1, "C2 removed at least one far-limit signal (%r)" % s2)
        _check(ps["final_candidates_in_window"] == s2["final_candidates_in_window"] + s2["filtered_by_c2_distance_cap"], "accounting parent = C2 + removed")
        _check(s2["baseline_candidates_in_window"] == ps["baseline_candidates_in_window"], "baseline unchanged")
        _check(r2["candidates"]["long"] == pl, "C2 leaves the long leg diag identical")
        _check(r2["scope"]["legs"]["1"]["name"] == "C2_OPT01_D06" and r2["scope"]["legs"]["0"]["name"] == "LONG_STRUCT_02_V1_0_TEMPORAL_SPLIT", "C2 leg names")
        _check(all(t["leg_name"] == "C2_OPT01_D06" for t in d2["scenarios"][SC]["closed_trades"] if t["leg"] == 1), "C2 trade leg_name")
        # adapters untouched: real adapters accepted under the PINNED sha constants (no --*-adapter-sha256 given)
        for role in ("long", "short"):
            _check(r0["scope"]["adapter_verification"][role]["expected_source"] == "pinned_constant", "real %s adapter verified against the pinned constant" % role)
    print("E2E: candidate_id recorded in scope/result/details/leg names; C1/C2 signal counts below the parent; pinned adapters verified")


def test_pinned_adapters_and_defaults_unchanged():
    exp = {"long": ("run_long_struct_bounded_backtest.py", 57609, "8db9e3fd0f64f86493f39584b5a5849b6f7f1067026a5e75413a86b6e9010a59"),
           "short": ("run_retest24_bounded_backtest.py", 54101, "67094079a995fa6f751d5393127b12895264641ccadc99a105d75511c3742f89")}
    _check(dict(mod.PINNED_ADAPTERS) == exp, "PINNED_ADAPTERS constants identical to the registered values")
    for role, (name, size, digest) in exp.items():
        fp = HERE / name
        _check(fp.stat().st_size == size and mod.sha(fp) == digest, "adapter file %s is byte-identical to its pin (not modified for C1/C2)" % name)
    a = mod.parse_args(["--manifest", "m", "--retest24-script", "r", "--shared-risk", "s"])
    _check(a.candidate_id is None, "--candidate-id defaults to None (parents)")
    _check(a.leg_daily_loss_day == "taipei" and a.global_max_slots == 12 and a.global_daily_loss_u == 600.0 and a.same_inst_policy == "block_any"
           and a.cross_leg_order == "rank_interleave" and a.leg_priority == "long_first" and a.slip_mkt is None and a.long_max_slots is None,
           "program defaults unchanged (taipei / 12 / 600 / block_any / rank_interleave / long_first / adapter slip + slots)")
    _check(mod.CANDIDATE_IDS == ("C1_L02_K3", "C2_OPT01_D06", "C3_COMBO_BTC_REGIME"), "registered ids")
    reg = json.loads((HERE.parent / "CANDIDATE_REGISTRATION_L02_K3_OPT01_D06_v1.0.json").read_text(encoding="utf-8"))
    ids = [c["id"] for c in reg["candidates"]]
    _check(ids == list(mod.CANDIDATE_IDS), "runner ids equal the registration document")
    c1, c2 = reg["candidates"][0]["sole_difference"], reg["candidates"][1]["sole_difference"]
    _check((c1["parent_value"], c1["candidate_value"]) == (mod.PARENT_HORIZON_BARS, mod.C1_HORIZON_BARS), "C1 values equal the registration")
    _check((c2["parent_value"], c2["candidate_value"]) == (mod.PARENT_MAX_LIMIT_DISTANCE, mod.C2_MAX_LIMIT_DISTANCE), "C2 values equal the registration")
    _check(reg["status"] == "REGISTERED_HYPOTHESIS_NOT_EXECUTED" and reg["live_approved"] is False and reg["fib_4h_long_v3"] == "NO-GO", "registration status unchanged")
    print("DEFAULTS: adapters byte-identical to pins; program defaults, candidate_id None; ids / values equal the registration")


def test_no_flag_trade_content_equals_base_v127():
    bp = os.environ.get("COMBO_BASE_V127_RUNNER_PATH")
    if not bp:
        SKIPPED.append("test_no_flag_trade_content_equals_base_v127")
        print("BASELINE: SKIPPED (COMBO_BASE_V127_RUNNER_PATH not set)")
        return
    bm = _load(bp, "combo_runner_base_v127")
    n_checked = 0
    for extra in (MAIN, [], ["--leg-priority", "short_first", "--cross-leg-order", "direction_block"]):
        for kind in ("stub", "real_builders"):
            with tempfile.TemporaryDirectory() as td:
                if kind == "stub":
                    env = base.make_env(Path(td), long_cands=snap.LONGS, short_cands=snap.SHORTS, crash=snap.CRASH,
                                        max_lever={base.SYMS[2]: "0.1", base.SYMS[4]: "0.1"})
                else:
                    env = make_e2e_env(Path(td))
                _, r0, d0 = snap.run_to(env, extra, "out_base", runner=bm)
                _, r1, d1 = snap.run_to(env, extra, "out_new")
                for k in ("closed_trades", "order_log", "open_at_end", "combo_blocked_events"):
                    _check(d0["scenarios"][SC][k] == d1["scenarios"][SC][k], "%s identical to the v1.27 base (%s, %r)" % (k, kind, extra))
                _check(r0["arms"][SC]["account"] == r1["arms"][SC]["account"], "account identical (%s)" % kind)
                _check(r0["arms"][SC]["monthly_combined"] == r1["arms"][SC]["monthly_combined"], "monthly table identical (%s)" % kind)
                _check(r0["arms"][SC]["combo_gates"] == r1["arms"][SC]["combo_gates"], "combo gates identical (%s)" % kind)
                _check(r0["candidates"] == r1["candidates"], "builder diagnostics identical (%s)" % kind)
                if kind == "real_builders":
                    _check(len(d0["scenarios"][SC]["order_log"]) > 0, "real-builder fixture places orders (non-trivial comparison)")
                n_checked += 1
    print("BASELINE: %d no-flag runs (stub + real builders) equal the v1.27 base runner in closes / order log / open / gates / account / monthly" % n_checked)


def main():
    tests = [test_c1_timelines_nested_strict_for_late_confirmation, test_c1_horizon6_is_the_parent_and_validation, test_c1_fuzz_subset,
             test_c2_parity_with_adapter_builder_at_parent_cap, test_c2_subset_and_exact_accounting, test_c2_boundary_inclusive_and_frozen_values,
             test_c2_builder_copy_differs_from_adapter_only_as_documented, test_c3_refuses_data_unavailable_before_anything_is_read,
             test_candidate_incompatible_with_snapshot_and_unknown_id, test_end_to_end_candidate_id_recorded_and_counts_nested,
             test_pinned_adapters_and_defaults_unchanged, test_no_flag_trade_content_equals_base_v127]
    failed = 0
    for t in tests:
        try:
            t()
            print("RESULT %s: %s" % (t.__name__, "SKIPPED" if t.__name__ in SKIPPED else "PASS"))
        except (Exception, SystemExit):
            failed += 1
            print("RESULT %s: FAIL" % t.__name__)
            traceback.print_exc(limit=4, file=sys.stdout)
    if failed:
        print("COMBO_CANDIDATES_C1_C2_TESTS_FAILED:", failed)
        return 1
    print("ALL_COMBO_CANDIDATES_C1_C2_SYNTHETIC_TESTS_PASS" + (" (SKIPPED: %s)" % ",".join(SKIPPED) if SKIPPED else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
