import hashlib, os, sys, types, json, time, csv, datetime
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src/research/gemini_sync_20261211_tia_poc_amd_fib")
RUNROOT = os.path.join(HERE, "runroot")
EXPECT = {"tia_fib_short_term_research.py": "8ee677540b68fbc666e76d81debcbcd49e45c75bd27c5179fc45b72ddfa4ccad",
          "tia_fib_selective_test.py": "be59dbb46882c7cfe213f2458191acca1228d58d207666e7d37419e15c64b657"}
def _load(name, modname, patch=None):
    p = os.path.join(SRC, name); b = open(p, "rb").read()
    assert hashlib.sha256(b).hexdigest() == EXPECT[name]
    s = b.decode()
    if patch:
        assert s.count(patch[0]) == 1; s = s.replace(*patch)
    m = types.ModuleType(modname); m.__file__ = p; sys.modules[modname] = m
    exec(compile(s, p, "exec"), m.__dict__); return m
eng = _load("tia_fib_short_term_research.py", "tia_fib_short_term_research",
            ('WORKDIR = "/working_dir/c_2489dfdd31128db8"', 'WORKDIR = %r' % RUNROOT))
sel = _load("tia_fib_selective_test.py", "sel")
L6CFG = {"name": "L6_POC_TREND_UP_FIB_STRICT", "side": "LONG", "variant": "L6_POC_TREND_UP_FIB_STRICT", "min_adv7": 5e6, "rvol_min": 1.5, "sl_pct": 0.04, "tp_pct": 0.06, "ttl_h": 12, "time_stop_h": 36}
