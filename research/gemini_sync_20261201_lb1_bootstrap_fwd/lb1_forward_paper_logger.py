#!/usr/bin/env python3
"""L-B1 (C3 BTC 4H EMA200 + OPT01 Short) Offline Forward-Test Paper Logger (v3.0)
Per Strategy Group #7305251471, Pool Check #7305251327, and Risk Management #7305252663:
  - STRICTLY READ-ONLY PUBLIC OKX API ONLY (zero private keys, zero orders, zero live interference).
  - Exact OPT01_Short_C3.py (sim_50k_v3) signal engine + tick-aligned TP/SL (floor to tick_sz).
  - Exact C3 BTC 4H EMA200 v3 gate: C3_HISTORY_BARS=1600, C3_MIN_WARMUP_BARS=1600, c3_history_short fail-closed.
  - Dynamic live-equivalent OKX SWAP pool + stablecoin_guard + --exclude-file + listTime + in_ex_usdc_286.
  - Built-in dual parallel paper ledgers (cross_1tick AND delay1bar) wired into run_one_cycle:
      enforces L-B1 portfolio limits (max_slots=12, Taipei daily loss -600 U, same-symbol lock),
      settles fills, 24h order expiry, and SL/TP exits via public 30m candles into lb1_forward_trades.jsonl.
  - Explicit error logging into lb1_forward_errors.jsonl + per-cycle fetch_error_count / settle_error_count.
  - Honest User-Agent header; run on a separate machine/IP from live trading bots.
"""
import argparse
import json
import math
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
USER_AGENT = "GrokBot-LB1-ForwardPaperLogger/3.0 (offline-public-research)"

_C3_DECISION_CACHE: Dict[int, Tuple[bool, str, Dict[str, Any]]] = {}


def public_get(path: str, params: Dict[str, str], timeout: int = 15) -> List[Any]:
    """Read-only public OKX GET request. Never signs or accesses private endpoints."""
    if not (path.startswith("public/") or path.startswith("market/")):
        raise ValueError(f"Blocked non-public endpoint: {path}")
    qs = "&".join(f"{k}={v}" for k, v in params.items())
    url = f"{OKX_BASE}/{path}?{qs}" if qs else f"{OKX_BASE}/{path}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        doc = json.loads(resp.read().decode("utf-8"))
    if str(doc.get("code")) != "0":
        raise RuntimeError(f"OKX public API error {doc.get('code')}: {doc.get('msg')}")
    return doc.get("data") or []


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


def fetch_30m_recent(inst_id: str, limit: int = 100) -> List[List[Any]]:
    return public_get("market/candles", {"instId": inst_id, "bar": "30m", "limit": str(limit)})


def load_exclude_file(path: Optional[Path]) -> Set[str]:
    """Verbatim OPT01_Short_C3.py load_exclude_file (fail-closed if unreadable)."""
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
    """Verbatim OPT01_Short_C3.py stablecoin_guard: isolates unlisted USD-named coins with 30d range < 5%."""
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
    """Verbatim OPT01_Short_C3.py calc_indicators."""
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
    """Verbatim OPT01_Short_C3.py align_tick_str (floor to tick)."""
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
    """Verbatim OPT01_Short_C3.py evaluate_signal (sim_50k_v3) with tick-aligned TP/SL."""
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
        "sl_px": float(sl_px_str),
        "sl_px_str": sl_px_str,
        "est_notional_u": round(notional_u, 2),
        "ttl_hours": TTL_HOURS,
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


def empty_ledger() -> Dict[str, Any]:
    return {
        "cross_1tick": {"pending": {}, "open": {}, "taipei_day_pnl": {}},
        "delay1bar": {"pending": {}, "open": {}, "taipei_day_pnl": {}},
    }


def check_portfolio_gate(mode_state: Dict[str, Any], inst_id: str, bar_ms: int) -> Tuple[bool, str]:
    """Enforce L-B1 portfolio limits: same-symbol lock, 12 max slots, Taipei daily -600 U stop."""
    if inst_id in mode_state["open"] or inst_id in mode_state["pending"]:
        return False, "same_inst_active"
    active_slots = len(set(mode_state["open"].keys()) | set(mode_state["pending"].keys()))
    if active_slots >= MAX_SLOTS:
        return False, "max_slots_12"
    tday = taipei_day_str(bar_ms)
    if float(mode_state["taipei_day_pnl"].get(tday, 0.0)) <= -DAILY_LOSS_LIMIT_U:
        return False, "taipei_daily_loss_600"
    return True, "accepted"


