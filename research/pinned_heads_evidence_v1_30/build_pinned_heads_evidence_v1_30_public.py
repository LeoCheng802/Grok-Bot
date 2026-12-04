#!/usr/bin/env python3
"""BACKTEST-READINESS-01 v1.30 public compiler.

Offline, read-only. Hashes already-pinned git blobs, statically AST-scans
imports, and recounts selected v1.25 CSV wording notes. Does not run test
suites, backtests, refetch, or open private snapshots.

Environment (relative paths; no host-absolute paths are written):
  V130_REPO   repository root (default: current directory)
  V130_OUT    output directory (default: research/pinned_heads_evidence_v1_30)
  V130_PR7    pinned PR #7 commit (default: 2d8390a04553cbffe6424f5c7791e69ca0659c26)
  V130_PR8    pinned PR #8 commit (default: 71ebc39d4b989de71d6b482709f565d91770dd04)
  V130_START_UTC  compilation start UTC
"""
from __future__ import annotations

import ast
import csv
import hashlib
import io
import json
import os
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

PR7_DEFAULT = "2d8390a04553cbffe6424f5c7791e69ca0659c26"
PR8_DEFAULT = "71ebc39d4b989de71d6b482709f565d91770dd04"
PR7_PARENT = "0b81ae8b76e859d710c6b45ff529b0f2d54edc58"
PR8_PARENT = "3280b7a6975d272c24238476af80820c9668b6c7"

# Published sizes/SHA-256 (PR #7 body at 2d8390a0 / ChatGPT v1.28 7240675725).
# Used only to flag mismatches; this script still recomputes every hash.
PR7_PUBLISHED = {
    "research/long_struct_01/code/run_combo_l02_opt01_shared_backtest.py": (90078, "68200cd49beaeb03e39ee407b5ba8a6369bccd48409c7efaa15dc119b961ca6e"),
    "research/long_struct_01/code/test_combo_l02_opt01_shared_synthetic.py": (46528, "f1871b7fc4f0b8e52b1edcac78fc55afddc86509845760bc9f26c491c1e8561e"),
    "research/long_struct_01/code/test_combo_signal_snapshot_v1_27_synthetic.py": (9413, "1e3755d91a45560c39af2f7ef929f64de130fc3c26dc175425c4c6395d101beb"),
    "research/long_struct_01/code/test_combo_v1_23_alignment_synthetic.py": (10026, "3acc604fc0eeeb83a0a586c6fd2370d32fc9a26ea4c27c810da8181017e52897"),
    "research/long_struct_01/code/test_combo_signal_snapshot_v1_24_synthetic.py": (18190, "a5bede72eed35fe469ca179ebc1423299794ac45bf8a065dac97f5f90e0b3023"),
    "research/long_struct_01/COMBO_SIGNAL_SNAPSHOT_SCHEMA_v1.0.json": (7665, "0c6746775a49031e5611334dcf40522ecc6e9979faf5dccaa1e19c553b9a49d2"),
    "research/long_struct_01/CANDIDATE_REGISTRATION_L02_K3_OPT01_D06_v1.0.json": (9139, "af2a62e43558f8d4b40054307042ff693e8707bfe86ed66f0f47ae88d56ede50"),
    "research/long_struct_01/V1_23_STRATEGY_DELIVERABLE.md": (19354, "0762cbe293af281f4eb57aee82369f13783e750e71e7d4c1d66158a6bf6ac852"),
    "research/long_struct_01/V1_24_DELIVERY_NOTES.md": (12627, "00551e7c7877b9b165777d3cff8dc5971bcca3d8aa3689f91d940d01d7df87d8"),
    "research/long_struct_01/V1_27_DELIVERY_NOTES.md": (7904, "c0f5c6746361e1151debbd38a244e0a3ec97a112ed0565faaaafe910f05528d1"),
    "research/long_struct_01/code/old_result_impact_scope_v1_19.py": (17008, "ffb2cd40c5ba891a9961fe114b322ea19590eabf2ffa6842fa22a1c6f17b6d7d"),
    "research/long_struct_01/code/test_old_result_impact_scope_v1_19.py": (20690, "16a5516f785df39d4cbe5d4388f4caa93f334625859c0a84be9df264c4a89a27"),
    "research/long_struct_01/V1_21_DELIVERY_NOTES.md": (10882, "cfc1c4e92d957a9516e012770e9166e7a9aced2e3e0dd1ed620d0890602e7ed7"),
    "research/long_struct_01/code/run_long_struct_bounded_backtest.py": (57609, "8db9e3fd0f64f86493f39584b5a5849b6f7f1067026a5e75413a86b6e9010a59"),
    "research/long_struct_01/code/run_retest24_bounded_backtest.py": (54101, "67094079a995fa6f751d5393127b12895264641ccadc99a105d75511c3742f89"),
    "research/long_struct_01/code/run_l1_bounded_backtest.py": (48621, "0d7e316e1dea61c34942dbc6941d8387edbb7fcaebf01e6ece678d3357b7db15"),
    "research/long_struct_01/code/test_l1_bounded_main_synthetic.py": (17925, "74234b0102038c2f7d86c08e61f3b53a3297deade5d079f71328048981fc9134"),
    "research/long_struct_01/COMBO_L02_OPT01_SHARED_PREREG_v1.0.json": (7228, "98c6b5e368978dedcf021a9aa2aa8adb772d24402b9c8892c745b6b6fe7b543f"),
    "research/long_struct_01/code/test_long_struct_bounded_synthetic.py": (19252, "c4788a7ae34050f5e51802ecde440dbf8df129f6037a7d190a6f665256218a8e"),
    "research/long_struct_01/code/test_retest24_bounded_synthetic.py": (19836, "eed3bda2267e420c6b7c05e78350e6b84f6f26f2fe9b8506fc841aacd5e0efd2"),
    "research/long_struct_01/code/old_result_impact_scope_v1_17.py": (6275, "b824758fef8d18d64ee776085f5acc0682abfbf9a1bc449338e99663ec6abcd1"),
}

