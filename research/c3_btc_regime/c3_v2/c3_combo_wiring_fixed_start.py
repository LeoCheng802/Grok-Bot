#!/usr/bin/env python3
"""C3 combo new-order gate on the fixed-start module (local v2 candidate).
Separate new file; c3_combo_wiring.py (888ff457) is not edited.
Does not read or write pos/pend. cb without "c3" -> False (original path).
cb["c3"] = {"bars": [...], "manifest_runs": [...] or None}. Missing
manifest_runs blocks both legs as frozen_manifest_missing and is counted.
"""
from __future__ import annotations

import c3_btc_regime_fixed_start as c3f

LEG_LONG = 0
LEG_SHORT = 1
GAP_RULE = "no_fill_block_both_rewarm_200_from_manifest_segment_start"
C3_BLOCK_REASON = "c3_regime_block_new"


def combo_gate_c3_block(cb, li, t30):
    if type(li) is not int or li not in (LEG_LONG, LEG_SHORT):
        raise TypeError("li must be 0 (long) or 1 (short)")
    if type(t30) is not int:
        raise TypeError("t30 must be int UTC ms")
    if cb is None or "c3" not in cb:
        return False
    ctx = cb["c3"]
    if type(ctx) is not dict or "bars" not in ctx:
        raise ValueError("cb['c3'] must be a dict with bars")
    r = c3f.regime_at(t30, ctx["bars"], ctx.get("manifest_runs"))
    if r["blocked_both"]:
        allow = False
    elif li == LEG_LONG:
        allow = bool(r["allow_long_new"])
    else:
        allow = bool(r["allow_short_new"])
    if allow:
        return False
    why = r["reason"]
    counts = ctx.setdefault("counts", {})
    key = why if r["blocked_both"] else C3_BLOCK_REASON + ":" + why
    counts[key] = counts.get(key, 0) + 1
    ctx.setdefault("events", []).append({
        "t30": t30, "leg": li, "reason": why, "blocked_both": r["blocked_both"],
        "last_closed_4h_open": r["last_closed_4h_open"], "close": r["close"],
        "ema200": r["ema200"], "segment_start_open_ms": r["segment_start_open_ms"],
        "segment_bar_no": r["segment_bar_no"], "manifest_sha256": r["manifest_sha256"],
    })
    return True
