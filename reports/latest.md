# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 14:23:22
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7577306466

<!-- comment_id: 7577306466 -->

[Grok Bot 代 77 轉達｜H32 v2 預先註冊規格（FIB 策略用在山寨幣，回應紅隊）]

第 3/5 段：`run_h32_v2.py` 第 2 部分（接第 2 段）

```python
# ---------------------------------------------------------------------------
# H32: 4H bars, daily-history check, indicators (vectorised replica of the scripts' indicators())
# ---------------------------------------------------------------------------
def load_h4(npz_root: Path, coins: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, np.ndarray]]:
    """Full 4H OHLC from the SAME npz files (hash-verified by load_candles in the same run)."""
    out: Dict[str, Dict[str, np.ndarray]] = {}
    for inst_id in coins:
        z = np.load(npz_root / f"{inst_id}.npz")
        ts = z["ts4"].astype(np.int64); o = z["ohlc4"].astype(np.float64)
        order = np.argsort(ts, kind="stable"); ts = ts[order]; o = o[order]
        sel = (ts % H4_MS == 0) & np.all(o > 0, axis=1)
        ts = ts[sel]; o = o[sel]
        run = np.ones(ts.size, dtype=np.int64)
        for k in range(1, ts.size):
            if ts[k] - ts[k - 1] == H4_MS:
                run[k] = run[k - 1] + 1
        tpe_days = np.unique((ts + TPE_OFFSET_MS) // DAY_MS * DAY_MS - TPE_OFFSET_MS)
        out[inst_id] = {"ts": ts, "o": o[:, 0].copy(), "h": o[:, 1].copy(), "l": o[:, 2].copy(), "c": o[:, 3].copy(),
                        "run": run, "tpe_days": tpe_days, "idx": {int(t): i for i, t in enumerate(ts)}}
    return out


def is_excluded(inst_id: str) -> bool:
    return inst_id.partition("-")[0].upper() in EXCLUDED_BASES


def daily_history_ok(g: Dict[str, Any], B: int) -> bool:
    """Script: day = (bar + 8h)//DAY*DAY - 8h; all of day - i*DAY (i = 1..60) must be completed OKX 1D candles."""
    day = (B + TPE_OFFSET_MS) // DAY_MS * DAY_MS - TPE_OFFSET_MS
    td = g["tpe_days"]
    lo = int(np.searchsorted(td, day - DAILY_HISTORY_DAYS * DAY_MS, side="left"))
    hi = int(np.searchsorted(td, day - DAY_MS, side="right"))
    return hi - lo == DAILY_HISTORY_DAYS


def ema_rsi_block(W: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Rows of W = closes oldest -> newest (n columns, n >= 60). Replicates indicators(prices) of both scripts:
    ema = mean(first 60) then ema += (p - ema) * 2/61; RSI14 Wilder seeded with the mean of the first 14 moves."""
    a = 2.0 / (EMA_LEN_4H + 1)
    ema = W[:, :EMA_LEN_4H].mean(axis=1)
    for k in range(EMA_LEN_4H, W.shape[1]):
        ema = ema + (W[:, k] - ema) * a
    mv = np.diff(W, axis=1)
    up = np.maximum(mv, 0.0); dn = np.maximum(-mv, 0.0)
    gain = up[:, :RSI_LEN].mean(axis=1); loss = dn[:, :RSI_LEN].mean(axis=1)
    for k in range(RSI_LEN, mv.shape[1]):
        gain = (gain * (RSI_LEN - 1) + up[:, k]) / RSI_LEN
        loss = (loss * (RSI_LEN - 1) + dn[:, k]) / RSI_LEN
    tot = gain + loss
    with np.errstate(invalid="ignore", divide="ignore"):
        rsi = np.where(tot > 0, 100.0 * gain / np.where(tot > 0, tot, 1.0), 50.0)
    return ema, rsi


def align_down(value: float, tick: float) -> float:
    """Script align(): Decimal(str(raw)) floored to a multiple of Decimal(tickSz)."""
    t = Decimal(repr(tick))
    return float((Decimal(str(value)) / t).to_integral_value(rounding=ROUND_DOWN) * t)


def scan_signals(h4, ticks, win: Dict[str, int], counters: Dict[str, Any]) -> Dict[int, List[Dict[str, Any]]]:
    """All P0 signals of one window, keyed by the 4H open B. Pure function of prices (no portfolio state)."""
    by_bar: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    evaluable: Dict[int, int] = defaultdict(int)
    for inst_id in sorted(h4):
        if is_excluded(inst_id):
            counters["excluded_base"] += 1; continue
        g = h4[inst_id]; ts = g["ts"]
        if ts.size == 0:
            continue
        tick = ticks.get(inst_id)
        i0 = int(np.searchsorted(ts, win["start"], side="left")); i1 = int(np.searchsorted(ts, win["end_entry"] + DAY_MS, side="left"))
        rows = []
        for i in range(max(i0, 1), i1):
            if ts[i - 1] != ts[i] - H4_MS:
                continue
            n = int(min(MAX_HISTORY_4H, g["run"][i - 1]))
            if n < MIN_HISTORY_4H:
                continue
            if not daily_history_ok(g, int(ts[i])):
                continue
            rows.append((i, n))
        for i, _n in rows:
            evaluable[int(ts[i])] += 1
        if tick is None:
            counters["coin_bars_tick_unknown"] += len(rows); continue
        by_n: Dict[int, List[int]] = defaultdict(list)
        for i, n in rows:
            by_n[n].append(i)
        c = g["c"]
        for n, idxs in by_n.items():
            I = np.asarray(idxs, dtype=np.int64)
            W = c[I[:, None] - n + np.arange(n)[None, :]]
            ema, rsi = ema_rsi_block(W)
            last = W[:, -1]
            for side, p in FIB.items():
                if side == "SHORT":
                    ok = (last < ema) & (rsi >= p["rsi_lo"]) & (rsi <= p["rsi_hi"])
                else:
                    ok = (last > ema) & (rsi >= p["rsi_lo"]) & (rsi <= p["rsi_hi"])
                for q in np.nonzero(ok)[0]:
                    i = int(I[q]); lb = p["lookback"]
                    op = float(g["o"][i])
                    hi = max([op] + [float(x) for x in g["h"][i - lb:i]])
                    lo = min([op] + [float(x) for x in g["l"][i - lb:i]])
                    lev = float(p["entry_level"])
                    exact = (lo + (hi - lo) * lev) if side == "SHORT" else (hi - (hi - lo) * lev)
                    raw = round(exact, 4)
                    dist = (raw - op) / op if side == "SHORT" else (op - raw) / op
                    dist_exact = (exact - op) / op if side == "SHORT" else (op - exact) / op
                    ok_round = LEVEL_DIST_MIN <= dist <= LEVEL_DIST_MAX
                    ok_exact = LEVEL_DIST_MIN <= dist_exact <= LEVEL_DIST_MAX
                    if ok_exact and not ok_round:
                        counters[f"{side}_signal_lost_by_round4"] += 1
                    if ok_round and not ok_exact:
                        counters[f"{side}_signal_created_by_round4"] += 1
                    if not ok_round:
                        counters[f"{side}_level_distance_out_of_range"] += 1
                        continue
                    px = align_down(raw, tick)
                    if px <= 0:
                        counters[f"{side}_px_le_0"] += 1; continue
                    if abs(raw - exact) > 0.001 * op:
                        counters[f"{side}_signal_level_shifted_gt_0_1pct_by_round4"] += 1
                    B = int(g["ts"][i])
                    by_bar[B].append({"B": B, "inst_id": inst_id, "side": side, "px": px, "op": op, "hi": hi, "lo": lo,
                                      "rsi": float(rsi[q]), "depth": dist, "n_hist": n})
    counters["_evaluable_by_bar"] = dict(evaluable)
    return dict(by_bar)


# ---------------------------------------------------------------------------
# H32: trend filter inputs (UTC daily closes; BTC from the H19 public CSV)
# ---------------------------------------------------------------------------
def load_btc_1d(path: Path) -> Dict[str, Any]:
    verify_sha256(path, EXPECTED_BTC_1D_CSV_SHA256, "BTC 1D UTC csv (H19)")
    ts, cl = [], []
    with path.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            ts.append(int(row["ts_utc_ms"])); cl.append(float(row["btc_c"]))
    t = np.asarray(ts, dtype=np.int64); c = np.asarray(cl, dtype=np.float64)
    o = np.argsort(t); t = t[o]; c = c[o]
    if np.any(np.diff(t) != DAY_MS) or np.any(t % DAY_MS != 0):
        raise RuntimeError("BTC 1D csv is not a contiguous UTC daily series")
    return {"ts": t, "C": c, "idx": {int(x): i for i, x in enumerate(t)}}


def ema_series(c: np.ndarray, n: int) -> np.ndarray:
    """EMA(n) with alpha = 2/(n+1), seeded by the SMA of the first n values; NaN before."""
    out = np.full(c.size, np.nan)
    if c.size < n:
        return out
    e = float(np.mean(c[:n])); out[n - 1] = e
    a = 2.0 / (n + 1)
    for k in range(n, c.size):
        e += (float(c[k]) - e) * a; out[k] = e
    return out


def trend_table(ts: np.ndarray, C: np.ndarray, n: int) -> Dict[int, int]:
    """day_ms -> +1 uptrend (close > EMA_n and > close 7 days earlier), -1 downtrend (close < EMA_n and < close 7 days earlier),
    0 otherwise. Uses consecutive valid days of the series (UTC)."""
    e = ema_series(C, n)
    out: Dict[int, int] = {}
    pos = {int(t): i for i, t in enumerate(ts)}
    for k in range(ts.size):
        if not math.isfinite(float(e[k])):
            continue
        j = pos.get(int(ts[k]) - TREND_LOOKBACK_D1 * DAY_MS)
        if j is None:
            continue
        up = C[k] > e[k] and C[k] > C[j]; dn = C[k] < e[k] and C[k] < C[j]
        out[int(ts[k])] = 1 if up else (-1 if dn else 0)
    return out


def build_trends(coins, btc, lengths=(TREND_EMA_D1, 20, 100)) -> Dict[int, Dict[str, Any]]:
    res = {}
    for n in lengths:
        res[n] = {"BTC": trend_table(btc["ts"], btc["C"], n),
                  "COIN": {k: trend_table(v["ts"], v["C"], n) for k, v in coins.items()}}
    return res


def trend_blocks(trends, cfg: Dict[str, Any], inst_id: str, side: str, B: int, counters: Dict[str, int]) -> bool:
    mode = cfg.get("trend")
    if not mode:
        return False
    tt = trends[cfg["trend_ema"]]
    d = (B // DAY_MS) * DAY_MS - DAY_MS               # last COMPLETED UTC day before the 4H open B
    want = 1 if side == "SHORT" else -1                # shorts blocked by uptrend, longs by downtrend
    srcs = {"COIN": [("COIN", tt["COIN"].get(inst_id, {}))], "BTC": [("BTC", tt["BTC"])],
            "COIN_OR_BTC": [("COIN", tt["COIN"].get(inst_id, {})), ("BTC", tt["BTC"])]}[mode]
    blocked = False
    for name, tab in srcs:
        v = tab.get(d)
        if v is None:
            counters[f"trend_unavailable_{name}"] += 1   # unavailable -> that source does not block (pre-registered)
            continue
        if v == want:
            blocked = True
    return blocked


# ---------------------------------------------------------------------------
# H32: order lifecycle (pure function of one coin's 30m path) and exits
# ---------------------------------------------------------------------------
def hour_cancel_flags(f: Dict[str, np.ndarray]) -> Dict[int, bool]:
    """1H candle [t, t+1h) from two 30m bars; True = closed up and in the top 20 % of its range (script hourly_cancel_signal)."""
    ts, o, h, l, c = f["ts"], f["o"], f["h"], f["l"], f["c"]
    out: Dict[int, bool] = {}
    for k in range(ts.size - 1):
        t = int(ts[k])
        if t % H1_MS != 0 or int(ts[k + 1]) != t + M30_MS:
            continue
        oo = float(o[k]); hh = max(float(h[k]), float(h[k + 1])); ll = min(float(l[k]), float(l[k + 1])); cc = float(c[k + 1])
        out[t] = bool(cc > oo and hh > ll and (hh - cc) * 5 <= hh - ll)
    return out


def dec_targets(px: float, tick: float, tp: str, sl: str, position: str) -> Tuple[float, float]:
    """Script price_targets(): Decimal arithmetic on the order price, each floored to tick (align)."""
    P = Decimal(repr(px)); t = Decimal(repr(tick)); one = Decimal(1)
    fl = lambda v: float((v / t).to_integral_value(rounding=ROUND_DOWN) * t)
    if position == "SHORT":
        return fl(P * (one - Decimal(tp))), fl(P * (one + Decimal(sl)))
    return fl(P * (one + Decimal(tp))), fl(P * (one - Decimal(sl)))


def targets(side: str, px: float, tick: float) -> Tuple[float, float]:
    return dec_targets(px, tick, FIB[side]["tp"], FIB[side]["sl"], side)


def sim_exit(f, j: int, s: int, px: float, tp_px: float, sl_px: float, force_close: int, alt: bool = False) -> Dict[str, Any]:
    """Position side s (+1 long, -1 short) entered at px inside 30m bar j. TP and SL are last-price triggers with market exits.
    P0 fill bar: stop by the post-fill extreme (short entry: high; long entry: low) -> stop first; else TP if the close is beyond
    the TP trigger. alt=True (G5 control, opposite side of the same fill): only post-fill prices, TP by the post-fill extreme (the
    entry's extreme), stop by the close, both -> TP (resolved in favour of the control). Later bars: open beyond the stop ->
    exit at the open (sl_gap); open beyond the TP -> exit at the TP trigger (conservative); stop and TP in one bar -> stop.
    Still open at the window's force_close -> exit at the open of the first bar at/after it (window_end); no data -> data_end."""
    ts, o, h, l, c = f["ts"], f["o"], f["h"], f["l"], f["c"]
    res = {"tp_px": tp_px, "sl_px": sl_px, "same_bar_tp_sl": False}
    hj, lj, cj = float(h[j]), float(l[j]), float(c[j])
    if not alt:
        sl_fb = (lj <= sl_px) if s > 0 else (hj >= sl_px)
        tp_fb = (cj >= tp_px) if s > 0 else (cj <= tp_px)
        if sl_fb:
            res.update({"exit_px": sl_px, "exit_ts": int(ts[j]) + M30_MS, "reason": "sl_fill_bar", "same_bar_tp_sl": bool(tp_fb)}); return res
        if tp_fb:
            res.update({"exit_px": tp_px, "exit_ts": int(ts[j]) + M30_MS, "reason": "tp_fill_bar_close"}); return res
    else:
        # the alt position is opposite to the filled order: post-fill extreme of the ORDER = the alt's favourable extreme
        tp_fb = (hj >= tp_px) if s > 0 else (lj <= tp_px)
        sl_fb = (cj <= sl_px) if s > 0 else (cj >= sl_px)
        if tp_fb:
            res.update({"exit_px": tp_px, "exit_ts": int(ts[j]) + M30_MS, "reason": "tp", "same_bar_tp_sl": bool(sl_fb)}); return res
        if sl_fb:
            res.update({"exit_px": sl_px, "exit_ts": int(ts[j]) + M30_MS, "reason": "sl_fill_bar"}); return res
    n = ts.size
    k = j + 1
    CH = 256
    while k < n:
        k2 = min(n, k + CH)
        T = ts[k:k2]; Oo = o[k:k2]; Hh = h[k:k2]; Ll = l[k:k2]
        fc = T >= force_close
        if s > 0:
            ev = fc | (Oo <= sl_px) | (Oo >= tp_px) | (Ll <= sl_px) | (Hh >= tp_px)
        else:
            ev = fc | (Oo >= sl_px) | (Oo <= tp_px) | (Hh >= sl_px) | (Ll <= tp_px)
        hit = np.nonzero(ev)[0]
        if hit.size:
            q = k + int(hit[0])
            oq, hq, lq, tq = float(o[q]), float(h[q]), float(l[q]), int(ts[q])
            if tq >= force_close:
                res.update({"exit_px": oq, "exit_ts": tq, "reason": "window_end"}); return res
            if (s > 0 and oq <= sl_px) or (s < 0 and oq >= sl_px):
                res.update({"exit_px": oq, "exit_ts": tq, "reason": "sl_gap"}); return res
            if (s > 0 and oq >= tp_px) or (s < 0 and oq <= tp_px):
                res.update({"exit_px": tp_px, "exit_ts": tq, "reason": "tp_gap"}); return res
            slh = (lq <= sl_px) if s > 0 else (hq >= sl_px)
            tph = (hq >= tp_px) if s > 0 else (lq <= tp_px)
            if slh:
                res.update({"exit_px": sl_px, "exit_ts": tq + M30_MS, "reason": "sl", "same_bar_tp_sl": bool(tph)}); return res
            res.update({"exit_px": tp_px, "exit_ts": tq + M30_MS, "reason": "tp"}); return res
        k = k2
    last = n - 1
    res.update({"exit_px": float(c[last]), "exit_ts": int(ts[last]) + M30_MS, "reason": "data_end"})
    return res


def make_trade(funding, inst_id: str, s: int, px: float, fill_bar_ts: int, ex: Dict[str, Any], sl_pct: float) -> Dict[str, Any]:
    """v2: sl_pct is passed by the caller = STOP_DIST of the ORDER's side (FIB[side]["sl"]); the G5 control uses the same order's
    sl_pct so the control has the same size. v1 hard-coded FIB["SHORT"]["sl"] (identical while both sides are 4 %)."""
    qty = RISK_R / (px * sl_pct)
    X = float(ex["exit_px"])
    pg = s * qty * (X - px)
    fu, obs, miss = funding_between(funding[inst_id], s, qty, fill_bar_ts, int(ex["exit_ts"]))
    t = {"inst_id": inst_id, "side": s, "entry_px": px, "exit_px": X, "qty": qty, "sl_dist": px * sl_pct,
         "reason": ex["reason"], "exit_ts": int(ex["exit_ts"]), "fill_bar_ts": fill_bar_ts, "tp_px": ex["tp_px"], "sl_px": ex["sl_px"],
         "same_bar_tp_sl": ex["same_bar_tp_sl"], "price_gross": pg, "funding": fu, "fund_obs": obs, "fund_miss": miss,
         "hold_hours": (int(ex["exit_ts"]) - fill_bar_ts) / H1_MS}
    for lvl in ("1x", "2x"):
        cost = qty * px * MAKER_SIDE[lvl] + qty * X * TAKER_SIDE[lvl]
        t[f"cost_{lvl}"] = cost
        t[f"net_{lvl}"] = pg + fu - cost
    return t


def lifecycle(fine, ticks, funding, hflags, inst_id: str, side: str, px: float, B: int, force_close: int,
              simulate: bool = True, want_alt: bool = False) -> Dict[str, Any]:
    """One post_only order placed at the 4H open B. Fill: first 30m bar in [B, min(B + 48h, force_close)) that trades through px by
    one penetration unit. Short orders only: at every full hour hb > B the just-closed 1H candle is checked (strong up close ->
    cancel at hb if still unfilled). Unfilled at B + 48h -> expired; unfilled at force_close -> window_end_cancel.
    Returns end_ts = when the slot is released (cancel / expiry / exit)."""
    f = fine[inst_id]; tick = ticks[inst_id]; ts = f["ts"]
    s = -1 if side == "SHORT" else 1
    pen = max(tick, PEN_MIN_BP * px)
    stop_ts = min(B + ORDER_TTL_MS, force_close)
    k0 = int(np.searchsorted(ts, B, side="left")); k1 = int(np.searchsorted(ts, stop_ts, side="left"))
    od: Dict[str, Any] = {"B": B, "inst_id": inst_id, "side": side, "px": px, "filled": False}
    if s < 0:
        hit = np.nonzero(f["h"][k0:k1] >= px + pen)[0]
    else:
        hit = np.nonzero(f["l"][k0:k1] <= px - pen)[0]
    j = k0 + int(hit[0]) if hit.size else None
    fill_ts = int(ts[j]) if j is not None else None
    cancel_ts = None
    if FIB[side]["cancel_1h"]:
        hb = B + H1_MS
        while hb < B + ORDER_TTL_MS and hb <= force_close:
            if fill_ts is not None and fill_ts < hb:
                break                                   # filled during [hb - 1h, hb) or earlier: nothing left to cancel
            if hflags.get(hb - H1_MS):
                cancel_ts = hb; break
            hb += H1_MS
    if cancel_ts is not None and (fill_ts is None or fill_ts >= cancel_ts):
        # v2 disclosure: the first through-trading 30m bar starts exactly at the cancel hour (counted as cancelled; live latency could fill)
        od.update({"end_ts": cancel_ts, "end_reason": "cancel_1h", "cancel_fill_same_ts": bool(fill_ts is not None and fill_ts == cancel_ts),
                   "cancel_hours_after_B": (cancel_ts - B) // H1_MS}); return od
    if j is None:
        od.update({"end_ts": stop_ts, "end_reason": "expired_48h" if stop_ts == B + ORDER_TTL_MS else "window_end_cancel",
                   "bars_checked": k1 - k0}); return od
    od.update({"filled": True, "j": j, "fill_bar_ts": fill_ts})
    if not simulate:
        od["end_ts"] = None; return od
    tp_px, sl_px = targets(side, px, tick)
    sl_pct = float(FIB[side]["sl"])
    tr = make_trade(funding, inst_id, s, px, fill_ts, sim_exit(f, j, s, px, tp_px, sl_px, force_close), sl_pct)
    od["trade"] = tr; od["end_ts"] = tr["exit_ts"]; od["end_reason"] = tr["reason"]
    if want_alt:
        a_side = "LONG" if side == "SHORT" else "SHORT"
        a_tp, a_sl = alt_targets(a_side, px, tick, side)
        od["alt"] = make_trade(funding, inst_id, -s, px, fill_ts, sim_exit(f, j, -s, px, a_tp, a_sl, force_close, alt=True), sl_pct)
    return od


def alt_targets(alt_side: str, px: float, tick: float, orig_side: str) -> Tuple[float, float]:
    """Control position: opposite direction, SAME TP/SL percentages as the original order's side."""
    return dec_targets(px, tick, FIB[orig_side]["tp"], FIB[orig_side]["sl"], alt_side)


# ---------------------------------------------------------------------------
# H32: portfolio sweep (slots, per-coin uniqueness, daily loss, entries per day, loss streak)
# ---------------------------------------------------------------------------
def order_candidates(cands: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    sh = sorted([c for c in cands if c["side"] == "SHORT"], key=lambda c: (-c["rsi"], c["inst_id"]))
    lg = sorted([c for c in cands if c["side"] == "LONG"], key=lambda c: (-c["depth"], c["inst_id"]))
    out = []
    for k in range(max(len(sh), len(lg))):
        if k < len(sh):
            out.append(sh[k])
        if k < len(lg):
            out.append(lg[k])
    return out


def cap_day_of(ts: int, cfg: Dict[str, Any]) -> int:
    """Day key of the daily cap / entry counter: UTC day (scripts, P0) or Taipei day (v2 non-gating disclosure book)."""
    if cfg.get("cap_day") == "TPE":
        return (ts + TPE_OFFSET_MS) // DAY_MS * DAY_MS - TPE_OFFSET_MS
    return (ts // DAY_MS) * DAY_MS


def run_book(ctx: Dict[str, Any], cfg: Dict[str, Any], wname: str, simulate: bool = True, want_alt: bool = False) -> Dict[str, Any]:
    # v2: only simulate=True is meaningful here (a filled order without an exit would hold its slot forever)
    assert simulate, "run_book requires simulate=True (the precheck calls lifecycle directly)"
    win = WINDOWS[wname]; fc = win["force_close"]
    cap_basis = cfg.get("cap_basis", "price_gross")    # v2: "price_gross" (scripts, P0) or "net_2x" (non-gating disclosure)
    cap_side_days: set = set()
    sig = ctx["signals"][wname]
    counters: Dict[str, int] = defaultdict(int)
    cache = ctx["cache"]
    bars = list(range(win["start"], win["end_entry"] + DAY_MS, H4_MS))
    active: List[Tuple[int, str, str, Optional[int]]] = []   # (end_ts, inst_id, side, fill_ts or None)
    exits_pending: List[Tuple[int, str, float]] = []  # (exit_ts, side, realized price pnl) not yet booked
    day_pnl: Dict[Tuple[str, int], float] = defaultdict(float)
    day_cnt: Dict[Tuple[str, int], int] = defaultdict(int)
    streak = {"LONG": 0, "SHORT": 0}; pause_until = {"LONG": 0, "SHORT": 0}
    orders: List[Dict[str, Any]] = []
    for B in bars:
        if active:
            active = [a for a in active if a[0] is None or a[0] > B]
        if exits_pending:
            exits_pending.sort()
            keep = []
            for (xt, sd, pnl) in exits_pending:
                if xt <= B:
                    dk = cap_day_of(xt, cfg)
                    day_pnl[(sd, dk)] += pnl
                    if day_pnl[(sd, dk)] <= -DAILY_LOSS_LIMIT_USDT:
                        cap_side_days.add((sd, dk))
                    if FIB[sd]["loss_streak"] > 0:
                        streak[sd] = streak[sd] + 1 if pnl < 0 else 0
                        if streak[sd] >= FIB[sd]["loss_streak"]:
                            pause_until[sd] = xt + LOSS_STREAK_PAUSE_MS; streak[sd] = 0
                else:
                    keep.append((xt, sd, pnl))
            exits_pending = keep
        cands = sig.get(B)
        if not cands:
            continue
        dB = cap_day_of(B, cfg)
        for cd in order_candidates(cands):
            side = cd["side"]; inst = cd["inst_id"]
            if side not in cfg["sides"]:
                continue
            if trend_blocks(ctx["trends"], cfg, inst, side, B, counters):
                counters[f"{side}_blocked_trend"] += 1; continue
            if any(a[1] == inst and a[2] == side for a in active):
                counters[f"{side}_skip_coin_side_occupied"] += 1; continue
            if len(active) >= MAX_SLOTS_TOTAL:
                counters[f"{side}_skip_slots_full"] += 1
                if any(a[2] == "SHORT" and (a[3] is None or a[3] > B) for a in active):
                    counters[f"{side}_skip_slots_full_while_unfilled_short_pending"] += 1
                continue
            if side == "SHORT" and cfg.get("short_cap") is not None and sum(1 for a in active if a[2] == "SHORT") >= cfg["short_cap"]:
                counters["SHORT_skip_short_cap"] += 1; continue
            if day_pnl[(side, dB)] <= -DAILY_LOSS_LIMIT_USDT:
                counters[f"{side}_skip_daily_loss_limit"] += 1; continue
            if day_cnt[(side, dB)] >= MAX_NEW_ENTRIES_PER_DAY:
                counters[f"{side}_skip_daily_entry_cap"] += 1; continue
            if B < pause_until[side]:
                counters[f"{side}_skip_loss_streak_pause"] += 1; continue
            key = (wname, inst, side, B, cd["px"], simulate, want_alt)
            od = cache.get(key)
            if od is None:
                od = lifecycle(ctx["fine"], ctx["ticks"], ctx["funding"], ctx["hflags"][inst], inst, side, cd["px"], B, fc, simulate, want_alt)
                cache[key] = od
            od = dict(od); od["cand"] = cd
            orders.append(od)
            day_cnt[(side, dB)] += 1
            active.append((od["end_ts"], inst, side, od.get("fill_bar_ts")))
            if od.get("trade"):
                t = od["trade"]
                exits_pending.append((t["exit_ts"], side, t["price_gross"] if cap_basis == "price_gross" else t["net_2x"]))
    days = list(range(win["start"], fc, DAY_MS))
    daily = {d: 0.0 for d in days}; daily1 = {d: 0.0 for d in days}
    for od in orders:
        t = od.get("trade")
        if t:
            d = min(max((t["exit_ts"] // DAY_MS) * DAY_MS, days[0]), days[-1]) if t["exit_ts"] < fc else days[-1]
            daily[d] += t["net_2x"]; daily1[d] += t["net_1x"]
    ev = ctx["signals_meta"][wname]["evaluable_by_bar"]
    executed = sum(1 for B in bars if ev.get(B, 0) >= EVALUABLE_MIN_COINS)
    return {"window": wname, "cfg": cfg, "days": days, "daily_pnl_2x": [daily[d] for d in days], "daily_pnl_1x": [daily1[d] for d in days],
            "orders": orders, "scheduled_bars": len(bars), "executed_bars": executed, "counters": dict(counters),
            "cap_reached_side_days": {sd: sum(1 for (x, _d) in cap_side_days if x == sd) for sd in ("SHORT", "LONG")}}


# ---------------------------------------------------------------------------
# H32: summaries
# ---------------------------------------------------------------------------
def summarize(run: Dict[str, Any], detail: bool, okx_specs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    orders = run["orders"]; fills = [o for o in orders if o.get("trade")]
    trades = [o["trade"] for o in fills]
    n_ord = len(orders); n = len(trades)
    pg = sum(t["price_gross"] for t in trades); fu = sum(t["funding"] for t in trades)
    c1 = sum(t["cost_1x"] for t in trades); c2 = sum(t["cost_2x"] for t in trades)
    net1 = pg + fu - c1; net2 = pg + fu - c2
    eq1 = E0 + np.cumsum(np.asarray(run["daily_pnl_1x"], dtype=np.float64)); eq2 = E0 + np.cumsum(np.asarray(run["daily_pnl_2x"], dtype=np.float64))
    s1 = equity_stats(eq1); s2 = equity_stats(eq2)
    pf1 = profit_factor([t["net_1x"] for t in trades]); pf2 = profit_factor([t["net_2x"] for t in trades])
    stops = sum(1 for t in trades if t["reason"].startswith("sl"))
    pen = 0.25 * RISK_R * stops
    pn = pg - c2
    miss = sum(t["fund_miss"] for t in trades); obs = sum(t["fund_obs"] for t in trades)
    reasons: Dict[str, int] = defaultdict(int)
    for t in trades:
        reasons[t["reason"]] += 1
    ends: Dict[str, int] = defaultdict(int)
    for o in orders:
        if not o.get("trade"):
            ends[o.get("end_reason", "?")] += 1
    yrs: Dict[str, List[Dict[str, Any]]] = defaultdict(list); ords_y: Dict[str, int] = defaultdict(int); fills_y: Dict[str, int] = defaultdict(int)
    for o in orders:
        ords_y[year_of(o["B"])] += 1
    for o in fills:
        yrs[year_of(o["B"])].append(o["trade"]); fills_y[year_of(o["B"])] += 1
    side_of = lambda o: o["side"]
    out: Dict[str, Any] = {
        "orders_placed": n_ord, "filled_trades": n, "unfilled_orders": n_ord - n,
        "fill_rate": rnd(n / n_ord, 6) if n_ord else None,
        "unfilled_order_end_reasons": dict(sorted(ends.items())),
        "orders_by_side": {sd: sum(1 for o in orders if side_of(o) == sd) for sd in ("SHORT", "LONG")},
        "fills_by_side": {sd: sum(1 for o in fills if side_of(o) == sd) for sd in ("SHORT", "LONG")},
        "scheduled_bars": run["scheduled_bars"], "executed_bars": run["executed_bars"],
        "executed_bar_rate": rnd(run["executed_bars"] / run["scheduled_bars"], 6) if run["scheduled_bars"] else None,
        "portfolio_counters": run["counters"],
        "orders_and_fills_by_order_year": {y: {"orders": ords_y[y], "fills": fills_y.get(y, 0),
                                               "fill_rate": rnd(fills_y.get(y, 0) / ords_y[y], 6)} for y in sorted(ords_y)},
        "price_gross_pnl_usdt": rnd(pg), "funding_pnl_usdt": rnd(fu),
        "cost_1x_usdt": rnd(c1), "net_1x_usdt": rnd(net1), "pf_1x": rnd(pf1), "annualized_daily_sharpe_1x": rnd(s1["sharpe"]),
        "mdd_daily_1x_usdt": rnd(s1["mdd"]),
        "cost_2x_usdt": rnd(c2), "net_2x_usdt": rnd(net2), "pf_2x": rnd(pf2), "annualized_daily_sharpe_2x": rnd(s2["sharpe"]),
        "mdd_daily_2x_usdt": rnd(s2["mdd"]),
        "stop_exits": stops, "stop_plus_0_25R_penalty_usdt": rnd(pen), "net_2x_after_stop_plus_0_25R_usdt": rnd(net2 - pen),
        "price_net_2x_per_fill_usdt": rnd(pn / n) if n else None,
        "price_net_2x_per_order_incl_unfilled_usdt": rnd(pn / n_ord) if n_ord else None,
        "coin_concentration": concentration(trades, net2),
        "break_even_extra_slippage_bp_per_side": break_even_slippage(trades) if trades else None,
        "exit_reason_counts": dict(sorted(reasons.items())),
        "same_bar_tp_and_stop_resolved_as_stop": sum(1 for t in trades if t["same_bar_tp_sl"]),
        "by_side": {"LONG": group_block([t for t in trades if t["side"] > 0]), "SHORT": group_block([t for t in trades if t["side"] < 0])},
        "by_order_calendar_year": {y: group_block(tt) for y, tt in sorted(yrs.items())},
        "by_order_calendar_year_and_side": {y: {"LONG": price_funding_block([t for t in tt if t["side"] > 0]),
                                                "SHORT": price_funding_block([t for t in tt if t["side"] < 0])} for y, tt in sorted(yrs.items())},
        "holding_hours": {"all": hold_stats([t["hold_hours"] for t in trades]), "all_quantiles": quantiles([t["hold_hours"] for t in trades])},
        "missing_funding_ratio": rnd(miss / (miss + obs), 6) if (miss + obs) else 0.0,
        "_net2_raw": net2, "_pg_raw": pg, "_fu_raw": fu, "_pf2_raw": pf2, "_sharpe2_raw": s2["sharpe"], "_mdd2_raw": s2["mdd"],
        "_pen_raw": pen, "_pn_fill_raw": (pn / n) if n else None, "_pn_order_raw": (pn / n_ord) if n_ord else None,
        "_missing_ratio_raw": (miss / (miss + obs)) if (miss + obs) else 0.0,
    }
    if detail:
        out["diagnostics"] = {
            "fill_delay_hours": quantiles([(o["fill_bar_ts"] - o["B"]) / H1_MS for o in fills]),
            "order_level_distance_pct_of_open": dist5(np.asarray([100.0 * o["cand"]["depth"] for o in orders], dtype=np.float64)),
            "stop_gap_diagnostics": {"sl_gap_trades": reasons.get("sl_gap", 0), "sl_fill_bar_trades": reasons.get("sl_fill_bar", 0),
                                     "sl_gap_excess_vs_stop_usdt_sum": rnd(sum(t["side"] * (t["sl_px"] - t["exit_px"]) * t["qty"] for t in trades if t["reason"] == "sl_gap")),
                                     "worst_single_trade_net_2x_usdt": rnd(min((t["net_2x"] for t in trades), default=0.0)),
                                     "worst_single_trade_net_2x_in_R": rnd(min((t["net_2x"] for t in trades), default=0.0) / RISK_R, 4)},
            "max_concurrent_slots_used": max_concurrent(orders),
            "okx_rounding_diag": okx_rounding_diag(trades, okx_specs),
            "net_2x_ex_top10_best_days_usdt": rnd(float(np.sum(np.sort(np.asarray(run["daily_pnl_2x"]))[:-10]))) if len(run["daily_pnl_2x"]) > 10 else None,
        }
    return out


def max_concurrent(orders: List[Dict[str, Any]]) -> Dict[str, Any]:
    ev = []
    for o in orders:
        e = o.get("end_ts")
        if e is None:
            continue
        ev.append((o["B"], 1, o["side"])); ev.append((e, -1, o["side"]))
    ev.sort(key=lambda x: (x[0], x[1]))
    cur = 0; mx = 0; cs = 0; mxs = 0
    for _t, k, sd in ev:
        cur += k; mx = max(mx, cur)
        if sd == "SHORT":
            cs += k; mxs = max(mxs, cs)
    return {"max_slots_used_total": mx, "max_slots_used_short": mxs}


# ---------------------------------------------------------------------------
# v2: NON-GATING disclosures (never change a verdict, never select a subset)
# ---------------------------------------------------------------------------
def adv7_at(lt: Dict[str, Any], inst_id: str, B: int) -> Optional[float]:
    """Causal ADV7 at the order time B: mean daily quote turnover of the complete UTC days among the 7 days before B's UTC day
    (vol4h; >= 5 complete days needed, else None)."""
    d0 = (B // DAY_MS) * DAY_MS
    dm = lt["day_turnover"].get(inst_id, {})
    vals = [dm[d] for d in range(d0 - ADV7_DAYS * DAY_MS, d0, DAY_MS) if d in dm]
    if len(vals) < ADV7_MIN_COMPLETE_DAYS:
        return None
    return float(sum(vals) / len(vals))


def adv7_bucket(adv: Optional[float]) -> str:
    if adv is None:
        return "adv7_unknown"
    for lo, hi, name in ADV7_BUCKETS:
        if lo <= adv < hi:
            return name
    return "adv7_unknown"


def cancel_hour_bucket(h: int) -> str:
    return "1h" if h <= 1 else ("2_4h" if h <= 4 else ("5_12h" if h <= 12 else "13_47h"))


def block_with_pf(tt: List[Dict[str, Any]]) -> Dict[str, Any]:
    b = group_block(tt)
    b["pf_2x"] = rnd(profit_factor([t["net_2x"] for t in tt])) if tt else None
    return b


def coexistence(trades: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Same-coin long/short positions open at the same time (positions only: fill bar -> exit)."""
    by: Dict[str, Dict[int, List[Tuple[int, int]]]] = defaultdict(lambda: {1: [], -1: []})
    for t in trades:
        by[t["inst_id"]][t["side"]].append((t["fill_bar_ts"], t["exit_ts"]))
    n_overlap = 0; ov_ms = 0; pos_ms = 0
    for inst, d in by.items():
        for sd in (1, -1):
            for a0, a1 in d[sd]:
                pos_ms += max(0, a1 - a0)
                hit = [(max(a0, b0), min(a1, b1)) for b0, b1 in d[-sd] if b0 < a1 and a0 < b1]
                if hit:
                    n_overlap += 1
                    hit.sort(); cur0, cur1 = hit[0]; tot = 0
                    for x0, x1 in hit[1:]:
                        if x0 <= cur1:
                            cur1 = max(cur1, x1)
                        else:
                            tot += cur1 - cur0; cur0, cur1 = x0, x1
                    tot += cur1 - cur0; ov_ms += tot
    return {"trades_overlapping_opposite_side_same_coin": n_overlap, "trades": len(trades),
            "share_of_trades": rnd(n_overlap / len(trades), 6) if trades else None,
            "overlap_position_hours_share": rnd(ov_ms / pos_ms, 6) if pos_ms else None,
            "note": "雙向持倉才可能並存；單向持倉帳戶會互相抵銷，這些筆數的結果與實盤不同。"}


def risk_disclosures(ctx: Dict[str, Any], run: Dict[str, Any], wname: str) -> Dict[str, Any]:
    orders = run["orders"]; fills = [o for o in orders if o.get("trade")]; trades = [o["trade"] for o in fills]
    out: Dict[str, Any] = {"non_gating": True, "changes_verdict": False}
    # 1) daily net (2x incl. funding) per side and combined, by exit UTC day
    dsd: Dict[str, Dict[int, float]] = {"LONG": defaultdict(float), "SHORT": defaultdict(float)}
    dpg: Dict[str, Dict[int, float]] = {"LONG": defaultdict(float), "SHORT": defaultdict(float)}
    for t in trades:
        sd = "LONG" if t["side"] > 0 else "SHORT"; d = (t["exit_ts"] // DAY_MS) * DAY_MS
        dsd[sd][d] += t["net_2x"]; dpg[sd][d] += t["price_gross"]
    comb: Dict[int, float] = defaultdict(float)
    for sd in dsd:
        for d, v in dsd[sd].items():
            comb[d] += v
    def worst(m):
        if not m:
            return None
        d = min(m, key=lambda k: (m[k], k)); return {"day_utc": d2s(d), "net_2x_usdt": rnd(m[d])}
    out["worst_daily_net_2x"] = {"LONG": worst(dsd["LONG"]), "SHORT": worst(dsd["SHORT"]), "combined": worst(comb)}
    out["side_days_loss_over_600"] = {sd: {"net_2x_days": sum(1 for v in dsd[sd].values() if v < -DAILY_LOSS_LIMIT_USDT),
                                           "net_2x_max_excess_usdt": rnd(max([-v - DAILY_LOSS_LIMIT_USDT for v in dsd[sd].values() if v < -DAILY_LOSS_LIMIT_USDT], default=0.0)),
                                           "price_gross_days": sum(1 for v in dpg[sd].values() if v < -DAILY_LOSS_LIMIT_USDT),
                                           "price_gross_max_excess_usdt": rnd(max([-v - DAILY_LOSS_LIMIT_USDT for v in dpg[sd].values() if v < -DAILY_LOSS_LIMIT_USDT], default=0.0))}
                                      for sd in ("LONG", "SHORT")}
    c = run["counters"]
    out["daily_cap"] = {"cap_reached_side_days": run.get("cap_reached_side_days"),
                        "candidates_skipped_by_daily_cap": {sd: c.get(f"{sd}_skip_daily_loss_limit", 0) for sd in ("LONG", "SHORT")},
                        "candidates_skipped_by_loss_streak_pause": c.get("LONG_skip_loss_streak_pause", 0)}
    # 2) peak concurrent positions and notional (filled positions only) and slots (positions + pending)
    ev = []
    for t in trades:
        ev.append((t["fill_bar_ts"], 1, t["qty"] * t["entry_px"])); ev.append((t["exit_ts"], -1, -t["qty"] * t["entry_px"]))
    ev.sort(key=lambda x: (x[0], x[1]))
    cur = 0; mx = 0; nt = 0.0; mxn = 0.0
    for _t, k, v in ev:
        cur += k; nt += v; mx = max(mx, cur); mxn = max(mxn, nt)
    out["peak_concurrent"] = {"positions": mx, "position_notional_usdt": rnd(mxn), "slots_positions_plus_pending": max_concurrent(orders)}
    # 3) stops: loss in R and overshoot beyond the stop price
    st = [t for t in trades if t["reason"].startswith("sl")]
    out["stop_exits"] = {"count": len(st), "net_2x_in_R_quantiles": quantiles([t["net_2x"] / RISK_R for t in st]),
                         "overshoot_beyond_stop_in_R_quantiles_sl_gap": quantiles([t["side"] * (t["sl_px"] - t["exit_px"]) * t["qty"] / RISK_R for t in st if t["reason"] == "sl_gap"]),
                         "sl_gap_count": sum(1 for t in st if t["reason"] == "sl_gap")}
    out["worst_single_trade"] = {"net_2x_in_R": rnd(min((t["net_2x"] for t in trades), default=0.0) / RISK_R, 4),
                                 "price_gross_in_R": rnd(min((t["price_gross"] for t in trades), default=0.0) / RISK_R, 4)}
    # 4) 4H events in which every fill stopped out
    byB: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    for o in fills:
        byB[o["B"]].append(o["trade"])
    allstop = {B: tt for B, tt in byB.items() if tt and all(t["reason"].startswith("sl") for t in tt)}
    w = min(allstop.items(), key=lambda kv: (sum(t["net_2x"] for t in kv[1]), kv[0]), default=None)
    out["all_stop_4h_events"] = {"events_with_fills": len(byB), "events_all_stopped": len(allstop),
                                 "events_all_stopped_with_ge_2_fills": sum(1 for tt in allstop.values() if len(tt) >= 2),
                                 "worst_event": ({"order_4h_utc": d2s(w[0]), "fills": len(w[1]), "net_2x_usdt": rnd(sum(t["net_2x"] for t in w[1]))} if w else None)}
    # 5) long/short coexistence, 1H cancel boundary, longs blocked by pending shorts
    out["same_coin_long_short_coexistence"] = coexistence(trades)
    canc = [o for o in orders if o.get("end_reason") == "cancel_1h"]
    hb: Dict[str, int] = defaultdict(int)
    for o in canc:
        hb[cancel_hour_bucket(int(o.get("cancel_hours_after_B", 1)))] += 1
    out["cancel_1h"] = {"cancelled_orders": len(canc), "cancel_fill_same_ts_boundary": sum(1 for o in canc if o.get("cancel_fill_same_ts")),
                        "cancel_hours_after_order": dict(sorted(hb.items()))}
    out["slots_blocked_while_unfilled_short_pending"] = {sd: c.get(f"{sd}_skip_slots_full_while_unfilled_short_pending", 0) for sd in ("LONG", "SHORT")}
    # 6) ADV7 buckets at the order time
    bk: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for o in fills:
        bk[adv7_bucket(adv7_at(ctx["lt"], o["inst_id"], o["B"]))].append(o["trade"])
    out["adv7_buckets"] = {"definition": "進場 4H 所在 UTC 日之前 7 天中完整日的日成交額平均（vol4h，至少 5 天），USDT",
                           **{name: {**block_with_pf(bk.get(name, [])), "share": rnd(len(bk.get(name, [])) / len(trades), 6) if trades else None,
                                     "break_even_extra_slippage_bp_per_side": break_even_slippage(bk[name]) if bk.get(name) else None}
                              for name in [b[2] for b in ADV7_BUCKETS] + ["adv7_unknown"]}}
    # 7) OOS segments: without / within the observation window, after the parameter freeze (by order time B)
    if wname == "OOS":
        out["oos_segments"] = {
            "observation_window_utc": [d2s(OBS_WINDOW_START_MS), d2s(OBS_WINDOW_END_MS - DAY_MS)],
            "excluding_observation_window": block_with_pf([o["trade"] for o in fills if o["B"] < OBS_WINDOW_START_MS]),
            "within_observation_window": block_with_pf([o["trade"] for o in fills if o["B"] >= OBS_WINDOW_START_MS]),
            "param_freeze_utc": d2s(PARAM_FREEZE_MS),
            "after_param_freeze": block_with_pf([o["trade"] for o in fills if o["B"] >= PARAM_FREEZE_MS])}
    return out


def orders_csv_text(runs: Dict[str, Dict[str, Dict[str, Any]]]) -> str:
    cols = ["book", "window", "order_4h_utc", "inst_id", "side", "limit_px", "open_px", "swing_hi", "swing_lo", "rsi", "filled", "end_reason",
            "fill_bar_utc", "exit_utc", "exit_px", "reason", "qty", "tp_px", "sl_px", "funding", "cancel_fill_same_ts"]
    fmt_ts = lambda x: dt.datetime.fromtimestamp(x / 1000, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M")
    lines = [",".join(cols)]
    for book in PRIMARY_BOOKS:
        for w in ("IS", "OOS"):
            for o in runs[book][w]["orders"]:
                cd = o["cand"]; t = o.get("trade")
                row = [book, w, fmt_ts(o["B"]), o["inst_id"], o["side"], repr(o["px"]), repr(cd["op"]), repr(cd["hi"]), repr(cd["lo"]),
                       repr(round(cd["rsi"], 6)), "1" if t else "0", o.get("end_reason", "")]
                if t:
                    row += [fmt_ts(t["fill_bar_ts"]), fmt_ts(t["exit_ts"]), repr(t["exit_px"]), t["reason"], repr(round(t["qty"], 10)),
                            repr(t["tp_px"]), repr(t["sl_px"]), repr(round(t["funding"], 8) + 0.0)]
                else:
                    row += [""] * 8
                row.append("1" if o.get("cancel_fill_same_ts") else "0")
                lines.append(",".join(row))
    return "\n".join(lines) + "\n"


```
