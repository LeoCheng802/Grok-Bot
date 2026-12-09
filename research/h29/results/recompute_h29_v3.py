"""Usage: python3 recompute_h29_v3.py   (needs H29_v3_results.json, H29_v3_results_p0_trades.csv next to it, and the locked spec in the same or the parent folder; numpy only)
Independent re-computation of the H29 v3 result gates from Gemini's results JSON + P0 trades CSV (no market data needed)."""
import csv, json, math, hashlib, collections, datetime as dt
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
J = json.load(open(HERE / "H29_v3_results.json")); SPEC_NAME = "H29_LeaderShock_LaggardCatchUp_v3_prereg.json"
SPEC = json.load(open(HERE / SPEC_NAME if (HERE / SPEC_NAME).exists() else HERE.parent / SPEC_NAME))
rows = list(csv.DictReader(open(HERE / "H29_v3_results_p0_trades.csv", newline="")))
C = {"1x": 0.0008, "2x": 0.0016}
R = {"checks": [], "gates": {}, "diffs": []}
def chk(name, ok, detail=""):
    R["checks"].append({"name": name, "ok": bool(ok), "detail": detail}); print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))
def near(a, b, tol): return a is not None and b is not None and abs(a - b) <= tol
def ts(s): return dt.datetime.strptime(s, "%Y-%m-%dT%H:%MZ").replace(tzinfo=dt.timezone.utc)
T = {"IS": [], "OOS": []}
for r in rows:
    t = dict(window=r["window"], inst=r["inst_id"], entry=ts(r["entry_utc"]), exit=ts(r["exit_utc"]), side=int(r["side"]), z=float(r["z"]), beta=float(r["beta"]),
             ep=float(r["entry_px"]), xp=float(r["exit_px"]), sl=float(r["sl_init"]), qty=float(r["qty"]), reason=r["reason"], fu=float(r["funding"]), adv=float(r["adv7"]))
    t["pg"] = t["side"] * t["qty"] * (t["xp"] - t["ep"])
    for l, c in C.items(): t["cost" + l] = t["qty"] * (t["ep"] + t["xp"]) * c; t["net" + l] = t["pg"] + t["fu"] - t["cost" + l]
    t["pnet2"] = t["pg"] - t["cost2x"]; t["year"] = r["entry_utc"][:4]
    T[t["window"]].append(t)
def pf(v):
    p = sum(x for x in v if x > 0); n = -sum(x for x in v if x < 0); return p / n if n else None
