#!/usr/bin/env python3
"""Grok Bot H14 v1.4.4 純離線 mock 單元測試：不連網、不讀金鑰、不下單。
包含：(1) 沿用 v1.4.3 回歸測試套件（grok_h14v143_mock_tests.py）；(2) v1.4.4 新增修補與 3 項中度缺口測試。
用法：python3 grok_h14v144_mock_tests.py <腳本路徑> [<腳本路徑> ...]
"""
import json, os, sys, tempfile, time, urllib.request
from datetime import timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grok_h14v143_mock_tests as base  # 內含 urlopen 斷網

def run_new(m):
    R = []
    def chk(name, cond, detail=""):
        R.append((name, bool(cond), detail))
    logs = []
    m.log = lambda msg: logs.append(str(msg))
    td = Path(tempfile.mkdtemp())
    today = m.now_taipei().strftime("%Y-%m-%d")
    yday = (m.now_taipei() - timedelta(days=1)).strftime("%Y-%m-%d")
    now_ms = int(time.time() * 1000)

    # N1 缺 pools 鍵 fail-closed
    for i, raw in enumerate(["{}", '{"pools": []}', "[]", "{bad json"]):
        p = td / f"n1_{i}.json"; p.write_text(raw, encoding="utf-8")
        st, ok = m.sync_account_shared_state(p, "A", {"pend_long": 0})
        chk(f"N1.{i} 共享檔內容 {raw!r} -> (None, False) fail-closed", st is None and ok is False)
    p = td / "n1_empty.json"; p.write_text("", encoding="utf-8")
    st, ok = m.sync_account_shared_state(p, "A", {"pend_long": 0})
    chk("N1.e 空檔（首次）-> 正常初始化", ok is True and "A" in st["pools"])
    p = td / "n1_none.json"
    st, ok = m.sync_account_shared_state(p, "A", {"pend_long": 0})
    chk("N1.f 檔不存在（首次）-> 正常初始化", ok is True and "A" in st["pools"])

    # N2 寫入 day_tw、回傳 day_tw
    p = td / "n2.json"
    st, ok = m.sync_account_shared_state(p, "A", {"pend_long": 1, "acct_halted": False})
    disk = json.loads(p.read_text(encoding="utf-8"))
    chk("N2 自池寫入 day_tw=台北今日、回傳 day_tw", ok and disk["pools"]["A"]["day_tw"] == today and st["day_tw"] == today)

    # N3 同日他池逾時告警；前日逾時不告警；逾時者皆不計入 active
    p = td / "n3.json"
    p.write_text(json.dumps({"pools": {
        "B": {"pend_long": 2, "day_tw": today, "ts_ms": now_ms - 400_000},
        "C": {"pend_long": 3, "day_tw": yday, "ts_ms": now_ms - 400_000},
    }}), encoding="utf-8")
    logs.clear()
    st, ok = m.sync_account_shared_state(p, "A", {"pend_long": 0})
    warn = [l for l in logs if "同日他池逾時" in l]
    chk("N3.a 同日他池逾時 300 秒 -> 告警", len(warn) == 1 and "B(" in warn[0] and "C(" not in warn[0], str(warn))
    chk("N3.b 逾時他池（B、C）不計入 active_pools", ok and set(st["pools"]) == {"A"})

    # N4 跨日：他池 ts 新鮮但 day_tw 為前日且 acct_halted=True -> 仍回傳（交由 run_loop 依 day_tw 過濾）
    p = td / "n4.json"
    p.write_text(json.dumps({"pools": {"B": {"pend_long": 0, "day_tw": yday, "acct_halted": True, "acct_day_pnl": -999, "ts_ms": now_ms - 10_000}}}), encoding="utf-8")
    st, ok = m.sync_account_shared_state(p, "A", {"pend_long": 0})
    b = st["pools"].get("B", {})
    inherit = (b.get("day_tw") == st["day_tw"]) and (bool(b.get("acct_halted")) or b.get("acct_day_pnl") is None)
    chk("N4 前日他池熔斷依 run_loop 同日條件不被繼承（條件式逐字取自原碼）", ok and not inherit)

    # N5 TOCTOU：送單前重讀不做原子保留 -> 兩池交錯仍可同時通過最後一格
    p = td / "n5.json"
    acct_max_slots, acct_pos = 6, 5  # 帳戶已有 5 倉，只剩 1 格
    def recheck(name):
        st, ok = m.sync_account_shared_state(p, name, {"pend_long": 0, "pend_short": 0})
        o = sum(int(v.get("pend_long") or 0) + int(v.get("pend_short") or 0) for k, v in st["pools"].items() if k != name)
        return (acct_pos + 0 + o) < acct_max_slots  # 同 v1.4.4 送單前攔截條件
    a_pass = recheck("A"); b_pass = recheck("B")          # 兩池同時重讀（各自網路下單前）
    m.sync_account_shared_state(p, "A", {"pend_long": 1, "pend_short": 0})  # A 下單後回寫
    m.sync_account_shared_state(p, "B", {"pend_long": 1, "pend_short": 0})  # B 下單後回寫
    tot = acct_pos + sum(int(v.get("pend_long") or 0) for v in json.loads(p.read_text())["pools"].values())
    chk("N5 [缺口仍在] 兩池交錯重讀皆通過 -> 帳戶總槽位 7/6 超額（重讀與回寫之間未持鎖保留）", a_pass and b_pass and tot == 7, f"A={a_pass} B={b_pass} total={tot}")

    # N6 改單失敗退回補掛止損：新單只有 SL、舊（含 TP 的附掛）單被撤 -> TP 遺失
    sent, canceled = [], []
    def h(method, path, params, body):
        if "amend-algos" in path:
            raise RuntimeError("mock amend fail")
        if path.endswith("/order-algo"):
            sent.append(body); return {"code": "0", "data": [{}]}
        return {"code": "0", "data": []}
    c = base.mk_client(m, h)
    c.get_all_pending_sl_for_side = lambda iid, ps: [("ALGO_SL_TP", 90.0, 1.0)]
    c.cancel_algo = lambda iid, aid: canceled.append(aid)
    c.amend_or_replace_sl("X-USDT-SWAP", "LONG", "1", "91")
    lost_tp = len(sent) == 1 and "tpTriggerPx" not in sent[0] and canceled == ["ALGO_SL_TP"]
    chk("N6 [缺口仍在] 改單失敗 fallback 只補 SL 並撤舊單（舊單若附 TP 則 TP 遺失）", lost_tp, json.dumps(sent))

    # N7 dry-run 與實盤共用共享檔（靜態）
    src = Path(m.__file__).read_text(encoding="utf-8")
    same_path = 'Path(__file__).with_name("h14_v14_account_shared_state.json")' in src
    ungated = "shared_state, shared_ok = sync_account_shared_state(shared_path, ORCH_NAME, shared_payload)\n            if not shared_ok and mode in" in src
    chk("N7 [缺口仍在] 預設共享檔路徑與 mode 無關，且每輪同步不分 mode 皆寫入同一池鍵", same_path and ungated)
    return R

def main(paths):
    allok = True
    for pth in paths:
        m = base.load(pth)
        print("==", Path(pth).name)
        try:
            Rb = base.run(m)
        except Exception as e:
            Rb = [("v1.4.3 回歸套件執行例外", False, repr(e))]
        Rn = run_new(m)
        for tag, R in (("REG", Rb), ("NEW", Rn)):
            for name, ok, d in R:
                print(f"[{tag}] {'PASS' if ok else 'FAIL'} {name}" + (f" | {d}" if (d and not ok) else ""))
        nb = sum(ok for _, ok, _ in Rb); nn = sum(ok for _, ok, _ in Rn)
        print(f"SUMMARY {Path(pth).name}: REG {nb}/{len(Rb)}  NEW {nn}/{len(Rn)}")
        try:
            cr = base.run_concurrency(pth)
            print("CONCURRENCY", cr)
        except Exception as e:
            print("CONCURRENCY_ERR", repr(e))
if __name__ == "__main__":
    main(sys.argv[1:])
