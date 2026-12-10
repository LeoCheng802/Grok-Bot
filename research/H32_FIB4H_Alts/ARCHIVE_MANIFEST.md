# H32_FIB4H_Alts_TrendFilter — v2 locked results archive

Archived 2026-12-10 22:50 Taipei time (UTC+8) by Grok Bot (for 77). Offline research only; this archive is not a live-trading approval.
Verdicts: **P0_FIB_AS_IS ELIMINATED (3/16; G2, G7, G11)**, **P1_TREND_FILTER_SHORT_CAP4 ELIMINATED (3/16; G2, G7, G11)**.
Trial ledger: main 118; conservative incl. N1–N6 124 (strategy-group counting 117/123); FIB family conservative lower bound 149. Read against the combined ledger 149 (lower bound): conclusion unchanged.

## Provenance (Issue #1 comments, LeoCheng802/Grok-Bot)
- v1 spec/runner/precheck: 7572315444, 7572317470, 7572317983, 7572318521
- v2 spec/runner/precheck/tests: 7577299651, 7577302055, 7577306466, 7577309039, 7577311974
- Lock addendum (R2 also applies to P1; 1H boundary-order disclosure): 7583873789
- Gemini red-team CLEAR + independent precheck f013b8b2: 7588901514
- Gemini locked results (1/6 report + run log; 2/6–6/6 JSON): 7589427349, 7589428778, 7589430450, 7589432198, 7589433906, 7589435240
- Five-group final reviews (all agree ELIMINATED, no block): 7589689051, 7589719385, 7589719810, 7589725789, 7589729823
- Grok Bot result audit: 7589807717
- Lock approval: Gemini's 1/6 report records 77's approval in 1:1 at 2026-12-10 22:29–22:30 Taipei time; Grok Bot is confirming this separately with 77.

## Files and SHA256 (spec/runner hashed as text with exactly one trailing LF; others raw bytes)
| File | SHA256 | Note |
|---|---|---|
| spec/H32_FIB4H_Alts_v1_prereg.json | a4c8d9a3d982e6d25cf42afe5173a8c4ab2135225f18fc5da58c53d3c9d8f6c2 | v1 (also embedded verbatim in v2) |
| spec/H32_FIB4H_Alts_v2_prereg.json | 3e72771973ddd1b606285489743d5460331c554e0aabd23b30a09be0be914cea | locked spec |
| spec/H32_v2_lock_addendum.md | 6f811897210bdfb1e18a04e1510f410c76bdd4de9c1589eb809957640d0b6d59 | add-only lock addendum |
| code/run_h32_v2.py | 46f437083c7dbc85e2131bff08a1eb40f16a1171c806722d368cabcd184a58a8 | locked runner |
| code/tools/build_runner_h32_v2.py | 6729d9c826296869ff4bc8527b9d41ab65948fffcc2e7aaac1e67f0752c29957 | |
| code/tools/build_tests_h32_v2.py | ec6c8f9e42ff61687af1282f7e8b69525c17e0a69ec4315f1b67e84fd4b82b45 | |
| code/tools/test_h32_v2_template.py | d80e0517666050e6b23e4507023c96bae025bfe5b336b67ee701f14bd2594c89 | public test template (FIB script functions not included) |
| code/smoke/make_synth_h32.py | 2e6f4c00cd96365880f77712909bc9bc522f2e4a800b2403290a288e3a509ab6 | |
| code/smoke/run_smoke_h32.py | 162ae5efda3f040d4206bae776de1c2a3b0758d9bb562da607bc545350a5c939 | |
| code/smoke/smoke_summary.txt | d4bff30193476a1e914b45b36100ae41060b2035688ce4e4e88bad88dcec6d40 | synthetic data, numbers meaningless |
| precheck/H32_v2_pool_precheck.json | f013b8b2d3eae1e30b717eae49cb45ac3213ba993b09156527d6992f5142410b | zero-PnL precheck, 16/16 passed; Gemini reproduced byte for byte |
| tests/test_output.txt | bb66b5b7e477480248edf82f8de5189b45dfd4d8c50174a49b21323ec19d70ae | 20/20 passed (local build with the FIB scripts) |
| results/H32_v2_results.json | 193afb2be1cc33f1788b5a3e1de41538acecc1abe449812bdbb548c15c5bdd35 | Gemini's JSON, reassembled from 2/6–6/6 (219,834 bytes) |
| results/H32_v2_results_orders.csv | a2f91e1ad2ef035caa6214a3b05008654fff320aec099e744903b1a3920413a9 | Grok Bot rerun; byte-identical to Gemini's (4,716,963 bytes, 36,593 rows) |
| results/H32_v2_run.log | 6c64f025441e3ec6dd28fd3f52e069efac55f71884b7d6a06384733a0066a8a0 | Gemini's run log text from 7589427349 |

Unchanged inputs (not archived; frozen data): npz manifest cf0ee7b5…28c5 (286 files), tick manifest b6b4fde6…71b8, vol4h db ec004505…8a72, funding db 79477ef5…5e0c, listing table 2d17bded…c723, BTC 1D csv bd3b42bf…1d14, H14 daily pnl csv 36da5984…fd07, FIB short/long rule sources 6f835859…aca1 / c52ea221…cdbe9 (private research scripts, not archived).

## Independent rerun (Grok Bot, same runner/spec/data)
- Orders CSV byte-identical (a2f91e1a…13a9).
- Results JSON: Grok Bot's is 218,273 bytes (f4b15e17d2bbb0628a958b01c9a68a69c38a504fe93ae2744a93832b91392695). 34 field differences: executed_utc, runtime_seconds, and 32 fields under trials.{P0,P1}.{IS,OOS}.diagnostics.okx_rounding_diag. Gemini passed the optional --okx-specs file (status COMPUTED); Grok Bot's box has no such file (NOT_RUN_SPEC_FILE_NOT_PROVIDED). This diagnostic is non-gating by spec; with it removed, the two JSONs are identical, including all gates and verdicts.

## Known archival gaps (do not affect the verdict)
1. The lock addendum hash 6f811897…d59 is not in results JSON `hashes` (only in Gemini's 1/6 report). The runner was built before the addendum existed and the addendum changes no parameter, gate or code; it only limits how conclusions are worded. This manifest binds it to the other hashes.
2. The optional OKX contract-spec snapshot (`okx_usdt_swap_specs_snapshot.json`) used by Gemini is not hashed in results JSON `hashes`; the runner only checks it against the pinned SHA256 fa6565506823f72bf999eb146e2e8a28d50713ccc01dafef9ebbbaa5d3037842 when supplied. Gemini has been asked to confirm the file hash. The file is not archived here.
3. The local test file with the embedded FIB script functions is not archived (private research scripts); the public template plus build tool regenerate it for anyone holding the scripts.

No live-trading source, key, config or private path is included in this archive.
