#!/usr/bin/env python3
"""100% synthetic tests for the v1.24 JSON signal snapshot loader and the G7 exit-only slip guard.

Zero real market data, zero network, zero live/demo trading, no historical or performance backtest; no real
snapshot is read. Reuses the synthetic environment of test_combo_l02_opt01_shared_synthetic.py (real engine
files, stub adapters, flat hand-made OHLC). COMBO_RUNNER_PATH may point at another runner (old-fails / new-passes
evidence; an older runner refuses the new flags in argparse = FAIL). COMBO_BASELINE_RUNNER_PATH (optional) points at
the 812fdd59 runner for the "no snapshot flag == 812f" comparison; without it that test reports SKIPPED.
The pickle test only produces pickle BYTES (pickle.dumps) to prove the runner refuses them; nothing is unpickled.
"""
import copy
import hashlib
import importlib.util
import json
import os
import pickle
import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_combo_l02_opt01_shared_synthetic as base  # noqa: E402  (honours COMBO_RUNNER_PATH)

mod = base.mod
S0, M30, H4, DAY = base.S0, base.M30, base.H4, base.DAY
SC = "R1_150U|cross_1tick"
MAIN = ["--leg-daily-loss-day", "utc", "--cross-leg-order", "rank_interleave", "--global-max-slots", "0",
        "--global-daily-loss-u", "0", "--same-inst-policy", "off"]
LONG_ID, SHORT_ID = "LONG_STRUCT_02_V1_0_TEMPORAL_SPLIT", "RETEST24_OPT_01_BEARISH_CLOSE_POS"
SCHEMA_FILE = HERE.parent / "COMBO_SIGNAL_SNAPSHOT_SCHEMA_v1.0.json"
SKIPPED = []


def _check(cond, msg):
    if not cond:
        raise AssertionError("SYNTHETIC_TEST_FAIL: " + msg)


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def run_to(env, extra, outname, runner=None):
    m = runner or mod
    argv = list(env["argv"])
    i = argv.index("--out-dir")
    out = env["root"] / outname
    argv[i + 1] = str(out)
    rc = m.main(argv + ["--scenarios", SC] + list(extra))
    res = json.loads((out / m.RESULT_NAME).read_text(encoding="utf-8"))
    det = json.loads((out / m.DETAILS_NAME).read_text(encoding="utf-8"))
    return rc, res, det


def make_doc(env, longs=(), shorts=(), syms=None):
    """Snapshot dict from (bt, inst, px, sk) tuples; tie_break_seq = source (universe) order."""
    syms = list(syms or base.SYMS)
    cm = (env["root"] / "cache" / "manifest.json").read_bytes()
    rows = []
    for side, sid, lst in (("long", LONG_ID, longs), ("short", SHORT_ID, shorts)):
        for bt, inst, px, sk in lst:
            rows.append({"decision_ts_ms": int(bt), "side": side, "strategy_id": sid, "inst_id": inst, "limit_px": float(px),
                         "taker_flag": False, "sort_key": float(sk), "tie_break_seq": syms.index(inst)})
    return {
        "schema": "grokbot.combo_signal_snapshot", "schema_version": "1.0",
        "study_id": "BACKTEST-READINESS-01", "combo_id": "COMBO_L02_OPT01_SHARED_50K_10X",
        "source": {"generator": "synthetic_test", "generator_version": "v1.24", "source_snapshot_sha256": "0" * 64,
                   "input_hashes": {"synthetic": "1" * 64}},
        "universe": {"id": "SYNTHETIC_6", "symbols": syms, "cache_manifest_sha256": _sha(cm)},
        "trade_window": {"start_utc": base.START, "end_utc": base.END},
        "warmup_start_utc": "2024-02-28T00:00:00Z",
        "ordering": {"within_leg": "sort_key_stable_ascending_ties_keep_tie_break_seq_source_order",
                     "cross_leg": "runner_flags_rank_interleave_equal_rank_leg_priority"},
        "price_policy": "snapshot_limit_px_final_no_rerounding",
        "legs": {"long": {"strategy_id": LONG_ID, "source_version": "synthetic"},
                 "short": {"strategy_id": SHORT_ID, "source_version": "synthetic"}},
        "rows": rows,
    }