def sumk(tt, k): return sum(t[k] for t in tt)
S = {}
for w in ("IS", "OOS"):
    tt = T[w]; js = J["trials"]["P0_PRIMARY"][w]
    s = dict(n=len(tt), net1=sumk(tt, "net1x"), net2=sumk(tt, "net2x"), pg=sumk(tt, "pg"), fu=sumk(tt, "fu"), c2=sumk(tt, "cost2x"), c1=sumk(tt, "cost1x"),
             pf2=pf([t["net2x"] for t in tt]), pf1=pf([t["net1x"] for t in tt]), edge=sum(t["pnet2"] for t in tt) / len(tt))
    notl = sum(t["qty"] * (t["ep"] + t["xp"]) for t in tt)
    s["be2_pg"] = 1e4 * (s["pg"] - s["c2"]) / notl; s["be2_net"] = 1e4 * s["net2"] / notl
    hs = [t for t in tt if t["reason"] == "S"]; s["hs_n"] = len(hs); s["pen"] = sum(0.25 * t["qty"] * abs(t["ep"] - t["sl"]) for t in hs)
    per = collections.defaultdict(float)
    for t in tt: per[t["inst"] + "-USDT-SWAP"] += t["net2x"]
    srt = sorted(per.items(), key=lambda x: (-x[1], x[0])); s["top1"] = srt[0]; s["coins"] = len(per)
    yrs = collections.defaultdict(list)
    for t in tt: yrs[t["year"]].append(t)
    s["years"] = {y: dict(n=len(v), pnet2=sum(t["pnet2"] for t in v), net2=sum(t["net2x"] for t in v), pg=sum(t["pg"] for t in v), fu=sum(t["fu"] for t in v)) for y, v in sorted(yrs.items())}
    # equity statistics from the JSON daily MTM series
    eq = np.asarray(js["diagnostics"]["R1_daily_1d_close_mtm_equity_series"]["equity_2x"], dtype=float)
    full = np.concatenate(([10000.0], eq)); r_ = np.diff(full) / 10000.0
    s["sharpe2"] = float(np.mean(r_) / np.std(r_, ddof=1) * math.sqrt(365.0)); s["mdd2"] = float(np.max(np.maximum.accumulate(full) - full)); s["eq_end_minus_E0"] = float(eq[-1] - 10000.0)
    eq1 = np.concatenate(([10000.0], np.asarray(js["diagnostics"]["R1_daily_1d_close_mtm_equity_series"]["equity_1x"], dtype=float))); r1 = np.diff(eq1) / 10000.0
    s["sharpe1"] = float(np.mean(r1) / np.std(r1, ddof=1) * math.sqrt(365.0)); s["mdd1"] = float(np.max(np.maximum.accumulate(eq1) - eq1))
    lo = [t for t in tt if t["adv"] < 20e6]; hi = [t for t in tt if t["adv"] >= 20e6]
    s["split"] = {}
    for nm, g in (("adv7_10M_to_20M", lo), ("adv7_ge_20M", hi)):
        yy = collections.defaultdict(list)
        for t in g: yy[t["year"]].append(t)
        s["split"][nm] = dict(n=len(g), net2=sumk(g, "net2x"), pnet2=sumk(g, "pnet2"), pg=sumk(g, "pg"), fu=sumk(g, "fu"), years={y: dict(n=len(v), net2=sumk(v, "net2x")) for y, v in sorted(yy.items())})
    s["side"] = {nm: dict(n=len([t for t in tt if t["side"] == sd]), net2=sum(t["net2x"] for t in tt if t["side"] == sd)) for nm, sd in (("LONG", 1), ("SHORT", -1))}
    S[w] = s
    # ---------------- compare with JSON
    chk(f"{w}: trades {s['n']} == JSON {js['trades']}", s["n"] == js["trades"])
    for nm, mine, key, tol in (("net_2x", s["net2"], "net_2x_usdt", 0.5), ("net_1x", s["net1"], "net_1x_usdt", 0.5), ("price_gross", s["pg"], "price_gross_pnl_usdt", 0.5), ("funding", s["fu"], "funding_pnl_usdt", 0.5),
                                ("cost_2x", s["c2"], "cost_2x_usdt", 0.5), ("price net/trade", s["edge"], "price_net_2x_per_trade_usdt", 0.01), ("PF 2x", s["pf2"], "pf_2x", 0.001), ("PF 1x", s["pf1"], "pf_1x", 0.001),
                                ("Sharpe 2x (from JSON equity)", s["sharpe2"], "annualized_daily_sharpe_2x", 0.002), ("Sharpe 1x (from JSON equity)", s["sharpe1"], "annualized_daily_sharpe_1x", 0.002),
                                ("MDD 2x (from JSON equity)", s["mdd2"], "mdd_1d_close_mtm_2x_usdt", 0.05), ("MDD 1x (from JSON equity)", s["mdd1"], "mdd_1d_close_mtm_1x_usdt", 0.05),
                                ("hard-SL +0.25R penalty", s["pen"], "sl_plus_0_25R_penalty_usdt", 0.5)):
        ok = near(mine, js[key], tol); chk(f"{w}: {nm} mine {mine:.4f} vs JSON {js[key]}", ok)
        if not ok: R["diffs"].append(f"{w} {nm}: mine {mine} vs JSON {js[key]}")
    chk(f"{w}: price-only break-even bp/side mine {s['be2_pg']:.4f} vs JSON {js['break_even_extra_slippage_bp_per_side']['price_only_2x_bp']}", near(s["be2_pg"], js["break_even_extra_slippage_bp_per_side"]["price_only_2x_bp"], 0.01))
    chk(f"{w}: hard_sl count {s['hs_n']} == {js['hard_sl_penalty_count']}", s["hs_n"] == js["hard_sl_penalty_count"])
    chk(f"{w}: break-even bp/side net 2x mine {s['be2_net']:.4f} vs JSON {js['break_even_extra_slippage_bp_per_side']['net_incl_funding_2x_bp']}", near(s["be2_net"], js["break_even_extra_slippage_bp_per_side"]["net_incl_funding_2x_bp"], 0.01))
    chk(f"{w}: top1 coin {s['top1'][0]} {s['top1'][1]:.2f} vs JSON {js['coin_concentration']['top1_coin']} {js['coin_concentration']['top1_net_2x_usdt']}", s["top1"][0] == js["coin_concentration"]["top1_coin"] and near(s["top1"][1], js["coin_concentration"]["top1_net_2x_usdt"], 0.5) and s["coins"] == js["coin_concentration"]["coins_traded"])
    chk(f"{w}: equity_2x last - E0 == net_2x (no force-close seam) {s['eq_end_minus_E0']:.2f}", near(s["eq_end_minus_E0"], js["net_2x_usdt"], 0.5))
    for y, b in s["years"].items():
        jb = js["by_entry_calendar_year"][y]
        chk(f"{w} {y}: n {b['n']}, net_2x {b['net2']:.2f}, price net {b['pnet2']:.2f} vs JSON {jb['trades']}/{jb['net_2x_usdt']}/{jb['price_net_2x_usdt']}", b["n"] == jb["trades"] and near(b["net2"], jb["net_2x_usdt"], 0.5) and near(b["pnet2"], jb["price_net_2x_usdt"], 0.5))
    jsplit = J["adv7_split_disclosure_non_gating"][w]
    for nm, g in s["split"].items():
        jg = jsplit[nm]
        chk(f"{w} {nm}: n {g['n']} net {g['net2']:.2f} vs JSON {jg['trades']}/{jg['net_2x_usdt']}; per year " + str({y: (v['n'], round(v['net2'], 1)) for y, v in g['years'].items()}),
            g["n"] == jg["trades"] and near(g["net2"], jg["net_2x_usdt"], 0.5) and all(v["n"] == jg["by_entry_calendar_year"][y]["trades"] and near(v["net2"], jg["by_entry_calendar_year"][y]["net_2x_usdt"], 0.5) for y, v in g["years"].items()))
    for nm, b in s["side"].items():
        jb = js["by_side_price_net_2x"][nm]; chk(f"{w} {nm}: n {b['n']} net {b['net2']:.2f} vs JSON {jb['trades']}/{jb['net_2x_usdt']}", b["n"] == jb["trades"] and near(b["net2"], jb["net_2x_usdt"], 0.5))
