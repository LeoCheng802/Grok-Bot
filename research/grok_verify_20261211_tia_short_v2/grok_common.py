# Grok Bot 驗算共用載入器：原樣載入 Gemini 檔案（位元組先比對 SHA256），
# 唯一改動是在記憶體中把寫死的 WORKDIR 常數換成本機 runroot（檔案位元組不變）。
import hashlib, os, sys, types
HERE = os.path.dirname(os.path.abspath(__file__))
RUNROOT = os.path.join(HERE, "runroot")
GEM = os.path.join(HERE, "gem")
TR = os.path.join(RUNROOT, "artifacts/file_generation/ttl=63d/output/tia_research")
EXPECT = {
    os.path.join(GEM, "opt01_short_v2_research.py"): "641d8ef90d331ae960629cc59ade67ba7d6d55127d9fe30e6245e03d04611fdd",
    os.path.join(TR, "R3_fib/tia_fib_short_term_research.py"): "8ee677540b68fbc666e76d81debcbcd49e45c75bd27c5179fc45b72ddfa4ccad",
    os.path.join(TR, "R2/r2a_replay_engine.py"): "c7a0188b759b2efcf86694807931fd9fa82614d6b1c72706058826b48519419a",
}
OLD = 'WORKDIR = "/working_dir/c_2489dfdd31128db8"'
def _load(path, modname):
    b = open(path, "rb").read()
    assert hashlib.sha256(b).hexdigest() == EXPECT[path], path
    s = b.decode("utf-8")
    if OLD in s:
        assert s.count(OLD) == 1
        s = s.replace(OLD, "WORKDIR = %r" % RUNROOT)
    m = types.ModuleType(modname); m.__file__ = path; sys.modules[modname] = m
    exec(compile(s, path, "exec"), m.__dict__)
    return m
r2 = _load(os.path.join(TR, "R2/r2a_replay_engine.py"), "r2a_replay_engine")
r3 = _load(os.path.join(TR, "R3_fib/tia_fib_short_term_research.py"), "tia_fib_short_term_research")
v2 = _load(os.path.join(GEM, "opt01_short_v2_research.py"), "opt01_short_v2_research")
CFG_B0 = {"name": "B0_ADV5M_STRICT", "min_adv7": 5e6, "btc_mode": "EMA200", "fund_veto": False, "rvol_min": 0.0, "ttl_h": 24, "time_stop_h": 480}
CFG_V2B = {"name": "V2_B_ADV5M_FUND_POC", "min_adv7": 5e6, "btc_mode": "POC_NOT_UP", "fund_veto": True, "rvol_min": 0.0, "ttl_h": 24, "time_stop_h": 480}