def settle_ledger(
    ledger: Dict[str, Any],
    now_bar_ms: int,
    fetch_30m_fn: Callable[[str], List[List[Any]]],
    out_dir: Path,
) -> Dict[str, int]:
    """Settle pending orders (fill / 24h expiry) and open positions (SL / TP) for BOTH cross_1tick and delay1bar."""
    needed_insts: Set[str] = set()
    for m in ("cross_1tick", "delay1bar"):
        needed_insts.update(ledger[m]["pending"].keys())
        needed_insts.update(ledger[m]["open"].keys())

    bars_cache: Dict[str, List[List[Any]]] = {}
    settle_errors = 0
    for inst in sorted(needed_insts):
        try:
            raw30 = fetch_30m_fn(inst)
            bars_cache[inst] = sorted(
                [r for r in raw30 if len(r) >= 9 and str(r[8]) == "1"],
                key=lambda x: int(x[0]),
            )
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

    fills_count = 0
    closes_count = 0
    expired_count = 0

    for mode_name in ("cross_1tick", "delay1bar"):
        ms = ledger[mode_name]
        # 1. Settle open positions (SL first on same-bar collision)
        for inst in list(ms["open"].keys()):
            pos = ms["open"][inst]
            bars30 = bars_cache.get(inst)
            if not bars30:
                continue
            for r in bars30:
                t30 = int(r[0])
                if t30 <= pos["fill_ts_ms"]:
                    continue
                o, h, l = float(r[1]), float(r[2]), float(r[3])
                slh = h >= pos["sl_px"]
                tph = l <= pos["tp_px"]
                if not slh and not tph:
                    continue
                if slh:
                    epx = (o if o >= pos["sl_px"] else pos["sl_px"]) * (1.0 + SLIP_MKT)
                    reason = "sl_gap_open" if o >= pos["sl_px"] else "sl"
                else:
                    epx = pos["tp_px"] * (1.0 + SLIP_MKT)
                    reason = "tp"
                nt = float(pos["est_notional_u"])
                ef = nt * MAKER_FEE
                xf = nt * (epx / pos["entry_px"]) * TAKER_FEE
                gross = nt * (pos["entry_px"] - epx) / pos["entry_px"]
                net_ex_fund = gross - ef - xf
                tday = taipei_day_str(t30)
                ms["taipei_day_pnl"][tday] = round(float(ms["taipei_day_pnl"].get(tday, 0.0)) + net_ex_fund, 4)
                append_jsonl(out_dir / "lb1_forward_trades.jsonl", {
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
                    "note": "funding excluded in live 30m settlement; reconcile with OKX funding history for full net",
                })
                del ms["open"][inst]
                closes_count += 1
                break

        # 2. Settle pending orders (fill or 24h expire)
        for inst in list(ms["pending"].keys()):
            od = ms["pending"][inst]
            bars30 = bars_cache.get(inst)
            if not bars30:
                if now_bar_ms >= od["expires_ms"]:
                    del ms["pending"][inst]
                    expired_count += 1
                continue
            min_ts = od["eligible_from_ms"]
            exp_ms = od["expires_ms"]
            thresh = od["entry_px"] + od["tick_sz"] * (1.0 - 1e-9)
            filled_bar = None
            for r in bars30:
                t30 = int(r[0])
                if t30 < min_ts or t30 >= exp_ms:
                    continue
                if float(r[2]) >= thresh:
                    filled_bar = r
                    break
            if filled_bar is not None:
                t30 = int(filled_bar[0])
                h = float(filled_bar[2])
                if h >= od["sl_px"]:
                    # Same-bar SL on fill bar
                    epx = od["sl_px"] * (1.0 + SLIP_MKT)
                    nt = float(od["est_notional_u"])
                    net_ex_fund = nt * (od["entry_px"] - epx) / od["entry_px"] - nt * MAKER_FEE - nt * (epx / od["entry_px"]) * TAKER_FEE
                    tday = taipei_day_str(t30)
                    ms["taipei_day_pnl"][tday] = round(float(ms["taipei_day_pnl"].get(tday, 0.0)) + net_ex_fund, 4)
                    append_jsonl(out_dir / "lb1_forward_trades.jsonl", {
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
                    })
                    closes_count += 1
                else:
                    od_open = dict(od)
                    od_open["fill_ts_ms"] = t30
                    ms["open"][inst] = od_open
                del ms["pending"][inst]
                fills_count += 1
            elif now_bar_ms >= exp_ms:
                del ms["pending"][inst]
                expired_count += 1

    return {
        "fills": fills_count,
        "closes": closes_count,
        "expired": expired_count,
        "settle_errors": settle_errors,
    }