# ---------------- rule conformance of the CSV
for w in ("IS", "OOS"):
    tt = T[w]; bad = collections.Counter()
    by_ev = collections.defaultdict(list)
    for t in tt:
        by_ev[t["entry"]].append(t)
        if t["adv"] < 10e6: bad["adv<10M"] += 1
        if t["z"] < 1.0: bad["z<1"] += 1
        if t["beta"] < 0.5: bad["beta<0.5"] += 1
        if t["reason"] == "T" and (t["exit"] - t["entry"]) != dt.timedelta(hours=12): bad["time exit != 12h"] += 1
        if t["reason"] == "S" and not (dt.timedelta(0) < t["exit"] - t["entry"] <= dt.timedelta(hours=12)): bad["stop exit outside hold"] += 1
        if t["qty"] * t["ep"] > 5000 * 1.0000001 + 0.01: bad["notional>5000"] += 1
        if t["qty"] * abs(t["ep"] - t["sl"]) > 100.01: bad["risk>100"] += 1
        if (t["sl"] - t["ep"]) * t["side"] >= 0: bad["stop on wrong side"] += 1
    if any(len(v) > 5 for v in by_ev.values()): bad[">5 per event"] += 1
    if any(len({x["side"] for x in v}) > 1 for v in by_ev.values()): bad["mixed directions in one event"] += 1
    # planned-hold occupancy: same coin may not re-enter within 3 bars
    last = {}
    for t in sorted(tt, key=lambda x: x["entry"]):
        if t["inst"] in last and (t["entry"] - last[t["inst"]]) < dt.timedelta(hours=12): bad["same coin inside planned hold"] += 1
        last[t["inst"]] = t["entry"]
    chk(f"{w}: CSV obeys locked rules (ADV>=10M, z>=1, beta>=0.5, 12h exit, notional<=5000, risk<=100, <=5/event, one direction/event, no overlap): violations={dict(bad)}", not bad)
    S[w]["events_csv"] = len(by_ev); S[w]["trades_per_event_max"] = max(len(v) for v in by_ev.values())
