#!/usr/bin/env python3
"""Grok Bot H46b 敏感度／口徑拆解：以記憶體轉址載入 Gemini 原檔（不改位元組），只呼叫其 run_h46b_strict()。
不是調參：只檢查 (a) 原樣 (b) TP 改 maker（回到原 H46 口徑）(c) 熔斷不撤掛單 (d) 進場也 taker (e) 穿價 10/20 bp，
另以 OKX 公開快照合約規格重跑。用法：python3 grok_h46b_sens.py <hybrid|okx_snapshot>"""
import json, os, sys, types
from pathlib import Path
spec_mode = sys.argv[1]
HERE = Path(__file__).resolve().parent
REPO = Path(os.environ["H46B_REPO"]) / "research" / "h38_h46_h14_v14"
DEPS = REPO / "H46_h14_v14_risk_controls" / "deps"
FAKE = Path(os.environ["H46B_FAKEROOT"]).resolve()
ROOT = "/working_dir/c_2489dfdd31128db8"
sys.path.insert(0, str(DEPS))
def load(name, path):
    m = types.ModuleType(name); m.__file__ = str(path); sys.modules[name] = m
    exec(compile(path.read_text(encoding="utf-8").replace(ROOT, str(FAKE)), str(path), "exec"), m.__dict__)
    return m
opt = load("h14_single_coin_optimizer", DEPS / "h14_single_coin_optimizer.py")
raw = json.loads(Path(os.environ["H46B_INSTR"]).read_text(encoding="utf-8")); resp = raw.get("response", raw)
resp = json.loads(resp) if isinstance(resp, str) else resp
IM = {x["instId"]: x for x in (resp.get("data", resp) if isinstance(resp, dict) else resp)}
_o = opt.load_instrument_spec
def _spec(i):
    if spec_mode == "okx_snapshot":
        return IM[i]
    try:
        return _o(i)
    except ValueError:
        return IM[i]
opt.load_instrument_spec = _spec
sim = load("run_h14_98coins_bar_by_bar_sim", DEPS / "run_h14_98coins_bar_by_bar_sim.py")
h = load("h46b_mod", REPO / "H46b_strict_audit" / "h46b_h14_v14_strict_audit.py")
coins, mts = sim.prepare_98_coins()
W = {"IS": (opt.IS_START, opt.OOS_START), "OOS": (opt.OOS_START, opt.OOS_END), "FULL": (opt.IS_START, opt.OOS_END)}
CF = {"UNIFIED_D2_H300": {"HL33": (6, 2, 300.0), "EX65": (6, 2, 300.0)}, "HL33_D2__EX65_D4_IS": {"HL33": (6, 2, 300.0), "EX65": (10, 4, 450.0)}}
VAR = [("a_as_is", {}), ("b_tp_maker", {"tp_is_taker": False}), ("c_no_halt_cancel", {"cancel_pending_on_halt": False}),
       ("d_full_taker_entry", {"entry_is_maker": False}), ("e_pen10bp", {"pen_bp": 10.0}), ("e_pen20bp", {"pen_bp": 20.0})]
K = ("trades", "net_u", "mtm_mdd_u", "mtm_mdd_r", "ret_to_mdd", "worst_day_u", "still_in_dd_at_end")
out = {"spec_mode": spec_mode}
for cn, cfg in CF.items():
    for wn, (a, b) in W.items():
        for vn, kw in VAR:
            if wn == "IS" and vn != "a_as_is":
                continue
            s, _ = h.run_h46b_strict(coins, mts, a, b, "COMBINED", cfg, fee_mult=2.0, **kw)
            out.setdefault(cn, {}).setdefault(wn, {})[vn] = {k: s[k] for k in K}
            print(cn, wn, vn, [s[k] for k in K], flush=True)
json.dump(out, open(HERE / f"grok_h46b_sens_{spec_mode}.json", "w"), indent=1, ensure_ascii=False)