def append_jsonl(path: Path, record: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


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

    # Load & settle dual parallel ledgers BEFORE scanning new signals
    ledger_path = out_dir / "lb1_forward_ledger_state.json"
    ledger = json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.is_file() else empty_ledger()
    settle_stats = settle_ledger(ledger, current_bar_ms, fetch_30m_fn, out_dir)

    c3_ok, c3_reason, c3_info = c3_check_fn(current_bar_ms)
    raw_univ = (universe_fn or fetch_dynamic_live_universe)(excluded_bases)
    universe, isolated_stables = stablecoin_guard(raw_univ, excluded_bases, fetch_1dutc_fn=stable_guard_1dutc_fn)
    curr_ids = {u["instId"] for u in universe}

    state_path = out_dir / "lb1_forward_pool_state.json"
    prev_ids: Set[str] = set()
    if state_path.is_file():
        prev_ids = set(json.loads(state_path.read_text(encoding="utf-8")).get("symbols", []))
    diff = compute_pool_diff(prev_ids, curr_ids)
    if diff["added"] or diff["removed"] or isolated_stables or not state_path.is_file():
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
        state_path.write_text(json.dumps({"updated_utc": now_utc.isoformat(), "symbols": sorted(curr_ids)}, indent=2), encoding="utf-8")

    raw_candidates: List[Tuple[Dict[str, Any], Dict[str, Any], int]] = []
    fetch_error_count = 0
    if c3_ok:
        for idx, u in enumerate(universe, 1):
            inst = u["instId"]
            try:
                raw4 = fetch_4h_fn(inst, INDICATOR_BARS)
                if not raw4 or len(raw4) < 3 or str(raw4[-1][8]) != "0":
                    continue
                cur_bar, closed_bars = raw4[-1], raw4[:-1]
                d1_ts = fetch_d1_fn(inst)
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

    # Sort identically to OPT01_Short_C3.py (sort_key = -rsi14 ascending, tie-break instId)
    raw_candidates.sort(key=lambda x: (x[1]["sort_key"], x[0]["instId"]))

    signals_logged = 0
    for u, sig, d1_len in raw_candidates:
        inst = u["instId"]
        bt = sig["bar_ms"]
        gate_result = {}
        for mode_name, offset_ms in (("cross_1tick", 0), ("delay1bar", M30_MS)):
            ok_g, reason_g = check_portfolio_gate(ledger[mode_name], inst, bt)
            gate_result[mode_name] = {"accepted": ok_g, "reason": reason_g}
            if ok_g:
                ledger[mode_name]["pending"][inst] = {
                    "inst_id": inst,
                    "in_ex_usdc_286": inst in ex286_set,
                    "bar_ms": bt,
                    "eligible_from_ms": bt + offset_ms,
                    "expires_ms": bt + TTL_HOURS * H1_MS,
                    "entry_px": sig["entry_px"],
                    "tp_px": sig["tp_px"],
                    "sl_px": sig["sl_px"],
                    "tick_sz": u["tickSz"],
                    "est_notional_u": sig["est_notional_u"],
                }
        rec = {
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

    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    ledger_path.write_text(json.dumps(ledger, indent=2, ensure_ascii=False), encoding="utf-8")

    summary = {
        "ts_utc": now_utc.isoformat(),
        "date_taipei": now_tp.strftime("%Y-%m-%d"),
        "bar_ms": current_bar_ms,
        "exclude_file_used": str(exclude_file) if exclude_file else None,
        "c3_allowed": c3_ok,
        "c3_reason": c3_reason,
        "pool_size": len(curr_ids),
        "isolated_stablecoins_count": len(isolated_stables),
        "signals_logged": signals_logged,
        "fetch_error_count": fetch_error_count,
        "settle": settle_stats,
        "active_cross_1tick": {"pending": len(ledger["cross_1tick"]["pending"]), "open": len(ledger["cross_1tick"]["open"])},
        "active_delay1bar": {"pending": len(ledger["delay1bar"]["pending"]), "open": len(ledger["delay1bar"]["open"])},
    }
    append_jsonl(out_dir / "lb1_forward_cycles.jsonl", summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="L-B1 Offline Forward-Test Paper Logger v3 (Public Read-Only)")
    parser.add_argument("--out-dir", type=Path, default=Path("./lb1_forward_logs"))
    parser.add_argument("--ex286-file", type=Path, default=Path(__file__).resolve().parent / "ex_usdc_286_symbols.json")
    parser.add_argument("--exclude-file", type=Path, default=None, help="Optional extra excluded base symbols (matches OPT01 --exclude-file)")
    parser.add_argument("--once", action="store_true", help="Run a single 4H cycle (settle + scan) and exit")
    parser.add_argument("--settle-only", action="store_true", help="Only settle pending orders & open positions and exit")
    parser.add_argument("--loop", action="store_true", help="Continuously run at each new 4H bar open")
    args = parser.parse_args()

    ex286_set: Set[str] = set()
    if args.ex286_file.is_file():
        ex286_set = set(json.loads(args.ex286_file.read_text(encoding="utf-8")).get("symbols", []))

    if args.settle_only:
        ledger_path = args.out_dir / "lb1_forward_ledger_state.json"
        ledger = json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.is_file() else empty_ledger()
        now_ms = int(time.time() * 1000)
        st = settle_ledger(ledger, (now_ms // H4_MS) * H4_MS, fetch_30m_recent, args.out_dir)
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        ledger_path.write_text(json.dumps(ledger, indent=2, ensure_ascii=False), encoding="utf-8")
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

    parser.print_help()


if __name__ == "__main__":
    main()
