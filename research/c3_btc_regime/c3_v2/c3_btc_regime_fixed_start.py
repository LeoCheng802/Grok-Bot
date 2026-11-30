#!/usr/bin/env python3
"""C3 BTC regime, fixed-start version (local v2 candidate). Stdlib only.

Separate new file. The frozen local-v1 file c3_btc_regime.py (29cfe127) is not
edited and is not imported here. Does not download. No historical run.

Contract followed (original research, single SMA200 seed / alpha 2/201):
  * Each fixed valid contiguous segment: bar 200 EMA = mean of its first 200
    closes; bars 1..199 have no EMA; bar 201+ ema = c*2/201 + prev*199/201.
    Full recursion from the segment start, never a sliding last-200 SMA.
  * Decision at bt uses p = floor(bt/H4)*H4 - H4 and earlier closed bars only.
  * Segment starts come from a FROZEN manifest, never from the first bar that
    happens to be supplied. Batch reads, comparison-span cropping and restarts
    therefore cannot move a segment start. If the supplied bars do not cover the
    manifest segment from its start through p, the decision is refused as
    input_truncated_vs_manifest; EMA is never silently re-seeded.
  * No manifest / unknown start -> frozen_manifest_missing (both legs blocked).
  * A hole is a manifest gap: new segment, re-warm 200 bars, no fill, no carry.
  * close > ema -> long only; close <= ema -> short only. New orders only.

Accepted timestamp range (explicit, no silent truncation):
  open_ms is an int, aligned to H4, MIN_OPEN_MS <= open_ms <= MAX_OPEN_MS,
  and inside one manifest segment. Anything else raises ValueError
  ("open_ms_out_of_supported_range" / "bar_outside_manifest").
  bt follows the same int rule; bt < MIN_OPEN_MS + H4 has no previous closed bar.
"""
from __future__ import annotations

import hashlib
import json

H4_MS = 14400000
EMA_LEN = 200
K = 2.0 / (EMA_LEN + 1.0)
REGIME_INST = "BTC-USDT-SWAP"
TIMEFRAME = "4H"
MIN_OPEN_MS = 0
MAX_OPEN_MS = 253402300799999 // H4_MS * H4_MS

ALLOW_LONG = "allow_long_new_only"
ALLOW_SHORT = "allow_short_new_only"
R_NO_MANIFEST = "frozen_manifest_missing"
R_NO_PREV = "no_previous_closed_4h"
R_P_BEFORE_START = "p_before_fixed_start"
R_P_IN_GAP = "btc_missing_or_gap"
R_TRUNCATED = "input_truncated_vs_manifest"
R_SEG_LT_200 = "segment_lt_200"


def _int(name, v):
    if type(v) is not int:
        raise TypeError(name + " must be int UTC ms")
    return v


def _check_open(o):
    o = _int("open_ms", o)
    if o % H4_MS != 0 or o < MIN_OPEN_MS or o > MAX_OPEN_MS:
        raise ValueError("open_ms_out_of_supported_range")
    return o


def load_manifest(runs):
    """runs: list of (start_open_ms, end_open_ms), sorted, at least one bar gap
    between runs. Returns tuple of (start, end). Raises on any violation.
    """
    if runs is None:
        return None
    out = []
    prev_end = None
    for item in runs:
        if len(item) != 2:
            raise ValueError("manifest run must be (start_open_ms, end_open_ms)")
        s, e = _check_open(item[0]), _check_open(item[1])
        if e < s:
            raise ValueError("manifest run end before start")
        if prev_end is not None and s <= prev_end + H4_MS:
            raise ValueError("manifest runs overlap, touch or are unsorted")
        out.append((s, e))
        prev_end = e
    if not out:
        raise ValueError("manifest has no runs")
    return tuple(out)


def manifest_sha256(manifest):
    raw = json.dumps([list(r) for r in manifest], separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def _run_of(manifest, o):
    for s, e in manifest:
        if s <= o <= e:
            return s, e
    return None


def closes_to_dict(bars, manifest):
    out = {}
    for item in bars:
        if len(item) != 2:
            raise ValueError("each bar must be (open_ms, close)")
        o = _check_open(item[0])
        c = item[1]
        if type(c) is bool or type(c) not in (int, float):
            raise TypeError("close must be a finite number")
        c = float(c)
        if c != c or c in (float("inf"), float("-inf")) or c <= 0.0:
            raise ValueError("close must be a finite positive number")
        if o in out:
            raise ValueError("duplicate 4H open_ms")
        if _run_of(manifest, o) is None:
            raise ValueError("bar_outside_manifest")
        out[o] = c
    return out


def last_closed_open(bt):
    bt = _int("bt", bt)
    if bt < MIN_OPEN_MS + H4_MS:
        return None
    return (bt // H4_MS) * H4_MS - H4_MS


def regime_at(bt, bars, runs):
    manifest = load_manifest(runs)
    p = last_closed_open(bt)
    base = {"bt": bt, "last_closed_4h_open": p, "close": None, "ema200": None,
            "segment_start_open_ms": None, "segment_bar_no": None,
            "manifest_sha256": None, "allow_long_new": False,
            "allow_short_new": False, "blocked_both": True}
    if manifest is None:
        return dict(base, reason=R_NO_MANIFEST)
    base["manifest_sha256"] = manifest_sha256(manifest)
    closes = closes_to_dict(bars, manifest)
    if p is None:
        return dict(base, reason=R_NO_PREV)
    if p < manifest[0][0]:
        return dict(base, reason=R_P_BEFORE_START)
    seg = _run_of(manifest, p)
    if seg is None:
        return dict(base, reason=R_P_IN_GAP)
    s = seg[0]
    n = (p - s) // H4_MS + 1
    base["segment_start_open_ms"] = s
    base["segment_bar_no"] = n
    need = [s + i * H4_MS for i in range(n)]
    if any(o not in closes for o in need):
        return dict(base, reason=R_TRUNCATED)
    base["close"] = closes[p]
    if n < EMA_LEN:
        return dict(base, reason=R_SEG_LT_200)
    series = [closes[o] for o in need]
    ema = sum(series[:EMA_LEN]) / float(EMA_LEN)
    for c in series[EMA_LEN:]:
        ema = c * K + ema * (1.0 - K)
    above = closes[p] > ema
    return dict(base, ema200=ema, allow_long_new=bool(above),
                allow_short_new=(not above), blocked_both=False,
                reason=ALLOW_LONG if above else ALLOW_SHORT)
