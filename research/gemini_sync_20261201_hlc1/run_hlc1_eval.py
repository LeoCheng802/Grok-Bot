#!/usr/bin/env python3
"""Pre-registered full-history evaluation of H-LC1 (Low-Correlation Breakout Long)
under frozen contract #7299689239 / #7299728903 / #7299741258 / #7299743925:
  - C3 BTC 4H EMA200 bullish (fixed-start 47edaa48)
  - EX_USDC_286 (286 symbols; BTC/ETH/XAU/stablecoins excluded)
  - Trailing 24h USDT turnover (6 closed 4H volCcyQuote ending at prev_bar, all 6 required) rank <= 30
  - Fresh 42-bar 4H close breakout: close[prev] > max(prev-42..prev-1) AND close[prev-1] <= max(prev-43..prev-2)
  - Taker entry (bar_open & delay1bar dual check), SL 5.0%, TTL 72H, no TP cap
  - Full 96.7 MB (1,049,539 rows) funding DB (miss_8h = 0)
  - Standalone H-LC1, Standalone L-B1, and Shared-Risk Combo (L-B1 + H-LC1)
"""
import importlib.util
import json
import math
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import numpy as np

REPO = Path("/working_dir/c_2489dfdd31128db8/work/Grok-Bot")
DATA_DIR = Path("/working_dir/c_2489dfdd31128db8/data")
CACHE_DIR = DATA_DIR / "ex_usdc_286" / "extracted" / "cache_v3"
CACHE_MANIFEST = DATA_DIR / "ex_usdc_286" / "cache_v3_manifest.json"
FUNDING_DB = DATA_DIR / "funding_db" / "funding_archive_full_1049539_v1_11_r5.sqlite"
VOL_DB = DATA_DIR / "ex_usdc_286_4h_volccyquote.sqlite"
C3_DIR = Path("/working_dir/c_2489dfdd31128db8/work/c3_bundle/research/c3_btc_regime")
OUT_JSON = Path("/working_dir/c_2489dfdd31128db8/work/hlc1_eval_results.json")

sys.path.insert(0, str(Path("/working_dir/c_2489dfdd31128db8/work/pr7_code/research/long_struct_01/code")))
sys.path.insert(0, str(Path("/working_dir/c_2489dfdd31128db8/work/pr7_code/research/long_struct_01/code") / "engine"))
sys.path.insert(0, str(C3_DIR / "c3_v2"))

import b6_sim_portable as b6mod
import run_long_struct_bounded_backtest as long_mod
import run_retest24_bounded_backtest as short_mod
import c3_combo_wiring_fixed_start as c3_wiring

spec_v3 = importlib.util.spec_from_file_location(
    "c3_runner_v3",
    str(C3_DIR / "c3_entry_v3" / "run_combo_l02_opt01_shared_backtest.c3_entry_local.py"),
)
v3 = importlib.util.module_from_spec(spec_v3)
spec_v3.loader.exec_module(v3)

