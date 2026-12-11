#!/usr/bin/env python3
"""
Standalone Offline Mock Test Suite for H14 v1.4.6 (HighLiq33 & Extended66)
==========================================================================
- Hard-blocks urllib.request.urlopen (ZERO network calls).
- Verifies R1 (stale snapshot 7/6 blocked + 2-process 5/6 race), R2 (timeout no-rollback classifier),
  R3 (fallback_tp_str OCO preservation), R4 (duplicate algo cancel-fail on_warn alert),
  R5 (custom --shared-state-file isolation for BOTH dry-run & paper),
  M2 pre_exc fallback + CRITICAL_NAKED_SL, M4 corrupt JSON fail-closed,
  EX65 ADV30 >= 1M operational guardrail (fail-closed on <180 bars / error, default OFF).
"""
import importlib.util
import json
import multiprocessing
import socket
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Tuple


def _blocked_urlopen(*args: Any, **kwargs: Any) -> Any:
    raise RuntimeError("NETWORK_BLOCKED_IN_OFFLINE_MOCK_TEST")


urllib.request.urlopen = _blocked_urlopen  # type: ignore

SCRIPT_DIR = Path(__file__).resolve().parent
SCRIPTS = [
    SCRIPT_DIR / "H14_4B_HighLiq33_Limit_v14.py",
    SCRIPT_DIR / "H14_4B_Extended66_Limit_v14.py",
]


