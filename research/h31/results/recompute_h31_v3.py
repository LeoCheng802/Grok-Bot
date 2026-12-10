"""Usage: python3 recompute_h31_v3.py   (needs H31_v3_results.json and H31_v3_results_p0_orders.csv next to it; numpy only; no market data)
Independent re-computation of the H31 v3 gates from Gemini's results JSON + the P0 order CSV.
Trade-level numbers (price gross, costs, net, PF, Sharpe, MDD, concentration, years, stop penalty) come from the CSV; the G5 p99 values, G6 neighbours,
G7 correlation, G13 beta decomposition and G15 placebo draws are taken from the JSON (they need data or random draws not in the CSV) and only the gate LOGIC is re-applied."""
import csv, json, math, collections
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
J = json.load(open(HERE / "H31_v3_results.json"))
rows = list(csv.DictReader(open(HERE / "H31_v3_results_p0_orders.csv", newline="")))
MK = {"1x": 0.0002, "2x": 0.0004}; TK = {"1x": 0.0008, "2x": 0.0016}; E0 = 10000.0; R_UNIT = 100.0
R = {"checks": []}
def chk(name, ok, detail=""):
    R["checks"].append({"name": name, "ok": bool(ok), "detail": detail}); print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))
def near(a, b, tol): return a is not None and b is not None and abs(a - b) <= tol
O = {"IS": [], "OOS": []}
for r in rows: O[r["window"]].append(r)
T = {"IS": [], "OOS": []}; days = {"IS": collections.OrderedDict(), "OOS": collections.OrderedDict()}
for w in O:
    for r in O[w]: days[w].setdefault(r["event_utc"], 0.0)
    for r in O[w]:
        if r["filled"] != "1": continue
        side = 1 if r["side"] == "LONG" else -1; ep = float(r["entry_px"]); xp = float(r["exit_px"]); q = float(r["qty"]); fu = float(r["funding"])
        t = dict(inst=r["inst_id"], ev=r["event_utc"], year=r["event_utc"][:4], side=side, reason=r["reason"], qty=q, ep=ep, xp=xp, fu=fu)
        t["pg"] = side * q * (xp - ep)
        for l in ("1x", "2x"):
            t["cost" + l] = q * ep * MK[l] + q * xp * (MK[l] if r["reason"] == "tp" else TK[l]); t["net" + l] = t["pg"] + fu - t["cost" + l]
        t["pnet2"] = t["pg"] - t["cost2x"]; T[w].append(t); days[w][r["event_utc"]] += t["net2x"]
def pf(v):
    p = sum(x for x in v if x > 0); n = -sum(x for x in v if x < 0); return p / n if n else None
def eqstats(d):
    full = np.concatenate(([E0], E0 + np.cumsum(np.asarray(list(d.values()))))); r = np.diff(full) / E0
    return float(np.mean(r) / np.std(r, ddof=1) * math.sqrt(365.0)), float(np.max(np.maximum.accumulate(full) - full))
