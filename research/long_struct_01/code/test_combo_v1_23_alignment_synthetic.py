#!/usr/bin/env python3
"""100% synthetic tests for the v1.23 opt-in alignment interface of run_combo_l02_opt01_shared_backtest.py.

Zero real market data, zero network, zero live/demo trading, no historical or performance backtest.
Reuses the synthetic environment of test_combo_l02_opt01_shared_synthetic.py (real engine files, stub adapters,
hand-made flat OHLC bars). COMBO_RUNNER_PATH may point at another runner (old-fails / new-passes evidence);
an older runner refuses the new flags in argparse (SystemExit), which counts as FAIL.
Covers:
  * --slip-mkt overrides the shared slippage for both legs; the exit price follows the formula; default = 0.0003
  * --long-max-slots overrides only the long leg slots; default = 24
  * signal-stage (pre-placement) margin skips are counted per leg and do not add order-log rows
  * explicit adapter values reproduce the default run bit-for-bit (defaults unchanged)
  * original_research_alignment never allows a same-basis claim; prereg_deviations lists the overrides
  * out-of-range values are refused
"""
import json
import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_combo_l02_opt01_shared_synthetic as base  # noqa: E402  (honours COMBO_RUNNER_PATH)

mod = base.mod
S0, SYMS, M30 = base.S0, base.SYMS, base.M30
SC = "R1_150U|cross_1tick"
MAIN = ["--leg-daily-loss-day", "utc", "--cross-leg-order", "rank_interleave", "--global-max-slots", "0",
        "--global-daily-loss-u", "0", "--same-inst-policy", "off"]


def _check(cond, msg):
    if not cond:
        raise AssertionError("SYNTHETIC_TEST_FAIL: " + msg)


def run_to(env, extra, outname):
    argv = list(env["argv"])
    i = argv.index("--out-dir")
    out = env["root"] / outname
    argv[i + 1] = str(out)
    rc = mod.main(argv + ["--scenarios", SC] + list(extra))
    res = json.loads((out / mod.RESULT_NAME).read_text(encoding="utf-8"))
    det = json.loads((out / mod.DETAILS_NAME).read_text(encoding="utf-8"))
    return rc, res, det


def _tp_net(slip, notional=3750.0, ep=100.0, tp=102.5, maker=0.0002, taker=0.0005):
    epx = tp * (1.0 - slip)
    return notional * (epx - ep) / ep - notional * maker - notional * (epx / ep) * taker


def test_slip_override_both_legs():
    with tempfile.TemporaryDirectory() as td:
        crash = [(SYMS[0], S0 + 4 * M30, [100.0, 103.0, 99.8, 101.0])]
        env = base.make_env(Path(td), long_cands=[(S0, SYMS[0], 100.0, -0.01)], crash=crash)
        rc0, r0, d0 = run_to(env, MAIN, "out_default")
        rc1, r1, d1 = run_to(env, MAIN + ["--slip-mkt", "0.0005"], "out_slip5")
        _check(rc0 == 0 and rc1 == 0, "rc")
        t0 = d0["scenarios"][SC]["closed_trades"]
        t1 = d1["scenarios"][SC]["closed_trades"]
        _check(len(t0) == 1 and len(t1) == 1 and t0[0]["reason"] == "tp" and t1[0]["reason"] == "tp", "one TP exit each: %r %r" % (t0, t1))
        _check(abs(t0[0]["net_pnl_u"] - _tp_net(0.0003)) < 1e-5, "default exit uses slip 0.0003: %r" % t0[0]["net_pnl_u"])
        _check(abs(t1[0]["net_pnl_u"] - _tp_net(0.0005)) < 1e-5, "override exit uses slip 0.0005: %r" % t1[0]["net_pnl_u"])
        a0 = r0["scope"]["original_research_alignment"]
        a1 = r1["scope"]["original_research_alignment"]
        _check(a0["effective"]["slip_mkt"] == 0.0003 and a0["source"]["slip_mkt"] == "adapter_default", "default slip recorded")
        _check(a1["effective"]["slip_mkt"] == 0.0005 and a1["source"]["slip_mkt"] == "cli_override", "override slip recorded")
    print("SLIP: --slip-mkt 0.0005 applied to the exit formula; default stays 0.0003")


def test_long_max_slots_override():
    with tempfile.TemporaryDirectory() as td:
        longs = [(S0, s, 100.0, -0.01 * (i + 1)) for i, s in enumerate(SYMS[:3])]
        env = base.make_env(Path(td), long_cands=longs)
        rc0, r0, d0 = run_to(env, MAIN, "out_default")
        rc1, r1, d1 = run_to(env, MAIN + ["--long-max-slots", "2"], "out_slots2")
        _check(len(base.placed(d0, SC, 0)) == 3, "default long slots 24 -> 3 placed")
        _check(len(base.placed(d1, SC, 0)) == 2, "--long-max-slots 2 -> 2 placed")
        _check(r1["scope"]["original_research_alignment"]["effective"]["long_max_slots"] == 2, "slots recorded")
        _check(r1["scope"]["original_research_alignment"]["effective"]["short_max_slots"] == 12, "short slots stay 12")
        _check("long 2 slots" in r1["scope"]["established_combo_basis"]["per_leg_rules"], "per-leg text follows actual slots")
    print("SLOTS: --long-max-slots limits only the long leg; default stays 24")