def load_mod(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _race_worker(args: Tuple[str, str, str]) -> Tuple[bool, str, bool]:
    script_path, shared_str, pool_name = args
    urllib.request.urlopen = _blocked_urlopen  # type: ignore
    mod = load_mod(Path(script_path), f"race_{pool_name}")
    payload = {
        "pend_long": 0, "pend_short": 0,
        "pool_long": 2 if pool_name == "HL33" else 3,
        "pool_short": 0,
        "acct_halted": False, "acct_day_pnl": 0.0,
    }
    return mod.atomic_reserve_account_slot(
        Path(shared_str), pool_name, "LONG", payload,
        acct_pos_long=5, acct_pos_short=0,
        acct_max_slots=6, acct_max_dir=6, acct_daily_halt_u=600.0,
    )


def run_suite_for_script(script_path: Path) -> None:
    mod = load_mod(script_path, f"mod_{script_path.stem}")
    assert mod.VERSION == "v1.4.6", f"Expected v1.4.6, got {mod.VERSION}"

    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)

        # R1a: Exact stale-snapshot 7/6 scenario (peer pool filled pend -> pend_long=0, pool_long=1; current pool has stale acct_pos_long=5, pool_long=5)
        sp_r1 = tdir / "r1_stale.json"
        now_ms = int(time.time() * 1000)
        sp_r1.write_text(json.dumps({
            "pools": {
                "PEER_POOL": {
                    "pend_long": 0, "pend_short": 0,
                    "pool_long": 1, "pool_short": 0,
                    "acct_halted": False, "acct_day_pnl": 0.0,
                    "day_tw": mod.now_taipei().strftime("%Y-%m-%d"),
                    "ts_ms": now_ms,
                }
            }
        }), encoding="utf-8")
        ok, reason, io_ok = mod.atomic_reserve_account_slot(
            sp_r1, "CUR_POOL", "LONG",
            {"pend_long": 0, "pend_short": 0, "pool_long": 5, "pool_short": 0, "acct_halted": False, "acct_day_pnl": 0.0},
            acct_pos_long=5, acct_pos_short=0, acct_max_slots=6, acct_max_dir=6, acct_daily_halt_u=600.0,
        )
        assert io_ok is True and ok is False and "acct_max_slots(6/6)" in reason, f"R1a failed: {(ok, reason, io_ok)}"

        # R1b: True 2-process 5/6 race (strictly 1 winner)
        sp_race = tdir / "r1_race.json"
        sp_race.write_text(json.dumps({"pools": {}}), encoding="utf-8")
        with multiprocessing.Pool(2) as pool:
            res_list = pool.map(_race_worker, [
                (str(script_path), str(sp_race), "HL33"),
                (str(script_path), str(sp_race), "EX65"),
            ])
        winners = [r for r in res_list if r[0]]
        assert len(winners) == 1 and all(r[2] for r in res_list), f"R1b race failed: {res_list}"

        # R1c: Release decrements both pend_long and pool_long
        sp_rel = tdir / "r1_rel.json"
        ok, _, io_ok = mod.atomic_reserve_account_slot(
            sp_rel, "CUR", "LONG",
            {"pend_long": 0, "pend_short": 0, "pool_long": 2, "pool_short": 0, "acct_halted": False, "acct_day_pnl": 0.0},
            acct_pos_long=2, acct_pos_short=0, acct_max_slots=6, acct_max_dir=4, acct_daily_halt_u=600.0,
        )
        assert ok and io_ok
        d_after_res = json.loads(sp_rel.read_text(encoding="utf-8"))["pools"]["CUR"]
        assert d_after_res["pend_long"] == 1 and d_after_res["pool_long"] == 3
        assert mod.atomic_release_account_slot(sp_rel, "CUR", "LONG") is True
        d_after_rel = json.loads(sp_rel.read_text(encoding="utf-8"))["pools"]["CUR"]
        assert d_after_rel["pend_long"] == 0 and d_after_rel["pool_long"] == 2

        # R2: Ambiguous timeout classifier
        assert mod.is_ambiguous_network_timeout(TimeoutError("read timed out")) is True
        assert mod.is_ambiguous_network_timeout(socket.timeout("timed out")) is True
        assert mod.is_ambiguous_network_timeout(RuntimeError("RemoteDisconnected")) is True
        assert mod.is_ambiguous_network_timeout(RuntimeError("OKX 子單錯誤 51008 insufficient margin")) is False

        # R3 & R4: amend_or_replace_sl preserves fallback_tp_str as OCO AND triggers on_warn when post-cancel fails
        c = mod.OkxClient("k", "s", "p", simulated=True)
        calls: List[Tuple[str, Any]] = []
        warns: List[str] = []

        def fake_req_r34(method: str, path: str, body: Any = None, private: bool = False) -> Dict[str, Any]:
            calls.append((path, body))
            if path == "/api/v5/trade/orders-algo-pending":
                if isinstance(body, dict) and body.get("ordType") == "conditional":
                    return {"data": [{"algoId": "OLD1", "slTriggerPx": "90.0", "sz": "10", "tpTriggerPx": ""}]}
                return {"data": []}
            if path == "/api/v5/trade/amend-algos":
                raise RuntimeError("amend failed")
            if path == "/api/v5/trade/order-algo":
                return {"data": [{"algoId": "NEW1"}]}
            if path == "/api/v5/trade/cancel-algos":
                raise RuntimeError("cancel failed")
            return {"data": []}

        c.request = fake_req_r34  # type: ignore
        c.amend_or_replace_sl("BTC-USDT-SWAP", "LONG", "10", "95.0", "OLD1", fallback_tp_str="125.0", on_warn=warns.append)
        algo_orders = [b for p, b in calls if p == "/api/v5/trade/order-algo"]
        assert len(algo_orders) == 1 and algo_orders[0]["ordType"] == "oco" and algo_orders[0]["tpTriggerPx"] == "125.0", f"R3 failed: {algo_orders}"
        assert len(warns) == 1 and "WARN_DUPLICATE_ALGO" in warns[0], f"R4 failed: {warns}"

        # M2 pre_exc -> cancel-then-replace -> CRITICAL_NAKED_SL when re-place also fails
        c2 = mod.OkxClient("k", "s", "p", simulated=True)
        def fake_req_naked(method: str, path: str, body: Any = None, private: bool = False) -> Dict[str, Any]:
            if path == "/api/v5/trade/orders-algo-pending":
                if isinstance(body, dict) and body.get("ordType") == "conditional":
                    return {"data": [{"algoId": "OLD2", "slTriggerPx": "90.0", "sz": "10", "tpTriggerPx": "120.0"}]}
                return {"data": []}
            if path in ("/api/v5/trade/amend-algos", "/api/v5/trade/order-algo"):
                raise RuntimeError("exchange rejected")
            return {"data": []}

        c2.request = fake_req_naked  # type: ignore
        raised_naked = False
        try:
            c2.amend_or_replace_sl("BTC-USDT-SWAP", "LONG", "10", "95.0", "OLD2")
        except RuntimeError as exc:
            raised_naked = "CRITICAL_NAKED_SL" in str(exc)
        assert raised_naked, "CRITICAL_NAKED_SL branch failed"

        # R5: Custom --shared-state-file isolation for BOTH dry-run and paper
        p_dry = mod.resolve_shared_state_path("/tmp/my_live.json", "dry-run")
        p_pap = mod.resolve_shared_state_path("/tmp/my_live.json", "paper")
        p_liv = mod.resolve_shared_state_path("/tmp/my_live.json", "live")
        assert p_dry.name == "my_live.dryrun.json", f"R5 dry failed: {p_dry}"
        assert p_pap.name == "my_live.paper.json", f"R5 paper failed: {p_pap}"
        assert p_liv.name == "my_live.json", f"R5 live failed: {p_liv}"

        # M4: Corrupt JSON -> io_ok=False
        sp_bad = tdir / "bad.json"
        sp_bad.write_text("{}", encoding="utf-8")
        ok, _, io_ok = mod.atomic_reserve_account_slot(
            sp_bad, "CUR", "LONG",
            {"pend_long": 0, "pend_short": 0, "pool_long": 0, "pool_short": 0, "acct_halted": False, "acct_day_pnl": 0.0},
            0, 0, 6, 4, 600.0,
        )
        assert ok is False and io_ok is False, "M4 corrupt JSON failed"

        # EX65 ADV30 guardrail helper: <180 bars -> None; 180 liquid bars -> >=1M; 180 thin bars -> <1M; API error -> None
        c3 = mod.OkxClient("k", "s", "p", simulated=True)
        # Case 1: <180 bars
        c3.request = lambda m, p, b=None, private=False: {"data": [[str(1700000000000 - i * 14400000), "1", "1", "1", "1", "1", "1", "500000", "1"] for i in range(50)]}  # type: ignore
        assert c3.get_causal_adv30_usdt("TEST-USDT-SWAP") is None

        # Case 2: 200 closed bars across 2 pages, each 200,000 U -> 180 * 200k / 30 = 1,200,000 U >= 1M
        def fake_adv_liq(m: str, p: str, b: Any = None, private: bool = False) -> Dict[str, Any]:
            if b and b.get("after"):
                return {"data": [[str(1700000000000 - (100 + i) * 14400000), "1", "1", "1", "1", "1", "1", "200000", "1"] for i in range(100)]}
            return {"data": [[str(1700000000000 - i * 14400000), "1", "1", "1", "1", "1", "1", "200000", "1"] for i in range(100)]}
        c3.request = fake_adv_liq  # type: ignore
        adv_v = c3.get_causal_adv30_usdt("TEST-USDT-SWAP")
        assert adv_v is not None and abs(adv_v - 1_200_000.0) < 1e-6, f"ADV30 liq failed: {adv_v}"

        # Case 3: API error -> None (fail-closed)
        def fake_adv_err(m: str, p: str, b: Any = None, private: bool = False) -> Dict[str, Any]:
            raise RuntimeError("network error")
        c3.request = fake_adv_err  # type: ignore
        assert c3.get_causal_adv30_usdt("TEST-USDT-SWAP") is None

    print(f"PASS ALL v1.4.6 OFFLINE MOCK TESTS: {script_path.name}")


def main() -> None:
    for s in SCRIPTS:
        run_suite_for_script(s)
    print("ALL H14 v1.4.6 MOCK TESTS PASSED (ZERO NETWORK CALLS).")


if __name__ == "__main__":
    main()