S = {}
for w in ("IS", "OOS"):
    tt = T[w]; js = J["trials"]["P0_PRIMARY"][w]; n = len(tt); nord = len(O[w])
    s = dict(orders=nord, n=n, pg=sum(t["pg"] for t in tt), fu=sum(t["fu"] for t in tt), c1=sum(t["cost1x"] for t in tt), c2=sum(t["cost2x"] for t in tt),
             net1=sum(t["net1x"] for t in tt), net2=sum(t["net2x"] for t in tt), pf2=pf([t["net2x"] for t in tt]), pf1=pf([t["net1x"] for t in tt]))
    s["sharpe2"], s["mdd2"] = eqstats(days[w]);
    s["stops"] = sum(1 for t in tt if t["reason"].startswith("sl")); s["pen"] = 0.25 * R_UNIT * s["stops"]
    s["price_edge_fill"] = (s["pg"] - s["c2"]) / n; s["price_edge_order"] = (s["pg"] - s["c2"]) / nord
    notl = sum(t["qty"] * (t["ep"] + t["xp"]) for t in tt); s["be2_price_bp"] = 1e4 * (s["pg"] - s["c2"]) / notl; s["be2_net_bp"] = 1e4 * s["net2"] / notl
    per = collections.defaultdict(float)
    for t in tt: per[t["inst"]] += t["net2x"]
    srt = sorted(per.items(), key=lambda x: (-x[1], x[0])); s["top1"] = srt[0]; s["coins"] = len(per)
    yrs = collections.defaultdict(list)
    for t in tt: yrs[t["year"]].append(t)
    s["years"] = {y: dict(n=len(v), pnet2=sum(t["pnet2"] for t in v), net2=sum(t["net2x"] for t in v)) for y, v in sorted(yrs.items())}
    s["reasons"] = dict(collections.Counter(t["reason"] for t in tt)); s["long"] = sum(1 for t in tt if t["side"] > 0)
    s["by_side"] = {nm: dict(n=sum(1 for t in tt if t["side"] == sd), net2=sum(t["net2x"] for t in tt if t["side"] == sd)) for nm, sd in (("LONG", 1), ("SHORT", -1))}
    s["scheduled"] = js["scheduled_events"]; s["event_days_in_csv"] = len(days[w])
    S[w] = s
    chk(f"{w}_fills_equal_json", n == js["filled_trades"] and nord == js["orders_placed"], f"{n}/{nord}")
    chk(f"{w}_price_gross_funding_match_json", near(s["pg"], js["price_gross_pnl_usdt"], 0.05) and near(s["fu"], js["funding_pnl_usdt"], 0.05), f"{s['pg']:.4f} {s['fu']:.4f}")
    chk(f"{w}_cost_net_match_json", near(s["c1"], js["cost_1x_usdt"], 0.05) and near(s["c2"], js["cost_2x_usdt"], 0.05) and near(s["net1"], js["net_1x_usdt"], 0.05) and near(s["net2"], js["net_2x_usdt"], 0.05), f"net2 {s['net2']:.4f}")
    chk(f"{w}_pf_sharpe_mdd_match_json", near(s["pf2"], js["pf_2x"], 5e-4) and near(s["sharpe2"], js["annualized_daily_sharpe_2x"], 5e-3) and near(s["mdd2"], js["mdd_daily_2x_usdt"], 0.05), f"pf {s['pf2']:.4f} sh {s['sharpe2']:.4f} mdd {s['mdd2']:.2f}")
    chk(f"{w}_reasons_match_json", s["reasons"] == js["exit_reason_counts"], str(s["reasons"]))
    chk(f"{w}_executed_event_rate_100pct", s["event_days_in_csv"] == s["scheduled"] and js["executed_events"] == js["scheduled_events"], f"{s['event_days_in_csv']}/{s['scheduled']}")
    chk(f"{w}_stop_penalty_match_json", near(s["pen"], js["stop_plus_0_25R_penalty_usdt"], 0.01) and near(s["net2"] - s["pen"], js["net_2x_after_stop_plus_0_25R_usdt"], 0.05), f"{s['pen']:.2f}")
    chk(f"{w}_breakeven_bp_match_json", near(s["be2_price_bp"], js["break_even_extra_slippage_bp_per_side"]["price_only_2x_bp"], 5e-3) and near(s["be2_net_bp"], js["break_even_extra_slippage_bp_per_side"]["net_incl_funding_2x_bp"], 5e-3), f"{s['be2_price_bp']:.4f}")
    chk(f"{w}_per_fill_per_order_match_json", near(s["price_edge_fill"], js["price_net_2x_per_fill_usdt"], 5e-4) and near(s["price_edge_order"], js["price_net_2x_per_order_incl_unfilled_usdt"], 5e-4), f"{s['price_edge_fill']:.4f} {s['price_edge_order']:.4f}")