chk(f"CSV events OOS {S['OOS']['events_csv']} == JSON per-event control events_per_trial {J['random_mc100']['OOS']['per_event']['events_per_trial']}", S["OOS"]["events_csv"] == J["random_mc100"]["OOS"]["per_event"]["events_per_trial"])
chk(f"CSV events IS {S['IS']['events_csv']} == JSON per-event control events_per_trial {J['random_mc100']['IS']['per_event']['events_per_trial']}", S["IS"]["events_csv"] == J["random_mc100"]["IS"]["per_event"]["events_per_trial"])
# ---------------- gates
IS, OOS = S["IS"], S["OOS"]; gi = J["gate_inputs"]; JS = J["trials"]
G = {}
G["G0"] = IS["net2"] > 0 and (IS["pg"] + IS["fu"]) > 0 and IS["n"] >= 100
G["G1"] = OOS["net2"] > 0 and (OOS["pg"] + OOS["fu"]) > 0
G["G2"] = OOS["n"] >= 100
G["G3"] = OOS["pf2"] >= 1.25 and OOS["sharpe2"] >= 0.80
G["G4"] = OOS["mdd2"] <= 2000.0
p_tr = J["random_mc100"]["OOS"]["p99_net_2x_usdt"]; p_ev = J["random_mc100"]["OOS"]["per_event"]["p99_net_2x_usdt"]
G["G5"] = bool(J["random_mc100"]["OOS"]["all_valid"] and OOS["net2"] > p_tr and J["random_mc100"]["OOS"]["per_event"]["all_valid"] and OOS["net2"] > p_ev)
nb = {}
for k in ("N1_SHOCK_1_5_SIGMA", "N2_SHOCK_2_5_SIGMA", "N3_HOLD_24H", "N4_TOP_K_10"):
    o = JS[k]["OOS"]; nb[k] = (o["net_2x_usdt"] > 0 and o["pf_2x"] is not None and o["pf_2x"] >= 1.15)
G["G6"] = sum(nb.values()) >= 3
g7 = J["g7_h14_orthogonality"]; G["G7"] = g7["status"] == "COMPUTED" and g7["corr"] <= 0.35
top1, ex1 = OOS["top1"][1], OOS["net2"] - OOS["top1"][1]
G["G8"] = OOS["net2"] > 0 and ex1 > 0 and top1 / OOS["net2"] <= 0.5
G["G9"] = OOS["net2"] - OOS["pen"] > 0
G["G10"] = IS["pg"] > 0 and OOS["pg"] > 0
ev = {w: J["trials"]["P0_PRIMARY"][w] for w in ("IS", "OOS")}
g11a = {w: ev[w]["evaluable_events"] / (ev[w]["scheduled_events"] - ev[w]["liquidity_skipped_events"]) for w in ev}
G["G11"] = g11a["IS"] >= 0.9 and g11a["OOS"] >= 0.9 and IS["years"]["2023"]["n"] >= 60 and IS["years"]["2024"]["n"] >= 60
G["G12"] = IS["edge"] >= 3.0 and OOS["edge"] >= 3.0
b = J["gate_inputs"]["beta_residual_oos"]
resid_chk = near(b["net_2x_usdt"] - b["beta_component_usdt"], b["residual_net_2x_minus_beta_component_usdt"], 0.001)
G["G13"] = b["status"] == "COMPUTED" and not (b["residual_net_2x_minus_beta_component_usdt"] <= 0) and not (OOS["net2"] > 0 and b["beta_component_usdt"] > 0.5 * OOS["net2"])
pos = [y for w in ("IS", "OOS") for y, v in S[w]["years"].items() if v["n"] >= 30 and v["pnet2"] > 0]
G["G14"] = len(pos) >= 3 and any(y in pos for y in ("2023", "2024")) and any(y in pos for y in ("2025", "2026"))
pa = J["placebos"]["OOS"]["A_random_followers"]; pA = pa["mean_price_net_2x_per_trade_usdt"] if "mean_price_net_2x_per_trade_usdt" in pa else pa["mean_price_net_2x_per_trade_usdt"]
G["G15"] = OOS["edge"] > 0 and pA is not None and pA < 0.5 * OOS["edge"]
names = list(J["gates"].keys())
print("\n--- gates (mine vs Gemini/JSON)")
for i, k in enumerate(names):
    gm = G[f"G{i}"]; gj = J["gates"][k]
    chk(f"G{i} {k}: mine={gm} JSON={gj}", gm == gj); R["gates"][k] = {"mine": gm, "json": gj}
    if gm != gj: R["diffs"].append(f"{k}: mine {gm} vs JSON {gj}")
