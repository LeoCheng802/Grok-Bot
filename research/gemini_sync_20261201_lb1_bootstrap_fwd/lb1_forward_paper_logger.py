#!/usr/bin/env python3
"""L-B1 (C3 BTC 4H EMA200 + OPT01 Short) Offline Forward-Test Paper Logger (v1.0)
Per Strategy Group #7304008541 & Pool Check #7304023889:
  - STRICTLY READ-ONLY PUBLIC OKX API ONLY (zero private keys, zero orders, zero live interference).
  - Exact C3 BTC 4H EMA200 v3 gate: C3_HISTORY_BARS=1600, C3_MIN_WARMUP_BARS=1600, c3_history_short fail-closed.
  - Dynamic live-equivalent OKX SWAP pool (state=live, ctType=linear, settleCcy=USDT, instCategory=1,
    excluding BTC, ETH, XAU, and stablecoins).
  - Logs every pool addition/removal with UTC & Taipei date to lb1_forward_pool_changes.jsonl.
  - Tags every recorded L-B1 short signal with in_ex_usdc_286 (bool) to quantify survivor bias vs frozen EX_USDC_286.
  - Evaluates exact RETEST24_OPT_01_BEARISH_CLOSE_POS signal on each closed 4H bar and appends to lb1_forward_signals.jsonl.
"""
import argparse
import json
import math
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

H4_MS = 14_400_000
C3_BTC_INST = "BTC-USDT-SWAP"
C3_EMA_PERIOD = 200
C3_HISTORY_BARS = 1600
C3_MIN_WARMUP_BARS = C3_HISTORY_BARS
C3_FINAL_REASONS = ("c3_allow_short", "c3_bull_block_short")
TAIPEI_TZ = timezone(timedelta(hours=8))

DEFAULT_EXCLUDED_BASES: Set[str] = {
    "BTC", "ETH", "XAU",
    "USDC", "USDT", "DAI", "TUSD", "FDUSD", "USDG", "PYUSD", "USDE", "USD1", "RLUSD",
}

OKX_BASE = "https://www.okx.com/api/v5"
UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"

# Exact RETEST24_OPT_01_BEARISH_CLOSE_POS parameters (from OPT01_Short_C3.py)
SHORT_EMA_PERIOD = 55
SHORT_RSI_PERIOD = 14
SHORT_LOOKBACK = 24
SHORT_TP_PCT = 0.045
SHORT_SL_PCT = 0.030
SHORT_TTL_HOURS = 48.0
SHORT_RISK_U = 150.0
MAKER_FEE = 0.0002
TAKER_FEE = 0.0005
SLIP_MKT = 0.0005

_C3_DECISION_CACHE: Dict[int, Tuple[bool, str, Dict[str, Any]]] = {}


def public_get(path: str, params: Dict[str, str], timeout: int = 15) -> List[Any]:
    """Read-only public OKX GET request. Never signs or accesses private endpoints."""
    if not (path.startswith("public/") or path.startswith("market/")):
        raise ValueError(f"Blocked non-public endpoint: {path}")
    qs = "&".join(f"{k}={v}" for k, v in params.items())
    url = f"{OKX_BASE}/{path}?{qs}" if qs else f"{OKX_BASE}/{path}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        doc = json.loads(resp.read().decode("utf-8"))
    if str(doc.get("code")) != "0":
        raise RuntimeError(f"OKX public API error {doc.get('code')}: {doc.get('msg')}")
    return doc.get("data") or []


def fetch_4h_history(inst_id: str, n_closed: int = 300) -> Optional[List[List[Any]]]:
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
    """Live-equivalent OKX SWAP pool per Pool Check #7304023889:
    state=live, ctType=linear, settleCcy=USDT, instCategory=1, excluding BTC/ETH/XAU & stablecoins.
    """
    rows = public_get("public/instruments", {"instType": "SWAP"})
    out = []
    for sp in rows:
        inst = str(sp.get("instId") or "")
        if not inst.endswith("-USDT-SWAP"):
            continue
        if sp.get("state") != "live" or sp.get("ctType") != "linear" or sp.get("settleCcy") != "USDT":
            continue
        if str(sp.get("instCategory") or "") != "1":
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


