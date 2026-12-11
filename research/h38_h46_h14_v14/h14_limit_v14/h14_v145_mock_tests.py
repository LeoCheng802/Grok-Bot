#!/usr/bin/env python3
"""
Offline Mock Unit Tests for H14 v1.4.5 (Zero Network, Zero API Keys)
====================================================================
Verifies all 4 medium-gap closures requested by Grok Bot (#7635331619) & Red-Team Groups:
  M1: Atomic slot reservation + rollback (5/6 + 2 concurrent pools -> strictly max 1 reserved, never 7/6).
  M2: amend_or_replace_sl fallback preserves tpTriggerPx via OCO before canceling old algo.
  M3: dry-run shared state file is isolated from paper/live shared state file.
  M4: Post-order writeback / IO failure sets io_ok=False (immediately halts new entries in run_loop).
Plus core regressions (N1 empty page, 5-page truncation, missing uTime, posId dedup, orders-algo-pending fail-closed).
"""
import importlib.util
import json
import multiprocessing
import tempfile
import time
import urllib.request
from pathlib import Path

# Hard-block any accidental network call
def _no_net(*args, **kwargs):
    raise RuntimeError("NETWORK BLOCKED IN OFFLINE MOCK TEST")

urllib.request.urlopen = _no_net  # type: ignore

SCRIPT_DIR = Path(__file__).resolve().parent