mine_cnt = sum(G.values()); chk(f"gate count mine {mine_cnt} == JSON {J['gates_passed_count']} (verdict {J['verdict']})", mine_cnt == J["gates_passed_count"] and J["verdict"] == "ELIMINATED" and mine_cnt < 16)
chk("G13 internal arithmetic: residual = net - beta component", resid_chk, str(b))
chk(f"G5 inputs: JSON net {gi.get('oos_random_p99_net_2x_usdt')} / {gi['oos_random_per_event_p99_net_2x_usdt']} match random_mc100", gi["oos_random_p99_net_2x_usdt"] == p_tr and gi["oos_random_per_event_p99_net_2x_usdt"] == p_ev)
chk(f"G15 JSON gate_inputs: P0 {gi['placebo_a_gate_G15']['p0_oos_price_net_2x_per_trade_usdt']} placebo A {gi['placebo_a_gate_G15']['placebo_a_oos_mean_price_net_2x_per_trade_usdt']}; mine P0 {OOS['edge']:.4f} A {pA}", near(OOS["edge"], gi["placebo_a_gate_G15"]["p0_oos_price_net_2x_per_trade_usdt"], 0.01) and near(pA, gi["placebo_a_gate_G15"]["placebo_a_oos_mean_price_net_2x_per_trade_usdt"], 0.01))
chk("G7 corr 0.092786 <= 0.35, 694 common days", g7["corr"] <= 0.35 and g7["common_days"] == 694, str(g7["corr"]))
chk("G6: neighbours 0/4 pass; " + ", ".join(f"{k.split('_')[0]} OOS {JS[k]['OOS']['net_2x_usdt']}/PF {JS[k]['OOS']['pf_2x']}" for k in nb), sum(nb.values()) == 0 and gi["neighbors_passed"] == 0)
# ---------------- approximate G5 sanity MC (sign flip of realised outcomes; stops would differ in a true re-simulation)
def mc(window, event_level, seed, n=100):
    tt = T[window]; evs = sorted({t["entry"] for t in tt}); idx = {e: i for i, e in enumerate(evs)}
    out = []
    for j in range(n):
        rng = np.random.default_rng([seed, j, 0 if window == "IS" else 1]); tot = 0.0
        flips = {}
        for t in tt:
            if event_level:
                if t["entry"] not in flips: flips[t["entry"]] = 1 if rng.random() < 0.5 else -1
                f = flips[t["entry"]]
            else: f = 1 if rng.random() < 0.5 else -1
            tot += f * t["side"] * (t["pg"] + t["fu"]) - t["cost2x"]
        out.append(tot)
    return float(np.percentile(out, 99)), float(np.median(out)), float(np.max(out))