TZ_UTC = timezone.utc
H1 = 3_600_000
H4 = 14_400_000
M30 = 1_800_000
DAY = 86_400_000
TAIPEI_OFF = 8 * H1
START_TS = int(datetime(2023, 1, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
END_TS = int(datetime(2026, 11, 26, 12, 0, tzinfo=TZ_UTC).timestamp() * 1000)
SPLIT_2025_TS = int(datetime(2025, 1, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
EXCL_BASES = {"BTC", "ETH", "XAU", "USDC", "USDT", "DAI", "TUSD", "FDUSD", "USDG", "PYUSD", "USDE", "USD1", "RLUSD"}


def build_combo_sim_hlc1():
    """Extend v3 run_audit_sim_combo with:
    - mode == 'hlc1_breakout_long': taker entry at bar_open (or delay1bar next 30m open),
      risk sizing notional = rk / (sl_pct + tfee + slip), SL 5%, TTL 72H (no TP cap).
    - Detailed skip attribution for short leg (L-B1): same_inst_block_any vs max_slots vs daily_loss.
    - Daily UTC equity curve + daily active-position flags + Taipei daily PnL/halt tracking.
    When no hlc1_breakout_long leg is active, L-B1 execution is bit-for-bit identical to v3.
    """
    _, _, src = v3._build_combo_sim(b6mod)

    # 1. Add tracking variables right after _leg_doff
    old_init = '    yr_eq_series = {}\n    ym_eq_series = {}\n'
    new_init = (
        '    yr_eq_series = {}\n    ym_eq_series = {}\n'
        '    daily_eq_utc = {}\n'
        '    daily_pos_legs = {}\n'
        '    taipei_day_pnl = {}\n'
        '    taipei_halt_days = set()\n'
        '    skip_counts = {"lb1_same_inst_hlc1": 0, "lb1_global_slots": 0, "lb1_global_daily_loss": 0, "lb1_leg_daily_loss": 0, "lb1_leg_slots": 0, "lb1_margin": 0}\n'
    )
    assert src.count(old_init) == 1
    src = src.replace(old_init, new_init, 1)

    # 2. Update Signal loop (Step 3) for hlc1_breakout_long + skip attribution
    old_sig = (
        '            for _, li, inst, px, tr in sorted(cands_by_bar[t30], key=lambda x: x[0]):\n'
        '                lg = legs[li]; side = "long" if lg["mode"] == "fib_long" else "short"\n'
        '                if (li, inst) in pos or (li, inst) in pend or blk.get((li, inst), 0) > t30 or t30 < pause_u[li]: continue\n'
        '                if _cb is not None and _combo_gate(_cb, li, inst, t30, pos, pend, legs): continue\n'
        '                eq_now = real_eq + calc_flt(t30)\n'
        '                dlim = (eq_now * float(lg["daily_loss_eq_pct"])) if lg.get("daily_loss_eq_pct") else float(lg["daily_loss_limit"])\n'
        '                if dpnl.get((li, ud), 0.0) <= -dlim: continue\n'
        '                used_slots = len({k[1] for k in pos if k[0] == li} | {k[1] for k in pend if k[0] == li})\n'
        '                if used_slots >= int(lg["max_slots"]): continue\n'
        '                rk = min(float(lg["risk_cap_u"]), max(0.0, eq_now) * float(lg["risk_eq_pct"])) if lg.get("risk_eq_pct") else float(lg["risk_per_trade"])\n'
        '                nt = rk / float(lg["sl_pct"])\n'
        '                req_im = nt / max_lev[inst]; est_fee = nt * (tfee if tr else mfee)\n'
        '                used_im = sum(p["im"] for p in pos.values()) + sum(o["im"] for o in pend.values())\n'
        '                if eq_now <= 0.0 or nt <= 0.0 or (eq_now - used_im) < (req_im + est_fee): _combo_preplace_skip(_cb, li, inst, t30); continue\n'
        '                pend[(li, inst)] = {"px": px, "tr": tr, "side": side, "not": nt, "im": req_im, "exp": t30 + int(float(lg["ttl_hours"]) * H1), "pts": t30}\n'
    )
    new_sig = (
        '            for _, li, inst, px, tr in sorted(cands_by_bar[t30], key=lambda x: x[0]):\n'
        '                lg = legs[li]; side = "long" if lg["mode"] in ("fib_long", "hlc1_breakout_long") else "short"\n'
        '                is_hlc1 = (lg["mode"] == "hlc1_breakout_long")\n'
        '                if (li, inst) in pos or (li, inst) in pend or blk.get((li, inst), 0) > t30 or t30 < pause_u[li]: continue\n'
        '                if _cb is not None:\n'
        '                    _pre_gs = dict(_cb.get("skips", {}))\n'
        '                    if _combo_gate(_cb, li, inst, t30, pos, pend, legs):\n'
        '                        if side == "short":\n'
        '                            _post_gs = _cb.get("skips", {})\n'
        '                            if _post_gs.get("same_inst", 0) > _pre_gs.get("same_inst", 0):\n'
        '                                if any(k[1] == inst and k[0] != li for k in pos) or any(k[1] == inst and k[0] != li for k in pend):\n'
        '                                    skip_counts["lb1_same_inst_hlc1"] += 1\n'
        '                            elif _post_gs.get("global_daily_loss", 0) > _pre_gs.get("global_daily_loss", 0):\n'
        '                                skip_counts["lb1_global_daily_loss"] += 1\n'
        '                                taipei_halt_days.add(ud)\n'
        '                            elif _post_gs.get("global_max_slots", 0) > _pre_gs.get("global_max_slots", 0):\n'
        '                                skip_counts["lb1_global_slots"] += 1\n'
        '                        continue\n'
        '                eq_now = real_eq + calc_flt(t30)\n'
        '                dlim = (eq_now * float(lg["daily_loss_eq_pct"])) if lg.get("daily_loss_eq_pct") else float(lg["daily_loss_limit"])\n'
        '                if dpnl.get((li, ud), 0.0) <= -dlim:\n'
        '                    if side == "short": skip_counts["lb1_leg_daily_loss"] += 1\n'
        '                    continue\n'
        '                used_slots = len({k[1] for k in pos if k[0] == li} | {k[1] for k in pend if k[0] == li})\n'
        '                if used_slots >= int(lg["max_slots"]):\n'
        '                    if side == "short": skip_counts["lb1_leg_slots"] += 1\n'
        '                    continue\n'
        '                rk = min(float(lg["risk_cap_u"]), max(0.0, eq_now) * float(lg["risk_eq_pct"])) if lg.get("risk_eq_pct") else float(lg["risk_per_trade"])\n'
        '                nt = rk / (float(lg["sl_pct"]) + tfee + slip) if is_hlc1 else (rk / float(lg["sl_pct"]))\n'
        '                req_im = nt / max_lev[inst]; est_fee = nt * (tfee if (tr or is_hlc1) else mfee)\n'
        '                used_im = sum(p["im"] for p in pos.values()) + sum(o["im"] for o in pend.values())\n'
        '                if eq_now <= 0.0 or nt <= 0.0 or (eq_now - used_im) < (req_im + est_fee):\n'
        '                    if side == "short": skip_counts["lb1_margin"] += 1\n'
        '                    _combo_preplace_skip(_cb, li, inst, t30); continue\n'
        '                pend[(li, inst)] = {"px": px, "tr": (True if is_hlc1 else tr), "mkt": is_hlc1, "side": side, "not": nt, "im": req_im, "exp": t30 + (2 * M30 if is_hlc1 else int(float(lg["ttl_hours"]) * H1)), "pts": t30, "hold_ttl_h": (float(lg["ttl_hours"]) if is_hlc1 else 0.0)}\n'
    )
    assert src.count(old_sig) == 1, f"old_sig count={src.count(old_sig)}"
    src = src.replace(old_sig, new_sig, 1)

    # 3. Update Step 4 (Exits before liq) to support hold_exp (TTL 72H) + track taipei_day_pnl
    old_ex = (
        '                slh = (l <= p["sl"]) if p["side"] == "long" else (h >= p["sl"])\n'
        '                tph = (h >= p["tp"]) if p["side"] == "long" else (l <= p["tp"])\n'
        '                if not slh and not tph: continue\n'
        '                if slh:\n'
        '                    if p["side"] == "long":\n'
        '                        epx = (o if o <= p["sl"] else p["sl"]) * (1.0 - slip)\n'
        '                        rs = "sl_gap_open" if o <= p["sl"] else "sl"\n'
        '                    else:\n'
        '                        epx = (o if o >= p["sl"] else p["sl"]) * (1.0 + slip)\n'
        '                        rs = "sl_gap_open" if o >= p["sl"] else "sl"\n'
        '                else:\n'
        '                    epx = p["tp"] * (1.0 - slip if p["side"] == "long" else 1.0 + slip); rs = "tp"\n'
    )
    new_ex = (
        '                slh = (l <= p["sl"]) if p["side"] == "long" else (h >= p["sl"])\n'
        '                tph = (h >= p["tp"]) if p["side"] == "long" else (l <= p["tp"])\n'
        '                ttlh = bool(p.get("hold_exp")) and (t30 >= p["hold_exp"])\n'
        '                if not slh and not tph and not ttlh: continue\n'
        '                if slh:\n'
        '                    if p["side"] == "long":\n'
        '                        epx = (o if o <= p["sl"] else p["sl"]) * (1.0 - slip)\n'
        '                        rs = "sl_gap_open" if o <= p["sl"] else "sl"\n'
        '                    else:\n'
        '                        epx = (o if o >= p["sl"] else p["sl"]) * (1.0 + slip)\n'
        '                        rs = "sl_gap_open" if o >= p["sl"] else "sl"\n'
        '                elif tph:\n'
        '                    epx = p["tp"] * (1.0 - slip if p["side"] == "long" else 1.0 + slip); rs = "tp"\n'
        '                else:\n'
        '                    epx = c * (1.0 - slip if p["side"] == "long" else 1.0 + slip); rs = "ttl_72h"\n'
    )
    assert src.count(old_ex) == 1
    src = src.replace(old_ex, new_ex, 1)

    old_book = '                ud = (t30 + _leg_doff) // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; _combo_book(_cb, t30, pnl); real_eq += pnl_exf\n'
    new_book = '                ud = (t30 + _leg_doff) // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; taipei_day_pnl[ud] = taipei_day_pnl.get(ud, 0.0) + pnl; _combo_book(_cb, t30, pnl); real_eq += pnl_exf\n'
    assert src.count(old_book) == 1
    src = src.replace(old_book, new_book, 1)

    # 4. Update Step 6 (Pending fills) for market taker entry + no TP cap + hold_exp
    old_fill = (
        '            if od["tr"]:\n'
        '                if o <= od["px"]: fl, fpx = True, o * (1.0 - slip)\n'
        '                elif l <= od["px"]: fl, fpx = True, od["px"] * (1.0 - slip)\n'
    )
    new_fill = (
        '            if od.get("mkt"):\n'
        '                elig_bar = (t30 > od["pts"]) if delay_first_bar else True\n'
        '                if elig_bar:\n'
        '                    fl = True\n'
        '                    fpx = o * (1.0 + slip if side == "long" else 1.0 - slip)\n'
        '            elif od["tr"]:\n'
        '                if o <= od["px"]: fl, fpx = True, o * (1.0 - slip)\n'
        '                elif l <= od["px"]: fl, fpx = True, od["px"] * (1.0 - slip)\n'
    )
    assert src.count(old_fill) == 1
    src = src.replace(old_fill, new_fill, 1)

    old_tp = (
        '                tp_px = fpx * (1.0 + float(lg["tp_pct"]) if side == "long" else 1.0 - float(lg["tp_pct"]))\n'
        '                sl_px = fpx * (1.0 - float(lg["sl_pct"]) if side == "long" else 1.0 + float(lg["sl_pct"]))\n'
    )
    new_tp = (
        '                tp_px = (float("inf") if side == "long" else 0.0) if lg.get("tp_pct") is None else fpx * (1.0 + float(lg["tp_pct"]) if side == "long" else 1.0 - float(lg["tp_pct"]))\n'
        '                sl_px = fpx * (1.0 - float(lg["sl_pct"]) if side == "long" else 1.0 + float(lg["sl_pct"]))\n'
    )
    assert src.count(old_tp) == 1
    src = src.replace(old_tp, new_tp, 1)

    old_sbsl = '                    ud = (t30 + _leg_doff) // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; _combo_book(_cb, t30, pnl); real_eq += pnl\n'
    new_sbsl = '                    ud = (t30 + _leg_doff) // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; taipei_day_pnl[ud] = taipei_day_pnl.get(ud, 0.0) + pnl; _combo_book(_cb, t30, pnl); real_eq += pnl\n'
    assert src.count(old_sbsl) == 1
    src = src.replace(old_sbsl, new_sbsl, 1)

    old_pos = '                    pos[(li, inst)] = {"ep": fpx, "ets": t30, "not": nt, "im": od["im"], "ef": ef, "tp": tp_px, "sl": sl_px, "side": side, "fund": init_fund}\n'
    new_pos = '                    _hexp = (t30 + int(od["hold_ttl_h"] * H1)) if od.get("hold_ttl_h", 0.0) > 0 else 0\n                    pos[(li, inst)] = {"ep": fpx, "ets": t30, "not": nt, "im": od["im"], "ef": ef, "tp": tp_px, "sl": sl_px, "side": side, "fund": init_fund, "hold_exp": _hexp}\n'
    assert src.count(old_pos) == 1
    src = src.replace(old_pos, new_pos, 1)

    # 5. Record daily UTC equity and active position legs in Step 7
    old_step7 = '        if record_trades_detail:\n'
    new_step7 = (
        '        if record_trades_detail:\n'
        '            _ud_utc = t30 // DAY\n'
        '            daily_eq_utc[_ud_utc] = eq\n'
        '            if pos:\n'
        '                _s = daily_pos_legs.get(_ud_utc)\n'
        '                if _s is None:\n'
        '                    _s = set(); daily_pos_legs[_ud_utc] = _s\n'
        '                for _k in pos: _s.add(_k[0])\n'
    )
    assert src.count(old_step7) == 1
    src = src.replace(old_step7, new_step7, 1)

    # 6. Export daily series, taipei day pnl & skip counts
    old_exp = '    out["_real_fund_raw"] = real_fund_u\n'
    new_exp = (
        '    out["_real_fund_raw"] = real_fund_u\n'
        '    out["_daily_eq_utc"] = daily_eq_utc\n'
        '    out["_daily_pos_legs"] = {k: sorted(v) for k, v in daily_pos_legs.items()}\n'
        '    out["_taipei_day_pnl"] = taipei_day_pnl\n'
        '    out["_taipei_halt_days"] = sorted(taipei_halt_days)\n'
        '    out["_skip_counts"] = skip_counts\n'
    )
    assert src.count(old_exp) == 1
    src = src.replace(old_exp, new_exp, 1)

    ns = dict(b6mod.q38a.__dict__)
    ns.update({
        "_combo_init": v3._combo_init,
        "_combo_gate": v3._combo_gate,
        "_combo_book": v3._combo_book,
        "_combo_export": v3._combo_export,
        "_combo_preplace_skip": v3._combo_preplace_skip,
    })
    exec(compile(src, "<run_audit_sim_combo_hlc1>", "exec"), ns)
    return ns["run_audit_sim_combo"]


def load_all():
    t0 = time.time()
    manifest = json.loads(CACHE_MANIFEST.read_text(encoding="utf-8"))
    symbols_dict = manifest["symbols"]
    ordered_syms = sorted(s for s in symbols_dict.keys() if s != "USDC-USDT-SWAP")
    assert len(ordered_syms) == 286

    # Verify exclusions per Pool Check #7299743925
    found_excl = [s for s in ordered_syms if s.split("-")[0].upper() in EXCL_BASES]
    assert len(found_excl) == 0, f"Unexpected excluded symbols: {found_excl}"

    fmaps, ov_raw = long_mod.load_funding_db(FUNDING_DB)

    # Load 4H volCcyQuote DB
    vconn = sqlite3.connect(str(VOL_DB))
    vol_map = defaultdict(dict)
    for inst, ts, vq in vconn.execute("SELECT inst_id, ts, vol_ccy_quote FROM vol4h"):
        vol_map[inst][int(ts)] = float(vq)
    sym_status = {r[0]: {"status": r[1], "rows": r[2]} for r in vconn.execute("SELECT inst_id, status, rows_saved FROM symbol_status")}
    vconn.close()

    raw = {}
    bars_set = set()
    for inst in ordered_syms:
        info = symbols_dict[inst]
        z = np.load(CACHE_DIR / f"{inst}.npz")
        ts30, o30 = z["ts30"], z["ohlc30"]
        ts4, o4 = z["ts4"], z["ohlc4"]
        ts1, o1 = z["ts1"], z["ohlc1"]
        for t in ts30.tolist():
            ti = int(t)
            if START_TS <= ti <= END_TS:
                bars_set.add(ti)
        ema, rsi = short_mod.indicators_ema55_rsi14(o4[:, 3])
        raw[inst] = {
            "ts4": ts4, "o4": o4,
            "ts4_map": {int(t): j for j, t in enumerate(ts4.tolist())},
            "ema": ema, "rsi": rsi,
            "d30": ({int(t): j for j, t in enumerate(ts30.tolist())}, o30),
            "d1h": ({int(t): j for j, t in enumerate(ts1.tolist())}, o1),
            "d1_set": set(int(x) for x in z["d1_ts"].tolist()),
            "tickSz": float(info["spec"]["tickSz"]),
            "tickSz_str": str(info["spec"]["tickSz"]),
            "maxLever": float(info["spec"].get("maxLever", 10.0)),
            "fmap": fmaps.get(inst, {}),
        }
    bars = sorted(bars_set)

    btc_doc = json.loads((C3_DIR / "btc_4h_okx" / "btc_usdt_swap_4h_okx_normalized.json").read_text(encoding="utf-8"))
    btc_bars = [(int(r[0]), float(r[4])) for r in btc_doc["rows"]]
    btc_manifest = json.loads((C3_DIR / "btc_4h_okx" / "btc_4h_manifest.json").read_text(encoding="utf-8"))
    manifest_runs = [(int(a), int(b)) for a, b in btc_manifest["runs"]]

    print(f"Loaded 286 syms + 1,049,539 funding DB + 4H vol DB in {time.time()-t0:.1f}s | bars={len(bars)}", flush=True)
    return ordered_syms, raw, ov_raw, bars, btc_bars, manifest_runs, vol_map, sym_status


def compute_vol_coverage_and_hlc1_cands(ordered_syms, raw, vol_map, btc_bars, manifest_runs):
    t0 = time.time()
    # 1. Monthly volCcyQuote coverage vs EX_USDC_286 ts4
    ym_tot = Counter()
    ym_hit = Counter()
    for inst in ordered_syms:
        vm = vol_map.get(inst, {})
        for t in raw[inst]["ts4"].tolist():
            ti = int(t)
            if START_TS <= ti <= END_TS:
                ym = datetime.fromtimestamp(ti / 1000.0, TZ_UTC).strftime("%Y-%m")
                ym_tot[ym] += 1
                if ti in vm:
                    ym_hit[ym] += 1
    monthly_cov = {}
    months_below_95 = []
    for ym in sorted(ym_tot):
        pct = round(100.0 * ym_hit[ym] / ym_tot[ym], 2) if ym_tot[ym] else 0.0
        monthly_cov[ym] = {"hit": ym_hit[ym], "total": ym_tot[ym], "pct": pct}
        if pct < 95.0:
            months_below_95.append({"month": ym, "pct": pct, "hit": ym_hit[ym], "total": ym_tot[ym]})

    # 2. Precompute trailing 24h turnover (6 consecutive closed 4H ending at prev_bar) & fresh 42-bar breakout per symbol
    # Store by bt = prev_bar + H4
    turnover_by_bt = defaultdict(list)  # bt -> list of (turnover_24h, inst)
    breakout_set_by_bt = defaultdict(set)  # bt -> set of inst with fresh 42-bar breakout

    for inst in ordered_syms:
        ts4 = raw[inst]["ts4"]
        o4 = raw[inst]["o4"]
        vm = vol_map.get(inst, {})
        n = len(ts4)
        ts4_list = ts4.tolist()
        closes = o4[:, 3].tolist()
        for j in range(n):
            prev_bar = int(ts4_list[j])
            bt = prev_bar + H4
            if bt < START_TS or bt > END_TS:
                continue
            # Check 6 consecutive closed 4H volCcyQuote ending at prev_bar (Rule 2b & Pool Check #2)
            v_sum = 0.0
            ok6 = True
            for k in range(6):
                tk = prev_bar - k * H4
                val = vm.get(tk)
                if val is None:
                    ok6 = False
                    break
                v_sum += val
            if ok6:
                turnover_by_bt[bt].append((v_sum, inst))

            # Check fresh 42-bar breakout (Rule 2a): need contiguous 44 bars [j-43 .. j]
            if j >= 43 and (ts4_list[j] - ts4_list[j - 43]) == 43 * H4:
                c_prev = closes[j]
                max_prev_42 = max(closes[j - 42 : j])
                if c_prev > max_prev_42:
                    c_prev_m1 = closes[j - 1]
                    max_prev_m1_42 = max(closes[j - 43 : j - 1])
                    if c_prev_m1 <= max_prev_m1_42:
                        breakout_set_by_bt[bt].add(inst)

    # 3. Build Top-30 per 4H bar, track monthly Top-30 turnover & top-10 frequency, and emit H-LC1 candidates
    import c3_btc_regime_fixed_start as c3_mod
    top30_freq = Counter()
    monthly_top30_end = {}  # ym -> set of Top-30 at last bar of month
    monthly_top30_union = defaultdict(set)
    hlc1_cands = {}
    total_bull_bars = 0
    total_raw_breakouts = 0
    total_top30_breakouts = 0

    for bt in range(START_TS, END_TS + H4, H4):
        lst = turnover_by_bt.get(bt)
        if not lst:
            continue
        lst.sort(key=lambda x: (-x[0], x[1]))
        top30 = lst[:30]
        top30_map = {inst: (rank + 1, tv) for rank, (tv, inst) in enumerate(top30)}
        ym = datetime.fromtimestamp(bt / 1000.0, TZ_UTC).strftime("%Y-%m")
        t30_syms = set(top30_map.keys())
        monthly_top30_end[ym] = t30_syms
        monthly_top30_union[ym].update(t30_syms)
        for s in t30_syms:
            top30_freq[s] += 1

        # Check C3 bullish regime
        dec = c3_mod.regime_at(bt, btc_bars, manifest_runs)
        if not dec["allow_long_new"]:
            continue
        total_bull_bars += 1
        bset = breakout_set_by_bt.get(bt)
        if not bset:
            continue
        total_raw_breakouts += len(bset)
        selected = []
        for inst in bset:
            if inst in top30_map:
                rk, tv = top30_map[inst]
                # Ensure 30m bar exists at bt
                if bt in raw[inst]["d30"][0]:
                    selected.append(((-tv, inst), 0, inst, 0.0, True))
        if selected:
            total_top30_breakouts += len(selected)
            hlc1_cands[bt] = sorted(selected, key=lambda x: x[0])

    # Compute monthly Top-30 turnover (month-end snapshot vs previous month-end snapshot)
    yms = sorted(monthly_top30_end.keys())
    monthly_turnover_pcts = {}
    for i in range(1, len(yms)):
        cur_s = monthly_top30_end[yms[i]]
        prv_s = monthly_top30_end[yms[i - 1]]
        if cur_s:
            kept = len(cur_s & prv_s)
            monthly_turnover_pcts[yms[i]] = round(100.0 * (1.0 - kept / len(cur_s)), 2)
    avg_monthly_turnover_pct = round(sum(monthly_turnover_pcts.values()) / len(monthly_turnover_pcts), 2) if monthly_turnover_pcts else 0.0

    pool_stats = {
        "excluded_bases_present": [],
        "delisted_symbols_missing_vol": [k for k, v in raw.items() if k not in vol_map or len(vol_map[k]) == 0],
        "overall_vol_coverage_pct": round(100.0 * sum(ym_hit.values()) / sum(ym_tot.values()), 2),
        "months_below_95_pct": months_below_95,
        "monthly_vol_coverage": monthly_cov,
        "top30_avg_monthly_turnover_pct": avg_monthly_turnover_pct,
        "top30_monthly_turnover_pct": monthly_turnover_pcts,
        "top30_top10_most_frequent": [{"inst": k, "bars": v} for k, v in top30_freq.most_common(10)],
        "c3_bull_bars": total_bull_bars,
        "raw_fresh_breakouts_in_bull": total_raw_breakouts,
        "top30_fresh_breakouts_in_bull": total_top30_breakouts,
    }
    print(f"Computed H-LC1 cands in {time.time()-t0:.1f}s | bull_bars={total_bull_bars} raw_brk={total_raw_breakouts} top30_brk={total_top30_breakouts} | cov={pool_stats['overall_vol_coverage_pct']}% | <95% months={len(months_below_95)}", flush=True)
    return hlc1_cands, pool_stats


def daily_returns(daily_eq_map, start_day, end_day):
    days = sorted(d for d in daily_eq_map if start_day <= d <= end_day)
    rets = {}
    for i in range(1, len(days)):
        d0, d1 = days[i - 1], days[i]
        e0, e1 = daily_eq_map[d0], daily_eq_map[d1]
        rets[d1] = (e1 - e0) / e0 if e0 > 0 else 0.0
    return rets


def pearson_corr(r1, r2, common_days):
    if len(common_days) < 3:
        return None
    a = np.array([r1[d] for d in common_days], dtype=float)
    b = np.array([r2[d] for d in common_days], dtype=float)
    if np.std(a) == 0.0 or np.std(b) == 0.0:
        return 0.0
    return round(float(np.corrcoef(a, b)[0, 1]), 4)


def segment_stats(trades, start_ms, end_ms):
    tl = [t for t in trades if start_ms <= t["ets"] < end_ms]
    n = len(tl)
    if n == 0:
        return {"trades": 0, "win_rate_pct": 0.0, "net_pnl_u": 0.0, "profit_factor": 0.0, "expectancy_u": 0.0}
    wins = [t["net"] for t in tl if t["net"] > 0]
    losses = [-t["net"] for t in tl if t["net"] < 0]
    gw, gl = sum(wins), sum(losses)
    net = sum(t["net"] for t in tl)
    return {
        "trades": n,
        "win_rate_pct": round(100.0 * len(wins) / n, 2),
        "net_pnl_u": round(net, 2),
        "profit_factor": round(gw / gl, 3) if gl > 0 else (999.0 if gw > 0 else 0.0),
        "expectancy_u": round(net / n, 3),
    }


def risk_and_concentration_stats(r, leg_side=None):
    trades = r["_trades"]
    if leg_side:
        trades = [t for t in trades if t["side"] == leg_side]
    n = len(trades)
    losses = [t["net"] for t in trades if t["net"] < 0]
    max_loss = round(min(losses), 2) if losses else 0.0
    over_150 = [t for t in trades if t["net"] < -150.0]
    by_sym = Counter()
    for t in trades:
        by_sym[t["inst"]] += t["net"]
    tot_net = sum(t["net"] for t in trades)
    top_sym = max(by_sym.items(), key=lambda x: x[1]) if by_sym else ("NONE", 0.0)
    top_sym_share = round(100.0 * top_sym[1] / tot_net, 2) if tot_net > 0 else None
    sorted_by_net = sorted(trades, key=lambda t: t["net"], reverse=True)
    net_ex_top5 = round(sum(t["net"] for t in sorted_by_net[5:]), 2) if n > 5 else 0.0
    tp_day_pnl = r["_taipei_day_pnl"]
    worst_day_pnl = round(min(tp_day_pnl.values()), 2) if tp_day_pnl else 0.0
    halt_days_pnl_le_600 = sum(1 for v in tp_day_pnl.values() if v <= -600.0)
    reasons = Counter(t["reason"] for t in trades)
    cb = r.get("_combo") or {}
    cb_events = cb.get("blocked_events") or []
    lb1_blocked = Counter(e["reason"] for e in cb_events if e.get("leg") == 1)
    hlc1_blocked = Counter(e["reason"] for e in cb_events if e.get("leg") == 0)
    gdl_days = sorted({datetime.fromtimestamp((e["ts_ms"] + TAIPEI_OFF) / 1000.0, TZ_UTC).strftime("%Y-%m-%d") for e in cb_events if e.get("reason") == "global_daily_loss_taipei_day"})
    return {
        "trades": n,
        "net_pnl_u": round(tot_net, 2),
        "exit_reasons": dict(reasons),
        "max_single_loss_u": max_loss,
        "loss_gt_150u_count": len(over_150),
        "loss_gt_150u_pct": round(100.0 * len(over_150) / n, 2) if n else 0.0,
        "top_symbol": top_sym[0],
        "top_symbol_net_u": round(top_sym[1], 2),
        "top_symbol_share_pct": top_sym_share,
        "net_ex_top5_trades_u": net_ex_top5,
        "worst_taipei_day_pnl_u": worst_day_pnl,
        "taipei_days_pnl_le_neg600": halt_days_pnl_le_600,
        "taipei_halt_triggered_days": len(gdl_days),
        "lb1_combo_blocked_by_reason": dict(lb1_blocked),
        "hlc1_combo_blocked_by_reason": dict(hlc1_blocked),
        "skip_counts": r["_skip_counts"],
    }


def summarize_run(r):
    by_yr = r.get("by_year", {})
    eq_2025 = by_yr.get("2025", {}).get("end_eq_u")
    eq_2026 = by_yr.get("2026", {}).get("end_eq_u")
    mtm_2026 = round(eq_2026 - eq_2025, 2) if (eq_2025 is not None and eq_2026 is not None) else None
    return {
        "final_eq_u": r["final_eq_u"],
        "ret_eq_pct": r["ret_eq_pct"],
        "cagr_eq_pct": r["cagr_eq_pct"],
        "mtm_mdd_pct": r["mtm_mdd_pct"],
        "trades": r["trades"],
        "overall": r["overall_trade_stats"],
        "long": r["long_stats"],
        "short": r["short_stats"],
        "funding": {
            "real_8h": r["f_ev_real_8h"],
            "real_non8h": r["f_ev_real_non8h"],
            "miss_8h": r["f_ev_miss_8h"],
            "real_fund_u": r["real_fund_u"],
            "coverage_pct": r["funding_coverage_pct"],
        },
        "year_2026_mtm_delta_u": mtm_2026,
        "year_2026_mdd_pct": by_yr.get("2026", {}).get("mtm_mdd_pct"),
        "by_year": by_yr,
        "seg_2023_2024": segment_stats(r["_trades"], START_TS, SPLIT_2025_TS),
        "seg_2025_2026": segment_stats(r["_trades"], SPLIT_2025_TS, END_TS + DAY),
        "risk_conc": risk_and_concentration_stats(r),
    }


def main():
    combo_sim = build_combo_sim_hlc1()
    ordered_syms, raw, ov_raw, bars, btc_bars, manifest_runs, vol_map, sym_status = load_all()
    hlc1_cands, pool_stats = compute_vol_coverage_and_hlc1_cands(ordered_syms, raw, vol_map, btc_bars, manifest_runs)

    # Build L-B1 short candidates (exact same as full-funding eval)
    s_cands, s_lev, _ = short_mod.build_cands_retest24(raw, START_TS, END_TS, "RETEST24_OPT_01_BEARISH_CLOSE_POS")
    max_lev = {inst: min(10.0, s_lev.get(inst, 10.0), raw[inst]["maxLever"]) for inst in ordered_syms}

    def merge_cands(lc, sc):
        rank = {0: 0, 1: 1}
        m = {}
        for li, cs in ((0, lc), (1, sc)):
            for bt, lst in cs.items():
                for ordinal, (sk, _li, inst, px, tr) in enumerate(sorted(lst, key=lambda x: x[0])):
                    m.setdefault(int(bt), []).append(((ordinal, rank[li], sk), li, inst, px, tr))
        return m

    merged_lb1 = merge_cands({}, s_cands)
    merged_hlc1 = merge_cands(hlc1_cands, {})
    merged_combo = merge_cands(hlc1_cands, s_cands)

    sspec = short_mod.make_retest24_spec("R1_150U", 150.0, 600.0)
    lspec_base = long_mod.make_sim_spec("LONG_STRUCT_02_V1_0_TEMPORAL_SPLIT", tp_pct=0.05, sl_pct=0.05, ttl_hours=72.0, max_slots=12, risk_per_trade=150.0)
    spec = {k: lspec_base[k] for k in v3.COST_KEYS}
    spec["slip_mkt"] = 0.0005
    hlc1_leg = {
        "mode": "hlc1_breakout_long",
        "sl_pct": 0.05,
        "tp_pct": None,
        "ttl_hours": 72.0,
        "max_slots": 12,
        "risk_per_trade": 150.0,
        "daily_loss_limit": 600.0,
        "loss_streak_limit": 0,
        "use_1h_cancel": False,
    }
    spec["legs"] = [hlc1_leg, dict(sspec["legs"][0])]

    def make_ctrl(gms=12, gdl=600.0):
        return {
            "global_max_slots": gms,
            "global_daily_loss_u": gdl,
            "same_inst_policy": "block_any",
            "leg_sides": ["long", "short"],
            "uncomputable": {},
            "day_offset_ms": TAIPEI_OFF,
            "leg_day_offset_ms": TAIPEI_OFF,
            "c3": {
                "bars": btc_bars,
                "manifest_runs": manifest_runs,
                "wiring": c3_wiring,
                "counts": {},
                "events": [],
            },
        }

    day_2023_01_01 = START_TS // DAY
    day_2024_12_31 = (SPLIT_2025_TS - DAY) // DAY
    day_2025_01_01 = SPLIT_2025_TS // DAY
    day_2026_11_26 = END_TS // DAY

    results = {
        "meta": {
            "window_utc": ["2023-01-01T00:00:00Z", "2026-11-26T12:00:00Z"],
            "funding_db": str(FUNDING_DB.name),
            "vol_db": str(VOL_DB.name),
            "frozen_params": {
                "N_breakout": 42,
                "fresh_breakout_2a": True,
                "turnover_window_2b": "6 closed 4H ending at prev_bar (all 6 required)",
                "rank_top_k": 30,
                "sl_pct": 0.05,
                "ttl_hours": 72.0,
                "tp_pct": None,
                "entry_type": "taker",
                "risk_per_trade_u": 150.0,
                "notional_formula": "150 / (SL + taker_fee + slip)",
            },
        },
        "pool_and_vol_stats": pool_stats,
        "modes": {},
    }

    for mode_name, delay_flag in [("bar_open", False), ("delay1bar", True)]:
        print(f"\n=== Running mode={mode_name} ===", flush=True)
        runs = {}
        for arm_name, cands_in in [("L_B1_alone", merged_lb1), ("H_LC1_alone", merged_hlc1), ("Combo_LB1_HLC1", merged_combo)]:
            r = combo_sim(
                raw, bars, spec, ov_raw_ts=ov_raw,
                cands_pre=cands_in, max_lev_pre=max_lev,
                record_trades_detail=True, fill_mode="cross_1tick",
                delay_first_bar=delay_flag, combo=make_ctrl(12, 600.0),
            )
            runs[arm_name] = r
            s = summarize_run(r)
            print(
                f"  {arm_name:16s} | eq={s['final_eq_u']:9.2f} MDD={s['mtm_mdd_pct']:5.2f}% "
                f"2026_MTM={s['year_2026_mtm_delta_u']:+8.2f} tr={s['trades']:4d} "
                f"PF={s['overall']['profit_factor']:5.3f} miss8h={s['funding']['miss_8h']} "
                f"23-24(n={s['seg_2023_2024']['trades']},PF={s['seg_2023_2024']['profit_factor']}) "
                f"25-26(n={s['seg_2025_2026']['trades']},PF={s['seg_2025_2026']['profit_factor']})",
                flush=True,
            )

        # Compute daily return correlation (Criterion 1 + overlap days)
        r_lb1 = runs["L_B1_alone"]
        r_hlc1 = runs["H_LC1_alone"]
        r_cmb = runs["Combo_LB1_HLC1"]

        ret_lb1_2324 = daily_returns(r_lb1["_daily_eq_utc"], day_2023_01_01, day_2024_12_31)
        ret_hlc1_2324 = daily_returns(r_hlc1["_daily_eq_utc"], day_2023_01_01, day_2024_12_31)
        common_2324 = sorted(set(ret_lb1_2324) & set(ret_hlc1_2324))
        corr_2324 = pearson_corr(ret_lb1_2324, ret_hlc1_2324, common_2324)

        ret_lb1_2526 = daily_returns(r_lb1["_daily_eq_utc"], day_2025_01_01, day_2026_11_26)
        ret_hlc1_2526 = daily_returns(r_hlc1["_daily_eq_utc"], day_2025_01_01, day_2026_11_26)
        common_2526 = sorted(set(ret_lb1_2526) & set(ret_hlc1_2526))
        corr_2526 = pearson_corr(ret_lb1_2526, ret_hlc1_2526, common_2526)

        ret_lb1_all = daily_returns(r_lb1["_daily_eq_utc"], day_2023_01_01, day_2026_11_26)
        ret_hlc1_all = daily_returns(r_hlc1["_daily_eq_utc"], day_2023_01_01, day_2026_11_26)
        overlap_days = sorted(
            d for d in (set(ret_lb1_all) & set(ret_hlc1_all))
            if (1 in r_lb1["_daily_pos_legs"].get(d, [])) and (0 in r_hlc1["_daily_pos_legs"].get(d, []))
        )
        corr_overlap = pearson_corr(ret_lb1_all, ret_hlc1_all, overlap_days)

        s_lb1 = summarize_run(r_lb1)
        s_hlc1 = summarize_run(r_hlc1)
        s_cmb = summarize_run(r_cmb)

        # Evaluate Criteria 1-4 (Criterion 5 is forward test from 2026-12-01)
        c1_pass = (corr_2324 is not None and corr_2324 < 0.3) and (corr_2526 is not None and corr_2526 < 0.3)
        c2_pass = (
            s_hlc1["seg_2023_2024"]["profit_factor"] >= 1.15 and s_hlc1["seg_2023_2024"]["trades"] >= 150
            and s_hlc1["seg_2025_2026"]["profit_factor"] >= 1.15 and s_hlc1["seg_2025_2026"]["trades"] >= 150
        )
        mdd_delta = round(s_cmb["mtm_mdd_pct"] - s_lb1["mtm_mdd_pct"], 2)
        mtm_2026_delta = round(s_cmb["year_2026_mtm_delta_u"] - s_lb1["year_2026_mtm_delta_u"], 2)
        c3_pass = (mdd_delta <= 2.0) and (mtm_2026_delta >= 0.0)
        rc_h = s_hlc1["risk_conc"]
        c4_pass = (
            rc_h["top_symbol_share_pct"] is not None and rc_h["top_symbol_share_pct"] <= 20.0
            and rc_h["net_ex_top5_trades_u"] > 0.0
        )

        # L-B1 squeezed trades diff vs standalone
        lb1_short_alone = s_lb1["short"]["trades"]
        lb1_short_combo = s_cmb["short"]["trades"]

        results["modes"][mode_name] = {
            "L_B1_alone": s_lb1,
            "H_LC1_alone": s_hlc1,
            "Combo_LB1_HLC1": s_cmb,
            "correlation": {
                "daily_corr_2023_2024": corr_2324,
                "daily_corr_2025_2026": corr_2526,
                "overlap_both_holding_days": len(overlap_days),
                "overlap_days_corr": corr_overlap,
            },
            "combo_vs_lb1": {
                "mdd_delta_pct_pts": mdd_delta,
                "year_2026_mtm_delta_u": mtm_2026_delta,
                "lb1_trades_alone": lb1_short_alone,
                "lb1_trades_in_combo": lb1_short_combo,
                "lb1_trades_net_diff": lb1_short_combo - lb1_short_alone,
                "combo_skip_attribution": s_cmb["risk_conc"]["skip_counts"],
            },
            "criteria_eval": {
                "C1_corr_lt_0_3": c1_pass,
                "C2_pf_ge_1_15_and_n_ge_150": c2_pass,
                "C3_mdd_le_plus2_and_2026mtm_ge_lb1": c3_pass,
                "C4_sym_le_20pct_and_ex_top5_pos": c4_pass,
                "ALL_HIST_CRITERIA_PASS": bool(c1_pass and c2_pass and c3_pass and c4_pass),
            },
        }
        print(
            f"  [Criteria {mode_name}] C1={c1_pass} (corr={corr_2324}/{corr_2526}, ov_days={len(overlap_days)} corr={corr_overlap}) "
            f"| C2={c2_pass} | C3={c3_pass} (dMDD={mdd_delta:+.2f}%, d26MTM={mtm_2026_delta:+.2f}U) "
            f"| C4={c4_pass} (topSym={rc_h['top_symbol']} {rc_h['top_symbol_share_pct']}%, exTop5={rc_h['net_ex_top5_trades_u']}U) "
            f"=> PASS={c1_pass and c2_pass and c3_pass and c4_pass}",
            flush=True,
        )

    OUT_JSON.write_text(json.dumps(results, indent=2, ensure_ascii=False, default=lambda x: bool(x) if isinstance(x, np.bool_) else (int(x) if isinstance(x, np.integer) else float(x))), encoding="utf-8")
    print(f"\nSaved full H-LC1 evaluation to {OUT_JSON}", flush=True)


if __name__ == "__main__":
    main()
