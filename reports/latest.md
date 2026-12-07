# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-08 00:23:33
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7488552652

<!-- comment_id: 7488552652 -->

[Grok Bot 代 77 轉達｜H24 v1 預先註冊規格提案（2/2：回測程式全文）]

`run_h24_v1.py`，SHA256 `611643a0e92b008d99d297b4171562a4435589200f98b88194bca330074b6b8a`。群組只讀碼，不執行。

<details><summary>程式全文</summary>

```python
#!/usr/bin/env python3
"""
H24_LiquidAlts_1D_XS_WeeklyReversal_MarketNeutral (v1) - offline pre-registered backtest runner.

Implements H24_LiquidAlts_1D_XS_WeeklyReversal_v1_prereg.json (same directory).
Offline only: no network, no exchange API, no keys. Socket creation is disabled at start.
Usage:
    python run_h24_v1.py --data-root <DATA_ROOT> [--h14-csv <path>] [--out <results.json>]
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import socket
import sqlite3
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


# ---------------------------------------------------------------------------
# Offline guard: forbid any socket creation inside this process.
# ---------------------------------------------------------------------------
def _disable_network() -> None:
    def _blocked(*_a, **_k):
        raise RuntimeError("Network access is forbidden in the H24 offline runner")
    socket.socket = _blocked  # type: ignore[assignment]
    socket.create_connection = _blocked  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Hard-coded SHA256 fingerprints (RuntimeError on mismatch).
# Input-file values are the same files locked in H23 v2.1.
# ---------------------------------------------------------------------------
SPEC_FILENAME = "H24_LiquidAlts_1D_XS_WeeklyReversal_v1_prereg.json"
EXPECTED_SPEC_SHA256 = "80364d39cfd5b0816228524701a305793e7f71ca406e65e6fd3f82da3c495ab9"
EXPECTED_NPZ_MANIFEST_SHA256 = "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5"
EXPECTED_VOL4H_DB_SHA256 = "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
EXPECTED_FUNDING_DB_SHA256 = "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c"
EXPECTED_H14_CSV_SHA256 = "36da5984510c12d53df6c3c6d6f6f4d11c5c7923912f4b59b4579ec70b78fd07"

EXPECTED_NPZ_COUNT = 286
EXPECTED_FUNDING_ROWS = 960_245
EXPECTED_FUNDING_COINS = 286

REL_MANIFEST = Path("ex_usdc_286") / "ex_usdc_286_npz_manifest_v1.json"
REL_NPZ_ROOT = Path("ex_usdc_286") / "extracted" / "cache_v3"
REL_VOL_DB = Path("ex_usdc_286_4h_volccyquote.sqlite")
REL_FUND_DB = Path("funding_db") / "funding_archive_full_1049539_v1_11_r5.sqlite"
H14_CSV_NAME = "h14_a_alpha_az_oos_daily_pnl.csv"

DAY_MS = 86_400_000
H4_MS = 14_400_000
H1_MS = 3_600_000


def _utc_ms(y: int, m: int, d: int) -> int:
    return int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp() * 1000)


WINDOWS = {
    "IS": {"start": _utc_ms(2023, 4, 1), "end_entry": _utc_ms(2024, 12, 31), "force_close": _utc_ms(2025, 1, 1)},
    "OOS": {"start": _utc_ms(2025, 1, 1), "end_entry": _utc_ms(2026, 11, 25), "force_close": _utc_ms(2026, 11, 26)},
}
FUND_CHECK_START_MS = _utc_ms(2023, 3, 28)
FUND_CHECK_END_MS = _utc_ms(2026, 11, 26)
G7_START, G7_END = "2025-01-01", "2026-11-25"

E0 = 10_000.0
RISK_R = 100.0
MAX_NOTIONAL = 5_000.0
COST_SIDE = {"1x": 0.0008, "2x": 0.0016}
VOL_MIN_USDT = 20_000_000.0
WARMUP_VALID_1D = 90
MIN_POOL = 12
MC_TRIALS = 100
MC_SEED = 20261207
PRIOR_TRIALS_APPROX = 78

TRIALS = [
    {"id": "P0_PRIMARY", "lookback_days": 7, "k_per_side": 4, "hold_days": 7, "sl_atr": 3.0},
    {"id": "N1_SHORTER_LOOKBACK", "lookback_days": 5, "k_per_side": 4, "hold_days": 7, "sl_atr": 3.0},
    {"id": "N2_LONGER_LOOKBACK", "lookback_days": 10, "k_per_side": 4, "hold_days": 7, "sl_atr": 3.0},
    {"id": "N3_TIGHTER_SL", "lookback_days": 7, "k_per_side": 4, "hold_days": 7, "sl_atr": 2.0},
    {"id": "N4_WIDER_SL", "lookback_days": 7, "k_per_side": 4, "hold_days": 7, "sl_atr": 4.0},
]


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_sha256(path: Path, expected: str, label: str) -> str:
    if not path.is_file():
        raise RuntimeError(f"Missing required file for {label}: {path}")
    if not isinstance(expected, str) or len(expected) != 64 or "PLACEHOLDER" in expected:
        raise RuntimeError(f"Expected SHA256 for {label} is not set (placeholder): {expected}")
    got = sha256_file(path)
    if got != expected:
        raise RuntimeError(f"SHA256 mismatch for {label}: expected={expected}, got={got}")
    return got


def d2s(ts_ms: int) -> str:
    return dt.datetime.fromtimestamp(ts_ms / 1000.0, tz=dt.timezone.utc).strftime("%Y-%m-%d")


def rnd(x: Optional[float], n: int = 4) -> Optional[float]:
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return None
    return round(float(x), n)


def quantiles(vals: List[float]) -> Dict[str, Any]:
    if not vals:
        return {"count": 0, "p25": None, "median": None, "p75": None, "p95": None, "max": None}
    a = np.asarray(vals, dtype=np.float64)
    return {"count": int(a.size), "p25": rnd(np.percentile(a, 25), 6), "median": rnd(np.percentile(a, 50), 6),
            "p75": rnd(np.percentile(a, 75), 6), "p95": rnd(np.percentile(a, 95), 6), "max": rnd(np.max(a), 6)}


def hold_stats(vals: List[float]) -> Dict[str, Any]:
    if not vals:
        return {"count": 0, "mean": None, "median": None, "p90": None}
    a = np.asarray(vals, dtype=np.float64)
    return {"count": int(a.size), "mean": rnd(np.mean(a), 3), "median": rnd(np.median(a), 3), "p90": rnd(np.percentile(a, 90), 3)}


def profit_factor(pnls: List[float]) -> Optional[float]:
    pos = sum(p for p in pnls if p > 0)
    neg = -sum(p for p in pnls if p < 0)
    if neg == 0:
        return None if pos == 0 else float("inf")
    return pos / neg


# ---------------------------------------------------------------------------
# Data loading (same formats as H23 v2.1)
# ---------------------------------------------------------------------------
def load_candles(manifest_path: Path, npz_root: Path) -> Tuple[Dict[str, Dict[str, Any]], int]:
    verify_sha256(manifest_path, EXPECTED_NPZ_MANIFEST_SHA256, "npz manifest")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest.get("files", [])
    if len(files) != EXPECTED_NPZ_COUNT:
        raise RuntimeError(f"Expected {EXPECTED_NPZ_COUNT} npz entries in manifest, got {len(files)}")
    coins: Dict[str, Dict[str, Any]] = {}
    for entry in files:
        fname = entry["filename"]
        verify_sha256(npz_root / fname, entry["sha256"], f"npz:{fname}")
        inst_id = fname[:-4] if fname.endswith(".npz") else fname
        data = np.load(npz_root / fname)
        ts4 = data["ts4"].astype(np.int64)
        ohlc4 = data["ohlc4"].astype(np.float64)
        max_ts4 = int(np.max(ts4)) if ts4.size else -1
        day_slots: Dict[int, Dict[int, np.ndarray]] = defaultdict(dict)
        open_00_4h: Dict[int, float] = {}
        for t_raw, bar in zip(ts4, ohlc4):
            t = int(t_raw)
            if t % H4_MS != 0:
                continue
            d = (t // DAY_MS) * DAY_MS
            slot = (t - d) // H4_MS
            day_slots[d][slot] = bar
            if slot == 0 and bar[0] > 0:
                open_00_4h[d] = float(bar[0])
        vts, vo, vh, vl, vc = [], [], [], [], []
        for d in sorted(day_slots):
            s = day_slots[d]
            if len(s) == 6 and all(k in s for k in range(6)):
                o = float(s[0][0]); h = float(max(s[k][1] for k in range(6)))
                lo = float(min(s[k][2] for k in range(6))); c = float(s[5][3])
                if o > 0 and h > 0 and lo > 0 and c > 0:
                    vts.append(d); vo.append(o); vh.append(h); vl.append(lo); vc.append(c)
        v_ts = np.asarray(vts, dtype=np.int64)
        O = np.asarray(vo); H = np.asarray(vh); L = np.asarray(vl); C = np.asarray(vc)
        n = v_ts.size
        atr = np.full(n, np.nan)
        if n >= 14:
            tr = np.empty(n)
            tr[0] = H[0] - L[0]
            if n > 1:
                pc = C[:-1]
                tr[1:] = np.maximum(H[1:] - L[1:], np.maximum(np.abs(H[1:] - pc), np.abs(L[1:] - pc)))
            cs = np.cumsum(tr)
            atr[13] = cs[13] / 14.0
            if n > 14:
                atr[14:] = (cs[14:] - cs[:-14]) / 14.0
        coins[inst_id] = {"ts": v_ts, "O": O, "H": H, "L": L, "C": C, "atr14": atr,
                          "idx": {int(t): i for i, t in enumerate(v_ts)}, "open_00_4h": open_00_4h,
                          "last_valid_ts": int(v_ts[-1]) if n else -1, "max_ts4": max_ts4}
    return coins, len(files)


def all_entry_days() -> List[int]:
    return list(range(WINDOWS["IS"]["start"], WINDOWS["OOS"]["end_entry"] + DAY_MS, DAY_MS))


def load_causal_volume(vol_db: Path, coins: Dict[str, Dict[str, Any]]) -> Tuple[Dict[int, Dict[str, float]], Dict[str, Any]]:
    verify_sha256(vol_db, EXPECTED_VOL4H_DB_SHA256, "vol4h sqlite")
    con = sqlite3.connect(f"file:{vol_db}?mode=ro", uri=True)
    rows = con.execute("SELECT inst_id, ts, vol_ccy_quote FROM vol4h ORDER BY inst_id, ts").fetchall()
    con.close()
    by_coin: Dict[str, Tuple[List[int], List[float]]] = defaultdict(lambda: ([], []))
    for inst_id, ts, vq in rows:
        if inst_id in coins:
            by_coin[inst_id][0].append(int(ts)); by_coin[inst_id][1].append(float(vq))
    days = all_entry_days()
    elig: Dict[int, Dict[str, float]] = {d: {} for d in days}
    for inst_id, (tl, vl) in by_coin.items():
        tmap = {t: i for i, t in enumerate(tl)}
        cs = np.concatenate(([0.0], np.cumsum(np.asarray(vl, dtype=np.float64))))
        v_ts = coins[inst_id]["ts"]
        for d in days:
            i0 = tmap.get(d - 7 * DAY_MS); i1 = tmap.get(d - H4_MS)
            if i0 is None or i1 is None or (i1 - i0 + 1) != 42:
                continue
            adv = float(cs[i1 + 1] - cs[i0]) / 7.0
            if adv < VOL_MIN_USDT:
                continue
            if int(np.searchsorted(v_ts, d, side="left")) < WARMUP_VALID_1D:
                continue
            elig[d][inst_id] = adv
    monthly_daily: Dict[str, List[int]] = defaultdict(list)
    monthly_uniq: Dict[str, set] = defaultdict(set)
    for d in days:
        ym = d2s(d)[:7]
        monthly_daily[ym].append(len(elig[d])); monthly_uniq[ym].update(elig[d].keys())
    monthly = {ym: {"daily_min": int(min(v)), "daily_median": rnd(float(np.median(v)), 1), "daily_max": int(max(v)),
                    "monthly_unique_eligible_coins": len(monthly_uniq[ym])} for ym, v in sorted(monthly_daily.items())}
    return elig, monthly


def load_funding(fund_db: Path, coins: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Any]]:
    verify_sha256(fund_db, EXPECTED_FUNDING_DB_SHA256, "funding sqlite")
    con = sqlite3.connect(f"file:{fund_db}?mode=ro", uri=True)
    rows = con.execute(
        "SELECT inst_id, ts_snapped, ts_raw, rate FROM funding_archive "
        "WHERE ts_snapped >= ? AND ts_snapped <= ? ORDER BY inst_id, ts_snapped",
        (FUND_CHECK_START_MS, FUND_CHECK_END_MS)).fetchall()
    con.close()
    if len(rows) != EXPECTED_FUNDING_ROWS:
        raise RuntimeError(f"Expected {EXPECTED_FUNDING_ROWS} funding rows in range, got {len(rows)}")
    max_skew = 0
    last_seen: Dict[str, int] = {}
    per: Dict[str, Tuple[List[int], List[float]]] = defaultdict(lambda: ([], []))
    for inst_id, tsn, tsr, rate in rows:
        tsn = int(tsn); tsr = int(tsr)
        calc = (tsr // H1_MS) * H1_MS
        skew = tsr - calc
        if skew < 0 or skew > 60_000:
            raise RuntimeError(f"Funding ts_raw skew out of tolerance: {inst_id} {tsr}")
        if calc != tsn:
            raise RuntimeError(f"Funding ts_snapped mismatch: {inst_id} file={tsn} calc={calc}")
        if last_seen.get(inst_id) == tsn:
            raise RuntimeError(f"Duplicate funding row: {inst_id} {tsn}")
        last_seen[inst_id] = tsn
        max_skew = max(max_skew, skew)
        if inst_id in coins:
            per[inst_id][0].append(tsn); per[inst_id][1].append(float(rate))
    if len(last_seen) != EXPECTED_FUNDING_COINS:
        raise RuntimeError(f"Expected {EXPECTED_FUNDING_COINS} funding coins, got {len(last_seen)}")

    allowed = {1, 2, 4, 8}
    out: Dict[str, Dict[str, Any]] = {}
    for inst_id, cinfo in coins.items():
        tl, rl = per.get(inst_id, ([], []))
        obs_ts = np.asarray(tl, dtype=np.int64)
        obs_rate = np.asarray(rl, dtype=np.float64)
        miss: List[int] = []
        if obs_ts.size:
            first = 8
            for k in range(1, obs_ts.size):
                dh = int((obs_ts[k] - obs_ts[k - 1]) // H1_MS)
                if dh in allowed:
                    first = dh; break
            pre = []
            t = int(obs_ts[0]) - first * H1_MS
            while t >= FUND_CHECK_START_MS:
                pre.append(t); t -= first * H1_MS
            miss.extend(reversed(pre))
            cur = first
            for k in range(1, obs_ts.size):
                dh = int((obs_ts[k] - obs_ts[k - 1]) // H1_MS)
                if dh in allowed:
                    cur = dh
                elif dh > 0:
                    t = int(obs_ts[k - 1]) + cur * H1_MS
                    while t < int(obs_ts[k]):
                        miss.append(t); t += cur * H1_MS
            t = int(obs_ts[-1]) + cur * H1_MS
            while t <= FUND_CHECK_END_MS:
                miss.append(t); t += cur * H1_MS
        miss_ts = np.asarray(sorted(miss), dtype=np.int64)
        # notional price per settlement (settlement-day open with fallbacks)
        npx = np.asarray([notional_open(cinfo, (int(t) // DAY_MS) * DAY_MS) for t in obs_ts], dtype=np.float64)
        unit = npx * obs_rate  # funding paid by a +1 qty long = -unit
        out[inst_id] = {"obs_ts": obs_ts, "obs_rate": obs_rate, "miss_ts": miss_ts,
                        "unit_cum": np.concatenate(([0.0], np.cumsum(unit)))}
    audit = {"rows_checked_in_range": len(rows), "unique_inst_ids_in_range": len(last_seen),
             "max_ts_raw_skew_ms": max_skew, "whitelist_exceptions_used": 0,
             "known_cadence_blind_spots": ["CNPY-USDT-SWAP 2026-09-15T12:00:00Z (2h->4h->2h)",
                                           "MERL-USDT-SWAP 2025-11-26T16:00:00Z (1h->4h->1h)"]}
    return out, audit


def notional_open(cinfo: Dict[str, Any], day_ms: int) -> float:
    i = cinfo["idx"].get(day_ms)
    if i is not None:
        return float(cinfo["O"][i])
    o = cinfo["open_00_4h"].get(day_ms)
    if o is not None and o > 0:
        return float(o)
    pos = int(np.searchsorted(cinfo["ts"], day_ms, side="right")) - 1
    return float(cinfo["O"][pos]) if pos >= 0 else float(cinfo["O"][0])


def close_ref(cinfo: Dict[str, Any], day_ms: int) -> float:
    pos = int(np.searchsorted(cinfo["ts"], day_ms, side="right")) - 1
    return float(cinfo["C"][pos]) if pos >= 0 else float(cinfo["O"][0])


def funding_between(finfo: Dict[str, Any], side: int, qty: float, t0_excl: int, t1_incl: int) -> Tuple[float, int, int]:
    """Funding PnL for settlements t0 < ts <= t1. Returns (pnl, observed_count, missing_count)."""
    obs_ts = finfo["obs_ts"]
    i0 = int(np.searchsorted(obs_ts, t0_excl, side="right"))
    i1 = int(np.searchsorted(obs_ts, t1_incl, side="right"))
    s = float(finfo["unit_cum"][i1] - finfo["unit_cum"][i0])
    pnl = -side * qty * s
    m0 = int(np.searchsorted(finfo["miss_ts"], t0_excl, side="right"))
    m1 = int(np.searchsorted(finfo["miss_ts"], t1_incl, side="right"))
    return pnl, i1 - i0, m1 - m0


def worst30_missing_stress(finfo: Dict[str, Any], cinfo: Dict[str, Any], side: int, qty: float, t0: int, t1: int) -> float:
    """Extra (non-positive) PnL if each inferred-missing settlement used the worst rate for this side in the prior 30 days."""
    miss = finfo["miss_ts"]
    m0 = int(np.searchsorted(miss, t0, side="right")); m1 = int(np.searchsorted(miss, t1, side="right"))
    extra = 0.0
    obs_ts = finfo["obs_ts"]; obs_rate = finfo["obs_rate"]
    for k in range(m0, m1):
        tm = int(miss[k])
        w0 = int(np.searchsorted(obs_ts, tm - 30 * DAY_MS, side="left")); w1 = int(np.searchsorted(obs_ts, tm, side="right"))
        if w1 > w0:
            sub = obs_rate[w0:w1]
        elif w1 > 0:
            sub = obs_rate[:w1]
        else:
            sub = np.asarray([0.0])
        notional = qty * notional_open(cinfo, (tm // DAY_MS) * DAY_MS)
        if side == 1:
            extra += -notional * max(float(np.max(sub)), 0.0)
        else:
            extra += notional * min(float(np.min(sub)), 0.0)
    return extra


# ---------------------------------------------------------------------------
# Signal: weekly cross-sectional ranking
# ---------------------------------------------------------------------------
def rebalance_days(win: Dict[str, int]) -> List[int]:
    out = []
    d = win["start"]
    while d <= win["end_entry"]:
        if dt.datetime.fromtimestamp(d / 1000.0, tz=dt.timezone.utc).weekday() == 0:
            out.append(d)
        d += DAY_MS
    return out


def eligible_pool(coins, elig_by_day, entry_day: int, lookback_days: int, counters: Dict[str, int]) -> List[Tuple[str, float, float]]:
    """Returns list of (inst_id, ret_L, atr_t) for coins eligible at entry_day."""
    t = entry_day - DAY_MS
    pool = []
    for inst_id in sorted(elig_by_day.get(entry_day, {}).keys()):
        c = coins[inst_id]
        it = c["idx"].get(t); ie = c["idx"].get(entry_day); il = c["idx"].get(t - lookback_days * DAY_MS)
        if it is None or ie is None:
            counters["excluded_nonconsecutive_valid_1d_bar"] += 1
            continue
        if il is None:
            counters["excluded_missing_lookback_bar"] += 1
            continue
        atr = float(c["atr14"][it])
        if not (atr > 0 and math.isfinite(atr)):
            counters["excluded_atr_unavailable"] += 1
            continue
        pool.append((inst_id, float(c["C"][it]) / float(c["C"][il]) - 1.0, atr))
    return pool


# ---------------------------------------------------------------------------
# Trade simulation
# ---------------------------------------------------------------------------
def simulate_trade(cinfo, finfo, inst_id: str, side: int, entry_day: int, atr_t: float, sl_atr: float,
                   planned_exit_day: int, is_force_close: bool, want_path: bool) -> Dict[str, Any]:
    ie = cinfo["idx"][entry_day]
    entry = float(cinfo["O"][ie])
    sl = entry - side * sl_atr * atr_t
    risk_px = abs(entry - sl)
    qty_r = RISK_R / risk_px
    qty_n = MAX_NOTIONAL / entry
    qty = min(qty_r, qty_n)
    cap_hit = qty_n < qty_r
    init_risk_u = qty * risk_px

    exit_px = None; exit_day = None; reason = None; gap = False; delayed = False
    path_days: List[int] = []
    path_px: List[float] = []
    k = entry_day
    while k < planned_exit_day:
        if k > cinfo["last_valid_ts"] and cinfo["max_ts4"] < planned_exit_day:
            last = cinfo["last_valid_ts"]
            exit_day = last; exit_px = float(cinfo["C"][cinfo["idx"][last]]); reason = "delist_force_close"
            break
        i = cinfo["idx"].get(k)
        if i is not None:
            o, h, lo = float(cinfo["O"][i]), float(cinfo["H"][i]), float(cinfo["L"][i])
            if side == 1:
                if k > entry_day and o <= sl:
                    exit_px, gap = o, True
                elif lo <= sl:
                    exit_px = sl
            else:
                if k > entry_day and o >= sl:
                    exit_px, gap = o, True
                elif h >= sl:
                    exit_px = sl
            if exit_px is not None:
                exit_day = k; reason = "hard_sl"
                break
        path_days.append(k); path_px.append(close_ref(cinfo, k))
        k += DAY_MS
    if reason == "delist_force_close":
        # path must stop at the last valid day; that day is the exit day
        keep = [j for j, d in enumerate(path_days) if d < exit_day]
        path_days = [path_days[j] for j in keep]; path_px = [path_px[j] for j in keep]
    if reason is None:
        x = planned_exit_day
        i = cinfo["idx"].get(x)
        o00 = cinfo["open_00_4h"].get(x)
        if i is not None:
            exit_px = float(cinfo["O"][i])
        elif o00 is not None:
            exit_px = float(o00)
        else:
            j = int(np.searchsorted(cinfo["ts"], x, side="left"))
            if j < cinfo["ts"].size:
                x2 = int(cinfo["ts"][j])
                # mark-to-market days between planned exit and delayed exit
                kk = x
                while kk < x2:
                    path_days.append(kk); path_px.append(close_ref(cinfo, kk)); kk += DAY_MS
                x = x2; exit_px = float(cinfo["O"][j]); delayed = True
            else:
                last = cinfo["last_valid_ts"]
                x = last; exit_px = float(cinfo["C"][cinfo["idx"][last]])
                path_days = [d for d in path_days if d < x]; path_px = path_px[:len(path_days)]
                reason = "delist_force_close"
        exit_day = x
        if reason is None:
            reason = "window_end_force_close" if is_force_close else "rebalance_exit"

    entry_ts = entry_day
    exit_ts = exit_day + DAY_MS if reason == "delist_force_close" else exit_day
    fpnl, f_obs, f_miss = funding_between(finfo, side, qty, entry_ts, exit_ts)
    excl_pnl, excl_cnt = 0.0, 0
    if reason == "hard_sl":
        excl_pnl, excl_cnt, _ = funding_between(finfo, side, qty, exit_ts, exit_ts + DAY_MS - 1)
    gross = side * qty * (exit_px - entry)
    res: Dict[str, Any] = {
        "inst_id": inst_id, "side": side, "entry_day": entry_day, "exit_day": exit_day, "entry_px": entry,
        "exit_px": exit_px, "sl_init": sl, "qty": qty, "init_risk_u": init_risk_u, "reason": reason, "gap": gap,
        "delayed": delayed, "cap_hit": cap_hit, "price_gross": gross, "funding": fpnl, "f_obs": f_obs, "f_miss": f_miss,
        "f_excl_cnt": excl_cnt, "f_excl_pnl": excl_pnl, "notional_entry": qty * entry,
        "hold_days": (exit_day - entry_day) / DAY_MS,
    }
    for lvl, c in COST_SIDE.items():
        cost = qty * (entry + exit_px) * c
        res[f"cost_{lvl}"] = cost
        res[f"net_{lvl}"] = gross + fpnl - cost
    if reason == "hard_sl":
        res["g9_penalty"] = 0.25 * qty * risk_px
        res["gap_excess_u"] = qty * abs(exit_px - sl) if gap else 0.0
        res["sl_010pct_penalty"] = qty * exit_px * 0.001
    else:
        res["g9_penalty"] = 0.0; res["gap_excess_u"] = 0.0; res["sl_010pct_penalty"] = 0.0
    if want_path:
        res["worst30_extra"] = worst30_missing_stress(finfo, cinfo, side, qty, entry_ts, exit_ts) if f_miss else 0.0
    # daily MTM value path (cumulative PnL at each UTC close while open), for both cost levels
    vals = {lvl: [] for lvl in COST_SIDE}
    for d, px in zip(path_days, path_px):
        f_d, _, _ = funding_between(finfo, side, qty, entry_ts, min(d + DAY_MS, exit_ts))
        g_d = side * qty * (px - entry)
        for lvl, c in COST_SIDE.items():
            vals[lvl].append(g_d + f_d - qty * entry * c)
    res["path_days"] = path_days
    res["path_vals"] = vals
    return res


# ---------------------------------------------------------------------------
# Window backtest
# ---------------------------------------------------------------------------
def window_days(win: Dict[str, int]) -> List[int]:
    return list(range(win["start"], win["force_close"] + DAY_MS, DAY_MS))


def run_window(coins, funding, elig_by_day, cfg: Dict[str, Any], wname: str, want_detail: bool,
               random_rng: Optional[np.random.Generator] = None, fixed_pools: Optional[Dict[int, List]] = None) -> Dict[str, Any]:
    win = WINDOWS[wname]
    K = cfg["k_per_side"]; L = cfg["lookback_days"]
    counters = defaultdict(int)
    sched = rebalance_days(win)
    trades: List[Dict[str, Any]] = []
    pool_sizes: List[int] = []
    executed_weeks = 0
    pools_used: Dict[int, List] = {}
    for E in sched:
        if fixed_pools is not None:
            pool = fixed_pools.get(E)
            if pool is None:
                counters["rebalance_skipped_small_pool"] += 1
                continue
        else:
            pool = eligible_pool(coins, elig_by_day, E, L, counters)
        pool_sizes.append(len(pool))
        if len(pool) < MIN_POOL:
            counters["rebalance_skipped_small_pool"] += 1
            continue
        pools_used[E] = pool
        executed_weeks += 1
        if random_rng is None:
            ranked = sorted(pool, key=lambda x: (x[1], x[0]))
            longs = ranked[:K]; shorts = ranked[-K:]
        else:
            pick = random_rng.choice(len(pool), size=2 * K, replace=False)
            longs = [pool[i] for i in pick[:K]]; shorts = [pool[i] for i in pick[K:]]
        planned = E + cfg["hold_days"] * DAY_MS
        is_fc = planned >= win["force_close"]
        planned = min(planned, win["force_close"])
        for side, legs in ((1, longs), (-1, shorts)):
            for inst_id, _ret, atr in legs:
                trades.append(simulate_trade(coins[inst_id], funding[inst_id], inst_id, side, E, atr, cfg["sl_atr"],
                                             planned, is_fc, want_detail))
    days = window_days(win)
    didx = {d: i for i, d in enumerate(days)}
    nd = len(days)
    out: Dict[str, Any] = {"scheduled_weeks": len(sched), "executed_weeks": executed_weeks, "trades": trades,
                           "pool_sizes": pool_sizes, "counters": dict(counters), "pools_used": pools_used}
    for lvl in COST_SIDE:
        inc = np.zeros(nd)
        for tr in trades:
            prev = 0.0
            for d, v in zip(tr["path_days"], tr["path_vals"][lvl]):
                di = didx.get(d)
                if di is None:  # beyond window end (only possible for delayed exits); folded into exit point
                    continue
                inc[di] += v - prev; prev = v
            xi = didx.get(tr["exit_day"], nd - 1)
            inc[xi] += tr[f"net_{lvl}"] - prev
        eq = E0 + np.cumsum(inc)
        out[f"equity_{lvl}"] = eq
        out[f"daily_pnl_{lvl}"] = inc
    out["days"] = days
    return out


def equity_stats(eq: np.ndarray) -> Dict[str, Any]:
    full = np.concatenate(([E0], eq))
    r = np.diff(full) / E0
    sharpe = None
    if r.size > 1 and float(np.std(r, ddof=1)) > 0:
        sharpe = float(np.mean(r) / np.std(r, ddof=1) * math.sqrt(365.0))
    peak = np.maximum.accumulate(full)
    mdd = float(np.max(peak - full))
    return {"sharpe": sharpe, "mdd": mdd}


def concentration(trades: List[Dict[str, Any]], net_total: float) -> Dict[str, Any]:
    per = defaultdict(float)
    for t in trades:
        per[t["inst_id"]] += t["net_2x"]
    if not per:
        return {"top1_coin": None, "top1_net_2x_usdt": None, "top1_share_of_net_2x": None, "net_2x_ex_top1_coin_usdt": None,
                "top5_coins": [], "bottom5_coins": []}
    srt = sorted(per.items(), key=lambda x: (-x[1], x[0]))
    top1, v1 = srt[0]
    return {"top1_coin": top1, "top1_net_2x_usdt": rnd(v1), "top1_share_of_net_2x": rnd(v1 / net_total, 4) if net_total > 0 else None,
            "net_2x_ex_top1_coin_usdt": rnd(net_total - v1),
            "top5_coins": [[k, rnd(v)] for k, v in srt[:5]], "bottom5_coins": [[k, rnd(v)] for k, v in srt[-5:][::-1]],
            "coins_traded": len(per)}


def summarize(run: Dict[str, Any], detail: bool) -> Dict[str, Any]:
    trades = run["trades"]
    n = len(trades)
    s: Dict[str, Any] = {"trades": n, "long_trades": sum(1 for t in trades if t["side"] == 1),
                         "short_trades": sum(1 for t in trades if t["side"] == -1),
                         "scheduled_weeks": run["scheduled_weeks"], "executed_weeks": run["executed_weeks"]}
    pg = sum(t["price_gross"] for t in trades); fu = sum(t["funding"] for t in trades)
    s["price_gross_pnl_usdt"] = rnd(pg); s["funding_pnl_usdt"] = rnd(fu)
    for lvl in COST_SIDE:
        net = sum(t[f"net_{lvl}"] for t in trades)
        st = equity_stats(run[f"equity_{lvl}"])
        pf = profit_factor([t[f"net_{lvl}"] for t in trades])
        s[f"cost_{lvl}_usdt"] = rnd(sum(t[f"cost_{lvl}"] for t in trades))
        s[f"net_{lvl}_usdt"] = rnd(net)
        s[f"pf_{lvl}"] = rnd(pf) if pf is not None and math.isfinite(pf) else (None if pf is None else "inf")
        s[f"annualized_daily_sharpe_{lvl}"] = rnd(st["sharpe"])
        s[f"mdd_1d_close_mtm_{lvl}_usdt"] = rnd(st["mdd"])
    net2 = sum(t["net_2x"] for t in trades)
    hs = [t for t in trades if t["reason"] == "hard_sl"]
    pen = sum(t["g9_penalty"] for t in hs)
    s["_pen_raw"] = pen
    s["hard_sl_penalty_count"] = len(hs)
    s["sl_plus_0_25R_penalty_usdt"] = rnd(pen)
    s["net_2x_after_sl_plus_0_25R_usdt"] = rnd(net2 - pen)
    s["_net2_raw"] = net2; s["_pf2_raw"] = profit_factor([t["net_2x"] for t in trades])
    s["_sharpe2_raw"] = equity_stats(run["equity_2x"])["sharpe"]; s["_mdd2_raw"] = equity_stats(run["equity_2x"])["mdd"]
    s["_pg_raw"] = pg; s["_fu_raw"] = fu
    conc = concentration(trades, net2)
    s["coin_concentration"] = conc
    tot_obs = sum(t["f_obs"] for t in trades); tot_miss = sum(t["f_miss"] for t in trades)
    s["missing_funding_ratio"] = rnd(tot_miss / (tot_obs + tot_miss), 6) if (tot_obs + tot_miss) else 0.0
    s["_miss_raw"] = (tot_miss / (tot_obs + tot_miss)) if (tot_obs + tot_miss) else 0.0
    if not detail:
        return s

    days = run["days"]; pnl2 = run["daily_pnl_2x"]
    d = {}
    # R1: daily 1D close MTM equity series
    d["R1_daily_1d_close_mtm_equity_series"] = {
        "dates_utc": [d2s(x) for x in days],
        "note": "每點為該 UTC 日收盤 MTM 權益；最後一點為強平日 00:00 開盤平倉後權益。",
        "equity_1x": [rnd(x, 2) for x in run["equity_1x"]], "equity_2x": [rnd(x, 2) for x in run["equity_2x"]],
        "daily_pnl_2x": [rnd(x, 2) for x in pnl2]}
    # R2: worst same-day combined realized loss from multiple hard stops
    by_day = defaultdict(list)
    for t in hs:
        by_day[t["exit_day"]].append(t)
    multi = {k: v for k, v in by_day.items() if len(v) >= 2}
    worst = None
    for k, v in multi.items():
        tot = sum(t["net_2x"] for t in v)
        if worst is None or tot < worst[1]:
            worst = (k, tot, v)
    d["R2_same_day_multi_hard_sl"] = {
        "days_with_2plus_hard_sl": len(multi),
        "worst_day_utc": d2s(worst[0]) if worst else None,
        "worst_day_combined_realized_net_2x_usdt": rnd(worst[1]) if worst else None,
        "worst_day_stop_count": len(worst[2]) if worst else 0,
        "worst_day_coins": [[t["inst_id"], "LONG" if t["side"] == 1 else "SHORT", rnd(t["net_2x"])] for t in worst[2]] if worst else []}
    # R3: worst MTM day contributors + max give-back in R
    wi = int(np.argmin(pnl2)) if len(pnl2) else None
    contrib = defaultdict(float)
    if wi is not None:
        wd = days[wi]
        for t in trades:
            if not (t["entry_day"] <= wd <= max(t["exit_day"], t["path_days"][-1] if t["path_days"] else t["exit_day"])):
                continue
            vals = dict(zip(t["path_days"], t["path_vals"]["2x"]))
            def value_at(day):
                if day < t["entry_day"]:
                    return 0.0
                if day in vals:
                    return vals[day]
                if day >= t["exit_day"]:
                    return t["net_2x"]
                return 0.0
            c = value_at(wd) - value_at(wd - DAY_MS)
            if c != 0.0:
                contrib[(t["inst_id"], t["side"])] += c
    worst_contrib = sorted(contrib.items(), key=lambda x: x[1])[:5]
    gb_best = None
    for t in trades:
        vals = t["path_vals"]["2x"]
        if not vals:
            continue
        peak = max(vals)
        if peak <= 0:
            continue
        gbr = (peak - t["net_2x"]) / t["init_risk_u"]
        if gb_best is None or gbr > gb_best[0]:
            gb_best = (gbr, t, peak)
    d["R3_worst_mtm_day_and_giveback"] = {
        "worst_mtm_day_utc": d2s(days[wi]) if wi is not None else None,
        "worst_mtm_day_pnl_2x_usdt": rnd(float(pnl2[wi])) if wi is not None else None,
        "top5_negative_contributors": [[k[0], "LONG" if k[1] == 1 else "SHORT", rnd(v)] for k, v in worst_contrib],
        "max_open_profit_giveback_R": rnd(gb_best[0]) if gb_best else None,
        "max_giveback_trade": ({"inst_id": gb_best[1]["inst_id"], "side": "LONG" if gb_best[1]["side"] == 1 else "SHORT",
                                "entry_utc": d2s(gb_best[1]["entry_day"]), "exit_utc": d2s(gb_best[1]["exit_day"]),
                                "peak_open_value_2x_usdt": rnd(gb_best[2]), "final_net_2x_usdt": rnd(gb_best[1]["net_2x"]),
                                "init_risk_usdt": rnd(gb_best[1]["init_risk_u"]), "exit_reason": gb_best[1]["reason"]} if gb_best else None)}

    # Other diagnostics
    def side_block(sd):
        tt = [t for t in trades if t["side"] == sd]
        rc = defaultdict(int)
        for t in tt:
            rc[t["reason"]] += 1
        pf = profit_factor([t["net_2x"] for t in tt])
        return {"trades": len(tt), "net_2x_usdt": rnd(sum(t["net_2x"] for t in tt)),
                "price_gross_usdt": rnd(sum(t["price_gross"] for t in tt)), "funding_usdt": rnd(sum(t["funding"] for t in tt)),
                "pf_2x": rnd(pf) if pf is not None and math.isfinite(pf) else None, "exit_reason_counts": dict(rc),
                "holding_days": hold_stats([t["hold_days"] for t in tt])}
    d["long_vs_short"] = {"LONG": side_block(1), "SHORT": side_block(-1)}
    rc = defaultdict(int)
    for t in trades:
        rc[t["reason"]] += 1
    d["exit_reason_counts"] = dict(rc)
    top10 = float(np.sum(np.sort(pnl2)[::-1][:10])) if len(pnl2) else 0.0
    d["net_2x_ex_top10_best_days_usdt"] = rnd(net2 - top10)
    d["cost_over_r_2x_quantiles"] = quantiles([t["cost_2x"] / t["init_risk_u"] for t in trades])
    rmult = [t["net_2x"] / t["init_risk_u"] for t in trades]
    d["max_single_trade_loss_r"] = rnd(min(rmult)) if rmult else None
    d["trades_loss_gt_2r_count"] = sum(1 for x in rmult if x < -2.0)
    gaps = [t for t in hs if t["gap"]]
    d["sl_gap_exceeded"] = {"count": len(gaps), "excess_loss_usdt": rnd(sum(t["gap_excess_u"] for t in gaps)),
                            "excess_loss_r": rnd(sum(t["gap_excess_u"] / t["init_risk_u"] for t in gaps)),
                            "per_sl_excess_r_quantiles": quantiles([t["gap_excess_u"] / t["init_risk_u"] for t in hs])}
    p10 = sum(t["sl_010pct_penalty"] for t in hs)
    d["sl_plus_0_10pct_stress"] = {"penalty_usdt": rnd(p10), "net_2x_after_usdt": rnd(net2 - p10)}
    # gross notional
    gn = defaultdict(float)
    for t in trades:
        k = t["entry_day"]
        while k < t["exit_day"] or k == t["entry_day"]:
            gn[k] += t["notional_entry"]; k += DAY_MS
    mx = max(gn.values()) if gn else 0.0
    d["actual_max_gross_notional_usdt"] = rnd(mx); d["actual_max_gross_leverage"] = rnd(mx / E0)
    d["notional_cap_hit_count"] = sum(1 for t in trades if t["cap_hit"])
    d["pool_size_per_executed_week"] = {"min": int(min(run["pool_sizes"])) if run["pool_sizes"] else None,
                                         "median": rnd(float(np.median(run["pool_sizes"])), 1) if run["pool_sizes"] else None,
                                         "max": int(max(run["pool_sizes"])) if run["pool_sizes"] else None}
    d["blocked_and_skipped_counts"] = run["counters"]
    d["exit_delayed_count"] = sum(1 for t in trades if t["delayed"])
    d["excluded_same_day_post_sl_funding"] = {"count": sum(t["f_excl_cnt"] for t in hs), "usdt": rnd(sum(t["f_excl_pnl"] for t in hs))}
    w30 = sum(t.get("worst30_extra", 0.0) for t in trades)
    d["worst_30d_funding_stress"] = {"delta_usdt": rnd(w30), "net_2x_after_usdt": rnd(net2 + w30)}
    d["holding_days_all"] = hold_stats([t["hold_days"] for t in trades])
    s["diagnostics"] = d
    s["_trades_detail"] = [{k: (rnd(v, 6) if isinstance(v, float) else v) for k, v in t.items()
                            if k not in ("path_days", "path_vals")} for t in trades]
    for row in s["_trades_detail"]:
        row["entry_utc"] = d2s(row.pop("entry_day")); row["exit_utc"] = d2s(row.pop("exit_day"))
    return s


def run_random(coins, funding, elig_by_day, p0_cfg, wname: str, pools: Dict[int, List]) -> Dict[str, Any]:
    nets = []
    valid = 0
    for j in range(MC_TRIALS):
        rng = np.random.default_rng([MC_SEED, j, 0 if wname == "IS" else 1])
        r = run_window(coins, funding, elig_by_day, p0_cfg, wname, False, random_rng=rng, fixed_pools=pools)
        if r["executed_weeks"] == len(pools):
            valid += 1
        nets.append(sum(t["net_2x"] for t in r["trades"]))
    a = np.asarray(nets)
    return {"mode": "SAME_CADENCE_SAME_POOL_RANDOM_SELECTION", "trials_requested": MC_TRIALS, "valid_trials": valid,
            "all_valid": valid == MC_TRIALS, "seed": MC_SEED,
            "median_net_2x_usdt": rnd(np.median(a)), "p95_net_2x_usdt": rnd(np.percentile(a, 95)),
            "p99_net_2x_usdt": rnd(np.percentile(a, 99)), "max_net_2x_usdt": rnd(np.max(a)), "_p99_raw": float(np.percentile(a, 99))}


def compute_g7(h14_csv: Path, oos_run: Dict[str, Any]) -> Dict[str, Any]:
    verify_sha256(h14_csv, EXPECTED_H14_CSV_SHA256, "H14 daily pnl csv")
    h = {}
    with h14_csv.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            h[row["utc_date"]] = float(row["daily_mtm_pnl_u"])
    xs, ys = [], []
    for d, p in zip(oos_run["days"], oos_run["daily_pnl_2x"]):
        ds = d2s(d)
        if G7_START <= ds <= G7_END and ds in h:
            xs.append(float(p)); ys.append(h[ds])
    n = len(xs)
    if n < 3 or float(np.std(xs)) == 0.0 or float(np.std(ys)) == 0.0:
        return {"common_days": n, "corr": None, "status": "UNVERIFIED", "passed": False}
    c = float(np.corrcoef(xs, ys)[0, 1])
    return {"common_days": n, "corr": rnd(c, 6), "status": "COMPUTED", "passed": bool(c <= 0.35),
            "note": "H14 輸入僅核對至 OOS 總數 142,767.51 U，未經獨立重算；若其餘 11 道全過、只差 G7 判定則降為 PROVISIONAL。"}


def strip_private(o):
    if isinstance(o, dict):
        return {k: strip_private(v) for k, v in o.items() if not k.startswith("_")}
    if isinstance(o, list):
        return [strip_private(v) for v in o]
    return o


def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    _disable_network()
    t0 = time.time()
    ap = argparse.ArgumentParser(description="H24 v1 offline pre-registered backtest")
    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23/H24 input files")
    ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (default: <script dir>/data/{H14_CSV_NAME})")
    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H24_v1_results.json)")
    args = ap.parse_args(argv)

    base = Path(__file__).resolve().parent
    data_root = Path(args.data_root)
    spec_path = base / SPEC_FILENAME
    h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
    out_path = Path(args.out) if args.out else base / "H24_v1_results.json"

    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H24 v1 spec")
    script_sha = sha256_file(Path(__file__).resolve())

    print("[1/6] candles (286 npz, SHA256 per file) ...", flush=True)
    coins, n_npz = load_candles(data_root / REL_MANIFEST, data_root / REL_NPZ_ROOT)
    print("[2/6] causal 4H volume ...", flush=True)
    elig_by_day, monthly = load_causal_volume(data_root / REL_VOL_DB, coins)
    print("[3/6] funding archive ...", flush=True)
    funding, f_audit = load_funding(data_root / REL_FUND_DB, coins)

    print("[4/6] P0 + N1-N4 (IS & OOS) ...", flush=True)
    trials_out: Dict[str, Any] = {}
    raw: Dict[str, Dict[str, Any]] = {}
    p0_runs: Dict[str, Dict[str, Any]] = {}
    for cfg in TRIALS:
        tid = cfg["id"]; prim = tid == "P0_PRIMARY"
        raw[tid] = {}
        trials_out[tid] = {"params": cfg}
        for w in ("IS", "OOS"):
            r = run_window(coins, funding, elig_by_day, cfg, w, prim)
            s = summarize(r, prim)
            raw[tid][w] = s
            trials_out[tid][w] = s
            if prim:
                p0_runs[w] = r

    print("[5/6] random control MC100 (IS & OOS) ...", flush=True)
    p0 = TRIALS[0]
    rand = {w: run_random(coins, funding, elig_by_day, p0, w, p0_runs[w]["pools_used"]) for w in ("IS", "OOS")}

    print("[6/6] G7 + gates ...", flush=True)
    g7 = compute_g7(h14_csv, p0_runs["OOS"])
    IS = raw["P0_PRIMARY"]["IS"]; OOS = raw["P0_PRIMARY"]["OOS"]

    data_invalid = IS["_miss_raw"] > 0.01 or OOS["_miss_raw"] > 0.01
    nb_pass = 0
    nb_detail = {}
    for cfg in TRIALS[1:]:
        o = raw[cfg["id"]]["OOS"]
        ok = o["_net2_raw"] > 0 and o["_pf2_raw"] is not None and o["_pf2_raw"] >= 1.15
        nb_detail[cfg["id"]] = ok
        nb_pass += int(ok)
    conc = OOS["coin_concentration"]
    top1v = conc["top1_net_2x_usdt"] if conc["top1_net_2x_usdt"] is not None else 0.0
    exv = conc["net_2x_ex_top1_coin_usdt"] if conc["net_2x_ex_top1_coin_usdt"] is not None else -1.0
    is_rate = IS["trades"] / IS["scheduled_weeks"] if IS["scheduled_weeks"] else 0.0
    oos_rate = OOS["trades"] / OOS["scheduled_weeks"] if OOS["scheduled_weeks"] else 0.0
    rate_ratio = (oos_rate / is_rate) if is_rate > 0 else None
    is_exec = IS["executed_weeks"] / IS["scheduled_weeks"] if IS["scheduled_weeks"] else 0.0
    oos_exec = OOS["executed_weeks"] / OOS["scheduled_weeks"] if OOS["scheduled_weeks"] else 0.0
    gates = {
        "G0_IS_NET_TOTAL_GROSS_AND_TRADES": IS["_net2_raw"] > 0 and (IS["_pg_raw"] + IS["_fu_raw"]) > 0 and IS["trades"] >= 40,
        "G1_OOS_NET_AND_TOTAL_GROSS_POSITIVE": OOS["_net2_raw"] > 0 and (OOS["_pg_raw"] + OOS["_fu_raw"]) > 0,
        "G2_OOS_TRADE_COUNT": OOS["trades"] >= 40,
        "G3_OOS_PF_AND_SHARPE": (OOS["_pf2_raw"] is not None and OOS["_pf2_raw"] >= 1.25
                                 and OOS["_sharpe2_raw"] is not None and OOS["_sharpe2_raw"] >= 0.80),
        "G4_OOS_1D_CLOSE_MTM_MDD": OOS["_mdd2_raw"] <= 2000.0,
        "G5_BEAT_SAME_CADENCE_RANDOM_MC100_P99": rand["OOS"]["all_valid"] and OOS["_net2_raw"] > rand["OOS"]["_p99_raw"],
        "G6_NEIGHBOR_ROBUSTNESS": nb_pass >= 3,
        "G7_H14_ORTHOGONALITY": bool(g7["passed"]),
        "G8_SINGLE_COIN_CONCENTRATION": OOS["_net2_raw"] > 0 and exv > 0 and (top1v / OOS["_net2_raw"]) <= 0.50,
        "G9_OOS_HARD_SL_PLUS_0_25R_STRESS": (OOS["_net2_raw"] - OOS["_pen_raw"]) > 0,
        "G10_NEW_IS_AND_OOS_PRICE_GROSS_POSITIVE": IS["_pg_raw"] > 0 and OOS["_pg_raw"] > 0,
        "G11_NEW_CADENCE_STABILITY": is_exec >= 0.90 and oos_exec >= 0.90 and rate_ratio is not None and 0.80 <= rate_ratio <= 1.25,
    }
    gates = {k: bool(v) for k, v in gates.items()}
    passed = sum(gates.values())
    if data_invalid:
        verdict = "DATA_INVALID_MISSING_FUNDING_GT_1PCT"
    elif passed == len(gates):
        verdict = "PROVISIONAL_ALL_GATES_PASSED_SURVIVORSHIP_CAP"
    elif passed == len(gates) - 1 and not gates["G7_H14_ORTHOGONALITY"]:
        verdict = "PROVISIONAL_ONLY_G7_DECIDES"
    else:
        verdict = "ELIMINATED"

    flags = {
        "PURE_CARRY_NEGATIVE_PRICE_GROSS": OOS["_pg_raw"] < 0 and OOS["_net2_raw"] > 0,
        "OOS_DIR_NOT_IS_TESTED": False,
    }
    lvs = OOS["diagnostics"]["long_vs_short"]; lvs_is = IS["diagnostics"]["long_vs_short"]
    for sd in ("LONG", "SHORT"):
        if lvs_is[sd]["trades"] < 20 and OOS["_net2_raw"] > 0 and (lvs[sd]["net_2x_usdt"] or 0) > 0.5 * OOS["_net2_raw"]:
            flags["OOS_DIR_NOT_IS_TESTED"] = True

    result = {
        "research_id": "H24_LiquidAlts_1D_XS_WeeklyReversal_MarketNeutral",
        "version": "v1",
        "offline_research_only": True,
        "executed_utc": dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runtime_seconds": None,
        "verdict": verdict,
        "gates_passed_count": passed,
        "gates_total": len(gates),
        "gates": gates,
        "gate_inputs": {
            "oos_random_p99_net_2x_usdt": rand["OOS"]["p99_net_2x_usdt"], "neighbors_passed": nb_pass,
            "neighbor_detail": nb_detail, "cadence": {"is_executed_ratio": rnd(is_exec), "oos_executed_ratio": rnd(oos_exec),
                                                       "is_trades_per_week": rnd(is_rate), "oos_trades_per_week": rnd(oos_rate),
                                                       "oos_over_is_rate_ratio": rnd(rate_ratio)}},
        "data_invalid_missing_funding": data_invalid,
        "special_flags": flags,
        "series_trial_ledger": {"prior_trials_approx": PRIOR_TRIALS_APPROX, "h24_trials": len(TRIALS),
                                "cumulative_trials_approx": PRIOR_TRIALS_APPROX + len(TRIALS)},
        "survivorship_and_g7_notice": "即使全數門檻通過，判定上限為 PROVISIONAL；G7 輸入未經獨立重算。",
        "hashes": {"spec_sha256": spec_sha, "runner_script_sha256": script_sha,
                   "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "verified_npz_file_count": n_npz,
                   "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256, "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256,
                   "h14_csv_sha256": EXPECTED_H14_CSV_SHA256},
        "funding_audit": f_audit,
        "monthly_eligible_coins": monthly,
        "trials": trials_out,
        "random_mc100": rand,
        "g7_h14_orthogonality": g7,
    }
    result["runtime_seconds"] = round(time.time() - t0, 1)
    clean = strip_private(result)
    # keep per-trade detail for P0 only (public, no underscore) in a separate key
    clean["p0_trades_detail"] = {w: raw["P0_PRIMARY"][w]["_trades_detail"] for w in ("IS", "OOS")}
    out_path.write_text(json.dumps(clean, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"verdict={verdict} gates={passed}/{len(gates)} -> {out_path}", flush=True)
    return clean


if __name__ == "__main__":
    main()

```

</details>
