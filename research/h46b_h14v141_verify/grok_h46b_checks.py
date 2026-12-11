#!/usr/bin/env python3
"""Grok Bot H46b 驗算檢查：(1) 留言表格 vs JSON (2) EX65 流動性分層由 CSV 重算 (3) 合併帳戶 CSV = 兩池單池 CSV 聯集
(4) IS 鎖定檢查 (5) HL33 合約規格來源影響（hybrid vs okx_snapshot）(6) H46→H46b 口徑拆解。輸出 grok_h46b_checks.json"""
import csv, json, os, sys, collections
from pathlib import Path
HERE = Path(__file__).resolve().parent
R = Path(os.environ["H46B_REPO"]) / "research" / "h38_h46_h14_v14"
J = json.load(open(R / "H46b_strict_audit" / "h46b_h14_v14_strict_audit_results.json"))
JO = json.load(open(HERE / "runs" / "h46b_okx" / "h46b_h14_v14_strict_audit_results.json"))
H46 = json.load(open(R / "H46_h14_v14_risk_controls" / "h46_h14_v14_risk_controls_results.json"))
H46O = json.load(open(HERE / "runs" / "h46_okx" / "h46_h14_v14_risk_controls_results.json"))
out = {}
# (1) 留言表格
tbl = [("UNIFIED_D2_H300","IS_2023_2024",766,21703.0,3679.2,24.5,5.90,141.7,-676.0,8),
       ("UNIFIED_D2_H300","OOS_2025_2026",656,24837.5,3818.2,25.5,6.51,70.1,-666.7,8),
       ("UNIFIED_D2_H300","FULL_2023_2026",1418,46087.9,3818.2,25.5,12.07,141.7,-676.0,8),
       ("HL33_D2__EX65_D4_IS","FULL_2023_2026",2080,59139.3,4760.1,31.7,12.42,138.5,-899.7,12),
       ("UNIFIED_D12_H900_REF","FULL_2023_2026",4847,182402.5,19736.3,131.6,9.24,117.7,-1945.9,33)]
keys = ["trades","net_u","mtm_mdd_u","mtm_mdd_r","ret_to_mdd","longest_dd_days","worst_day_u","max_simul_pos"]
rows = []
for c, w, *vals in tbl:
    s = J["combined_account"][c][w]
    mism = {k: (v, s[k]) for k, v in zip(keys, vals) if abs(float(v) - float(s[k])) > 1e-9}
    so = JO["combined_account"][c][w]
    rows.append({"cfg": c, "win": w, "json": {k: s[k] for k in keys + ["longest_dd_start","longest_dd_end","still_in_dd_at_end","halt_canceled"]}, "mismatch_vs_comment": mism,
                 "okx_spec": {k: so[k] for k in keys}})
out["comment_table"] = rows
# (2) 流動性分層
def tiers(path):
    b = collections.OrderedDict((k, []) for k in ("<0.5M","0.5M-1M","1M-5M",">=5M"))
    for r in csv.DictReader(open(path)):
        v = float(r["adv30_u"]); n = float(r["net"])
        k = "<0.5M" if v < 5e5 else "0.5M-1M" if v < 1e6 else "1M-5M" if v < 5e6 else ">=5M"
        b[k].append(n)
    tot = sum(sum(x) for x in b.values()); N = sum(len(x) for x in b.values())
    res = {k: {"trades": len(x), "trade_pct": round(100*len(x)/N, 1), "net_u": round(sum(x), 1), "net_pct": round(100*sum(x)/tot, 1)} for k, x in b.items()}
    res["total_net_u"] = round(tot, 1); res["ge1M_net_pct"] = round(100*(sum(b["1M-5M"])+sum(b[">=5M"]))/tot, 1)
    return res
out["ex65_tiers_from_csv"] = {n: tiers(R / "H46b_strict_audit" / f"trades_EX65_{n}_FULL_2x.csv") for n in ("D3_H450_3R","D4_H450_3R","D2_H300_2R")}
out["ex65_tiers_json"] = J["ex65_liquidity_tiers_2x"]
# (3) 合併 = 聯集
def load(p):
    with open(p) as f:
        return sorted(tuple(r.values()) for r in csv.DictReader(f))
cmb = load(R/"H46b_strict_audit"/"trades_COMBINED_UNIFIED_D2_H300_FULL_2x.csv")
uni = sorted(load(R/"H46b_strict_audit"/"trades_HL33_D2_H300_2R_FULL_2x.csv") + load(R/"H46b_strict_audit"/"trades_EX65_D2_H300_2R_FULL_2x.csv"))
cmb2 = load(R/"H46b_strict_audit"/"trades_COMBINED_HL33_D2__EX65_D4_IS_FULL_2x.csv")
uni2 = sorted(load(R/"H46b_strict_audit"/"trades_HL33_D2_H300_2R_FULL_2x.csv") + load(R/"H46b_strict_audit"/"trades_EX65_D4_H450_3R_FULL_2x.csv"))
sp = J["single_pool"]
out["combined_is_union"] = {"UNIFIED_D2_H300": cmb == uni, "HL33_D2__EX65_D4_IS": cmb2 == uni2, "n": [len(cmb), len(uni), len(cmb2), len(uni2)]}
out["single_pool_mdd_FULL"] = {p: {d: sp[p]["FULL_2023_2026"][d]["2x_maker_in_taker_tp"]["mtm_mdd_u"] for d in sp[p]["FULL_2023_2026"]} for p in sp}
# 已實現權益（平倉序）MDD 作為合併 MTM MDD 的下界檢查
def real_mdd(rows_path):
    rs = sorted(csv.DictReader(open(rows_path)), key=lambda r: (int(r["exit_ts"]), r["symbol"]))
    eq = pk = mdd = 0.0
    for r in rs:
        eq += float(r["net"]); pk = max(pk, eq); mdd = max(mdd, pk - eq)
    return round(mdd, 1), round(eq, 1)
