#!/usr/bin/env python3
"""Grok Bot H46/H46b 原樣重跑驅動：只在記憶體內把 Gemini 沙箱根路徑
/working_dir/c_2489dfdd31128db8 轉址到本機 fakeroot，不改任何來源位元組。
用法：python3 grok_h46b_rerun.py <h46|h46b> <delivered|okx_snapshot> <out_dir>
  delivered    ：合約規格只用 deps/h14_qualified_universe_v1.json（Gemini 交付件，沙箱的 *_deep_opt.json 未交付）
  okx_snapshot ：合約規格改用 2026-11-26 OKX 公開 instruments 快照（與上輪 H46 驗算相同代用法）
  hybrid       ：先用交付的 universe json（找得到就用，即使缺 tickSz 等欄位而落到引擎預設值），找不到才用 OKX 快照
"""
import hashlib, json, os, sys, types
from pathlib import Path
target, spec_mode, out_dir = sys.argv[1], sys.argv[2], Path(sys.argv[3]).resolve()
out_dir.mkdir(parents=True, exist_ok=True)
REPO = Path(os.environ["H46B_REPO"]) / "research" / "h38_h46_h14_v14"
DEPS = REPO / "H46_h14_v14_risk_controls" / "deps"
FAKE = Path(os.environ["H46B_FAKEROOT"]).resolve()
INSTR = Path(os.environ.get("H46B_INSTR", ""))
ROOT = "/working_dir/c_2489dfdd31128db8"
sys.path.insert(0, str(DEPS))

def load(name, path, main=False, file_override=None):
    src = path.read_text(encoding="utf-8")
    src = src.replace(ROOT, str(FAKE))
    m = types.ModuleType("__main__" if main else name)
    m.__file__ = str(file_override or path)
    if not main:
        sys.modules[name] = m
    exec(compile(src, str(path), "exec"), m.__dict__)
    return m

opt = load("h14_single_coin_optimizer", DEPS / "h14_single_coin_optimizer.py")
if spec_mode == "okx_snapshot":
    r = json.loads(INSTR.read_text(encoding="utf-8"))
    resp = r.get("response", r)
    if isinstance(resp, str):
        resp = json.loads(resp)
    rows = resp.get("data", resp) if isinstance(resp, dict) else resp
    IM = {x["instId"]: x for x in rows}
    opt.load_instrument_spec = lambda inst_id: IM[inst_id]
elif spec_mode == "hybrid":
    r = json.loads(INSTR.read_text(encoding="utf-8"))
    resp = r.get("response", r)
    if isinstance(resp, str):
        resp = json.loads(resp)
    rows = resp.get("data", resp) if isinstance(resp, dict) else resp
    IM = {x["instId"]: x for x in rows}
    _orig_spec = opt.load_instrument_spec
    def _hyb(inst_id):
        try:
            return _orig_spec(inst_id)
        except ValueError:
            return IM[inst_id]
    opt.load_instrument_spec = _hyb
sim = load("run_h14_98coins_bar_by_bar_sim", DEPS / "run_h14_98coins_bar_by_bar_sim.py")
if target == "h46":
    load("run_h14_limit_order_test", DEPS / "run_h14_limit_order_test.py")
    p = REPO / "H46_h14_v14_risk_controls" / "h46_h14_v14_risk_controls.py"
else:
    p = REPO / "H46b_strict_audit" / "h46b_h14_v14_strict_audit.py"
print("SRC_SHA", p.name, hashlib.sha256(p.read_bytes()).hexdigest(), flush=True)
m = load("__main__", p, main=True, file_override=out_dir / p.name)
