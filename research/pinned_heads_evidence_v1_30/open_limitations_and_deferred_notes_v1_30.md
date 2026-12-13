# Open limitations, and deferred v1.26 / 復盤 v1.25 notes (text only)

This page is text only. The funding generators were not re-run. The official
ZIPs and REST files were not re-parsed. Suites were not re-run. Private
snapshot contents are not published.

## Open limitations (still in force)

- Result status cited by ChatGPT v1.30 remains **PRELIMINARY_INCOMPLETE_DATA**.
  A complete entry point being executable is not complete net performance, not
  OOS, and not live approval.
- `same_basis_claim_allowed` remains **false** in the public runner. Source
  hashes / versions stay `RECORDED_FORMAT_CHECKED_NOT_VERIFIED` (format check
  and recording only). ChatGPT v1.29/v1.30 describe additional private
  source-equivalence evidence; that evidence is not in the public repo and is
  not a public same-basis claim.
- Non-8H settlement denominators are still inferred only. No official
  settlement-schedule source has been used.
- Unknown funding remains unknown: no zero-fill, no interpolation. Four months
  are `404_reason_unknown` (CC-USDT-SWAP 2025-10, INJ-USDT-SWAP 2023-11,
  MEGA-USDT-SWAP 2026-04, ORDER-USDT-SWAP 2025-09). RVN-USDT-SWAP 2026-11 stays
  `pending_check` / `rest_51001_instrument_not_listed` (saved 51001 response,
  zero data rows). OL 2025-10 and ZK 2024-06 have official null/None rate rows.
- Historical MMR, tick, and intra-bar timing, and live-versus-model booking
  differences, are not lifted. The model books realised net (fee + booked
  funding) at the exit bar; live books realised PnL at the event time (v1.21
  wording, retained).
- The frozen funding DB is not committed on PR #8; it only matches the
  b3b/b3c manifest references (`23ebdab5…`). Equal row counts do not mean
  equal to other versions.
- 2026-11 REST files are parsed JSON, not original HTTP bytes.
- C1 / C2 remain registered, not executed. C3 remains unevaluable (no
  BTC-USDT-SWAP in the cache; no expansion of the fetch). This integration
  does not make those candidates valid.
- FIB-4H-LONG-V3 remains **NO-GO**. `live_approved` remains **false**.
  PR #7 and PR #8 stay draft: no merge, no deploy, no live trading, no live
  risk-control changes.

## Deferred v1.26 wording items (ChatGPT #7240000257) and 復盤 v1.25 notes (#7239719490)

Accepted here as wording corrections, without a new funding re-run.

1. **Raw/snap set equality is only after the same snap.** In the v1.25
   generator, `raw_to_snap_set_equal` compares `{snap(t) for t in raw_times}`
   with `snap_times`, not `raw_times` with `snap_times`. The statement “0
   months where the raw and snap time sets differ” means only that the raw
   set is consistent **after the same snap transform**. It is not a claim that
   the original timestamps are identical. The 95,471 non-zero offsets and
   “identical raw set” are different ideas. Equal crossing counts are also
   separate from exact timestamp equality. This compilation confirmed the
   comparison in the committed generator source (`snap(t) for t in raw_times`
   is present) and did not re-parse the ZIPs.

2. **Zero rate conflicts only under float 1e-15.** In-file and cross-file
   different-rate checks in the v1.25 generator use float and count a
   conflict only when the absolute difference is `> 1e-15`. A zero-conflict
   figure can be claimed only under that tolerance, not as Decimal exact
   equality. The committed generator source contains that `1e-15` test.
   Decimal exact comparison is not claimed and was not added here.

3. **BARD 2025-09 `span_shorter` cause is unknown.** The classification
   `not_determinable_span_shorter_than_month` with observed 2H is accepted.
   First and last observation points alone do not prove a mid-month listing.
   No saved official listing source was used, so the cause is **unknown**.
   The earlier “listed mid-month” wording is withdrawn as a causal claim.

4. **Input SHAs are identification only.** Size/SHA-256 values identify the
   files that were read. They are not per-file expected-manifest acceptance
   of every official source, and they are not a full-period rate-completeness
   claim. Official schedules were not used; REST is parsed JSON; the four 404
   months and the other gaps remain unknown.

5. **Offsets in the non-8H unknown table are zero.** 復盤 #7239719490 reported
   that all 95,471 non-zero offsets fall in 8H months, so raw = snap = 6,109
   on the non-8H months is the expected result of a zero-offset subset, not
   an independent finding that offsets existed but the two bases still
   agreed. This compilation did not re-parse the 7,246 ZIPs. It did confirm,
   by a static recount of the committed v1.25 CSV, that every one of the
   3,122 non-8H months has `raw_rows_nonzero_offset=0`.

6. **Denominators: 3,122 vs 3,128 rows.** “125 months” with a gap outside
   1H/4H/8H is the 3,122 non-8H-month basis. Including the six special rows
   (3,128) the total is **126**, because ZK-USDT-SWAP 2024-06
   (`known_gap_official_rate_null`) has observed `8H+304H`. Likewise
   inferred 1H 207→4 and blank 101→296 are the 3,122 basis; on 3,128 rows
   the figures are **208→4** and **106→302**. A static recount of the
   committed CSVs in this compilation reproduces those counts
   (`v1_25_wording_recount_v1_30.json`).

7. **The notes column changed 2,802 rows.** The 204-row change list in the
   v1.25 delivery counts non-notes fields only (`inferred_interval` 204,
   `denominator_status` 8, `inferred_expected_count` 7). The notes text
   also changed on 2,802 rows (snap-basis wording, constant terminology, 2H
   explanation). The static recount reproduces 2,802.

8. **3H/6H grid-phase limit (復盤 observation, not a real-data hit).** The
   v1.25 expected grid assumes timestamps aligned to the UTC epoch; an
   unaligned 3H or 6H grid can be classified as `span_shorter`. Saved real
   data in this batch only show 2H, 132H and (on the ZK special row) 304H,
   so this did not change the batch classification. Not expanded here.

9. **v1.25 Issue #1 first-line clock typo** remains as already noted in the
   PR #8 index #7239636514: the header said 21:03 Taipei, GitHub
   `created_at` is 13:01:27Z (21:01 Taipei). Not edited.
