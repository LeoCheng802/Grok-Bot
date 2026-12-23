#!/usr/bin/env python3
"""
H56 (Trial #111) — Combined Cross-Batch BH-FDR (m=480) & Stopping-Gate Evaluator v1.0
Implements H56_ADDENDUM_v1_2.md:
  - Post-B2 Early-Stop Gate: if B1+B2 VAL pre-FDR pass == 0 -> FAIL_EARLY_STOP_B2_ZERO (skip B3)
  - Post-B3 Combined BH-FDR with m=480 (all IS-elim / non-selected / VAL N<30 variants enter as p=1.0)
  - Post-B3 Survivor Gate: if combined VAL + BH-FDR (q<=0.10) survivors < 3 -> FAIL_INSUFFICIENT_SURVIVORS_LT_3
Pure offline research script: LIVE_APPROVED = False, DRY_RUN_ONLY = True.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

LIVE_APPROVED = False
DRY_RUN_ONLY = True
SPEC_VERSION = "H56_ADDENDUM_v1_2"
TOTAL_M_VARIANTS = 480
FDR_Q_THRESHOLD = 0.10
MIN_SURVIVORS_FOR_HOLDOUT = 3


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_bh_fdr(p_values: List[float], m_total: int) -> List[float]:
    """
    Standard Benjamini-Hochberg adjusted q-values over total family size m_total.
    Unrepresented variants (m_total - len(p_values)) are implicitly p = 1.0.
    """
    n = len(p_values)
    assert m_total >= n, f"m_total ({m_total}) < len(p_values) ({n})"
    indexed = sorted(enumerate(p_values), key=lambda x: x[1])
    q_sorted = [1.0] * n
    running_min = 1.0
    for rank_1based in range(n, 0, -1):
        p = indexed[rank_1based - 1][1]
        q_raw = min(1.0, (p * m_total) / rank_1based)
        if q_raw < running_min:
            running_min = q_raw
        q_sorted[rank_1based - 1] = running_min
    out = [1.0] * n
    for pos, (orig_idx, _) in enumerate(indexed):
        out[orig_idx] = round(q_sorted[pos], 6)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="H56 Combined BH-FDR (m=480) & Stopping-Gate Evaluator")
    ap.add_argument("--dir", default=str(Path(__file__).resolve().parent))
    ap.add_argument("--batches", nargs="+", required=True, choices=["B1", "B2", "B3"])
    ap.add_argument("--out", default=None)
    ap.add_argument("--allow-overwrite", action="store_true")
    args = ap.parse_args()

    base = Path(args.dir)
    out_path = Path(args.out) if args.out else (base / "h56_combined_fdr_summary_v1.json")
    if out_path.exists() and not args.allow_overwrite:
        print(f"[C9 ERROR] Output exists: {out_path}. Use --allow-overwrite.", file=sys.stderr)
        return 2

    batch_data: Dict[str, Any] = {}
    batch_sha: Dict[str, str] = {}
    all_candidates: List[Dict[str, Any]] = []
    val_pre_fdr_pass_list: List[str] = []
    is_pass_list: List[str] = []
    eod_sensitivity_notes: List[Dict[str, Any]] = []

    for b in args.batches:
        fp = base / f"h56_{b.lower()}_results_v1.json"
        if not fp.exists():
            print(f"[ERROR] Missing batch result file: {fp}", file=sys.stderr)
            return 1
        batch_sha[b] = sha256_file(fp)
        d = json.loads(fp.read_text(encoding="utf-8"))
        batch_data[b] = d
        for sym, cinfo in d["coins"].items():
            sel = cinfo["is_selected_proto"]
            if sel is not None:
                is_pass_list.append(sym)
                val = cinfo["val"]
                raw_p = float(val["val_raw_p_for_combined_fdr"])
                pre_ok = bool(val["val_pre_fdr_pass"])
                if pre_ok:
                    val_pre_fdr_pass_list.append(sym)
                # EOD force-close sensitivity disclosure (1x worst-case SL slip = 25bp on 1.5x max lev = 0.0375% per EOD trade)
                eod_val = int(val["val_primary_1x"].get("eod_count", 0))
                if eod_val > 0:
                    eod_sensitivity_notes.append({
                        "batch": b,
                        "symbol": sym,
                        "val_eod_count": eod_val,
                        "max_possible_slip_impact_pct": round(eod_val * 0.0375, 4),
                    })
                all_candidates.append({
                    "batch": b,
                    "symbol": sym,
                    "selected_proto": sel,
                    "variant_id": cinfo["prototypes"][sel]["variant_id"],
                    "val_n": val["val_primary_1x"]["n"],
                    "val_1x_net_pct": val["val_primary_1x"]["net_pct"],
                    "val_1x_sharpe": val["val_primary_1x"]["sharpe"],
                    "val_1x_pf": val["val_primary_1x"]["pf"],
                    "val_1x_wr_pct": val["val_primary_1x"]["wr_pct"],
                    "val_1x_mdd30_pct": val["val_primary_1x"]["mdd30_pct"],
                    "val_2x_net_pct": val["val_primary_2x"]["net_pct"],
                    "val_raw_p": raw_p,
                    "val_pre_fdr_pass": pre_ok,
                })

    p_list = [c["val_raw_p"] for c in all_candidates]
    q_list = compute_bh_fdr(p_list, TOTAL_M_VARIANTS) if p_list else []
    survivors: List[Dict[str, Any]] = []
    for c, q in zip(all_candidates, q_list):
        c["bh_fdr_q_m480"] = q
        c["final_val_fdr_pass"] = bool(c["val_pre_fdr_pass"] and q <= FDR_Q_THRESHOLD)
        if c["final_val_fdr_pass"]:
            survivors.append(c)

    executed_batches = sorted(args.batches)
    tested_coins = sum(batch_data[b]["summary"]["total_coins"] for b in executed_batches)
    tested_variants = tested_coins * 5
    not_executed_batches = [b for b in ["B1", "B2", "B3"] if b not in executed_batches]

    # Stopping gates per H56_ADDENDUM_v1_2.md §1
    if executed_batches == ["B1", "B2"] and len(val_pre_fdr_pass_list) == 0:
        verdict = "FAIL_EARLY_STOP_B2_ZERO"
        next_action = "CLOSE_H56_PERMANENTLY_DO_NOT_RUN_B3"
    elif executed_batches == ["B1", "B2", "B3"] and len(survivors) < MIN_SURVIVORS_FOR_HOLDOUT:
        verdict = "FAIL_INSUFFICIENT_SURVIVORS_LT_3"
        next_action = "CLOSE_H56_PERMANENTLY_DO_NOT_RUN_HOLDOUT"
    elif executed_batches == ["B1", "B2", "B3"] and len(survivors) >= MIN_SURVIVORS_FOR_HOLDOUT:
        verdict = "PASS_VAL_FDR_PROCEED_TO_HOLDOUT"
        next_action = "RUN_HOLDOUT_2026_MTM_WITH_FROZEN_ROSTER"
    else:
        verdict = "IN_PROGRESS_PROCEED_NEXT_BATCH"
        next_action = f"RUN_{not_executed_batches[0]}" if not_executed_batches else "REVIEW"

    spec_v11 = base / "H56_PREREG_SPEC_v1_1.md"
    spec_v12 = base / "H56_ADDENDUM_v1_2.md"
    payload = {
        "meta": {
            "spec_version": SPEC_VERSION,
            "live_approved": LIVE_APPROVED,
            "dry_run_only": DRY_RUN_ONLY,
            "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            "executed_batches": executed_batches,
            "not_executed_batches": not_executed_batches,
            "tested_coins": tested_coins,
            "tested_variants": tested_variants,
            "not_executed_variants": TOTAL_M_VARIANTS - tested_variants,
            "bh_fdr_m_denominator": TOTAL_M_VARIANTS,
            "bh_fdr_q_threshold": FDR_Q_THRESHOLD,
            "input_sha256": {
                "combiner_script": sha256_file(Path(__file__).resolve()),
                "spec_v1_1": sha256_file(spec_v11) if spec_v11.exists() else None,
                "addendum_v1_2": sha256_file(spec_v12) if spec_v12.exists() else None,
                "batch_results": batch_sha,
            },
        },
        "verdict": verdict,
        "next_action": next_action,
        "counts": {
            "is_pass_coins": len(is_pass_list),
            "val_pre_fdr_pass_coins": len(val_pre_fdr_pass_list),
            "final_val_fdr_survivors": len(survivors),
        },
        "survivors": survivors,
        "all_is_passing_candidates": all_candidates,
        "eod_force_close_sensitivity": eod_sensitivity_notes,
    }

    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"[H56 COMBINER] batches={executed_batches} | IS_pass={len(is_pass_list)}/{tested_coins} | "
        f"VAL_pre_FDR={len(val_pre_fdr_pass_list)} | FDR_q<=0.10(m=480)={len(survivors)} | verdict={verdict}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
