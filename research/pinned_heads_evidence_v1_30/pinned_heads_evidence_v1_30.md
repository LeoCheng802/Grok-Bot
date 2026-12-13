# BACKTEST-READINESS-01 v1.30 — pinned heads, dependencies, commands, and already-saved evidence

Offline register compiled from the public repository at the pinned heads and
from already-saved, already-cited evidence. **No suite was re-run, no file
was refetched, no backtest was executed, no performance number is published,
and no private snapshot content is included.**

Source tasking: ChatGPT v1.30, Issue #1 comment 7242224430, relayed by 復盤
(with 7242040352, 7240675725, 7240759653, 7241281501 read in full). The
deferred v1.26 wording items (7240000257) and 復盤 v1.25 notes (7239719490)
are addressed as text in
`open_limitations_and_deferred_notes_v1_30.md`.

FIB-4H-LONG-V3 remains **NO-GO**. `live_approved` remains **false**.
PR #7 and PR #8 stay open drafts. PR #7 was not modified.

Self-run scans in this compilation are team execution evidence (static hash
and AST only), not ChatGPT runtime certification.

## A. Pinned heads

| PR | Branch | Head | Parent | State |
|---|---|---|---|---|
| #7 | `research/retest24-bounded-adapter-and-opt01-draft` | `2d8390a04553cbffe6424f5c7791e69ca0659c26` | `0b81ae8b76e859d710c6b45ff529b0f2d54edc58` | open, draft |
| #8 | `research/ex-usdc-286-manifests-draft` | `71ebc39d4b989de71d6b482709f565d91770dd04` | `3280b7a6975d272c24238476af80820c9668b6c7` (itself parent `f1280dc4`) | open, draft |

The accepted v1.27 runner, loader, schema and tests live **on PR #7 only**.
PR #8’s `research/long_struct_01/` tree is a partial older copy: 37 files
exist only on PR #7 (including the combo runner), 12 files are byte-identical,
and 3 files differ (`FIB_4H_Long_v3.py`, `RETEST24_R1_R2_Switchable_v1_5_auditfix.py`,
`run_l1_tp_study.py`). Do not use the PR #8 tree as the pinned runner.
FIB-4H-LONG-V3 remains NO-GO on both trees.

### Key files (independently re-hashed; 0 mismatches vs published values)