def test_pre_place_margin_skip_counted():
    with tempfile.TemporaryDirectory() as td:
        env = base.make_env(Path(td), long_cands=[(S0, SYMS[0], 100.0, -0.01)], short_cands=[(S0, SYMS[1], 100.0, -30.0)],
                            max_lever={SYMS[0]: "0.1", SYMS[1]: "0.1"})
        rc, res, det = run_to(env, MAIN, "out")
        gates = res["arms"][SC]["combo_gates"]
        _check(gates.get("pre_place_margin_skips") == {"1": 1}, "short skipped at signal stage is counted: %r" % gates.get("pre_place_margin_skips"))
        ol = det["scenarios"][SC]["order_log"]
        _check(not [o for o in ol if o.get("leg") == 1], "no order-log row for the skipped short")
        _check(not [o for o in ol if o.get("outcome") == "margin_rej"], "fill-stage margin_rej stays 0 (that is why the new counter is needed)")
    with tempfile.TemporaryDirectory() as td:
        env = base.make_env(Path(td), short_cands=[(S0, SYMS[1], 100.0, -30.0)], max_lever={SYMS[0]: "0.1", SYMS[1]: "0.1"})
        rc, res, det = run_to(env, MAIN, "out")
        _check(res["arms"][SC]["combo_gates"].get("pre_place_margin_skips") == {}, "control: alone -> no skip")
    print("PREPLACE: signal-stage margin skip counted per leg; order log unchanged")


def test_explicit_adapter_values_equal_default():
    with tempfile.TemporaryDirectory() as td:
        crash = [(SYMS[0], S0 + 4 * M30, [100.0, 103.0, 99.8, 101.0]), (SYMS[1], S0 + 6 * M30, [100.0, 100.2, 94.0, 95.0])]
        env = base.make_env(Path(td), long_cands=[(S0, SYMS[0], 100.0, -0.01), (S0, SYMS[2], 100.0, -0.02)],
                            short_cands=[(S0, SYMS[1], 100.0, -30.0)], crash=crash)
        _, r0, d0 = run_to(env, MAIN, "out_default")
        _, r1, d1 = run_to(env, MAIN + ["--slip-mkt", "0.0003", "--long-max-slots", "24"], "out_explicit")
        _check(d0["scenarios"][SC]["closed_trades"] == d1["scenarios"][SC]["closed_trades"], "closed trades identical")
        _check(d0["scenarios"][SC]["order_log"] == d1["scenarios"][SC]["order_log"], "order log identical")
        _check(r0["arms"][SC]["account"] == r1["arms"][SC]["account"], "account identical")
        _check(r0["scope"]["prereg_deviations"] == r1["scope"]["prereg_deviations"], "explicit adapter values add no deviation")
    print("DEFAULTS: explicit adapter values reproduce the default run")


def test_alignment_block_never_same_basis():
    with tempfile.TemporaryDirectory() as td:
        env = base.make_env(Path(td))
        _, r0, _ = run_to(env, MAIN, "out_default")
        _, r1, _ = run_to(env, MAIN + ["--slip-mkt", "0.0005", "--long-max-slots", "12"], "out_aligned")
        a0, a1 = r0["scope"]["original_research_alignment"], r1["scope"]["original_research_alignment"]
        _check(a0["settings_match_original_research_wrapper"] is False and
               {m["item"] for m in a0["settings_mismatches"]} == {"slip_mkt", "long_max_slots"}, "default mismatches listed")
        _check(a1["settings_match_original_research_wrapper"] is True and a1["settings_mismatches"] == [], "aligned settings match")
        _check(a0["same_basis_claim_allowed"] is False and a1["same_basis_claim_allowed"] is False, "never a same-basis claim")
        _check("signal snapshot" in a1["candidate_source"], "candidate source disclosed")
        items = {d["item"] for d in r1["scope"]["prereg_deviations"]}
        _check({"slip_mkt", "long_max_slots"} <= items, "overrides listed as PREREG v1.0 deviations: %r" % items)
        _check(not ({"slip_mkt", "long_max_slots"} & {d["item"] for d in r0["scope"]["prereg_deviations"]}), "default adds none")
        _check(r1["main_comparison_control_flags_match"] if "main_comparison_control_flags_match" in r1 else
               r1["scope"]["main_comparison_control_flags_match"], "control flags unaffected by the opt-in settings")
        lim = " ".join(r1["limitations"])
        _check("0.0005" in lim and "訊號快照" in lim, "limitations state effective values and snapshot gap")
    print("ALIGNMENT: settings-only comparison; same_basis_claim_allowed always false")


def test_out_of_range_refused():
    for extra in (["--slip-mkt", "0.5"], ["--slip-mkt", "-0.001"], ["--long-max-slots", "0"]):
        with tempfile.TemporaryDirectory() as td:
            env = base.make_env(Path(td))
            try:
                mod.main(env["argv"] + ["--scenarios", SC] + extra)
                raise AssertionError("SYNTHETIC_TEST_FAIL: accepted " + " ".join(extra))
            except RuntimeError:
                pass
            _check(not (env["out"] / mod.RESULT_NAME).exists(), "no result file after refusal")
    print("RANGE: out-of-range slip / slots refused, no result file")


def main():
    tests = [test_slip_override_both_legs, test_long_max_slots_override, test_pre_place_margin_skip_counted,
             test_explicit_adapter_values_equal_default, test_alignment_block_never_same_basis, test_out_of_range_refused]
    failed = 0
    for t in tests:
        try:
            t()
            print("RESULT %s: PASS" % t.__name__)
        except (Exception, SystemExit):
            failed += 1
            print("RESULT %s: FAIL" % t.__name__)
            traceback.print_exc(limit=3, file=sys.stdout)
    if failed:
        print("COMBO_V1_23_ALIGNMENT_TESTS_FAILED:", failed)
        return 1
    print("ALL_COMBO_V1_23_ALIGNMENT_SYNTHETIC_TESTS_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
