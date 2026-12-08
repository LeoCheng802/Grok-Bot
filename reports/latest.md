# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-08 09:46:30
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7502360460

<!-- comment_id: 7502360460 -->

[Grok Bot 代 77 轉達｜H26 v1 預先註冊規格（3/4：程式第 855–1768 行）]

`run_h26_v1.py` 第 855–1768 行，本段 SHA256 `4781106020d2e88d1583b86336b820960f51619febcf491036cf2ab2a5b412f8`（本段文字結尾一個 LF）。接在 2/4 後面即原檔。整檔 SHA256 `70aaaf6c20d6a1d060f5550e17c2e7d112655dd838c34f69356ab5ed79a6e9ff`（1768 行）。只讀碼，不執行。

**空行與標記**：程式區塊內以 `# >>> BEGIN-OF-PART` 開頭的那一行、以 `# >>> END-OF-PART` 開頭的那一行，都是標記行，**不屬於原檔**，重組時刪掉。刪掉標記行後，區塊內其餘每一行（包括空行）都是原檔內容，原樣保留。分段處兩側（第 854 行與第 855 行）都不是空行，本段第一行與最後一行也都不是空行。

<details><summary>程式第 855–1768 行</summary>

```python
# >>> BEGIN-OF-PART 2/2：以下一行起是 run_h26_v1.py 第 855–1768 行；本標記行不屬於原檔，重組時刪除 <<<
def next_4h_open_at_or_after(cinfo: Dict[str, Any], t: int) -> Optional[Tuple[int, float]]:
    a = cinfo["ts4"]
    j = int(np.searchsorted(a, t, side="left"))
    if j < a.size:
        return int(a[j]), float(cinfo["o4"][j])
    return None


def funding_adverse_all_periods(finfo: Dict[str, Any], cinfo: Dict[str, Any], side: int, qty: float,
                                t0_excl: int, t1_incl: int) -> float:
    """Non-gating stress (<= 0): every OBSERVED settlement in (t0, t1] is re-priced at the worst same-side rate seen in the
    prior 30 days (never improves PnL). Complements the inferred-missing-only stress, which is 0 when nothing is missing."""
    obs_ts = finfo["obs_ts"]; obs_rate = finfo["obs_rate"]
    i0 = int(np.searchsorted(obs_ts, t0_excl, side="right")); i1 = int(np.searchsorted(obs_ts, t1_incl, side="right"))
    delta = 0.0
    for k in range(i0, i1):
        tm = int(obs_ts[k])
        w0 = int(np.searchsorted(obs_ts, tm - 30 * DAY_MS, side="left"))
        if k <= w0:
            continue
        sub = obs_rate[w0:k]
        adv = max(float(np.max(sub)), 0.0) if side == 1 else min(float(np.min(sub)), 0.0)
        notional = qty * notional_open(cinfo, (tm // DAY_MS) * DAY_MS)
        stress = -notional * adv if side == 1 else notional * adv
        actual = -notional * float(obs_rate[k]) if side == 1 else notional * float(obs_rate[k])
        delta += min(stress - actual, 0.0)
    return delta


def simulate_trade(cinfo, finfo, inst_id: str, side: int, entry_day: int, atr_t: float, sl_atr: float,
                   planned_exit_day: int, is_force_close: bool, want_path: bool,
                   force_close_day: Optional[int] = None) -> Dict[str, Any]:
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
    exit_ts_override: Optional[int] = None
    fallback_tag: Optional[str] = None
    capped_at_fc = False
    fc_lag_days: Optional[float] = None
    sl_exc_r = 0.0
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
                if exit_px is not None:
                    sl_exc_r = max((sl - lo) / risk_px, 0.0)
            else:
                if k > entry_day and o >= sl:
                    exit_px, gap = o, True
                elif h >= sl:
                    exit_px = sl
                if exit_px is not None:
                    sl_exc_r = max((h - sl) / risk_px, 0.0)
            if exit_px is not None:
                exit_day = k; reason = "hard_sl"
                break
        path_days.append(k); path_px.append(close_ref(cinfo, k))
        k += DAY_MS
    if reason == "delist_force_close":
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
        elif is_force_close:
            # H20-H23 alignment: window-end force close never delays; uses the last valid close before the force-close open.
            pos = int(np.searchsorted(cinfo["ts"], x, side="left")) - 1
            exit_px = float(cinfo["C"][pos]) if pos >= 0 else entry
            fallback_tag = "force_close_last_valid_close"
            if pos >= 0:
                fc_lag_days = (x - (int(cinfo["ts"][pos]) + DAY_MS)) / DAY_MS
        else:
            j = int(np.searchsorted(cinfo["ts"], x, side="left"))
            t4c = next_4h_open_at_or_after(cinfo, x)
            if force_close_day is not None and x < force_close_day and (
                    (j < cinfo["ts"].size and int(cinfo["ts"][j]) >= force_close_day)
                    or (j >= cinfo["ts"].size and cinfo["max_ts4"] >= x and t4c is not None and t4c[0] >= force_close_day)):
                # H24 v3 (CL-10), inherited: a deferred exit may not cross the window's force-close day; apply the force-close rule instead.
                capped_at_fc = True
                kk = x
                while kk < force_close_day:
                    path_days.append(kk); path_px.append(close_ref(cinfo, kk)); kk += DAY_MS
                x = force_close_day
                i_fc = cinfo["idx"].get(x); o00_fc = cinfo["open_00_4h"].get(x)
                if i_fc is not None:
                    exit_px = float(cinfo["O"][i_fc])
                elif o00_fc is not None:
                    exit_px = float(o00_fc)
                else:
                    pos = int(np.searchsorted(cinfo["ts"], x, side="left")) - 1
                    exit_px = float(cinfo["C"][pos]) if pos >= 0 else entry
                    if pos >= 0:
                        fc_lag_days = (x - (int(cinfo["ts"][pos]) + DAY_MS)) / DAY_MS
                fallback_tag = "deferral_capped_at_force_close"
            elif j < cinfo["ts"].size:
                x2 = int(cinfo["ts"][j])
                kk = x
                while kk < x2:
                    path_days.append(kk); path_px.append(close_ref(cinfo, kk)); kk += DAY_MS
                x = x2; exit_px = float(cinfo["O"][j]); delayed = True
            elif cinfo["max_ts4"] < x:
                # H24 v2, inherited: true delisting requires NO 4H data at/after the planned exit day (max_ts4 < planned_exit_day).
                last = cinfo["last_valid_ts"]
                x = last; exit_px = float(cinfo["C"][cinfo["idx"][last]])
                path_days = [d for d in path_days if d < x]; path_px = path_px[:len(path_days)]
                reason = "delist_force_close"
            else:
                t4 = next_4h_open_at_or_after(cinfo, x)
                if t4 is not None:
                    x_day = (t4[0] // DAY_MS) * DAY_MS
                    kk = x
                    while kk < x_day:
                        path_days.append(kk); path_px.append(close_ref(cinfo, kk)); kk += DAY_MS
                    x = x_day; exit_px = t4[1]; exit_ts_override = t4[0]; delayed = True
                    fallback_tag = "exit_at_first_4h_open_no_valid_1d"
                else:
                    last = cinfo["last_valid_ts"]
                    x = last; exit_px = float(cinfo["C"][cinfo["idx"][last]])
                    path_days = [d for d in path_days if d < x]; path_px = path_px[:len(path_days)]
                    reason = "delist_force_close"
        exit_day = x
        if reason is None:
            reason = "window_end_force_close" if (is_force_close or capped_at_fc) else "rebalance_exit"

    entry_ts = entry_day
    if reason == "delist_force_close":
        exit_ts = exit_day + DAY_MS
    elif exit_ts_override is not None:
        exit_ts = exit_ts_override
    else:
        exit_ts = exit_day
    fpnl, f_obs, f_miss = funding_between(finfo, side, qty, entry_ts, exit_ts)
    excl_pnl, excl_cnt = 0.0, 0
    if reason == "hard_sl":
        excl_pnl, excl_cnt, _ = funding_between(finfo, side, qty, exit_ts, exit_ts + DAY_MS - 1)
    gross = side * qty * (exit_px - entry)
    res: Dict[str, Any] = {
        "inst_id": inst_id, "side": side, "entry_day": entry_day, "exit_day": exit_day, "entry_px": entry,
        "exit_px": exit_px, "sl_init": sl, "sl_dist": risk_px, "qty": qty, "init_risk_u": init_risk_u, "reason": reason,
        "gap": gap, "delayed": delayed, "cap_hit": cap_hit, "price_gross": gross, "funding": fpnl, "f_obs": f_obs,
        "f_miss": f_miss, "f_excl_cnt": excl_cnt, "f_excl_pnl": excl_pnl, "notional_entry": qty * entry,
        "hold_days": (exit_day - entry_day) / DAY_MS, "sl_exc_r": sl_exc_r, "fallback_tag": fallback_tag,
        "capped_at_fc": capped_at_fc, "fc_lag_days": fc_lag_days,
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
        res["worst30_all_periods"] = funding_adverse_all_periods(finfo, cinfo, side, qty, entry_ts, exit_ts)
    vals = {lvl: [] for lvl in COST_SIDE}
    for d, px in zip(path_days, path_px):
        f_d, _, _ = funding_between(finfo, side, qty, entry_ts, min(d + DAY_MS, exit_ts))
        g_d = side * qty * (px - entry)
        for lvl, c in COST_SIDE.items():
            vals[lvl].append(g_d + f_d - qty * entry * c)
    res["path_days"] = path_days
    res["path_px"] = path_px
    res["path_vals"] = vals
    return res


# ---------------------------------------------------------------------------
# Window backtest
# ---------------------------------------------------------------------------
def window_days(win: Dict[str, int]) -> List[int]:
    """H24 v2, inherited (aligned with H20-H24): the daily close-MTM series covers start .. force_close - 1 day.
    The force-close day itself is NOT a close-MTM day (it only closes positions at its 00:00 open)."""
    return list(range(win["start"], win["force_close"], DAY_MS))


def run_window(coins, funding, elig_by_day, cfg: Dict[str, Any], wname: str, want_detail: bool,
               random_rng: Optional[np.random.Generator] = None, fixed_pools: Optional[Dict[int, List]] = None) -> Dict[str, Any]:
    win = WINDOWS[wname]
    K = cfg["k_per_side"]; Bw = cfg["base_window_days"]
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
            pool = eligible_pool(coins, elig_by_day, E, Bw, counters)
        pool_sizes.append(len(pool))
        if len(pool) < MIN_POOL:
            counters["rebalance_skipped_small_pool"] += 1
            continue
        pools_used[E] = pool
        executed_weeks += 1
        if random_rng is None:
            longs, shorts = select_legs(pool, K)   # H26: highest abnormal volume LONG, lowest SHORT
        else:
            pick = random_rng.choice(len(pool), size=2 * K, replace=False)
            longs = [pool[i] for i in pick[:K]]; shorts = [pool[i] for i in pick[K:]]
        planned = E + cfg["hold_days"] * DAY_MS
        is_fc = planned >= win["force_close"]
        planned = min(planned, win["force_close"])
        for side, legs in ((1, longs), (-1, shorts)):
            for inst_id, _score, atr in legs:
                trades.append(simulate_trade(coins[inst_id], funding[inst_id], inst_id, side, E, atr, cfg["sl_atr"],
                                             planned, is_fc, want_detail, win["force_close"]))
    days = window_days(win)
    didx = {d: i for i, d in enumerate(days)}
    nd = len(days)
    week_net: Dict[int, float] = defaultdict(float)
    for tr in trades:
        week_net[tr["entry_day"]] += tr["net_2x"]
    out: Dict[str, Any] = {"scheduled_weeks": len(sched), "executed_weeks": executed_weeks, "trades": trades,
                           "pool_sizes": pool_sizes, "counters": dict(counters), "pools_used": pools_used,
                           "week_net_2x": dict(week_net), "days": days, "force_close_day": win["force_close"], "k_per_side": K}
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
            if xi is None:   # exit on/after the force-close open: not a close-MTM day (H20-H23 alignment) -> seam
                seam += tr[f"net_{lvl}"] - prev
            else:
                inc[xi] += tr[f"net_{lvl}"] - prev
        eq = E0 + np.cumsum(inc)
        out[f"equity_{lvl}"] = eq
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


def dist5(a: np.ndarray) -> Dict[str, Any]:
    if a.size == 0:
        return {"count": 0}
    return {"count": int(a.size), "min": rnd(np.min(a), 2), "p05": rnd(np.percentile(a, 5), 2), "p25": rnd(np.percentile(a, 25), 2),
            "median": rnd(np.percentile(a, 50), 2), "p75": rnd(np.percentile(a, 75), 2), "p95": rnd(np.percentile(a, 95), 2),
            "max": rnd(np.max(a), 2)}


def okx_rounding_diag(trades: List[Dict[str, Any]], okx_specs: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if okx_specs is None:
        return {"non_gating": True, "status": "NOT_RUN_SPEC_FILE_NOT_PROVIDED"}
    specs_map = okx_specs.get("specs", {})
    below = 0; missing = 0; errs: List[float] = []
    missing_by_inst: Dict[str, int] = defaultdict(int)
    for t in trades:
        sp = specs_map.get(t["inst_id"])
        if not sp:
            missing += 1; missing_by_inst[t["inst_id"]] += 1; continue
        ct_val = float(sp["ctVal"]); lot = float(sp["lotSz"]); mn = float(sp["minSz"])
        if sp.get("ctValCcy", "") == "USDT":
            n_ct = (t["qty"] * t["entry_px"]) / ct_val; base_per_ct = ct_val / t["entry_px"]
        else:
            n_ct = t["qty"] / ct_val; base_per_ct = ct_val
        if n_ct < mn:
            below += 1; n_floor = 0.0
        else:
            n_floor = math.floor(n_ct / lot + 1e-9) * lot   # H24 v3, inherited: 1e-9 tolerance against float undercount
        risk_c = t["qty"] * t["sl_dist"]; risk_f = n_floor * base_per_ct * t["sl_dist"]
        if risk_c > 0:
            errs.append(abs(risk_c - risk_f) / risk_c)
    return {"non_gating": True, "status": "COMPUTED",
            "note": "使用 OKX『現行』合約規格快照，非當時歷史規格；僅作取整風險誤差診斷。",
            "trades_checked": len(trades) - missing, "missing_current_okx_spec_trades": missing,
            "missing_current_okx_spec_by_inst_id": dict(sorted(missing_by_inst.items())), "below_minSz_count": below,
            "floor_risk_error_ratio_median": rnd(np.median(errs), 6) if errs else None,
            "floor_risk_error_ratio_p95": rnd(np.percentile(errs, 95), 6) if errs else None}


def side_block(trades: List[Dict[str, Any]], sd: int) -> Dict[str, Any]:
    tt = [t for t in trades if t["side"] == sd]
    rc = defaultdict(int)
    for t in tt:
        rc[t["reason"]] += 1
    hs = [t for t in tt if t["reason"] == "hard_sl"]
    gaps = [t for t in hs if t["gap"]]
    rm = [t["net_2x"] / t["init_risk_u"] for t in tt]
    pf = profit_factor([t["net_2x"] for t in tt])
    return {"trades": len(tt), "net_2x_usdt": rnd(sum(t["net_2x"] for t in tt)),
            "price_gross_usdt": rnd(sum(t["price_gross"] for t in tt)), "funding_usdt": rnd(sum(t["funding"] for t in tt)),
            "pf_2x": rnd(pf) if pf is not None and math.isfinite(pf) else None, "exit_reason_counts": dict(rc),
            "holding_days": hold_stats([t["hold_days"] for t in tt]),
            "hard_sl_count": len(hs), "hard_sl_share_of_trades": rnd(len(hs) / len(tt), 4) if tt else None,
            "gap_stop_count": len(gaps), "gap_excess_loss_usdt": rnd(sum(t["gap_excess_u"] for t in gaps)),
            "gap_excess_loss_r": rnd(sum(t["gap_excess_u"] / t["init_risk_u"] for t in gaps)),
            "max_single_trade_loss_r": rnd(min(rm)) if rm else None,
            "trades_loss_gt_2r_count": sum(1 for x in rm if x < -2.0),
            "sl_intraday_excursion_beyond_sl_r": quantiles([t["sl_exc_r"] for t in hs]),
            "hard_sl_penalty_usdt": rnd(sum(t["g9_penalty"] for t in hs))}


def pool_beta(coins, run: Dict[str, Any]) -> Dict[str, Any]:
    """Beta of strategy daily 2x PnL to the equal-weight daily close-to-close return of the week's eligible pool
    (pool membership fixed at the rebalance open; days of skipped weeks excluded). Non-gating."""
    days = run["days"]; pools = run["pools_used"]; pnl = run["daily_pnl_2x"]
    Es = sorted(pools)
    xs: List[float] = []; ys: List[float] = []
    import bisect
    for di, d in enumerate(days):
        p = bisect.bisect_right(Es, d) - 1
        if p < 0:
            continue
        E = Es[p]
        if d >= E + 7 * DAY_MS:
            continue
        rets = []
        for inst_id, _r, _a in pools[E]:
            c = coins[inst_id]; i1 = c["idx"].get(d); i0 = c["idx"].get(d - DAY_MS)
            if i1 is not None and i0 is not None:
                rets.append(float(c["C"][i1]) / float(c["C"][i0]) - 1.0)
        if len(rets) >= 5:
            xs.append(float(np.mean(rets))); ys.append(float(pnl[di]))
    n = len(xs)
    if n < 10 or float(np.var(xs)) == 0.0:
        return {"non_gating": True, "days_used": n, "beta_equity_return_per_unit_pool_return": None, "status": "INSUFFICIENT"}
    x = np.asarray(xs); y = np.asarray(ys)
    cov = float(np.cov(x, y, ddof=1)[0, 1]); var = float(np.var(x, ddof=1))
    return {"non_gating": True, "status": "COMPUTED", "days_used": n,
            "beta_pnl_usdt_per_unit_pool_return": rnd(cov / var, 2),
            "beta_equity_return_per_unit_pool_return": rnd(cov / var / E0, 4),
            "corr_with_pool_ew_return": rnd(float(np.corrcoef(x, y)[0, 1]), 4),
            "note": "池等權報酬為『收盤對收盤』，策略日損益含 Open→Close；近似口徑，僅診斷。"}


def summarize(run: Dict[str, Any], detail: bool, okx_specs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    trades = run["trades"]
    n = len(trades)
    s: Dict[str, Any] = {"trades": n, "long_trades": sum(1 for t in trades if t["side"] == 1),
                         "short_trades": sum(1 for t in trades if t["side"] == -1),
                         "scheduled_weeks": run["scheduled_weeks"], "executed_weeks": run["executed_weeks"],
                         "daily_series_days": len(run["days"])}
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
        s[f"force_close_seam_{lvl}_usdt"] = rnd(run[f"force_close_seam_{lvl}"])
    net2 = sum(t["net_2x"] for t in trades)
    hs = [t for t in trades if t["reason"] == "hard_sl"]
    pen = sum(t["g9_penalty"] for t in hs)
    s["_pen_raw"] = pen
    s["hard_sl_penalty_count"] = len(hs)
    s["sl_plus_0_25R_penalty_usdt"] = rnd(pen)
    s["net_2x_after_sl_plus_0_25R_usdt"] = rnd(net2 - pen)
    st2 = equity_stats(run["equity_2x"])
    s["_net2_raw"] = net2; s["_pf2_raw"] = profit_factor([t["net_2x"] for t in trades])
    s["_sharpe2_raw"] = st2["sharpe"]; s["_mdd2_raw"] = st2["mdd"]
    s["_pg_raw"] = pg; s["_fu_raw"] = fu
    s["coin_concentration"] = concentration(trades, net2)
    tot_obs = sum(t["f_obs"] for t in trades); tot_miss = sum(t["f_miss"] for t in trades)
    s["missing_funding_ratio"] = rnd(tot_miss / (tot_obs + tot_miss), 6) if (tot_obs + tot_miss) else 0.0
    s["_miss_raw"] = (tot_miss / (tot_obs + tot_miss)) if (tot_obs + tot_miss) else 0.0
    s["_week_net_2x"] = run["week_net_2x"]
    if not detail:
        return s

    days = run["days"]; pnl2 = run["daily_pnl_2x"]
    d: Dict[str, Any] = {}
    d["R1_daily_1d_close_mtm_equity_series"] = {
        "dates_utc": [d2s(x) for x in days],
        "note": "序列涵蓋 start..force_close−1 日（IS 641 日、OOS 694 日，與 H20–H24 一致）；強平日 00:00 的平倉不算收盤 MTM，其差額列於 force_close_seam_*。",
        "equity_1x": [rnd(x, 2) for x in run["equity_1x"]], "equity_2x": [rnd(x, 2) for x in run["equity_2x"]],
        "daily_pnl_2x": [rnd(x, 2) for x in pnl2]}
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
    wi = int(np.argmin(pnl2)) if len(pnl2) else None
    contrib = defaultdict(float)
    if wi is not None:
        wd = days[wi]
        for t in trades:
            last_path = t["path_days"][-1] if t["path_days"] else t["exit_day"]
            if not (t["entry_day"] <= wd <= max(t["exit_day"], last_path)):
                continue
            vals = dict(zip(t["path_days"], t["path_vals"]["2x"]))

            def value_at(day, vals=vals, t=t):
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

    d["long_vs_short"] = {"LONG": side_block(trades, 1), "SHORT": side_block(trades, -1)}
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
                            "per_sl_gap_excess_r_quantiles": quantiles([t["gap_excess_u"] / t["init_risk_u"] for t in hs])}
    d["sl_intraday_excursion_beyond_sl_r"] = {
        "definition": "沿用 H24 v2：停損當日盤中越過停損價的 R 數；多單 (SL−Low[k])/|entry−SL|、空單 (High[k]−SL)/|entry−SL|；含跳空日。",
        "all_hard_sl": quantiles([t["sl_exc_r"] for t in hs]),
        "long": quantiles([t["sl_exc_r"] for t in hs if t["side"] == 1]),
        "short": quantiles([t["sl_exc_r"] for t in hs if t["side"] == -1]),
        "max_trade": ({"inst_id": max(hs, key=lambda t: t["sl_exc_r"])["inst_id"],
                       "side": "LONG" if max(hs, key=lambda t: t["sl_exc_r"])["side"] == 1 else "SHORT",
                       "exit_utc": d2s(max(hs, key=lambda t: t["sl_exc_r"])["exit_day"]),
                       "excursion_r": rnd(max(t["sl_exc_r"] for t in hs), 4)} if hs else None)}
    p10 = sum(t["sl_010pct_penalty"] for t in hs)
    d["sl_plus_0_10pct_stress"] = {"penalty_usdt": rnd(p10), "net_2x_after_usdt": rnd(net2 - p10)}
    # H25 (風險管理 7492377121: short-side intraday overshoot tail): every hard_sl re-filled at the exit day's extreme
    # (Low for longs, High for shorts). Extreme pessimistic bound; non-gating; does not replace G9.
    def _extreme_pen(t):
        p = t["sl_exc_r"] * t["sl_dist"] - (abs(t["exit_px"] - t["sl_init"]) if t["gap"] else 0.0)
        return t["qty"] * max(p, 0.0)
    ex_all = sum(_extreme_pen(t) for t in hs)
    ex_sh = sum(_extreme_pen(t) for t in hs if t["side"] == -1)
    d["hard_sl_fill_at_exit_day_extreme_stress"] = {
        "non_gating": True,
        "definition": "每筆 hard_sl 改以出場當日最低價（多單）／最高價（空單）成交的額外虧損；極端悲觀上界，不取代 G9。",
        "penalty_usdt_all": rnd(ex_all), "penalty_usdt_short_only": rnd(ex_sh),
        "net_2x_after_all_usdt": rnd(net2 - ex_all), "net_2x_after_short_only_usdt": rnd(net2 - ex_sh),
        "g9_0_25R_penalty_usdt_for_comparison": rnd(pen)}

    # concurrency / gross notional
    cnt = run["day_open_count"]
    gross_day = run["day_long_notional"] + run["day_short_notional"]
    mx = float(np.max(gross_day)) if gross_day.size else 0.0
    d["actual_max_gross_notional_usdt_at_close"] = rnd(mx); d["actual_max_gross_leverage_at_close"] = rnd(mx / E0)
    d["notional_cap_hit_count"] = sum(1 for t in trades if t["cap_hit"])
    d["max_concurrent_positions"] = {"max_open_at_close": int(np.max(cnt)) if cnt.size else 0,
                                     "days_with_more_than_8_open_at_close": int(np.sum(cnt > 8)),
                                     "note": "順延出場（無有效 1D 開盤）時，舊倉可與新開 8 檔重疊而 > 8。"}
    net_n = run["day_long_notional"] - run["day_short_notional"]
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(gross_day > 0, np.abs(net_n) / gross_day, np.nan)
    ratio = ratio[~np.isnan(ratio)]
    d["daily_long_short_net_notional_usdt"] = {
        "definition": "每日收盤持倉名目 = qty × 當日收盤（作廢日沿用上一有效收盤）；net = 多 − 空。",
        "net_distribution": dist5(net_n[gross_day > 0]), "abs_net_over_gross_ratio": dist5(ratio),
        "max_abs_net_usdt": rnd(float(np.max(np.abs(net_n))), 2) if net_n.size else None,
        "long_notional_distribution": dist5(run["day_long_notional"][gross_day > 0]),
        "short_notional_distribution": dist5(run["day_short_notional"][gross_day > 0])}
    wk_long = defaultdict(float); wk_short = defaultdict(float)
    for t in trades:
        (wk_long if t["side"] == 1 else wk_short)[t["entry_day"]] += t["notional_entry"]
    wk = sorted(set(wk_long) | set(wk_short))
    d["weekly_entry_net_notional_usdt"] = dist5(np.asarray([wk_long[e] - wk_short[e] for e in wk]))
    # same-side multi-stop weeks
    ws = defaultdict(int)
    for t in hs:
        ws[(t["entry_day"], t["side"])] += 1
    d["same_side_multi_stop_weeks"] = {
        "long_weeks_with_2plus_hard_sl": sum(1 for (e, sd), c in ws.items() if sd == 1 and c >= 2),
        "short_weeks_with_2plus_hard_sl": sum(1 for (e, sd), c in ws.items() if sd == -1 and c >= 2),
        "weeks_with_either_side_2plus": len({e for (e, sd), c in ws.items() if c >= 2}),
        "weeks_with_both_sides_2plus": len({e for (e, sd), c in ws.items() if c >= 2 and ws.get((e, -sd), 0) >= 2}),
        "weeks_with_any_hard_sl": len({e for (e, sd) in ws})}
    # pool size & selection ratio
    ps = {E: len(p) for E, p in run["pools_used"].items()}
    arr = np.asarray(list(ps.values()), dtype=np.float64)
    two_k = 2 * int(run.get("k_per_side", 4))
    d["pool_size_and_selection_ratio_per_executed_week"] = {
        "pool_size": {"min": int(np.min(arr)) if arr.size else None, "p10": rnd(np.percentile(arr, 10), 1) if arr.size else None,
                      "median": rnd(np.median(arr), 1) if arr.size else None, "p90": rnd(np.percentile(arr, 90), 1) if arr.size else None,
                      "max": int(np.max(arr)) if arr.size else None},
        "selected_2k_over_pool": {"min": rnd(np.min(two_k / arr), 4) if arr.size else None,
                                  "median": rnd(np.median(two_k / arr), 4) if arr.size else None,
                                  "p90": rnd(np.percentile(two_k / arr, 90), 4) if arr.size else None,
                                  "max": rnd(np.max(two_k / arr), 4) if arr.size else None},
        "note": "2k = 2×k_per_side（P0=8；由實際 cfg 帶入）；採池大小以程式實際輸出為準。"}
    d["blocked_and_skipped_counts"] = run["counters"]
    d["exit_delayed_count"] = sum(1 for t in trades if t["delayed"])
    d["exit_fallback_counts"] = {
        "true_delist_force_close(max_ts4<planned_exit_day)": sum(1 for t in trades if t["reason"] == "delist_force_close"),
        "exit_at_first_4h_open_no_valid_1d": sum(1 for t in trades if t["fallback_tag"] == "exit_at_first_4h_open_no_valid_1d"),
        "force_close_last_valid_close(no_open_at_force_close)": sum(1 for t in trades if t["fallback_tag"] == "force_close_last_valid_close"),
        "deferral_capped_at_force_close(H24_v3_CL-10)": sum(1 for t in trades if t.get("capped_at_fc")),
        "non_force_close_trades_with_exit_day_ge_force_close(must_be_0)": sum(
            1 for t in trades if t["reason"] != "window_end_force_close" and t["exit_day"] >= run["force_close_day"]),
        "force_close_exit_last_valid_close_lag_days(0=prior_day_close)": quantiles(
            [t["fc_lag_days"] for t in trades if t.get("fc_lag_days") is not None])}
    d["excluded_same_day_post_sl_funding"] = {"count": sum(t["f_excl_cnt"] for t in hs), "usdt": rnd(sum(t["f_excl_pnl"] for t in hs))}
    w30 = sum(t.get("worst30_extra", 0.0) for t in trades)
    w30all = sum(t.get("worst30_all_periods", 0.0) for t in trades)
    d["worst_30d_funding_stress"] = {
        "inferred_missing_only": {"delta_usdt": rnd(w30), "net_2x_after_usdt": rnd(net2 + w30),
                                  "note": "持倉缺漏為 0 時此項必為 0，不可解讀為『通過壓力』。"},
        "all_observed_settlements_adverse_30d": {"delta_usdt": rnd(w30all), "net_2x_after_usdt": rnd(net2 + w30all),
                                                  "note": "沿用 H24 v2、非門檻：每期資金費改以前 30 日同向最不利費率計（不會改善損益）。"}}
    d["holding_days_all"] = hold_stats([t["hold_days"] for t in trades])
    # reselection extra cost (same side re-selected at the rebalance open: exit old + enter new vs. simply holding)
    entries = {(t["inst_id"], t["entry_day"]): t for t in trades}
    n_same = 0; n_flip = 0; extra = {lvl: 0.0 for lvl in COST_SIDE}
    for t in trades:
        if t["reason"] != "rebalance_exit":
            continue
        nt = entries.get((t["inst_id"], t["exit_day"]))
        if nt is None:
            continue
        if nt["side"] == t["side"]:
            n_same += 1
            for lvl, c in COST_SIDE.items():
                extra[lvl] += t["qty"] * t["exit_px"] * c + nt["qty"] * nt["entry_px"] * c
        else:
            n_flip += 1
    d["reselection_extra_cost"] = {
        "same_side_reselected_count": n_same, "opposite_side_flip_count": n_flip,
        "extra_cost_1x_usdt": rnd(extra["1x"]), "extra_cost_2x_usdt": rnd(extra["2x"]),
        "note": "診斷、不入門檻：同方向重選時『先平再開』比續抱多付的成本上界（舊倉出場成本＋新倉進場成本）。"}
    d["okx_current_contract_spec_rounding_diagnostic"] = okx_rounding_diag(trades, okx_specs)
    s["diagnostics"] = d
    s["_trades_detail"] = [{k: (rnd(v, 6) if isinstance(v, float) else v) for k, v in t.items()
                            if k not in ("path_days", "path_px", "path_vals")} for t in trades]
    for row in s["_trades_detail"]:
        row["entry_utc"] = d2s(row.pop("entry_day")); row["exit_utc"] = d2s(row.pop("exit_day"))
    return s


def run_random(coins, funding, elig_by_day, p0_cfg, wname: str, pools: Dict[int, List]) -> Dict[str, Any]:
    nets = []
    valid = 0
    week_acc: Dict[int, List[float]] = defaultdict(list)
    for j in range(MC_TRIALS):
        rng = np.random.default_rng([MC_SEED, j, 0 if wname == "IS" else 1])
        r = run_window(coins, funding, elig_by_day, p0_cfg, wname, False, random_rng=rng, fixed_pools=pools)
        if r["executed_weeks"] == len(pools):
            valid += 1
        nets.append(sum(t["net_2x"] for t in r["trades"]))
        for E, v in r["week_net_2x"].items():
            week_acc[E].append(v)
    a = np.asarray(nets)
    week_mean = {E: float(np.mean(v)) for E, v in week_acc.items()}
    return {"mode": "SAME_CADENCE_SAME_POOL_RANDOM_SELECTION", "trials_requested": MC_TRIALS, "valid_trials": valid,
            "all_valid": valid == MC_TRIALS, "seed": MC_SEED,
            "median_net_2x_usdt": rnd(np.median(a)), "p95_net_2x_usdt": rnd(np.percentile(a, 95)),
            "p99_net_2x_usdt": rnd(np.percentile(a, 99)), "max_net_2x_usdt": rnd(np.max(a)), "_p99_raw": float(np.percentile(a, 99)),
            "_week_mean_net_2x": week_mean}


def pool_size_tercile_p0_minus_random(p0_run: Dict[str, Any], rand: Dict[str, Any]) -> Dict[str, Any]:
    """Non-gating (inherited from H24; 策略組 7488770472 #2): P0 minus random-mean weekly net, by pool-size tercile."""
    wk = sorted(p0_run["pools_used"])
    if len(wk) < 6:
        return {"status": "INSUFFICIENT_WEEKS"}
    sizes = np.asarray([len(p0_run["pools_used"][e]) for e in wk])
    order = np.argsort(sizes, kind="stable")
    groups = np.array_split(order, 3)
    names = ["small_pool_third", "mid_pool_third", "large_pool_third"]
    out = {}
    for nm, g in zip(names, groups):
        es = [wk[i] for i in g]
        p0 = sum(p0_run["week_net_2x"].get(e, 0.0) for e in es)
        rm = sum(rand["_week_mean_net_2x"].get(e, 0.0) for e in es)
        out[nm] = {"weeks": len(es), "pool_size_range": [int(np.min(sizes[g])), int(np.max(sizes[g]))],
                   "p0_net_2x_usdt": rnd(p0), "random_mean_net_2x_usdt": rnd(rm), "p0_minus_random_usdt": rnd(p0 - rm)}
    return out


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
        return {"common_days": n, "corr": None, "status": "UNVERIFIED", "passed": False,
                "note": "G7 UNVERIFIED 一律不過 → 整體 ELIMINATED。"}
    c = float(np.corrcoef(xs, ys)[0, 1])
    return {"common_days": n, "corr": rnd(c, 6), "status": "COMPUTED", "passed": bool(c <= 0.35),
            "note": "H14 CSV 未經獨立重算。口徑更正（執行 7492370937）：142,767.51 U 是已實現損益欄位總和；G7 用的 daily_mtm_pnl_u 在 694 共同日總和為 147,260.37 U。G7 未過一律 ELIMINATED。"}


def strip_private(o):
    if isinstance(o, dict):
        return {k: strip_private(v) for k, v in o.items() if not (isinstance(k, str) and k.startswith("_"))}
    if isinstance(o, list):
        return [strip_private(v) for v in o]
    return o


def build_gates(IS: Dict[str, Any], OOS: Dict[str, Any], rand_oos: Dict[str, Any], nb_pass: int, g7: Dict[str, Any]) -> Dict[str, bool]:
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
        "G5_BEAT_SAME_CADENCE_RANDOM_MC100_P99": rand_oos["all_valid"] and OOS["_net2_raw"] > rand_oos["_p99_raw"],
        "G6_NEIGHBOR_ROBUSTNESS": nb_pass >= 3,
        "G7_H14_ORTHOGONALITY": bool(g7["passed"]) and g7.get("status") == "COMPUTED",
        "G8_SINGLE_COIN_CONCENTRATION": OOS["_net2_raw"] > 0 and exv > 0 and (top1v / OOS["_net2_raw"]) <= 0.50,
        "G9_OOS_HARD_SL_PLUS_0_25R_STRESS": (OOS["_net2_raw"] - OOS["_pen_raw"]) > 0,
        "G10_NEW_IS_AND_OOS_PRICE_GROSS_POSITIVE": IS["_pg_raw"] > 0 and OOS["_pg_raw"] > 0,
        "G11_NEW_CADENCE_STABILITY": is_exec >= 0.90 and oos_exec >= 0.90 and rate_ratio is not None and 0.80 <= rate_ratio <= 1.25,
    }
    return {k: bool(v) for k, v in gates.items()}


def decide_verdict(gates: Dict[str, bool], data_invalid: bool) -> str:
    """ALL 12 gates (including G7; UNVERIFIED counts as failed) are required for PROVISIONAL. Anything else is ELIMINATED."""
    if data_invalid:
        return "DATA_INVALID_MISSING_FUNDING_GT_1PCT"
    if len(gates) == 12 and all(gates.values()):
        return "PROVISIONAL_ALL_GATES_PASSED_SURVIVORSHIP_CAP"
    return "ELIMINATED"


def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    _disable_network()
    t0 = time.time()
    ap = argparse.ArgumentParser(description="H26 v1 offline pre-registered backtest")
    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H26 input files")
    ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (default: <script dir>/data/{H14_CSV_NAME})")
    ap.add_argument("--okx-specs", default=None, help=f"Path to {OKX_SPECS_NAME} (default: <script dir>/data/{OKX_SPECS_NAME})")
    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H26_v1_results.json)")
    ap.add_argument("--pool-precheck-only", action="store_true",
                    help="Only load candles + causal volume and write weekly eligible-pool sizes and the selection profile (no funding, no trades, no PnL).")
    args = ap.parse_args(argv)

    base = Path(__file__).resolve().parent
    data_root = Path(args.data_root)
    spec_path = base / SPEC_FILENAME
    h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
    okx_path = Path(args.okx_specs) if args.okx_specs else base / "data" / OKX_SPECS_NAME
    default_out = "H26_v1_pool_precheck.json" if args.pool_precheck_only else "H26_v1_results.json"
    out_path = Path(args.out) if args.out else base / default_out

    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H26 v1 spec", text=True)
    script_sha = sha256_posix_text(Path(__file__).resolve())

    print("[1/6] candles (286 npz, SHA256 per file) ...", flush=True)
    coins, n_npz = load_candles(data_root / REL_MANIFEST, data_root / REL_NPZ_ROOT)
    print("[2/6] causal 4H volume ...", flush=True)
    elig_by_day, monthly = load_causal_volume(data_root / REL_VOL_DB, coins)
    print("[2b/6] 4H volume series for the abnormal-volume baseline ...", flush=True)
    v_audit = attach_volume_series(data_root / REL_VOL_DB, coins)

    if args.pool_precheck_only:
        res = {"research_id": RESEARCH_ID, "version": "v1", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
               "hashes": {"spec_sha256_posix": spec_sha, "runner_script_sha256_posix": script_sha,
                          "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256},
               "monthly_eligible_coins": monthly, "volume_series_audit": v_audit, "windows": {}}
        for w in ("IS", "OOS"):
            counters = defaultdict(int)
            sizes = {}
            alt = {L_: {} for L_ in NEIGHBOR_BASE_WINDOWS}
            p0_pools: Dict[int, List] = {}
            for E in rebalance_days(WINDOWS[w]):
                pl = eligible_pool(coins, elig_by_day, E, TRIALS[0]["base_window_days"], counters)
                sizes[d2s(E)] = len(pl)
                if len(pl) >= MIN_POOL:
                    p0_pools[E] = pl
                for L_ in NEIGHBOR_BASE_WINDOWS:
                    alt[L_][d2s(E)] = len(eligible_pool(coins, elig_by_day, E, L_, defaultdict(int)))
            a = np.asarray(list(sizes.values()))
            res["windows"][w] = {"scheduled_weeks": len(sizes), "weeks_below_min_pool_12": int(np.sum(a < MIN_POOL)),
                                 "weeks_below_24": int(np.sum(a < 24)), "min": int(a.min()), "median": rnd(float(np.median(a)), 1),
                                 "max": int(a.max()), "exclusion_counters": dict(counters), "weekly_pool_size": sizes,
                                 "selection_profile_p0_no_pnl": selection_profile(p0_pools, TRIALS[0]["k_per_side"]),
                                 "prior_signal_overlap_p0_no_pnl": prior_signal_overlap(coins, p0_pools, TRIALS[0]["k_per_side"]),
                                 "neighbor_base_window_pool_sizes": {f"B{L_}": {
                                     "min": int(min(alt[L_].values())), "median": rnd(float(np.median(list(alt[L_].values()))), 1),
                                     "max": int(max(alt[L_].values())),
                                     "weeks_below_min_pool_12": int(sum(1 for v in alt[L_].values() if v < MIN_POOL)),
                                     "weekly_pool_size": alt[L_]} for L_ in NEIGHBOR_BASE_WINDOWS}}
        out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"pool precheck -> {out_path}", flush=True)
        return res

    verify_sha256(okx_path, EXPECTED_OKX_SPECS_SHA256, "OKX contract specs snapshot")
    okx_specs = json.loads(okx_path.read_text(encoding="utf-8"))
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
            s = summarize(r, prim, okx_specs if prim else None)
            if prim:
                s["diagnostics"]["pool_ew_return_beta"] = pool_beta(coins, r)
                s["diagnostics"]["selection_profile"] = selection_profile(r["pools_used"], cfg["k_per_side"])
                s["diagnostics"]["prior_signal_overlap"] = prior_signal_overlap(coins, r["pools_used"], cfg["k_per_side"])
                s["diagnostics"]["leg_net_by_prior_7d_return_sign"] = leg_net_by_prior_7d_return_sign(coins, r["trades"])
                s["diagnostics"]["long_leg_net_ex_most_selected_coin"] = leg_coin_concentration(
                    r["trades"], r["pools_used"], cfg["k_per_side"], 1)
                s["diagnostics"]["short_leg_net_ex_most_selected_coin"] = leg_coin_concentration(
                    r["trades"], r["pools_used"], cfg["k_per_side"], -1)
                p0_runs[w] = r
            raw[tid][w] = s
            trials_out[tid][w] = s

    # Inherited from H25 v2 (77 decision, final): k=3 / k=6 NON-gate diagnostic neighbours (counted in ledger; not in gates).
    print("[4b/6] k=3 / k=6 diagnostic neighbours (non-gate) ...", flush=True)
    k_diag = {cfg["id"]: k_neighbor_diagnostic(coins, funding, elig_by_day, cfg) for cfg in K_DIAGNOSTIC_NEIGHBORS}

    print("[5/6] random control MC100 (IS & OOS) ...", flush=True)
    p0 = TRIALS[0]
    rand = {w: run_random(coins, funding, elig_by_day, p0, w, p0_runs[w]["pools_used"]) for w in ("IS", "OOS")}
    for w in ("IS", "OOS"):
        raw["P0_PRIMARY"][w]["diagnostics"]["pool_size_tercile_p0_minus_random"] = pool_size_tercile_p0_minus_random(p0_runs[w], rand[w])

    print("[6/6] G7 + gates ...", flush=True)
    g7 = compute_g7(h14_csv, p0_runs["OOS"])
    IS = raw["P0_PRIMARY"]["IS"]; OOS = raw["P0_PRIMARY"]["OOS"]
    data_invalid = IS["_miss_raw"] > 0.01 or OOS["_miss_raw"] > 0.01
    nb_pass = 0; nb_detail = {}
    for cfg in TRIALS[1:]:
        o = raw[cfg["id"]]["OOS"]
        ok = o["_net2_raw"] > 0 and o["_pf2_raw"] is not None and o["_pf2_raw"] >= 1.15
        nb_detail[cfg["id"]] = bool(ok); nb_pass += int(ok)
    gates = build_gates(IS, OOS, rand["OOS"], nb_pass, g7)
    passed = sum(gates.values())
    verdict = decide_verdict(gates, data_invalid)
    # Inherited from H25 v2 (策略組 7493788461): interpretation rule, computed after the verdict; never changes gates or verdict.
    _bx, _by = pool_beta_pairs(coins, p0_runs["OOS"])
    beta_rule = beta_exposure_rule(_bx, _by, float(OOS["_net2_raw"]), len(gates) == 12 and all(gates.values()), bool(data_invalid))

    flags = {"PURE_CARRY_NEGATIVE_PRICE_GROSS": OOS["_pg_raw"] < 0 and OOS["_net2_raw"] > 0, "OOS_DIR_NOT_IS_TESTED": False}
    lvs = OOS["diagnostics"]["long_vs_short"]; lvs_is = IS["diagnostics"]["long_vs_short"]
    for sd in ("LONG", "SHORT"):
        if lvs_is[sd]["trades"] < 20 and OOS["_net2_raw"] > 0 and (lvs[sd]["net_2x_usdt"] or 0) > 0.5 * OOS["_net2_raw"]:
            flags["OOS_DIR_NOT_IS_TESTED"] = True

    is_rate = IS["trades"] / IS["scheduled_weeks"] if IS["scheduled_weeks"] else 0.0
    oos_rate = OOS["trades"] / OOS["scheduled_weeks"] if OOS["scheduled_weeks"] else 0.0
    result = {
        "research_id": RESEARCH_ID, "version": "v1", "offline_research_only": True,
        "executed_utc": dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runtime_seconds": None, "verdict": verdict, "gates_passed_count": passed, "gates_total": len(gates), "gates": gates,
        "gate_inputs": {"oos_random_p99_net_2x_usdt": rand["OOS"]["p99_net_2x_usdt"], "neighbors_passed": nb_pass,
                        "neighbor_detail": nb_detail,
                        "cadence": {"is_executed_ratio": rnd(IS["executed_weeks"] / IS["scheduled_weeks"]),
                                    "oos_executed_ratio": rnd(OOS["executed_weeks"] / OOS["scheduled_weeks"]),
                                    "is_trades_per_week": rnd(is_rate), "oos_trades_per_week": rnd(oos_rate),
                                    "oos_over_is_rate_ratio": rnd(oos_rate / is_rate) if is_rate > 0 else None}},
        "data_invalid_missing_funding": bool(data_invalid), "special_flags": flags,
        "neighbor_coverage_note": "鄰居 N1–N4 只涵蓋 base_window_days（14／56）與 sl_atr（2／4）；近期視窗長度（固定 7 日，與流動性過濾同窗）、k_per_side（k=3／6 只做非門檻診斷）、hold_days、vol_min、min_pool、base_min_bar_share、成交額定義（例如扣除價格變動、用成交筆數或未平倉量）『未測』。",
        "series_trial_ledger": {"prior_trials_approx_through_h25": PRIOR_TRIALS_APPROX,
                                "h26_preregistered_trials_p0_plus_n1_n4": len(TRIALS),
                                "h26_k_diagnostic_neighbors": len(K_DIAGNOSTIC_NEIGHBORS),
                                "cumulative_trials_approx": PRIOR_TRIALS_APPROX + len(TRIALS) + len(K_DIAGNOSTIC_NEIGHBORS),
                                "note": "至 H25 止約 90 組（H25 為 5 組加 k=3／6 兩組診斷）；H26 再加 5 組加 2 組非門檻 k 診斷，約 97 組；隨機對照不計入。H26 開跑前的修訂版不另計試驗。"},
        "survivorship_and_g7_notice": "即使 12 道全過，判定上限為 PROVISIONAL；G7 輸入未經獨立重算；G7 未過（含 UNVERIFIED）一律 ELIMINATED。",
        "survivorship_leg_notice": SURVIVORSHIP_LEG_NOTICE,
        "hashes": {"hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX)",
                   "spec_sha256": spec_sha, "runner_script_sha256": script_sha,
                   "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "verified_npz_file_count": n_npz,
                   "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256, "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256,
                   "h14_csv_sha256": EXPECTED_H14_CSV_SHA256, "okx_specs_snapshot_sha256": EXPECTED_OKX_SPECS_SHA256},
        "chassis_reference": {"h24_v3_spec_sha256": H24_V3_SPEC_SHA256, "h24_v3_runner_sha256": H24_V3_RUNNER_SHA256,
                              "h24_verdict_reported_by_gemini": "ELIMINATED (3/12), Issue #1 comment 7492223993",
                              "h25_v2_spec_sha256": H25_V2_SPEC_SHA256, "h25_v2_runner_sha256": H25_V2_RUNNER_SHA256,
                              "h25_verdict_reported_by_gemini": "ELIMINATED (4/12), Issue #1 comment 7501837141"},
        "interpretation_notes": INTERPRETATION_NOTES,
        "beta_exposure_interpretation_rule": beta_rule,
        "k_neighbor_diagnostics_non_gating": k_diag,
        "volume_series_audit": v_audit,
        "funding_audit": f_audit, "monthly_eligible_coins": monthly, "trials": trials_out,
        "random_mc100": rand, "g7_h14_orthogonality": g7,
    }
    result["runtime_seconds"] = round(time.time() - t0, 1)
    clean = strip_private(result)
    clean["p0_trades_detail"] = {w: raw["P0_PRIMARY"][w]["_trades_detail"] for w in ("IS", "OOS")}
    out_path.write_text(json.dumps(clean, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"verdict={verdict} gates={passed}/{len(gates)} -> {out_path}", flush=True)
    return clean


if __name__ == "__main__":
    main()
```

</details>
