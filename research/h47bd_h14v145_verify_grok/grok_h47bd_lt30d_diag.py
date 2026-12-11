#!/usr/bin/env python3
"""Grok Bot H47b-D 診斷（離線、非結果檔）：記錄每筆被 EX65_ADV30 排除訊號的 (inst, t, 原因, 歷史起點)，
用來區分 <30d 是「真新幣」還是「vol4h DB 起點 2022-12-28 截斷」造成。主程式位元組不變，只在記憶體包裝 get_causal_adv30。"""
import os, sys, json, types, hashlib, datetime, collections
from pathlib import Path
H47BD = Path(os.environ["H47BD_DIR"]).resolve(); FAKE = Path(os.environ["H47A_FAKEROOT"]).resolve()
DEPS = H47BD.parent / "H46_h14_v14_risk_controls" / "deps"; ROOT = "/working_dir/c_2489dfdd31128db8"
sys.path.insert(0, str(DEPS)); sys.path.insert(0, str(H47BD))
def load(name, path):
    src = path.read_text(encoding="utf-8").replace(ROOT, str(FAKE)); m = types.ModuleType(name); m.__file__ = str(path)
    sys.modules[name] = m; exec(compile(src, str(path), "exec"), m.__dict__); return m
load("h14_single_coin_optimizer", DEPS / "h14_single_coin_optimizer.py")
load("run_h14_98coins_bar_by_bar_sim", DEPS / "run_h14_98coins_bar_by_bar_sim.py")
import h47bd_ex65_liq_gate as g
coins, master_ts = g.sim.prepare_98_coins()
vol_idx, sha = g.load_vol4h_index(FAKE / "data" / "ex_usdc_286_4h_volccyquote.sqlite")
orig = g.get_causal_adv30; rec = []
def wrap(vi, iid, t):
    v = orig(vi, iid, t)
    if v is None or v < g.ADV30_THRESH_U:
        rec.append((iid, t, "lt30d" if v is None else "lt1m", vi[iid][0][0] if iid in vi else None, v))
    return v
g.get_causal_adv30 = wrap
cfg = {"HL33": (6, 2, 300.0), "EX65": (6, 2, 300.0)}
r, _ = g.run_h47bd_sim(coins, master_ts, vol_idx, g.opt.IS_START, g.opt.OOS_END, cfg, active_pools=("HL33", "EX65"), pen_bp=5.0, fee_mult=2.0, gate_mode="EX65_ADV30")
f = lambda t: datetime.datetime.fromtimestamp(t / 1000, datetime.UTC).strftime("%Y-%m-%d")
DB_START_CUT = 1672185600000 + 30 * 86400000  # 2022-12-28 + 30d
lt30 = [x for x in rec if x[2] == "lt30d"]
art = [x for x in lt30 if x[3] is not None and x[3] <= 1672272000000]  # 歷史起點 <= 2022-12-29 -> DB 起點截斷
out = {"vol_sha": sha, "gate_stats_total": r["ex65_gate_stats"]["excl_total"], "n_lt30d": len(lt30), "n_lt30d_db_start_artifact": len(art),
       "n_lt30d_true_new_listing": len(lt30) - len(art), "n_lt1m": sum(1 for x in rec if x[2] == "lt1m"),
       "lt30d_by_month": dict(collections.Counter(f(x[1])[:7] for x in lt30)),
       "artifact_rows": [(x[0], f(x[1])) for x in art][:80],
       "lt1m_by_year": dict(collections.Counter(f(x[1])[:4] for x in rec if x[2] == "lt1m")),
       "lt30d_rows_true_new": [(x[0], f(x[1]), f(x[3]) if x[3] else None) for x in lt30 if x not in art][:80]}
print(json.dumps(out, ensure_ascii=False, indent=1))
