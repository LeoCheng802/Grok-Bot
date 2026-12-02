#!/usr/bin/env python3
"""H14 Per-Coin Pre-Backtest Data Integrity Audit Script (v1.1)"""
import argparse
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List
import numpy as np

IS_START = int(datetime(2023, 1, 1, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
IS_END   = int(datetime(2024, 6, 30, 23, 59, 59, tzinfo=timezone.utc).timestamp() * 1000)
OOS_END  = int(datetime(2026, 11, 26, 23, 59, 59, tzinfo=timezone.utc).timestamp() * 1000)
DAY_MS = 86_400_000
H1_MS = 3_600_000
M30_MS = 1_800_000
H4_MS = 14_400_000
H8_MS = 28_800_000


def audit_funding_segmented(ts_list: List[int], win_start: int, win_end: int) -> Dict[str, Any]:
    in_win = [t for t in ts_list if win_start <= t <= win_end]
    if len(in_win) < 2:
        return {"rows": len(in_win), "expected_seg": 0, "missing_seg": 0, "gap_rate_pct": 100.0, "interval_switches": 0, "min_ts": in_win[0] if in_win else None, "max_ts": in_win[-1] if in_win else None}
    valid_ivs = (H1_MS, 2 * H1_MS, H4_MS, H8_MS)
    diffs = [in_win[i] - in_win[i - 1] for i in range(1, len(in_win))]
    cur_iv = min(valid_ivs, key=lambda v: abs(v - diffs[0]))
    switches = 0
    missing = 0
    for d in diffs:
        if d in valid_ivs:
            if d != cur_iv:
                switches += 1
                cur_iv = d
        elif d > cur_iv:
            missing += ((d // cur_iv) - 1) if (d % cur_iv) == 0 else max(1, int(round(d / cur_iv)) - 1)
    head_gap = max(0, (in_win[0] - win_start) // H8_MS) if in_win[0] > win_start + H8_MS else 0
    tail_gap = max(0, (win_end - in_win[-1]) // H8_MS) if win_end > in_win[-1] + H8_MS else 0
    total_missing = missing + head_gap + tail_gap
    expected = len(in_win) + total_missing
    return {
        "rows": len(in_win), "expected_seg": int(expected), "missing_seg": int(total_missing),
        "head_gap_events": int(head_gap), "tail_gap_events": int(tail_gap),
        "gap_rate_pct": round(100.0 * total_missing / expected, 4) if expected > 0 else 100.0,
        "interval_switches": int(switches), "min_ts": int(in_win[0]), "max_ts": int(in_win[-1]),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="H14 v1.1 Pre-Backtest 42-Symbol Data Integrity Audit (Read-Only)")
    parser.add_argument("--universe-file", type=Path, default=Path(__file__).resolve().parent / "h14_qualified_universe_v1.json")
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument("--funding-db", type=Path, required=True)
    parser.add_argument("--vol-db", type=Path, required=True)
    parser.add_argument("--out-json", type=Path, default=None)
    args = parser.parse_args()

    u = json.loads(args.universe_file.read_text(encoding="utf-8"))
    fconn = sqlite3.connect(f"file:{args.funding_db}?mode=ro", uri=True)
    vconn = sqlite3.connect(f"file:{args.vol_db}?mode=ro", uri=True)
    results = []
    pass_ready = skip_short = skip_gap = 0
    try:
        for s in u["symbols"]:
            inst = s["inst_id"]
            npz_p = args.cache_dir / f"{inst}.npz"
            if not npz_p.is_file():
                results.append({"coin_code": s["coin_code"], "base": s["base"], "inst_id": inst, "status": "SKIP_NO_NPZ"})
                skip_gap += 1
                continue
            z = np.load(npz_p, allow_pickle=True)
            ts30 = z["ts30"]
            eff_start = max(IS_START, int(s["list_time_ms"]) + 60 * DAY_MS)
            is_avail_days = round(max(0.0, (IS_END - eff_start) / float(DAY_MS)), 1)
            w30 = ts30[(ts30 >= eff_start) & (ts30 <= OOS_END)]
            miss30 = int(np.sum((np.diff(w30) // M30_MS) - 1)) if len(w30) > 1 else 999999
            frows = [int(r[0]) for r in fconn.execute("SELECT ts_snapped FROM funding_archive WHERE inst_id = ? ORDER BY ts_snapped ASC", (inst,)).fetchall()]
            faud = audit_funding_segmented(frows, eff_start, OOS_END)
            v_cnt = vconn.execute("SELECT COUNT(*) FROM vol4h WHERE inst_id = ? AND ts >= ? AND ts <= ?", (inst, eff_start, OOS_END)).fetchone()[0]
            if is_avail_days < 365.0:
                status = "SKIP_SHORT_IS"
                skip_short += 1
            elif miss30 > 0 or faud["gap_rate_pct"] > 1.0:
                status = "SKIP_DATA_GAP"
                skip_gap += 1
            else:
                status = "PASS_READY"
                pass_ready += 1
            results.append({
                "coin_code": s["coin_code"], "base": s["base"], "inst_id": inst, "status": status,
                "is_avail_days": is_avail_days, "bars_30m": int(len(w30)), "missing_30m": miss30,
                "funding_audit": faud, "vol4h_rows": int(v_cnt),
            })
    finally:
        fconn.close()
        vconn.close()
    payload = {"summary": {"total_42": len(results), "pass_ready": pass_ready, "skip_short_is": skip_short, "skip_data_gap": skip_gap}, "results": results}
    if args.out_json:
        args.out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(payload["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