ap_tr = mc("OOS", False, 20261210); ap_ev = mc("OOS", True, 20261212)
print(f"approx per-trade p99 {ap_tr[0]:.1f} (JSON {p_tr}) ; approx per-event p99 {ap_ev[0]:.1f} (JSON {p_ev})")
chk("approximate sign-flip control reproduces the ordering: per-trade p99 < P0 net < per-event p99 (P0 net %.1f)" % OOS["net2"], ap_tr[0] < OOS["net2"] < ap_ev[0], f"approx per-trade p99 {ap_tr[0]:.1f}, per-event p99 {ap_ev[0]:.1f}")
chk("approximate controls are NOT a re-simulation (stop-outs on flipped trades are not re-run); both approximate p99s sit on the same side of P0 net as the JSON p99s", (ap_tr[0] < OOS["net2"]) == (p_tr < OOS["net2"]) and (ap_ev[0] < OOS["net2"]) == (p_ev < OOS["net2"]), f"approx per-trade/per-event p99 {ap_tr[0]:.0f}/{ap_ev[0]:.0f}; JSON {p_tr}/{p_ev}; approx medians {ap_tr[1]:.0f}/{ap_ev[1]:.0f} vs JSON {J['random_mc100']['OOS']['median_net_2x_usdt']}/{J['random_mc100']['OOS']['per_event']['median_net_2x_usdt']}")
# ---------------- spec/format/ledger/hash checks
H = lambda b: hashlib.sha256(b).hexdigest()
csvb = open(HERE / "H29_v3_results_p0_trades.csv", "rb").read(); jb = open(HERE / "H29_v3_results.json", "rb").read()
hh = J["hashes"]
chk("locked spec file sha256 == 2f33decf…44c8cb", H(open(HERE / SPEC_NAME if (HERE / SPEC_NAME).exists() else HERE.parent / SPEC_NAME, "rb").read()) == "2f33decf921be47f20c4cfcec725d63c690f0c5d1f0acc289201008ca244c8cb")
chk("JSON hashes: spec/runner == locked", hh["spec_sha256"] == "2f33decf921be47f20c4cfcec725d63c690f0c5d1f0acc289201008ca244c8cb" and hh["runner_script_sha256"] == "0727f5c527a09f3c75b412775886f74ee31168e056df198914e86b5a66c3ef86")
chk("JSON hashes: CSV sha/bytes/rows == reassembled CSV", hh["p0_trades_csv_sha256"] == H(csvb) and hh["p0_trades_csv_bytes"] == len(csvb) and hh["p0_trades_csv_rows"] == len(rows) == 1912 and hh["p0_trades_csv_concatenated_parts_sha256"] == H(csvb))
chk("JSON hashes: input hashes == frozen constants", hh["npz_manifest_sha256"].startswith("cf0ee7b5") and hh["vol4h_db_sha256"].startswith("ec004505") and hh["funding_db_sha256"].startswith("79477ef5") and hh["h14_csv_sha256"].startswith("36da5984") and hh["okx_specs_snapshot_sha256"].startswith("fa656550"))
lines = csvb.decode().split("\n")[:-1]; parts = hh["p0_trades_csv_plain_text_parts"]; off = 0; okp = True
for p in parts:
    chunk = "".join(l + "\n" for l in lines[off:off + p["lines"]]).encode(); off += p["lines"]; okp &= H(chunk) == p["sha256"] and len(chunk) == p["bytes"] and len(chunk) <= 55000
