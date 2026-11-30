"""Frozen extract of run_audit_sim from PR #7 head 02716826e82383f71eac4b0b67615e222b491ce6
research/long_struct_01/code/engine/run_q38_audit_01.py lines 44-330. Baseline only. Do not edit.
"""
M30, H1, H4, H8, DAY = 1800000, 3600000, 14400000, 28800000, 86400000
MS_PER_YEAR = 365.25 * DAY
from datetime import datetime, timezone, timedelta
TZ_UTC = timezone.utc
def ym_utc(ts): return datetime.fromtimestamp(ts / 1000.0, TZ_UTC).strftime("%Y-%m")
def yr_utc(ts): return datetime.fromtimestamp(ts / 1000.0, TZ_UTC).strftime("%Y")
def run_audit_sim(raw, bars, spec, ov_raw_ts=None, cands_pre=None, max_lev_pre=None, boundary_mode="default", record_events=False, record_trades_detail=False):
    """Exact sim_50k_v3_2_sl_fix logic with:
    - event-level funding telemetry (8h vs non-8h, real vs miss)
    - boundary_mode:
        'default'              : standard engine (t30 > p['ets'], funding before exit at t30)
        'exclude_jitter_exit'  : exclude funding at exit bar if ts_raw > t30 (narrow window: exit happened before +jitter s)
        'include_jitter_entry' : include funding at entry bar t30 == p['ets'] if ts_raw > t30 (narrow window: entry at bar open before +jitter s)
    """
    legs = spec["legs"]
    init_cap = float(spec.get("initial_capital_u", 50000.0))
    lev_cfg = float(spec.get("leverage", 10.0))
    default_mmr = float(spec.get("mmr_approx", 0.01))
    mfee = float(spec.get("maker_fee", 0.0002))
    tfee = float(spec.get("taker_fee", 0.0005))
    slip = float(spec.get("slip_mkt", 0.0003))
    cands_by_bar, max_lev = (cands_pre, max_lev_pre) if cands_pre is not None else a.build_cands(raw, legs, lev_cfg)

    pend, pos, blk, dpnl, streak, pause_u = {}, {}, {}, {}, [0]*len(legs), [0]*len(legs)
    trades, last_c = [], {}
    real_eq = init_cap; mpk = init_cap; mdd_u = mdd_p = 0.0; halted = False

    f_ev_real_8h = 0; f_ev_real_non8h = 0; f_ev_miss_8h = 0
    real_fund_u = 0.0
    events_set = set() if record_events else None
    jitter_exit_hits = 0; jitter_exit_pnl_u = 0.0
    jitter_entry_hits = 0; jitter_entry_pnl_u = 0.0
    jitter_mid_hits = 0

    # For yearly/monthly MTM MDD tracking
    yr_eq_series = {}
    ym_eq_series = {}

    def cur_px(inst, t30, fb):
        j = raw[inst]["d30"][0].get(t30)
        if j is not None:
            c = float(raw[inst]["d30"][1][j][3]); last_c[inst] = c; return c
        return last_c.get(inst, fb)

    def calc_flt(t30):
        tot = 0.0
        for (li, inst), p in pos.items():
            px = cur_px(inst, t30, p["ep"])
            tot += p["not"] * ((px - p["ep"]) / p["ep"] if p["side"] == "long" else (p["ep"] - px) / p["ep"]) - p["ef"]
        return tot

    for t30 in bars:
        # 1. Funding
        for (li, inst), p in pos.items():
            if t30 > p["ets"]:
                rt = raw[inst]["fmap"].get(t30)
                if rt is not None:
                    ts_r = ov_raw_ts.get(inst, {}).get(t30, t30) if ov_raw_ts else t30
                    has_pos_jitter = (ts_r > t30)
                    # Check if this bar will also exit this position (SL or TP)
                    will_exit = False
                    if has_pos_jitter:
                        j = raw[inst]["d30"][0].get(t30)
                        if j is not None:
                            o, h, l, c = raw[inst]["d30"][1][j]
                            if p["side"] == "long":
                                will_exit = (l <= p["sl"]) or (h >= p["tp"])
                            else:
                                will_exit = (h >= p["sl"]) or (l <= p["tp"])
                    fp = (-p["not"] * rt) if p["side"] == "long" else (p["not"] * rt)
                    if has_pos_jitter and will_exit:
                        jitter_exit_hits += 1
                        jitter_exit_pnl_u += fp
                        if boundary_mode == "exclude_jitter_exit":
                            continue
                    elif has_pos_jitter:
                        jitter_mid_hits += 1

                    p["fund"] += fp; real_eq += fp; real_fund_u += fp
                    if t30 % H8 == 0: f_ev_real_8h += 1
                    else: f_ev_real_non8h += 1
                    if record_events:
                        events_set.add((li, inst, t30, "real_8h" if (t30 % H8 == 0) else "real_non8h"))
                elif t30 % H8 == 0:
                    f_ev_miss_8h += 1
                    if record_events:
                        events_set.add((li, inst, t30, "miss_8h"))

        # 2. Expire TTL
        for k in [k for k, od in pend.items() if t30 >= od["exp"]]: del pend[k]

        # 3. Signals
        if not halted and t30 % H4 == 0 and t30 in cands_by_bar:
            ud = t30 // DAY
            for _, li, inst, px, tr in sorted(cands_by_bar[t30], key=lambda x: x[0]):
                lg = legs[li]; side = "long" if lg["mode"] == "fib_long" else "short"
                if (li, inst) in pos or (li, inst) in pend or blk.get((li, inst), 0) > t30 or t30 < pause_u[li]: continue
                eq_now = real_eq + calc_flt(t30)
                dlim = (eq_now * float(lg["daily_loss_eq_pct"])) if lg.get("daily_loss_eq_pct") else float(lg["daily_loss_limit"])
                if dpnl.get((li, ud), 0.0) <= -dlim: continue
                used_slots = len({k[1] for k in pos if k[0] == li} | {k[1] for k in pend if k[0] == li})
                if used_slots >= int(lg["max_slots"]): continue
                rk = min(float(lg["risk_cap_u"]), max(0.0, eq_now) * float(lg["risk_eq_pct"])) if lg.get("risk_eq_pct") else float(lg["risk_per_trade"])
                nt = rk / float(lg["sl_pct"])
                req_im = nt / max_lev[inst]; est_fee = nt * (tfee if tr else mfee)
                used_im = sum(p["im"] for p in pos.values()) + sum(o["im"] for o in pend.values())
                if eq_now <= 0.0 or nt <= 0.0 or (eq_now - used_im) < (req_im + est_fee): continue
                pend[(li, inst)] = {"px": px, "tr": tr, "side": side, "not": nt, "im": req_im, "exp": t30 + int(float(lg["ttl_hours"]) * H1), "pts": t30}

        # 4. Exits before liq
        if not halted and pos:
            cl = []
            for (li, inst), p in list(pos.items()):
                j = raw[inst]["d30"][0].get(t30)
                if j is None: continue
                o, h, l, c = raw[inst]["d30"][1][j]; last_c[inst] = c
                slh = (l <= p["sl"]) if p["side"] == "long" else (h >= p["sl"])
                tph = (h >= p["tp"]) if p["side"] == "long" else (l <= p["tp"])
                if not slh and not tph: continue
                if slh:
                    if p["side"] == "long":
                        epx = (o if o <= p["sl"] else p["sl"]) * (1.0 - slip)
                        rs = "sl_gap_open" if o <= p["sl"] else "sl"
                    else:
                        epx = (o if o >= p["sl"] else p["sl"]) * (1.0 + slip)
                        rs = "sl_gap_open" if o >= p["sl"] else "sl"
                else:
                    epx = p["tp"] * (1.0 - slip if p["side"] == "long" else 1.0 + slip); rs = "tp"
                xf = p["not"] * (epx / p["ep"]) * tfee
                gr = p["not"] * ((epx - p["ep"]) / p["ep"] if p["side"] == "long" else (p["ep"] - epx) / p["ep"])
                pnl_exf = gr - p["ef"] - xf; pnl = pnl_exf + p["fund"]
                ud = t30 // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; real_eq += pnl_exf
                trades.append({"inst": inst, "side": p["side"], "ets": p["ets"], "xts": t30, "net": pnl, "fund": p["fund"], "fee": p["ef"] + xf, "reason": rs})
                lg = legs[li]; lsl = int(lg.get("loss_streak_limit", 0))
                if pnl < 0:
                    streak[li] += 1
                    if lsl > 0 and streak[li] >= lsl:
                        pause_u[li] = t30 + int(float(lg.get("loss_streak_pause_hours", 24)) * H1); streak[li] = 0
                else:
                    streak[li] = 0
                cl.append((li, inst))
            for k in cl: pos.pop(k, None)

        # 5. Liquidation
        if not halted and (pos or real_eq <= 0.0):
            w_flt = 0.0; maint_req = 0.0
            for (li, inst), p in pos.items():
                j = raw[inst]["d30"][0].get(t30)
                wpx = (float(raw[inst]["d30"][1][j][2]) if p["side"] == "long" else float(raw[inst]["d30"][1][j][1])) if j is not None else last_c.get(inst, p["ep"])
                w_flt += p["not"] * ((wpx - p["ep"]) / p["ep"] if p["side"] == "long" else (p["ep"] - wpx) / p["ep"]) - p["ef"]
                maint_req += p["not"] * (default_mmr + tfee)
            if real_eq + w_flt <= maint_req:
                for (li, inst), p in list(pos.items()):
                    j = raw[inst]["d30"][0].get(t30)
                    wpx = (float(raw[inst]["d30"][1][j][2]) if p["side"] == "long" else float(raw[inst]["d30"][1][j][1])) if j is not None else last_c.get(inst, p["ep"])
                    epx = wpx * (1.0 - slip if p["side"] == "long" else 1.0 + slip)
                    gr = p["not"] * ((epx - p["ep"]) / p["ep"] if p["side"] == "long" else (p["ep"] - epx) / p["ep"])
                    xf = p["not"] * (epx / p["ep"]) * tfee
                    pnl_exf = gr - p["ef"] - xf; pnl = pnl_exf + p["fund"]; real_eq += pnl_exf
                    trades.append({"inst": inst, "side": p["side"], "ets": p["ets"], "xts": t30, "net": pnl, "fund": p["fund"], "fee": p["ef"] + xf, "reason": "liq"})
                pos.clear(); pend.clear(); real_eq = max(0.0, real_eq); halted = True

        # 6. Pending fills
        dp = []
        for (li, inst), od in list(pend.items()):
            j = raw[inst]["d30"][0].get(t30)
            if j is None: continue
            o, h, l, c = raw[inst]["d30"][1][j]; last_c[inst] = c; side = od["side"]
            fl, fpx = False, od["px"]
            if od["tr"]:
                if o <= od["px"]: fl, fpx = True, o * (1.0 - slip)
                elif l <= od["px"]: fl, fpx = True, od["px"] * (1.0 - slip)
            elif (side == "long" and l <= od["px"]) or (side == "short" and h >= od["px"]): fl = True
            if fl:
                eq_now = real_eq + calc_flt(t30); used_pos_im = sum(p["im"] for p in pos.values())
                if halted or eq_now <= 0.0 or (eq_now - used_pos_im) < od["im"]:
                    dp.append((li, inst)); continue
                lg = legs[li]; nt = od["not"]; ef = nt * (tfee if od["tr"] else mfee)
                tp_px = fpx * (1.0 + float(lg["tp_pct"]) if side == "long" else 1.0 - float(lg["tp_pct"]))
                sl_px = fpx * (1.0 - float(lg["sl_pct"]) if side == "long" else 1.0 + float(lg["sl_pct"]))
                if (l <= sl_px) if side == "long" else (h >= sl_px):
                    epx = sl_px * (1.0 - slip if side == "long" else 1.0 + slip)
                    gr = nt * ((epx - fpx) / fpx if side == "long" else (fpx - epx) / fpx)
                    xf = nt * (epx / fpx) * tfee; pnl = gr - ef - xf
                    ud = t30 // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; real_eq += pnl
                    trades.append({"inst": inst, "side": side, "ets": t30, "xts": t30, "net": pnl, "fund": 0.0, "fee": ef + xf, "reason": "same_bar_sl"})
                else:
                    # Check entry boundary with +jitter funding at t30
                    init_fund = 0.0
                    if ov_raw_ts:
                        rt_e = raw[inst]["fmap"].get(t30)
                        if rt_e is not None and ov_raw_ts.get(inst, {}).get(t30, t30) > t30:
                            fp_e = (-nt * rt_e) if side == "long" else (nt * rt_e)
                            jitter_entry_hits += 1
                            jitter_entry_pnl_u += fp_e
                            if boundary_mode == "include_jitter_entry":
                                init_fund = fp_e; real_eq += fp_e; real_fund_u += fp_e
                    pos[(li, inst)] = {"ep": fpx, "ets": t30, "not": nt, "im": od["im"], "ef": ef, "tp": tp_px, "sl": sl_px, "side": side, "fund": init_fund}
                dp.append((li, inst))
        for k in dp: pend.pop(k, None)

        # 7. MTM DD (overall + per year/month if requested)
        flt = calc_flt(t30); eq = max(0.0, real_eq + flt)
        mpk = max(mpk, eq); dd = mpk - eq
        mdd_u = max(mdd_u, dd); mdd_p = max(mdd_p, dd / mpk * 100.0 if mpk > 0 else 0.0)
        if record_trades_detail:
            y = yr_utc(t30); ym = ym_utc(t30)
            st_y = yr_eq_series.setdefault(y, [eq, eq, 0.0, eq]) # start, peak, mdd_pct, end
            st_y[1] = max(st_y[1], eq); st_y[2] = max(st_y[2], (st_y[1] - eq) / st_y[1] * 100.0 if st_y[1] > 0 else 0.0); st_y[3] = eq
            st_m = ym_eq_series.setdefault(ym, [eq, eq, 0.0, eq])
            st_m[1] = max(st_m[1], eq); st_m[2] = max(st_m[2], (st_m[1] - eq) / st_m[1] * 100.0 if st_m[1] > 0 else 0.0); st_m[3] = eq

        # 8. 1H cancel
        if (t30 + M30) % H1 == 0:
            hb = t30 - M30; d1 = []
            for (li, inst), od in pend.items():
                if not legs[li].get("use_1h_cancel", False) or od["side"] != "short" or od["pts"] > hb: continue
                j1 = raw[inst]["d1h"][0].get(hb)
                if j1 is None: continue
                o, h, l, c = raw[inst]["d1h"][1][j1]
                if c > o and h > l and (h - c) * 5.0 <= (h - l):
                    blk[(li, inst)] = ((hb // H4) + 1) * H4; d1.append((li, inst))
            for k in d1: pend.pop(k, None)

    end_flt = calc_flt(bars[-1]); end_eq = max(0.0, real_eq + end_flt)
    yrs = max((bars[-1] - bars[0]) / MS_PER_YEAR, 1e-6)
    cagr = (((end_eq / init_cap) ** (1.0 / yrs) - 1.0) * 100.0) if end_eq > 0 else -100.0
    tot_real = f_ev_real_8h + f_ev_real_non8h
    tot_all = tot_real + f_ev_miss_8h

    def trade_stats(tlist):
        n = len(tlist)
        if n == 0:
            return {"trades": 0, "win_rate_pct": 0.0, "net_pnl_u": 0.0, "profit_factor": 0.0, "expectancy_u": 0.0, "fund_u": 0.0, "fee_u": 0.0}
        wins = [t["net"] for t in tlist if t["net"] > 0]
        losses = [-t["net"] for t in tlist if t["net"] < 0]
        gw = sum(wins); gl = sum(losses)
        net = sum(t["net"] for t in tlist)
        return {
            "trades": n,
            "win_rate_pct": round(100.0 * len(wins) / n, 2),
            "net_pnl_u": round(net, 2),
            "profit_factor": round(gw / gl, 3) if gl > 0 else (999.0 if gw > 0 else 0.0),
            "expectancy_u": round(net / n, 3),
            "fund_u": round(sum(t["fund"] for t in tlist), 2),
            "fee_u": round(sum(t["fee"] for t in tlist), 2),
        }

    out = {
        "trades": len(trades),
        "final_eq_u": round(end_eq, 2),
        "ret_eq_pct": round((end_eq - init_cap) / init_cap * 100.0, 2),
        "cagr_eq_pct": round(cagr, 2),
        "mtm_mdd_pct": round(mdd_p, 2),
        "ann_calmar_eq": round(cagr / mdd_p, 3) if mdd_p > 0 else 0.0,
        "f_ev_real_8h": f_ev_real_8h,
        "f_ev_real_non8h": f_ev_real_non8h,
        "f_ev_real_total": tot_real,
        "f_ev_miss_8h": f_ev_miss_8h,
        "f_ev_denom_total": tot_all,
        "funding_coverage_pct": round(100.0 * tot_real / tot_all, 2) if tot_all else 100.0,
        "real_fund_u": round(real_fund_u, 2),
        "jitter_boundary": {
            "mid_hold_jitter_events": jitter_mid_hits,
            "exit_bar_jitter_events": jitter_exit_hits,
            "exit_bar_jitter_pnl_u": round(jitter_exit_pnl_u, 2),
            "entry_bar_jitter_events": jitter_entry_hits,
            "entry_bar_jitter_pnl_u": round(jitter_entry_pnl_u, 2),
        },
        "overall_trade_stats": trade_stats(trades),
        "long_stats": trade_stats([t for t in trades if t["side"] == "long"]),
        "short_stats": trade_stats([t for t in trades if t["side"] == "short"]),
    }
    if record_events:
        out["events_set"] = events_set
    if record_trades_detail:
        by_yr = {}
        for y, st in sorted(yr_eq_series.items()):
            tl = [t for t in trades if yr_utc(t["xts"]) == y]
            d = trade_stats(tl)
            d["mtm_mdd_pct"] = round(st[2], 2)
            d["end_eq_u"] = round(st[3], 2)
            by_yr[y] = d
        by_ym = {}
        for ym, st in sorted(ym_eq_series.items()):
            tl = [t for t in trades if ym_utc(t["xts"]) == ym]
            d = trade_stats(tl)
            d["mtm_mdd_pct"] = round(st[2], 2)
            d["end_eq_u"] = round(st[3], 2)
            by_ym[ym] = d
        out["by_year"] = by_yr
        out["by_month"] = by_ym
    return out