PR7_EXTRA = [
    "research/long_struct_01/code/offline_static_check.py",
    "research/long_struct_01/code/requirements.txt",
    "research/long_struct_01/code/test_long_struct_01_v1_2_wiring.py",
    "research/long_struct_01/code/test_old_result_impact_scope_v1_17.py",
    "research/long_struct_01/code/long_struct_01_v1_2_isolated.py",
    "research/long_struct_01/code/engine/b6_sim_portable.py",
    "research/long_struct_01/code/engine/run_q38_audit_01.py",
    "research/long_struct_01/code/engine/audit_v3_1_full.py",
    "research/long_struct_01/code/engine/sim_50k_v3_2_sl_fix.py",
    "research/long_struct_01/V1_17_DELIVERY_NOTES.md",
    "research/long_struct_01/V1_19_DELIVERY_NOTES.md",
    "research/long_struct_01/V1_20_DELIVERY_NOTES.md",
    "research/long_struct_01/COMBO_L02_OPT01_SHARED_PREREG_v1.1_DIFF.json",
    "research/long_struct_01/code/FIB_4H_Long_v3.py",
    "research/long_struct_01/code/RETEST24_R1_R2_Switchable_v1_5_auditfix.py",
    "research/long_struct_01/code/run_l1_tp_study.py",
]

