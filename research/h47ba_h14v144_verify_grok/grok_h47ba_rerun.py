#!/usr/bin/env python3
"""Grok Bot H47b-A 原樣重跑驅動（離線）。
同 H47a 驗算作法：只在記憶體內把 deps 模組的沙箱根路徑字串轉址到本機 fakeroot，
h47a_clean_baseline.py 以一般 import 載入（位元組不變），h47ba_funding_crowding_veto.py 以 exec 原樣執行（位元組不變）。
用法：H47BA_DIR=<H47bA 副本目錄> H47A_FAKEROOT=<fakeroot> python3 grok_h47ba_rerun.py
"""
import hashlib, os, sys, types
from pathlib import Path
H47BA = Path(os.environ["H47BA_DIR"]).resolve()
FAKE = Path(os.environ["H47A_FAKEROOT"]).resolve()
DEPS = H47BA.parent / "H46_h14_v14_risk_controls" / "deps"
ROOT = "/working_dir/c_2489dfdd31128db8"
sys.path.insert(0, str(DEPS))

def load(name, path):
    src = path.read_text(encoding="utf-8").replace(ROOT, str(FAKE))
    m = types.ModuleType(name); m.__file__ = str(path)
    sys.modules[name] = m
    exec(compile(src, str(path), "exec"), m.__dict__)
    return m

load("h14_single_coin_optimizer", DEPS / "h14_single_coin_optimizer.py")
load("run_h14_98coins_bar_by_bar_sim", DEPS / "run_h14_98coins_bar_by_bar_sim.py")
for q in [H47BA.parent / "H47a_clean_baseline" / "h47a_clean_baseline.py", H47BA / "h47ba_funding_crowding_veto.py"]:
    print("SRC_SHA", q.name, hashlib.sha256(q.read_bytes()).hexdigest(), flush=True)
p = H47BA / "h47ba_funding_crowding_veto.py"
raw = p.read_bytes()
g = {"__name__": "__main__", "__file__": str(p)}
exec(compile(raw.decode("utf-8"), str(p), "exec"), g)
