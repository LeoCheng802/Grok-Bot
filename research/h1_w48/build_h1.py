from pathlib import Path
frozen = Path("/workspace/pr7_h1_w48/run_audit_sim_frozen.py").read_text()
old_sig = 'def run_audit_sim(raw, bars, spec, ov_raw_ts=None, cands_pre=None, max_lev_pre=None, boundary_mode="default", record_events=False, record_trades_detail=False):'
new_sig = 'def run_h1_open_sim(raw, bars, spec, ov_raw_ts=None, cands_pre=None, max_lev_pre=None, boundary_mode="default", record_events=False, record_trades_detail=False, h1_mode="baseline", h1_w=48):'
assert frozen.count(old_sig) == 1
src = frozen.replace(old_sig, new_sig)
init = "    yr_eq_series = {}\n    ym_eq_series = {}\n"
init2 = init + '''    if h1_mode not in ("baseline", "open_h1_off", "open_h1_on"):
        raise ValueError("h1_mode must be baseline, open_h1_off, or open_h1_on")
    if int(h1_w) != 48:
        raise ValueError("H1 research contract locks W=48; do not scan W")
    h1_intents = {}
    h1_unverified = []
    h1_events = []
    applied_fund_keys = set()
    open_phase = h1_mode != "baseline"
'''
assert src.count(init) == 1
src = src.replace(init, init2)

