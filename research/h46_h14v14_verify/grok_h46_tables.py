#!/usr/bin/env python3
"""產生驗算比對表（Markdown），數字全部讀自 JSON。"""
import json, os
from pathlib import Path
HERE = Path(__file__).resolve().parent
G = json.load(open(os.environ.get("H46_GEMINI_JSON", str(HERE.parent / "h38_h46_h14_v14" / "H46_h14_v14_risk_controls" / "h46_h14_v14_risk_controls_results.json"))))["pools"]
L = json.load(open(HERE / "grok_h46_limit_results.json"))
M = json.load(open(HERE / "grok_h46_market_baseline_results.json"))["per_pool_market"]
def f(x): return "{:,.1f}".format(x)
rows = ["| 池／設定 | 區間 | 成本 | Gemini 筆數／淨利／MTM MDD | Grok 獨立限價（同市價成本）| Grok 獨立限價（maker 進場）| 市價進場對照（Gemini 公開引擎）|", "|---|---|---|---|---|---|---|"]
for pool, rn in (("HL33","D2_H300_2R"),("EX65","D3_H450_3R"),("HL33","D12_H900_DEFAULT"),("EX65","D12_H900_DEFAULT")):
    for wn in ("OOS_2025_2026","FULL_2023_2026"):
        for k in ("1x","2x"):
            g = G[pool][wn][rn][k]; a = L["grok_limit"][pool][wn][rn][k]; b = L["grok_limit_maker_entry"][pool][wn][rn][k]; m = M[pool][wn][rn][k]
            rows.append("| %s %s | %s | %s | %d／%s／%s | %d／%s／%s | %d／%s／%s | %d／%s／%s |" % (pool, rn, wn.split("_")[0], k, g["trades"], f(g["net_u"]), f(g["mtm_mdd_u"]), a["trades"], f(a["net_u"]), f(a["mtm_mdd_u"]), b["trades"], f(b["net_u"]), f(b["mtm_mdd_u"]), m["trades"], f(m["net_pnl_u"]), f(m["mtm_worst_mdd_u"])))
print("\n".join(rows))