def write_snap(env, doc_or_bytes, name="snap.json", sha=None, size=None):
    data = doc_or_bytes if isinstance(doc_or_bytes, bytes) else json.dumps(doc_or_bytes).encode("utf-8")
    p = env["root"] / name
    p.write_bytes(data)
    return ["--signal-snapshot", str(p), "--signal-snapshot-sha256", sha or _sha(data),
            "--signal-snapshot-size", str(size if size is not None else len(data))]


def refused(env, extra, needle, outname="out_ref"):
    try:
        run_to(env, MAIN + extra, outname)
    except RuntimeError as e:
        _check(needle in str(e), "refusal message should mention %r, got %r" % (needle, str(e)))
        _check(not (env["root"] / outname / mod.RESULT_NAME).exists(), "no result file after refusal")
        return
    raise AssertionError("SYNTHETIC_TEST_FAIL: snapshot accepted, expected refusal: " + needle)


LONGS = [(S0, base.SYMS[0], 100.0, -0.02), (S0, base.SYMS[2], 100.0, -0.02), (S0 + H4, base.SYMS[3], 100.0, -0.01)]
SHORTS = [(S0, base.SYMS[1], 100.0, -30.0), (S0, base.SYMS[4], 100.0, -35.0)]
CRASH = [(base.SYMS[0], S0 + 4 * M30, [100.0, 103.0, 99.8, 101.0]), (base.SYMS[1], S0 + 6 * M30, [100.0, 100.2, 94.0, 95.0])]


def test_snapshot_path_equals_builder_path():
    with tempfile.TemporaryDirectory() as td:
        env = base.make_env(Path(td), long_cands=LONGS, short_cands=SHORTS, crash=CRASH)
        _, r0, d0 = run_to(env, MAIN, "out_builders")
        _, r1, d1 = run_to(env, MAIN + write_snap(env, make_doc(env, LONGS, SHORTS)), "out_snapshot")
        _check(d0["scenarios"][SC]["closed_trades"] == d1["scenarios"][SC]["closed_trades"] and d0["scenarios"][SC]["closed_trades"],
               "closed trades identical (and non-empty)")
        _check(d0["scenarios"][SC]["order_log"] == d1["scenarios"][SC]["order_log"], "order log identical (same G3 order)")
        _check(r0["arms"][SC]["account"] == r1["arms"][SC]["account"], "account identical")
        _check(r1["candidates"]["long"]["candidate_source"] == "signal_snapshot" and
               r1["candidates"]["long"]["rows_in_trade_window"] == {"long": 3, "short": 2}, "snapshot diag")
        al = r1["scope"]["original_research_alignment"]
        _check(al["candidate_source_mode"] == "signal_snapshot" and al["same_basis_claim_allowed"] is False, "never same-basis")
        _check(r1["scope"]["signal_snapshot"]["supplied"] is True and r0["scope"]["signal_snapshot"]["supplied"] is False, "scope flag")
        _check(any("JSON 訊號快照" in x for x in r1["limitations"]), "limitations name the snapshot source")
    print("EQUIV: snapshot of the same candidates reproduces the builder path exactly")


def test_tie_order_source_not_alphabetical():
    rev = list(reversed(base.SYMS))
    saved = base.SYMS
    try:
        base.SYMS = rev  # cache manifest traversal order becomes FFF..AAA (non-alphabetical)
        with tempfile.TemporaryDirectory() as td:
            env = base.make_env(Path(td))
            ties = [(S0, "AAA-USDT-SWAP", 100.0, -0.02), (S0, "FFF-USDT-SWAP", 100.0, -0.02)]
            _, r, d = run_to(env, MAIN + ["--long-max-slots", "1"] + write_snap(env, make_doc(env, ties, (), rev)), "out_tie")
            placed = [o["inst"] for o in base.placed(d, SC, 0)]
            _check(placed == ["FFF-USDT-SWAP"], "equal sort_key keeps source order (FFF first), got %r" % placed)
            doc = make_doc(env, ties, (), rev)
            for row in doc["rows"]:  # alphabetical tie order -> must be refused
                row["tie_break_seq"] = 0 if row["inst_id"] == "AAA-USDT-SWAP" else 1
            refused(env, write_snap(env, doc, "alpha.json"), "source (cache manifest traversal) order")
            doc2 = make_doc(env, ties, (), sorted(rev))
            doc2["universe"]["symbols"] = sorted(rev)
            refused(env, write_snap(env, doc2, "uni_order.json"), "universe.symbols differs", "out_ref2")
    finally:
        base.SYMS = saved
    print("TIES: equal sort_key keeps cache-manifest order; alphabetical re-order refused")


