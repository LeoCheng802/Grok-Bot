#!/usr/bin/env python3
"""100% synthetic tests for BACKTEST-READINESS-01 v1.27 (ChatGPT Issue #1 #7240193807).

  * limit_px tick-grid check: a half-tick price at large px/tick (tick 0.0001 px 100.00005; tick 1e-8 px
    12345.678900005; tick 0.00001 px 1000.000005; tick 0.1 px 1000000.05 end-to-end) is REFUSED; valid integer-tick prices at the same large
    px/tick are ACCEPTED; ticks 0 / negative / NaN / Infinity / bool are REFUSED (the old loader skipped the check).
  * source_snapshot_sha256 / input_hashes / source_version are labelled recorded-not-verified in the result.
  * original_research_alignment.note follows candidate_source_mode (builders vs signal_snapshot).

Zero real market data, zero network, zero trading, no historical or performance backtest; no real snapshot read.
COMBO_RUNNER_PATH may point at another runner (old-fails / new-passes evidence).
"""
import json
import sys
import tempfile
import traceback
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_combo_l02_opt01_shared_synthetic as base  # noqa: E402  (honours COMBO_RUNNER_PATH)
import test_combo_signal_snapshot_v1_24_synthetic as snap  # noqa: E402

mod = base.mod
S0, H4 = base.S0, base.H4
SC = snap.SC
MAIN = snap.MAIN
SYM = "SYN-USDT-SWAP"


def _check(cond, msg):
    if not cond:
        raise AssertionError("SYNTHETIC_TEST_FAIL: " + msg)


def _utc_ms(s):
    return int(datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp() * 1000)


def _doc(px):
    return {
        "schema": "grokbot.combo_signal_snapshot", "schema_version": "1.0",
        "study_id": "BACKTEST-READINESS-01", "combo_id": "COMBO_L02_OPT01_SHARED_50K_10X",
        "source": {"generator": "synthetic_test", "generator_version": "v1.27", "source_snapshot_sha256": "0" * 64,
                   "input_hashes": {"synthetic": "1" * 64}},
        "universe": {"id": "SYNTHETIC_1", "symbols": [SYM], "cache_manifest_sha256": "2" * 64},
        "trade_window": {"start_utc": base.START, "end_utc": base.END},
        "warmup_start_utc": "2024-02-28T00:00:00Z",
        "ordering": dict(mod.SNAPSHOT_ORDERING),
        "price_policy": "snapshot_limit_px_final_no_rerounding",
        "legs": {"long": {"strategy_id": snap.LONG_ID, "source_version": "synthetic"},
                 "short": {"strategy_id": snap.SHORT_ID, "source_version": "synthetic"}},
        "rows": [{"decision_ts_ms": S0, "side": "long", "strategy_id": snap.LONG_ID, "inst_id": SYM, "limit_px": px,
                  "taker_flag": False, "sort_key": -0.01, "tie_break_seq": 0}],
    }


def parse(px, tick):
    """Direct loader call with the JSON bytes a converter would write (json.dumps keeps the shortest float repr)."""
    data = json.dumps(_doc(px)).encode("utf-8")
    return mod.parse_signal_snapshot(data, [SYM], {SYM: tick}, "2" * 64, _utc_ms(base.START), _utc_ms(base.END), _utc_ms)


def refused(px, tick, needle):
    try:
        parse(px, tick)
    except mod.SnapshotError as e:
        _check(needle in str(e), "refusal for px=%r tick=%r should mention %r, got %r" % (px, tick, needle, str(e)))
        return
    raise AssertionError("SYNTHETIC_TEST_FAIL: px=%r tick=%r accepted, expected refusal (%s)" % (px, tick, needle))


def accepted(px, tick):
    lc, sc, diag = parse(px, tick)
    rows = [x for lst in lc.values() for x in lst]
    _check(len(rows) == 1 and rows[0][3] == px and type(rows[0][3]) is float, "price kept as-is (no rounding): %r" % rows)
    return diag


def test_large_q_half_tick_refused():
    # q = px / tick ~ 1e6 and ~1.2e12: the old relative tolerance 1e-6*q (= 1 and 1.2e6 ticks) let a half tick through
    for px, tick in ((100.00005, "0.0001"), (100.00005, 0.0001), (12345.678900005, "0.00000001"), (12345.678900005, 1e-8),
                     (100.00015, "0.0001"), (12345.678900003, "0.00000001"),
                     (1000.000005, "0.00001"), (1000.000005, 1e-05)):  # 2nd team-reviewer counterexample (q = 1e8 + 0.5)
        refused(px, tick, "not a multiple of the snapshot tick")
    print("HALF-TICK: large-q half / partial tick prices refused (tick 0.0001 px 100.00005; tick 1e-8 px 12345.678900005; tick 0.00001 px 1000.000005)")


def test_large_q_valid_tick_accepted():
    for px, tick in ((100.0001, "0.0001"), (100.0001, 0.0001), (12345.67890001, "0.00000001"), (12345.67890001, 1e-8),
                     (100.0, "0.0001"), (0.30000000000000004, "0.1"), (100.0, "0.1"), (1000.00001, "0.00001")):
        accepted(px, tick)
    print("VALID: integer-tick prices at large q accepted, price unchanged (float noise of a few ulp tolerated)")