PR8_FILES = [
    "research/ex_usdc_286_manifests/cache_v3_manifest.json",
    "research/ex_usdc_286_manifests/ex_usdc_286_npz_manifest_v1.json",
    "research/ex_usdc_286_manifests/ex_usdc_286_release_manifest_v1.json",
    "research/funding_delta_v1_7/funding_delta_missing16_v1_7_manifest.json",
    "research/funding_delta_v1_9/funding_delta_missing174_v1_9_manifest.json",
    "research/funding_delta_v1_10/funding_delta_full75plus_v1_10_manifest.json",
    "research/funding_delta_v1_11_b1/funding_delta_5sym_v1_11_b1_manifest.json",
    "research/funding_delta_v1_11_b2_r1/funding_delta_v1_11_b2_r1_manifest.json",
    "research/funding_delta_v1_11_b3a/funding_delta_v1_11_b3a_manifest.json",
    "research/funding_delta_v1_11_b3b/funding_delta_v1_11_b3b_manifest.json",
    "research/funding_delta_v1_11_b3c/funding_delta_v1_11_b3c_manifest.json",
    "research/funding_delta_v1_11_b3c/funding_month_inventory_v1_11_r5.csv",
    "research/funding_inventory_v1_11/funding_month_inventory_v1_11_manifest.json",
    "research/funding_sources_nonh8_v1_23/CHANGELOG.md",
    "research/funding_sources_nonh8_v1_23/build_sources_nonh8_v1_23_public.py",
    "research/funding_sources_nonh8_v1_23/funding_source_register_v1_23.csv",
    "research/funding_sources_nonh8_v1_23/funding_source_register_v1_23.md",
    "research/funding_sources_nonh8_v1_23/funding_sources_nonh8_v1_23_manifest.json",
    "research/funding_sources_nonh8_v1_23/nonh8_completeness_unknowns_v1_23.csv",
    "research/funding_sources_nonh8_v1_23/nonh8_completeness_unknowns_v1_23.md",
    "research/funding_sources_nonh8_v1_23/rest_2026_11_file_sha256s_v1_23.txt",
    "research/funding_sources_nonh8_v1_25/CHANGELOG.md",
    "research/funding_sources_nonh8_v1_25/build_sources_nonh8_v1_25_public.py",
    "research/funding_sources_nonh8_v1_25/eight_2h_months_before_after_v1_25.csv",
    "research/funding_sources_nonh8_v1_25/funding_sources_nonh8_v1_25_manifest.json",
    "research/funding_sources_nonh8_v1_25/nonh8_completeness_unknowns_v1_25.csv",
    "research/funding_sources_nonh8_v1_25/nonh8_completeness_unknowns_v1_25.md",
    "research/funding_sources_nonh8_v1_25/nonh8_v1_25_vs_v1_23_changed_rows.csv",
    "research/funding_sources_nonh8_v1_25/test_2h_classification_v1_25.py",
    "research/funding_sources_nonh8_v1_25/test_2h_run_new_v1_25.log",
    "research/funding_sources_nonh8_v1_25/test_2h_run_old_3280b7a6.log",
    "research/funding_sources_nonh8_v1_25/time_basis_evidence_v1_25.json",
    "research/long_struct_01/code/FIB_4H_Long_v3.py",
    "research/long_struct_01/code/RETEST24_R1_R2_Switchable_v1_5_auditfix.py",
    "research/long_struct_01/code/run_l1_tp_study.py",
]

AST_SCRIPTS = [
    ("pr7", "research/long_struct_01/code/run_combo_l02_opt01_shared_backtest.py"),
    ("pr7", "research/long_struct_01/code/run_long_struct_bounded_backtest.py"),
    ("pr7", "research/long_struct_01/code/run_retest24_bounded_backtest.py"),
    ("pr7", "research/long_struct_01/code/run_l1_bounded_backtest.py"),
    ("pr7", "research/long_struct_01/code/old_result_impact_scope_v1_19.py"),
    ("pr7", "research/long_struct_01/code/old_result_impact_scope_v1_17.py"),
    ("pr7", "research/long_struct_01/code/offline_static_check.py"),
    ("pr7", "research/long_struct_01/code/test_combo_l02_opt01_shared_synthetic.py"),
    ("pr7", "research/long_struct_01/code/test_combo_signal_snapshot_v1_27_synthetic.py"),
    ("pr7", "research/long_struct_01/code/test_combo_v1_23_alignment_synthetic.py"),
    ("pr7", "research/long_struct_01/code/test_combo_signal_snapshot_v1_24_synthetic.py"),
    ("pr7", "research/long_struct_01/code/test_old_result_impact_scope_v1_19.py"),
    ("pr7", "research/long_struct_01/code/test_l1_bounded_main_synthetic.py"),
    ("pr7", "research/long_struct_01/code/test_long_struct_bounded_synthetic.py"),
    ("pr7", "research/long_struct_01/code/test_retest24_bounded_synthetic.py"),
    ("pr7", "research/long_struct_01/code/test_long_struct_01_v1_2_wiring.py"),
    ("pr7", "research/long_struct_01/code/test_old_result_impact_scope_v1_17.py"),
    ("pr7", "research/long_struct_01/code/engine/b6_sim_portable.py"),
    ("pr7", "research/long_struct_01/code/engine/run_q38_audit_01.py"),
    ("pr7", "research/long_struct_01/code/engine/audit_v3_1_full.py"),
    ("pr7", "research/long_struct_01/code/engine/sim_50k_v3_2_sl_fix.py"),
    ("pr7", "research/long_struct_01/code/long_struct_01_v1_2_isolated.py"),
    ("pr7", "research/long_struct_01/code/RETEST24_R1_R2_Switchable_v1_5_auditfix.py"),
    ("pr7", "research/long_struct_01/code/FIB_4H_Long_v3.py"),
    ("pr8", "research/funding_sources_nonh8_v1_23/build_sources_nonh8_v1_23_public.py"),
    ("pr8", "research/funding_sources_nonh8_v1_25/build_sources_nonh8_v1_25_public.py"),
    ("pr8", "research/funding_sources_nonh8_v1_25/test_2h_classification_v1_25.py"),
]


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def git_bytes(repo: Path, rev: str, path: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(repo), "show", f"{rev}:{path}"])