I, Oo = S["IS"], S["OOS"]; gi = J["gate_inputs"]; G = {}
G["G0_IS_NET_TOTAL_GROSS_AND_FILLS"] = I["net2"] > 0 and I["pg"] + I["fu"] > 0 and I["n"] >= 100
G["G1_OOS_NET_AND_TOTAL_GROSS_POSITIVE"] = Oo["net2"] > 0 and Oo["pg"] + Oo["fu"] > 0
G["G2_OOS_FILLED_TRADE_COUNT"] = Oo["n"] >= 100
G["G3_OOS_PF_AND_SHARPE"] = Oo["pf2"] >= 1.25 and Oo["sharpe2"] >= 0.80
G["G4_OOS_DAILY_MDD"] = Oo["mdd2"] <= 2000
p99a, p99b = gi["oos_random_per_trade_p99_net_2x_usdt"], gi["oos_random_per_event_p99_net_2x_usdt"]
G["G5_BEAT_RANDOM_DIRECTION_MC100_P99_PER_TRADE_AND_PER_EVENT"] = bool(J["random_mc100"]["OOS"]["per_trade"]["all_valid"] and J["random_mc100"]["OOS"]["per_event"]["all_valid"] and Oo["net2"] > p99a and Oo["net2"] > p99b)
nb = gi["neighbor_detail"]; npass = {k: (v["oos_net_2x_usdt"] > 0 and v["oos_pf_2x"] >= 1.15) for k, v in nb.items()}
G["G6_NEIGHBOR_ROBUSTNESS_TP_NEIGHBORS_REQUIRED"] = npass["N1_TP_1_0PCT"] and npass["N2_TP_2_0PCT"] and sum(npass[k] for k in ("N3_BAND_0_35ATR", "N4_BAND_0_75ATR", "N5_SL_1_5PCT", "N6_SL_3_0PCT")) >= 3
g7 = J["g7_h14_orthogonality"]; G["G7_H14_ORTHOGONALITY"] = g7["status"] == "COMPUTED" and g7["corr"] <= 0.35
G["G8_SINGLE_COIN_CONCENTRATION"] = Oo["net2"] > 0 and (Oo["net2"] - Oo["top1"][1]) > 0 and Oo["top1"][1] / Oo["net2"] <= 0.5
G["G9_OOS_STOP_PLUS_0_25R_STRESS"] = Oo["net2"] - Oo["pen"] > 0
G["G10_IS_AND_OOS_PRICE_GROSS_POSITIVE"] = I["pg"] > 0 and Oo["pg"] > 0
G["G11_EXECUTED_EVENT_RATE_AND_MIN_IS_YEAR_FILLS"] = I["event_days_in_csv"] / I["scheduled"] >= 0.9 and Oo["event_days_in_csv"] / Oo["scheduled"] >= 0.9 and I["years"].get("2023", {}).get("n", 0) >= 60 and I["years"].get("2024", {}).get("n", 0) >= 60
G["G12_PRICE_EDGE_AFTER_2X_COST_PER_FILL_AND_PER_ORDER"] = all(S[w]["price_edge_fill"] >= 3 and S[w]["price_edge_order"] >= 1 for w in ("IS", "OOS"))
b = gi["beta_residual_oos"]
G["G13_OOS_BETA_RESIDUAL_VS_MATURE_POOL"] = b["status"] == "COMPUTED" and b["residual_net_2x_minus_beta_component_usdt"] > 0 and not (b["net_2x_usdt"] > 0 and b["beta_component_usdt"] > 0.5 * b["net_2x_usdt"])
ok_years = {y: (v["n"] >= 30 and v["pnet2"] > 0) for w in ("IS", "OOS") for y, v in S[w]["years"].items()}
G["G14_CALENDAR_YEAR_PRICE_SIGN_CONSISTENCY"] = sum(ok_years.values()) >= 3 and any(ok_years.get(y) for y in ("2023", "2024")) and any(ok_years.get(y) for y in ("2025", "2026"))
pl = J["placebos"]["OOS"]; p0o = Oo["price_edge_order"]
G["G15_PLACEBO_A_RANDOM_BAND_DEPTH_STRICT"] = bool(pl["valid"] and p0o > 0 and pl["mean_price_net_2x_per_order_usdt"] < 0.5 * p0o and pl["best_draw_price_net_2x_per_order_usdt"] <= p0o)
for k, v in G.items(): chk("gate_" + k, v == J["gates"][k], f"recomputed={v} json={J['gates'][k]}")
passed = sum(G.values()); chk("gates_passed_count", passed == J["gates_passed_count"] == 3, str(passed))
chk("verdict_ELIMINATED", (passed < 16) and J["verdict"] == "ELIMINATED")
chk("g5_p99_values_in_mc100", near(p99a, J["random_mc100"]["OOS"]["per_trade"]["p99_net_2x_usdt"], 1e-3) and near(p99b, J["random_mc100"]["OOS"]["per_event"]["p99_net_2x_usdt"], 1e-3))
chk("data_valid_funding_missing_le_1pct", all(J["trials"]["P0_PRIMARY"][w]["missing_funding_ratio"] <= 0.01 for w in ("IS", "OOS")), str(J["data_invalid_missing_funding"]))

