#!/usr/bin/env python3
"""L-B1 + H13 I-S4 Paired Offline Forward-Test Paper Logger (v8.2 — Full 1H/2H/4H/8H Funding, Close-Day Halt, Delayed Retry & Lock)
Per PRE-REG-H13-IS4-FORWARD-v2 & Five-Role Review (#7340026491, #7340032209, #7340033945, #7340036276, #7340046342, #7340047215):
  - STRICTLY READ-ONLY PUBLIC OKX API ONLY (zero private keys, zero orders, zero live interference).
  - Exact OPT01_Short_C3.py (sim_50k_v3) signal engine + tick-aligned TP/SL (floor to tick_sz).
  - Exact C3 BTC 4H EMA200 v3 gate: C3_HISTORY_BARS=1600, C3_MIN_WARMUP_BARS=1600, c3_history_short fail-closed.
  - Dynamic live-equivalent OKX SWAP pool + stablecoin_guard + taipei_d1_60 + --exclude-file + listTime + in_ex_usdc_286.
  - Four parallel paired paper ledgers (cross_1tick, delay1bar, is4_cross_1tick, is4_delay1bar) with:
      * Chronological bar-by-bar 30m settlement across all active symbols (expire -> funding & exit -> daily-halt cancel -> fill)
      * Full-interval settled funding (1H/2H/4H/8H) via public/funding-rate + paginated public/funding-rate-history
      * Next-cycle delayed funding retry before counting missing; dual-track stats excluding funding_incomplete trades
      * Explicit pnl_excludes_funding=False: daily-halt taipei_day_pnl books funding-inclusive PnL on close Taipei day (exact match to run_hbs1_eval dpnl), while taipei_day_pnl_realtime books funding on settlement day (exact match to tp_day_pnl)
      * Real-time MTM equity, peak, MTM MDD (4H-sampled), and early termination (MTM MDD >= 20.0% or MTM equity <= 47,000 U)
      * Safe default output dir (./lb1_is4_paired_forward_logs), non-destructive archive on --init-paired-v8, and single-instance file lock
  - Honest User-Agent header; run on a separate machine/IP from live trading bots.
"""
import argparse
try:
    import fcntl
except ImportError:
    fcntl = None
try:
    import msvcrt
except ImportError:
    msvcrt = None
import json
import math
import os
import shutil
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
import numpy as np

H1_MS = 3_600_000
H4_MS = 14_400_000
H8_MS = 28_800_000
M30_MS = 1_800_000
DAY_MS = 86_400_000
TAIPEI_TZ = timezone(timedelta(hours=8))

# Exact OPT01_Short_C3.py (sim_50k_v3) constants
SIGNAL_SPEC = "sim_50k_v3"
SIGNAL_SPECS = {
    "sim_50k_v3": {
        "ema_period": 55,
        "entry_mult": 0.9995,
        "dist_min": 0.0,
        "dist_max": 0.15,
        "require_open_below": True,
        "listing_check": "taipei_d1_60",
    },
}
LOOKBACK = 12
RSI_PERIOD = 14
RSI_LO = 20.0
RSI_HI = 40.0
OPT01_MAX_CLOSE_POS = 0.35
SL_PCT = 0.05
TP_PCT = 0.05
TTL_HOURS = 24
IS4_TP_PCT = 0.055
IS4_TTL_HOURS = 8
ALL_LEDGER_MODES = ("cross_1tick", "delay1bar", "is4_cross_1tick", "is4_delay1bar")
INIT_CAPITAL_U = 50_000.0
EARLY_TERM_MDD_PCT = 20.0
EARLY_TERM_MTM_FLOOR_U = 47_000.0
FUNDING_GAP_VOID_PCT = 1.0
FUNDING_TS_JITTER_MS = 120_000
MIN_LISTING_DAYS = 60
INDICATOR_BARS = 600
RISK_PER_TRADE_U = 150.0
MAX_SLOTS = 12
DAILY_LOSS_LIMIT_U = 600.0
MAKER_FEE = 0.0002
TAKER_FEE = 0.0005
SLIP_MKT = 0.0005
STABLE_GUARD_RANGE = 0.05
STABLE_GUARD_DAYS = 30
SETTLE_30M_LIMIT = 100
MAX_SAFE_GAP_MS = 90 * M30_MS  # 45 hours (< 100 * 30m = 50h lookback)

# Exact C3 v3 constants
C3_BTC_INST = "BTC-USDT-SWAP"
C3_EMA_PERIOD = 200
C3_HISTORY_BARS = 1600
C3_MIN_WARMUP_BARS = C3_HISTORY_BARS
C3_FINAL_REASONS = ("c3_allow_short", "c3_bull_block_short")

DEFAULT_EXCLUDED_BASES: Set[str] = {
    "BTC", "ETH", "USDC", "USDT", "DAI", "TUSD", "FDUSD", "USDG", "PYUSD", "USDE", "USD1", "RLUSD",
    "XAU", "XAG", "XAUT", "PAXG",
    "USDP", "EURC", "USTC", "BUSD",
}

OKX_BASE = "https://www.okx.com/api/v5"
USER_AGENT = "GrokBot-LB1-IS4-ForwardPaperLogger/8.1 (offline-public-research)"

_C3_DECISION_CACHE: Dict[int, Tuple[bool, str, Dict[str, Any]]] = {}


try:
    import requests as _requests
    _HTTP_SESSION = _requests.Session()
    _HTTP_SESSION.headers.update({"User-Agent": USER_AGENT})
except ImportError:
    _requests = None
    _HTTP_SESSION = None


def public_get(path: str, params: Dict[str, str], timeout: int = 15) -> List[Any]:
    """Read-only public OKX GET request with HTTP keep-alive session & transient backoff. Never accesses private endpoints."""
    if not (path.startswith("public/") or path.startswith("market/")):
        raise ValueError(f"Blocked non-public endpoint: {path}")
    qs = "&".join(f"{k}={v}" for k, v in params.items())
    url = f"{OKX_BASE}/{path}?{qs}" if qs else f"{OKX_BASE}/{path}"
    last_err: Optional[Exception] = None
    for attempt in range(4):
        try:
            if _HTTP_SESSION is not None:
                resp = _HTTP_SESSION.get(url, timeout=timeout)
                if resp.status_code == 429 or resp.status_code >= 500:
                    time.sleep(0.4 * (2 ** attempt))
                    continue
                resp.raise_for_status()
                doc = resp.json()
            else:
                req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    doc = json.loads(r.read().decode("utf-8"))
            if str(doc.get("code")) == "50011":
                time.sleep(0.4 * (2 ** attempt))
                continue
            if str(doc.get("code")) != "0":
                raise RuntimeError(f"OKX public API error {doc.get('code')}: {doc.get('msg')}")
            return doc.get("data") or []
        except Exception as e:
            last_err = e
            time.sleep(0.3 * (attempt + 1))
    raise RuntimeError(f"public_get failed {path}: {last_err}")


def fetch_4h_history(inst_id: str, n_closed: int = INDICATOR_BARS) -> Optional[List[List[Any]]]:
    rows = public_get("market/candles", {"instId": inst_id, "bar": "4H", "limit": "300"})
    if not rows:
        return None
    bars = {int(x[0]): x for x in rows}
    while len(bars) < n_closed + 1:
        oldest = min(bars)
        hist = public_get("market/history-candles", {"instId": inst_id, "bar": "4H", "after": str(oldest), "limit": "100"})
        if not hist:
            break
        old_n = len(bars)
        for x in hist:
            bars[int(x[0])] = x
        if len(bars) == old_n:
            return None
        if len(hist) < 100:
            break
    return [bars[k] for k in sorted(bars)]


def fetch_taipei_d1_ts(inst_id: str) -> Set[int]:
    rows = public_get("market/candles", {"instId": inst_id, "bar": "1D", "limit": "65"})
    return {int(x[0]) for x in rows if len(x) > 8 and str(x[8]) == "1"}


def fetch_30m_recent(inst_id: str, limit: int = SETTLE_30M_LIMIT) -> List[List[Any]]:
    return public_get("market/candles", {"instId": inst_id, "bar": "30m", "limit": str(limit)})


def fetch_30m_history_range(
    inst_id: str,
    start_ms: int,
    end_ms: int,
    max_pages: int = 30,
) -> List[List[Any]]:
    """Paginate OKX public 30m candles + history-candles backwards to cover [start_ms, end_ms]."""
    rows = public_get("market/candles", {"instId": inst_id, "bar": "30m", "limit": "100"})
    bars: Dict[int, List[Any]] = {}
    for x in rows or []:
        if len(x) >= 9 and str(x[8]) == "1":
            bars[int(x[0])] = x
    pages = 0
    while bars and min(bars) > start_ms and pages < max_pages:
        oldest = min(bars)
        hist = public_get(
            "market/history-candles",
            {"instId": inst_id, "bar": "30m", "after": str(oldest), "limit": "100"},
        )
        pages += 1
        if not hist:
            break
        old_n = len(bars)
        for x in hist:
            if len(x) >= 9 and str(x[8]) == "1":
                bars[int(x[0])] = x
        if len(bars) == old_n or len(hist) < 100:
            break
    return [bars[k] for k in sorted(bars) if k <= end_ms]


def load_exclude_file(path: Optional[Path]) -> Set[str]:
    if not path:
        return set()
    txt = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(txt)
        if isinstance(data, list):
            return {str(x).strip().upper() for x in data if str(x).strip()}
    except ValueError:
        pass
    out: Set[str] = set()
    for line in txt.splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            out.add(line.upper())
    return out