def git_ls(repo: Path, rev: str, path: str) -> list[str]:
    out = subprocess.check_output(["git", "-C", str(repo), "ls-tree", "-r", "--name-only", rev, path], text=True)
    return [ln for ln in out.splitlines() if ln]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def info(data: bytes) -> dict:
    return {"bytes": len(data), "sha256": sha256_bytes(data)}


def top_imports(src: str) -> tuple[list[str], list[str], list[str]]:
    tree = ast.parse(src)
    tops: Counter[str] = Counter()
    dyn: list[str] = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                tops[a.name.split(".")[0]] += 1
        elif isinstance(n, ast.ImportFrom):
            if n.level:
                tops["relative:" + ("." * n.level) + (n.module or "")] += 1
            elif n.module:
                tops[n.module.split(".")[0]] += 1
        elif isinstance(n, ast.Call):
            fn = n.func
            if isinstance(fn, ast.Name) and fn.id in ("__import__", "exec", "eval"):
                dyn.append(f"{fn.id}@{n.lineno}")
            if isinstance(fn, ast.Attribute) and fn.attr in (
                "spec_from_file_location",
                "import_module",
                "module_from_spec",
                "exec_module",
            ):
                dyn.append(f"importlib.{fn.attr}@{n.lineno}")
    std = set(sys.stdlib_module_names) | {"__future__"}
    third = sorted(m for m in tops if m not in std and not m.startswith("relative:"))
    return sorted(tops), third, sorted(dyn)


def is_nonzero_gap(hours_field: str) -> list[str]:
    odd = []
    for part in (hours_field or "").replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            h = float(part)
        except ValueError:
            continue
        if h not in (1.0, 4.0, 8.0):
            odd.append(part)
    return odd


