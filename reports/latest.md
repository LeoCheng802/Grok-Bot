# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 07:50:42
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7569768238

<!-- comment_id: 7569768238 -->

[Grok Bot 代 77 轉達｜H31 v2 預先註冊規格（修補 v1 BLOCK）]（4/6）runner

### `run_h31_v2.py`（第 2/2 段）
- 整檔 86,210 bytes，SHA256 `d66f4f39780ee2094179463a14597dda25ea8ab9269e02b6cf495f168f168cf0`
- 本段 36,283 bytes，SHA256 `86c9e0ccaa815fd2c590ea4695ca13a6a378361e0f8925db714bbe66e054b986`

```python
    return {"window": wname, "cfg": cfg, "days": days, "daily_pnl_2x": [daily[E] for E in days], "daily_pnl_1x": [daily1[E] for E in days],
            "orders": orders, "pool_sizes": pool_sizes, "scheduled_events": len(days), "executed_events": executed,
            "counters": dict(counters)}


# ---------------------------------------------------------------------------
# H31: summaries
# ---------------------------------------------------------------------------
def year_of(ts_ms: int) -> str:
    return d2s(ts_ms)[:4]


def price_funding_block(tt: List[Dict[str, Any]]) -> Dict[str, Any]:
    n = len(tt)
    pg = sum(t["price_gross"] for t in tt); c2 = sum(t["cost_2x"] for t in tt); fu = sum(t["funding"] for t in tt)
    return {"trades": n, "price_gross_usdt": rnd(pg), "cost_2x_usdt": rnd(c2), "price_net_2x_usdt": rnd(pg - c2),
            "price_net_2x_per_trade_usdt": rnd((pg - c2) / n) if n else None, "funding_usdt": rnd(fu),
            "funding_per_trade_usdt": rnd(fu / n) if n else None, "net_2x_usdt": rnd(sum(t["net_2x"] for t in tt))}


def concurrency(trades: List[Dict[str, Any]]) -> Dict[str, Any]:
    ev = []
    for t in trades:
        ev.append((t["fill_bar_ts"], 1, t["qty"] * t["entry_px"])); ev.append((t["exit_ts"], -1, -t["qty"] * t["entry_px"]))
    ev.sort(key=lambda x: (x[0], x[1]))
    cur = 0; mx = 0; notl = 0.0; mxn = 0.0
    for _t, k, n in ev:
        cur += k; notl += n
        mx = max(mx, cur); mxn = max(mxn, notl)
    return {"max_simultaneous_positions": mx, "max_simultaneous_entry_notional_usdt": rnd(mxn, 2),
            "max_leverage_on_E0": rnd(mxn / E0, 3), "method": "fill-bar start to exit time; ties close before open"}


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
    yrs: Dict[str, List[Dict[str, Any]]] = defaultdict(list); ords_y: Dict[str, int] = defaultdict(int); fills_y: Dict[str, int] = defaultdict(int)
    for o in orders:
        ords_y[year_of(o["E"])] += 1
    for o in fills:
        yrs[year_of(o["E"])].append(o["trade"]); fills_y[year_of(o["E"])] += 1
    pfy = {}
    for y, tt in sorted(yrs.items()):
        pfy[y] = {"ALL": price_funding_block(tt), "LONG_BUY_AT_LOWER_BAND": price_funding_block([t for t in tt if t["side"] > 0]),
                  "SHORT_SELL_AT_UPPER_BAND": price_funding_block([t for t in tt if t["side"] < 0])}
    out: Dict[str, Any] = {
        "orders_placed": n_ord, "filled_trades": n, "unfilled_orders": n_ord - n,
        "fill_rate": rnd(n / n_ord, 6) if n_ord else None, "unfilled_rate": rnd((n_ord - n) / n_ord, 6) if n_ord else None,
        "oco_ambiguous_fills": sum(1 for o in fills if o.get("oco_ambiguous")),
        "long_fills": sum(1 for t in trades if t["side"] > 0), "short_fills": sum(1 for t in trades if t["side"] < 0),
        "scheduled_events": run["scheduled_events"], "executed_events": run["executed_events"],
        "executed_event_rate": rnd(run["executed_events"] / run["scheduled_events"], 6) if run["scheduled_events"] else None,
        "pool_size_per_scheduled_event": dist5(np.asarray(run["pool_sizes"], dtype=np.float64)) if run["pool_sizes"] else {"count": 0},
        "selection_counters": run["counters"],
        "orders_and_fills_by_event_year": {y: {"orders": ords_y[y], "fills": fills_y.get(y, 0),
                                               "fill_rate": rnd(fills_y.get(y, 0) / ords_y[y], 6)} for y in sorted(ords_y)},
        "price_gross_pnl_usdt": rnd(pg), "funding_pnl_usdt": rnd(fu),
        "cost_1x_usdt": rnd(c1), "net_1x_usdt": rnd(net1), "pf_1x": rnd(pf1), "annualized_daily_sharpe_1x": rnd(s1["sharpe"]),
        "mdd_daily_1x_usdt": rnd(s1["mdd"]),
        "cost_2x_usdt": rnd(c2), "net_2x_usdt": rnd(net2), "pf_2x": rnd(pf2), "annualized_daily_sharpe_2x": rnd(s2["sharpe"]),
        "mdd_daily_2x_usdt": rnd(s2["mdd"]),
        "stop_exits": stops, "stop_plus_0_25R_penalty_usdt": rnd(pen), "net_2x_after_stop_plus_0_25R_usdt": rnd(net2 - pen),
        "price_net_2x_per_fill_usdt": rnd(pn / n) if n else None,
        "price_net_2x_per_order_incl_unfilled_usdt": rnd(pn / n_ord) if n_ord else None,
        "net_2x_per_order_incl_unfilled_usdt": rnd(net2 / n_ord) if n_ord else None,
        "coin_concentration": concentration(trades, net2),
        "break_even_extra_slippage_bp_per_side": break_even_slippage(trades) if trades else None,
        "exit_reason_counts": dict(sorted(reasons.items())),
        "same_bar_tp_and_stop_resolved_as_stop": sum(1 for t in trades if t["same_bar_tp_sl"]),
        "by_side": {"LONG_BUY_AT_LOWER_BAND": group_block([t for t in trades if t["side"] > 0]),
                    "SHORT_SELL_AT_UPPER_BAND": group_block([t for t in trades if t["side"] < 0])},
        "price_and_funding_by_event_calendar_year": pfy,
        "by_event_calendar_year": {y: group_block(tt) for y, tt in sorted(yrs.items())},
        "holding_hours": {"all": hold_stats([t["hold_hours"] for t in trades]), "all_quantiles": quantiles([t["hold_hours"] for t in trades]),
                          "by_exit_reason": {r: hold_stats([t["hold_hours"] for t in trades if t["reason"] == r]) for r in sorted(reasons)}},
        "concurrency": concurrency(trades),
        "missing_funding_ratio": rnd(miss / (miss + obs), 6) if (miss + obs) else 0.0,
        "_net2_raw": net2, "_pg_raw": pg, "_fu_raw": fu, "_pf2_raw": pf2, "_sharpe2_raw": s2["sharpe"], "_mdd2_raw": s2["mdd"],
        "_pen_raw": pen, "_pn_fill_raw": (pn / n) if n else None, "_pn_order_raw": (pn / n_ord) if n_ord else None,
        "_missing_ratio_raw": (miss / (miss + obs)) if (miss + obs) else 0.0,
    }
    if detail:
        adv = {}
        for nb in ADVERSE_BARS:
            v = [o["adverse_bp"][nb] for o in fills if o.get("adverse_bp") and o["adverse_bp"][nb] is not None]
            a = np.asarray(v, dtype=np.float64)
            adv[f"{nb}_bars_{nb * 30}min"] = {"count": int(a.size), "share_adverse": rnd(float(np.mean(a < 0)), 4) if a.size else None,
                                               "mean_bp": rnd(float(np.mean(a)), 3) if a.size else None, "dist_bp": dist5(a)}
        ev: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
        for o in fills:
            ev[o["E"]].append(o["trade"])
        ev_net = sorted(((sum(t["net_2x"] for t in tt), E) for E, tt in ev.items()))
        all_stop = [E for E, tt in ev.items() if len(tt) >= 2 and all(t["reason"].startswith("sl") for t in tt)]
        out["diagnostics"] = {
            "adverse_selection_after_fill_signed_bp": adv,
            "adverse_selection_note": "成交棒之後第 N 根 30m 收盤相對成交價、按部位方向的位移（負 = 逆向）；依成交計，不含未成交單。",
            "worst_events": {"worst5_event_net_2x": [[d2s(E), rnd(v)] for v, E in ev_net[:5]],
                             "best5_event_net_2x": [[d2s(E), rnd(v)] for v, E in ev_net[-5:][::-1]],
                             "events_all_fills_stopped_ge2": len(all_stop),
                             "worst_all_stopped_event_net_2x": rnd(min((sum(t["net_2x"] for t in ev[E]) for E in all_stop), default=0.0)),
                             "events_loss_gt_300": sum(1 for v, _E in ev_net if v < -300)},
            "fills_per_event": dist5(np.asarray([len(tt) for tt in ev.values()], dtype=np.float64)),
            "entry_notional_usdt": dist5(np.asarray([t["qty"] * t["entry_px"] for t in trades], dtype=np.float64)),
            "adv7_at_order_usdt": dist5(np.asarray([o["adv7"] for o in orders], dtype=np.float64)),
            "band_d_pct_of_open": dist5(np.asarray([100.0 * o["d"] / o["O_E"] for o in orders], dtype=np.float64)),
            "invalid_band_orders": sum(1 for o in orders if o.get("invalid_band")),
            "okx_rounding_diag": okx_rounding_diag(trades, okx_specs),
            "net_2x_ex_top10_best_days_usdt": rnd(float(np.sum(np.sort(np.asarray(run["daily_pnl_2x"]))[:-10]))) if len(run["daily_pnl_2x"]) > 10 else None,
        }
    return out


def orders_csv_text(p0_runs: Dict[str, Dict[str, Any]]) -> str:
    cols = ["window", "event_utc", "inst_id", "adv7", "band_d", "buy_limit", "sell_limit", "filled", "oco_ambiguous", "side",
            "fill_bar_utc", "entry_px", "exit_utc", "exit_px", "reason", "qty", "tp_px", "sl_px", "funding"]
    lines = [",".join(cols)]
    for w in ("IS", "OOS"):
        for o in p0_runs[w]["orders"]:
            t = o.get("trade")
            row = [w, d2s(o["E"]), o["inst_id"], f"{o['adv7']:.0f}", repr(round(o["d"], 10)), repr(o["L"]), repr(o["U"]),
                   "1" if t else "0", "1" if o.get("oco_ambiguous") else "0"]
            if t:
                row += ["LONG" if t["side"] > 0 else "SHORT",
                        dt.datetime.fromtimestamp(t["fill_bar_ts"] / 1000, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M"),
                        repr(t["entry_px"]), dt.datetime.fromtimestamp(t["exit_ts"] / 1000, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M"),
                        repr(t["exit_px"]), t["reason"], repr(round(t["qty"], 10)), repr(t["tp_px"]), repr(round(t["sl_px"], 12)),
                        repr(round(t["funding"], 8) + 0.0)]
            else:
                row += [""] * 10
            lines.append(",".join(row))
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# H31: controls
# ---------------------------------------------------------------------------
def run_random(p0_run: Dict[str, Any], mode: str, seed: int) -> Dict[str, Any]:
    """Same fills (time, price, band distance, TP/SL distances), random direction. Both directions of every P0 fill are
    simulated once (o['trade'] = P0 side, o['alt'] = opposite side); a trial picks one side per fill (RAND_TRADE) or one
    LONG/SHORT draw per event applied to all fills of that event (RAND_EVENT). Unfilled orders stay unfilled."""
    widx = 0 if p0_run["window"] == "IS" else 1
    fills = [o for o in p0_run["orders"] if o.get("trade")]
    n = len(fills)
    if n == 0 or any("alt" not in o for o in fills):
        return {"mode": mode, "seed": seed, "trials_requested": MC_TRIALS, "valid_trials": 0, "all_valid": False,
                "p99_net_2x_usdt": None, "_p99_raw": None}
    net_l = np.asarray([o["trade"]["net_2x"] if o["side"] > 0 else o["alt"]["net_2x"] for o in fills])
    net_s = np.asarray([o["trade"]["net_2x"] if o["side"] < 0 else o["alt"]["net_2x"] for o in fills])
    pg_l = np.asarray([o["trade"]["price_gross"] if o["side"] > 0 else o["alt"]["price_gross"] for o in fills])
    pg_s = np.asarray([o["trade"]["price_gross"] if o["side"] < 0 else o["alt"]["price_gross"] for o in fills])
    ev_ids = {E: i for i, E in enumerate(sorted({o["E"] for o in fills}))}
    ev_of = np.asarray([ev_ids[o["E"]] for o in fills])
    nets, pgs, longshare = [], [], []
    for t in range(MC_TRIALS):
        rng = np.random.default_rng([seed, t, widx])
        if mode == "RAND_TRADE":
            is_long = rng.integers(0, 2, size=n).astype(bool)
        else:
            is_long = rng.integers(0, 2, size=len(ev_ids)).astype(bool)[ev_of]
        nets.append(float(np.sum(np.where(is_long, net_l, net_s)))); pgs.append(float(np.sum(np.where(is_long, pg_l, pg_s))))
        longshare.append(float(np.mean(is_long)))
    a = np.asarray(nets)
    p99 = float(np.percentile(a, 99))
    return {"mode": mode, "seed": seed, "trials_requested": MC_TRIALS, "valid_trials": MC_TRIALS, "all_valid": True,
            "fills_per_trial": n, "events_with_fills": len(ev_ids),
            "median_net_2x_usdt": rnd(float(np.median(a))), "p95_net_2x_usdt": rnd(float(np.percentile(a, 95))),
            "p99_net_2x_usdt": rnd(p99), "max_net_2x_usdt": rnd(float(np.max(a))),
            "median_price_gross_usdt": rnd(float(np.median(pgs))), "p99_price_gross_usdt": rnd(float(np.percentile(pgs, 99))),
            "mean_long_share": rnd(float(np.mean(longshare)), 4), "_p99_raw": p99}


def run_placebo_a(coins, fine, ticks, funding, p0_cfg: Dict[str, Any], p0_run: Dict[str, Any]) -> Dict[str, Any]:
    """Placebo A (hard gate G15): same days, same coins, same TP/SL; band distance u x d with u ~ U(0,1) per order (20 draws).
    Metric = price net after 2x cost per ORDER PLACED (unfilled orders included)."""
    widx = 0 if p0_run["window"] == "IS" else 1
    fixed = [(o["E"], o["inst_id"], o["adv7"], o["atr"]) for o in p0_run["orders"]]
    if not fixed:
        return {"hard_gate": "G15", "valid": False}
    per_order, nets, fills, fu = [], [], [], []
    for k in range(PLACEBO_DRAWS):
        r = run_window(coins, fine, ticks, funding, {}, p0_cfg, p0_run["window"], True, False,
                       depth_rng=np.random.default_rng([PLACEBO_SEED, k, widx]), fixed_orders=fixed)
        tt = [o["trade"] for o in r["orders"] if o.get("trade")]
        pn = sum(t["price_gross"] - t["cost_2x"] for t in tt)
        per_order.append(pn / len(fixed)); nets.append(sum(t["net_2x"] for t in tt)); fills.append(len(tt)); fu.append(sum(t["funding"] for t in tt))
    return {"mode": "SAME_DAYS_SAME_COINS_RANDOM_BAND_DEPTH_U_TIMES_D", "hard_gate": "G15", "non_gating": False,
            "seed": PLACEBO_SEED, "draws": PLACEBO_DRAWS, "valid": True, "orders_per_draw": len(fixed),
            "mean_fills": rnd(float(np.mean(fills)), 2),
            "mean_price_net_2x_per_order_usdt": rnd(float(np.mean(per_order))),
            "best_draw_price_net_2x_per_order_usdt": rnd(float(np.max(per_order))),
            "worst_draw_price_net_2x_per_order_usdt": rnd(float(np.min(per_order))),
            "mean_net_2x_usdt": rnd(float(np.mean(nets))), "mean_funding_usdt": rnd(float(np.mean(fu))),
            "_mean_raw": float(np.mean(per_order)), "_best_raw": float(np.max(per_order))}


def placebo_a_gate(p0_oos: Dict[str, Any], pa_oos: Dict[str, Any]) -> Dict[str, Any]:
    """G15 (hard, strict): P0 OOS price net (2x) per order > 0 AND placebo mean < half of it AND best draw <= P0."""
    p0 = p0_oos.get("_pn_order_raw")
    if p0 is None or not pa_oos.get("valid"):
        return {"hard_gate": True, "status": "UNVERIFIED", "passed": False}
    mean = pa_oos["_mean_raw"]; best = pa_oos["_best_raw"]
    c1 = p0 > 0; c2 = mean < 0.5 * p0; c3 = best <= p0
    return {"hard_gate": True, "status": "COMPUTED", "p0_oos_price_net_2x_per_order_usdt": rnd(p0),
            "placebo_a_oos_mean_price_net_2x_per_order_usdt": rnd(mean), "half_of_p0_usdt": rnd(0.5 * p0),
            "placebo_a_oos_best_draw_price_net_2x_per_order_usdt": rnd(best),
            "condition_p0_positive": bool(c1), "condition_mean_below_half_p0": bool(c2), "condition_best_draw_not_above_p0": bool(c3),
            "passed": bool(c1 and c2 and c3)}


def flipped_book(p0_run: Dict[str, Any]) -> Dict[str, Any]:
    """Non-gating: every P0 fill taken in the opposite direction (same time and price)."""
    alts = [o["alt"] for o in p0_run["orders"] if o.get("alt")]
    return {"non_gating": True, "fills": len(alts), "net_2x_usdt": rnd(sum(t["net_2x"] for t in alts)),
            "price_gross_usdt": rnd(sum(t["price_gross"] for t in alts))}


# ---------------------------------------------------------------------------
# Gates and verdict
# ---------------------------------------------------------------------------
def neighbor_pass(o: Dict[str, Any]) -> bool:
    return bool(o["_net2_raw"] > 0 and o["_pf2_raw"] is not None and o["_pf2_raw"] >= G6_PASS_PF)


def build_gates(IS: Dict[str, Any], OOS: Dict[str, Any], rand_trade_oos: Dict[str, Any], rand_event_oos: Dict[str, Any],
                nb: Dict[str, bool], g7: Dict[str, Any], beta_res: Dict[str, Any], g15: Dict[str, Any]) -> Dict[str, bool]:
    conc = OOS["coin_concentration"]
    top1v = conc["top1_net_2x_usdt"] if conc["top1_net_2x_usdt"] is not None else 0.0
    exv = conc["net_2x_ex_top1_coin_usdt"] if conc["net_2x_ex_top1_coin_usdt"] is not None else -1.0
    yi = IS["by_event_calendar_year"]; yo = OOS["by_event_calendar_year"]
    def yr_ok(b, y):
        g = b.get(y)
        return bool(g and g["trades"] >= G14_MIN_YEAR_TRADES and g["price_net_2x_usdt"] is not None and g["price_net_2x_usdt"] > 0)
    pos_is = [y for y in ("2023", "2024") if yr_ok(yi, y)]
    pos_oos = [y for y in ("2025", "2026") if yr_ok(yo, y)]
    is_y = {y: (yi.get(y) or {}).get("trades", 0) for y in ("2023", "2024")}
    p99a = rand_trade_oos.get("_p99_raw"); p99b = rand_event_oos.get("_p99_raw")
    gates = {
        "G0_IS_NET_TOTAL_GROSS_AND_FILLS": IS["_net2_raw"] > 0 and (IS["_pg_raw"] + IS["_fu_raw"]) > 0 and IS["filled_trades"] >= MIN_FILLS_IS,
        "G1_OOS_NET_AND_TOTAL_GROSS_POSITIVE": OOS["_net2_raw"] > 0 and (OOS["_pg_raw"] + OOS["_fu_raw"]) > 0,
        "G2_OOS_FILLED_TRADE_COUNT": OOS["filled_trades"] >= MIN_FILLS_OOS,
        "G3_OOS_PF_AND_SHARPE": (OOS["_pf2_raw"] is not None and OOS["_pf2_raw"] >= 1.25
                                 and OOS["_sharpe2_raw"] is not None and OOS["_sharpe2_raw"] >= 0.80),
        "G4_OOS_DAILY_MDD": OOS["_mdd2_raw"] <= 2000.0,
        "G5_BEAT_RANDOM_DIRECTION_MC100_P99_PER_TRADE_AND_PER_EVENT": bool(
            rand_trade_oos.get("all_valid") and rand_event_oos.get("all_valid") and p99a is not None and p99b is not None
            and OOS["_net2_raw"] > p99a and OOS["_net2_raw"] > p99b),
        "G6_NEIGHBOR_ROBUSTNESS_TP_NEIGHBORS_REQUIRED": bool(all(nb.get(k) for k in TP_NEIGHBORS)
                                                             and sum(1 for k in OTHER_NEIGHBORS if nb.get(k)) >= 3),
        "G7_H14_ORTHOGONALITY": bool(g7.get("passed")) and g7.get("status") == "COMPUTED",
        "G8_SINGLE_COIN_CONCENTRATION": OOS["_net2_raw"] > 0 and exv > 0 and (top1v / OOS["_net2_raw"]) <= 0.50,
        "G9_OOS_STOP_PLUS_0_25R_STRESS": (OOS["_net2_raw"] - OOS["_pen_raw"]) > 0,
        "G10_IS_AND_OOS_PRICE_GROSS_POSITIVE": IS["_pg_raw"] > 0 and OOS["_pg_raw"] > 0,
        "G11_EXECUTED_EVENT_RATE_AND_MIN_IS_YEAR_FILLS": bool(
            IS["executed_event_rate"] is not None and OOS["executed_event_rate"] is not None
            and IS["executed_event_rate"] >= G11_MIN_EXECUTED_RATE and OOS["executed_event_rate"] >= G11_MIN_EXECUTED_RATE
            and is_y["2023"] >= MIN_IS_YEAR_FILLS and is_y["2024"] >= MIN_IS_YEAR_FILLS),
        "G12_PRICE_EDGE_AFTER_2X_COST_PER_FILL_AND_PER_ORDER": bool(
            all(x["_pn_fill_raw"] is not None and x["_pn_fill_raw"] >= MIN_PER_FILL_EDGE_USDT for x in (IS, OOS))
            and all(x["_pn_order_raw"] is not None and x["_pn_order_raw"] >= MIN_PER_ORDER_EDGE_USDT for x in (IS, OOS))),
        "G13_OOS_BETA_RESIDUAL_VS_MATURE_POOL": beta_res.get("status") == "COMPUTED" and bool(beta_res.get("passed")),
        "G14_CALENDAR_YEAR_PRICE_SIGN_CONSISTENCY": len(pos_is) + len(pos_oos) >= G14_MIN_POSITIVE_YEARS and len(pos_is) >= 1 and len(pos_oos) >= 1,
        "G15_PLACEBO_A_RANDOM_BAND_DEPTH_STRICT": g15.get("status") == "COMPUTED" and bool(g15.get("passed")),
    }
    assert list(gates) == GATE_KEYS
    return {k: bool(v) for k, v in gates.items()}


def decide_verdict(gates: Dict[str, bool], data_invalid: bool) -> str:
    if data_invalid:
        return "DATA_INVALID_MISSING_FUNDING_GT_1PCT"
    if len(gates) == 16 and all(gates.values()):
        return "PROVISIONAL_ALL_GATES_PASSED_SURVIVORSHIP_CAP"
    return "ELIMINATED"


# ---------------------------------------------------------------------------
# PnL-free precheck
# ---------------------------------------------------------------------------
def precheck_table(coins, fine, ticks, tick_audit, funding, elig_by_day) -> Dict[str, Any]:
    pre: Dict[str, Any] = {"trials": {}}
    p0b: Dict[str, Dict[str, Any]] = {}
    for cfg in TRIALS:
        tid = cfg["id"]; pre["trials"][tid] = {}
        for w in ("IS", "OOS"):
            r = run_window(coins, fine, ticks, funding, elig_by_day, cfg, w, simulate=False)
            ords = r["orders"]; fl = [o for o in ords if o["filled"]]
            fy: Dict[str, int] = defaultdict(int); oy: Dict[str, int] = defaultdict(int)
            for o in ords:
                oy[year_of(o["E"])] += 1
            for o in fl:
                fy[year_of(o["E"])] += 1
            bars = sum(o["bars_in_day"] for o in ords)
            pm = sum(o.get("planned_fund_miss", 0) for o in fl); po = sum(o.get("planned_fund_obs", 0) for o in fl)
            blk = {"scheduled_events": r["scheduled_events"], "executed_events": r["executed_events"],
                   "executed_event_rate": rnd(r["executed_events"] / r["scheduled_events"], 6) if r["scheduled_events"] else None,
                   "pool_size_per_scheduled_event": dist5(np.asarray(r["pool_sizes"], dtype=np.float64)),
                   "selection_counters": r["counters"], "orders_placed": len(ords), "orders_by_year": dict(sorted(oy.items())),
                   "fills": len(fl), "fills_by_event_year": dict(sorted(fy.items())),
                   "fill_rate": rnd(len(fl) / len(ords), 6) if ords else None,
                   "oco_ambiguous_fills": sum(1 for o in fl if o["oco_ambiguous"]),
                   "oco_ambiguous_share_of_fills": rnd(sum(1 for o in fl if o["oco_ambiguous"]) / len(fl), 6) if fl else None,
                   "distinct_coins_ordered": len({o["inst_id"] for o in ords}), "distinct_coins_filled": len({o["inst_id"] for o in fl}),
                   "selected_coin_days_30m_coverage": rnd(bars / (48 * len(ords)), 6) if ords else None,
                   "selected_coin_days_with_missing_30m": sum(1 for o in ords if o["bars_in_day"] < 48),
                   "planned_hold_funding_missing": {"observed": po, "missing": pm, "missing_ratio": rnd(pm / (pm + po), 6) if (pm + po) else 0.0},
                   "band_d_pct_of_open": dist5(np.asarray([100.0 * o["d"] / o["O_E"] for o in ords], dtype=np.float64)) if ords else {"count": 0},
                   "invalid_band_orders": sum(1 for o in ords if o.get("invalid_band"))}
            pre["trials"][tid][w] = blk
            if tid == "P0_PRIMARY":
                p0b[w] = blk
    uni: Dict[str, Any] = {}
    for w in ("IS", "OOS"):
        yr: Dict[str, set] = defaultdict(set)
        for E in event_days(WINDOWS[w]):
            for k in elig_by_day.get(E, {}):
                yr[year_of(E)].add(k)
        uni[w] = {"unique_adv7_eligible_coins_by_year": {y: len(v) for y, v in sorted(yr.items())}}
    pre["tradable_universe"] = uni
    gaps: Dict[str, Any] = {}
    for w, win in WINDOWS.items():
        per = {}
        for inst_id, f in fine.items():
            ts = f["ts"][(f["ts"] >= win["start"]) & (f["ts"] < win["force_close"])]
            if ts.size < 2:
                continue
            g = np.diff(ts) // M30_MS - 1
            if np.any(g > 0):
                per[inst_id] = {"missing_bars": int(np.sum(g[g > 0])), "gap_events": int(np.sum(g > 0)), "max_gap_bars": int(g.max())}
        tot = sum(int(((f["ts"] >= win["start"]) & (f["ts"] < win["force_close"])).sum()) for f in fine.values())
        gaps[w] = {"coins_with_30m_gaps": len(per), "total_missing_30m_bars_inside_listed_span": sum(v["missing_bars"] for v in per.values()),
                   "total_30m_bars": tot, "per_coin": dict(sorted(per.items()))}
    pre["fine_bar_gaps_30m"] = gaps
    pre["tick_audit"] = tick_audit
    conds = {}
    for w in ("IS", "OOS"):
        b = p0b[w]
        conds[f"{w}_selected_coin_days_30m_coverage_ge_0_99"] = bool((b["selected_coin_days_30m_coverage"] or 0) >= LOCK_MIN_30M_COVERAGE)
        conds[f"{w}_executed_event_rate_ge_0_95"] = bool((b["executed_event_rate"] or 0) >= LOCK_MIN_EXECUTED_RATE)
        conds[f"{w}_median_pool_ge_20"] = bool((b["pool_size_per_scheduled_event"].get("median") or 0) >= LOCK_MIN_MEDIAN_POOL)
        conds[f"{w}_p0_fills_ge_400"] = b["fills"] >= LOCK_MIN_P0_FILLS
        conds[f"{w}_oco_ambiguous_share_le_0_05"] = bool(b["oco_ambiguous_share_of_fills"] is not None and b["oco_ambiguous_share_of_fills"] <= LOCK_MAX_OCO_AMBIGUOUS_SHARE)
        conds[f"{w}_planned_hold_missing_funding_le_1pct"] = b["planned_hold_funding_missing"]["missing_ratio"] <= LOCK_MAX_MISSING_FUNDING
        conds[f"{w}_distinct_filled_coins_ge_20"] = b["distinct_coins_filled"] >= LOCK_MIN_DISTINCT_FILLED_COINS
        ex_t = b["selection_counters"].get("excluded_tick_unknown", 0)
        conds[f"{w}_tick_unknown_exclusions_le_1pct_of_orders"] = ex_t <= LOCK_MAX_TICK_MISSING_SHARE * max(1, b["orders_placed"])
    for y in ("2023", "2024"):
        conds[f"IS_{y}_p0_fills_ge_60"] = p0b["IS"]["fills_by_event_year"].get(y, 0) >= LOCK_MIN_IS_YEAR_FILLS
    pre["lock_preconditions_pnl_free"] = {"conditions": conds, "all_passed": all(conds.values()),
                                          "rule": "任一項未過：H31 v2 不鎖版、不開跑，不准調任何參數；只能另提新題目並把本預檢列為事前曝光。全過也要 77 本人核准才鎖版。"}
    return pre


def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    _disable_network()
    t0 = time.time()
    ap = argparse.ArgumentParser(description="H31 v2 offline pre-registered backtest")
    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H30 input files")
    ap.add_argument("--tick-manifest", default=None, help="cache_v3_manifest.json of the frozen release (default: <data-root>/ex_usdc_286/cache_v3_manifest.json)")
    ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (default: <script dir>/data/{H14_CSV_NAME})")
    ap.add_argument("--okx-specs", default=None, help=f"Optional {OKX_SPECS_NAME} (non-gating rounding diagnostic)")
    ap.add_argument("--out", default=None, help="Results JSON path")
    ap.add_argument("--pool-precheck-only", action="store_true", help="PnL-free precheck (coverage, 30m gaps, universe, fill counts)")
    args = ap.parse_args(argv)
    base = Path(__file__).resolve().parent
    data_root = Path(args.data_root)
    spec_path = base / SPEC_FILENAME
    tick_path = Path(args.tick_manifest) if args.tick_manifest else data_root / REL_TICK_MANIFEST
    h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
    default_out = "H31_v2_pool_precheck.json" if args.pool_precheck_only else "H31_v2_results.json"
    out_path = Path(args.out) if args.out else base / default_out
    out_path.parent.mkdir(parents=True, exist_ok=True)

    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H31 v2 spec", text=True)
    script_sha = sha256_posix_text(Path(__file__).resolve())
    print("[1/6] candles (286 npz, SHA256 per file) + 30m bars + ticks ...", flush=True)
    coins, n_npz = load_candles(data_root / REL_MANIFEST, data_root / REL_NPZ_ROOT)
    fine, fine_audit = load_fine_bars(data_root / REL_NPZ_ROOT, coins)
    ticks, tick_audit = load_ticks(tick_path, coins)
    print("[2/6] vol4h (causal ADV7 >= 20M, listing table) ...", flush=True)
    elig_by_day, monthly = load_causal_volume(data_root / REL_VOL_DB, coins)
    lt = load_listing_table(data_root / REL_VOL_DB)
    print("[3/6] funding archive ...", flush=True)
    funding, f_audit = load_funding(data_root / REL_FUND_DB, coins)
    hashes = {"hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX) for spec/runner; raw bytes for data",
              "spec_sha256": spec_sha, "runner_script_sha256": script_sha, "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256,
              "verified_npz_file_count": n_npz, "tick_manifest_sha256": EXPECTED_TICK_MANIFEST_SHA256,
              "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256, "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256,
              "listing_table_sha256": lt["table_sha256"]}
    if args.pool_precheck_only:
        res = {"research_id": RESEARCH_ID, "version": "v2", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
               "hashes": hashes, "fine_bar_audit": fine_audit, "funding_audit": f_audit, "monthly_adv7_eligible_coins": monthly,
               "known_limitations": KNOWN_LIMITATIONS,
               "precheck": precheck_table(coins, fine, ticks, tick_audit, funding, elig_by_day)}
        out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"pool precheck -> {out_path} lock_preconditions_all_passed={res['precheck']['lock_preconditions_pnl_free']['all_passed']}", flush=True)
        write_parts_manifest(out_path)
        return res
    okx_specs = None
    if args.okx_specs:
        verify_sha256(Path(args.okx_specs), EXPECTED_OKX_SPECS_SHA256, "OKX contract specs snapshot")
        okx_specs = json.loads(Path(args.okx_specs).read_text(encoding="utf-8"))
    verify_sha256(h14_csv, EXPECTED_H14_CSV_SHA256, "H14 daily pnl csv")
    hashes["h14_csv_sha256"] = EXPECTED_H14_CSV_SHA256

    print("[4/6] P0 + N1-N6 (IS & OOS) + placebo A ...", flush=True)
    trials_out: Dict[str, Any] = {}; raw: Dict[str, Dict[str, Any]] = {}; p0_runs: Dict[str, Dict[str, Any]] = {}
    for cfg in TRIALS:
        tid = cfg["id"]; prim = tid == "P0_PRIMARY"
        raw[tid] = {}; trials_out[tid] = {"params": cfg}
        for w in ("IS", "OOS"):
            r = run_window(coins, fine, ticks, funding, elig_by_day, cfg, w, True, want_alt=prim)
            s = summarize(r, prim, okx_specs if prim else None)
            if prim:
                p0_runs[w] = r
            raw[tid][w] = s; trials_out[tid][w] = s
    p0 = TRIALS[0]
    placebo = {w: run_placebo_a(coins, fine, ticks, funding, p0, p0_runs[w]) for w in ("IS", "OOS")}
    print("[5/6] random direction controls MC100 (per-trade and per-event) ...", flush=True)
    rand = {w: {"per_trade": run_random(p0_runs[w], "RAND_TRADE", MC_TRADE_SEED),
                "per_event": run_random(p0_runs[w], "RAND_EVENT", MC_EVENT_SEED)} for w in ("IS", "OOS")}
    print("[6/6] G7 + beta + gates ...", flush=True)
    g7 = compute_g7(h14_csv, p0_runs["OOS"])
    xs, ys = mature_ew_pairs(coins, lt["mature"], p0_runs["OOS"])
    beta_res = beta_residual_gate(xs, ys, raw["P0_PRIMARY"]["OOS"]["_net2_raw"])
    g15 = placebo_a_gate(raw["P0_PRIMARY"]["OOS"], placebo["OOS"])
    nb_detail = {cfg["id"]: {"oos_net_2x_usdt": raw[cfg["id"]]["OOS"]["net_2x_usdt"], "oos_pf_2x": raw[cfg["id"]]["OOS"]["pf_2x"],
                             "passed": neighbor_pass(raw[cfg["id"]]["OOS"])} for cfg in TRIALS[1:]}
    nb = {k: v["passed"] for k, v in nb_detail.items()}
    IS = raw["P0_PRIMARY"]["IS"]; OOS = raw["P0_PRIMARY"]["OOS"]
    gates = build_gates(IS, OOS, rand["OOS"]["per_trade"], rand["OOS"]["per_event"], nb, g7, beta_res, g15)
    data_invalid = bool(IS["_missing_ratio_raw"] > 0.01 or OOS["_missing_ratio_raw"] > 0.01)
    verdict = decide_verdict(gates, data_invalid)
    passed = sum(gates.values())
    csv_text = orders_csv_text(p0_runs); csv_bytes = csv_text.encode("utf-8")
    hashes.update({"p0_orders_csv_sha256": hashlib.sha256(csv_bytes).hexdigest(), "p0_orders_csv_bytes": len(csv_bytes),
                   "p0_orders_csv_rows": csv_text.count("\n") - 1, "p0_orders_csv_plain_text_parts": csv_parts(csv_bytes)})
    result: Dict[str, Any] = {
        "research_id": RESEARCH_ID, "version": "v2", "offline_research_only": True,
        "executed_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": verdict, "gates_passed_count": passed, "gates_total": len(gates), "gates": gates,
        "gate_inputs": {
            "oos_random_per_trade_p99_net_2x_usdt": rand["OOS"]["per_trade"]["p99_net_2x_usdt"],
            "oos_random_per_event_p99_net_2x_usdt": rand["OOS"]["per_event"]["p99_net_2x_usdt"],
            "g5_both_must_be_beaten": "OOS 2x 淨利須同時大於逐筆與逐事件兩個隨機方向 MC100 p99；任一無效 → G5 未過。",
            "neighbor_detail": nb_detail,
            "g6_rule": "N1（止盈 1.0%）與 N2（止盈 2.0%）都要過，且 N3–N6 至少 3 組過；過 = OOS 2x 淨利 > 0 且 PF >= 1.15。",
            "tp_values_all_reported": {k: {"tp": c["tp"], "IS_net_2x_usdt": raw[c["id"]]["IS"]["net_2x_usdt"], "OOS_net_2x_usdt": raw[c["id"]]["OOS"]["net_2x_usdt"],
                                           "OOS_pf_2x": raw[c["id"]]["OOS"]["pf_2x"]} for k, c in
                                       (("P0_PRIMARY", TRIALS[0]), ("N1_TP_1_0PCT", TRIALS[1]), ("N2_TP_2_0PCT", TRIALS[2]))},
            "beta_residual_oos": beta_res, "placebo_a_gate_G15": g15,
            "is_event_year_fills": {y: (IS["by_event_calendar_year"].get(y) or {}).get("trades", 0) for y in ("2023", "2024")},
            "executed_event_rate": {"IS": IS["executed_event_rate"], "OOS": OOS["executed_event_rate"]},
            "price_net_2x_per_fill_usdt": {"IS": IS["price_net_2x_per_fill_usdt"], "OOS": OOS["price_net_2x_per_fill_usdt"]},
            "price_net_2x_per_order_incl_unfilled_usdt": {"IS": IS["price_net_2x_per_order_incl_unfilled_usdt"],
                                                          "OOS": OOS["price_net_2x_per_order_incl_unfilled_usdt"]}},
        "data_invalid_missing_funding": data_invalid,
        "series_trial_ledger": {"prior_trials_approx_through_h30_v1": PRIOR_TRIALS_APPROX, "h31_v1_additions": H31_TRIAL_ADDITIONS, "h31_v2_additions": H31_V2_TRIAL_ADDITIONS,
                                "cumulative_trials_approx": PRIOR_TRIALS_APPROX + H31_TRIAL_ADDITIONS,
                                "note": "v2 只修 G5 對照程式錯誤、不增試驗，累計仍為 116。依指示 +1 記為 116（H30 v1 未開跑擱置，仍計入 115）。策略組 7543023540 的算法（H29 止 113）下本題為 115。若把 P0 + N1–N6 七組都計入則為 122（策略組算法 121）。判讀多重檢定時以較保守者看。隨機對照與安慰劑不計入試驗。"},
        "hashes": hashes,
        "chassis_reference": {"h26_v1_runner_sha256": H26_V1_RUNNER_SHA256, "h29_v3_runner_sha256": H29_V3_RUNNER_SHA256},
        "conclusion_scope": "結論只及於鎖定的 286 檔 OKX USDT 永續中、每天 ADV7 >= 20M 且流動性前 8 名的幣，以 30m OHLC 與保守成交假設模擬的每日 maker 波動帶 OCO 掛單加短線止盈；不得外推到更細的真實撮合、其他交易所或實盤。",
        "known_limitations": KNOWN_LIMITATIONS, "interpretation_notes": INTERPRETATION_NOTES,
        "fine_bar_audit": fine_audit, "tick_audit": tick_audit, "funding_audit": f_audit, "monthly_adv7_eligible_coins": monthly,
        "trials": trials_out,
        "flipped_book_non_gating": {w: flipped_book(p0_runs[w]) for w in ("IS", "OOS")},
        "placebos": {"IS": strip_private(placebo["IS"]), "OOS": strip_private(placebo["OOS"]),
                     "labels": "A_random_band_depth = hard gate G15 (OOS decides, strict, per order incl. unfilled)"},
        "random_mc100": rand, "g7_h14_orthogonality": g7,
    }
    result["runtime_seconds"] = round(time.time() - t0, 1)
    clean = strip_private(result)
    csv_path = out_path.with_name(out_path.stem + "_p0_orders.csv")
    csv_path.write_bytes(csv_bytes)
    out_path.write_text(json.dumps(clean, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"verdict={verdict} gates={passed}/{len(gates)} -> {out_path}", flush=True)
    write_parts_manifest(out_path)
    print(f"p0 orders csv sha256={hashes['p0_orders_csv_sha256']} rows={hashes['p0_orders_csv_rows']}", flush=True)
    return clean


if __name__ == "__main__":
    main()
```
