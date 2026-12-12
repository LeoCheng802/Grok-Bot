#!/usr/bin/env python3
"""Grok Bot H14 v1.4.6 純離線對抗性 mock 測試：不連網、不讀金鑰、不下單。
(1) 沿用 v1.4.3 回歸套件；(2) v1.4.6 R1–R5 與 EX65 ADV30 護欄的關閉驗證與殘留邊界。
標記 [殘留] 的項目：PASS 代表「已重現該殘留風險」，屬低度殘留，不是修補失敗。
用法：python3 grok_h14v146_mock_tests.py <腳本路徑> [<腳本路徑> ...]
"""
import json, os, sys, socket, tempfile, time, urllib.error, http.client
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grok_h14v143_mock_tests as base  # 內含 urlopen 斷網

def run_new(m, path):
    R = []
    def chk(name, cond, detail=""):
        R.append((name, bool(cond), detail))
    logs = []
    m.log = lambda msg: logs.append(str(msg))
    td = Path(tempfile.mkdtemp())
    now_ms = int(time.time() * 1000)
    today = m.now_taipei().strftime("%Y-%m-%d")
    def pay(pl=0, ps=0, pool_l=0, pool_s=0):
        return {"pend_long": pl, "pend_short": ps, "pool_long": pool_l, "pool_short": pool_s, "acct_day_pnl": 0.0, "acct_halted": False}
    def peer(sp, pl=0, pool_l=0, age_ms=1_000):
        sp.write_text(json.dumps({"pools": {"B": {"pend_long": pl, "pend_short": 0, "pool_long": pool_l, "pool_short": 0,
            "day_tw": today, "ts_ms": now_ms - age_ms, "acct_day_pnl": 0.0, "acct_halted": False}}}), encoding="utf-8")
    src = Path(m.__file__).read_text(encoding="utf-8")
    loop_src = src[src.index("def run_loop("):]

    # ---- R1 ----
    # 真實帳戶 6 倉：A 池 4 倉、B 池 1 倉 + B 掛單 1 筆剛成交。A 本輪開頭快照仍為 5。
    sp = td / "r1a.json"; peer(sp, pl=0, pool_l=2)
    r = m.atomic_reserve_account_slot(sp, "A", "LONG", pay(pool_l=4), 5, 0, 6, 6, 600.0)
    chk("R1.a v1.4.5 M1.h 情境（B 已回寫 pend=0、pool=2；A 快照 5）-> 池級 max 擋下，不成 7/6", (not r[0]) and "acct_max_slots" in r[1], str(r))
    sp = td / "r1b.json"; peer(sp, pl=1, pool_l=2)
    r = m.atomic_reserve_account_slot(sp, "A", "LONG", pay(pool_l=4), 5, 0, 6, 6, 600.0)
    chk("R1.b B 成交但尚未回寫（pend=1）-> 擋下", not r[0], str(r))
    sp = td / "r1c.json"; peer(sp, pl=0, pool_l=1)
    r = m.atomic_reserve_account_slot(sp, "A", "LONG", pay(pool_l=4), 5, 0, 6, 6, 600.0)
    chk("R1.c 對照組：真實 5/6（B 僅 1 倉）-> 允許預佔最後 1 格", r[0], str(r))
    r2_ = m.atomic_reserve_account_slot(sp, "C", "LONG", pay(pool_l=0), 5, 0, 6, 6, 600.0)
    chk("R1.d 對照組續：A 已佔第 6 格後第三池再搶 -> 擋下", not r2_[0], str(r2_))
    sp = td / "r1e.json"; peer(sp, pl=0, pool_l=3)
    r = m.atomic_reserve_account_slot(sp, "A", "SHORT", pay(pool_l=0, pool_s=2), 1, 2, 6, 6, 600.0)
    chk("R1.e 多空混合：A 快照 1多2空、B 池級 3 多 -> 總數取池級 5，再 +1 空 = 6 允許；無誤擋", r[0], str(r))
    i_q = loop_src.find("_, fresh_pos_insts, fresh_acct_l, fresh_acct_s, _ = client.get_managed_positions()")
    i_r = loop_src.find("reserved, res_reason, io_ok = atomic_reserve_account_slot(")
    blk = loop_src[i_q:i_r]
    chk("R1.f 靜態：送單前即時重查持倉位於原子預約之前，重查失敗 new_entry_blocked=True，重查值傳入預約", 0 < i_q < i_r and "new_entry_blocked = True" in blk and "acct_pos_long = fresh_acct_l" in blk and "acct_pos_long, acct_pos_short, acct_max_slots" in loop_src[i_r:i_r+400])
    # [殘留] 他池已停止 >300s 但交易所仍留有其 H14L 掛單：本池不計入
    sp = td / "r1g.json"; peer(sp, pl=1, pool_l=1, age_ms=301_000)
    r = m.atomic_reserve_account_slot(sp, "A", "LONG", pay(pool_l=5), 5, 0, 6, 6, 600.0)
    uses_live = "live_pend" in loop_src[loop_src.find("acct_total_long = acct_pos_long"):][:300]
    chk("R1.g [殘留] 他池程序停止逾 300 秒但其限價單仍掛在交易所 -> 本池仍可佔第 6 格，該單日後成交即 7/6（run_loop 未用 live_pend 計他池掛單）", r[0] and not uses_live, str(r))

    # ---- R2 ----
    amb = m.is_ambiguous_network_timeout
    cases = {
        "TimeoutError": TimeoutError("x"), "socket.timeout": socket.timeout("timed out"),
        "URLError(timed out)": urllib.error.URLError(socket.timeout("timed out")),
        "RemoteDisconnected": http.client.RemoteDisconnected("Remote end closed connection without response"),
        "ConnectionResetError": ConnectionResetError(104, "Connection reset by peer"),
        "IncompleteRead": http.client.IncompleteRead(b"", 10),
    }
    res_amb = {k: amb(v) for k, v in cases.items()}
    core = ["TimeoutError", "socket.timeout", "URLError(timed out)", "ConnectionResetError"]
    chk("R2.a 逾時核心類（TimeoutError／socket.timeout／URLError(timed out)／ConnectionResetError）判為『可能已受理』", all(res_amb[k] for k in core), str(res_amb))
    chk("R2.a2 [殘留] http.client.RemoteDisconnected 與 IncompleteRead 未被辨識（字串不含 remotedisconnected／incomplete read；與 Gemini 自述不符）-> 仍會回滾", (not res_amb["RemoteDisconnected"]) and (not res_amb["IncompleteRead"]), str(res_amb))
    neg = {"51008 餘額不足": RuntimeError("OKX error 51008: Order failed. Insufficient balance"),
           "51016 重複 clOrdId": RuntimeError("OKX 51016 Duplicated clOrdId"), "ValueError": ValueError("bad")}
    res_neg = {k: amb(v) for k, v in neg.items()}
    chk("R2.b 交易所明確拒單 -> 判非逾時（允許回滾）", not any(res_neg.values()), str(res_neg))
    i_t = loop_src.find("if is_ambiguous_network_timeout(send_exc):")
    seg = loop_src[i_t:i_t+700]
    chk("R2.c 靜態：逾時分支不呼叫 atomic_release，設 new_entry_blocked；非逾時才回滾", i_t > 0 and seg.find("atomic_release_account_slot") > seg.find("else:") > 0 and "new_entry_blocked = True" in seg[:seg.find("else:")])
    i_adopt = loop_src.find("[接管孤兒掛單]"); i_pay = loop_src.find("shared_payload = {")
    chk("R2.d 靜態：下一輪先接管孤兒 H14L 掛單、後計算 pend 並回寫共享檔 -> 保守 +1 由真實掛單接手（窗口≤1 輪）", 0 < i_adopt < i_pay)

    # ---- R3 ----
    ops = []
    def h_fail(meth, p, params, body):
        ops.append((p, body))
        if "amend-algos" in p: raise RuntimeError("amend fail")
        return {"code": "0", "data": [{"sCode": "0"}]}
    c = base.mk_client(m, h_fail)
    c.get_all_pending_sl_for_side = lambda iid, ps: [("OLD", 90.0, 1.0, None)]
    c.amend_or_replace_sl("X-USDT-SWAP", "LONG", "1", "91", "OLD", fallback_tp_str="130.5")
    nb = [b for p, b in ops if p.endswith("/order-algo")]
    chk("R3.a 舊單缺 TP + 改單失敗 -> 以 fallback_tp_str 掛 OCO 保留 TP", len(nb) == 1 and nb[0]["ordType"] == "oco" and nb[0]["tpTriggerPx"] == "130.5")
    ops = []
    c = base.mk_client(m, h_fail)
    c.get_all_pending_sl_for_side = lambda iid, ps: [("OLD", 90.0, 1.0, "120.5")]
    c.amend_or_replace_sl("X-USDT-SWAP", "LONG", "1", "91", "OLD", fallback_tp_str="130.5")
    nb = [b for p, b in ops if p.endswith("/order-algo")]
    chk("R3.b 交易所現有 TP 優先於狀態 fallback（不被舊狀態覆蓋）", len(nb) == 1 and nb[0]["tpTriggerPx"] == "120.5")
    ops = []
    c = base.mk_client(m, lambda meth, p, params, body: (ops.append((p, body)), {"code": "0", "data": [{"sCode": "0"}]})[1])
    c.get_all_pending_sl_for_side = lambda iid, ps: [("TIGHT_NO_TP", 92.0, 1.0, None), ("LOOSE_WITH_TP", 90.0, 1.0, "120.5")]
    c.amend_or_replace_sl("X-USDT-SWAP", "LONG", "1", "93", "TIGHT_NO_TP", fallback_tp_str="120.5")
    cancelled = [b for p, b in ops if "cancel-algos" in p]; placed = [b for p, b in ops if p.endswith("/order-algo")]
    lost = any(x[0]["algoId"] == "LOOSE_WITH_TP" for x in cancelled) and not placed
    chk("R3.c [殘留] v1.4.5 M2.e 情境（最緊單無 TP、較寬單帶 TP）且改單『成功』-> 仍清掉帶 TP 單、不補 TP（fallback 只在改單失敗路徑生效）", lost, json.dumps(cancelled))
    ops = []
    c = base.mk_client(m, lambda meth, p, params, body: (ops.append((p, body)), {"code": "0", "data": [{"sCode": "0"}]})[1])
    c.get_all_pending_sl_for_side = lambda iid, ps: [("ONLY_NO_TP", 92.0, 1.0, None)]
    c.amend_or_replace_sl("X-USDT-SWAP", "LONG", "1", "93", "ONLY_NO_TP", fallback_tp_str="130.5")
    am = [b for p, b in ops if "amend-algos" in p]
    chk("R3.d [殘留] 唯一保護單缺 TP、狀態有 TP、改單成功 -> TP 不會被補回（amend body 無 newTp）", len(am) == 1 and not any(k.startswith("newTp") for k in am[0]) and not [1 for p, _ in ops if p.endswith("/order-algo")])
    i_cl = loop_src.find('for old_k in list(state["active_sl"].keys()):')
    chk("R3.e [殘留] 靜態：平倉後只清 active_sl，未清 active_tp（同幣同向下一筆若為孤兒接管單，fallback 可能帶到上一筆的舊 TP）", i_cl > 0 and "active_tp" not in loop_src[i_cl:i_cl+300] and 'state["active_tp"].pop' not in src and "active_tp\"].pop" not in src)

    # ---- R4 ----
    warns = []
    def h4(meth, p, params, body):
        if "amend-algos" in p or "cancel-algos" in p: raise RuntimeError("fail")
        return {"code": "0", "data": [{}]}
    c = base.mk_client(m, h4)
    c.get_all_pending_sl_for_side = lambda iid, ps: [("OLD", 90.0, 1.0, "120.5")]
    c.amend_or_replace_sl("X-USDT-SWAP", "LONG", "1", "91", "OLD", on_warn=lambda s: warns.append(s))
    chk("R4.a 新 OCO 生效、撤舊失敗 -> on_warn 收到 WARN_DUPLICATE_ALGO", len(warns) == 1 and warns[0].startswith("WARN_DUPLICATE_ALGO"))
    def boom(s): raise RuntimeError("tg down")
    c = base.mk_client(m, h4)
    c.get_all_pending_sl_for_side = lambda iid, ps: [("OLD", 90.0, 1.0, "120.5")]
    try:
        c.amend_or_replace_sl("X-USDT-SWAP", "LONG", "1", "91", "OLD", on_warn=boom); ok4 = True
    except Exception:
        ok4 = False
    chk("R4.b 告警本身失敗（TG 掛掉）不影響止損流程", ok4)
    chk("R4.c 靜態：run_loop 三處 amend_or_replace_sl 皆帶 on_warn 與 fallback_tp_str", loop_src.count("client.amend_or_replace_sl(") == 3 and loop_src.count("on_warn=lambda wm: send_telegram(") == 3)

    # ---- R5 ----
    f = m.resolve_shared_state_path
    chk("R5.a 指定路徑：paper -> .paper、dry-run -> .dryrun、live 原路徑，三者互異", f("/tmp/x/s.json", "paper").name == "s.paper.json" and f("/tmp/x/s.json", "dry-run").name == "s.dryrun.json" and f("/tmp/x/s.json", "live").name == "s.json")
    chk("R5.b 預設路徑三模式互異", len({f(None, "live"), f(None, "paper"), f(None, "dry-run")}) == 3)
    chk("R5.c [殘留] live 被指定成 *.dryrun.json / *.paper.json 仍照用（無反向防呆，v1.4.5 M3.d 未處理）", f("/tmp/x/s.dryrun.json", "live").name == "s.dryrun.json" and f("/tmp/x/s.paper.json", "live").name == "s.paper.json")

    # ---- EX65 護欄 ----
    def mk_candles(n_conf, val=10_000.0, start=1_800_000_000_000, with_live=True):
        rows = []
        if with_live:
            rows.append([str(start + 4*3600_000), "1", "1", "1", "1", "0", "0", str(val*99), "0"])
        for i in range(n_conf):
            rows.append([str(start - i*4*3600_000), "1", "1", "1", "1", "0", "0", str(val), "1"])
        return rows
    def mk_h(rows, calls):
        def h(meth, p, params, body):
            calls.append(dict(params or {}))
            after = (params or {}).get("after")
            sub = [r for r in rows if (after is None or int(r[0]) < int(after))][:100]
            return {"code": "0", "data": sub}
        return h
    calls = []
    c = base.mk_client(m, mk_h(mk_candles(300, 10_000.0), calls))
    v = c.get_causal_adv30_usdt("T-USDT-SWAP")
    chk("EX.a 300 根已收盤 4H（值 1 萬/根）+ 1 根未收盤（99 萬）-> ADV30 = 180×1萬/30 = 60,000（排除未收盤棒）", v is not None and abs(v - 60_000.0) < 1e-6, f"v={v} pages={len(calls)}")
    chk("EX.b 分頁使用 after=上一頁最舊 ts、bar=4H、最多 4 頁", len(calls) >= 2 and calls[0].get("bar") == "4H" and "after" not in calls[0] and calls[1].get("after") is not None and len(calls) <= 4, str(calls))
    c = base.mk_client(m, mk_h(mk_candles(179, 1e9), []))
    chk("EX.c 只有 179 根已收盤 -> None（fail-closed 擋新倉）", c.get_causal_adv30_usdt("T-USDT-SWAP") is None)
    c = base.mk_client(m, lambda *a: (_ for _ in ()).throw(RuntimeError("net")))
    chk("EX.d 查詢例外 -> None", c.get_causal_adv30_usdt("T-USDT-SWAP") is None)
    rows = mk_candles(300, 10_000.0); rows[5][7] = "abc"
    c = base.mk_client(m, mk_h(rows, []))
    chk("EX.e 資料欄位損毀（非數字）-> None", c.get_causal_adv30_usdt("T-USDT-SWAP") is None)
    i_g = loop_src.find("if ex65_adv30_guardrail and (\"Extended66\" in ORCH_NAME):")
    i_trail = loop_src.find("[TRAIL]"); i_heal = loop_src.find("heal_sl")
    gseg = loop_src[i_g:i_g+900]
    chk("EX.f 靜態：護欄只在新倉分支（SL 修復／Trail 之後的 elif 進場段），門檻鎖死 1M、180 根，None 或不足即 continue", i_g > i_trail > 0 and i_g > i_heal > 0 and "adv30_live is None or adv30_live < EX65_ADV30_GUARDRAIL_THRESH_U" in gseg and "continue" in gseg and m.EX65_ADV30_GUARDRAIL_THRESH_U == 1_000_000.0 and m.EX65_ADV30_MIN_4H_BARS == 180)
    chk("EX.g 靜態：CLI 預設關閉（store_true）且 run_loop 預設 False", '"--ex65-adv30-guardrail", action="store_true"' in src and "ex65_adv30_guardrail: bool = False" in src)
    chk("EX.h HL33 即使傳入旗標也不生效（ORCH_NAME 不含 Extended66）" if "HighLiq33" in m.ORCH_NAME else "EX.h EX66 ORCH_NAME 含 Extended66（旗標可生效）",
        ("Extended66" not in m.ORCH_NAME) if "HighLiq33" in m.ORCH_NAME else ("Extended66" in m.ORCH_NAME))
    return R

def main(paths):
    for pth in paths:
        m = base.load(pth)
        print("==", Path(pth).name, m.VERSION)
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
