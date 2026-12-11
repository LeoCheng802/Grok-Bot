import hashlib, os, sys, types, runpy
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src/research/gemini_sync_20261211_tia_poc_amd_fib")
RUNROOT = os.path.join(HERE, "runroot")
EXPECT = {
 "tia_fib_short_term_research.py": "8ee677540b68fbc666e76d81debcbcd49e45c75bd27c5179fc45b72ddfa4ccad",
 "tia_fib_selective_test.py": "be59dbb46882c7cfe213f2458191acca1228d58d207666e7d37419e15c64b657",
}
def load(name):
    p = os.path.join(SRC, name)
    b = open(p, "rb").read()
    assert hashlib.sha256(b).hexdigest() == EXPECT[name], name
    return b.decode("utf-8"), p
# 唯一改動：在記憶體中把寫死的 WORKDIR 常數換成本機路徑（檔案位元組不變）
src, p = load("tia_fib_short_term_research.py")
old = 'WORKDIR = "/working_dir/c_2489dfdd31128db8"'
assert src.count(old) == 1
src = src.replace(old, 'WORKDIR = %r' % RUNROOT)
eng = types.ModuleType("tia_fib_short_term_research"); eng.__file__ = p
sys.modules["tia_fib_short_term_research"] = eng
exec(compile(src, p, "exec"), eng.__dict__)
which = sys.argv[1]
if which == "research":
    eng.main()
elif which == "selective":
    s2, p2 = load("tia_fib_selective_test.py")
    m = types.ModuleType("sel"); m.__file__ = p2
    sys.modules["sel"] = m
    exec(compile(s2, p2, "exec"), m.__dict__)
    m.main()
