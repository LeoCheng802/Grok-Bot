"""Smoke runner: run the H32 v2 runner on SYNTHETIC data by overriding ONLY the data-input hashes/counts and the listing-table
expectation (recomputed from the synthetic vol4h by the same rule). The spec hash check (POSIX convention) is NOT overridden.
Output numbers are meaningless (synthetic, not market data)."""
import importlib.util, json, hashlib, sys, sqlite3, datetime as dt
from pathlib import Path
RUN = Path(__file__).resolve().parent.parent / "run_h32_v2.py"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load():
    spec = importlib.util.spec_from_file_location("h32", RUN)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def patch_synth(m, root):
    root = Path(root); meta = json.load(open(root / "synth_meta.json"))
    m.EXPECTED_NPZ_MANIFEST_SHA256 = sha(root / "ex_usdc_286/ex_usdc_286_npz_manifest_v1.json")
    m.EXPECTED_TICK_MANIFEST_SHA256 = sha(root / "ex_usdc_286/cache_v3_manifest.json")
    m.EXPECTED_VOL4H_DB_SHA256 = sha(root / "ex_usdc_286_4h_volccyquote.sqlite")
    m.EXPECTED_FUNDING_DB_SHA256 = sha(root / "funding_db/funding_archive_full_1049539_v1_11_r5.sqlite")
    m.EXPECTED_H14_CSV_SHA256 = sha(root / "h14_synth.csv")
    m.EXPECTED_BTC_1D_CSV_SHA256 = sha(root / "btc_1d_synth.csv")
    m.EXPECTED_NPZ_COUNT = meta["npz"]; m.EXPECTED_FUNDING_ROWS = meta["funding_rows"]; m.EXPECTED_FUNDING_COINS = meta["funding_coins"]
    con = sqlite3.connect(root / "ex_usdc_286_4h_volccyquote.sqlite")
    first = {k: int(t) for k, t in con.execute("SELECT inst_id, MIN(ts) FROM vol4h GROUP BY inst_id")}
    con.close()
    cut = int(dt.datetime(2023, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
    new = sorted(k for k, t in first.items() if t >= cut)
    m.EXPECTED_NEW_LISTING_COUNT = len(new); m.EXPECTED_MATURE_COUNT = len(first) - len(new)
    m.EXPECTED_NEW_LISTING_TABLE_SHA256 = hashlib.sha256("".join(f"{k}|{first[k]}\n" for k in new).encode()).hexdigest()
if __name__ == "__main__":
    root = Path(sys.argv[1]); out = Path(sys.argv[2]); extra = sys.argv[3:]
    m = load(); patch_synth(m, root)
    res = m.main(["--data-root", str(root), "--h14-csv", str(root / "h14_synth.csv"), "--btc-1d-csv", str(root / "btc_1d_synth.csv"), "--out", str(out)] + extra)
    print("SMOKE_OK", res.get("verdicts", res.get("mode")), res.get("gates_passed"), res.get("runtime_seconds"))