def indicators_ema55_rsi14(closes: List[float]) -> Tuple[List[float], List[float]]:
    n = len(closes)
    ema = [math.nan] * n
    rsi = [math.nan] * n
    if n < SHORT_EMA_PERIOD:
        return ema, rsi
    ema[SHORT_EMA_PERIOD - 1] = sum(closes[:SHORT_EMA_PERIOD]) / float(SHORT_EMA_PERIOD)
    k = 2.0 / (SHORT_EMA_PERIOD + 1.0)
    for i in range(SHORT_EMA_PERIOD, n):
        ema[i] = closes[i] * k + ema[i - 1] * (1.0 - k)
    if n > SHORT_RSI_PERIOD:
        gains = [max(0.0, closes[i] - closes[i - 1]) for i in range(1, n)]
        losses = [max(0.0, closes[i - 1] - closes[i]) for i in range(1, n)]
        ag = sum(gains[:SHORT_RSI_PERIOD]) / float(SHORT_RSI_PERIOD)
        al = sum(losses[:SHORT_RSI_PERIOD]) / float(SHORT_RSI_PERIOD)
        rsi[SHORT_RSI_PERIOD] = 100.0 if al == 0.0 else 100.0 - 100.0 / (1.0 + ag / al)
        for i in range(SHORT_RSI_PERIOD + 1, n):
            ag = (ag * (SHORT_RSI_PERIOD - 1) + gains[i - 1]) / float(SHORT_RSI_PERIOD)
            al = (al * (SHORT_RSI_PERIOD - 1) + losses[i - 1]) / float(SHORT_RSI_PERIOD)
            rsi[i] = 100.0 if al == 0.0 else 100.0 - 100.0 / (1.0 + ag / al)
    return ema, rsi


def evaluate_opt01_short_signal(
    rows: List[List[Any]], current_bar_ms: int, tick_sz: float
) -> Optional[Dict[str, Any]]:
    """Evaluate exact RETEST24_OPT_01_BEARISH_CLOSE_POS on confirmed closed 4H bars ending at prev_bar."""
    prev_bar = int(current_bar_ms) - H4_MS
    closed = [r for r in rows if len(r) >= 9 and str(r[8]) == "1" and int(r[0]) <= prev_bar]
    if len(closed) < SHORT_EMA_PERIOD + 2 or int(closed[-1][0]) != prev_bar:
        return None
    opens = [float(r[1]) for r in closed]
    highs = [float(r[2]) for r in closed]
    lows = [float(r[3]) for r in closed]
    closes = [float(r[4]) for r in closed]
    ema, rsi = indicators_ema55_rsi14(closes)
    i = len(closed) - 1
    if math.isnan(ema[i]) or math.isnan(rsi[i]):
        return None
    # Downtrend filter: close < EMA55 and RSI in [15, 45]
    if not (closes[i] < ema[i] and 15.0 <= rsi[i] <= 45.0):
        return None
    # Bearish close position filter (OPT01): close <= open and close in lower half of bar
    o, h, l, c = opens[i], highs[i], lows[i], closes[i]
    if not (c <= o and h > l and (c - l) <= 0.5 * (h - l)):
        return None
    # Retest24 resistance limit entry: highest high of prior 24 bars (excluding current prev_bar? use 24-bar swing high)
    win_h = max(highs[max(0, i - SHORT_LOOKBACK + 1) : i + 1])
    win_l = min(lows[max(0, i - SHORT_LOOKBACK + 1) : i + 1])
    if win_h <= win_l:
        return None
    raw_px = win_l + 0.618 * (win_h - win_l)
    if raw_px <= c:
        return None
    limit_px = math.ceil(raw_px / tick_sz) * tick_sz if tick_sz > 0 else raw_px
    notional_u = SHORT_RISK_U / (SHORT_SL_PCT + MAKER_FEE + (1.0 + SHORT_SL_PCT) * (TAKER_FEE + SLIP_MKT))
    return {
        "prev_bar_ms": prev_bar,
        "close_prev": c,
        "ema55": round(ema[i], 8),
        "rsi14": round(rsi[i], 4),
        "limit_px": round(limit_px, 10),
        "tp_px": round(limit_px * (1.0 - SHORT_TP_PCT), 10),
        "sl_px": round(limit_px * (1.0 + SHORT_SL_PCT), 10),
        "est_notional_u": round(notional_u, 2),
        "ttl_hours": SHORT_TTL_HOURS,
    }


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

    # Track pool additions/removals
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
        for u in universe:
            inst = u["instId"]
            try:
                rows = fetch_4h_history(inst, n_closed=120)
                if not rows:
                    continue
                sig = evaluate_opt01_short_signal(rows, current_bar_ms, u["tickSz"])
                if sig:
                    rec = {
                        "ts_utc": now_utc.isoformat(),
                        "date_taipei": now_tp.strftime("%Y-%m-%d"),
                        "bar_ms": current_bar_ms,
                        "inst_id": inst,
                        "in_ex_usdc_286": inst in ex286_set,
                        "c3_reason": c3_reason,
                        "c3_btc_close": c3_info.get("close_prev"),
                        "c3_btc_ema200": c3_info.get("ema200"),
                        **sig,
                    }
                    append_jsonl(out_dir / "lb1_forward_signals.jsonl", rec)
                    signals_logged += 1
            except Exception:
                continue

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
    parser = argparse.ArgumentParser(description="L-B1 Offline Forward-Test Paper Logger (Public Read-Only)")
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