out["combined_realized_mdd_lowerbound"] = {"UNIFIED_D2_H300_FULL": real_mdd(R/"H46b_strict_audit"/"trades_COMBINED_UNIFIED_D2_H300_FULL_2x.csv"),
                                           "HL33_D2__EX65_D4_IS_FULL": real_mdd(R/"H46b_strict_audit"/"trades_COMBINED_HL33_D2__EX65_D4_IS_FULL_2x.csv")}
# (4) IS 鎖定
out["is_ret_mdd"] = {p: {d: sp[p]["IS_2023_2024"][d]["2x_maker_in_taker_tp"]["ret_to_mdd"] for d in sp[p]["IS_2023_2024"]} for p in sp}
out["oos_full_ret_mdd"] = {p: {w: {d: sp[p][w][d]["2x_maker_in_taker_tp"]["ret_to_mdd"] for d in sp[p][w]} for w in ("OOS_2025_2026","FULL_2023_2026")} for p in sp}
# (5) HL33 規格
uv = json.load(open(R/"H46_h14_v14_risk_controls"/"deps"/"h14_qualified_universe_v1.json"))
spec_fields = sorted(set(k for s in uv["symbols"] for k in s))
raw = json.load(open(os.environ["H46B_INSTR"])); resp = raw.get("response", raw)
resp = json.loads(resp) if isinstance(resp, str) else resp
IM = {x["instId"]: x for x in (resp.get("data", resp) if isinstance(resp, dict) else resp)}
import re
txt = (R/"h14_limit_v14"/"H14_4B_HighLiq33_Limit_v14.py").read_text()
HL = json.loads(re.search(r'STRATEGIES: List\[Dict\[str, Any\]\] = json\.loads\(r"""(\[[\s\S]*?\])"""\)', txt).group(1))
diffspec = []
for s in HL:
    x = IM[s["inst_id"]]
    real = (float(x["tickSz"]), float(x["lotSz"]), float(x["minSz"]), float(x["ctVal"])*float(x.get("ctMult") or 1))
    if real != (0.0001, 1.0, 1.0, 1.0):
        diffspec.append({"inst": s["inst_id"], "tick": real[0], "lot": real[1], "min": real[2], "coin_per_ct": real[3]})
cnt_h = collections.Counter(r["symbol"] for r in csv.DictReader(open(R/"H46b_strict_audit"/"trades_HL33_D2_H300_2R_FULL_2x.csv")))
cnt_o = collections.Counter(r["symbol"] for r in csv.DictReader(open(HERE/"runs"/"h46b_okx"/"trades_HL33_D2_H300_2R_FULL_2x.csv")))
out["hl33_spec"] = {"universe_fields": spec_fields, "n_hl33": len(HL), "n_real_spec_differs_from_engine_default": len(diffspec), "examples": diffspec[:8],
    "coins_zero_trades_gemini": sorted(set(s["inst_id"] for s in HL) - set(cnt_h)), "coins_zero_trades_okxspec": sorted(set(s["inst_id"] for s in HL) - set(cnt_o)),
    "trade_count_diff": {k: [cnt_h.get(k,0), cnt_o.get(k,0)] for k in sorted(set(cnt_h)|set(cnt_o)) if cnt_h.get(k,0) != cnt_o.get(k,0)}}
def m(d): return {k: d[k] for k in ("trades","net_u","mtm_mdd_u","mtm_mdd_r","ret_to_mdd")}
out["hl33_okxspec_vs_gemini"] = {w: {"gemini": m(sp["HL33"][w]["D2_H300_2R"]["2x_maker_in_taker_tp"]), "okx_spec": m(JO["single_pool"]["HL33"][w]["D2_H300_2R"]["2x_maker_in_taker_tp"])} for w in ("IS_2023_2024","OOS_2025_2026","FULL_2023_2026")}
out["hl33_is_ret_mdd_okxspec"] = {d: JO["single_pool"]["HL33"]["IS_2023_2024"][d]["2x_maker_in_taker_tp"]["ret_to_mdd"] for d in JO["single_pool"]["HL33"]["IS_2023_2024"]}
out["h46_orig_vs_h46b_2x_FULL"] = {p: {d: {"H46_orig": {k: H46["pools"][p]["FULL_2023_2026"][d]["2x"][k] for k in ("trades","net_u","mtm_mdd_u")},
                                          "H46b": {k: sp[p]["FULL_2023_2026"][d]["2x_maker_in_taker_tp"][k] for k in ("trades","net_u","mtm_mdd_u")}}
                                      for d in ("D2_H300_2R","D3_H450_3R","D4_H450_3R","D12_H900_DEFAULT")} for p in ("HL33","EX65")}
out["halt_canceled_FULL"] = {p: {d: sp[p]["FULL_2023_2026"][d]["2x_maker_in_taker_tp"]["halt_canceled"] for d in sp[p]["FULL_2023_2026"]} for p in sp}
json.dump(out, open(HERE/"grok_h46b_checks.json","w"), indent=1, ensure_ascii=False)
print(json.dumps(out, ensure_ascii=False)[:20000])
