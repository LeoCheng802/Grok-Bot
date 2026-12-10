"""Build run_h32_v2.py = runner_h32_v2_template.py + chassis functions copied VERBATIM (byte-identical source) from the locked
H31 v3 runner (tools/base_h31_v3_runner.py, SHA256 5e7b033a...). Usage: python3 build_runner_h32_v1.py <spec_sha256_or_PLACEHOLDER>"""
import ast, hashlib, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
BASE = HERE / "base_h31_v3_runner.py"
assert hashlib.sha256(BASE.read_bytes()).hexdigest() == "5e7b033acc4c6407782430fecd285e61141b67c929559cefdaca08051eb1bb9b"
CHASSIS = ["sha256_file", "sha256_posix_text", "verify_sha256", "d2s", "rnd", "quantiles", "hold_stats", "profit_factor",
           "load_candles", "load_funding", "notional_open", "funding_between", "equity_stats", "concentration", "dist5",
           "okx_rounding_diag", "compute_g7", "strip_private", "load_listing_table", "price_net_2x", "group_block",
           "break_even_slippage", "mature_ew_pairs", "beta_residual_gate", "csv_parts", "write_parts_manifest",
           "load_fine_bars", "load_ticks", "year_of", "price_funding_block"]
src = BASE.read_text(encoding="utf-8"); lines = src.split("\n")
tree = ast.parse(src)
fn = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
blocks = []
for name in CHASSIS:
    n = fn[name]
    blocks.append("\n".join(lines[n.lineno - 1:n.end_lineno]))
chassis = ("# ---------------------------------------------------------------------------\n"
           "# Chassis: copied VERBATIM from the locked H31 v3 runner (SHA256 5e7b033a...); see spec chassis_inherited\n"
           "# ---------------------------------------------------------------------------\n\n\n" + "\n\n\n".join(blocks))
tpl = (HERE / "runner_h32_v2_template.py").read_text(encoding="utf-8")
assert tpl.count("# @@CHASSIS@@") == 1
out = tpl.replace("# @@CHASSIS@@", chassis).replace("@@SPEC_SHA256@@", sys.argv[1])
(HERE.parent / "run_h32_v2.py").write_text(out, encoding="utf-8")
print("built", len(out), "bytes; chassis functions:", len(CHASSIS))