chk(f"CSV parts in JSON ({len(parts)}) match the byte ranges, each <= 55,000 bytes; 14 columns, one trailing LF", okp and off == len(lines) and len(rows[0]) == 14 and csvb.endswith(b"\n") and not csvb.endswith(b"\n\n") and b"\r" not in csvb)
chk("JSON ends with one LF, no CR; 252,836 bytes", jb.endswith(b"\n") and not jb.endswith(b"\n\n") and b"\r" not in jb and len(jb) == 252836)
chk("trial ledger 114 (107 + 5 + 2)", J["series_trial_ledger"]["cumulative_trials_approx"] == 114 and J["series_trial_ledger"]["h29_extra_versions_v2_and_v3"] == 2 and J["series_trial_ledger"]["prior_trials_approx_through_h28"] == 107)
chk("16 gates, spec gate keys == JSON gate keys", list(SPEC["frozen_pass_fail_gates_all_16_required_at_2x"].keys()) == names and len(names) == 16)
need = ["adv7_split_disclosure_non_gating", "follower_vol4h_missing_disclosure", "g11b_liquidity_skip_disclosure_non_gating", "conclusion_scope", "interpretation_rules_non_gating", "beta_is_diagnostic_non_gating", "funding_audit", "placebos", "random_mc100", "leader_basket", "series_trial_ledger", "special_flags", "gate_inputs", "trials", "g7_h14_orthogonality", "hashes", "survivorship_and_g7_notice", "chassis_reference", "interpretation_notes"]
chk("mandatory outputs present in JSON: " + ", ".join(n for n in need if n not in J) if any(n not in J for n in need) else f"mandatory top-level outputs present ({len(need)})", all(n in J for n in need))
chk("per-trial outputs present for P0 + N1-N4 x IS/OOS; break_even_extra_slippage_bp_per_side and cap_hit_by_exit_reason inside every window", all(k in JS and w in JS[k] for k in ("P0_PRIMARY", "N1_SHOCK_1_5_SIGMA", "N2_SHOCK_2_5_SIGMA", "N3_HOLD_24H", "N4_TOP_K_10") for w in ("IS", "OOS")) and all("break_even_extra_slippage_bp_per_side" in JS["P0_PRIMARY"][w] and "cap_hit_by_exit_reason" in JS["P0_PRIMARY"][w] for w in ("IS", "OOS")))
chk("random control (per-trade seed 20261210, per-event 20261212) and placebo A seed 20261211 as pre-registered, 100 trials / 20 draws", J["random_mc100"]["OOS"]["seed"] == 20261210 and J["random_mc100"]["OOS"]["per_event"]["seed"] == 20261212 and J["random_mc100"]["OOS"]["trials_requested"] == 100 and J["random_mc100"]["OOS"]["per_event"]["trials_requested"] == 100 and pa["seed"] == 20261211 and pa["draws"] == 20 and pa["hard_gate"] == "G15" and pa["non_gating"] is False)
chk("placebo labels: A hard gate G15, B non-gating; key is 'placebos' (v2 label bug fixed)", "placebos_non_gating" not in J and J["placebos"]["OOS"]["B_most_reacted_followers"]["non_gating"] is True)
chk("vol4h disclosure: RVN-USDT-SWAP; per-year IS 87+125=212, OOS 113+129=242 == scheduled shocks", J["follower_vol4h_missing_disclosure"]["instruments_without_vol4h_rows"] == ["RVN-USDT-SWAP"] and J["follower_vol4h_missing_disclosure"]["p0_follower_exclusions_by_entry_year"] == {"IS": {"2023": 87, "2024": 125}, "OOS": {"2025": 113, "2026": 129}})
chk("ADV split flagged non-gating, changes_verdict false", all(J["adv7_split_disclosure_non_gating"][w]["non_gating"] is True and J["adv7_split_disclosure_non_gating"][w]["changes_verdict"] is False for w in ("IS", "OOS")))
chk("G11a/total evaluable: IS 208/212 (98.11%), OOS 242/242; IS liquidity skips 4 all in 2023Q2", ev["IS"]["evaluable_events"] == 208 and ev["IS"]["scheduled_events"] == 212 and ev["IS"]["liquidity_skipped_events"] == 4 and ev["IS"]["by_entry_quarter_event_counts"]["2023Q2"]["liquidity_skipped"] == 4 and ev["OOS"]["evaluable_events"] == 242)
chk("conclusion scope keeps 'not BTC'; no machine paths / live_approved in JSON", "BTC" in J["conclusion_scope"] and b"/work" + b"space" not in jb and b"/ho" + b"me/" not in jb and b"live_approved" not in jb)
fails = [c for c in R["checks"] if not c["ok"]]
print(f"\n{len(R['checks'])} checks, {len(fails)} failures")
R["summary"] = {w: {k: (v if not isinstance(v, dict) else v) for k, v in S[w].items()} for w in S}
R["approx_mc"] = {"per_trade_p99": ap_tr, "per_event_p99": ap_ev}

