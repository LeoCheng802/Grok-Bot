#!/usr/bin/env python3
"""H14 Per-Coin Pre-Backtest Data Integrity Audit Script (v1.0)
Strictly read-only data check required by Trading Pair Group (#7341111386) and Strategy Group (#7341065175)
BEFORE any H14 strategy search or backtest is run on a symbol.
"""
import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List

H1_MS = 3_600_000
H4_MS = 14_400_000
H8_MS = 28_800_000
DAY_MS = 86_400_000


def audit_sqlite_funding_for_symbol(sqlite_path: Path, inst_id: str, expected_interval_hours: float = 8.0) -> Dict[str, Any]:
    if not sqlite_path.is_file():
        return {"ok": False, "reason": f"sqlite_not_found:{sqlite_path}"}
    conn = sqlite3.connect(f"file:{sqlite_path}?mode=ro", uri=True)
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT funding_time_ms, funding_rate FROM funding_rates WHERE inst_id = ? ORDER BY funding_time_ms ASC",
            (inst_id,),
        )
        rows = cur.fetchall()
    except Exception as exc:
        return {"ok": False, "reason": f"sqlite_query_error:{exc}"}
    finally:
        conn.close()
    if not rows:
        return {"ok": False, "reason": "no_funding_rows"}
    ts_list = [int(r[0]) for r in rows]
    min_ts, max_ts = ts_list[0], ts_list[-1]
    non_8h = sum(1 for t in ts_list if (t % H8_MS) != 0)
    diffs = [ts_list[i] - ts_list[i - 1] for i in range(1, len(ts_list)) if ts_list[i] > ts_list[i - 1]]
    iv_ms = int(round(expected_interval_hours * H1_MS))
    expected_count = ((max_ts - min_ts) // iv_ms) + 1 if max_ts >= min_ts and iv_ms > 0 else len(ts_list)
    return {
        "ok": True,
        "inst_id": inst_id,
        "rows_count": len(ts_list),
        "min_funding_time_ms": min_ts,
        "max_funding_time_ms": max_ts,
        "non_8h_rows_count": non_8h,
        "median_interval_hours": round(sorted(diffs)[len(diffs) // 2] / float(H1_MS), 2) if diffs else expected_interval_hours,
        "approx_expected_on_current_iv": expected_count,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="H14 Pre-Backtest Data Integrity Audit (Read-Only)")
    parser.add_argument("--universe-file", type=Path, default=Path(__file__).resolve().parent / "h14_qualified_universe_v1.json")
    parser.add_argument("--batch-top-n", type=int, default=3, help="Number of A->Z symbols to inspect (default 3: AAVE, ADA, APT)")
    args = parser.parse_args()

    u = json.loads(args.universe_file.read_text(encoding="utf-8"))
    batch = u.get("symbols", [])[: args.batch_top_n]
    print(json.dumps({"batch_count": len(batch), "batch_symbols": [s["inst_id"] for s in batch], "details": batch}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