def test_pickle_and_binary_refused():
    with tempfile.TemporaryDirectory() as td:
        env = base.make_env(Path(td))
        doc = make_doc(env, LONGS[:1])
        refused(env, write_snap(env, pickle.dumps(doc, protocol=4), "snap.json"), "pickle")
        refused(env, write_snap(env, pickle.dumps(doc, protocol=0), "snap0.json"), "not a JSON object", "o2")
        refused(env, write_snap(env, json.dumps(doc).encode(), "snap.pkl"), "pure JSON only", "o3")
    print("PICKLE: pickle bytes / pickle suffix refused before parsing")


def test_legacy_leg_and_side_strategy_consistency():
    with tempfile.TemporaryDirectory() as td:
        env = base.make_env(Path(td))
        doc = make_doc(env, LONGS[:1], SHORTS[:1])
        d1 = copy.deepcopy(doc)
        d1["rows"][1]["leg"] = 0  # old independent-leg snapshot: leg 0 on both sides
        refused(env, write_snap(env, d1, "a.json"), "legacy 'leg' field refused", "o1")
        d2 = copy.deepcopy(doc)
        d2["rows"][1]["strategy_id"] = LONG_ID
        refused(env, write_snap(env, d2, "b.json"), "side / strategy_id inconsistent", "o2")
        d3 = copy.deepcopy(doc)
        d3["legs"]["short"]["strategy_id"] = "RETEST24_R2"
        refused(env, write_snap(env, d3, "c.json"), "legs.short.strategy_id", "o3")
        d4 = copy.deepcopy(doc)
        d4["rows"][0]["side"] = "buy"
        refused(env, write_snap(env, d4, "d.json"), "side must be long or short", "o4")
    print("LEG: legacy leg field never trusted; side/strategy_id must agree")


def test_sha_size_and_flag_set():
    with tempfile.TemporaryDirectory() as td:
        env = base.make_env(Path(td))
        doc = make_doc(env, LONGS[:1])
        refused(env, write_snap(env, doc, sha="a" * 64), "SHA-256 mismatch", "o1")
        refused(env, write_snap(env, doc, size=5), "size mismatch", "o2")
        args = write_snap(env, doc)
        refused(env, args[:4], "must be given together", "o3")
    print("SHA: size/SHA verified before parsing; the three flags go together")