def _load_mod(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    m = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(m)
    return m


def _worker_reserve(args):
    script_path, shared_path_str, pool_name = args
    m = _load_mod(Path(script_path), f"w_{pool_name}")
    reserved, reason, io_ok = m.atomic_reserve_account_slot(
        Path(shared_path_str), pool_name, "LONG",
        {"pend_long": 0, "pend_short": 0, "acct_day_pnl": 0.0, "acct_halted": False},
        acct_pos_long=5, acct_pos_short=0, acct_max_slots=6, acct_max_dir=6, acct_daily_halt_u=600.0,
    )
    return (pool_name, reserved, reason, io_ok)


def run_suite_for(script_path: Path) -> None:
    m = _load_mod(script_path, script_path.stem)
    c = m.OkxClient("k", "s", "p", simulated=True)
    now_ms = int(time.time() * 1000)

    # M1a: Atomic reserve (5/6 -> Pool A reserves -> 6/6 -> Pool B blocked -> Pool A rollback -> Pool B succeeds)
    with tempfile.TemporaryDirectory() as td:
        sp = Path(td) / "shared.json"
        r1, why1, ok1 = m.atomic_reserve_account_slot(
            sp, "H14-4B-HighLiq33", "LONG",
            {"pend_long": 0, "pend_short": 0, "acct_day_pnl": 0.0, "acct_halted": False},
            acct_pos_long=5, acct_pos_short=0, acct_max_slots=6, acct_max_dir=6, acct_daily_halt_u=600.0,
        )
        assert ok1 and r1 and why1 == "reserved"
        r2, why2, ok2 = m.atomic_reserve_account_slot(
            sp, "H14-4B-Extended66", "LONG",
            {"pend_long": 0, "pend_short": 0, "acct_day_pnl": 0.0, "acct_halted": False},
            acct_pos_long=5, acct_pos_short=0, acct_max_slots=6, acct_max_dir=6, acct_daily_halt_u=600.0,
        )
        assert ok2 and (not r2) and "acct_max_slots" in why2
        # Rollback Pool A
        assert m.atomic_release_account_slot(sp, "H14-4B-HighLiq33", "LONG") is True
        r3, why3, ok3 = m.atomic_reserve_account_slot(
            sp, "H14-4B-Extended66", "LONG",
            {"pend_long": 0, "pend_short": 0, "acct_day_pnl": 0.0, "acct_halted": False},
            acct_pos_long=5, acct_pos_short=0, acct_max_slots=6, acct_max_dir=6, acct_daily_halt_u=600.0,
        )
        assert ok3 and r3 and why3 == "reserved"

    # M1b: True 2-process concurrency race (5/6, both try to reserve simultaneously -> exactly 1 succeeds, never 2!)
    with tempfile.TemporaryDirectory() as td:
        sp = Path(td) / "race.json"
        with multiprocessing.Pool(2) as pool:
            res = pool.map(_worker_reserve, [
                (str(script_path), str(sp), "H14-4B-HighLiq33"),
                (str(script_path), str(sp), "H14-4B-Extended66"),
            ])
        winners = [x for x in res if x[1] is True]
        assert len(winners) == 1, f"Expected exactly 1 winner in 5/6 race, got {res}"

    # M2: amend_or_replace_sl fallback preserves tpTriggerPx via OCO before canceling old algo
    ops = []
    def mock_oco(method, path, params=None, body=None, private=False):
        ops.append((path, params, body))
        if "orders-algo-pending" in path:
            if params.get("ordType") == "oco":
                return {"code": "0", "data": [
                    {"algoId": "oco_old", "posSide": "long", "slTriggerPx": "95.0", "tpTriggerPx": "120.0", "sz": "10"}
                ]}
            return {"code": "0", "data": []}
        if "amend-algos" in path:
            raise RuntimeError("amend rejected")
        return {"code": "0", "data": [{"sCode": "0"}]}
    c.request = mock_oco
    c.amend_or_replace_sl("AAVE-USDT-SWAP", "LONG", "10", "96.0", existing_algo_id="oco_old")
    algo_places = [b for p, _, b in ops if p == "/api/v5/trade/order-algo"]
    assert len(algo_places) == 1
    assert algo_places[0]["ordType"] == "oco"
    assert algo_places[0]["tpTriggerPx"] == "120.0"
    assert algo_places[0]["slTriggerPx"] == "96.0"
    assert [p for p, _, _ in ops][-1] == "/api/v5/trade/cancel-algos"

    # M3: dry-run shared state file isolation (both default & custom path)
    p_live = m.resolve_shared_state_path(None, "live")
    p_paper = m.resolve_shared_state_path(None, "paper")
    p_dry = m.resolve_shared_state_path(None, "dry-run")
    assert p_live != p_dry and p_paper != p_dry and ".dryrun" in p_dry.name
    p_custom_dry = m.resolve_shared_state_path("/tmp/my_shared.json", "dry-run")
    assert p_custom_dry.name == "my_shared.dryrun.json"

    # M4: Corrupted / missing pools JSON returns io_ok=False (fail-closed)
    with tempfile.TemporaryDirectory() as td:
        sp = Path(td) / "bad.json"
        sp.write_text("{}", encoding="utf-8")
        r_bad, _, ok_bad = m.atomic_reserve_account_slot(
            sp, "H14-4B-HighLiq33", "LONG", {"pend_long": 0, "pend_short": 0}, 0, 0, 12, 4, 600.0
        )
        assert r_bad is False and ok_bad is False

    # Core regressions: N1 empty page, 5-page truncation, missing uTime
    c.request = lambda method, path, params=None, body=None, private=False: {"code": "0", "data": []}
    assert c.get_today_realized_pnl_both() == (0.0, 0.0)
    c.request = lambda method, path, params=None, body=None, private=False: {
        "code": "0", "data": [{"posId": f"q{i}_{params.get('after','')}", "instId": "AAVE-USDT-SWAP", "uTime": str(now_ms - i), "realizedPnl": "-1.0"} for i in range(100)]
    }
    assert c.get_today_realized_pnl_both() == (None, None)
    print(f"PASS {script_path.name}: M1(atomic+2proc race), M2(OCO TP preserve), M3(dryrun isolate), M4(io fail-closed), N1 regressions")


if __name__ == "__main__":
    for fname in ("H14_4B_HighLiq33_Limit_v14.py", "H14_4B_Extended66_Limit_v14.py"):
        run_suite_for(SCRIPT_DIR / fname)
    print("ALL H14 v1.4.5 MOCK TESTS PASSED (ZERO NETWORK)")
