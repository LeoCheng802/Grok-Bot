# BACKTEST-READINESS-01 v1.30 (pinned heads, dependencies, commands, evidence)

New folder `research/pinned_heads_evidence_v1_30/` on the PR #8 branch.
PR #7 was not modified. v1.23 and v1.25 funding files are unchanged.
Offline only: no suite re-run, no refetch, no backtest, no performance
numbers, no private snapshot contents.

## What this batch adds

- A register of pinned heads: PR #7 `2d8390a0` (parent `0b81ae8b`) and
  PR #8 `71ebc39d` (parent `3280b7a6`), both open drafts, with key file
  paths, sizes and SHA-256 independently re-hashed from git blobs.
- A finding that the accepted runner lives only on PR #7. PR #8 has a
  partial older `long_struct_01` tree (37 files only on PR #7; 3 common
  files differ). Published PR #7 SHA-256 values: **0 mismatches**.
- A static AST dependency list, and an explicit list of what is not
  pinned, including the ChatGPT v1.30 local Python 3.12.14 / NumPy 2.3.5
  measurement (not a pin, not full-OS certification, and not equal to
  `requirements.txt` 3.13.5 / numpy 2.5.5). `pandas` is pinned but unused
  by the scanned scripts.
- Documented reproducible commands copied from the repo (PYTHONPATH,
  COMBO_BASELINE_RUNNER_PATH, main-comparison flags), marked as documented
  and not re-run here.
- An evidence index of Issue #1 / PR comment IDs and cited SHAs, each with
  a claim scope (ChatGPT local measurement vs static acceptance vs team
  self-report; synthetic vs real; not full-OS certification).
- Open limitations (non-8H denominators, unknown funding, historical
  MMR/tick/intrabar timing, live differences, 4×404, RVN 51001, OL/ZK
  nulls), status PRELIMINARY_INCOMPLETE_DATA, same_basis_claim_allowed=false.
- Text-only resolution of the deferred v1.26 wording items and 復盤 v1.25
  notes, with a static CSV recount (notes 2,802; 3,128-row totals 126,
  208→4, 106→302; non-8H CSV offsets all zero). No funding re-run.

FIB-4H-LONG-V3 remains NO-GO; live_approved remains false.