def test_missing_duplicate_alignment_refused():
    with tempfile.TemporaryDirectory() as td:
        env = base.make_env(Path(td))
        doc = make_doc(env, LONGS[:2], SHORTS[:1])
        cases = []
        d = copy.deepcopy(doc); d["rows"][0]["sort_key"] = None; cases.append((d, "missing value (null) for sort_key"))
        d = copy.deepcopy(doc); del d["rows"][0]["limit_px"]; cases.append((d, "missing keys ['limit_px']"))
        d = copy.deepcopy(doc); d["rows"].append(dict(d["rows"][0], tie_break_seq=9)); cases.append((d, "duplicate (decision_ts_ms, side, inst_id)"))
        d = copy.deepcopy(doc); d["rows"][0]["decision_ts_ms"] += M30; cases.append((d, "not a 4H UTC bar open"))
        d = copy.deepcopy(doc); d["rows"][0]["inst_id"] = "ZZZ-USDT-SWAP"; cases.append((d, "not in the run universe"))
        d = copy.deepcopy(doc); d["rows"][0]["taker_flag"] = True; cases.append((d, "taker_flag must be false"))
        d = copy.deepcopy(doc); d["rows"][0]["limit_px"] = 100.05; cases.append((d, "not a multiple of the snapshot tick"))
        d = copy.deepcopy(doc); d["universe"]["cache_manifest_sha256"] = "f" * 64; cases.append((d, "cache_manifest_sha256"))
        d = copy.deepcopy(doc); d["universe"]["id"] = "EX_USDC_286"; cases.append((d, "EX_USDC_286 needs exactly 286"))
        d = copy.deepcopy(doc); d["trade_window"]["end_utc"] = "2024-03-04T00:00:00Z"; cases.append((d, "trade_window differs"))
        d = copy.deepcopy(doc); d["rows"][0]["decision_ts_ms"] = S0 + 3 * DAY; cases.append((d, "outside [warmup_start_utc"))
        d = copy.deepcopy(doc); d["schema_version"] = "0.9"; cases.append((d, "unsupported snapshot schema"))
        d = copy.deepcopy(doc); d["source"]["input_hashes"] = {}; cases.append((d, "input_hashes"))
        d = copy.deepcopy(doc); d["price_policy"] = "reround"; cases.append((d, "price_policy"))
        for n, (dd, needle) in enumerate(cases):
            refused(env, write_snap(env, dd, "c%d.json" % n), needle, "o%d" % n)
        raw = json.dumps(doc).replace('"sort_key": -0.02', '"sort_key": NaN', 1).encode()
        refused(env, write_snap(env, raw, "nan.json"), "non-finite", "onan")
        raw2 = json.dumps(doc)[:-1] + ', "rows": []}'
        refused(env, write_snap(env, raw2.encode(), "dupkey.json"), "duplicate JSON key", "odup")
    print("ROWS: missing / null / duplicate / misaligned / out-of-universe / taker / tick / window refused")


def test_warmup_rows_counted_not_traded():
    with tempfile.TemporaryDirectory() as td:
        env = base.make_env(Path(td))
        rows = [(S0 - H4, base.SYMS[0], 100.0, -0.02), (S0, base.SYMS[1], 100.0, -0.02)]
        _, r, d = run_to(env, MAIN + write_snap(env, make_doc(env, rows)), "out")
        diag = r["candidates"]["long"]
        _check(diag["warmup_rows_excluded"] == {"long": 1, "short": 0} and diag["rows_in_trade_window"]["long"] == 1, "warmup counted: %r" % diag)
        _check([o["inst"] for o in base.placed(d, SC, 0)] == [base.SYMS[1]], "only the trade-window row is placed")
    print("WARMUP: warm-up rows counted and excluded from the trade window")


def test_snapshot_modified_during_run_refused():
    with tempfile.TemporaryDirectory() as td:
        env = base.make_env(Path(td), long_cands=LONGS)
        args = write_snap(env, make_doc(env, LONGS))
        snap = Path(args[1])
        orig = mod._monthly_combined

        def tamper(*a, **kw):
            snap.write_bytes(snap.read_bytes() + b" ")
            return orig(*a, **kw)
        mod._monthly_combined = tamper
        try:
            refused(env, args, "signal snapshot modified during run", "out_t")
        finally:
            mod._monthly_combined = orig
    print("POST: snapshot re-hashed after the run; modification leaves no result file")


def test_g7_slip_exit_only_guard():
    class A:
        slip_mkt = 0.0005
    try:
        mod.assert_slip_exit_only(A(), {S0: [(-0.01, 0, "X", 1.0, True)]})
        raise AssertionError("SYNTHETIC_TEST_FAIL: taker entry accepted with --slip-mkt")
    except RuntimeError as e:
        _check("model exits only" in str(e), "G7 message")

    class B:
        slip_mkt = None
    mod.assert_slip_exit_only(B(), {S0: [(-0.01, 0, "X", 1.0, True)]})  # no override -> engine unchanged
    with tempfile.TemporaryDirectory() as td:  # maker entry price untouched by the override, exit uses it
        crash = [(base.SYMS[0], S0 + 4 * M30, [100.0, 103.0, 99.8, 101.0])]
        env = base.make_env(Path(td), crash=crash)
        _, r, d = run_to(env, MAIN + ["--slip-mkt", "0.0005"] + write_snap(env, make_doc(env, [(S0, base.SYMS[0], 100.0, -0.01)])), "out")
        t = d["scenarios"][SC]["closed_trades"]
        epx = 102.5 * (1 - 0.0005)
        exp = 3750.0 * (epx - 100.0) / 100.0 - 3750.0 * 0.0002 - 3750.0 * (epx / 100.0) * 0.0005
        _check(len(t) == 1 and abs(t[0]["net_pnl_u"] - exp) < 1e-5, "entry at limit (no slip), exit with 0.0005: %r" % t)
    print("G7: --slip-mkt only reaches model exits; taker entries refused")