# --- disclosure items (Gemini 1/4 section 4; lock notice 7571165488 section 4) ---
dis = {}
for w in ("IS", "OOS"):
    inv = [r for r in O[w] if float(r["buy_limit"]) <= 0]
    big = []
    for r in O[w]:
        if r["filled"] != "1": continue
        mid = (float(r["buy_limit"]) + float(r["sell_limit"])) / 2.0; pct = 100.0 * float(r["band_d"]) / mid
        if pct > 30.0: big.append((r["event_utc"], r["inst_id"], r["side"], round(pct, 2), r["reason"]))
    allgt30 = sum(1 for r in O[w] if float(r["buy_limit"]) > 0 and 100.0 * float(r["band_d"]) / ((float(r["buy_limit"]) + float(r["sell_limit"])) / 2.0) > 30.0) + len(inv)
    dis[w] = {"invalid_band_rows_buy_limit_le_0": len(inv), "invalid_by_coin": dict(collections.Counter(r["inst_id"] for r in inv)), "filled_with_band_gt_30pct": big}
    js = J["trials"]["P0_PRIMARY"][w]["diagnostics"]
    chk(f"disclosure5_{w}_invalid_band_count_matches_json", len(inv) == js["invalid_band_orders"], str(dis[w]["invalid_by_coin"]))
    chk(f"disclosure6_{w}_stop_gap_diag_matches_csv", js["stop_gap_diagnostics"]["sl_gap_trades"] == S[w]["reasons"].get("sl_gap", 0) and js["stop_gap_diagnostics"]["sl_fill_bar_trades"] == S[w]["reasons"].get("sl_fill_bar", 0),
        f"sl_gap {S[w]['reasons'].get('sl_gap', 0)} sl_fill_bar {S[w]['reasons'].get('sl_fill_bar', 0)}")
    worst = min(t["net2x"] for t in T[w]); chk(f"disclosure6_{w}_worst_trade_matches_json", near(worst, js["stop_gap_diagnostics"]["worst_single_trade_net_2x_usdt"], 0.05), f"{worst:.4f}")
