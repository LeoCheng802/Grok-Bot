#!/usr/bin/env python3
"""Grok Bot H47a 原樣重跑驅動（離線）。
H47a 腳本的 GROK_DATA_ROOT 轉址設定的是 deps 模組中不存在的屬性名（CACHE_DIR/FUND_DB_PATH/UNIVERSE_PATH/VOL_DB_PATH
與 HL33_PATH/EX65_PATH），deps 實際使用 NPZ_DIR/FUNDING_DB/BTC_DB/UNIVERSE_JSON/CACHE_DIR/VOL_DB/HL_ORCH/EX_ORCH，
所以只設 GROK_DATA_ROOT 仍會讀 /working_dir/c_2489dfdd31128db8。本驅動只在記憶體內把 deps 的沙箱根路徑字串轉址到本機
fakeroot（同 H46b 驗算作法），H47a 主程式位元組不變、以 exec 原樣執行。
用法：H47A_DIR=<H47a 副本目錄> H47A_FAKEROOT=<fakeroot> python3 grok_h47a_rerun.py
"""
import hashlib, os, sys, types
from pathlib import Path
H47A = Path(os.environ["H47A_DIR"]).resolve()
FAKE = Path(os.environ["H47A_FAKEROOT"]).resolve()
DEPS = H47A.parent / "H46_h14_v14_risk_controls" / "deps"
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
p = H47A / "h47a_clean_baseline.py"
raw = p.read_bytes()
print("SRC_SHA", p.name, hashlib.sha256(raw).hexdigest(), flush=True)
g = {"__name__": "__main__", "__file__": str(p)}
exec(compile(raw.decode("utf-8"), str(p), "exec"), g)
