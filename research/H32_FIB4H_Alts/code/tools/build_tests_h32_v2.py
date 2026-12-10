"""Embed the FIB script functions VERBATIM (ast line ranges of the read-only source files, SHA256-checked) into the test file."""
import ast, hashlib, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
SRC = {"short": (Path(sys.argv[1]), "6f8358590c14f934d04973681fa442b71d4a9bc7104d6c6ddddaf1659774aca1",
                 ["indicators", "align", "price_targets", "hourly_cancel_signal", "signal"]),
       "long": (Path(sys.argv[2]), "c52ea221c70d72ff19b23b568b516eb84d747647a7d7c4249c95054e536cdbe9",
                ["indicators", "align", "price_targets", "signal"])}
emb = {}
for side, (p, sha, names) in SRC.items():
    b = p.read_bytes(); assert hashlib.sha256(b).hexdigest() == sha, side
    src = b.decode("utf-8"); lines = src.split("\n")
    fn = {n.name: n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef)}
    emb[side] = {"source_sha256": sha, "functions": {n: "\n".join(lines[fn[n].lineno - 1:fn[n].end_lineno]) for n in names}}
tpl = (HERE / "test_h32_v2_template.py").read_text(encoding="utf-8")
assert tpl.count("@@SCRIPT_SOURCES@@") == 1
out = tpl.replace("@@SCRIPT_SOURCES@@", json.dumps(emb, ensure_ascii=False, indent=1))
(HERE.parent / "tests" / "test_h32_v2.py").write_text(out, encoding="utf-8")
print("tests built", len(out))
