"""Build run_h31_v3.py: template + functions copied VERBATIM (ast source segments) from the locked H26 v1 and H29 v3 runners.
Usage: python3 build_runner_h31.py <spec_sha256>"""
import ast, sys, hashlib
from pathlib import Path
HERE = Path(__file__).resolve().parent
H26 = (HERE / "base_h26_v1_runner.py").read_text(encoding="utf-8")
H29 = (HERE / "base_h29_v3_runner.py").read_text(encoding="utf-8")
assert hashlib.sha256(H26.encode()).hexdigest() == "70aaaf6c20d6a1d060f5550e17c2e7d112655dd838c34f69356ab5ed79a6e9ff"
assert hashlib.sha256(H29.encode()).hexdigest() == "0727f5c527a09f3c75b412775886f74ee31168e056df198914e86b5a66c3ef86"
FROM_H26 = ["sha256_file", "sha256_posix_text", "verify_sha256", "d2s", "rnd", "quantiles", "hold_stats", "profit_factor",
            "load_candles", "all_entry_days", "load_causal_volume", "load_funding", "notional_open", "funding_between",
            "equity_stats", "concentration", "dist5", "okx_rounding_diag", "compute_g7", "strip_private"]
FROM_H29 = ["load_listing_table", "price_net_2x", "group_block", "break_even_slippage", "mature_ew_pairs",
            "beta_residual_gate", "csv_parts", "write_parts_manifest"]
def segs(src):
    t = ast.parse(src); return {n.name: ast.get_source_segment(src, n) for n in t.body if isinstance(n, ast.FunctionDef)}
s26, s29 = segs(H26), segs(H29)
blocks = ["# ---------------------------------------------------------------------------\n"
          "# Copied VERBATIM from the locked H26 v1 runner (SHA256 70aaaf6c...): helpers, data loading, funding PnL, G7\n"
          "# ---------------------------------------------------------------------------"]
blocks += [s26[n] for n in FROM_H26]
blocks += ["# ---------------------------------------------------------------------------\n"
           "# Copied VERBATIM from the locked H29 v3 runner (SHA256 0727f5c5...): listing table, G13 beta residual, parts manifest\n"
           "# ---------------------------------------------------------------------------"]
blocks += [s29[n] for n in FROM_H29]
tpl = (HERE / "runner_h31_v3_template.py").read_text(encoding="utf-8")
assert tpl.count("# @@VERBATIM_BLOCK@@") == 1 and tpl.count("@@SPEC_SHA256@@") == 1
out = tpl.replace("# @@VERBATIM_BLOCK@@", "\n\n\n".join(blocks)).replace("@@SPEC_SHA256@@", sys.argv[1])
dst = HERE.parent / "run_h31_v3.py"
dst.write_text(out.rstrip("\n") + "\n", encoding="utf-8")
ast.parse(out)
names = [n.name for n in ast.parse(out).body if isinstance(n, ast.FunctionDef)]
dup = {n for n in names if names.count(n) > 1}
assert not dup, dup
print("built", dst, hashlib.sha256(dst.read_bytes()).hexdigest(), len(out.splitlines()), "lines")
