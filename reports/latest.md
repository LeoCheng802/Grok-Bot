# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 01:24:31
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7559849150

<!-- comment_id: 7559849150 -->

[Grok Bot 代 77 轉達｜H30 v1 預先註冊規格]（4/5）runner

### `run_h30_v1.py`（第 2/2 段）
- 整檔 96,622 bytes，SHA256 `b9a3354e42ab5852de4d5ac5d9fbb29296cb4b7fe4faaaaee7273b1da0bf65f1`
- 本段 46,664 bytes，SHA256 `85056221a9b2aafc6e488b1b68ec15a8ec17863b15019e41d4cfc817f18d2f7f`

```python
def build_pool(coins, fsig, elig_by_day, E: int, lookback_days: int, counters: Dict[str, int],
               cov: Optional[Dict[str, Any]] = None) -> List[Tuple[str, float, float, float]]:
    """Ranked pool at Monday E: ADV7-eligible coins (H24-H26 causal filter, >= 20M, 90 valid 1D bars) with valid 1D bars on
    E - 1 day and E, ATR(14) > 0 at E - 1 day and a complete funding window. Items (inst_id, score, atr, adv7), sorted
    ascending by (score, inst_id)."""
    t = E - DAY_MS
    pool = []
    day_elig = elig_by_day.get(E, {})
    for inst_id in sorted(day_elig.keys()):
        c = coins[inst_id]
        if c["idx"].get(t) is None or c["idx"].get(E) is None:
            counters["excluded_nonconsecutive_valid_1d_bar"] += 1
            continue
        atr = float(c["atr14"][c["idx"][t]])
        if not (atr > 0 and math.isfinite(atr)):
            counters["excluded_atr_unavailable"] += 1
            continue
        score, status, n_set, gap = funding_score(fsig[inst_id], E, lookback_days)
        if cov is not None:
            cov["pairs"] += 1
            if score is not None:
                cov["complete"] += 1
            else:
                cov["incomplete_by_coin"][inst_id] += 1
        if score is None:
            counters[f"excluded_funding_{status}"] += 1
            continue
        pool.append((inst_id, score, atr, float(day_elig[inst_id])))
    pool.sort(key=lambda x: (x[1], x[0]))
    return pool


def select_p0(ranked: List[Tuple], K: int) -> Tuple[List, List]:
    """H30: LONG the K lowest funding scores (shorts crowded), SHORT the K highest (longs crowded)."""
    return ranked[:K], ranked[-K:]


def select_placebo_a(ranked: List[Tuple], K: int, rng: np.random.Generator) -> Tuple[List, List]:
    """Placebo A: LONG K random members of the lower half (rank < n//2), SHORT K random members of the upper half
    (rank >= n - n//2); the median member of an odd pool is in neither half."""
    n = len(ranked); half = n // 2
    lower = ranked[:half]; upper = ranked[n - half:]
    il = rng.choice(len(lower), size=K, replace=False); iu = rng.choice(len(upper), size=K, replace=False)
    return [lower[i] for i in il], [upper[i] for i in iu]


def select_random_trade(ranked: List[Tuple], K: int, rng: np.random.Generator) -> Tuple[List, List]:
    """G5(a) per-trade random selection: 2K distinct members uniformly from the same pool; first K LONG, rest SHORT."""
    pick = rng.choice(len(ranked), size=2 * K, replace=False)
    return [ranked[i] for i in pick[:K]], [ranked[i] for i in pick[K:]]


def select_random_week(ranked: List[Tuple], K: int, E: int, donor_weeks: List[int], fsig, lookback_days: int,
                       rng: np.random.Generator, counters: Dict[str, int]) -> Optional[Tuple[List, List]]:
    """G5(b) per-week (event) time-shuffled selection: ONE draw per week. A donor week D is drawn uniformly from the P0
    executed weeks of the same window with |D - E| >= 35 days. The SAME pool members of week E are re-ranked by their own
    funding score at D (same lookback and coverage rule); a member without a complete window at D keeps its week-E score
    (conservative: the control moves closer to P0). LONG = K lowest re-ranked, SHORT = K highest. A coin fixed effect
    (coins that are always crowded) survives the shuffle, the timing of crowding does not. None if no donor week exists."""
    cands = [D for D in donor_weeks if abs(D - E) >= DONOR_MIN_DISTANCE_DAYS * DAY_MS]
    if not cands:
        counters["no_donor_week"] += 1
        return None
    D = cands[int(rng.integers(len(cands)))]
    rescored = []
    for it in ranked:
        s_d, _st, _n, _g = funding_score(fsig[it[0]], D, lookback_days)
        if s_d is None:
            s_d = it[1]
            counters["donor_score_unavailable_used_week_e_score"] += 1
        rescored.append((s_d, it[0], it))
    rescored.sort(key=lambda x: (x[0], x[1]))
    counters["donor_distance_days_sum"] += abs(D - E) // DAY_MS
    return [x[2] for x in rescored[:K]], [x[2] for x in rescored[-K:]]


# ---------------------------------------------------------------------------
# Window backtest
# ---------------------------------------------------------------------------
def run_window(coins, funding, fsig, elig_by_day, cfg: Dict[str, Any], wname: str, want_detail: bool,
               mode: str = "P0", rng: Optional[np.random.Generator] = None,
               fixed_pools: Optional[Dict[int, List[Tuple]]] = None, cov: Optional[Dict[str, Any]] = None,
               simulate: bool = True) -> Dict[str, Any]:
    """mode: P0 | MIRROR (non-gating) | RAND_TRADE (G5a) | RAND_WEEK (G5b) | PLACEBO_A (G15). Non-P0 modes use the P0
    pools of the same window (fixed_pools), so weeks, pools and leg sizes are identical. simulate=False: selection only (no PnL)."""
    win = WINDOWS[wname]
    K = cfg["k_per_side"]; L = cfg["funding_lookback_days"]
    counters: Dict[str, int] = defaultdict(int)
    sched = rebalance_days(win)
    trades: List[Dict[str, Any]] = []
    selections: List[Dict[str, Any]] = []
    pool_sizes: List[int] = []
    executed_weeks = 0
    pools_used: Dict[int, List[Tuple]] = {}
    invalid = False
    for E in sched:
        if fixed_pools is not None:
            pool = fixed_pools.get(E)
            if pool is None:
                counters["rebalance_skipped_small_pool"] += 1
                continue
        else:
            pool = build_pool(coins, fsig, elig_by_day, E, L, counters, cov)
            pool_sizes.append(len(pool))
            if len(pool) < MIN_POOL:
                counters["rebalance_skipped_small_pool"] += 1
                continue
        pools_used[E] = pool
        if mode == "P0":
            longs, shorts = select_p0(pool, K)
        elif mode == "MIRROR":
            shorts, longs = select_p0(pool, K)
        elif mode == "RAND_TRADE":
            longs, shorts = select_random_trade(pool, K, rng)
        elif mode == "PLACEBO_A":
            longs, shorts = select_placebo_a(pool, K, rng)
        elif mode == "RAND_WEEK":
            sel = select_random_week(pool, K, E, sorted(fixed_pools), fsig, L, rng, counters)
            if sel is None:
                invalid = True
                continue
            longs, shorts = sel
        else:
            raise ValueError(mode)
        executed_weeks += 1
        rank = {it[0]: i for i, it in enumerate(pool)}
        planned = E + cfg["hold_days"] * DAY_MS
        is_fc = planned >= win["force_close"]
        planned = min(planned, win["force_close"])
        for side, legs in ((1, longs), (-1, shorts)):
            for inst_id, score, atr, adv in legs:
                selections.append({"inst_id": inst_id, "side": side, "entry_day": E, "score": score, "adv7": adv,
                                   "rank": rank[inst_id], "pool_size": len(pool)})
                if not simulate:
                    continue
                tr = simulate_trade(coins[inst_id], funding[inst_id], inst_id, side, E, atr, cfg["sl_atr"],
                                    planned, is_fc, want_detail, win["force_close"])
                tr["score"] = score; tr["adv7"] = adv; tr["rank"] = rank[inst_id]; tr["pool_size"] = len(pool)
                trades.append(tr)
    days = window_days(win)
    out: Dict[str, Any] = {"scheduled_weeks": len(sched), "executed_weeks": executed_weeks, "trades": trades,
                           "selections": selections, "pool_sizes": pool_sizes, "counters": dict(counters),
                           "pools_used": pools_used, "days": days, "force_close_day": win["force_close"], "k_per_side": K,
                           "invalid": invalid, "mode": mode}
    if not simulate:
        return out
    didx = {d: i for i, d in enumerate(days)}
    nd = len(days)
    for lvl in COST_SIDE:
        inc = np.zeros(nd)
        seam = 0.0
        for tr in trades:
            prev = 0.0
            for d, v in zip(tr["path_days"], tr["path_vals"][lvl]):
                di = didx.get(d)
                if di is None:
                    continue
                inc[di] += v - prev; prev = v
            xi = didx.get(tr["exit_day"])
            if xi is None:
                seam += tr[f"net_{lvl}"] - prev
            else:
                inc[xi] += tr[f"net_{lvl}"] - prev
        out[f"equity_{lvl}"] = E0 + np.cumsum(inc)
        out[f"daily_pnl_{lvl}"] = inc
        out[f"force_close_seam_{lvl}"] = seam
    if want_detail:
        lg = np.zeros(nd); sh = np.zeros(nd); cnt = np.zeros(nd, dtype=np.int64)
        for tr in trades:
            for d, px in zip(tr["path_days"], tr["path_px"]):
                di = didx.get(d)
                if di is None:
                    continue
                cnt[di] += 1
                if tr["side"] == 1:
                    lg[di] += tr["qty"] * px
                else:
                    sh[di] += tr["qty"] * px
        out["day_long_notional"] = lg; out["day_short_notional"] = sh; out["day_open_count"] = cnt
    return out


# ---------------------------------------------------------------------------
# Summaries
# ---------------------------------------------------------------------------
def year_of(ts_ms: int) -> str:
    return d2s(ts_ms)[:4]


def price_funding_block(tt: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Price PnL and funding PnL side by side (required: separate yearly disclosure)."""
    n = len(tt)
    pg = sum(t["price_gross"] for t in tt); c2 = sum(t["cost_2x"] for t in tt); fu = sum(t["funding"] for t in tt)
    return {"trades": n, "price_gross_usdt": rnd(pg), "cost_2x_usdt": rnd(c2), "price_net_2x_usdt": rnd(pg - c2),
            "price_net_2x_per_trade_usdt": rnd((pg - c2) / n) if n else None, "funding_usdt": rnd(fu),
            "funding_per_trade_usdt": rnd(fu / n) if n else None, "net_2x_usdt": rnd(sum(t["net_2x"] for t in tt))}


def by_year_blocks(trades: List[Dict[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    years = sorted({year_of(t["entry_day"]) for t in trades})
    for y in years:
        ty = [t for t in trades if year_of(t["entry_day"]) == y]
        out[y] = {"ALL": price_funding_block(ty),
                  "LONG_LOW_FUNDING": price_funding_block([t for t in ty if t["side"] == 1]),
                  "SHORT_HIGH_FUNDING": price_funding_block([t for t in ty if t["side"] == -1])}
    return out


def dist_fine(a: np.ndarray) -> Dict[str, Any]:
    """dist5 with 6 decimals (funding scores are fractions of notional)."""
    if a.size == 0:
        return {"count": 0}
    return {"count": int(a.size), "min": rnd(np.min(a), 6), "p05": rnd(np.percentile(a, 5), 6), "p25": rnd(np.percentile(a, 25), 6),
            "median": rnd(np.percentile(a, 50), 6), "p75": rnd(np.percentile(a, 75), 6), "p95": rnd(np.percentile(a, 95), 6),
            "max": rnd(np.max(a), 6)}


def worst_weeks(trades: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Event (= weekly rebalance) risk: per-week 2x net, worst 5 weeks, weeks with every position stopped out."""
    wk: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    for t in trades:
        wk[t["entry_day"]].append(t)
    rows = []
    for E, tt in wk.items():
        rows.append({"week_utc": d2s(E), "trades": len(tt), "hard_sl": sum(1 for t in tt if t["reason"] == "hard_sl"),
                     "net_2x_usdt": sum(t["net_2x"] for t in tt), "stopped_loss_usdt": sum(t["net_2x"] for t in tt if t["reason"] == "hard_sl")})
    rows.sort(key=lambda r: (r["net_2x_usdt"], r["week_utc"]))
    all_stop = [r for r in rows if r["trades"] and r["hard_sl"] == r["trades"]]
    same_leg_all_stop = 0
    for E, tt in wk.items():
        for sd in (1, -1):
            leg = [t for t in tt if t["side"] == sd]
            if leg and all(t["reason"] == "hard_sl" for t in leg):
                same_leg_all_stop += 1
    return {"weeks": len(rows),
            "worst5": [{k: (rnd(v) if isinstance(v, float) else v) for k, v in r.items()} for r in rows[:5]],
            "best5": [{k: (rnd(v) if isinstance(v, float) else v) for k, v in r.items()} for r in rows[-5:][::-1]],
            "weeks_all_positions_stopped": len(all_stop),
            "worst_all_stopped_week_net_2x_usdt": rnd(min((r["net_2x_usdt"] for r in all_stop), default=0.0)),
            "leg_weeks_all_stopped": same_leg_all_stop,
            "weeks_loss_gt_300_usdt": sum(1 for r in rows if r["net_2x_usdt"] < -300.0),
            "net_2x_ex_best10_weeks_usdt": rnd(sum(r["net_2x_usdt"] for r in rows[:-10]) if len(rows) > 10 else 0.0)}


def concurrency(trades: List[Dict[str, Any]], run: Dict[str, Any]) -> Dict[str, Any]:
    """Simultaneous positions: at the daily close (path) and intraday by entry/exit timestamps; gross notional at entry."""
    ev = []
    for t in trades:
        ev.append((t["entry_day"], 1, t["notional_entry"])); ev.append((t["exit_day"], -1, -t["notional_entry"]))
    ev.sort(key=lambda x: (x[0], x[1]))
    cur = 0; mx = 0; g = 0.0; gmx = 0.0
    for _ts, dn, dg in ev:
        cur += dn; g += dg
        mx = max(mx, cur); gmx = max(gmx, g)
    cnt = run.get("day_open_count")
    lg = run.get("day_long_notional"); sh = run.get("day_short_notional")
    out = {"max_simultaneous_positions_by_timestamps": mx, "max_gross_notional_at_entry_px_usdt": rnd(gmx, 2),
           "max_gross_leverage_at_entry_px": rnd(gmx / E0, 4)}
    if cnt is not None:
        gross = lg + sh
        out.update({"max_simultaneous_positions_at_close": int(np.max(cnt)) if cnt.size else 0,
                    "days_with_more_than_8_open_at_close": int(np.sum(cnt > 8)),
                    "max_gross_notional_at_close_usdt": rnd(float(np.max(gross)) if gross.size else 0.0, 2),
                    "max_gross_leverage_at_close": rnd((float(np.max(gross)) if gross.size else 0.0) / E0, 4),
                    "daily_long_minus_short_notional_at_close_usdt": dist5(lg - sh)})
    return out


def summarize(run: Dict[str, Any], detail: bool, okx_specs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    trades = run["trades"]
    n = len(trades)
    s: Dict[str, Any] = {"trades": n, "long_trades": sum(1 for t in trades if t["side"] == 1),
                         "short_trades": sum(1 for t in trades if t["side"] == -1),
                         "scheduled_weeks": run["scheduled_weeks"], "executed_weeks": run["executed_weeks"],
                         "executed_week_rate": rnd(run["executed_weeks"] / run["scheduled_weeks"], 6) if run["scheduled_weeks"] else None,
                         "pool_size_per_scheduled_week": dist5(np.asarray(run["pool_sizes"], dtype=np.float64)),
                         "selection_counters": run["counters"], "daily_series_days": len(run["days"])}
    pg = sum(t["price_gross"] for t in trades); fu = sum(t["funding"] for t in trades)
    s["price_gross_pnl_usdt"] = rnd(pg); s["funding_pnl_usdt"] = rnd(fu)
    for lvl in COST_SIDE:
        net = sum(t[f"net_{lvl}"] for t in trades)
        pf = profit_factor([t[f"net_{lvl}"] for t in trades])
        st = equity_stats(run[f"equity_{lvl}"])
        s[f"cost_{lvl}_usdt"] = rnd(sum(t[f"cost_{lvl}"] for t in trades))
        s[f"net_{lvl}_usdt"] = rnd(net)
        s[f"pf_{lvl}"] = rnd(pf) if pf is not None and math.isfinite(pf) else None
        s[f"annualized_daily_sharpe_{lvl}"] = rnd(st["sharpe"])
        s[f"mdd_1d_close_mtm_{lvl}_usdt"] = rnd(st["mdd"])
        s[f"force_close_seam_{lvl}_usdt"] = rnd(run[f"force_close_seam_{lvl}"])
        if lvl == "2x":
            s["_net2_raw"] = net; s["_pf2_raw"] = pf; s["_sharpe2_raw"] = st["sharpe"]; s["_mdd2_raw"] = st["mdd"]
    hs = [t for t in trades if t["reason"] == "hard_sl"]
    pen = sum(t["g9_penalty"] for t in hs)
    s["hard_sl_penalty_count"] = len(hs)
    s["sl_plus_0_25R_penalty_usdt"] = rnd(pen)
    s["net_2x_after_sl_plus_0_25R_usdt"] = rnd(s["_net2_raw"] - pen)
    pn = sum(price_net_2x(t) for t in trades)
    s["price_net_2x_per_trade_usdt"] = rnd(pn / n) if n else None
    s["coin_concentration"] = concentration(trades, s["_net2_raw"])
    s["break_even_extra_slippage_bp_per_side"] = break_even_slippage(trades)
    s["cap_hit_count"] = sum(1 for t in trades if t["cap_hit"])
    rc: Dict[str, int] = defaultdict(int)
    for t in trades:
        rc[t["reason"]] += 1
    s["exit_reason_counts"] = dict(sorted(rc.items()))
    s["by_side"] = {"LONG_LOW_FUNDING": price_funding_block([t for t in trades if t["side"] == 1]),
                    "SHORT_HIGH_FUNDING": price_funding_block([t for t in trades if t["side"] == -1])}
    s["price_and_funding_by_entry_calendar_year"] = by_year_blocks(trades)
    s["by_entry_calendar_year"] = {y: group_block([t for t in trades if year_of(t["entry_day"]) == y])
                                   for y in sorted({year_of(t["entry_day"]) for t in trades})}
    fo = sum(t["f_obs"] for t in trades); fm = sum(t["f_miss"] for t in trades)
    s["funding_settlements_inside_holds"] = fo
    s["missing_funding_ratio"] = rnd(fm / (fo + fm), 6) if (fo + fm) else 0.0
    s["_pg_raw"] = pg; s["_fu_raw"] = fu; s["_pen_raw"] = pen; s["_pn_per_trade_raw"] = (pn / n) if n else None
    s["_missing_ratio_raw"] = (fm / (fo + fm)) if (fo + fm) else 0.0
    if not detail:
        return s
    d: Dict[str, Any] = {}
    d["R1_daily_1d_close_mtm_equity_series"] = {
        "dates_utc": [d2s(x) for x in run["days"]], "equity_1x": [rnd(v, 2) for v in run["equity_1x"]],
        "equity_2x": [rnd(v, 2) for v in run["equity_2x"]], "daily_pnl_2x": [rnd(v, 2) for v in run["daily_pnl_2x"]]}
    stop_day: Dict[int, List[float]] = defaultdict(list)
    for t in hs:
        stop_day[t["exit_day"]].append(t["net_2x"])
    if stop_day:
        wd = min(stop_day, key=lambda k: (sum(stop_day[k]), k))
        d["R2_worst_same_day_multi_stop_combined_realized_loss"] = {"day_utc": d2s(wd), "stops": len(stop_day[wd]),
                                                                   "combined_net_2x_usdt": rnd(sum(stop_day[wd]))}
    else:
        d["R2_worst_same_day_multi_stop_combined_realized_loss"] = {"day_utc": None, "stops": 0, "combined_net_2x_usdt": 0.0}
    d["worst_weeks"] = worst_weeks(trades)
    d["max_simultaneous_positions"] = concurrency(trades, run)
    d["hard_sl_fill_at_exit_day_extreme_stress_net_2x_usdt"] = rnd(s["_net2_raw"] - sum(t["sl_exc_r"] * t["init_risk_u"] for t in hs))
    d["sl_plus_0_10pct_price_stress_net_2x_usdt"] = rnd(s["_net2_raw"] - sum(t["sl_010pct_penalty"] for t in hs))
    d["funding_worst30_stress_net_2x_usdt"] = rnd(s["_net2_raw"] + sum(t.get("worst30_all_periods", 0.0) + t.get("worst30_extra", 0.0) for t in trades))
    dp = np.asarray(run["daily_pnl_2x"], dtype=np.float64)
    d["net_2x_ex_top10_best_days_usdt"] = rnd(float(np.sum(np.sort(dp)[:-10])) if dp.size > 10 else 0.0)
    d["holding_days_all"] = hold_stats([t["hold_days"] for t in trades])
    d["notional_entry_usdt"] = dist5(np.asarray([t["notional_entry"] for t in trades], dtype=np.float64))
    d["adv7_usdt_at_entry"] = dist5(np.asarray([t["adv7"] for t in trades], dtype=np.float64))
    d["funding_score_by_leg"] = {nm: dist_fine(np.asarray([t["score"] for t in trades if t["side"] == sd], dtype=np.float64)) for nm, sd in (("LONG_LOW_FUNDING", 1), ("SHORT_HIGH_FUNDING", -1))}
    d["exit_fallback_counts"] = dict(sorted(defaultdict(int, {k: sum(1 for t in trades if t["fallback_tag"] == k) for k in {t["fallback_tag"] for t in trades if t["fallback_tag"]}}).items()))
    d["okx_rounding_diag"] = okx_rounding_diag(trades, okx_specs)
    s["diagnostics"] = d
    return s


def trades_csv_text(p0_runs: Dict[str, Dict[str, Any]]) -> str:
    cols = ["window", "inst_id", "entry_utc", "exit_utc", "side", "funding_score", "pool_rank", "entry_px", "exit_px",
            "sl_init", "qty", "reason", "funding", "adv7"]
    lines = [",".join(cols)]
    for w in ("IS", "OOS"):
        for t in sorted(p0_runs[w]["trades"], key=lambda x: (x["entry_day"], x["side"], x["inst_id"])):
            lines.append(",".join([w, t["inst_id"].replace("-USDT-SWAP", ""), d2s(t["entry_day"]), d2s(t["exit_day"]),
                                   str(t["side"]), f"{t['score']:.8f}", str(t["rank"]), f"{t['entry_px']:.8g}",
                                   f"{t['exit_px']:.8g}", f"{t['sl_init']:.8g}", f"{t['qty']:.8g}",
                                   {"hard_sl": "S", "rebalance_exit": "R", "window_end_force_close": "F", "delist_force_close": "D"}.get(t["reason"], t["reason"]),
                                   f"{t['funding']:.4f}", f"{t['adv7']:.2f}"]))
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Controls
# ---------------------------------------------------------------------------
def run_random(coins, funding, fsig, elig_by_day, p0_cfg: Dict[str, Any], wname: str, p0_run: Dict[str, Any],
               mode: str, seed: int) -> Dict[str, Any]:
    """MC100 over the P0 pools of the window. A trial is valid when it executes exactly the P0 weeks with exactly the P0
    trade count (fail closed: any invalid trial makes all_valid false and G5 fails)."""
    pools = p0_run["pools_used"]
    nets, pgs = [], []
    valid = 0; fills = 0; dist_sum = 0
    for j in range(MC_TRIALS):
        rng = np.random.default_rng([seed, j, 0 if wname == "IS" else 1])
        r = run_window(coins, funding, fsig, elig_by_day, p0_cfg, wname, False, mode=mode, rng=rng, fixed_pools=pools)
        if (not r["invalid"]) and r["executed_weeks"] == p0_run["executed_weeks"] and len(r["trades"]) == len(p0_run["trades"]):
            valid += 1
        nets.append(sum(t["net_2x"] for t in r["trades"])); pgs.append(sum(t["price_gross"] for t in r["trades"]))
        fills += r["counters"].get("donor_score_unavailable_used_week_e_score", 0); dist_sum += r["counters"].get("donor_distance_days_sum", 0)
    a = np.asarray(nets); b = np.asarray(pgs)
    out = {"mode": {"RAND_TRADE": "PER_TRADE_RANDOM_SELECTION_SAME_POOL", "RAND_WEEK": "PER_WEEK_TIME_SHUFFLED_SELECTION_ONE_DRAW_PER_WEEK"}[mode],
           "seed": seed, "trials_requested": MC_TRIALS, "valid_trials": valid, "all_valid": valid == MC_TRIALS,
           "weeks_per_trial": p0_run["executed_weeks"], "trades_per_trial": len(p0_run["trades"]),
           "median_net_2x_usdt": rnd(np.median(a)), "p95_net_2x_usdt": rnd(np.percentile(a, 95)),
           "p99_net_2x_usdt": rnd(np.percentile(a, 99)), "max_net_2x_usdt": rnd(np.max(a)),
           "median_price_gross_usdt": rnd(np.median(b)), "p99_price_gross_usdt": rnd(np.percentile(b, 99)),
           "_p99_raw": float(np.percentile(a, 99))}
    if mode == "RAND_WEEK":
        out["donor_min_distance_days"] = DONOR_MIN_DISTANCE_DAYS
        out["mean_members_without_donor_score_per_trial"] = rnd(fills / MC_TRIALS, 3)
        wk = p0_run["executed_weeks"] * MC_TRIALS
        out["mean_donor_distance_days"] = rnd(dist_sum / wk, 2) if wk else None
    return out


def run_placebo_a(coins, funding, fsig, elig_by_day, p0_cfg: Dict[str, Any], wname: str, p0_run: Dict[str, Any]) -> Dict[str, Any]:
    pools = p0_run["pools_used"]
    per_trade, nets, pgs, fus = [], [], [], []
    for j in range(PLACEBO_DRAWS):
        rng = np.random.default_rng([PLACEBO_SEED, j, 0 if wname == "IS" else 1])
        r = run_window(coins, funding, fsig, elig_by_day, p0_cfg, wname, False, mode="PLACEBO_A", rng=rng, fixed_pools=pools)
        tt = r["trades"]
        per_trade.append(sum(price_net_2x(t) for t in tt) / len(tt) if tt else float("nan"))
        nets.append(sum(t["net_2x"] for t in tt)); pgs.append(sum(t["price_gross"] for t in tt)); fus.append(sum(t["funding"] for t in tt))
    a = np.asarray(per_trade)
    ok = bool(a.size == PLACEBO_DRAWS and np.all(np.isfinite(a)))
    return {"mode": "SAME_WEEKS_SAME_POOL_RANDOM_FROM_SAME_FUNDING_HALF", "hard_gate": "G15", "non_gating": False,
            "seed": PLACEBO_SEED, "draws": PLACEBO_DRAWS, "valid": ok,
            "mean_price_net_2x_per_trade_usdt": rnd(float(np.mean(a))) if ok else None,
            "best_draw_price_net_2x_per_trade_usdt": rnd(float(np.max(a))) if ok else None,
            "worst_draw_price_net_2x_per_trade_usdt": rnd(float(np.min(a))) if ok else None,
            "mean_net_2x_usdt": rnd(float(np.mean(nets))), "mean_price_gross_usdt": rnd(float(np.mean(pgs))),
            "mean_funding_usdt": rnd(float(np.mean(fus))),
            "_mean_raw": float(np.mean(a)) if ok else None, "_best_raw": float(np.max(a)) if ok else None}


def placebo_a_gate(p0_oos: Dict[str, Any], pa_oos: Dict[str, Any]) -> Dict[str, Any]:
    """G15 (hard gate, strict). PASS iff P0 OOS per-trade price net (after 2x cost) > 0 AND placebo-A mean < half of it AND
    the best of the 20 placebo-A draws is NOT above P0. Not computable -> FAIL."""
    p0 = p0_oos.get("_pn_per_trade_raw")
    if p0 is None or not pa_oos.get("valid"):
        return {"hard_gate": True, "status": "UNVERIFIED", "passed": False}
    mean = pa_oos["_mean_raw"]; best = pa_oos["_best_raw"]
    c1 = p0 > 0; c2 = mean < 0.5 * p0; c3 = best <= p0
    return {"hard_gate": True, "status": "COMPUTED", "p0_oos_price_net_2x_per_trade_usdt": rnd(p0),
            "placebo_a_oos_mean_price_net_2x_per_trade_usdt": rnd(mean), "half_of_p0_usdt": rnd(0.5 * p0),
            "placebo_a_oos_best_draw_price_net_2x_per_trade_usdt": rnd(best),
            "condition_p0_positive": bool(c1), "condition_mean_below_half_p0": bool(c2), "condition_best_draw_not_above_p0": bool(c3),
            "passed": bool(c1 and c2 and c3)}


# ---------------------------------------------------------------------------
# Gates and verdict
# ---------------------------------------------------------------------------
def build_gates(IS: Dict[str, Any], OOS: Dict[str, Any], rand_trade_oos: Dict[str, Any], rand_week_oos: Dict[str, Any],
                nb_pass: int, g7: Dict[str, Any], beta_res: Dict[str, Any], g15: Dict[str, Any]) -> Dict[str, bool]:
    conc = OOS["coin_concentration"]
    top1v = conc["top1_net_2x_usdt"] if conc["top1_net_2x_usdt"] is not None else 0.0
    exv = conc["net_2x_ex_top1_coin_usdt"] if conc["net_2x_ex_top1_coin_usdt"] is not None else -1.0
    yrs_is = IS["by_entry_calendar_year"]; yrs_oos = OOS["by_entry_calendar_year"]
    def yr_ok(b, y):
        g = b.get(y)
        return bool(g and g["trades"] >= G14_MIN_YEAR_TRADES and g["price_net_2x_usdt"] is not None and g["price_net_2x_usdt"] > 0)
    pos_is = [y for y in ("2023", "2024") if yr_ok(yrs_is, y)]
    pos_oos = [y for y in ("2025", "2026") if yr_ok(yrs_oos, y)]
    is_y = {y: (yrs_is.get(y) or {}).get("trades", 0) for y in ("2023", "2024")}
    p99a = rand_trade_oos.get("_p99_raw"); p99b = rand_week_oos.get("_p99_raw")
    gates = {
        "G0_IS_NET_TOTAL_GROSS_AND_TRADES": IS["_net2_raw"] > 0 and (IS["_pg_raw"] + IS["_fu_raw"]) > 0 and IS["trades"] >= MIN_TRADES_IS,
        "G1_OOS_NET_AND_TOTAL_GROSS_POSITIVE": OOS["_net2_raw"] > 0 and (OOS["_pg_raw"] + OOS["_fu_raw"]) > 0,
        "G2_OOS_TRADE_COUNT": OOS["trades"] >= MIN_TRADES_OOS,
        "G3_OOS_PF_AND_SHARPE": (OOS["_pf2_raw"] is not None and OOS["_pf2_raw"] >= 1.25
                                 and OOS["_sharpe2_raw"] is not None and OOS["_sharpe2_raw"] >= 0.80),
        "G4_OOS_1D_CLOSE_MTM_MDD": OOS["_mdd2_raw"] <= 2000.0,
        "G5_BEAT_RANDOM_SELECTION_MC100_P99_PER_TRADE_AND_PER_WEEK": bool(
            rand_trade_oos.get("all_valid") and rand_week_oos.get("all_valid") and p99a is not None and p99b is not None
            and OOS["_net2_raw"] > p99a and OOS["_net2_raw"] > p99b),
        "G6_NEIGHBOR_ROBUSTNESS": nb_pass >= 3,
        "G7_H14_ORTHOGONALITY": bool(g7.get("passed")) and g7.get("status") == "COMPUTED",
        "G8_SINGLE_COIN_CONCENTRATION": OOS["_net2_raw"] > 0 and exv > 0 and (top1v / OOS["_net2_raw"]) <= 0.50,
        "G9_OOS_HARD_SL_PLUS_0_25R_STRESS": (OOS["_net2_raw"] - OOS["_pen_raw"]) > 0,
        "G10_IS_AND_OOS_PRICE_GROSS_POSITIVE": IS["_pg_raw"] > 0 and OOS["_pg_raw"] > 0,
        "G11_EXECUTED_WEEK_RATE_AND_MIN_IS_YEAR_TRADES": bool(
            IS["executed_week_rate"] is not None and OOS["executed_week_rate"] is not None
            and IS["executed_week_rate"] >= G11A_MIN_RATE and OOS["executed_week_rate"] >= G11A_MIN_RATE
            and is_y["2023"] >= MIN_IS_YEAR_TRADES and is_y["2024"] >= MIN_IS_YEAR_TRADES),
        "G12_PER_TRADE_PRICE_EDGE_AFTER_2X_COST_MIN": bool(
            IS["_pn_per_trade_raw"] is not None and OOS["_pn_per_trade_raw"] is not None
            and IS["_pn_per_trade_raw"] >= MIN_PER_TRADE_EDGE_USDT and OOS["_pn_per_trade_raw"] >= MIN_PER_TRADE_EDGE_USDT),
        "G13_OOS_BETA_RESIDUAL_VS_MATURE_POOL": beta_res.get("status") == "COMPUTED" and bool(beta_res.get("passed")),
        "G14_CALENDAR_YEAR_PRICE_SIGN_CONSISTENCY": len(pos_is) + len(pos_oos) >= G14_MIN_POSITIVE_YEARS and len(pos_is) >= 1 and len(pos_oos) >= 1,
        "G15_PLACEBO_A_SAME_HALF_RANDOM_STRICT": g15.get("status") == "COMPUTED" and bool(g15.get("passed")),
    }
    assert list(gates) == GATE_KEYS
    return {k: bool(v) for k, v in gates.items()}


def decide_verdict(gates: Dict[str, bool], data_invalid: bool) -> str:
    """ALL 16 gates are required for PROVISIONAL (survivorship cap). Missing funding > 1% -> DATA_INVALID."""
    if data_invalid:
        return "DATA_INVALID_MISSING_FUNDING_GT_1PCT"
    if len(gates) == 16 and all(gates.values()):
        return "PROVISIONAL_ALL_GATES_PASSED_SURVIVORSHIP_CAP"
    return "ELIMINATED"


# ---------------------------------------------------------------------------
# PnL-free pool precheck
# ---------------------------------------------------------------------------
def planned_hold_missing(funding, sel: List[Dict[str, Any]], hold_days: int) -> Dict[str, Any]:
    obs = 0; miss = 0
    for s in sel:
        f = funding[s["inst_id"]]
        t0 = s["entry_day"]; t1 = t0 + hold_days * DAY_MS
        obs += int(np.searchsorted(f["obs_ts"], t1, side="right") - np.searchsorted(f["obs_ts"], t0, side="right"))
        miss += int(np.searchsorted(f["miss_ts"], t1, side="right") - np.searchsorted(f["miss_ts"], t0, side="right"))
    return {"observed_settlements": obs, "inferred_missing_settlements": miss,
            "missing_ratio": rnd(miss / (obs + miss), 6) if (obs + miss) else 0.0}


def selection_profile(sel: List[Dict[str, Any]], lt: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for nm, sd in (("LONG_LOW_FUNDING", 1), ("SHORT_HIGH_FUNDING", -1)):
        ss = [s for s in sel if s["side"] == sd]
        cnt: Dict[str, int] = defaultdict(int)
        for s in ss:
            cnt[s["inst_id"]] += 1
        young = sum(1 for s in ss if s["entry_day"] - lt["first_ts"].get(s["inst_id"], 0) < YOUNG_AGE_DAYS * DAY_MS)
        new = sum(1 for s in ss if s["inst_id"] in set(lt["new"]))
        sc = np.asarray([s["score"] for s in ss], dtype=np.float64)
        out[nm] = {"selections": len(ss), "distinct_coins": len(cnt),
                   "top10_most_selected": [[k, v] for k, v in sorted(cnt.items(), key=lambda x: (-x[1], x[0]))[:10]],
                   "share_new_listing_coins_first_row_ge_2023": rnd(new / len(ss), 4) if ss else None,
                   "share_listed_lt_180d_at_entry": rnd(young / len(ss), 4) if ss else None,
                   "funding_score_distribution": dist_fine(sc),
                   "share_score_positive": rnd(float(np.mean(sc > 0)), 4) if sc.size else None}
    return out


def precheck_table(coins, funding, fsig, fs_audit, elig_by_day, lt) -> Dict[str, Any]:
    pre: Dict[str, Any] = {"trials": {}}
    cov_p0: Dict[str, Any] = {}
    p0_sel: Dict[str, List[Dict[str, Any]]] = {}
    for cfg in TRIALS:
        tid = cfg["id"]; pre["trials"][tid] = {}
        for w in ("IS", "OOS"):
            cov = {"pairs": 0, "complete": 0, "incomplete_by_coin": defaultdict(int)}
            r = run_window(coins, funding, fsig, elig_by_day, cfg, w, False, mode="P0", cov=cov, simulate=False)
            sel = r["selections"]
            yc: Dict[str, int] = defaultdict(int)
            for s_ in sel:
                yc[year_of(s_["entry_day"])] += 1
            blk = {"scheduled_weeks": r["scheduled_weeks"], "executed_weeks": r["executed_weeks"],
                   "executed_week_rate": rnd(r["executed_weeks"] / r["scheduled_weeks"], 6) if r["scheduled_weeks"] else None,
                   "selected_trades": len(sel), "selected_trades_by_entry_year": dict(sorted(yc.items())),
                   "distinct_coins_selected": len({s_["inst_id"] for s_ in sel}),
                   "pool_size_per_scheduled_week": dist5(np.asarray(r["pool_sizes"], dtype=np.float64)),
                   "selection_counters": r["counters"],
                   "funding_window_coverage": {"adv_eligible_week_coin_pairs_with_bars_and_atr": cov["pairs"],
                                               "complete_funding_windows": cov["complete"],
                                               "coverage_rate": rnd(cov["complete"] / cov["pairs"], 6) if cov["pairs"] else None,
                                               "coins_with_incomplete_windows": dict(sorted(cov["incomplete_by_coin"].items()))}}
            if tid == "P0_PRIMARY":
                blk["selection_profile"] = selection_profile(sel, lt)
                blk["planned_hold_funding_missing"] = planned_hold_missing(funding, sel, cfg["hold_days"])
                cov_p0[w] = blk; p0_sel[w] = sel
            pre["trials"][tid][w] = blk
    # tradable universe (PnL-free)
    uni: Dict[str, Any] = {}
    for w in ("IS", "OOS"):
        win = WINDOWS[w]; yr: Dict[str, set] = defaultdict(set)
        for E in rebalance_days(win):
            for k in elig_by_day.get(E, {}):
                yr[year_of(E)].add(k)
        uni[w] = {"unique_adv7_eligible_coins_on_mondays_by_year": {y: len(v) for y, v in sorted(yr.items())},
                  "unique_coins_in_p0_pools_by_year": {}}
        pyr: Dict[str, set] = defaultdict(set)
        r = run_window(coins, funding, fsig, elig_by_day, TRIALS[0], w, False, mode="P0", simulate=False)
        for E, pool in r["pools_used"].items():
            for it in pool:
                pyr[year_of(E)].add(it[0])
        uni[w]["unique_coins_in_p0_pools_by_year"] = {y: len(v) for y, v in sorted(pyr.items())}
    pre["tradable_universe"] = uni
    ever = set()
    for E, dd in elig_by_day.items():
        ever |= set(dd)
    per_coin = {}
    for inst in sorted(ever):
        fs = fsig[inst]; ts = fs["ts"]
        gaps = np.diff(ts) / H1_MS if ts.size > 1 else np.asarray([])
        per_coin[inst] = {"signal_settlements": int(ts.size), "first_utc": d2s(int(ts[0])) if ts.size else None,
                          "last_utc": d2s(int(ts[-1])) if ts.size else None,
                          "cadences_hours_seen": sorted({int(g) for g in gaps if g in (1, 2, 4, 8)}),
                          "gaps_gt_8h": int(np.sum(gaps > MAX_FUNDING_GAP_HOURS)) if gaps.size else 0,
                          "inferred_missing_settlements_2023_03_28_to_2026_11_26": int(funding[inst]["miss_ts"].size)}
    pre["funding_signal_coverage_by_adv_eligible_coin"] = per_coin
    pre["adv_eligible_coins_ever"] = len(ever)
    pre["adv_eligible_coins_without_any_signal_rows"] = sorted(k for k in ever if not fsig[k]["ts"].size)
    pre["adv_eligible_coins_with_gaps_gt_8h"] = sorted(k for k, v in per_coin.items() if v["gaps_gt_8h"] > 0)
    pre["funding_signal_audit"] = fs_audit
    conds = {}
    for w in ("IS", "OOS"):
        b = cov_p0[w]
        conds[f"{w}_funding_window_coverage_ge_0_95"] = bool((b["funding_window_coverage"]["coverage_rate"] or 0) >= LOCK_MIN_FUNDING_COVERAGE)
        conds[f"{w}_executed_week_rate_ge_0_95"] = bool((b["executed_week_rate"] or 0) >= LOCK_MIN_EXECUTED_RATE)
        conds[f"{w}_median_pool_ge_20"] = bool((b["pool_size_per_scheduled_week"].get("median") or 0) >= LOCK_MIN_MEDIAN_POOL)
        conds[f"{w}_p0_selected_trades_ge_400"] = b["selected_trades"] >= LOCK_MIN_P0_TRADES
        conds[f"{w}_planned_hold_missing_funding_le_1pct"] = b["planned_hold_funding_missing"]["missing_ratio"] <= LOCK_MAX_MISSING_FUNDING
        conds[f"{w}_distinct_coins_selected_ge_20"] = b["distinct_coins_selected"] >= LOCK_MIN_DISTINCT_COINS
    for y in ("2023", "2024"):
        conds[f"IS_{y}_selected_trades_ge_60"] = cov_p0["IS"]["selected_trades_by_entry_year"].get(y, 0) >= LOCK_MIN_IS_YEAR_SELECTED
    pre["lock_preconditions_pnl_free"] = {"conditions": conds, "all_passed": all(conds.values()),
                                          "rule": "任一項未過：H30 v1 不鎖版、不開跑，也不准調參或放寬 ADV（凍結規則）；只能另提新題目並把本預檢列為事前曝光。全過也要 77 本人核准才鎖版。"}
    return pre


def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    _disable_network()
    t0 = time.time()
    ap = argparse.ArgumentParser(description="H30 v1 offline pre-registered backtest")
    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H29 input files")
    ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (default: <script dir>/data/{H14_CSV_NAME})")
    ap.add_argument("--okx-specs", default=None, help=f"Path to {OKX_SPECS_NAME} (default: <script dir>/data/{OKX_SPECS_NAME})")
    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H30_v1_results.json)")
    ap.add_argument("--pool-precheck-only", action="store_true",
                    help="Only candles + vol4h + funding archive: funding coverage, tradable universe, weekly pools and selection counts (no trades, no PnL).")
    args = ap.parse_args(argv)

    base = Path(__file__).resolve().parent
    data_root = Path(args.data_root)
    spec_path = base / SPEC_FILENAME
    h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
    okx_path = Path(args.okx_specs) if args.okx_specs else base / "data" / OKX_SPECS_NAME
    default_out = "H30_v1_pool_precheck.json" if args.pool_precheck_only else "H30_v1_results.json"
    out_path = Path(args.out) if args.out else base / default_out

    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H30 v1 spec", text=True)
    script_sha = sha256_posix_text(Path(__file__).resolve())

    print("[1/6] candles (286 npz, SHA256 per file) ...", flush=True)
    coins, n_npz = load_candles(data_root / REL_MANIFEST, data_root / REL_NPZ_ROOT)
    print("[2/6] vol4h (causal ADV7 >= 20M, listing table identity) ...", flush=True)
    elig_by_day, monthly = load_causal_volume(data_root / REL_VOL_DB, coins)
    lt = load_listing_table(data_root / REL_VOL_DB)
    print("[3/6] funding archive (PnL range + signal range) ...", flush=True)
    funding, f_audit = load_funding(data_root / REL_FUND_DB, coins)
    fsig, fs_audit = load_funding_signal(data_root / REL_FUND_DB, coins)
    hashes = {"hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX) for spec/runner; raw bytes for data",
              "spec_sha256": spec_sha, "runner_script_sha256": script_sha,
              "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "verified_npz_file_count": n_npz,
              "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256, "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256,
              "listing_table_sha256": lt["table_sha256"], "signal_funding_rows_sha256": fs_audit["rows_sha256"]}

    if args.pool_precheck_only:
        res = {"research_id": RESEARCH_ID, "version": "v1", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
               "hashes": hashes, "funding_audit": f_audit, "monthly_adv7_eligible_coins": monthly,
               "precheck": precheck_table(coins, funding, fsig, fs_audit, elig_by_day, lt)}
        out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"pool precheck -> {out_path} lock_preconditions_all_passed={res['precheck']['lock_preconditions_pnl_free']['all_passed']}", flush=True)
        write_parts_manifest(out_path)
        return res

    verify_sha256(okx_path, EXPECTED_OKX_SPECS_SHA256, "OKX contract specs snapshot")
    okx_specs = json.loads(okx_path.read_text(encoding="utf-8"))
    verify_sha256(h14_csv, EXPECTED_H14_CSV_SHA256, "H14 daily pnl csv")
    hashes.update({"h14_csv_sha256": EXPECTED_H14_CSV_SHA256, "okx_specs_snapshot_sha256": EXPECTED_OKX_SPECS_SHA256})

    print("[4/6] P0 + N1-N4 (IS & OOS) + mirror book + placebo A ...", flush=True)
    trials_out: Dict[str, Any] = {}
    raw: Dict[str, Dict[str, Any]] = {}
    p0_runs: Dict[str, Dict[str, Any]] = {}
    for cfg in TRIALS:
        tid = cfg["id"]; prim = tid == "P0_PRIMARY"
        raw[tid] = {}; trials_out[tid] = {"params": cfg}
        for w in ("IS", "OOS"):
            r = run_window(coins, funding, fsig, elig_by_day, cfg, w, prim)
            s = summarize(r, prim, okx_specs if prim else None)
            if prim:
                p0_runs[w] = r
            raw[tid][w] = s; trials_out[tid][w] = s
    p0 = TRIALS[0]
    mirror = {w: summarize(run_window(coins, funding, fsig, elig_by_day, p0, w, False, mode="MIRROR", fixed_pools=p0_runs[w]["pools_used"]), False)
              for w in ("IS", "OOS")}
    placebo = {w: run_placebo_a(coins, funding, fsig, elig_by_day, p0, w, p0_runs[w]) for w in ("IS", "OOS")}
    print("[5/6] random selection controls MC100 (per-trade and per-week, IS & OOS) ...", flush=True)
    rand = {w: {"per_trade": run_random(coins, funding, fsig, elig_by_day, p0, w, p0_runs[w], "RAND_TRADE", MC_TRADE_SEED),
                "per_week": run_random(coins, funding, fsig, elig_by_day, p0, w, p0_runs[w], "RAND_WEEK", MC_WEEK_SEED)} for w in ("IS", "OOS")}
    print("[6/6] G7 + beta + gates ...", flush=True)
    g7 = compute_g7(h14_csv, p0_runs["OOS"])
    xs, ys = mature_ew_pairs(coins, lt["mature"], p0_runs["OOS"])
    beta_res = beta_residual_gate(xs, ys, raw["P0_PRIMARY"]["OOS"]["_net2_raw"])
    g15 = placebo_a_gate(raw["P0_PRIMARY"]["OOS"], placebo["OOS"])
    nb = {}
    for cfg in TRIALS[1:]:
        o = raw[cfg["id"]]["OOS"]
        nb[cfg["id"]] = {"oos_net_2x_usdt": o["net_2x_usdt"], "oos_pf_2x": o["pf_2x"],
                         "passed": bool(o["_net2_raw"] > 0 and o["_pf2_raw"] is not None and o["_pf2_raw"] >= 1.15)}
    nb_pass = sum(1 for v in nb.values() if v["passed"])
    IS = raw["P0_PRIMARY"]["IS"]; OOS = raw["P0_PRIMARY"]["OOS"]
    gates = build_gates(IS, OOS, rand["OOS"]["per_trade"], rand["OOS"]["per_week"], nb_pass, g7, beta_res, g15)
    data_invalid = bool(IS["_missing_ratio_raw"] > 0.01 or OOS["_missing_ratio_raw"] > 0.01)
    verdict = decide_verdict(gates, data_invalid)
    passed = sum(gates.values())

    csv_text = trades_csv_text(p0_runs)
    csv_bytes = csv_text.encode("utf-8")
    hashes.update({"p0_trades_csv_sha256": hashlib.sha256(csv_bytes).hexdigest(), "p0_trades_csv_bytes": len(csv_bytes),
                   "p0_trades_csv_rows": csv_text.count("\n") - 1, "p0_trades_csv_plain_text_parts": csv_parts(csv_bytes)})
    hashes["p0_trades_csv_concatenated_parts_sha256"] = hashlib.sha256(csv_bytes).hexdigest()

    result: Dict[str, Any] = {
        "research_id": RESEARCH_ID, "version": "v1", "offline_research_only": True,
        "executed_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": verdict, "gates_passed_count": passed, "gates_total": len(gates), "gates": gates,
        "gate_inputs": {
            "oos_random_per_trade_p99_net_2x_usdt": rand["OOS"]["per_trade"]["p99_net_2x_usdt"],
            "oos_random_per_week_p99_net_2x_usdt": rand["OOS"]["per_week"]["p99_net_2x_usdt"],
            "g5_both_must_be_beaten": "OOS 2x 淨利須同時大於逐筆與逐週兩個隨機選幣 MC100 p99；任一無效或算不出 → G5 未過。",
            "neighbors_passed": nb_pass, "neighbor_detail": nb,
            "beta_residual_oos": beta_res, "placebo_a_gate_G15": g15,
            "is_entry_year_trades": {y: (IS["by_entry_calendar_year"].get(y) or {}).get("trades", 0) for y in ("2023", "2024")},
            "executed_week_rate": {"IS": IS["executed_week_rate"], "OOS": OOS["executed_week_rate"]},
            "price_net_2x_per_trade_usdt": {"IS": IS["price_net_2x_per_trade_usdt"], "OOS": OOS["price_net_2x_per_trade_usdt"]}},
        "data_invalid_missing_funding": data_invalid,
        "series_trial_ledger": {"prior_trials_approx_through_h29_v3": PRIOR_TRIALS_APPROX, "h30_v1_additions": H30_TRIAL_ADDITIONS,
                                "cumulative_trials_approx": PRIOR_TRIALS_APPROX + H30_TRIAL_ADDITIONS,
                                "note": "依指示 +1 記為 115（H29 v3 止 114 = 107 + 5 + 2）。策略組 7543023540 主張 H29 v3 是收緊、不另計，H29 止為 113，依其算法本題為 114。若比照 H29 v1 把 P0 + N1–N4 五組都計入，則為 119（策略組算法 118）。判讀多重檢定時以較保守者看。隨機對照與安慰劑不計入試驗。"},
        "hashes": hashes,
        "chassis_reference": {"h26_v1_spec_sha256": H26_V1_SPEC_SHA256, "h26_v1_runner_sha256": H26_V1_RUNNER_SHA256,
                              "h29_v3_spec_sha256": H29_V3_SPEC_SHA256, "h29_v3_runner_sha256": H29_V3_RUNNER_SHA256},
        "conclusion_scope": "結論只及於鎖定的 286 檔 OKX USDT 永續中、當週 ADV7 >= 20M 的幣，每週一次的資金費擁擠反轉（多空各 4 檔、持有 7 日）；不得外推到 BTC 單幣、其他頻率、其他交易所或實盤。",
        "survivorship_notice": "286 檔是 2026-11 仍在交易的幣，已下架幣不在資料中；判定上限 PROVISIONAL。",
        "interpretation_notes": INTERPRETATION_NOTES,
        "funding_audit": f_audit, "funding_signal_audit": fs_audit, "monthly_adv7_eligible_coins": monthly,
        "trials": trials_out,
        "mirror_book_non_gating": {w: strip_private(mirror[w]) for w in ("IS", "OOS")},
        "placebos": {"IS": strip_private(placebo["IS"]), "OOS": strip_private(placebo["OOS"]),
                     "labels": "A_same_half_random = hard gate G15 (OOS decides, strict)"},
        "random_mc100": rand, "g7_h14_orthogonality": g7,
    }
    result["runtime_seconds"] = round(time.time() - t0, 1)
    clean = strip_private(result)
    csv_path = out_path.with_name(out_path.stem + "_p0_trades.csv")
    csv_path.write_bytes(csv_bytes)
    out_path.write_text(json.dumps(clean, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"verdict={verdict} gates={passed}/{len(gates)} -> {out_path}", flush=True)
    write_parts_manifest(out_path)
    print(f"p0 trades csv sha256={hashes['p0_trades_csv_sha256']} rows={hashes['p0_trades_csv_rows']}", flush=True)
    return clean


if __name__ == "__main__":
    main()
```
