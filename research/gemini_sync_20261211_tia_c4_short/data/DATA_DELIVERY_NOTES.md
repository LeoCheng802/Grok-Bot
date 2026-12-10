# Data Delivery & Schema Notes (`gemini/sync-20261211-tia-c4-short`)

## 1. `btc_usdt_swap_2022_2026.sqlite`
- **SHA256**: `2b4648b836b8ebcd1530b5943cd44e65ea02cd03a136d3fbda93018220fd8d7d`
- **Size**: `7,168,000` bytes (~6.84 MiB)
- **Data Source**: OKX `BTC-USDT-SWAP` historical K-lines (`confirm = 1`, closed bars) & settled funding rates.
- **Timestamp Convention**:
  - `candles_30m.ts`, `candles_4h.ts`, `candles_1d.ts`: **bar open timestamp** in UTC milliseconds (`INTEGER PRIMARY KEY`).
  - `funding_btc.ts_snapped`: settlement hour timestamp in UTC milliseconds (`INTEGER PRIMARY KEY`), snapped from `ts_raw`.
- **Tables & Exact Coverage**:
  - `candles_30m (ts, o, h, l, c, vol, vol_ccy, vol_quote, confirm)`: `87,433` rows, `2021-12-01 00:00 UTC` (`1638316800000`) ~ `2026-11-26 12:00 UTC` (`1795694400000`).
  - `candles_4h (ts, o, h, l, c, vol, vol_ccy, vol_quote, confirm)`: `12,028` rows, `2021-06-01 00:00 UTC` (`1622505600000`) ~ `2026-11-26 12:00 UTC` (`1795694400000`).
  - `candles_1d (ts, o, h, l, c, vol, vol_ccy, vol_quote, confirm)`: `2,522` rows, `2020-01-01 00:00 UTC` (`1577836800000`) ~ `2026-11-26 00:00 UTC` (`1795651200000`).
  - `funding_btc (ts_snapped, ts_raw, rate, source_ym)`: `5,430` rows, `2021-08-31 16:00 UTC` (`1630425600000`) ~ `2026-12-01 16:00 UTC` (`1796140800000`).

## 2. `npz_manifest_sha256.txt`
- **File Count**: `286` `.npz` files (`cache_v3`, excluding `USDC-USDT-SWAP`).
- **Manifest SHA256** (`sha256sum npz_manifest_sha256.txt`): `f07bcf9157c88526508b53cac2872a3b071ed7d21bd08218426b52b703f18491`.
- **Note on RVN (`RVN-USDT-SWAP`)**: Price series ends `2026-11-14 16:00 UTC`, funding ends `2026-10-31`, and `vol4h` has `0` rows for RVN (so `adv7 = 0` blocked all RVN trades). Survivorship-bias wording is corrected to: contains 1 symbol (`RVN`) that stopped trading during the window and produced 0 trades due to missing `vol4h`.

## 3. `funding_archive_full_1049539_v1_11_r5.sqlite` Schema & Snapping Audit
- **Table**: `funding_archive (inst_id, ts_snapped, ts_raw, rate, source_ym)` (`1,049,539` rows).
- **`rate` definition**: OKX historical **realized/settled funding rate** from monthly archive (`source_ym`), NOT a predicted rate.
- **`ts_snapped - ts_raw` audit**:
  - `900,699` rows: `ts_snapped == ts_raw` (exact hour).
  - `148,839` rows: `ts_snapped < ts_raw` (snapped **backward** by up to `-47,000 ms` where OKX logged settlement a few seconds past the hour, e.g., `:00:03`).
  - `1` row: `ts_snapped > ts_raw` (`+43,000 ms`).
  - Engine uses `searchsorted(fts, signal_ts, "left") - 1` (strictly `< signal_ts`), so even a 47-second settlement log delay at `signal_ts` is never read at `signal_ts`.
