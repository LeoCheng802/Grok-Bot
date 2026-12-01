#!/usr/bin/env python3
"""L-B1 (C3 BTC 4H EMA200 + OPT01 Short) Offline Forward-Test Paper Logger (v2.0)
Per Strategy Group #7304930526, Pool Check #7304933407, and Risk Management #7304941984:
  - STRICTLY READ-ONLY PUBLIC OKX API ONLY (zero private keys, zero orders, zero live interference).
  - Exact OPT01_Short_C3.py (sim_50k_v3) signal engine:
      LOOKBACK=12, EMA55 (600-bar warmup), RSI14 in [20, 40], close_pos <= 0.35,
      cp < pl and op < pl, raw_px = pl * 0.9995, dist in [0, 15%], align_tick_str,
      contiguous closed-bar check, taipei_d1_60 (bar=1D, limit=65), SL=5%, TP=5%, TTL=24h.
  - Exact C3 BTC 4H EMA200 v3 gate: C3_HISTORY_BARS=1600, C3_MIN_WARMUP_BARS=1600, c3_history_short fail-closed.
  - Dynamic live-equivalent OKX SWAP pool (state=live, ctType=linear, settleCcy=USDT, instCategory=1,
    excluding OPT01 DEFAULT_EXCLUDED_BASES), logs pool additions/removals, tags in_ex_usdc_286 & listing_days_d1.
  - Tracks BOTH cross_1tick (bar_open) and delay1bar hypothetical fills for every logged signal.
  - Honest User-Agent header; recommended to run on a separate IP/machine from live trading bots.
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
from typing import Any, Dict, List, Optional, Set, Tuple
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
MAKER_FEE = 0.0002
TAKER_FEE = 0.0005
SLIP_MKT = 0.0005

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
USER_AGENT = "GrokBot-LB1-ForwardPaperLogger/2.0 (offline-public-research)"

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
    """Exact OPT01_Short_C3.py 1D Taipei daily candle fetch (bar='1D', limit='65')."""
    rows = public_get("market/candles", {"instId": inst_id, "bar": "1D", "limit": "65"})
    return {int(x[0]) for x in rows if len(x) > 8 and str(x[8]) == "1"}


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
    """Verbatim OPT01_Short_C3.py align_tick_str."""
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
    """Verbatim OPT01_Short_C3.py evaluate_signal (sim_50k_v3)."""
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
    tp_px = entry_px * (1.0 - TP_PCT)
    sl_px = entry_px * (1.0 + SL_PCT)
    notional_u = RISK_PER_TRADE_U / (SL_PCT + MAKER_FEE + (1.0 + SL_PCT) * (TAKER_FEE + SLIP_MKT))
    return {
        "sort_key": -rp,
        "bar_ms": bt,
        "entry_px": entry_px,
        "entry_px_str": px_str,
        "raw_px": raw_px,
        "tp_px": tp_px,
        "sl_px": sl_px,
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
    """Exact C3 BTC 4H EMA200 short gate (v3): requires >= 1600 contiguous closed 4H bars."""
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


def fetch_dynamic_live_universe() -> List[Dict[str, Any]]:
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
        if base in DEFAULT_EXCLUDED_BASES:
            continue
        out.append({"instId": inst, "tickSz": float(sp["tickSz"]), "maxLever": float(sp.get("lever") or 10.0)})
    out.sort(key=lambda x: x["instId"])
    return out


def compute_pool_diff(prev_pool: Set[str], curr_pool: Set[str]) -> Dict[str, List[str]]:
    return {
        "added": sorted(curr_pool - prev_pool),
        "removed": sorted(prev_pool - curr_pool),
    }


def evaluate_dual_hypothetical_fill(
    entry_px: float, tick_sz: float, bar_ms: int, bars_30m: List[List[Any]]
) -> Dict[str, Dict[str, Any]]:
    """Evaluate hypothetical short limit fill on confirmed 30m bars under BOTH cross_1tick and delay1bar.
    Short cross_1tick requires high >= entry_px + tick_sz * (1 - 1e-9).
    """
    exp_ms = int(bar_ms) + TTL_HOURS * H1_MS
    thresh = entry_px + tick_sz * (1.0 - 1e-9)
    res = {}
    for mode_name, min_ts in [("cross_1tick", int(bar_ms)), ("delay1bar", int(bar_ms) + M30_MS)]:
        filled_ts = None
        for r in sorted(bars_30m, key=lambda x: int(x[0])):
            if len(r) < 9 or str(r[8]) != "1":
                continue
            ts = int(r[0])
            if ts < min_ts or ts >= exp_ms:
                continue
            if float(r[2]) >= thresh:
                filled_ts = ts
                break
        if filled_ts is not None:
            res[mode_name] = {"status": "filled", "fill_ts_ms": filled_ts, "fill_px": entry_px}
        else:
            max_seen = max((int(r[0]) for r in bars_30m if len(r) >= 9 and str(r[8]) == "1"), default=0)
            st = "expired" if max_seen >= exp_ms - M30_MS else "pending"
            res[mode_name] = {"status": st, "fill_ts_ms": None, "fill_px": None}
    return res


def append_jsonl(path: Path, record: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def run_one_cycle(out_dir: Path, ex286_set: Set[str], current_bar_ms: int) -> Dict[str, Any]:
    now_utc = datetime.now(timezone.utc)
    now_tp = now_utc.astimezone(TAIPEI_TZ)
    c3_ok, c3_reason, c3_info = check_c3_short_gate(current_bar_ms)
    universe = fetch_dynamic_live_universe()
    curr_ids = {u["instId"] for u in universe}

    state_path = out_dir / "lb1_forward_pool_state.json"
    prev_ids: Set[str] = set()
    if state_path.is_file():
        prev_ids = set(json.loads(state_path.read_text(encoding="utf-8")).get("symbols", []))
    diff = compute_pool_diff(prev_ids, curr_ids)
    if diff["added"] or diff["removed"] or not state_path.is_file():
        append_jsonl(out_dir / "lb1_forward_pool_changes.jsonl", {
            "ts_utc": now_utc.isoformat(),
            "date_taipei": now_tp.strftime("%Y-%m-%d"),
            "bar_ms": current_bar_ms,
            "pool_size": len(curr_ids),
            "in_ex_usdc_286_count": len(curr_ids & ex286_set),
            "outside_ex_usdc_286_count": len(curr_ids - ex286_set),
            "added": diff["added"],
            "removed": diff["removed"],
        })
        state_path.write_text(json.dumps({"updated_utc": now_utc.isoformat(), "symbols": sorted(curr_ids)}, indent=2), encoding="utf-8")

    signals_logged = 0
    if c3_ok:
        for idx, u in enumerate(universe, 1):
            inst = u["instId"]
            try:
                raw4 = fetch_4h_history(inst, n_closed=INDICATOR_BARS)
                if not raw4 or len(raw4) < 3 or str(raw4[-1][8]) != "0":
                    continue
                cur_bar, closed_bars = raw4[-1], raw4[:-1]
                d1_ts = fetch_taipei_d1_ts(inst)
                sig = evaluate_signal(closed_bars, cur_bar, u["tickSz"], d1_ts)
                if sig:
                    bt = sig["bar_ms"]
                    rec = {
                        "ts_utc": now_utc.isoformat(),
                        "date_taipei": now_tp.strftime("%Y-%m-%d"),
                        "inst_id": inst,
                        "tick_sz": u["tickSz"],
                        "in_ex_usdc_286": inst in ex286_set,
                        "listing_days_d1": len(d1_ts),
                        "c3_reason": c3_reason,
                        "c3_btc_close": c3_info.get("close_prev"),
                        "c3_btc_ema200": c3_info.get("ema200"),
                        "hypothetical_fills": {
                            "cross_1tick": {"status": "pending", "eligible_from_ms": bt, "expires_ms": bt + TTL_HOURS * H1_MS},
                            "delay1bar": {"status": "pending", "eligible_from_ms": bt + M30_MS, "expires_ms": bt + TTL_HOURS * H1_MS},
                        },
                        **sig,
                    }
                    append_jsonl(out_dir / "lb1_forward_signals.jsonl", rec)
                    signals_logged += 1
            except Exception:
                continue
            if idx % 15 == 0:
                time.sleep(0.25)

    summary = {
        "ts_utc": now_utc.isoformat(),
        "date_taipei": now_tp.strftime("%Y-%m-%d"),
        "bar_ms": current_bar_ms,
        "c3_allowed": c3_ok,
        "c3_reason": c3_reason,
        "pool_size": len(curr_ids),
        "signals_logged": signals_logged,
    }
    append_jsonl(out_dir / "lb1_forward_cycles.jsonl", summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="L-B1 Offline Forward-Test Paper Logger v2 (Public Read-Only)")
    parser.add_argument("--out-dir", type=Path, default=Path("./lb1_forward_logs"), help="Output directory for JSONL logs")
    parser.add_argument("--ex286-file", type=Path, default=Path(__file__).resolve().parent / "ex_usdc_286_symbols.json")
    parser.add_argument("--once", action="store_true", help="Run a single 4H cycle check and exit")
    parser.add_argument("--loop", action="store_true", help="Continuously log at each new 4H bar open")
    args = parser.parse_args()

    ex286_set: Set[str] = set()
    if args.ex286_file.is_file():
        ex286_set = set(json.loads(args.ex286_file.read_text(encoding="utf-8")).get("symbols", []))

    if args.once:
        now_ms = int(time.time() * 1000)
        bar_ms = (now_ms // H4_MS) * H4_MS
        res = run_one_cycle(args.out_dir, ex286_set, bar_ms)
        print(json.dumps(res, ensure_ascii=False))
        return

    if args.loop:
        last_bar = None
        while True:
            now_ms = int(time.time() * 1000)
            bar_ms = (now_ms // H4_MS) * H4_MS
            if bar_ms != last_bar and (now_ms - bar_ms) >= 5000:
                res = run_one_cycle(args.out_dir, ex286_set, bar_ms)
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