def test_small_q_regression():
    refused(100.05, "0.1", "not a multiple of the snapshot tick")
    accepted(100.1, "0.1")
    print("SMALL-Q: 100.05 @ 0.1 still refused, 100.1 accepted")


def test_invalid_tick_refused():
    for tick in (0, "0", 0.0, -0.0001, "-0.0001", float("nan"), "NaN", float("inf"), "Infinity", True, None, "abc"):
        try:
            parse(100.0, tick)
        except mod.SnapshotError as e:
            _check("tick" in str(e), "tick refusal should name the tick: %r" % str(e))
            continue
        except Exception as e:  # any other exception type = not a clean snapshot refusal
            raise AssertionError("SYNTHETIC_TEST_FAIL: tick=%r raised %s instead of SnapshotError" % (tick, type(e).__name__))
        raise AssertionError("SYNTHETIC_TEST_FAIL: tick=%r accepted (grid check skipped)" % (tick,))
    print("TICK: 0 / negative / NaN / Infinity / bool / None / text ticks refused")


def test_end_to_end_half_tick_refused_valid_accepted():
    with tempfile.TemporaryDirectory() as td:
        env = base.make_env(Path(td))
        doc = snap.make_doc(env, [(S0, base.SYMS[0], 1000000.05, -0.02)])  # synthetic tickSz 0.1: q = 1e7 + 0.5
        snap.refused(env, snap.write_snap(env, doc, "half.json"), "not a multiple of the snapshot tick", "o_half")
        doc2 = snap.make_doc(env, [(S0, base.SYMS[0], 1000000.1, -0.02)])
        rc, r, _ = snap.run_to(env, MAIN + snap.write_snap(env, doc2, "ok.json"), "o_ok")
        _check(rc == 0 and r["candidates"]["long"]["rows_in_trade_window"]["long"] == 1, "valid large-q row accepted end-to-end")
    print("E2E: main() refuses 1000000.05 @ 0.1 and accepts 1000000.1 @ 0.1")


def test_source_hashes_labelled_recorded_not_verified():
    with tempfile.TemporaryDirectory() as td:
        env = base.make_env(Path(td))
        _, r, _ = snap.run_to(env, MAIN + snap.write_snap(env, snap.make_doc(env, snap.LONGS[:1])), "o")
        sv = r["candidates"]["long"].get("source_verification")
        _check(isinstance(sv, dict) and sv.get("status") == "RECORDED_FORMAT_CHECKED_NOT_VERIFIED", "status label: %r" % (sv,))
        need = " ".join(sv["original_research_must_compare_privately"])
        for word in ("fixed source", "per row", "limit_px", "ordering", "side", "bars", "max_lev", "no pre-applied gate"):
            _check(word in need, "private comparison list names %r" % word)
        _check(set(sv["fields"]) == {"source.source_snapshot_sha256", "source.input_hashes", "legs.long.source_version",
                                     "legs.short.source_version"}, "fields")
        _check(any("未與實際來源逐項核對" in x for x in r["limitations"]), "limitations say not verified against the source")
    print("SOURCE: source hashes / versions labelled recorded-not-verified with the private comparison list")


def test_alignment_note_follows_mode():
    with tempfile.TemporaryDirectory() as td:
        env = base.make_env(Path(td))
        _, r0, _ = snap.run_to(env, MAIN, "o_b")
        _, r1, _ = snap.run_to(env, MAIN + snap.write_snap(env, snap.make_doc(env, snap.LONGS[:1])), "o_s")
        a0, a1 = r0["scope"]["original_research_alignment"], r1["scope"]["original_research_alignment"]
        _check(a0["candidate_source_mode"] == "adapter_builders" and "still come from the" in a0["note"], "builder note")
        _check(a1["candidate_source_mode"] == "signal_snapshot", "snapshot mode")
        _check("adapter builders, not from" not in a1["note"] and "candidate_source_mode = signal_snapshot" in a1["note"],
               "snapshot-mode note must not say candidates come from the builders: %r" % a1["note"])
        _check(a0["same_basis_claim_allowed"] is False and a1["same_basis_claim_allowed"] is False, "never same-basis")
    print("NOTE: alignment note follows candidate_source_mode")


def main():
    tests = [test_large_q_half_tick_refused, test_large_q_valid_tick_accepted, test_small_q_regression, test_invalid_tick_refused,
             test_end_to_end_half_tick_refused_valid_accepted, test_source_hashes_labelled_recorded_not_verified,
             test_alignment_note_follows_mode]
    failed = 0
    for t in tests:
        try:
            t()
            print("RESULT %s: PASS" % t.__name__)
        except (Exception, SystemExit):
            failed += 1
            print("RESULT %s: FAIL" % t.__name__)
            traceback.print_exc(limit=3, file=sys.stdout)
    print("SUMMARY: %d PASS, %d FAIL, 0 SKIPPED" % (len(tests) - failed, failed))
    if failed:
        print("COMBO_SIGNAL_SNAPSHOT_V1_27_TESTS_FAILED:", failed)
        return 1
    print("ALL_COMBO_SIGNAL_SNAPSHOT_V1_27_SYNTHETIC_TESTS_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