def test_schema_file_matches_runner():
    sch = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))
    _check(sch["required"] == list(mod.SNAPSHOT_TOP_KEYS), "top-level required keys")
    _check(sch["properties"]["rows"]["items"]["required"] == list(mod.SNAPSHOT_ROW_KEYS), "row keys")
    _check(sch["properties"]["source"]["required"] == list(mod.SNAPSHOT_SOURCE_KEYS), "source keys")
    _check(sch["properties"]["universe"]["required"] == list(mod.SNAPSHOT_UNIVERSE_KEYS), "universe keys")
    _check(sch["properties"]["ordering"]["properties"]["within_leg"]["const"] == mod.SNAPSHOT_ORDERING["within_leg"], "ordering")
    _check(sch["properties"]["price_policy"]["const"] == mod.SNAPSHOT_PRICE_POLICY, "price policy")
    _check(sch["properties"]["rows"]["items"]["not"] == {"required": ["leg"]}, "schema forbids legacy leg")
    print("SCHEMA: JSON Schema file agrees with the runner constants")


def test_no_flag_equals_812f():
    bp = os.environ.get("COMBO_BASELINE_RUNNER_PATH")
    if not bp:
        SKIPPED.append("test_no_flag_equals_812f")
        print("BASELINE: SKIPPED (COMBO_BASELINE_RUNNER_PATH not set)")
        return
    spec = importlib.util.spec_from_file_location("combo_runner_baseline_812f", bp)
    bm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bm)
    for extra in (MAIN, [], ["--leg-priority", "short_first", "--cross-leg-order", "direction_block"]):
        with tempfile.TemporaryDirectory() as td:
            env = base.make_env(Path(td), long_cands=LONGS, short_cands=SHORTS, crash=CRASH,
                                max_lever={base.SYMS[2]: "0.1", base.SYMS[4]: "0.1"})
            _, r0, d0 = run_to(env, extra, "out_812f", runner=bm)
            _, r1, d1 = run_to(env, extra, "out_new")
            for k in ("closed_trades", "order_log", "open_at_end", "combo_blocked_events"):
                _check(d0["scenarios"][SC][k] == d1["scenarios"][SC][k], "%s identical to 812f (%r)" % (k, extra))
            _check(r0["arms"][SC]["account"] == r1["arms"][SC]["account"], "account identical to 812f")
            _check(r0["arms"][SC]["monthly_combined"] == r1["arms"][SC]["monthly_combined"], "monthly identical to 812f")
    print("BASELINE: without the new flags the trades / order log / account equal the 812fdd59 runner")


def main():
    tests = [test_snapshot_path_equals_builder_path, test_tie_order_source_not_alphabetical, test_pickle_and_binary_refused,
             test_legacy_leg_and_side_strategy_consistency, test_sha_size_and_flag_set, test_missing_duplicate_alignment_refused,
             test_warmup_rows_counted_not_traded, test_snapshot_modified_during_run_refused, test_g7_slip_exit_only_guard,
             test_schema_file_matches_runner, test_no_flag_equals_812f]
    failed = 0
    for t in tests:
        try:
            t()
            print("RESULT %s: %s" % (t.__name__, "SKIPPED" if t.__name__ in SKIPPED else "PASS"))
        except (Exception, SystemExit):
            failed += 1
            print("RESULT %s: FAIL" % t.__name__)
            traceback.print_exc(limit=3, file=sys.stdout)
    if failed:
        print("COMBO_SIGNAL_SNAPSHOT_V1_24_TESTS_FAILED:", failed)
        return 1
    print("ALL_COMBO_SIGNAL_SNAPSHOT_V1_24_SYNTHETIC_TESTS_PASS" + (" (SKIPPED: %s)" % ",".join(SKIPPED) if SKIPPED else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
