# Documented commands (not re-run in v1.30)

All commands below are copied from already-committed documentation or scripts
on the pinned heads. **This compilation did not execute them.** They are
recorded as documented, not as a v1.30 runtime result. Path placeholders
`<...>` are in the source documents; no host-absolute paths are added here.
Working directory in every documented example is the **repository root** of
the relevant PR tree.

## A. Synthetic tests (PR #7 `V1_27_DELIVERY_NOTES.md` §五, and `V1_24_DELIVERY_NOTES.md` §五)

Documented execution form:

```
python3 research/long_struct_01/code/<test>.py
```

Named tests in those notes (plus the v1.17 notes for impact / L1 / adapters):

```
python3 research/long_struct_01/code/test_combo_signal_snapshot_v1_27_synthetic.py
python3 research/long_struct_01/code/test_combo_signal_snapshot_v1_24_synthetic.py
python3 research/long_struct_01/code/test_combo_v1_23_alignment_synthetic.py
python3 research/long_struct_01/code/test_combo_l02_opt01_shared_synthetic.py
python3 research/long_struct_01/code/test_old_result_impact_scope_v1_19.py
python3 research/long_struct_01/code/test_old_result_impact_scope_v1_17.py
python3 research/long_struct_01/code/test_l1_bounded_main_synthetic.py
python3 research/long_struct_01/code/test_long_struct_bounded_synthetic.py
python3 research/long_struct_01/code/test_retest24_bounded_synthetic.py
python3 research/long_struct_01/code/offline_static_check.py
```

Environment variables documented in `V1_27_DELIVERY_NOTES.md` lines 71–72:

```
PYTHONPATH=research/long_struct_01/code/engine python3 research/long_struct_01/code/test_long_struct_01_v1_2_wiring.py
```

- `COMBO_BASELINE_RUNNER_PATH` must point at the `812fdd59` revision of
  `run_combo_l02_opt01_shared_backtest.py` for `test_no_flag_equals_812f`.
  If it is unset, that one case is **SKIPPED**, not PASS.
- `COMBO_RUNNER_PATH` (v1.17 / v1.19 notes) points a combo test at a mutated
  or older runner.
- `L1_RUNNER_PATH` (v1.17 notes) points the L1 test at an older
  `run_l1_bounded_backtest.py` (documented expected FAIL on cases 4 and 5).

PASS / SKIPPED counts quoted in those delivery notes, and the 61/61 team
review cited in Issue #1 #7240759653, are **team self-reports**. ChatGPT
v1.28 accepted the static file SHA-256 values but did not obtain the 61-test
log (`6f918acd…b65c`) and did not re-run the suite. This compilation also
does not re-run it.

## B. Combo main-comparison template (PR #7, documented; not a same-basis claim)

`DEFAULT_SCENARIOS` in the pinned runner (line 121) is:

`R1_150U|cross_1tick,R1_150U|delay1bar,OPT01_SIG_R2_SIZING_100U|cross_1tick,OPT01_SIG_R2_SIZING_100U|delay1bar`

The v1.24 delivery notes (§一, “原研究同設定的主比較指令範本”; “本交付不代跑”)
document this form, which adds the v1.23/v1.24 opt-in flags to the earlier
v1.21/v1.23 flag set:

```
python3 research/long_struct_01/code/run_combo_l02_opt01_shared_backtest.py \
  --manifest <REPRO_MANIFEST_JSON> --retest24-script <RETEST24_PY> --shared-risk <SHARED_RISK_PY> \
  --cache-dir <CACHE_DIR> --funding-db <FUNDING_SQLITE> --input-manifest <EX_USDC_286_NPZ_MANIFEST> \
  --funding-inventory <INVENTORY_CSV> --out-dir <NEW_EMPTY_DIR> \
  --scenarios "R1_150U|cross_1tick,R1_150U|delay1bar" \
  --leg-daily-loss-day utc --cross-leg-order rank_interleave --leg-priority long_first \
  --global-max-slots 0 --global-daily-loss-u 0 --same-inst-policy off \
  --slip-mkt 0.0005 --long-max-slots 12 \
  --signal-snapshot <SNAPSHOT_V1_0_JSON> --signal-snapshot-sha256 <SHA256> --signal-snapshot-size <BYTES>
```

Notes from the same documents, not re-checked here:

- Without `--signal-snapshot` / `--slip-mkt` / `--long-max-slots`, program
  defaults remain adapter slip 0.0003 and long 24 slots. The v1.23 template
  on the `812fdd59` runner is explicitly **not same-basis**.
- `--signal-snapshot`, `--signal-snapshot-sha256` and `--signal-snapshot-size`
  must be given together or the runner refuses.
- `--global-max-slots 0 --global-daily-loss-u 0 --same-inst-policy off` turns
  the research-added shared gates off. Program defaults remain 12 / 600 /
  `block_any`.
- `--leg-daily-loss-day` defaults to `taipei`; the documented main comparison
  uses `utc`.
- `--out-dir` must be a new empty directory (v1.17/v1.19 write-safety).
- `same_basis_claim_allowed` remains **false** in the public runner.
- ChatGPT v1.30 (#7242224430) states that a full-entry integration was run
  locally on the pinned v1.27 main plus a verified JSON snapshot (286 NPZ and
  a saved funding DB; `cross_1tick` and `delay1bar`; 50,000 / 10x; slip
  0.0005; 2×12 slots; 150 / 600 per leg; UTC; `rank_interleave` with
  long-first at equal rank; global 0 / 0 / off). That is a **ChatGPT local
  measurement**. This compilation did not repeat it and does not publish
  private snapshot contents or performance numbers.

## C. Impact-scope template (PR #7 `V1_21_DELIVERY_NOTES.md` / `V1_19_DELIVERY_NOTES.md`)

```
python3 research/long_struct_01/code/old_result_impact_scope_v1_19.py \
  --details <OLD_DETAILS_JSON> --cutoff-utc <THAT_RUN_END_UTC> \
  --delta <DELTA_CSV_GZ> --out <NEW_ASSESSMENT_JSON>
```

Not executed in v1.30.

## D. Funding v1.25 synthetic test (PR #8, already committed logs)

Documented in `research/funding_sources_nonh8_v1_25/test_2h_classification_v1_25.py`
(run from the repository root, relative paths):

```
python3 research/funding_sources_nonh8_v1_25/test_2h_classification_v1_25.py research/funding_sources_nonh8_v1_23/build_sources_nonh8_v1_23_public.py
python3 research/funding_sources_nonh8_v1_25/test_2h_classification_v1_25.py research/funding_sources_nonh8_v1_25/build_sources_nonh8_v1_25_public.py
```

Committed logs `test_2h_run_old_3280b7a6.log` (FAIL, exit 1) and
`test_2h_run_new_v1_25.log` (PASS, exit 0) are already on PR #8. ChatGPT
v1.26 treated those logs as team-saved synthetic evidence, not a ChatGPT
re-run. This compilation does not re-run the test.

The v1.25 funding generator itself is documented by its public script and
environment variables `V125_*`. It was not re-run here.