open_block = r'''
        applied_fund_keys = set()
        bar_unverified = False
        if open_phase and (not halted) and pos:
            opens = {}
            missing = []
            for (li, inst), p in pos.items():
                j = raw[inst]["d30"][0].get(t30)
                if j is None:
                    missing.append({"li": li, "inst": inst, "ets": p["ets"], "why": "missing_d30_bar"})
                    continue
                o = raw[inst]["d30"][1][j][0]
                if o is None:
                    missing.append({"li": li, "inst": inst, "ets": p["ets"], "why": "missing_open"})
                    continue
                opens[(li, inst)] = float(o)
            fund_gate = None
            fund_diag = []
            if not missing:
                for (li, inst), p in pos.items():
                    if not (t30 > p["ets"]):
                        continue
                    rt = raw[inst]["fmap"].get(t30)
                    ts_map = ov_raw_ts.get(inst, {}) if ov_raw_ts is not None else {}
                    if ov_raw_ts is not None:
                        has_ts = t30 in ts_map
                        if has_ts and rt is None:
                            fund_gate = {"li": li, "inst": inst, "why": "rate_missing_while_ts_present"}
                            break
                        if (not has_ts) and rt is not None:
                            fund_gate = {"li": li, "inst": inst, "why": "ts_unconfirmed"}
                            break
                        if (not has_ts) and rt is None and t30 % H8 == 0:
                            fund_diag.append({"li": li, "inst": inst, "why": "known_due_fmap_missing"})
                    else:
                        if rt is not None:
                            fund_diag.append({"li": li, "inst": inst, "why": "event_ts_assumed_fmap_key"})
                        elif t30 % H8 == 0:
                            fund_diag.append({"li": li, "inst": inst, "why": "known_due_fmap_missing"})
            if missing or fund_gate is not None:
                why = list(missing) if missing else [fund_gate]
                h1_unverified.append({"t30": t30, "why": why})
                h1_events.append({"t30": t30, "kind": "open_path_unverified", "why": why})
                bar_unverified = True
            else:
                if fund_diag:
                    h1_unverified.append({"t30": t30, "why": list(fund_diag)})
                    h1_events.append({"t30": t30, "kind": "funding_gap_diagnostic", "why": list(fund_diag)})
                for (li, inst), p in list(pos.items()):
                    if not (t30 > p["ets"]):
                        continue
                    rt = raw[inst]["fmap"].get(t30)
                    if rt is None:
                        continue
                    ts_map = ov_raw_ts.get(inst, {}) if ov_raw_ts is not None else {}
                    ts_r = ts_map[t30] if ov_raw_ts is not None else t30
                    if ts_r > t30:
                        continue
                    fp = (-p["not"] * rt) if p["side"] == "long" else (p["not"] * rt)
                    p["fund"] += fp
                    real_eq += fp
                    real_fund_u += fp
                    applied_fund_keys.add((li, inst, t30))
                    if t30 % H8 == 0:
                        f_ev_real_8h += 1
                    else:
                        f_ev_real_non8h += 1
                    if record_events:
                        events_set.add((li, inst, t30, "real_8h" if (t30 % H8 == 0) else "real_non8h"))
                w_flt = 0.0
                maint_req = 0.0
                for (li, inst), p in pos.items():
                    wpx = opens[(li, inst)]
                    w_flt += p["not"] * ((wpx - p["ep"]) / p["ep"] if p["side"] == "long" else (p["ep"] - wpx) / p["ep"]) - p["ef"]
                    maint_req += p["not"] * (default_mmr + tfee)
                if real_eq + w_flt <= maint_req or real_eq <= 0.0:
                    for (li, inst), p in sorted(list(pos.items()), key=lambda kv: (kv[0][0], kv[0][1], kv[1]["ets"])):
                        wpx = opens[(li, inst)]
                        epx = wpx * (1.0 - slip if p["side"] == "long" else 1.0 + slip)
                        xf = p["not"] * (epx / p["ep"]) * tfee
                        gr = p["not"] * ((epx - p["ep"]) / p["ep"] if p["side"] == "long" else (p["ep"] - epx) / p["ep"])
                        pnl_exf = gr - p["ef"] - xf
                        pnl = pnl_exf + p["fund"]
                        real_eq += pnl_exf
                        trades.append({"inst": inst, "side": p["side"], "ets": p["ets"], "xts": t30, "net": pnl, "fund": p["fund"], "fee": p["ef"] + xf, "reason": "open_liq", "fill_px": epx})
                        h1_events.append({"t30": t30, "kind": "open_liq", "li": li, "inst": inst, "ets": p["ets"], "side": p["side"], "o": wpx, "fill_px": epx})
                    pos.clear()
                    pend.clear()
                    real_eq = max(0.0, real_eq)
                    halted = True
                    h1_intents.clear()
                else:
                    sl_batch = sorted(list(pos.items()), key=lambda kv: (kv[0][0], kv[0][1], kv[1]["ets"]))
                    sl_closed = []
                    for (li, inst), p in sl_batch:
                        o = opens[(li, inst)]
                        hit = (o <= p["sl"]) if p["side"] == "long" else (o >= p["sl"])
                        if not hit:
                            continue
                        epx = o * (1.0 - slip if p["side"] == "long" else 1.0 + slip)
                        xf = p["not"] * (epx / p["ep"]) * tfee
                        gr = p["not"] * ((epx - p["ep"]) / p["ep"] if p["side"] == "long" else (p["ep"] - epx) / p["ep"])
                        pnl_exf = gr - p["ef"] - xf
                        pnl = pnl_exf + p["fund"]
                        ud = t30 // DAY
                        dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl
                        real_eq += pnl_exf
                        trades.append({"inst": inst, "side": p["side"], "ets": p["ets"], "xts": t30, "net": pnl, "fund": p["fund"], "fee": p["ef"] + xf, "reason": "sl_gap_open", "fill_px": epx, "open_phase": True})
                        lg = legs[li]
                        lsl = int(lg.get("loss_streak_limit", 0))
                        if pnl < 0:
                            streak[li] += 1
                            if lsl > 0 and streak[li] >= lsl:
                                pause_u[li] = t30 + int(float(lg.get("loss_streak_pause_hours", 24)) * H1)
                                streak[li] = 0
                        else:
                            streak[li] = 0
                        sl_closed.append((li, inst))
                        h1_events.append({"t30": t30, "kind": "open_sl_gap", "li": li, "inst": inst, "ets": p["ets"], "side": p["side"], "o": o, "fill_px": epx})
                    for k in sl_closed:
                        pos.pop(k, None)
                        h1_intents.pop(k, None)
                    if h1_mode == "open_h1_on" and pos:
                        intent_batch = []
                        for (li, inst), p in pos.items():
                            it = h1_intents.get((li, inst))
                            if it is None or p["side"] != "long":
                                continue
                            if it["ets"] != p["ets"] or it["ep"] != p["ep"] or it["not"] != p["not"]:
                                h1_intents.pop((li, inst), None)
                                continue
                            intent_batch.append((li, inst, p, it))
                        intent_batch.sort(key=lambda x: (x[0], x[1], x[2]["ets"]))
                        for li, inst, p, it in intent_batch:
                            if (li, inst) not in pos:
                                continue
                            o = opens[(li, inst)]
                            epx = o * (1.0 - slip)
                            xf = p["not"] * (epx / p["ep"]) * tfee
                            pnl_exf = p["not"] * ((epx - p["ep"]) / p["ep"]) - p["ef"] - xf
                            pnl = pnl_exf + p["fund"]
                            ud = t30 // DAY
                            dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl
                            real_eq += pnl_exf
                            trades.append({
                                "inst": inst, "side": "long", "ets": p["ets"], "xts": t30, "net": pnl,
                                "fund": p["fund"], "fee": p["ef"] + xf, "reason": "h1_late_unrl_le0",
                                "fill_px": epx, "d_ts": it["d_ts"], "d_close": it["d_close"],
                                "age_e_bars": (t30 - p["ets"]) / float(M30),
                            })
                            lg = legs[li]
                            lsl = int(lg.get("loss_streak_limit", 0))
                            if pnl < 0:
                                streak[li] += 1
                                if lsl > 0 and streak[li] >= lsl:
                                    pause_u[li] = t30 + int(float(lg.get("loss_streak_pause_hours", 24)) * H1)
                                    streak[li] = 0
                            else:
                                streak[li] = 0
                            pos.pop((li, inst), None)
                            h1_intents.pop((li, inst), None)
                            h1_events.append({"t30": t30, "kind": "h1_fill_e_open", "li": li, "inst": inst, "ets": p["ets"], "o": o, "fill_px": epx, "d_ts": it["d_ts"], "d_close": it["d_close"]})
        if bar_unverified:
            continue
'''

