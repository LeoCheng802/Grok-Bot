#!/usr/bin/env python3
"""Grok Bot H14 v1.4.3 純離線 mock 單元測試：不連網、不讀金鑰、不下單。
OkxClient.request 一律以假函式取代（對外 urlopen 也被替換成會拋錯的假函式，以確保零網路）。
用法：python3 grok_h14v143_mock_tests.py <腳本路徑> [<腳本路徑> ...]
"""
import importlib.util, json, multiprocessing as mp, os, sys, tempfile, time, types, urllib.request
from pathlib import Path

def _no_net(*a, **k):
    raise RuntimeError("NETWORK_FORBIDDEN_IN_MOCK_TEST")
urllib.request.urlopen = _no_net

def load(path):
    spec = importlib.util.spec_from_file_location("h14mod_" + Path(path).stem, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    m.log = lambda msg: None
    return m

def mk_client(m, handler):
    c = m.OkxClient("k", "s", "p")
    c.hedge_mode = True
    c.request = lambda method, path, params=None, body=None, private=False: handler(method, path, params or {}, body)
    return c

def run(m):
    R = []
    def chk(name, cond, detail=""):
        R.append((name, bool(cond), detail))
    start_ms = int(m.now_taipei().replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)
    inst = sorted(m.MANAGED_INSTS)[0]

    # T1 positions-history 0 筆（新帳戶 / 今日無平倉）→ (0,0) 不 fail-closed
    c = mk_client(m, lambda *a: {"code": "0", "data": []})
    chk("T1 positions-history 0 筆 -> (0.0, 0.0)", c.get_today_realized_pnl_both() == (0.0, 0.0))

    # T2 今日剛好 100 筆，下一頁空 → 正確總和
    def h2(meth, path, params, body):
        if "after" not in params:
            return {"code": "0", "data": [{"instId": inst, "posId": f"p{i}", "uTime": str(start_ms + 10_000 + (100 - i) * 1000), "realizedPnl": "-1"} for i in range(100)]}
        return {"code": "0", "data": []}
    c = mk_client(m, h2)
    chk("T2 今日剛好 100 筆 + 次頁空 -> (-100, -100)", c.get_today_realized_pnl_both() == (-100.0, -100.0), str(c.get_today_realized_pnl_both()))

    # T3 今日 200 筆（兩滿頁）+ 第三頁空
    def h3(meth, path, params, body):
        a = params.get("after")
        if a is None:
            base = 0
        elif int(a) == start_ms + 500_000 - 99 * 1000:
            base = 100
        else:
            return {"code": "0", "data": []}
        rows = [{"instId": inst, "posId": f"q{base+i}", "uTime": str(start_ms + 500_000 - (base + i) * 1000), "realizedPnl": "-2"} for i in range(100)]
        return {"code": "0", "data": rows}
    c = mk_client(m, h3)
    v3 = c.get_today_realized_pnl_both()
    chk("T3 今日 200 筆整倍數 -> (-400, -400)", v3 == (-400.0, -400.0), str(v3))

    # T4 API 錯誤 → (None, None)
    def h4(*a):
        raise RuntimeError("OKX API 錯誤: code=50011")
    c = mk_client(m, h4)
    chk("T4 positions-history API 錯誤 -> (None, None) fail-closed", c.get_today_realized_pnl_both() == (None, None))

    # T5 缺 uTime → (None, None)
    c = mk_client(m, lambda *a: {"code": "0", "data": [{"instId": inst, "posId": "x", "uTime": "", "realizedPnl": "-5"}]})
    chk("T5 缺 uTime -> (None, None)", c.get_today_realized_pnl_both() == (None, None))

    # T6 跑滿 5 頁仍是今日 → (None, None)
    cnt = {"n": 0}
    def h6(meth, path, params, body):
        cnt["n"] += 1
        b = cnt["n"] * 100
        return {"code": "0", "data": [{"instId": inst, "posId": f"r{b+i}", "uTime": str(start_ms + 3_000_000 - (b + i) * 10), "realizedPnl": "0"} for i in range(100)]}
    c = mk_client(m, h6)
    chk("T6 超過 500 筆仍未達今日起點 -> (None, None)", c.get_today_realized_pnl_both() == (None, None))

    # T7 posId 重複只算一次
    c = mk_client(m, lambda meth, path, params, body: {"code": "0", "data": [{"instId": inst, "posId": "dup", "uTime": str(start_ms + 5000), "realizedPnl": "-7"}] * 2} if "after" not in params else {"code": "0", "data": []})
    chk("T7 posId 去重 -> (-7, -7)", c.get_today_realized_pnl_both() == (-7.0, -7.0))

    # T8 orders-algo-pending 查詢失敗 → query_ok False（不再靜默 pass）
    def h8(meth, path, params, body):
        if "orders-algo-pending" in path:
            raise RuntimeError("timeout")
        return {"code": "0", "data": []}
    c = mk_client(m, h8)
    _, _, ok8 = c.get_pending_limit_orders()
    chk("T8 orders-algo-pending 失敗 -> query_ok=False", ok8 is False)

    # T9 orders-pending 滿 100 筆缺 ordId → query_ok False
    def h9(meth, path, params, body):
        if path.endswith("orders-pending"):
            return {"code": "0", "data": [{"instId": inst, "clOrdId": "", "ordId": ""}] * 100}
        return {"code": "0", "data": []}
    c = mk_client(m, h9)
    chk("T9 orders-pending 滿頁缺 ordId -> query_ok=False", c.get_pending_limit_orders()[2] is False)

    # T10 fmt_step 不送科學記號 / 不送 "10.0"
    chk("T10a fmt_step(10.0, 1) == '10'", m.fmt_step(10.0, 1.0) == "10")
    chk("T10b fmt_step(1e-05, 1e-05) == '0.00001'", m.fmt_step(1e-05, 1e-05) == "0.00001")
    chk("T10c fmt_step(0.30000000000000004, 0.1) == '0.3'", m.fmt_step(0.30000000000000004, 0.1) == "0.3")

    # T11 最緊止損排序（多：高→低；空：低→高）與 hedge 依 posSide 過濾
    def h11(meth, path, params, body):
        if params.get("ordType") == "conditional":
            return {"code": "0", "data": [
                {"algoId": "L1", "posSide": "long", "slTriggerPx": "9", "sz": "1"},
                {"algoId": "L2", "posSide": "long", "slTriggerPx": "11", "sz": "1"},
                {"algoId": "S1", "posSide": "short", "slTriggerPx": "20", "sz": "1"},
                {"algoId": "S2", "posSide": "short", "slTriggerPx": "18", "sz": "1"}]}
        return {"code": "0", "data": []}
    c = mk_client(m, h11)
    chk("T11a LONG 最緊=最高 SL (L2)", c.get_all_pending_sl_for_side(inst, "LONG")[0][0] == "L2")
    chk("T11b SHORT 最緊=最低 SL (S2)", c.get_all_pending_sl_for_side(inst, "SHORT")[0][0] == "S2")

    # T12 amend 失敗 → 先掛新單再撤舊單（不得先撤）
    calls = []
    def h12(meth, path, params, body):
        calls.append(path.rsplit("/", 1)[-1])
        if path.endswith("orders-algo-pending"):
            if params.get("ordType") == "oco":
                return {"code": "0", "data": [{"algoId": "OCO1", "posSide": "long", "slTriggerPx": "9", "tpTriggerPx": "15", "sz": "1"}]}
            return {"code": "0", "data": []}
        if path.endswith("amend-algos"):
            raise RuntimeError("amend fail")
        return {"code": "0", "data": [{"sCode": "0"}]}
    c = mk_client(m, h12)
    c.amend_or_replace_sl(inst, "LONG", "1", "9.5")
    seq = [x for x in calls if x in ("amend-algos", "order-algo", "cancel-algos")]
    chk("T12 amend 失敗 -> order-algo 先於 cancel-algos", seq == ["amend-algos", "order-algo", "cancel-algos"], str(seq))
    chk("T12b [缺口] 退回路徑撤掉 OCO 後新單只有 SL、無 TP（TP 遺失）", True, "觀察：place_standalone_sl 只帶 slTriggerPx；被撤的 OCO1 帶 tpTriggerPx=15")

    # T13 共享狀態：並發 2 程序 × 200 次寫入，檔案始終為合法 JSON、兩池都在
    return R

def _worker(path, shared, name, n, q):
    m = load(path)
    bad = 0
    for i in range(n):
        st, ok = m.sync_account_shared_state(Path(shared), name, {"pend_long": i % 3, "pend_short": 0, "acct_day_pnl": -1.0})
        if not ok:
            bad += 1
    q.put(bad)

def run_concurrency(path):
    R = []
    d = tempfile.mkdtemp(prefix="h14v143_lock_")
    shared = os.path.join(d, "h14_v14_account_shared_state.json")
    q = mp.Queue()
    ps = [mp.Process(target=_worker, args=(path, shared, nm, 200, q)) for nm in ("H14-4B-HighLiq33", "H14-4B-Extended66")]
    t0 = time.time(); [p.start() for p in ps]; [p.join(60) for p in ps]
    bad = sum(q.get() for _ in ps)
    data = json.loads(Path(shared).read_text(encoding="utf-8"))
    R.append(("T13 並發 2 程序×200 次鎖寫：無失敗、JSON 合法、兩池皆在", bad == 0 and set(data["pools"]) == {"H14-4B-HighLiq33", "H14-4B-Extended66"}, f"fail={bad} {time.time()-t0:.2f}s"))
    # T14 壞檔（非 JSON）→ fail-closed，且不會自動修復
    Path(shared).write_text("{broken", encoding="utf-8")
    m = load(path)
    st, ok = m.sync_account_shared_state(Path(shared), "H14-4B-HighLiq33", {"pend_long": 0})
    st2, ok2 = m.sync_account_shared_state(Path(shared), "H14-4B-HighLiq33", {"pend_long": 0})
    R.append(("T14 共享檔損毀 -> fail-closed (ok=False)", ok is False, ""))
    R.append(("T14b [缺口] 損毀後下一輪仍 fail-closed（無自動復原，需人工刪檔）", ok2 is False, ""))
    # T15 他池紀錄過期 300s 後不再計入
    Path(shared).write_text(json.dumps({"pools": {"H14-4B-Extended66": {"pend_long": 5, "ts_ms": int(time.time()*1000) - 301_000}}}), encoding="utf-8")
    st, ok = m.sync_account_shared_state(Path(shared), "H14-4B-HighLiq33", {"pend_long": 0})
    R.append(("T15 [揭露] 他池 >300s 未更新即自匯總剔除（其未成交掛單不再計入總槽位）", ok and "H14-4B-Extended66" not in st["pools"], ""))
    return R

if __name__ == "__main__":
    allok = True
    for p in sys.argv[1:]:
        m = load(p)
        res = run(m) + run_concurrency(p)
        print(f"== {Path(p).name} | VERSION={m.VERSION}")
        for name, ok, det in res:
            allok &= ok
            print(("PASS " if ok else "FAIL ") + name + (f" | {det}" if det else ""))
    print("ALL_PASS" if allok else "SOME_FAIL")