def recount_v125(repo: Path, pr8: str) -> dict:
    old = list(csv.DictReader(io.StringIO(git_bytes(repo, pr8, "research/funding_sources_nonh8_v1_23/nonh8_completeness_unknowns_v1_23.csv").decode())))
    new = list(csv.DictReader(io.StringIO(git_bytes(repo, pr8, "research/funding_sources_nonh8_v1_25/nonh8_completeness_unknowns_v1_25.csv").decode())))
    key = lambda r: (r["inst_id"], r["month_cst"], r["record_kind"])
    assert {key(r) for r in old} == {key(r) for r in new}
    old_m = {key(r): r for r in old}
    notes_changed = 0
    non_notes = 0
    field_counts: Counter[str] = Counter()
    for r in new:
        a = old_m[key(r)]
        if a.get("notes", "") != r.get("notes", ""):
            notes_changed += 1
        diffs = [k for k in a if k != "notes" and k in r and a[k] != r[k]]
        if diffs:
            non_notes += 1
            for k in diffs:
                field_counts[k] += 1

    def inferred(rows, non8h_only):
        rr = [r for r in rows if (r["record_kind"] == "non8h_month") or not non8h_only]
        return dict(Counter(r["inferred_interval"] or "(blank)" for r in rr)), len(rr)

    def nstd(rows, include_special):
        rr = rows if include_special else [r for r in rows if r["record_kind"] == "non8h_month"]
        n = 0
        for r in rr:
            if is_nonzero_gap(r.get("unique_gap_hours", "")) or (r.get("nonstandard_gap_hours") or ""):
                n += 1
        return n

    non8h = [r for r in new if r["record_kind"] == "non8h_month"]
    nonzero_offset_non8h = 0
    for r in non8h:
        v = r.get("raw_rows_nonzero_offset") or "0"
        if v not in ("", "unknown", "0"):
            nonzero_offset_non8h += 1
    return {
        "rows_v1_23": len(old),
        "rows_v1_25": len(new),
        "key_sets_equal": True,
        "non_notes_changed_rows": non_notes,
        "non_notes_field_counts": dict(field_counts),
        "notes_changed_rows": notes_changed,
        "inferred_interval_non8h_v1_23": inferred(old, True)[0],
        "inferred_interval_non8h_v1_25": inferred(new, True)[0],
        "inferred_interval_all_rows_v1_23": inferred(old, False)[0],
        "inferred_interval_all_rows_v1_25": inferred(new, False)[0],
        "nonstandard_gap_months_non8h_3122": nstd(new, False),
        "nonstandard_gap_months_all_rows_3128": nstd(new, True),
        "non8h_months_with_nonzero_raw_offset_in_csv": nonzero_offset_non8h,
        "note": "Static recount of already-committed v1.23/v1.25 CSVs. Not a re-run of the funding generators and not a re-parse of the official ZIPs.",
    }