chk("disclosure5_oos_gt30pct_filled_are_3_all_stopped", len(dis["OOS"]["filled_with_band_gt_30pct"]) == 3 and all(x[4].startswith("sl") for x in dis["OOS"]["filled_with_band_gt_30pct"]), str(dis["OOS"]["filled_with_band_gt_30pct"]))
chk("disclosure5_invalid_34_BEAT7_LAB14_RAVE13", dis["OOS"]["invalid_by_coin"] == {"BEAT-USDT-SWAP": 7, "LAB-USDT-SWAP": 14, "RAVE-USDT-SWAP": 13} and dis["IS"]["invalid_band_rows_buy_limit_le_0"] == 0, str(dis["OOS"]["invalid_by_coin"]))
fb = J["flipped_book_non_gating"]
chk("disclosure2_alt_sl_gap_next_open_zero", fb["IS"]["alt_fill_bar_resolution_counts"]["sl_gap_at_next_open"] == 0 and fb["OOS"]["alt_fill_bar_resolution_counts"]["sl_gap_at_next_open"] == 0)
chk("disclosure3_p0_same_bar_counts_22_23", J["trials"]["P0_PRIMARY"]["IS"]["same_bar_tp_and_stop_resolved_as_stop"] == 22 and J["trials"]["P0_PRIMARY"]["OOS"]["same_bar_tp_and_stop_resolved_as_stop"] == 23)
chk("disclosure4_tp_values_all_reported_and_n4_not_flipping", set(gi["tp_values_all_reported"]) == {"P0_PRIMARY", "N1_TP_1_0PCT", "N2_TP_2_0PCT"} and nb["N4_BAND_0_75ATR"]["oos_net_2x_usdt"] < 0)
nt = " ".join(J["interpretation_notes"]) if isinstance(J["interpretation_notes"], list) else str(J["interpretation_notes"])
chk("disclosure4_notes_in_json", ("實盤習慣" in nt) and ("掛越深越好" in nt or "加深掛單距離" in nt) and ("成交棒內單向" in " ".join(J["known_limitations"]) or "成交棒內" in " ".join(J["known_limitations"])))
chk("hashes_in_json_match_lock", J["hashes"]["spec_sha256"] == "744d7c9171c298848c8748cba2914b46b3442b2010677f74cbac5c0557cee5f7" and J["hashes"]["runner_script_sha256"] == "5e7b033acc4c6407782430fecd285e61141b67c929559cefdaca08051eb1bb9b")
chk("no_machine_paths_no_live_flag", not any(x in (HERE / "H31_v3_results.json").read_text() for x in ("/workspace", "/home/", "/tmp/", "live_approved")))
R["disclosures"] = dis
# --- structural decomposition (read from the CSV only) ---
dec = {}
for w in ("IS", "OOS"):
    tt = T[w]; n = len(tt); tp = [t for t in tt if t["reason"] == "tp"]; sl = [t for t in tt if t["reason"].startswith("sl")]; to = [t for t in tt if t["reason"] in ("timeout", "data_end")]
    avg_tp = sum(t["pg"] for t in tp) / len(tp); avg_sl = sum(t["pg"] for t in sl) / len(sl)
    dec[w] = dict(n=n, tp=len(tp), sl=len(sl), sl_in_fill_bar=sum(1 for t in tt if t["reason"] == "sl_fill_bar"), timeout=len(to), win_rate_tp=len(tp) / n, loss_rate_sl=len(sl) / n,
                  avg_tp_price_gross=avg_tp, avg_sl_price_gross=avg_sl, breakeven_tp_rate_price_only=-avg_sl / (avg_tp - avg_sl), price_gross_per_fill=S[w]["pg"] / n,
                  cost1x_per_fill=S[w]["c1"] / n, cost2x_per_fill=S[w]["c2"] / n, tp_pg_total=sum(t["pg"] for t in tp), sl_pg_total=sum(t["pg"] for t in sl), timeout_pg_total=sum(t["pg"] for t in to),
                  cost1x_share_of_net1x_loss=S[w]["c1"] / -(S[w]["net1"]), cost2x_share_of_net2x_loss=S[w]["c2"] / -(S[w]["net2"]))
print(json.dumps({"IS": {k: v for k, v in S["IS"].items()}, "OOS": {k: v for k, v in S["OOS"].items()}, "decomposition": dec, "gates": G}, indent=1, ensure_ascii=False, default=str))
R["gates_recomputed"] = G; R["summary"] = {w: {k: v for k, v in S[w].items()} for w in S}; R["decomposition"] = dec
nfail = sum(1 for c in R["checks"] if not c["ok"]); R["failed_checks"] = nfail; R["total_checks"] = len(R["checks"])
json.dump(R, open(HERE / "recompute_result.json", "w"), indent=1, ensure_ascii=False, default=str)
print(f"CHECKS {len(R['checks'])} FAILED {nfail}")