marker = "    for t30 in bars:\n        # 1. Funding\n"
assert src.count(marker) == 1
src = src.replace(marker, "    for t30 in bars:\n" + open_block + "        # 1. Funding\n")

# Skip already-applied open funding in parent step 1; later events still run there.
fund_for = "        for (li, inst), p in pos.items():\n            if t30 > p[\"ets\"]:\n                rt = raw[inst][\"fmap\"].get(t30)\n"
fund_for2 = "        for (li, inst), p in pos.items():\n            if t30 > p[\"ets\"]:\n                if (li, inst, t30) in applied_fund_keys:\n                    continue\n                rt = raw[inst][\"fmap\"].get(t30)\n"
assert src.count(fund_for) == 1
src = src.replace(fund_for, fund_for2)

miss8 = """                elif t30 % H8 == 0:
                    f_ev_miss_8h += 1
                    if record_events:
                        events_set.add((li, inst, t30, "miss_8h"))
"""
miss8b = """                elif t30 % H8 == 0:
                    f_ev_miss_8h += 1
                    if record_events:
                        events_set.add((li, inst, t30, "miss_8h"))
                    if open_phase:
                        already = any(
                            ev.get("t30") == t30 and any(w.get("why") == "known_due_fmap_missing" and w.get("li") == li and w.get("inst") == inst for w in ev.get("why", []))
                            for ev in h1_unverified
                        )
                        if not already:
                            gap = {"li": li, "inst": inst, "why": "known_due_fmap_missing"}
                            h1_unverified.append({"t30": t30, "why": [gap]})
                            h1_events.append({"t30": t30, "kind": "funding_gap_diagnostic", "why": [gap]})
"""
assert src.count(miss8) == 1
src = src.replace(miss8, miss8b)

# Record H1 intent after parent step 5, still held, using D close only. Not used to decide D open.
intent_block = r'''
        if open_phase and h1_mode == "open_h1_on" and (not halted) and pos:
            for (li, inst), p in list(pos.items()):
                if p["side"] != "long":
                    continue
                if not (t30 > p["ets"]):
                    continue
                if (t30 - p["ets"]) < (48 * M30):
                    continue
                j = raw[inst]["d30"][0].get(t30)
                if j is None:
                    continue
                close_d = float(raw[inst]["d30"][1][j][3])
                if close_d <= p["ep"]:
                    h1_intents[(li, inst)] = {"ets": p["ets"], "ep": p["ep"], "not": p["not"], "d_ts": t30, "d_close": close_d}
                    h1_events.append({"t30": t30, "kind": "h1_intent_d", "li": li, "inst": inst, "ets": p["ets"], "ep": p["ep"], "d_close": close_d, "age_d_bars": (t30 - p["ets"]) / float(M30)})
                else:
                    h1_intents.pop((li, inst), None)
'''
step6 = "        # 6. Pending fills\n"
assert src.count(step6) == 1
src = src.replace(step6, intent_block + "\n" + step6)

out_add = '''        "h1_mode": h1_mode,
        "h1_w": 48,
        "h1_result_acceptable": len(h1_unverified) == 0,
        "h1_unverified": h1_unverified,
        "h1_events": h1_events,
        "trade_list": trades,
'''
anchor = '        "trades": len(trades),\n'
assert src.count(anchor) == 1
src = src.replace(anchor, out_add + anchor)

header = '''"""H1 research implementation. Local only. Not a commit, not a push, not live.

Frozen parent: PR #7 head 02716826e82383f71eac4b0b67615e222b491ce6
research/long_struct_01/code/engine/run_q38_audit_01.py run_audit_sim (lines 44-330).

h1_mode:
  baseline     : identical to frozen run_audit_sim (no open phase, no H1)
  open_h1_off  : same open timing (confirmed-due funding, S0 open liq at o, open sl_gap_open), H1 intents off
  open_h1_on   : that open timing plus H1-D-INTENT-E-OPEN, W=48

W is locked at 48. Calling with any other W raises. Do not scan W.
Unverified open path skips the rest of that bar (does not consume E high/low/close,
does not substitute last_c/ep). Result h1_result_acceptable is False.

Funding gaps on open_h1_off / open_h1_on do not skip the bar and do not add a 0 rate.
They still force h1_result_acceptable False:
  event_ts_assumed_fmap_key  : ov_raw_ts omitted, fmap[t30] present. Booking that
                                uses the fmap key as t30 is only a time assumption.
  known_due_fmap_missing     : held position, t30 % H8 == 0, fmap has no rate.
Confirmed ov_raw_ts (key present, rate present) is a separate case.
Baseline funding is unchanged.
"""
'''
# drop the frozen module docstring+helpers remain
# frozen starts with docstring then constants. Keep constants, replace first docstring.
if src.startswith('"""'):
    end = src.index('"""', 3) + 3
    src = header + src[end:]
Path(__file__).resolve().parent.joinpath("h1_open_sim.py").write_text(src)
print("wrote", src.count("def run_h1_open_sim"))
