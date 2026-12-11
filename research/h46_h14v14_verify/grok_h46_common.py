#!/usr/bin/env python3
"""Grok Bot H46 驗算共用：以「記憶體內路徑轉址」載入 Gemini 公開的
h14_single_coin_optimizer.py（gemini/sync-20261202-h14-az-prereg）與
run_h14_98coins_bar_by_bar_sim.py（gemini/sync-20261205-h14-v2-batch1），不改來源位元組。
H46 依賴的 run_h14_limit_order_test.py 不在任何分支，故限價引擎為 Grok 獨立重建（見 grok_h46_limit_engine.py）。"""
import json, sys, types, hashlib, os
from pathlib import Path
HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("H46_DATA", str(HERE / "data")))
BTC_DB = Path(os.environ.get("H46_BTC_DB", str(HERE / "data" / "btc_usdt_swap_2022_2026.sqlite")))
INSTR = Path(os.environ.get("H46_INSTR", str(HERE / "data" / "okx_instruments_swap_raw.json")))
SRC_DIR = Path(os.environ.get("H46_SRC_DIR", str(HERE / "src_gemini")))
SRC_OPT = SRC_DIR / "h14_single_coin_optimizer.py"
SRC_SIM = SRC_DIR / "run_h14_98coins_bar_by_bar_sim.py"
ORCH_DIR = Path(os.environ.get("H46_ORCH_DIR", str(HERE.parent / "h38_h46_h14_v14" / "h14_limit_v14")))

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def _instr_map():
    r = json.loads(INSTR.read_text(encoding="utf-8"))
    resp = r.get("response", r)
    if isinstance(resp, str):
        resp = json.loads(resp)
    rows = resp.get("data", resp) if isinstance(resp, dict) else resp
    return {x["instId"]: x for x in rows}

def load_modules():
    sys.path.insert(0, str(SRC_DIR))
    opt = types.ModuleType("h14_single_coin_optimizer")
    opt.__file__ = str(SRC_OPT)
    exec(compile(SRC_OPT.read_text(encoding="utf-8"), str(SRC_OPT), "exec"), opt.__dict__)
    opt.NPZ_DIR = DATA / "cache_v3"
    opt.FUNDING_DB = DATA / "funding_archive_full_1049539_v1_11_r5.sqlite"
    opt.BTC_DB = BTC_DB
    im = _instr_map()
    def load_instrument_spec(inst_id):
        return im[inst_id]
    opt.load_instrument_spec = load_instrument_spec
    sys.modules["h14_single_coin_optimizer"] = opt
    src = SRC_SIM.read_text(encoding="utf-8")
    rep = {
        'Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286/extracted/cache_v3")': repr(str(DATA / "cache_v3")).join(['Path(', ')']),
        'Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286_4h_volccyquote.sqlite")': repr(str(DATA / "ex_usdc_286_4h_volccyquote.sqlite")).join(['Path(', ')']),
        'Path("/working_dir/c_2489dfdd31128db8/work/h14_v132_release/H14_4B_HighLiq33_Orchestrator.py")': repr(str(ORCH_DIR / "H14_4B_HighLiq33_Limit_v14.py")).join(['Path(', ')']),
        'Path("/working_dir/c_2489dfdd31128db8/work/h14_v132_release/H14_4B_Extended66_Orchestrator.py")': repr(str(ORCH_DIR / "H14_4B_Extended66_Limit_v14.py")).join(['Path(', ')']),
        'Path("/working_dir/c_2489dfdd31128db8/work/h14_bar_by_bar_out")': repr(str(HERE / "_out")).join(['Path(', ')']),
    }
    for a, b in rep.items():
        assert a in src, a
        src = src.replace(a, b)
    sim = types.ModuleType("run_h14_98coins_bar_by_bar_sim")
    sim.__file__ = str(SRC_SIM)
    exec(compile(src, str(SRC_SIM), "exec"), sim.__dict__)
    return opt, sim