def stablecoin_guard(
    universe: List[Dict[str, Any]],
    excluded_bases: Set[str],
    fetch_1dutc_fn: Optional[Callable[[str, int], List[List[Any]]]] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    if fetch_1dutc_fn is None:
        fetch_1dutc_fn = lambda inst, lim: public_get("market/candles", {"instId": inst, "bar": "1Dutc", "limit": str(lim)})
    kept: List[Dict[str, Any]] = []
    isolated: List[Dict[str, Any]] = []
    for u in universe:
        base = u["instId"].split("-")[0].upper()
        if "USD" not in base or base in excluded_bases:
            kept.append(u)
            continue
        try:
            rows = fetch_1dutc_fn(u["instId"], STABLE_GUARD_DAYS)
            hi = max(float(x[2]) for x in rows)
            lo = min(float(x[3]) for x in rows)
            rng = (hi - lo) / lo if lo > 0 else 0.0
        except Exception:
            rng = None
        if rng is None or rng < STABLE_GUARD_RANGE:
            isolated.append({"instId": u["instId"], "range_30d": rng})
        else:
            kept.append(u)
    return kept, isolated


def calc_indicators(closes: np.ndarray, ema_period: Optional[int] = None) -> Tuple[np.ndarray, np.ndarray]:
    ema_period = int(ema_period or SIGNAL_SPECS[SIGNAL_SPEC]["ema_period"])
    n = len(closes)
    ema = np.full(n, np.nan)
    rsi = np.full(n, np.nan)
    if n < ema_period:
        return ema, rsi
    k = 2.0 / (ema_period + 1.0)
    ema[ema_period - 1] = float(np.mean(closes[:ema_period]))
    for i in range(ema_period, n):
        ema[i] = closes[i] * k + ema[i - 1] * (1.0 - k)
    df = np.diff(closes)
    g = float(np.mean(np.maximum(df[:RSI_PERIOD], 0.0)))
    lo = float(np.mean(np.maximum(-df[:RSI_PERIOD], 0.0)))
    rsi[RSI_PERIOD] = 100.0 * g / (g + lo) if (g + lo) else 50.0
    for i in range(RSI_PERIOD, n - 1):
        d = df[i]
        g = (g * (RSI_PERIOD - 1.0) + (d if d > 0 else 0.0)) / RSI_PERIOD
        lo = (lo * (RSI_PERIOD - 1.0) + (-d if d < 0 else 0.0)) / RSI_PERIOD
        rsi[i + 1] = 100.0 * g / (g + lo) if (g + lo) else 50.0
    return ema, rsi


def align_tick_str(px: float, t: float) -> str:
    if t <= 0:
        return format(Decimal(str(px)).normalize(), "f")
    n = math.floor(px / t)
    return format((Decimal(n) * Decimal(str(t))).normalize(), "f")


def evaluate_signal(
    closed_bars: List[List[Any]],
    cur_bar: List[Any],
    tick_sz: float,
    d1_ts: Optional[Set[int]] = None,
    spec_name: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    sp = SIGNAL_SPECS[spec_name or SIGNAL_SPEC]
    ema_period = sp["ema_period"]
    if len(closed_bars) < max(ema_period, LOOKBACK + 1) + 1:
        return None
    bt = int(cur_bar[0])
    if int(closed_bars[-1][0]) != bt - H4_MS:
        return None
    if any(int(r[0]) != bt - (len(closed_bars) - i) * H4_MS or str(r[8]) != "1" for i, r in enumerate(closed_bars)):
        return None
    closes = np.array([float(x[4]) for x in closed_bars], dtype=float)
    lows = np.array([float(x[3]) for x in closed_bars], dtype=float)
    ema, rsi = calc_indicators(closes, ema_period)
    cp, ep, rp = float(closes[-1]), float(ema[-1]), float(rsi[-1])
    if not all(math.isfinite(x) for x in (cp, ep, rp, tick_sz)) or tick_sz <= 0:
        return None
    if cp >= ep or not (RSI_LO <= rp <= RSI_HI):
        return None
    if sp["listing_check"] == "taipei_d1_60":
        if d1_ts is None:
            return None
        dk = (bt + H8_MS) // DAY_MS * DAY_MS - H8_MS
        if not all((dk - d * DAY_MS) in d1_ts for d in range(1, MIN_LISTING_DAYS + 1)):
            return None
    else:
        if d1_ts is None or len(d1_ts) < MIN_LISTING_DAYS:
            return None
    h_prev, l_prev = float(closed_bars[-1][2]), float(closed_bars[-1][3])
    bar_range = h_prev - l_prev
    if not all(math.isfinite(x) for x in (h_prev, l_prev)) or bar_range <= 0:
        return None
    close_pos = (cp - l_prev) / bar_range
    if close_pos < 0 or close_pos > OPT01_MAX_CLOSE_POS:
        return None
    op = float(cur_bar[1])
    if not math.isfinite(op) or op <= 0:
        return None
    pl = float(np.min(lows[-(LOOKBACK + 1):-1]))
    if sp["require_open_below"]:
        if not (cp < pl and op < pl):
            return None
    elif cp >= pl:
        return None
    raw_px = pl * sp["entry_mult"]
    dist = (raw_px - op) / op
    if not (sp["dist_min"] <= dist <= sp["dist_max"]):
        return None
    px_str = align_tick_str(raw_px, tick_sz)
    entry_px = float(px_str)
    if entry_px <= 0:
        return None
    tp_px_str = align_tick_str(entry_px * (1.0 - TP_PCT), tick_sz)
    is4_tp_px_str = align_tick_str(entry_px * (1.0 - IS4_TP_PCT), tick_sz)
    sl_px_str = align_tick_str(entry_px * (1.0 + SL_PCT), tick_sz)
    notional_u = RISK_PER_TRADE_U / (SL_PCT + MAKER_FEE + (1.0 + SL_PCT) * (TAKER_FEE + SLIP_MKT))
    return {
        "sort_key": -rp,
        "bar_ms": bt,
        "entry_px": entry_px,
        "entry_px_str": px_str,
        "raw_px": raw_px,
        "tp_px": float(tp_px_str),
        "tp_px_str": tp_px_str,
        "is4_tp_px": float(is4_tp_px_str),
        "is4_tp_px_str": is4_tp_px_str,
        "sl_px": float(sl_px_str),
        "sl_px_str": sl_px_str,
        "est_notional_u": round(notional_u, 2),
        "ttl_hours": TTL_HOURS,
        "is4_ttl_hours": IS4_TTL_HOURS,
        "close_prev": cp,
        "ema": ep,
        "rsi14": rp,
        "op": op,
        "pl": pl,
        "dist_pct": dist * 100.0,
        "signal_spec": spec_name or SIGNAL_SPEC,
        "candidate": "RETEST24_OPT_01_BEARISH_CLOSE_POS",
        "close_position": close_pos,
    }


def evaluate_c3_btc_regime_from_rows(
    rows: Optional[List[List[Any]]], current_bar_ms: int
) -> Tuple[bool, str, Dict[str, Any]]:
    prev_bar = int(current_bar_ms) - H4_MS
    info: Dict[str, Any] = {"prev_bar_ms": prev_bar, "side": "short"}
    if not rows:
        return False, "c3_empty_rows", info
    closed: Dict[int, float] = {}
    for row in rows:
        try:
            if len(row) < 9 or str(row[8]) != "1":
                continue
            ts = int(row[0])
            cl = float(row[4])
        except (TypeError, ValueError):
            return False, "c3_parse_error", info
        if ts % H4_MS != 0 or not math.isfinite(cl) or cl <= 0.0:
            return False, "c3_invalid_bar", info
        if ts in closed and closed[ts] != cl:
            return False, "c3_duplicate_conflict", info
        closed[ts] = cl
    if prev_bar not in closed:
        return False, "c3_missing_prev_bar", info
    run_ts = prev_bar
    closes_rev: List[float] = []
    while run_ts in closed:
        closes_rev.append(closed[run_ts])
        run_ts -= H4_MS
    run_len = len(closes_rev)
    info["run_len"] = run_len
    if run_len < C3_EMA_PERIOD:
        return False, "c3_ema_not_warm", info
    if run_len < C3_MIN_WARMUP_BARS:
        info["required_warmup_bars"] = C3_MIN_WARMUP_BARS
        return False, "c3_history_short", info
    closes = list(reversed(closes_rev))
    ema = sum(closes[:C3_EMA_PERIOD]) / float(C3_EMA_PERIOD)
    alpha = 2.0 / float(C3_EMA_PERIOD + 1)
    one_minus = 1.0 - alpha
    for c in closes[C3_EMA_PERIOD:]:
        ema = c * alpha + ema * one_minus
    close_p = closes[-1]
    info["close_prev"] = close_p
    info["ema200"] = ema
    if close_p <= ema:
        return True, "c3_allow_short", info
    return False, "c3_bull_block_short", info


def check_c3_short_gate(current_bar_ms: int) -> Tuple[bool, str, Dict[str, Any]]:
    cached = _C3_DECISION_CACHE.get(int(current_bar_ms))
    if cached is not None:
        return cached[0], cached[1], dict(cached[2])
    try:
        rows = fetch_4h_history(C3_BTC_INST, n_closed=C3_HISTORY_BARS)
    except Exception as exc:
        return False, f"c3_api_error:{type(exc).__name__}", {"prev_bar_ms": int(current_bar_ms) - H4_MS}
    ok, reason, info = evaluate_c3_btc_regime_from_rows(rows, current_bar_ms)
    if reason in C3_FINAL_REASONS:
        if len(_C3_DECISION_CACHE) >= 32:
            _C3_DECISION_CACHE.clear()
        _C3_DECISION_CACHE[int(current_bar_ms)] = (ok, reason, dict(info))
    return ok, reason, info


def fetch_dynamic_live_universe(excluded_bases: Optional[Set[str]] = None) -> List[Dict[str, Any]]:
    excl = excluded_bases if excluded_bases is not None else DEFAULT_EXCLUDED_BASES
    rows = public_get("public/instruments", {"instType": "SWAP"})
    out = []
    for sp in rows:
        inst = str(sp.get("instId") or "")
        if not inst.endswith("-USDT-SWAP"):
            continue
        if sp.get("state") != "live" or sp.get("ctType") != "linear" or sp.get("settleCcy") != "USDT":
            continue
        if "instCategory" in sp and str(sp.get("instCategory")) != "1":
            continue
        base = inst.split("-")[0].upper()
        if base in excl:
            continue
        lt = sp.get("listTime")
        out.append({
            "instId": inst,
            "tickSz": float(sp["tickSz"]),
            "maxLever": float(sp.get("lever") or 10.0),
            "listTimeMs": int(lt) if lt and str(lt).isdigit() else None,
        })
    out.sort(key=lambda x: x["instId"])
    return out


def compute_pool_diff(prev_pool: Set[str], curr_pool: Set[str]) -> Dict[str, List[str]]:
    return {"added": sorted(curr_pool - prev_pool), "removed": sorted(prev_pool - curr_pool)}


def taipei_day_str(ts_ms: int) -> str:
    return datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).astimezone(TAIPEI_TZ).strftime("%Y-%m-%d")


def atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(str(tmp_path), str(path))


def append_jsonl(path: Path, record: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def _load_existing_trade_keys(trades_path: Path) -> Set[str]:
    keys: Set[str] = set()
    if not trades_path.is_file():
        return keys
    for ln in trades_path.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        try:
            obj = json.loads(ln)
            tk = obj.get("trade_key")
            if tk:
                keys.add(str(tk))
            elif all(k in obj for k in ("mode", "inst_id", "fill_ts_ms")):
                keys.add(f"{obj['mode']}:{obj['inst_id']}:{obj['fill_ts_ms']}")
        except ValueError:
            continue
    return keys


def append_trade_dedup(out_dir: Path, ledger: Dict[str, Any], rec: Dict[str, Any]) -> bool:
    """Write closed trade with unique key (mode:inst_id:fill_ts_ms) deduplication.
    Only guards file-line idempotency; ledger taipei_day_pnl updates happen unconditionally on position removal.
    """
    trades_path = out_dir / "lb1_forward_trades.jsonl"
    tk = f"{rec['mode']}:{rec['inst_id']}:{rec['fill_ts_ms']}"
    rec["trade_key"] = tk
    rec["pnl_excludes_funding"] = False
    rec["day_attribution_note"] = "30m_bar_open_ts (max 30m offset vs fill time at Taipei 00:00)"
    seen_mem = set(ledger.get("recorded_trade_keys") or [])
    seen_disk = _load_existing_trade_keys(trades_path)
    if tk in seen_mem or tk in seen_disk:
        seen_mem.add(tk)
        ledger["recorded_trade_keys"] = sorted(seen_mem)
        return False
    append_jsonl(trades_path, rec)
    seen_mem.add(tk)
    ledger["recorded_trade_keys"] = sorted(seen_mem)
    return True


def acquire_single_instance_lock(out_dir: Path) -> Any:
    """Acquire a non-blocking cross-platform single-instance lock file in out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    lock_path = out_dir / ".logger.lock"
    fh = open(lock_path, "a+", encoding="utf-8")
    try:
        if fcntl is not None:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        elif msvcrt is not None:
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fh.close()
            raise RuntimeError("No fcntl or msvcrt available for single-instance lock")
        fh.seek(0)
        fh.truncate()
        fh.write(f"pid={os.getpid()} ts={datetime.now(timezone.utc).isoformat()}\n")
        fh.flush()
        return fh
    except OSError as exc:
        fh.close()
        raise RuntimeError(f"Another logger instance is already running on {out_dir} ({lock_path}): {exc}") from exc


def empty_mode_state() -> Dict[str, Any]:
    return {
        "pending": {},
        "open": {},
        "taipei_day_pnl": {},           # Close-day PnL incl. funding (used for -600 U daily halt; matches run_hbs1_eval dpnl)
        "taipei_day_pnl_realtime": {},  # Settlement-day funding + close-day ex-funding PnL (matches tp_day_pnl)
        "pending_funding_checks": [],   # Delayed-retry queue for funding settlements not yet published on first check
        "stale_gap_halted": False,
        "orders_placed": 0,
        "orders_filled": 0,
        "initial_capital_u": INIT_CAPITAL_U,
        "realized_equity_u": INIT_CAPITAL_U,
        "mtm_equity_u": INIT_CAPITAL_U,
        "peak_mtm_equity_u": INIT_CAPITAL_U,
        "mtm_mdd_pct": 0.0,
        "max_mtm_mdd_pct": 0.0,
        "cumulative_fund_u": 0.0,
        "funding_events_expected": 0,
        "funding_events_missing": 0,
        "funding_non8h_settled_count": 0,
        "funding_interval_changes": [],
        "funding_gap_rate_pct": 0.0,
        "funding_gap_voided": False,
        "closed_trades_valid": 0,
        "realized_net_pnl_valid_u": 0.0,
        "closed_trades_incomplete_funding": 0,
        "incomplete_funding_pnl_u": 0.0,
        "closed_trades_all": 0,
        "realized_net_pnl_all_u": 0.0,
        "early_terminated": False,
        "early_term_reason": None,
    }


def ensure_v8_ledger(ledger: Dict[str, Any]) -> Dict[str, Any]:
    for m in ALL_LEDGER_MODES:
        if m not in ledger or not isinstance(ledger[m], dict):
            ledger[m] = empty_mode_state()
        else:
            for k, dv in empty_mode_state().items():
                ledger[m].setdefault(k, dv)
    return ledger


def empty_ledger() -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "last_settled_bar_ms": None,
        "recorded_trade_keys": [],
    }
    for m in ALL_LEDGER_MODES:
        out[m] = empty_mode_state()
    return out


def fetch_funding_interval_ms(inst_id: str) -> int:
    """Query OKX public/funding-rate to obtain the symbol's live settlement interval (1H/2H/4H/8H)."""
    rows = public_get("public/funding-rate", {"instId": inst_id})
    if rows and isinstance(rows[0], dict):
        r0 = rows[0]
        ft = str(r0.get("fundingTime") or "").strip()
        nft = str(r0.get("nextFundingTime") or "").strip()
        if ft.isdigit() and nft.isdigit():
            diff = int(nft) - int(ft)
            if diff >= H1_MS and diff <= H8_MS and (diff % H1_MS) == 0:
                return diff
    return H8_MS


def fetch_settled_funding_history(
    inst_id: str,
    min_ts_ms: Optional[int] = None,
    limit: int = 30,
    max_pages: int = 5,
) -> Dict[int, float]:
    """Fetch actually settled funding rates (1H/2H/4H/8H) from OKX public/funding-rate-history.
    Supports pagination via `after` when recovering from >30h downtime on 1H/2H/4H symbols.
    Returns mapping of fundingTime_ms -> realizedRate (or fundingRate). Never uses un-settled estimates.
    """
    out: Dict[int, float] = {}
    after_cursor: Optional[str] = None
    for _ in range(max_pages):
        params: Dict[str, str] = {"instId": inst_id, "limit": str(limit)}
        if after_cursor is not None:
            params["after"] = after_cursor
        rows = public_get("public/funding-rate-history", params)
        if not rows:
            break
        oldest_in_page: Optional[int] = None
        for r in rows:
            if not isinstance(r, dict):
                continue
            fts_s = str(r.get("fundingTime") or "").strip()
            rate_s = str(r.get("realizedRate") if r.get("realizedRate") not in (None, "") else (r.get("fundingRate") or "")).strip()
            if fts_s.isdigit() and rate_s != "":
                fts = int(fts_s)
                out[fts] = float(rate_s)
                if oldest_in_page is None or fts < oldest_in_page:
                    oldest_in_page = fts
        if min_ts_ms is None or oldest_in_page is None or oldest_in_page <= min_ts_ms or len(rows) < limit:
            break
        after_cursor = str(oldest_in_page)
    return out


def lookup_settled_funding_rate(fmap: Dict[int, float], target_ts_ms: int) -> Optional[Tuple[int, float]]:
    """Find settled funding rate within +/- FUNDING_TS_JITTER_MS of an 8H boundary."""
    if target_ts_ms in fmap:
        return target_ts_ms, fmap[target_ts_ms]
    best_ts = None
    best_diff = FUNDING_TS_JITTER_MS + 1
    for fts, rate in fmap.items():
        diff = abs(fts - target_ts_ms)
        if diff <= FUNDING_TS_JITTER_MS and diff < best_diff:
            best_diff = diff
            best_ts = fts
    if best_ts is not None:
        return best_ts, fmap[best_ts]
    return None


def find_missing_30m_bars(bar_ts_set: Set[int], req_s: int, target_e: int) -> List[int]:
    """Return all missing 30m timestamps in the inclusive grid [req_s, req_s+30m, ..., target_e]."""
    if req_s > target_e:
        return []
    missing: List[int] = []
    t = int(req_s)
    end_t = int(target_e)
    while t <= end_t:
        if t not in bar_ts_set:
            missing.append(t)
        t += M30_MS
    return missing


def reset_stale_halt(
    out_dir: Path,
    reason: str,
    now_bar_ms: Optional[int] = None,
    fetch_30m_history_fn: Optional[Callable[[str, int, int], List[List[Any]]]] = None,
) -> Dict[str, Any]:
    """Fail-closed auditable recovery from stale_gap_halted (v6):
    1. Attempts to backfill missing 30m bars via OKX history-candles for all active symbols.
    2. For any open position / pending order whose gap CANNOT be covered by history-candles,
       marks it `gap_void` and removes it from the active ledger (never silently fast-forwarding
       `last_checked_ts_ms` across an unchecked gap); voided open positions are logged to
       `lb1_forward_trades.jsonl` with `reason="gap_void"` and `exclude_from_stats=True`.
    3. Runs full chronological `settle_ledger` over the backfilled 30m bars for all covered items
       (booking SL/TP exits, `taipei_day_pnl`, and `-600 U` daily-halt cancellations).
    4. Writes a complete audit record including `gap_window_ms`, `affected_symbols`,
       `backfill_settle_stats`, and `voided_items` to `lb1_forward_errors.jsonl`.
    """
    ledger_path = out_dir / "lb1_forward_ledger_state.json"
    ledger = json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.is_file() else empty_ledger()
    reset_bar = int(now_bar_ms) if now_bar_ms is not None else (int(time.time() * 1000) // H4_MS) * H4_MS
    prev_last_settled = ledger.get("last_settled_bar_ms")
    hist_fn = fetch_30m_history_fn or fetch_30m_history_range

    # Gather required history start per symbol across both modes
    req_start_by_inst: Dict[str, int] = {}
    affected_symbols_set: Set[str] = set()
    earliest_req: Optional[int] = None
    ensure_v8_ledger(ledger)
    for m in ALL_LEDGER_MODES:
        ms = ledger[m]
        for inst, pos in ms["open"].items():
            affected_symbols_set.add(inst)
            req_s = int(pos.get("last_checked_ts_ms", pos["fill_ts_ms"])) + M30_MS
            req_start_by_inst[inst] = min(req_start_by_inst.get(inst, req_s), req_s)
            earliest_req = req_s if earliest_req is None else min(earliest_req, req_s)
        for inst, od in ms["pending"].items():
            affected_symbols_set.add(inst)
            req_s = int(od.get("last_checked_ts_ms", int(od["eligible_from_ms"]) - M30_MS)) + M30_MS
            req_start_by_inst[inst] = min(req_start_by_inst.get(inst, req_s), req_s)
            earliest_req = req_s if earliest_req is None else min(earliest_req, req_s)

    gap_start_ms = earliest_req if earliest_req is not None else (int(prev_last_settled) if prev_last_settled is not None else reset_bar)
    affected_symbols = sorted(affected_symbols_set)

    # Phase A: Backfill 30m history per affected symbol
    hist_bars_by_inst: Dict[str, List[List[Any]]] = {}
    backfill_errors: List[Dict[str, Any]] = []
    for inst in affected_symbols:
        try:
            raw = hist_fn(inst, req_start_by_inst[inst], reset_bar)
            closed = sorted(
                [r for r in (raw or []) if len(r) >= 9 and str(r[8]) == "1" and int(r[0]) <= reset_bar],
                key=lambda x: int(x[0]),
            )
            hist_bars_by_inst[inst] = closed
        except Exception as exc:
            hist_bars_by_inst[inst] = []
            backfill_errors.append({
                "inst_id": inst,
                "error_type": type(exc).__name__,
                "error_msg": str(exc),
            })

    # Phase B: Fail-closed gap_void for any item whose gap has ANY missing 30m bar in [req_s, target_e]
    voided_items: List[Dict[str, Any]] = []
    ensure_v8_ledger(ledger)
    for m in ALL_LEDGER_MODES:
        ms = ledger[m]
        for inst in sorted(list(ms["open"].keys())):
            pos = ms["open"][inst]
            last_chk = int(pos.get("last_checked_ts_ms", pos["fill_ts_ms"]))
            req_s = last_chk + M30_MS
            target_e = reset_bar - M30_MS
            bars = hist_bars_by_inst.get(inst, [])
            bar_ts_set = {int(r[0]) for r in bars}
            missing_ts = find_missing_30m_bars(bar_ts_set, req_s, target_e)
            expected_bars = max(0, (target_e - req_s) // M30_MS + 1) if req_s <= target_e else 0
            actual_bars = expected_bars - len(missing_ts)
            covered = len(missing_ts) == 0
            if not covered:
                void_info = {
                    "mode": m,
                    "item_type": "open",
                    "inst_id": inst,
                    "fill_ts_ms": pos["fill_ts_ms"],
                    "last_checked_ts_ms": last_chk,
                    "gap_window_ms": [req_s, reset_bar],
                    "expected_bars": expected_bars,
                    "actual_bars": actual_bars,
                    "missing_bars_count": len(missing_ts),
                    "missing_bar_ts_ms": missing_ts[:50],
                    "reason": "gap_void_uncovered_history",
                }
                voided_items.append(void_info)
                append_trade_dedup(out_dir, ledger, {
                    "mode": m,
                    "inst_id": inst,
                    "in_ex_usdc_286": pos.get("in_ex_usdc_286"),
                    "signal_bar_ms": pos.get("bar_ms"),
                    "fill_ts_ms": pos["fill_ts_ms"],
                    "exit_ts_ms": reset_bar,
                    "entry_px": pos["entry_px"],
                    "exit_px": None,
                    "reason": "gap_void",
                    "exclude_from_stats": True,
                    "gap_window_ms": [req_s, reset_bar],
                    "expected_bars": expected_bars,
                    "actual_bars": actual_bars,
                    "missing_bars_count": len(missing_ts),
                    "missing_bar_ts_ms": missing_ts[:50],
                    "net_ex_funding_u": None,
                })
                del ms["open"][inst]

        for inst in sorted(list(ms["pending"].keys())):
            od = ms["pending"][inst]
            last_chk = int(od.get("last_checked_ts_ms", int(od["eligible_from_ms"]) - M30_MS))
            req_s = last_chk + M30_MS
            target_e = min(int(od["expires_ms"]), reset_bar) - M30_MS
            bars = hist_bars_by_inst.get(inst, [])
            bar_ts_set = {int(r[0]) for r in bars}
            missing_ts = find_missing_30m_bars(bar_ts_set, req_s, target_e)
            expected_bars = max(0, (target_e - req_s) // M30_MS + 1) if req_s <= target_e else 0
            actual_bars = expected_bars - len(missing_ts)
            covered = len(missing_ts) == 0
            if not covered:
                voided_items.append({
                    "mode": m,
                    "item_type": "pending",
                    "inst_id": inst,
                    "bar_ms": od.get("bar_ms"),
                    "last_checked_ts_ms": last_chk,
                    "gap_window_ms": [req_s, min(int(od["expires_ms"]), reset_bar)],
                    "expected_bars": expected_bars,
                    "actual_bars": actual_bars,
                    "missing_bars_count": len(missing_ts),
                    "missing_bar_ts_ms": missing_ts[:50],
                    "reason": "gap_void_uncovered_history",
                })
                del ms["pending"][inst]

        ms["stale_gap_halted"] = False

    # Phase C: Chronological backfill settlement for all covered items
    settle_stats = settle_ledger(
        ledger,
        reset_bar,
        lambda inst: hist_bars_by_inst.get(inst, []),
        out_dir,
        skip_downtime_check=True,
    )
    ledger["last_settled_bar_ms"] = reset_bar
    atomic_write_json(ledger_path, ledger)

    # Phase D: Full auditable record
    audit_rec = {
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "bar_ms": reset_bar,
        "stage": "stale_halt_manual_reset",
        "reason": str(reason),
        "prev_last_settled_bar_ms": prev_last_settled,
        "gap_window_ms": [gap_start_ms, reset_bar],
        "gap_hours": round(max(0, reset_bar - gap_start_ms) / float(H1_MS), 2),
        "affected_symbols": affected_symbols,
        "backfill_settle_stats": settle_stats,
        "voided_count": len(voided_items),
        "voided_items": voided_items,
        "backfill_errors": backfill_errors,
    }
    append_jsonl(out_dir / "lb1_forward_errors.jsonl", audit_rec)
    return audit_rec


def check_portfolio_gate(mode_state: Dict[str, Any], inst_id: str, bar_ms: int) -> Tuple[bool, str]:
    if mode_state.get("early_terminated"):
        return False, f"early_terminated:{mode_state.get('early_term_reason')}"
    if mode_state.get("funding_gap_voided"):
        return False, "funding_gap_voided_gt_1pct"
    if mode_state.get("stale_gap_halted"):
        return False, "stale_gap_halted"
    if inst_id in mode_state["open"] or inst_id in mode_state["pending"]:
        return False, "same_inst_active"
    active_slots = len(set(mode_state["open"].keys()) | set(mode_state["pending"].keys()))
    if active_slots >= MAX_SLOTS:
        return False, "max_slots_12"
    tday = taipei_day_str(bar_ms)
    if float(mode_state["taipei_day_pnl"].get(tday, 0.0)) <= -DAILY_LOSS_LIMIT_U:
        return False, "taipei_daily_loss_600"
    return True, "accepted"


def _cancel_pending_on_daily_halt(mode_state: Dict[str, Any], tday: str) -> int:
    if float(mode_state["taipei_day_pnl"].get(tday, 0.0)) <= -DAILY_LOSS_LIMIT_U and mode_state["pending"]:
        n = len(mode_state["pending"])
        mode_state["pending"].clear()
        return n
    return 0


def settle_ledger(
    ledger: Dict[str, Any],
    now_bar_ms: int,
    fetch_30m_fn: Callable[[str], List[List[Any]]],
    out_dir: Path,
    skip_downtime_check: bool = False,
    fetch_funding_fn: Callable[..., Dict[int, float]] = fetch_settled_funding_history,
    fetch_interval_fn: Callable[[str], int] = fetch_funding_interval_ms,
) -> Dict[str, int]:
    """Chronological bar-by-bar 30m settlement across all active symbols for BOTH modes:
    - Uses per-item last_checked_ts_ms for gap checks (long-held >50h positions never false-halt).
    - Updates taipei_day_pnl unconditionally whenever a position is removed from the ledger.
    - Enforces chronological order: expire -> open exits + daily-halt cancel -> pending fills.
    """
    fills_count = 0
    closes_count = 0
    expired_count = 0
    cancelled_daily_halt = 0
    settle_errors = 0
    stale_gaps = 0

    last_bar = ledger.get("last_settled_bar_ms")
    ensure_v8_ledger(ledger)
    for m in ALL_LEDGER_MODES:
        ms = ledger[m]
        if ms.get("stale_gap_halted"):
            continue
        has_active = bool(ms["open"] or ms["pending"])
        if (not skip_downtime_check) and last_bar is not None and has_active and (now_bar_ms - int(last_bar)) > MAX_SAFE_GAP_MS:
            ms["stale_gap_halted"] = True
            stale_gaps += 1
            append_jsonl(out_dir / "lb1_forward_errors.jsonl", {
                "ts_utc": datetime.now(timezone.utc).isoformat(),
                "bar_ms": now_bar_ms,
                "mode": m,
                "stage": "stale_30m_gap_halted",
                "last_settled_bar_ms": last_bar,
                "gap_hours": round((now_bar_ms - int(last_bar)) / float(H1_MS), 2),
                "error_msg": "Downtime exceeded safe 30m lookback window; ledger halted fail-closed.",
            })

    needed_insts: Set[str] = set()
    ensure_v8_ledger(ledger)
    for m in ALL_LEDGER_MODES:
        if ledger[m].get("stale_gap_halted"):
            continue
        needed_insts.update(ledger[m]["pending"].keys())
        needed_insts.update(ledger[m]["open"].keys())

    open_insts_needed: Set[str] = set()
    min_fund_ts_by_inst: Dict[str, int] = {}
    for m in ALL_LEDGER_MODES:
        if not ledger[m].get("stale_gap_halted"):
            for inst, pos in ledger[m]["open"].items():
                open_insts_needed.add(inst)
                fts0 = int(pos.get("fill_ts_ms", now_bar_ms))
                if inst not in min_fund_ts_by_inst or fts0 < min_fund_ts_by_inst[inst]:
                    min_fund_ts_by_inst[inst] = fts0
            for chk in ledger[m].get("pending_funding_checks", []):
                inst = chk["inst_id"]
                open_insts_needed.add(inst)
                bts = int(chk["boundary_ts_ms"])
                if inst not in min_fund_ts_by_inst or bts < min_fund_ts_by_inst[inst]:
                    min_fund_ts_by_inst[inst] = bts

    fund_hist_by_inst: Dict[str, Dict[int, float]] = {}
    fund_interval_by_inst: Dict[str, int] = {}
    for inst in sorted(open_insts_needed):
        try:
            try:
                fund_hist_by_inst[inst] = fetch_funding_fn(inst, min_ts_ms=min_fund_ts_by_inst.get(inst))
            except TypeError:
                fund_hist_by_inst[inst] = fetch_funding_fn(inst)
        except Exception as exc:
            fund_hist_by_inst[inst] = {}
            settle_errors += 1
            append_jsonl(out_dir / "lb1_forward_errors.jsonl", {
                "ts_utc": datetime.now(timezone.utc).isoformat(),
                "bar_ms": now_bar_ms,
                "inst_id": inst,
                "stage": "settle_funding_history_fetch",
                "error_type": type(exc).__name__,
                "error_msg": str(exc),
            })
        try:
            fund_interval_by_inst[inst] = int(fetch_interval_fn(inst))
        except Exception as exc:
            fund_interval_by_inst[inst] = H8_MS
            settle_errors += 1
            append_jsonl(out_dir / "lb1_forward_errors.jsonl", {
                "ts_utc": datetime.now(timezone.utc).isoformat(),
                "bar_ms": now_bar_ms,
                "inst_id": inst,
                "stage": "settle_funding_interval_fetch",
                "error_type": type(exc).__name__,
                "error_msg": str(exc),
            })

    bars_by_inst: Dict[str, Dict[int, List[Any]]] = {}
    oldest_by_inst: Dict[str, int] = {}
    all_t30: Set[int] = set()
    for inst in sorted(needed_insts):
        try:
            raw30 = fetch_30m_fn(inst)
            closed30 = sorted(
                [r for r in raw30 if len(r) >= 9 and str(r[8]) == "1"],
                key=lambda x: int(x[0]),
            )
            if closed30:
                oldest_by_inst[inst] = int(closed30[0][0])
                bmap = {int(r[0]): r for r in closed30}
                bars_by_inst[inst] = bmap
                all_t30.update(bmap.keys())
        except Exception as exc:
            settle_errors += 1
            append_jsonl(out_dir / "lb1_forward_errors.jsonl", {
                "ts_utc": datetime.now(timezone.utc).isoformat(),
                "bar_ms": now_bar_ms,
                "inst_id": inst,
                "stage": "settle_30m_fetch",
                "error_type": type(exc).__name__,
                "error_msg": str(exc),
            })

    sorted_t30 = sorted(all_t30)

    for mode_name in ALL_LEDGER_MODES:
        ms = ledger[mode_name]
        if ms.get("stale_gap_halted"):
            continue

        # 1. Pre-check 30m window coverage AND interior 30m bar contiguity against per-item last_checked_ts_ms
        gap_hit = False
        for inst, pos in ms["open"].items():
            if inst not in oldest_by_inst:
                continue
            ref_checked = int(pos.get("last_checked_ts_ms", pos["fill_ts_ms"]))
            bmap_inst = bars_by_inst.get(inst, {})
            latest_inst_ms = max(bmap_inst.keys()) if bmap_inst else (now_bar_ms - M30_MS)
            missing_ts = find_missing_30m_bars(set(bmap_inst.keys()), ref_checked + M30_MS, latest_inst_ms)
            if oldest_by_inst[inst] > ref_checked + M30_MS or missing_ts:
                ms["stale_gap_halted"] = True
                stale_gaps += 1
                gap_hit = True
                append_jsonl(out_dir / "lb1_forward_errors.jsonl", {
                    "ts_utc": datetime.now(timezone.utc).isoformat(),
                    "bar_ms": now_bar_ms,
                    "mode": mode_name,
                    "inst_id": inst,
                    "stage": "stale_30m_gap_halted",
                    "oldest_30m_ms": oldest_by_inst[inst],
                    "last_checked_ts_ms": ref_checked,
                    "missing_bars_count": len(missing_ts),
                    "missing_bar_ts_ms": missing_ts[:50],
                    "error_msg": "Fetched 30m bars have a start gap or interior missing 30m bar(s); ledger halted fail-closed.",
                })
                break
        if gap_hit:
            continue

        for inst, od in ms["pending"].items():
            if inst not in oldest_by_inst:
                continue
            ref_checked = int(od.get("last_checked_ts_ms", int(od["eligible_from_ms"]) - M30_MS))
            bmap_inst = bars_by_inst.get(inst, {})
            latest_inst_ms = max(bmap_inst.keys()) if bmap_inst else (now_bar_ms - M30_MS)
            target_end_ms = min(int(od["expires_ms"]) - M30_MS, latest_inst_ms)
            missing_ts = find_missing_30m_bars(set(bmap_inst.keys()), ref_checked + M30_MS, target_end_ms)
            if oldest_by_inst[inst] > ref_checked + M30_MS or missing_ts:
                ms["stale_gap_halted"] = True
                stale_gaps += 1
                gap_hit = True
                append_jsonl(out_dir / "lb1_forward_errors.jsonl", {
                    "ts_utc": datetime.now(timezone.utc).isoformat(),
                    "bar_ms": now_bar_ms,
                    "mode": mode_name,
                    "inst_id": inst,
                    "stage": "stale_30m_gap_halted",
                    "oldest_30m_ms": oldest_by_inst[inst],
                    "last_checked_ts_ms": ref_checked,
                    "missing_bars_count": len(missing_ts),
                    "missing_bar_ts_ms": missing_ts[:50],
                    "error_msg": "Fetched 30m bars have a start gap or interior missing 30m bar(s) for pending order; ledger halted fail-closed.",
                })
                break
        if gap_hit:
            continue

        # 1b. Resolve next-cycle delayed funding checks from prior cycle (Risk Mgmt #7340036276)
        remaining_checks: List[Dict[str, Any]] = []
        for chk in list(ms.get("pending_funding_checks", [])):
            if int(chk.get("queued_bar_ms", now_bar_ms)) >= now_bar_ms:
                remaining_checks.append(chk)
                continue
            c_inst = chk["inst_id"]
            c_bts = int(chk["boundary_ts_ms"])
            f_hit = lookup_settled_funding_rate(fund_hist_by_inst.get(c_inst, {}), c_bts)
            if f_hit is not None:
                fts_actual, fr = f_hit
                fp = float(chk["notional_u"]) * (float(chk["mark_px"]) / float(chk["entry_px"])) * fr
                c_tday = str(chk["tday_settle"])
                ms["realized_equity_u"] = round(float(ms.get("realized_equity_u", INIT_CAPITAL_U)) + fp, 4)
                ms["cumulative_fund_u"] = round(float(ms.get("cumulative_fund_u", 0.0)) + fp, 4)
                ms["taipei_day_pnl_realtime"][c_tday] = round(float(ms["taipei_day_pnl_realtime"].get(c_tday, 0.0)) + fp, 4)
                if (c_bts % H8_MS) != 0:
                    ms["funding_non8h_settled_count"] = int(ms.get("funding_non8h_settled_count", 0)) + 1
                if c_inst in ms["open"] and int(ms["open"][c_inst]["fill_ts_ms"]) == int(chk["fill_ts_ms"]):
                    pos_ref = ms["open"][c_inst]
                    pos_ref["fund_u"] = round(float(pos_ref.get("fund_u", 0.0)) + fp, 6)
                    if c_bts not in pos_ref.setdefault("settled_fund_ts", []):
                        pos_ref["settled_fund_ts"].append(c_bts)
                    if c_bts in pos_ref.get("pending_fund_ts", []):
                        pos_ref["pending_fund_ts"].remove(c_bts)
                elif chk.get("closed_tday"):
                    ctd = str(chk["closed_tday"])
                    ms["taipei_day_pnl"][ctd] = round(float(ms["taipei_day_pnl"].get(ctd, 0.0)) + fp, 4)
                    ms["realized_net_pnl_all_u"] = round(float(ms.get("realized_net_pnl_all_u", 0.0)) + fp, 4)
                    if not chk.get("was_already_incomplete"):
                        ms["realized_net_pnl_valid_u"] = round(float(ms.get("realized_net_pnl_valid_u", 0.0)) + fp, 4)
                    else:
                        ms["incomplete_funding_pnl_u"] = round(float(ms.get("incomplete_funding_pnl_u", 0.0)) + fp, 4)
                append_jsonl(out_dir / "lb1_forward_funding_settled.jsonl", {
                    "ts_utc": datetime.now(timezone.utc).isoformat(),
                    "mode": mode_name,
                    "inst_id": c_inst,
                    "boundary_ts_ms": c_bts,
                    "funding_time_ms": fts_actual,
                    "funding_rate": fr,
                    "interval_hours": round(float(chk.get("interval_ms", H8_MS)) / float(H1_MS), 2),
                    "is_non_8h": (c_bts % H8_MS) != 0,
                    "delayed_retry_resolved": True,
                    "mark_px": float(chk["mark_px"]),
                    "fund_cashflow_u": round(fp, 6),
                })
            else:
                ms["funding_events_missing"] = int(ms.get("funding_events_missing", 0)) + 1
                if c_inst in ms["open"] and int(ms["open"][c_inst]["fill_ts_ms"]) == int(chk["fill_ts_ms"]):
                    pos_ref = ms["open"][c_inst]
                    pos_ref["funding_incomplete"] = True
                    if c_bts in pos_ref.get("pending_fund_ts", []):
                        pos_ref["pending_fund_ts"].remove(c_bts)
                elif chk.get("closed_tday") and not chk.get("was_already_incomplete"):
                    tr_pnl = float(chk.get("closed_net_incl_fund_u", 0.0))
                    ms["closed_trades_valid"] = max(0, int(ms.get("closed_trades_valid", 0)) - 1)
                    ms["realized_net_pnl_valid_u"] = round(float(ms.get("realized_net_pnl_valid_u", 0.0)) - tr_pnl, 4)
                    ms["closed_trades_incomplete_funding"] = int(ms.get("closed_trades_incomplete_funding", 0)) + 1
                    ms["incomplete_funding_pnl_u"] = round(float(ms.get("incomplete_funding_pnl_u", 0.0)) + tr_pnl, 4)
                append_jsonl(out_dir / "lb1_forward_errors.jsonl", {
                    "ts_utc": datetime.now(timezone.utc).isoformat(),
                    "bar_ms": now_bar_ms,
                    "mode": mode_name,
                    "inst_id": c_inst,
                    "boundary_ts_ms": c_bts,
                    "interval_hours": round(float(chk.get("interval_ms", H8_MS)) / float(H1_MS), 2),
                    "stage": "funding_missing_confirmed",
                    "error_msg": "Settled funding rate still missing after next-cycle retry; marked funding_incomplete and excluded from valid stats.",
                })
        ms["pending_funding_checks"] = remaining_checks

        # 2. Chronological bar-by-bar processing across all active symbols
        for t30 in sorted_t30:
            tday = taipei_day_str(t30)

            # 2a. Expire pending orders whose TTL elapsed at t30
            for inst in list(ms["pending"].keys()):
                if t30 >= int(ms["pending"][inst]["expires_ms"]):
                    del ms["pending"][inst]
                    expired_count += 1

            # 2b. Settle full-interval funding (1H/2H/4H/8H) + open position exits at t30 (funding before exit, SL first on collision)
            for inst in sorted(list(ms["open"].keys())):
                pos = ms["open"][inst]
                r = bars_by_inst.get(inst, {}).get(t30)
                if r is None:
                    continue
                last_chk = int(pos.get("last_checked_ts_ms", pos["fill_ts_ms"]))
                if t30 <= last_chk:
                    continue
                o, h, l, c_px = float(r[1]), float(r[2]), float(r[3]), float(r[4])
                pos["last_mark_px"] = c_px
                nt = float(pos["est_notional_u"])
                cur_iv = int(fund_interval_by_inst.get(inst, H8_MS))
                prev_iv = pos.get("funding_interval_ms")
                if prev_iv is not None and int(prev_iv) != cur_iv:
                    ms.setdefault("funding_interval_changes", []).append({
                        "inst_id": inst,
                        "bar_ms": t30,
                        "prev_interval_hours": round(int(prev_iv) / float(H1_MS), 2),
                        "new_interval_hours": round(cur_iv / float(H1_MS), 2),
                    })
                pos["funding_interval_ms"] = cur_iv
                settled_ts_list = pos.setdefault("settled_fund_ts", [])
                pending_ts_list = pos.setdefault("pending_fund_ts", [])
                cand_boundaries: List[int] = []
                if t30 > int(pos["fill_ts_ms"]) and (t30 % cur_iv) == 0:
                    cand_boundaries.append(t30)
                for fts_actual in sorted(fund_hist_by_inst.get(inst, {}).keys()):
                    if fts_actual > int(pos["fill_ts_ms"]) and last_chk < fts_actual <= t30:
                        if not any(abs(fts_actual - b) <= FUNDING_TS_JITTER_MS for b in cand_boundaries):
                            cand_boundaries.append(fts_actual)
                for bts in cand_boundaries:
                    if any(abs(bts - s) <= FUNDING_TS_JITTER_MS for s in settled_ts_list):
                        continue
                    if any(abs(bts - p_ts) <= FUNDING_TS_JITTER_MS for p_ts in pending_ts_list):
                        continue
                    ms["funding_events_expected"] = int(ms.get("funding_events_expected", 0)) + 1
                    f_hit = lookup_settled_funding_rate(fund_hist_by_inst.get(inst, {}), bts)
                    if f_hit is not None:
                        fts_actual, fr = f_hit
                        settled_ts_list.append(bts)
                        fp = nt * (o / float(pos["entry_px"])) * fr
                        pos["fund_u"] = round(float(pos.get("fund_u", 0.0)) + fp, 6)
                        ms["realized_equity_u"] = round(float(ms.get("realized_equity_u", INIT_CAPITAL_U)) + fp, 4)
                        ms["cumulative_fund_u"] = round(float(ms.get("cumulative_fund_u", 0.0)) + fp, 4)
                        ms["taipei_day_pnl_realtime"][tday] = round(float(ms["taipei_day_pnl_realtime"].get(tday, 0.0)) + fp, 4)
                        if (bts % H8_MS) != 0:
                            ms["funding_non8h_settled_count"] = int(ms.get("funding_non8h_settled_count", 0)) + 1
                        append_jsonl(out_dir / "lb1_forward_funding_settled.jsonl", {
                            "ts_utc": datetime.now(timezone.utc).isoformat(),
                            "mode": mode_name,
                            "inst_id": inst,
                            "boundary_ts_ms": bts,
                            "funding_time_ms": fts_actual,
                            "funding_rate": fr,
                            "interval_hours": round(cur_iv / float(H1_MS), 2),
                            "is_non_8h": (bts % H8_MS) != 0,
                            "delayed_retry_resolved": False,
                            "mark_px": o,
                            "fund_cashflow_u": round(fp, 6),
                        })
                    else:
                        pending_ts_list.append(bts)
                        ms.setdefault("pending_funding_checks", []).append({
                            "inst_id": inst,
                            "fill_ts_ms": int(pos["fill_ts_ms"]),
                            "boundary_ts_ms": bts,
                            "queued_bar_ms": now_bar_ms,
                            "notional_u": nt,
                            "entry_px": float(pos["entry_px"]),
                            "mark_px": o,
                            "tday_settle": tday,
                            "interval_ms": cur_iv,
                            "closed_tday": None,
                            "closed_net_incl_fund_u": 0.0,
                            "was_already_incomplete": False,
                        })
                        append_jsonl(out_dir / "lb1_forward_errors.jsonl", {
                            "ts_utc": datetime.now(timezone.utc).isoformat(),
                            "bar_ms": now_bar_ms,
                            "mode": mode_name,
                            "inst_id": inst,
                            "boundary_ts_ms": bts,
                            "interval_hours": round(cur_iv / float(H1_MS), 2),
                            "stage": "funding_delayed_retry_queued",
                            "error_msg": "Settled funding rate not yet returned; queued for one next-cycle re-query.",
                        })
                slh = h >= pos["sl_px"]
                tph = l <= pos["tp_px"]
                if not slh and not tph:
                    pos["last_checked_ts_ms"] = t30
                    continue
                if slh:
                    epx = (o if o >= pos["sl_px"] else pos["sl_px"]) * (1.0 + SLIP_MKT)
                    reason = "sl_gap_open" if o >= pos["sl_px"] else "sl"
                else:
                    epx = pos["tp_px"] * (1.0 + SLIP_MKT)
                    reason = "tp"
                ef = nt * MAKER_FEE
                xf = nt * (epx / pos["entry_px"]) * TAKER_FEE
                gross = nt * (pos["entry_px"] - epx) / pos["entry_px"]
                net_ex_fund = gross - ef - xf
                pos_fund = float(pos.get("fund_u", 0.0))
                net_incl_fund = net_ex_fund + pos_fund
                is_incomplete = bool(pos.get("funding_incomplete", False))
                ms["realized_equity_u"] = round(float(ms.get("realized_equity_u", INIT_CAPITAL_U)) + net_ex_fund, 4)
                ms["taipei_day_pnl"][tday] = round(float(ms["taipei_day_pnl"].get(tday, 0.0)) + net_incl_fund, 4)
                ms["taipei_day_pnl_realtime"][tday] = round(float(ms["taipei_day_pnl_realtime"].get(tday, 0.0)) + net_ex_fund, 4)
                ms["closed_trades_all"] = int(ms.get("closed_trades_all", 0)) + 1
                ms["realized_net_pnl_all_u"] = round(float(ms.get("realized_net_pnl_all_u", 0.0)) + net_incl_fund, 4)
                if is_incomplete:
                    ms["closed_trades_incomplete_funding"] = int(ms.get("closed_trades_incomplete_funding", 0)) + 1
                    ms["incomplete_funding_pnl_u"] = round(float(ms.get("incomplete_funding_pnl_u", 0.0)) + net_incl_fund, 4)
                else:
                    ms["closed_trades_valid"] = int(ms.get("closed_trades_valid", 0)) + 1
                    ms["realized_net_pnl_valid_u"] = round(float(ms.get("realized_net_pnl_valid_u", 0.0)) + net_incl_fund, 4)
                for chk in ms.get("pending_funding_checks", []):
                    if chk["inst_id"] == inst and int(chk["fill_ts_ms"]) == int(pos["fill_ts_ms"]):
                        chk["closed_tday"] = tday
                        chk["closed_net_incl_fund_u"] = round(net_incl_fund, 4)
                        chk["was_already_incomplete"] = is_incomplete
                append_trade_dedup(out_dir, ledger, {
                    "mode": mode_name,
                    "inst_id": inst,
                    "in_ex_usdc_286": pos["in_ex_usdc_286"],
                    "signal_bar_ms": pos["bar_ms"],
                    "fill_ts_ms": pos["fill_ts_ms"],
                    "exit_ts_ms": t30,
                    "entry_px": pos["entry_px"],
                    "exit_px": round(epx, 10),
                    "reason": reason,
                    "net_ex_funding_u": round(net_ex_fund, 4),
                    "fund_u": round(pos_fund, 4),
                    "net_incl_funding_u": round(net_incl_fund, 4),
                    "funding_incomplete": is_incomplete,
                    "funding_interval_hours": round(cur_iv / float(H1_MS), 2),
                })
                del ms["open"][inst]
                closes_count += 1
                cancelled_daily_halt += _cancel_pending_on_daily_halt(ms, tday)

            # 2c. If daily halt already active for tday, cancel remaining pending before fills
            cancelled_daily_halt += _cancel_pending_on_daily_halt(ms, tday)

            # 2d. Process pending fills at t30
            for inst in sorted(list(ms["pending"].keys())):
                if inst not in ms["pending"]:
                    continue
                od = ms["pending"][inst]
                r = bars_by_inst.get(inst, {}).get(t30)
                if r is None:
                    continue
                last_chk = int(od.get("last_checked_ts_ms", int(od["eligible_from_ms"]) - M30_MS))
                if t30 < int(od["eligible_from_ms"]) or t30 <= last_chk or t30 >= int(od["expires_ms"]):
                    continue
                thresh = od["entry_px"] + od["tick_sz"] * (1.0 - 1e-9)
                h = float(r[2])
                if h < thresh:
                    od["last_checked_ts_ms"] = t30
                    continue
                # Filled at t30
                if h >= od["sl_px"]:
                    epx = od["sl_px"] * (1.0 + SLIP_MKT)
                    nt = float(od["est_notional_u"])
                    net_ex_fund = nt * (od["entry_px"] - epx) / od["entry_px"] - nt * MAKER_FEE - nt * (epx / od["entry_px"]) * TAKER_FEE
                    ms["realized_equity_u"] = round(float(ms.get("realized_equity_u", INIT_CAPITAL_U)) + net_ex_fund, 4)
                    ms["taipei_day_pnl"][tday] = round(float(ms["taipei_day_pnl"].get(tday, 0.0)) + net_ex_fund, 4)
                    ms["taipei_day_pnl_realtime"][tday] = round(float(ms["taipei_day_pnl_realtime"].get(tday, 0.0)) + net_ex_fund, 4)
                    ms["closed_trades_all"] = int(ms.get("closed_trades_all", 0)) + 1
                    ms["realized_net_pnl_all_u"] = round(float(ms.get("realized_net_pnl_all_u", 0.0)) + net_ex_fund, 4)
                    ms["closed_trades_valid"] = int(ms.get("closed_trades_valid", 0)) + 1
                    ms["realized_net_pnl_valid_u"] = round(float(ms.get("realized_net_pnl_valid_u", 0.0)) + net_ex_fund, 4)
                    append_trade_dedup(out_dir, ledger, {
                        "mode": mode_name,
                        "inst_id": inst,
                        "in_ex_usdc_286": od["in_ex_usdc_286"],
                        "signal_bar_ms": od["bar_ms"],
                        "fill_ts_ms": t30,
                        "exit_ts_ms": t30,
                        "entry_px": od["entry_px"],
                        "exit_px": round(epx, 10),
                        "reason": "same_bar_sl",
                        "net_ex_funding_u": round(net_ex_fund, 4),
                        "fund_u": 0.0,
                        "net_incl_funding_u": round(net_ex_fund, 4),
                        "funding_incomplete": False,
                    })
                    del ms["pending"][inst]
                    ms["orders_filled"] = int(ms.get("orders_filled", 0)) + 1
                    fills_count += 1
                    closes_count += 1
                    cancelled_daily_halt += _cancel_pending_on_daily_halt(ms, tday)
                else:
                    od_open = dict(od)
                    od_open["fill_ts_ms"] = t30
                    od_open["last_checked_ts_ms"] = t30
                    od_open["fund_u"] = 0.0
                    od_open["settled_fund_ts"] = []
                    od_open["pending_fund_ts"] = []
                    od_open["funding_incomplete"] = False
                    od_open["funding_interval_ms"] = None
                    od_open["last_mark_px"] = float(r[4])
                    ms["open"][inst] = od_open
                    del ms["pending"][inst]
                    ms["orders_filled"] = int(ms.get("orders_filled", 0)) + 1
                    fills_count += 1

        # 3. Expire any pending orders past now_bar_ms even if no 30m bars were returned
        for inst in list(ms["pending"].keys()):
            if now_bar_ms >= int(ms["pending"][inst]["expires_ms"]):
                del ms["pending"][inst]
                expired_count += 1
        cancelled_daily_halt += _cancel_pending_on_daily_halt(ms, taipei_day_str(now_bar_ms))

        # 4. Update MTM equity, peak equity, MDD, early termination, and funding gap rate
        unrealized_u = 0.0
        for inst, pos in ms["open"].items():
            mark = float(pos.get("last_mark_px") or pos["entry_px"])
            nt = float(pos["est_notional_u"])
            unrealized_u += nt * (float(pos["entry_px"]) - mark) / float(pos["entry_px"]) - nt * MAKER_FEE
        mtm_eq = round(float(ms.get("realized_equity_u", INIT_CAPITAL_U)) + unrealized_u, 4)
        peak_eq = max(float(ms.get("peak_mtm_equity_u", INIT_CAPITAL_U)), mtm_eq)
        cur_mdd = round(((peak_eq - mtm_eq) / peak_eq * 100.0) if peak_eq > 0 else 100.0, 4)
        max_mdd = max(float(ms.get("max_mtm_mdd_pct", 0.0)), cur_mdd)
        ms["mtm_equity_u"] = mtm_eq
        ms["peak_mtm_equity_u"] = round(peak_eq, 4)
        ms["mtm_mdd_pct"] = cur_mdd
        ms["max_mtm_mdd_pct"] = round(max_mdd, 4)
        if not ms.get("early_terminated"):
            if max_mdd >= EARLY_TERM_MDD_PCT:
                ms["early_terminated"] = True
                ms["early_term_reason"] = f"mtm_mdd_ge_{EARLY_TERM_MDD_PCT}pct ({max_mdd:.2f}%)"
            elif mtm_eq <= EARLY_TERM_MTM_FLOOR_U:
                ms["early_terminated"] = True
                ms["early_term_reason"] = f"mtm_equity_le_{EARLY_TERM_MTM_FLOOR_U}u ({mtm_eq:.2f} U)"
        f_exp = int(ms.get("funding_events_expected", 0))
        f_mis = int(ms.get("funding_events_missing", 0))
        f_gap_pct = round(100.0 * f_mis / f_exp, 4) if f_exp > 0 else 0.0
        ms["funding_gap_rate_pct"] = f_gap_pct
        if f_gap_pct > FUNDING_GAP_VOID_PCT:
            ms["funding_gap_voided"] = True

    ledger["last_settled_bar_ms"] = now_bar_ms
    return {
        "fills": fills_count,
        "closes": closes_count,
        "expired": expired_count,
        "cancelled_daily_halt": cancelled_daily_halt,
        "stale_gaps": stale_gaps,
        "settle_errors": settle_errors,
    }


def run_one_cycle(
    out_dir: Path,
    ex286_set: Set[str],
    current_bar_ms: int,
    exclude_file: Optional[Path] = None,
    c3_check_fn: Callable[[int], Tuple[bool, str, Dict[str, Any]]] = check_c3_short_gate,
    universe_fn: Optional[Callable[[Set[str]], List[Dict[str, Any]]]] = None,
    fetch_4h_fn: Callable[[str, int], Optional[List[List[Any]]]] = fetch_4h_history,
    fetch_d1_fn: Callable[[str], Set[int]] = fetch_taipei_d1_ts,
    fetch_30m_fn: Callable[[str], List[List[Any]]] = fetch_30m_recent,
    stable_guard_1dutc_fn: Optional[Callable[[str, int], List[List[Any]]]] = None,
) -> Dict[str, Any]:
    now_utc = datetime.now(timezone.utc)
    now_tp = now_utc.astimezone(TAIPEI_TZ)
    extra_excl = load_exclude_file(exclude_file)
    excluded_bases = set(DEFAULT_EXCLUDED_BASES) | extra_excl

    # Step 1: Load, settle chronologically, and IMMEDIATELY atomically persist ledger
    ledger_path = out_dir / "lb1_forward_ledger_state.json"
    ledger = json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.is_file() else empty_ledger()
    settle_stats = settle_ledger(ledger, current_bar_ms, fetch_30m_fn, out_dir)
    atomic_write_json(ledger_path, ledger)

    # Step 2: Check C3 & fetch dynamic pool
    c3_ok, c3_reason, c3_info = c3_check_fn(current_bar_ms)
    fetch_error_count = 0
    universe: List[Dict[str, Any]] = []
    isolated_stables: List[Dict[str, Any]] = []
    pool_fetch_ok = True
    try:
        raw_univ = (universe_fn or fetch_dynamic_live_universe)(excluded_bases)
        universe, isolated_stables = stablecoin_guard(raw_univ, excluded_bases, fetch_1dutc_fn=stable_guard_1dutc_fn)
    except Exception as exc:
        pool_fetch_ok = False
        fetch_error_count += 1
        append_jsonl(out_dir / "lb1_forward_errors.jsonl", {
            "ts_utc": now_utc.isoformat(),
            "bar_ms": current_bar_ms,
            "inst_id": "UNIVERSE",
            "stage": "fetch_dynamic_live_universe",
            "error_type": type(exc).__name__,
            "error_msg": str(exc),
        })

    curr_ids = {u["instId"] for u in universe}
    curr_iso_ids = sorted(x["instId"] for x in isolated_stables)
    if pool_fetch_ok:
        state_path = out_dir / "lb1_forward_pool_state.json"
        prev_ids: Set[str] = set()
        prev_iso_ids: List[str] = []
        if state_path.is_file():
            st_doc = json.loads(state_path.read_text(encoding="utf-8"))
            prev_ids = set(st_doc.get("symbols", []))
            prev_iso_ids = sorted(st_doc.get("isolated_stablecoins", []))
        diff = compute_pool_diff(prev_ids, curr_ids)
        if diff["added"] or diff["removed"] or curr_iso_ids != prev_iso_ids or not state_path.is_file():
            append_jsonl(out_dir / "lb1_forward_pool_changes.jsonl", {
                "ts_utc": now_utc.isoformat(),
                "date_taipei": now_tp.strftime("%Y-%m-%d"),
                "bar_ms": current_bar_ms,
                "exclude_file_used": str(exclude_file) if exclude_file else None,
                "pool_size": len(curr_ids),
                "in_ex_usdc_286_count": len(curr_ids & ex286_set),
                "outside_ex_usdc_286_count": len(curr_ids - ex286_set),
                "isolated_stablecoins": isolated_stables,
                "added": diff["added"],
                "removed": diff["removed"],
            })
            atomic_write_json(state_path, {
                "updated_utc": now_utc.isoformat(),
                "symbols": sorted(curr_ids),
                "isolated_stablecoins": curr_iso_ids,
            })

    raw_candidates: List[Tuple[Dict[str, Any], Dict[str, Any], int]] = []
    blocked_by_taipei_d1_60: List[str] = []
    scanned_symbols_count = 0
    if c3_ok and pool_fetch_ok:
        for idx, u in enumerate(universe, 1):
            inst = u["instId"]
            try:
                # Check taipei_d1_60 listing age first (1 request) or fast 300-bar 4H pre-check
                if fetch_4h_fn is fetch_4h_history:
                    rows300 = public_get("market/candles", {"instId": inst, "bar": "4H", "limit": "300"})
                    if not rows300:
                        fetch_error_count += 1
                        continue
                    scanned_symbols_count += 1
                    s300 = [rows300[k] for k in range(len(rows300) - 1, -1, -1)]
                    s300 = sorted({int(x[0]): x for x in rows300}.values(), key=lambda x: int(x[0]))
                    if len(s300) < LOOKBACK + 3 or str(s300[-1][8]) != "0":
                        continue
                    cur_b, prev_b = s300[-1], s300[-2]
                    bt_chk = int(cur_b[0])
                    # Check taipei_d1_60 on all active symbols so blocked_by_taipei_d1_60_count is exact
                    if u.get("listTimeMs") and (bt_chk - int(u["listTimeMs"])) < (MIN_LISTING_DAYS + 5) * DAY_MS:
                        d1_ts = fetch_d1_fn(inst)
                        dk_chk = (bt_chk + H8_MS) // DAY_MS * DAY_MS - H8_MS
                        if not all((dk_chk - d * DAY_MS) in d1_ts for d in range(1, MIN_LISTING_DAYS + 1)):
                            blocked_by_taipei_d1_60.append(inst)
                            continue
                    else:
                        d1_ts = None
                    # Fast necessary-condition check on prev_b (close_pos <= 0.35 and breakdown below prior 12-bar low)
                    cp_fast = float(prev_b[4])
                    hp_fast, lp_fast = float(prev_b[2]), float(prev_b[3])
                    op_fast = float(cur_b[1])
                    pl_fast = min(float(x[3]) for x in s300[-(LOOKBACK + 2):-2])
                    if hp_fast <= lp_fast or ((cp_fast - lp_fast) / (hp_fast - lp_fast)) > OPT01_MAX_CLOSE_POS or cp_fast >= pl_fast or op_fast >= pl_fast:
                        continue
                    # Candidate passed price-action necessary conditions -> fetch full 600-bar 4H history + 1D for exact EMA55/RSI14 & taipei_d1_60
                    if d1_ts is None:
                        d1_ts = fetch_d1_fn(inst)
                        dk_chk = (bt_chk + H8_MS) // DAY_MS * DAY_MS - H8_MS
                        if not all((dk_chk - d * DAY_MS) in d1_ts for d in range(1, MIN_LISTING_DAYS + 1)):
                            blocked_by_taipei_d1_60.append(inst)
                            continue
                    raw4 = fetch_4h_fn(inst, INDICATOR_BARS)
                    if not raw4 or len(raw4) < 3 or str(raw4[-1][8]) != "0":
                        continue
                    cur_bar, closed_bars = raw4[-1], raw4[:-1]
                else:
                    raw4 = fetch_4h_fn(inst, INDICATOR_BARS)
                    if not raw4 or len(raw4) < 3 or str(raw4[-1][8]) != "0":
                        continue
                    cur_bar, closed_bars = raw4[-1], raw4[:-1]
                    d1_ts = fetch_d1_fn(inst)
                    bt_chk = int(cur_bar[0])
                    dk_chk = (bt_chk + H8_MS) // DAY_MS * DAY_MS - H8_MS
                    if not all((dk_chk - d * DAY_MS) in d1_ts for d in range(1, MIN_LISTING_DAYS + 1)):
                        blocked_by_taipei_d1_60.append(inst)
                        continue
                sig = evaluate_signal(closed_bars, cur_bar, u["tickSz"], d1_ts)
                if sig:
                    raw_candidates.append((u, sig, len(d1_ts)))
            except Exception as exc:
                fetch_error_count += 1
                append_jsonl(out_dir / "lb1_forward_errors.jsonl", {
                    "ts_utc": now_utc.isoformat(),
                    "bar_ms": current_bar_ms,
                    "inst_id": inst,
                    "stage": "scan_4h_or_1d",
                    "error_type": type(exc).__name__,
                    "error_msg": str(exc),
                })
            if idx % 15 == 0 and universe_fn is None:
                time.sleep(0.25)

    raw_candidates.sort(key=lambda x: (x[1]["sort_key"], x[0]["instId"]))

    signals_logged = 0
    ledger_specs = (
        ("cross_1tick",     0,      TTL_HOURS,     "tp_px",     "L-B1"),
        ("delay1bar",       M30_MS, TTL_HOURS,     "tp_px",     "L-B1"),
        ("is4_cross_1tick", 0,      IS4_TTL_HOURS, "is4_tp_px", "I-S4"),
        ("is4_delay1bar",   M30_MS, IS4_TTL_HOURS, "is4_tp_px", "I-S4"),
    )
    for u, sig, d1_len in raw_candidates:
        inst = u["instId"]
        bt = sig["bar_ms"]
        signal_id = f"SIG:{bt}:{inst}"
        gate_result = {}
        for mode_name, offset_ms, ttl_h, tp_key, arm_tag in ledger_specs:
            ok_g, reason_g = check_portfolio_gate(ledger[mode_name], inst, bt)
            exp_ms = bt + int(ttl_h * H1_MS)
            gate_result[mode_name] = {
                "arm": arm_tag,
                "accepted": ok_g,
                "reason": reason_g,
                "ttl_hours": ttl_h,
                "expires_ms": exp_ms,
            }
            if ok_g:
                elig_ms = bt + offset_ms
                ledger[mode_name]["orders_placed"] = int(ledger[mode_name].get("orders_placed", 0)) + 1
                ledger[mode_name]["pending"][inst] = {
                    "signal_id": signal_id,
                    "arm": arm_tag,
                    "inst_id": inst,
                    "in_ex_usdc_286": inst in ex286_set,
                    "bar_ms": bt,
                    "eligible_from_ms": elig_ms,
                    "last_checked_ts_ms": elig_ms - M30_MS,
                    "expires_ms": exp_ms,
                    "entry_px": sig["entry_px"],
                    "tp_px": sig[tp_key],
                    "sl_px": sig["sl_px"],
                    "tick_sz": u["tickSz"],
                    "est_notional_u": sig["est_notional_u"],
                }
        rec = {
            "signal_id": signal_id,
            "ts_utc": now_utc.isoformat(),
            "date_taipei": now_tp.strftime("%Y-%m-%d"),
            "inst_id": inst,
            "tick_sz": u["tickSz"],
            "list_time_ms": u.get("listTimeMs"),
            "listing_days_d1_capped65": d1_len,
            "in_ex_usdc_286": inst in ex286_set,
            "exclude_file_used": str(exclude_file) if exclude_file else None,
            "c3_reason": c3_reason,
            "c3_btc_close": c3_info.get("close_prev"),
            "c3_btc_ema200": c3_info.get("ema200"),
            "portfolio_gate": gate_result,
            **sig,
        }
        append_jsonl(out_dir / "lb1_forward_signals.jsonl", rec)
        signals_logged += 1

    atomic_write_json(ledger_path, ledger)

    today_tp = taipei_day_str(current_bar_ms)

    def _mode_stat(m: str) -> Dict[str, Any]:
        ms = ledger[m]
        pl = int(ms.get("orders_placed", 0))
        fl = int(ms.get("orders_filled", 0))
        return {
            "pending": len(ms["pending"]),
            "open": len(ms["open"]),
            "orders_placed": pl,
            "orders_filled": fl,
            "fill_rate_pct": round(100.0 * fl / pl, 2) if pl > 0 else None,
            "realized_equity_u": ms.get("realized_equity_u", INIT_CAPITAL_U),
            "mtm_equity_u": ms.get("mtm_equity_u", INIT_CAPITAL_U),
            "mtm_mdd_pct": ms.get("mtm_mdd_pct", 0.0),
            "max_mtm_mdd_pct": ms.get("max_mtm_mdd_pct", 0.0),
            "cumulative_fund_u": ms.get("cumulative_fund_u", 0.0),
            "today_taipei_pnl_halt_u": round(float(ms["taipei_day_pnl"].get(today_tp, 0.0)), 4),
            "today_taipei_pnl_realtime_u": round(float(ms.get("taipei_day_pnl_realtime", {}).get(today_tp, 0.0)), 4),
            "funding_events_expected": int(ms.get("funding_events_expected", 0)),
            "funding_events_missing": int(ms.get("funding_events_missing", 0)),
            "funding_non8h_settled_count": int(ms.get("funding_non8h_settled_count", 0)),
            "funding_pending_retries": len(ms.get("pending_funding_checks", [])),
            "funding_gap_rate_pct": ms.get("funding_gap_rate_pct", 0.0),
            "funding_gap_voided": bool(ms.get("funding_gap_voided", False)),
            "closed_trades_valid": int(ms.get("closed_trades_valid", 0)),
            "realized_net_pnl_valid_u": ms.get("realized_net_pnl_valid_u", 0.0),
            "closed_trades_incomplete_funding": int(ms.get("closed_trades_incomplete_funding", 0)),
            "incomplete_funding_pnl_u": ms.get("incomplete_funding_pnl_u", 0.0),
            "closed_trades_all": int(ms.get("closed_trades_all", 0)),
            "realized_net_pnl_all_u": ms.get("realized_net_pnl_all_u", 0.0),
            "early_terminated": bool(ms.get("early_terminated", False)),
            "early_term_reason": ms.get("early_term_reason"),
            "stale_gap_halted": bool(ms.get("stale_gap_halted")),
        }

    summary = {
        "logger_version": "v8.2-LB1-IS4-paired-full-funding-mtm",
        "ts_utc": now_utc.isoformat(),
        "date_taipei": now_tp.strftime("%Y-%m-%d"),
        "bar_ms": current_bar_ms,
        "exclude_file_used": str(exclude_file) if exclude_file else None,
        "pnl_excludes_funding": False,
        "c3_allowed": c3_ok,
        "c3_reason": c3_reason,
        "pool_fetch_ok": pool_fetch_ok,
        "pool_size": len(curr_ids),
        "scanned_symbols_count": scanned_symbols_count,
        "isolated_stablecoins_count": len(isolated_stables),
        "blocked_by_taipei_d1_60_count": len(blocked_by_taipei_d1_60),
        "blocked_by_taipei_d1_60_symbols": sorted(blocked_by_taipei_d1_60),
        "signals_logged": signals_logged,
        "fetch_error_count": fetch_error_count,
        "settle": settle_stats,
        "active_cross_1tick": _mode_stat("cross_1tick"),
        "active_delay1bar": _mode_stat("delay1bar"),
        "active_is4_cross_1tick": _mode_stat("is4_cross_1tick"),
        "active_is4_delay1bar": _mode_stat("is4_delay1bar"),
    }
    append_jsonl(out_dir / "lb1_forward_cycles.jsonl", summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="L-B1 + H13 I-S4 Paired Offline Forward-Test Paper Logger v8.2 (Public Read-Only)")
    parser.add_argument("--out-dir", type=Path, default=Path("./lb1_is4_paired_forward_logs"))
    parser.add_argument("--ex286-file", type=Path, default=Path(__file__).resolve().parent / "ex_usdc_286_symbols.json")
    parser.add_argument("--exclude-file", type=Path, default=None)
    parser.add_argument("--reset-stale-halt", type=str, default=None, help="Auditable manual reset of stale_gap_halted with reason")
    parser.add_argument("--init-paired-v8", action="store_true", help="Archive any existing logs and initialize clean v8.2 paired L-B1 + I-S4 epoch")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--settle-only", action="store_true")
    parser.add_argument("--loop", action="store_true")
    args = parser.parse_args()

    if not any([args.init_paired_v8, args.reset_stale_halt, args.settle_only, args.once, args.loop]):
        parser.print_help()
        return

    lock_fh = acquire_single_instance_lock(args.out_dir)
    try:
        if args.init_paired_v8:
            args.out_dir.mkdir(parents=True, exist_ok=True)
            targets = (
                "lb1_forward_ledger_state.json",
                "lb1_forward_pool_state.json",
                "lb1_forward_pool_changes.jsonl",
                "lb1_forward_cycles.jsonl",
                "lb1_forward_signals.jsonl",
                "lb1_forward_trades.jsonl",
                "lb1_forward_errors.jsonl",
                "lb1_forward_funding_snapshots.jsonl",
                "lb1_forward_funding_settled.jsonl",
            )
            existing = [args.out_dir / fn for fn in targets if (args.out_dir / fn).exists()]
            archive_dir = None
            if existing:
                ts_tag = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
                archive_dir = args.out_dir / f"archive_{ts_tag}"
                archive_dir.mkdir(parents=True, exist_ok=True)
                for fp in existing:
                    shutil.move(str(fp), str(archive_dir / fp.name))
            atomic_write_json(args.out_dir / "lb1_forward_ledger_state.json", empty_ledger())
            print(json.dumps({
                "initialized_v8_paired_epoch": True,
                "logger_version": "v8.2-LB1-IS4-paired-full-funding-mtm",
                "out_dir": str(args.out_dir),
                "archived_files_count": len(existing),
                "archive_dir": str(archive_dir) if archive_dir else None,
            }, ensure_ascii=False))
            return

        if args.reset_stale_halt:
            rec = reset_stale_halt(args.out_dir, args.reset_stale_halt)
            print(json.dumps(rec, ensure_ascii=False))
            return

        ex286_set: Set[str] = set()
        if args.ex286_file.is_file():
            ex286_set = set(json.loads(args.ex286_file.read_text(encoding="utf-8")).get("symbols", []))

        if args.settle_only:
            ledger_path = args.out_dir / "lb1_forward_ledger_state.json"
            ledger = json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.is_file() else empty_ledger()
            now_ms = int(time.time() * 1000)
            st = settle_ledger(ledger, (now_ms // H4_MS) * H4_MS, fetch_30m_recent, args.out_dir)
            atomic_write_json(ledger_path, ledger)
            print(json.dumps(st, ensure_ascii=False))
            return

        if args.once:
            now_ms = int(time.time() * 1000)
            bar_ms = (now_ms // H4_MS) * H4_MS
            res = run_one_cycle(args.out_dir, ex286_set, bar_ms, exclude_file=args.exclude_file)
            print(json.dumps(res, ensure_ascii=False))
            return

        if args.loop:
            last_bar = None
            while True:
                now_ms = int(time.time() * 1000)
                bar_ms = (now_ms // H4_MS) * H4_MS
                if bar_ms != last_bar and (now_ms - bar_ms) >= 5000:
                    res = run_one_cycle(args.out_dir, ex286_set, bar_ms, exclude_file=args.exclude_file)
                    print(json.dumps(res, ensure_ascii=False), flush=True)
                    if res["c3_reason"] in C3_FINAL_REASONS:
                        last_bar = bar_ms
                    else:
                        time.sleep(15)
                time.sleep(5)
            return
    finally:
        try:
            lock_fh.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()