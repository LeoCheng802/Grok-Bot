#!/usr/bin/env python3
"""Grok Bot H14 v1.4.5 純離線對抗性 mock 測試：不連網、不讀金鑰、不下單。
(1) 沿用 v1.4.3 回歸套件（grok_h14v143_mock_tests.run）；(2) v1.4.5 四項修補 M1–M4 的關閉驗證與殘留邊界。
標記 [殘留] 的項目：PASS 代表「已重現該殘留風險」，屬我方提報的低／中度殘留，不是修補失敗。
用法：python3 grok_h14v145_mock_tests.py <腳本路徑> [<腳本路徑> ...]
"""
import json, os, sys, tempfile, time, multiprocessing
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grok_h14v143_mock_tests as base  # 內含 urlopen 斷網

PAY = {"pend_long": 0, "pend_short": 0, "acct_day_pnl": 0.0, "acct_halted": False}

def _race_worker(args):
    path, sp, name, barrier_t = args
    m = base.load(path)
    while time.time() < barrier_t:
        time.sleep(0.0005)
    ok, why, io = m.atomic_reserve_account_slot(Path(sp), name, "LONG", dict(PAY), 5, 0, 6, 6, 600.0)
    return (name, ok, why, io)

def run_new(m, path):
    R = []
    def chk(name, cond, detail=""):
        R.append((name, bool(cond), detail))
    logs = []
    m.log = lambda msg: logs.append(str(msg))
    td = Path(tempfile.mkdtemp())
    now_ms = int(time.time() * 1000)
    today = m.now_taipei().strftime("%Y-%m-%d")
    res = lambda sp, name, d="LONG", pl=5, ps=0, mx=6, md=6: m.atomic_reserve_account_slot(sp, name, d, dict(PAY), pl, ps, mx, md, 600.0)

    # ---- M1 原子預佔 ----
    sp = td / "a2.json"
    a = res(sp, "A"); b = res(sp, "B")
    tot = 5 + sum(int(v.get("pend_long") or 0) for v in json.loads(sp.read_text())["pools"].values())
    chk("M1.a v1.4.4 N5 交錯情境重放：A 預佔成功、B 被攔、帳戶 6/6 不超額", a[0] and not b[0] and "acct_max_slots" in b[1] and tot == 6, f"{a} {b} tot={tot}")
    # 多程序同時搶最後 1 格（20 回合 × 8 程序）
    bad = []
    with multiprocessing.get_context("fork").Pool(8) as pool:
        for rd in range(20):
            spr = td / f"race_{rd}.json"
            t0 = time.time() + 0.3
            out = pool.map(_race_worker, [(path, str(spr), f"P{i}", t0) for i in range(8)])
            w = [x for x in out if x[1]]
            if len(w) != 1 or not all(x[3] for x in out):
                bad.append((rd, out))
    chk("M1.b 8 程序同時搶 5/6 最後 1 格 × 20 回合：每回合恰 1 勝、0 IO 失敗", not bad, str(bad[:2]))
    # 回滾
    sp = td / "a3.json"
    res(sp, "A")
    r1 = m.atomic_release_account_slot(sp, "A", "LONG")
    r2 = m.atomic_release_account_slot(sp, "A", "LONG")
    pl = json.loads(sp.read_text())["pools"]["A"]["pend_long"]
    chk("M1.c 下單失敗回滾 pend-1，重複回滾不變負數", r1 and r2 and pl == 0, f"pend_long={pl}")
    b2 = res(sp, "B")
    chk("M1.d 回滾後他池可取得該格", b2[0])
    sp = td / "a3b.json"; sp.write_text("{bad", encoding="utf-8")
    chk("M1.e 共享檔損毀時回滾回傳 False（呼叫端設 new_entry_blocked）", m.atomic_release_account_slot(sp, "A", "LONG") is False)
    # crash 殘留預佔：300 秒內保守佔格；逾時後他池忽略
    sp = td / "a4.json"
    sp.write_text(json.dumps({"pools": {"A": {"pend_long": 1, "day_tw": today, "ts_ms": now_ms - 10_000}}}), encoding="utf-8")
    in_ttl = res(sp, "B")
    sp.write_text(json.dumps({"pools": {"A": {"pend_long": 1, "day_tw": today, "ts_ms": now_ms - 301_000}}}), encoding="utf-8")
    after_ttl = res(sp, "B")
    chk("M1.f crash 殘留預佔：300 秒內他池保守攔截，逾 300 秒自動失效（無逐筆 pending_reservations TTL，為池級 ts_ms）", (not in_ttl[0]) and after_ttl[0], f"{in_ttl} {after_ttl}")
    src = Path(m.__file__).read_text(encoding="utf-8")
    chk("M1.g [與 Gemini 自述不符] 原碼無 pending_reservations 結構，預佔為池級 pend_long/pend_short 計數", "pending_reservations" not in src)
    # [殘留] 他池掛單成交、已回寫 pend-1，但本池持倉快照取自本輪開頭（尚未含該成交）
    sp = td / "a5.json"
    sp.write_text(json.dumps({"pools": {"B": {"pend_long": 0, "day_tw": today, "ts_ms": now_ms - 1_000, "pool_long": 1, "acct_day_pnl": 0.0}}}), encoding="utf-8")
    stale = res(sp, "A", pl=5)  # 真實帳戶已 6 倉（B 剛成交），A 快照仍為 5
    chk("M1.h [殘留] 持倉快照過期 TOCTOU：真實 6/6 時 A 仍以舊快照 5 預佔成功 -> 7/6", stale[0], str(stale))
    # [殘留] 送單逾時但交易所實際已受理 -> 回滾 pend-1 -> 他池再取得同一格
    sp = td / "a6.json"
    res(sp, "A"); m.atomic_release_account_slot(sp, "A", "LONG")  # A timeout 回滾，但單其實已掛上
    b6 = res(sp, "B")
    chk("M1.i [殘留] 送單逾時但實際成交：回滾後他池取得同格 -> 真實 7/6（下一輪接管孤兒單前）", b6[0], str(b6))
    # 他池熔斷但逾時 -> 不繼承
    sp = td / "a7.json"
    sp.write_text(json.dumps({"pools": {"B": {"pend_long": 0, "day_tw": today, "ts_ms": now_ms - 301_000, "acct_halted": True}}}), encoding="utf-8")
    h7 = res(sp, "A", pl=0)
    chk("M1.j [殘留] 他池同日熔斷但 ts 逾 300 秒 -> 預佔不繼承其熔斷（與 v1.4.4 sync 一致，屬既有設計）", h7[0], str(h7))
    sp = td / "a8.json"
    sp.write_text(json.dumps({"pools": {"B": {"pend_long": 0, "day_tw": today, "ts_ms": now_ms - 1_000, "acct_day_pnl": -700.0}}}), encoding="utf-8")
    h8 = res(sp, "A", pl=0)
    chk("M1.k 他池同日 acct_day_pnl <= -acct_daily_halt_u -> 預佔攔截 other_pool_halted", (not h8[0]) and h8[1] == "other_pool_halted", str(h8))

    # ---- M2 改單 fallback 保留 TP ----
    for hedge in (True, False):
        ops = []
        def h(meth, p, params, body, _ops=ops):
            _ops.append((p, body))
            if "amend-algos" in p: raise RuntimeError("mock amend fail")
            return {"code": "0", "data": [{"sCode": "0"}]}
        c = base.mk_client(m, h); c.hedge_mode = hedge
        c.get_all_pending_sl_for_side = lambda iid, ps: [("OLD", 90.0, 1.0, "120.5")]
        c.amend_or_replace_sl("X-USDT-SWAP", "LONG", "1", "91")
        seq = [p for p, _ in ops]
        nb = [b for p, b in ops if p.endswith("/order-algo")]
        okb = len(nb) == 1 and nb[0]["ordType"] == "oco" and nb[0]["tpTriggerPx"] == "120.5" and nb[0]["tpOrdPx"] == "-1" and nb[0]["slTriggerPx"] == "91" and nb[0]["slOrdPx"] == "-1" and nb[0]["sz"] == "1"
        okb = okb and (("posSide" in nb[0]) if hedge else (nb[0].get("reduceOnly") is True))
        order_ok = seq.index("/api/v5/trade/order-algo") < seq.index("/api/v5/trade/cancel-algos")
        chk(f"M2.a ({'hedge' if hedge else 'net'}) 改單失敗 -> 先掛 OCO(保留 TP 原字串, tpOrdPx/slOrdPx=-1, {'posSide' if hedge else 'reduceOnly'}) 再撤舊單", okb and order_ok, json.dumps(nb))
    ops = []
    def h9(meth, p, params, body):
        ops.append((p, body))
        if "amend-algos" in p: raise RuntimeError("amend fail")
        if p.endswith("/order-algo") and sum(1 for q, _ in ops if q.endswith("/order-algo")) == 1: raise RuntimeError("pre-place fail")
        return {"code": "0", "data": [{"sCode": "0"}]}
    c = base.mk_client(m, h9)
    c.get_all_pending_sl_for_side = lambda iid, ps: [("OLD", 90.0, 1.0, "120.5")]
    c.amend_or_replace_sl("X-USDT-SWAP", "LONG", "1", "91")
    nb = [b for p, b in ops if p.endswith("/order-algo")]
    chk("M2.b 先掛失敗 -> 撤舊後重掛仍為 OCO 並保留 TP", len(nb) == 2 and nb[1]["ordType"] == "oco" and nb[1]["tpTriggerPx"] == "120.5")
    ops = []
    c = base.mk_client(m, lambda meth, p, params, body: (ops.append((p, body)), (_ for _ in ()).throw(RuntimeError("x")) if "amend-algos" in p else {"code": "0", "data": [{}]})[1])
    c.get_all_pending_sl_for_side = lambda iid, ps: [("OLD", 90.0, 1.0, None)]
    c.amend_or_replace_sl("X-USDT-SWAP", "LONG", "1", "91")
    nb = [b for p, b in ops if p.endswith("/order-algo")]
    chk("M2.c 原單無 TP -> 退回 conditional、不帶 tp 欄位", len(nb) == 1 and nb[0]["ordType"] == "conditional" and "tpTriggerPx" not in nb[0])
    # 撤舊失敗 -> 雙保護單共存
    logs.clear(); ops = []
    def h11(meth, p, params, body):
        ops.append((p, body))
        if "amend-algos" in p or "cancel-algos" in p: raise RuntimeError("fail")
        return {"code": "0", "data": [{}]}
    c = base.mk_client(m, h11)
    c.get_all_pending_sl_for_side = lambda iid, ps: [("OLD", 90.0, 1.0, "120.5")]
    c.amend_or_replace_sl("X-USDT-SWAP", "LONG", "1", "91")
    chk("M2.d [殘留] 新 OCO 已掛但撤舊失敗 -> 兩張保護單共存至下次改單清理（已記 log，無 TG 告警）", any("撤銷舊單" in l and "失敗" in l for l in logs))
    # [殘留] 舊態：最緊單無 TP、較寬重複單帶 TP -> 先清理較寬單，再改單成功 -> TP 遺失
    ops = []
    c = base.mk_client(m, lambda meth, p, params, body: (ops.append((p, body)), {"code": "0", "data": [{"sCode": "0"}]})[1])
    c.get_all_pending_sl_for_side = lambda iid, ps: [("TIGHT_NO_TP", 92.0, 1.0, None), ("LOOSE_WITH_TP", 90.0, 1.0, "120.5")]
    c.amend_or_replace_sl("X-USDT-SWAP", "LONG", "1", "93")
    cancelled = [b for p, b in ops if "cancel-algos" in p]
    placed = [b for p, b in ops if p.endswith("/order-algo")]
    lost = any(x[0]["algoId"] == "LOOSE_WITH_TP" for x in cancelled) and not placed
    chk("M2.e [殘留] 最緊單無 TP、較寬單帶 TP 時：清理較寬單後改單成功路徑不補 TP -> TP 遺失（僅舊版或人工留下的狀態會觸發）", lost, json.dumps(cancelled))

    # ---- M3 共享檔隔離 ----
    pl_ = m.resolve_shared_state_path(None, "live"); pp = m.resolve_shared_state_path(None, "paper"); pd = m.resolve_shared_state_path(None, "dry-run")
    chk("M3.a 預設路徑三模式互異（live/.paper/.dryrun）", len({pl_, pp, pd}) == 3 and pp.name.endswith(".paper.json") and pd.name.endswith(".dryrun.json"))
    cd = m.resolve_shared_state_path("/tmp/x/s.json", "dry-run"); cl = m.resolve_shared_state_path("/tmp/x/s.json", "live")
    chk("M3.b 指定 --shared-state-file 時 dry-run 仍強制 .dryrun", cd.name == "s.dryrun.json" and cl.name == "s.json")
    cp = m.resolve_shared_state_path("/tmp/x/s.json", "paper")
    chk("M3.c [殘留] 指定 --shared-state-file 時 paper 與 live 同一檔（未加 .paper）", cp == cl, str(cp))
    cdd = m.resolve_shared_state_path("/tmp/x/s.dryrun.json", "live")
    chk("M3.d [殘留] live 若被指定成 *.dryrun.json 也照用（無反向防呆）", cdd.name == "s.dryrun.json")

    # ---- M4 回寫失敗熔斷 ----
    loop_src = src[src.index("def run_loop("):]
    chk("M4.a 靜態：下單後回寫 wb_ok=False -> new_entry_blocked=True", "_, wb_ok = sync_account_shared_state(" in loop_src and "if not wb_ok:\n                                        new_entry_blocked = True" in loop_src)
    chk("M4.b 靜態：預佔 io_ok=False 與回滾失敗 -> new_entry_blocked=True", "if not io_ok:\n                                        new_entry_blocked = True" in loop_src and "if not rel_ok:\n                                            new_entry_blocked = True" in loop_src)
    chk("M4.c 靜態：new_entry_blocked 每輪依 halted/pend_q_ok/shared_blocked 重算 -> 共享檔恢復即自動解除；損毀檔持續 fail-closed 需人工刪檔", "new_entry_blocked = halted or (not pend_q_ok) or shared_blocked" in loop_src)
    ro = td / "ro"; ro.mkdir(); (ro / "s.json").write_text(json.dumps({"pools": {}}), encoding="utf-8"); os.chmod(ro, 0o500)
    st, ok = m.sync_account_shared_state(ro / "s.json", "A", {"pend_long": 1})
    os.chmod(ro, 0o700)
    chk("M4.d 行為：共享目錄不可寫 -> sync 回傳 ok=False 並記 FAIL-CLOSED log（非靜默）", (ok is False) or os.geteuid() == 0, f"ok={ok} root={os.geteuid()==0}")
    return R

def main(paths):
    for pth in paths:
        m = base.load(pth)
        print("==", Path(pth).name)
        try:
            Rb = base.run(m)
        except Exception as e:
            Rb = [("v1.4.3 回歸套件執行例外", False, repr(e))]
        Rn = run_new(m, pth)
        for tag, R in (("REG", Rb), ("NEW", Rn)):
            for name, ok, d in R:
                print(f"[{tag}] {'PASS' if ok else 'FAIL'} {name}" + (f" | {d}" if (d and not ok) else ""))
        print(f"SUMMARY {Path(pth).name}: REG {sum(o for _, o, _ in Rb)}/{len(Rb)}  NEW {sum(o for _, o, _ in Rn)}/{len(Rn)}")
        try:
            print("CONCURRENCY", base.run_concurrency(pth))
        except Exception as e:
            print("CONCURRENCY_ERR", repr(e))

if __name__ == "__main__":
    main(sys.argv[1:])