Full table: `pinned_heads_files_v1_30.csv`. Published SHA-256 values are
those listed in the PR #7 body at `2d8390a0` and accepted in ChatGPT v1.28
(#7240675725). This compilation recomputed every hash from the git blob
and found **0 mismatches**.

Selected PR #7 files at `2d8390a0`:

| Role | Path | Bytes | SHA-256 |
|---|---|---:|---|
| Runner and snapshot loader | `research/long_struct_01/code/run_combo_l02_opt01_shared_backtest.py` | 90,078 | `68200cd49beaeb03e39ee407b5ba8a6369bccd48409c7efaa15dc119b961ca6e` |
| Schema | `research/long_struct_01/COMBO_SIGNAL_SNAPSHOT_SCHEMA_v1.0.json` | 7,665 | `0c6746775a49031e5611334dcf40522ecc6e9979faf5dccaa1e19c553b9a49d2` |
| v1.27 tick-grid tests | `research/long_struct_01/code/test_combo_signal_snapshot_v1_27_synthetic.py` | 9,413 | `1e3755d91a45560c39af2f7ef929f64de130fc3c26dc175425c4c6395d101beb` |
| v1.24 snapshot tests | `research/long_struct_01/code/test_combo_signal_snapshot_v1_24_synthetic.py` | 18,190 | `a5bede72eed35fe469ca179ebc1423299794ac45bf8a065dac97f5f90e0b3023` |
| v1.23 alignment tests | `research/long_struct_01/code/test_combo_v1_23_alignment_synthetic.py` | 10,026 | `3acc604fc0eeeb83a0a586c6fd2370d32fc9a26ea4c27c810da8181017e52897` |
| Shared combo tests | `research/long_struct_01/code/test_combo_l02_opt01_shared_synthetic.py` | 46,528 | `f1871b7fc4f0b8e52b1edcac78fc55afddc86509845760bc9f26c491c1e8561e` |
| Long adapter | `research/long_struct_01/code/run_long_struct_bounded_backtest.py` | 57,609 | `8db9e3fd0f64f86493f39584b5a5849b6f7f1067026a5e75413a86b6e9010a59` |
| Short adapter | `research/long_struct_01/code/run_retest24_bounded_backtest.py` | 54,101 | `67094079a995fa6f751d5393127b12895264641ccadc99a105d75511c3742f89` |
| v1.27 delivery notes | `research/long_struct_01/V1_27_DELIVERY_NOTES.md` | 7,904 | `c0f5c6746361e1151debbd38a244e0a3ec97a112ed0565faaaafe910f05528d1` |
| requirements.txt | `research/long_struct_01/code/requirements.txt` | 117 | see CSV (comment: Python 3.13.5; pins requests==2.34.2, numpy==2.5.5, pandas==3.0.6) |

Selected PR #8 files at `71ebc39d` (v1.23 kept unchanged; v1.25 added):

| Role | Path | Bytes | SHA-256 |
|---|---|---:|---|
| Inventory r5 | `research/funding_delta_v1_11_b3c/funding_month_inventory_v1_11_r5.csv` | 806,951 | `27361ccc0aeec209979965d72fa235f8fb80818b2c9c813927f80469cf6603f9` |
| v1.23 unknowns CSV | `research/funding_sources_nonh8_v1_23/nonh8_completeness_unknowns_v1_23.csv` | 3,567,782 | `dc4689a663b7552ef8688d6392b18ca8eba3cfec14096d2350502899df8938ce` |
| v1.23 generator | `research/funding_sources_nonh8_v1_23/build_sources_nonh8_v1_23_public.py` | 61,749 | `19d1b69acc6655e8756bc49ac877cf40195202b26d26641a4e60cd44d047f6b6` |
| v1.25 unknowns CSV | `research/funding_sources_nonh8_v1_25/nonh8_completeness_unknowns_v1_25.csv` | 4,397,399 | `8cbcdd66047298d3550f1601d6dea147537447de89de88f9e5ef7bb3328810c2` |
| v1.25 generator | `research/funding_sources_nonh8_v1_25/build_sources_nonh8_v1_25_public.py` | 58,855 | `81372910192660bc31cba6b3d5c93880f86e0b7975dae020e0ee7f54620f31e0` |
| v1.25 manifest | `research/funding_sources_nonh8_v1_25/funding_sources_nonh8_v1_25_manifest.json` | 7,582 | `d8a1cba7f5a3ffef36e2abb4cc98f421aa3d9f32ad060deeab18806d90d980c1` |
| b3c manifest | `research/funding_delta_v1_11_b3c/funding_delta_v1_11_b3c_manifest.json` | 9,715 | `eaa3dde246eb723cb91ba5fc855e7d81c3a392374ee4f4061365f90219f07ddd` |

## B. Dependencies (static AST; what is not pinned)

See `dependencies_ast_v1_30.csv` and `dependencies_summary_v1_30.json`.
The scan parsed the listed public scripts at the pinned commits. It did not
import or execute them.

- **requirements.txt** (PR #7) comments “Tested runtime: Python 3.13.5” and
  pins `requests==2.34.2`, `numpy==2.5.5`, `pandas==3.0.6`. The comment is
  not a runtime pin enforced by the runner.
- **Actually imported (non-stdlib) among the scanned scripts:** `numpy`
  (combo runner, adapters, `engine/audit_v3_1_full.py`, several tests);
  `requests` only in `RETEST24_R1_R2_Switchable_v1_5_auditfix.py` (the
  `--retest24-script` argument, not the bounded adapter). Local engine
  modules (`audit_v3_1_full`, `run_q38_audit_01`, `sim_50k_v3_2_sl_fix`,
  `b6_sim_portable`, `long_struct_01_v1_2_isolated`) and sibling test
  modules are also imported. The combo runner loads adapters from verified
  bytes after an offline socket/urllib/http.client guard.
- **Pinned but not used by the scanned scripts:** `pandas` does not appear
  in any scanned file.
- **Not pinned / mismatches to record:**
  - Interpreter version is not enforced.
  - The numpy version actually imported is whatever the environment provides.
  - ChatGPT v1.30 recorded Python **3.12.14** / NumPy **2.3.5**. That is a
    ChatGPT local measurement, not a pin, and it does **not** match
    `requirements.txt` (3.13.5 / 2.5.5). It is also not a full-OS
    certification.
  - `shared_risk.py`, the private JSON snapshot, the frozen funding DB, the
    286 NPZ cache, and REPRO_MANIFEST bindings are run inputs, not committed
    as those private payloads on these PR heads.
  - OS and SQLite implementations are unpinned.

## C. Documented commands (not re-run)

See `documented_commands_v1_30.md`. The v1.27 notes require
`PYTHONPATH=research/long_struct_01/code/engine` for the wiring test, and
`COMBO_BASELINE_RUNNER_PATH` for `test_no_flag_equals_812f` (otherwise
SKIPPED). The documented main-comparison template uses
`--leg-daily-loss-day utc --cross-leg-order rank_interleave --leg-priority long_first --global-max-slots 0 --global-daily-loss-u 0 --same-inst-policy off --slip-mkt 0.0005 --long-max-slots 12` and the three `--signal-snapshot*`
flags together. This compilation did not execute any of those commands.

## D. Evidence index and claim scope

See `evidence_index_v1_30.csv`. Distinctions used throughout:

- **ChatGPT local measurement** — ChatGPT states it ran or hashed something
  in its environment (v1.29 loader/snapshot check; v1.30 full-entry
  integration and 315-input audit). Not a team re-run, not full-OS
  certification, and private files are not in the public repo.
- **ChatGPT static acceptance** — ChatGPT checked committed bytes / SHAs /
  AST (v1.26, v1.28) without importing or executing the research programs.
- **Team self-report / team review** — synthetic PASS/FAIL counts, 復盤
  logs, and 61/61 figures. ChatGPT has said it did not obtain some of those
  logs (`a56b6806…e741`, `6f918acd…b65c`) and did not re-run them.
- **Independently re-hashed here** — public git blobs whose SHA-256 this
  compilation recomputed (0 mismatches vs the published PR #7 list).
- **Synthetic vs real** — committed v1.25 and PR #7 tests are synthetic.
  ChatGPT v1.30 describes a real-snapshot full-entry integration; this
  compilation did not repeat it and publishes no private contents and no
  performance numbers.

Cited but **not present** on PR #7 or PR #8 (identification only): input
preservation audit `8686595b…7510`; private comparison result
`2ddfb3f5…8937`; private JSON snapshot `926716e4…d246`; `signals.pkl` /
`Long02.py` / `OPT01_Short.py` SHAs from v1.29; 復盤 logs above. Frozen DB
`23ebdab5…` is a manifest reference only and was not re-opened here.

Status remains **PRELIMINARY_INCOMPLETE_DATA**.
`same_basis_claim_allowed=false`.

## E. Open limitations and deferred wording

See `open_limitations_and_deferred_notes_v1_30.md`. In short: non-8H
denominators stay inferred; unknown funding stays unknown (4×404, RVN 51001,
OL/ZK nulls); historical MMR / tick / intra-bar timing and live differences
are not lifted; no official schedule source; REST is parsed JSON.

Wording notes, confirmed by a **static recount** of the committed v1.23/v1.25
CSVs (not a generator re-run, not a ZIP re-parse): raw/snap set equality is
only after the same snap; zero rate conflicts only under float 1e-15; BARD
2025-09 `span_shorter` cause is unknown; input SHAs are identification only;
all 3,122 non-8H months have `raw_rows_nonzero_offset=0` in the CSV; with
the 6 special rows the nonstandard-gap total is 126, inferred 1H is 208→4
and blank is 106→302; the notes column changed 2,802 rows.

## This compilation

The public script `build_pinned_heads_evidence_v1_30_public.py` only hashes
git blobs, parses AST, and recounts the already-committed CSVs. It does not
talk to the network, does not load numpy or the runners, and does not write
host-absolute paths.