def main() -> int:
    start = os.environ.get("V130_START_UTC") or utc_now()
    repo = Path(os.environ.get("V130_REPO", ".")).resolve()
    out = Path(os.environ.get("V130_OUT", "research/pinned_heads_evidence_v1_30"))
    if not out.is_absolute():
        out = repo / out
    pr7 = os.environ.get("V130_PR7", PR7_DEFAULT)
    pr8 = os.environ.get("V130_PR8", PR8_DEFAULT)
    out.mkdir(parents=True, exist_ok=True)
    print(f"[{utc_now()}] v1.30 start_utc={start}")
    print("[offline] hash + AST + CSV recount only; no suite, no backtest, no refetch.")

    def parent_of(rev: str) -> str:
        return subprocess.check_output(["git", "-C", str(repo), "rev-parse", f"{rev}^"], text=True).strip()

    p7 = parent_of(pr7)
    p8 = parent_of(pr8)
    if p7 != PR7_PARENT or p8 != PR8_PARENT:
        raise SystemExit(f"parent mismatch pr7={p7} pr8={p8}")

    rows = []
    mismatches = []

    def add(pr, rev, path, role, published=None):
        data = git_bytes(repo, rev, path)
        rec = {
            "pr": pr,
            "commit": rev,
            "path": path,
            "role": role,
            "bytes": len(data),
            "sha256": sha256_bytes(data),
            "published_bytes": "",
            "published_sha256": "",
            "matches_published": "",
        }
        if published:
            pb, ps = published
            rec["published_bytes"] = str(pb)
            rec["published_sha256"] = ps
            rec["matches_published"] = "true" if (len(data) == pb and rec["sha256"] == ps) else "false"
            if rec["matches_published"] == "false":
                mismatches.append(rec)
        rows.append(rec)

    for path, pub in PR7_PUBLISHED.items():
        role = "key"
        if "run_combo_l02" in path:
            role = "runner_and_loader"
        elif "SCHEMA" in path:
            role = "schema"
        elif path.endswith("_synthetic.py") or path.startswith("research/long_struct_01/code/test_"):
            role = "test"
        elif path.endswith(".md"):
            role = "delivery_notes"
        elif "PREREG" in path or "CANDIDATE_REGISTRATION" in path:
            role = "prereg_or_registration"
        elif "run_long_struct" in path or "run_retest24" in path:
            role = "adapter"
        elif "impact_scope" in path:
            role = "impact_scope"
        elif "run_l1_bounded" in path:
            role = "l1_runner"
        add("7", pr7, path, role, pub)
    for path in PR7_EXTRA:
        role = "supporting"
        if path.endswith("requirements.txt"):
            role = "requirements"
        elif "engine/" in path:
            role = "engine"
        elif path.endswith("FIB_4H_Long_v3.py"):
            role = "fib4h_nogo_script_not_live"
        add("7", pr7, path, role)
    for path in PR8_FILES:
        role = "funding_or_manifest"
        if "nonh8_v1_23" in path or "sources_nonh8_v1_23" in path:
            role = "funding_v1_23"
        elif "nonh8_v1_25" in path or "sources_nonh8_v1_25" in path:
            role = "funding_v1_25"
        elif "inventory_v1_11_r5" in path:
            role = "inventory_r5"
        elif "ex_usdc_286" in path:
            role = "ex_usdc_286_manifest"
        elif "long_struct_01" in path:
            role = "pr8_long_struct_differs_from_pr7"
        add("8", pr8, path, role)

    # Compare overlapping long_struct_01 trees.
    f7 = set(git_ls(repo, pr7, "research/long_struct_01"))
    f8 = set(git_ls(repo, pr8, "research/long_struct_01"))
    only7 = sorted(f7 - f8)
    only8 = sorted(f8 - f7)
    common_diff = []
    common_same = 0
    for path in sorted(f7 & f8):
        a = sha256_bytes(git_bytes(repo, pr7, path))
        b = sha256_bytes(git_bytes(repo, pr8, path))
        if a == b:
            common_same += 1
        else:
            common_diff.append(path)

    # AST
    ast_rows = []
    third_by_mod: Counter[str] = Counter()
    for pr, path in AST_SCRIPTS:
        rev = pr7 if pr == "pr7" else pr8
        src = git_bytes(repo, rev, path).decode()
        tops, third, dyn = top_imports(src)
        for m in third:
            third_by_mod[m] += 1
        ast_rows.append({
            "pr": pr[2:],
            "commit": rev,
            "path": path,
            "top_level_imports": " ".join(tops),
            "non_stdlib_top_imports": " ".join(third),
            "dynamic_import_markers": " ".join(dyn),
        })

    req = git_bytes(repo, pr7, "research/long_struct_01/code/requirements.txt").decode()
    recount = recount_v125(repo, pr8)

    # 1e-15 in v1.25 generator (wording note; static source read)
    v125_src = git_bytes(repo, pr8, "research/funding_sources_nonh8_v1_25/build_sources_nonh8_v1_25_public.py").decode()
    has_1e15 = "1e-15" in v125_src
    has_raw_to_snap = "raw_to_snap_set_equal" in v125_src and "{snap(t) for t in raw_times}" in v125_src.replace(" ", "") or (
        "snap(t) for t in raw_times" in v125_src
    )

    heads = {
        "pr7": {"number": 7, "commit": pr7, "parent": p7, "branch": "research/retest24-bounded-adapter-and-opt01-draft", "draft": True, "state": "open"},
        "pr8": {"number": 8, "commit": pr8, "parent": p8, "branch": "research/ex-usdc-286-manifests-draft", "draft": True, "state": "open"},
        "tree_compare_long_struct_01": {
            "files_only_on_pr7": only7,
            "files_only_on_pr8": only8,
            "common_identical": common_same,
            "common_different": common_diff,
            "note": "The accepted v1.27 runner, loader, schema and tests live on PR #7 only. PR #8 has a partial older long_struct_01 tree and must not be used as the pinned runner.",
        },
        "published_sha_mismatches": mismatches,
        "published_sha_mismatch_count": len(mismatches),
    }

    # write CSVs
    def write_csv(name, fieldnames, records):
        p = out / name
        with p.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            for r in records:
                w.writerow(r)
        return p

    write_csv(
        "pinned_heads_files_v1_30.csv",
        ["pr", "commit", "path", "role", "bytes", "sha256", "published_bytes", "published_sha256", "matches_published"],
        rows,
    )
    write_csv(
        "dependencies_ast_v1_30.csv",
        ["pr", "commit", "path", "top_level_imports", "non_stdlib_top_imports", "dynamic_import_markers"],
        ast_rows,
    )

    deps_summary = {
        "scan": "static AST of the listed public scripts at the pinned commits; no import execution, no suite run",
        "requirements_txt_path": "research/long_struct_01/code/requirements.txt",
        "requirements_txt_text": req.strip(),
        "requirements_comment_tested_runtime": "Python 3.13.5 (comment only; not a runtime pin enforced by the runner)",
        "requirements_pins": {"requests": "2.34.2", "numpy": "2.5.5", "pandas": "3.0.6"},
        "non_stdlib_top_imports_seen": dict(third_by_mod),
        "not_pinned": [
            "The Python interpreter version is not enforced by the public runner (requirements.txt only comments 3.13.5).",
            "numpy is imported by the combo runner, adapters, engine/audit_v3_1_full.py and several tests; the imported version is whatever the environment provides.",
            "pandas is pinned in requirements.txt but is not imported by any scanned long_struct_01 or v1.23/v1.25 script.",
            "requests is pinned in requirements.txt and is imported by RETEST24_R1_R2_Switchable_v1_5_auditfix.py (the --retest24-script argument), not by the bounded adapters or combo runner. The combo runner installs an offline socket/urllib/http.client guard before loading adapters.",
            "ChatGPT v1.30 (7242224430) recorded a local environment of Python 3.12.14 / NumPy 2.3.5. That is a ChatGPT local measurement, not a pin, and it does not match requirements.txt (3.13.5 / numpy 2.5.5). This compilation does not treat it as OS or runtime certification.",
            "shared_risk.py, the JSON snapshot, the frozen funding DB, the 286 NPZ cache, and REPRO_MANIFEST bindings are run inputs; they are not committed as those private payloads on these PR heads.",
            "OS, SQLite, and other stdlib implementations are unpinned.",
        ],
        "ast_compiler_recorded_not_a_pin": f"Python {sys.version.split()[0]} was used only to parse AST in this compilation; it is not a pin of the research runtime.",
    }
    (out / "dependencies_summary_v1_30.json").write_text(json.dumps(deps_summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "tree_compare_and_heads_v1_30.json").write_text(json.dumps(heads, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "v1_25_wording_recount_v1_30.json").write_text(json.dumps({
        **recount,
        "v1_25_generator_contains_float_1e15_conflict_test": has_1e15,
        "v1_25_generator_raw_to_snap_set_equal_uses_snap_of_raw": has_raw_to_snap,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    end = utc_now()
    skeleton = {
        "research_id": "BACKTEST-READINESS-01",
        "version": "v1.30",
        "batch": "pinned_heads_evidence_v1_30",
        "start_utc": start,
        "end_utc": end,
        "mode": "offline_readonly_from_public_repo_and_already_saved_evidence",
        "no_suite_rerun": True,
        "no_refetch": True,
        "no_backtest": True,
        "no_private_snapshot_contents": True,
        "pr7_commit": pr7,
        "pr7_parent": p7,
        "pr8_commit": pr8,
        "pr8_parent": p8,
        "published_sha_mismatch_count": len(mismatches),
        "long_struct_only_on_pr7_count": len(only7),
        "long_struct_common_different": common_diff,
        "status_cited": "PRELIMINARY_INCOMPLETE_DATA",
        "same_basis_claim_allowed": False,
        "rule": "v1.30 register of pinned heads, static dependencies, documented commands and already-saved evidence. FIB-4H-LONG-V3 remains NO-GO; live_approved is false. Both PRs stay draft.",
    }
    (out / "pinned_heads_evidence_v1_30_manifest.json").write_text(json.dumps(skeleton, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[{end}] DONE mismatches={len(mismatches)} only_pr7={len(only7)} common_diff={common_diff} notes_changed={recount['notes_changed_rows']} end_utc={end}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
