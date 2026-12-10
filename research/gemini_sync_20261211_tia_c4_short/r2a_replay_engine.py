#!/usr/bin/env python3
"""
R2A Institutional-Grade Chronological 4H & 30m Replay Engine
============================================================
Fixes & Upgrades over R1:
  1. True chronological event-driven portfolio & capital simulator (real-time MTM equity,
     open+pending <= 12 slots, 10x leverage / margin cap, 600U daily realized loss cap).
  2. Exact 30m fine-bar execution replay on 4H signals (zero lookback into bar i-1).
  3. Fill mechanics sensitivity: Touch vs Strict-Cross vs Post-Only Rejection + 30m Ambiguity Bounds.
  4. Strict Funding Causality: latest_funding strictly fts < ts_i; multi-cadence (1h/2h/4h/8h)
     historical settlements; explicit missing_funding_trades audit; 8h-normalized vs per-settlement test.
  5. Strict Cost Separation: Fees, Slippage, and Funding itemized separately; 2x stress doubles
     ONLY Fees + Slippage (NEVER doubles funding).
  6. True full-period MTM MaxDD (USDT & %) + MaxDD Duration (days) + Monthly PnL + Trade/Funding CSVs.
"""
import os, csv, glob, json, math, time, pickle, sqlite3, datetime
import numpy as np

NPZ_DIR = "data/ex_usdc_286/extracted/cache_v3"
VOL_DB = "data/ex_usdc_286_4h_volccyquote.sqlite"
FUND_DB = "data/funding_db/funding_archive_full_1049539_v1_11_r5.sqlite"
BTC_DB = "data/btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite"
R2_OUT = "artifacts/file_generation/ttl=63d/output/tia_research/R2"
os.makedirs(R2_OUT, exist_ok=True)

H4_MS = 14_400_000
M30_MS = 1_800_000
DAY_MS = 86_400_000
STABLE_EX = {"USDC-USDT-SWAP", "USDT-USDT-SWAP", "DAI-USDT-SWAP", "FDUSD-USDT-SWAP", "TUSD-USDT-SWAP", "USDE-USDT-SWAP", "PYUSD-USDT-SWAP", "USDG-USDT-SWAP"}

def _ms(s):
    y, m, d = [int(x) for x in s.split("-")]
    return int(datetime.datetime(y, m, d, tzinfo=datetime.timezone.utc).timestamp() * 1000)

def _utc_str(ms):
    return datetime.datetime.utcfromtimestamp(ms / 1000.0).strftime("%Y-%m-%d %H:%M UTC")

SPLITS = {
    "IS":  (_ms("2022-01-01"), _ms("2024-07-01")),
    "OOS": (_ms("2024-07-01"), _ms("2025-10-01")),
    "FWD": (_ms("2025-10-01"), _ms("2026-11-27")),
    "ALL": (_ms("2022-01-01"), _ms("2026-11-27")),
}

# --- Causal Indicators ---
def ema_arr(x, period):
    out = np.full_like(x, np.nan, dtype=np.float64)
    if len(x) < period:
        return out
    alpha = 2.0 / (period + 1.0)
    out[period - 1] = np.mean(x[:period])
    for i in range(period, len(x)):
        out[i] = alpha * x[i] + (1.0 - alpha) * out[i - 1]
    return out

def rsi_wilder(c, period=14):
    out = np.full_like(c, np.nan, dtype=np.float64)
    if len(c) <= period:
        return out
    diff = np.diff(c)
    gain = np.where(diff > 0, diff, 0.0)
    loss = np.where(diff < 0, -diff, 0.0)
    avg_g, avg_l = np.mean(gain[:period]), np.mean(loss[:period])
    out[period] = 100.0 if avg_l == 0 else 100.0 - 100.0 / (1.0 + avg_g / avg_l)
    for i in range(period, len(diff)):
        avg_g = (avg_g * (period - 1) + gain[i]) / period
        avg_l = (avg_l * (period - 1) + loss[i]) / period
        out[i + 1] = 100.0 if avg_l == 0 else 100.0 - 100.0 / (1.0 + avg_g / avg_l)
    return out

def rolling_min(x, w):
    out = np.full_like(x, np.nan, dtype=np.float64)
    if len(x) >= w:
        out[w - 1:] = np.min(np.lib.stride_tricks.sliding_window_view(x, w), axis=1)
    return out

def rolling_mean(x, w):
    out = np.full_like(x, np.nan, dtype=np.float64)
    if len(x) >= w:
        cs = np.cumsum(np.insert(x, 0, 0.0))
        out[w - 1:] = (cs[w:] - cs[:-w]) / w
    return out

def load_full_dataset():
    t0 = time.time()
    vol_map = {}
    con = sqlite3.connect(VOL_DB)
    for inst_id, ts, vq in con.execute("SELECT inst_id, ts, vol_ccy_quote FROM vol4h"):
        vol_map.setdefault(inst_id, {})[int(ts)] = float(vq) if vq is not None else 0.0
    con.close()

    fund_raw = {}
    con = sqlite3.connect(FUND_DB)
    for inst_id, ts_s, rate in con.execute("SELECT inst_id, ts_snapped, rate FROM funding_archive ORDER BY inst_id, ts_snapped"):
        lst = fund_raw.setdefault(inst_id, ([], []))
        lst[0].append(int(ts_s))
        lst[1].append(float(rate))
    con.close()
    fund_map = {}
    for k, (tl, rl) in fund_raw.items():
        ta = np.array(tl, dtype=np.int64)
        ra = np.array(rl, dtype=np.float64)
        # Precompute causal interval hours for each settlement (default 8.0 for first row)
        iv = np.full(len(ta), 8.0, dtype=np.float64)
        if len(ta) > 1:
            dh = np.diff(ta) / 3_600_000.0
            iv[1:] = np.where((dh >= 0.9) & (dh <= 8.1), dh, 8.0)
        fund_map[k] = (ta, ra, iv)
    del fund_raw

    symbols = {}
    for p in sorted(glob.glob(os.path.join(NPZ_DIR, "*.npz"))):
        inst_id = os.path.basename(p).replace(".npz", "")
        if inst_id in STABLE_EX:
            continue
        d = np.load(p)
        ts4 = d["ts4"].astype(np.int64)
        ohlc4 = d["ohlc4"].astype(np.float64)
        ts30 = d["ts30"].astype(np.int64)
        ohlc30 = d["ohlc30"].astype(np.float64)
        if len(ts4) < 400 or len(ts30) < 3200:
            continue
        o4 = np.argsort(ts4)
        ts4, ohlc4 = ts4[o4], ohlc4[o4]
        o30 = np.argsort(ts30)
        ts30, ohlc30 = ts30[o30], ohlc30[o30]
        vm = vol_map.get(inst_id, {})
        vq4 = np.array([vm.get(int(t), 0.0) for t in ts4], dtype=np.float64)
        fts, frt, fiv = fund_map.get(inst_id, (np.array([], dtype=np.int64), np.array([], dtype=np.float64), np.array([], dtype=np.float64)))

        c4, l4 = ohlc4[:, 3], ohlc4[:, 2]
        symbols[inst_id] = {
            "ts4": ts4, "o4": ohlc4[:, 0], "h4": ohlc4[:, 1], "l4": l4, "c4": c4, "vq4": vq4,
            "ts30": ts30, "o30": ohlc30[:, 0], "h30": ohlc30[:, 1], "l30": ohlc30[:, 2], "c30": ohlc30[:, 3],
            "fts": fts, "frt": frt, "fiv": fiv,
            "ema55": ema_arr(c4, 55),
            "rsi14": rsi_wilder(c4, 14),
            "ll12": rolling_min(l4, 12),
            "ll24": rolling_min(l4, 24),
            "adv7": rolling_mean(vq4, 42) * 6.0,
            "rvol20": vq4 / np.maximum(rolling_mean(vq4, 20), 1e-9),
            "ts30_min": int(ts30[0]), "ts30_max": int(ts30[-1]),
        }

    # BTC 4H strictly closed
    con = sqlite3.connect(BTC_DB)
    rows4 = con.execute("SELECT ts, o, h, l, c FROM candles_4h WHERE confirm=1 ORDER BY ts").fetchall()
    con.close()
    bts = np.array([int(r[0]) for r in rows4], dtype=np.int64)
    bo = np.array([float(r[1]) for r in rows4], dtype=np.float64)
    bc = np.array([float(r[4]) for r in rows4], dtype=np.float64)
    b_ema200 = ema_arr(bc, 200)
    b_ema50 = ema_arr(bc, 50)
    btc_ctx = {"above200": {}, "above50": {}, "ret7d": {}, "bar_ret": {}, "ret12h": {}, "close_prev": {}, "ema50_prev": {}, "ema200_prev": {}}
    for i in range(len(bts)):
        nxt = int(bts[i]) + H4_MS  # available strictly AFTER bar i closes
        btc_ctx["close_prev"][nxt] = float(bc[i])
        btc_ctx["bar_ret"][nxt] = float((bc[i] - bo[i]) / bo[i]) if bo[i] > 0 else 0.0
        if not np.isnan(b_ema200[i]):
            btc_ctx["above200"][nxt] = bool(bc[i] > b_ema200[i])
            btc_ctx["ema200_prev"][nxt] = float(b_ema200[i])
        if not np.isnan(b_ema50[i]):
            btc_ctx["above50"][nxt] = bool(bc[i] > b_ema50[i])
            btc_ctx["ema50_prev"][nxt] = float(b_ema50[i])
        if i >= 42:
            btc_ctx["ret7d"][nxt] = float((bc[i] - bc[i - 42]) / bc[i - 42])
        if i >= 3:
            btc_ctx["ret12h"][nxt] = float((bc[i] - bc[i - 3]) / bc[i - 3])

    print(f"Loaded {len(symbols)} symbols (4H + 30m + multi-cadence funding) & BTC 4H in {time.time()-t0:.1f}s")
    return symbols, btc_ctx

def get_prior_settled_funding(sym, ts_now, normalize_8h=False):
    """Strictly causal: uses ONLY funding settlements with fts < ts_now (strictly prior settled)."""
    fts = sym["fts"]
    if len(fts) == 0:
        return None, None, None
    idx = np.searchsorted(fts, ts_now, side="left") - 1
    if idx < 0:
        return None, None, None
    rate = float(sym["frt"][idx])
    iv_h = float(sym["fiv"][idx])
    if normalize_8h:
        rate = rate * (8.0 / iv_h)
    return rate, int(fts[idx]), iv_h

def generate_signals_for_symbol(inst_id, sym, btc_ctx, cfg):
    """Generate 4H signals strictly on closed bars <= i-1, restricted to 4H ∩ 30m intersection."""
    ts4, o4, h4, l4, c4 = sym["ts4"], sym["o4"], sym["h4"], sym["l4"], sym["c4"]
    ema55, rsi14, ll12, ll24, adv7, rvol20 = sym["ema55"], sym["rsi14"], sym["ll12"], sym["ll24"], sym["adv7"], sym["rvol20"]
    n = len(ts4)
    min_adv7 = cfg.get("min_adv7", 1_000_000.0)
    include_long02 = cfg.get("include_long02", False)
    include_short = cfg.get("include_short", True)
    funding_veto = cfg.get("funding_veto", False)
    min_fr = cfg.get("min_fr", -0.0002)
    norm_8h = cfg.get("funding_norm_8h", False)
    btc_dual = cfg.get("btc_dual", False)
    use_rvol = cfg.get("use_rvol", False)
    min_rvol = cfg.get("min_rvol", 1.15)
    time_stop_h = cfg.get("time_stop_h", 480)  # 480h = 20d default, 96h for C2/C4
    tp_pct = cfg.get("tp_pct", 0.05)
    sl_pct = cfg.get("sl_pct", 0.05)

    # Exact 4H ∩ 30m bounds
    t_lo = max(SPLITS["IS"][0], sym["ts30_min"])
    t_hi = min(SPLITS["FWD"][1], sym["ts30_max"] - H4_MS)

    sigs = []
    pending_l02 = None

    for i in range(360, n - 1):
        ts_i = int(ts4[i])
        if ts_i < t_lo or ts_i >= t_hi:
            pending_l02 = None
            continue
        p = i - 1
        if np.isnan(adv7[p]) or adv7[p] < min_adv7:
            pending_l02 = None
            continue

        # --- Optional Long02_C3 (only for B0_Combined_C3) ---
        if include_long02:
            if pending_l02 is not None:
                k = i - pending_l02["t_idx"]
                if k > 6 or c4[p] < pending_l02["l_ref"]:
                    pending_l02 = None
            if pending_l02 is not None:
                if not np.isnan(ema55[p]) and not np.isnan(rsi14[p]) and c4[p] > ema55[p] and 55.0 <= rsi14[p] <= 85.0:
                    l_ref = pending_l02["l_ref"]
                    pending_l02 = None
                    if btc_ctx["above200"].get(ts_i, False):
                        dist = (o4[i] - l_ref) / o4[i]
                        if 0.0005 <= dist <= 0.10:
                            sigs.append({
                                "symbol": inst_id, "side": "LONG", "signal_ts": ts_i, "bar4_idx": i,
                                "limit_px": float(l_ref), "sl_px": float(l_ref * 0.96), "tp_px": float(l_ref * 1.025),
                                "ttl_ms": 6 * H4_MS, "time_stop_ms": 480 * 3_600_000,
                                "score": float(rsi14[p]), "prior_fr": None, "prior_fr_ts": None,
                            })
            if p >= 25 and not np.isnan(ll24[p - 1]):
                ref = ll24[p - 1]
                if l4[p] < ref and c4[p] > ref and c4[p] > o4[p]:
                    pending_l02 = {"t_idx": i, "l_ref": float(ref)}

        # --- Short OPT01 / Tia Modular ---
        if include_short:
            if btc_dual:
                ab200 = btc_ctx["above200"].get(ts_i, True)
                ab50 = btc_ctx["above50"].get(ts_i, True)
                r7 = btc_ctx["ret7d"].get(ts_i, 0.0)
                if ab200 and (ab50 or r7 >= -0.03):
                    continue
            else:
                if btc_ctx["above200"].get(ts_i, True):
                    continue
            if np.isnan(ema55[p]) or np.isnan(rsi14[p]) or np.isnan(ll12[p - 1]):
                continue
            if c4[p] >= ema55[p] or not (20.0 <= rsi14[p] <= 40.0):
                continue
            if use_rvol and (np.isnan(rvol20[p]) or rvol20[p] < min_rvol):
                continue
            p_fr, p_fr_ts, p_fr_iv = get_prior_settled_funding(sym, ts_i, normalize_8h=norm_8h)
            if funding_veto:
                if p_fr is None or p_fr < min_fr:
                    continue
            rng = h4[p] - l4[p]
            if rng <= 0 or (c4[p] - l4[p]) / rng > 0.35:
                continue
            pl = ll12[p - 1]
            if not (c4[p] < pl and o4[i] < pl):
                continue
            dist = (pl - o4[i]) / o4[i]
            if 0.002 <= dist <= 0.08:
                sigs.append({
                    "symbol": inst_id, "side": "SHORT", "signal_ts": ts_i, "bar4_idx": i,
                    "limit_px": float(pl), "sl_px": float(pl * (1.0 + sl_pct)), "tp_px": float(pl * (1.0 - tp_pct)),
                    "ttl_ms": 6 * H4_MS, "time_stop_ms": time_stop_h * 3_600_000,
                    "score": float(-rsi14[p] + (10.0 * min(rvol20[p], 3.0) if use_rvol else 0.0)),
                    "prior_fr": p_fr, "prior_fr_ts": p_fr_ts, "prior_fr_iv": p_fr_iv,
                })
    return sigs

def run_chronological_replay(symbols, btc_ctx, cfg, mode="30m_touch", init_eq=10000.0):
    """
    True chronological event-driven portfolio & capital simulator.
    mode:
      - '4h_touch': 4H bars, touch fill, conservative fill-bar SL only
      - '30m_touch': 30m bars, touch fill, conservative fill-bar SL only
      - '30m_cross': 30m bars, strict cross-through (h30 > limit_px for SHORT)
      - '30m_postonly': 30m bars, touch fill, reject if placement bar opens at/beyond limit_px
    Supports optional R2B controls:
      - btc_spike_thresh (e.g. 0.03), btc_spike_cooldown_4h (e.g. 3)
      - dynamic_slot_dd_pct (e.g. 0.05 -> drop max_slots to dynamic_slot_low)
      - max_slots (default 12), slot_counts_pending (default True -> open + pending <= max_slots)
    """
    t0 = time.time()
    use_30m = mode.startswith("30m")
    strict_cross = (mode == "30m_cross")
    post_only = (mode == "30m_postonly")
    step_ms = M30_MS if use_30m else H4_MS
    max_slots_base = int(cfg.get("max_slots", 12))
    slot_counts_pending = bool(cfg.get("slot_counts_pending", True))
    daily_loss_limit = float(cfg.get("daily_loss_limit", 600.0))
    btc_spike_thresh = cfg.get("btc_spike_thresh", None)
    btc_spike_cd_ms = int(cfg.get("btc_spike_cooldown_4h", 3)) * H4_MS
    dyn_dd_pct = cfg.get("dynamic_slot_dd_pct", None)
    dyn_slot_low = int(cfg.get("dynamic_slot_low", 6))

    # 1. Generate all 4H signals per timestamp
    sigs_by_ts = {}
    total_raw_signals = 0
    for inst_id, sym in symbols.items():
        for s in generate_signals_for_symbol(inst_id, sym, btc_ctx, cfg):
            sigs_by_ts.setdefault(s["signal_ts"], []).append(s)
            total_raw_signals += 1
    for ts_k in sigs_by_ts:
        sigs_by_ts[ts_k].sort(key=lambda x: (-x["score"], x["symbol"]))

    # 2. Build fast timestamp-to-index lookup per symbol (pointer-based chronological sweep)
    start_ms = SPLITS["IS"][0]
    end_ms = SPLITS["FWD"][1]
    sym_ptr = {k: 0 for k in symbols}
    ts_key = "ts30" if use_30m else "ts4"
    o_key, h_key, l_key, c_key = ("o30", "h30", "l30", "c30") if use_30m else ("o4", "h4", "l4", "c4")

    # Advance initial pointers to >= start_ms
    for k, sym in symbols.items():
        sym_ptr[k] = int(np.searchsorted(sym[ts_key], start_ms, side="left"))

    # Portfolio state
    cash_1x = init_eq
    cash_2x = init_eq
    peak_mtm_1x = init_eq
    pending = []   # list of active limit orders
    open_pos = []  # list of open positions
    closed_trades = []
    funding_ledger = []
    daily_realized_1x = {}
    eq_curve_daily = []  # (day_str, ts_ms, eq_1x, eq_2x, open_n, pend_n, used_margin)

    # Diagnostics
    post_only_rejected = 0
    ambiguous_bars = 0
    ambiguous_best_delta_1x = 0.0
    missing_funding_trades = 0
    spike_pause_until = 0
    spike_triggers = 0
    slot_sum = 0
    slot_steps = 0

    cur_ts = start_ms
    while cur_ts < end_ms:
        cur_day = cur_ts // DAY_MS

        # Check BTC spike circuit breaker on 4H boundary (using strictly closed bar <= cur_ts - H4_MS)
        if btc_spike_thresh is not None and (cur_ts % H4_MS == 0):
            br = btc_ctx["bar_ret"].get(cur_ts, 0.0)
            r12 = btc_ctx["ret12h"].get(cur_ts, 0.0)
            if br >= btc_spike_thresh or r12 >= (btc_spike_thresh * 1.5):
                spike_pause_until = cur_ts + btc_spike_cd_ms
                spike_triggers += 1
                # Cancel unfilled pending short orders on spike trigger
                pending = [po for po in pending if po["side"] != "SHORT"]

        # Helper to fetch bar at cur_ts for symbol k (strictly O(1) pointer advance)
        def get_bar(k):
            sym = symbols[k]
            ta = sym[ts_key]
            idx = sym_ptr[k]
            n_ta = len(ta)
            while idx < n_ta and ta[idx] < cur_ts:
                idx += 1
            sym_ptr[k] = idx
            if idx < n_ta and ta[idx] == cur_ts:
                return float(sym[o_key][idx]), float(sym[h_key][idx]), float(sym[l_key][idx]), float(sym[c_key][idx])
            return None

        # A. Place new signals arriving at cur_ts (4H boundary)
        if cur_ts in sigs_by_ts:
            # Determine dynamic slot cap
            cur_max_slots = max_slots_base
            if dyn_dd_pct is not None and peak_mtm_1x > 0:
                # Use latest realized+unrealized proxy (cash_1x approx or updated below)
                dd_now = (peak_mtm_1x - cash_1x) / peak_mtm_1x
                if dd_now >= dyn_dd_pct:
                    cur_max_slots = dyn_slot_low

            paused_daily = daily_realized_1x.get(cur_day, 0.0) <= -daily_loss_limit
            paused_spike = (cur_ts < spike_pause_until)

            if not paused_daily:
                occ_syms = {p["symbol"] for p in open_pos} | {o["symbol"] for o in pending}
                used_margin = sum(p["notional"] / 10.0 for p in open_pos) + sum(o["notional"] / 10.0 for o in pending)
                for s in sigs_by_ts[cur_ts]:
                    if paused_spike and s["side"] == "SHORT":
                        continue
                    active_slots = (len(open_pos) + len(pending)) if slot_counts_pending else len(open_pos)
                    if active_slots >= cur_max_slots:
                        break
                    if s["symbol"] in occ_syms:
                        continue
                    bar = get_bar(s["symbol"])
                    if bar is None:
                        continue
                    bo, bh, bl, bc = bar
                    # Post-only check at order placement
                    if post_only:
                        if (s["side"] == "SHORT" and bo >= s["limit_px"]) or (s["side"] == "LONG" and bo <= s["limit_px"]):
                            post_only_rejected += 1
                            continue
                    sl_dist = abs(s["sl_px"] - s["limit_px"]) / s["limit_px"]
                    if sl_dist < 0.005 or sl_dist > 0.25:
                        continue
                    notional = min(150.0 / (sl_dist + 0.0012), 15000.0)
                    req_margin = notional / 10.0
                    if used_margin + req_margin > max(cash_1x, 0.0):
                        continue
                    ord_obj = dict(s)
                    ord_obj["notional"] = notional
                    ord_obj["expire_ts"] = cur_ts + s["ttl_ms"]
                    pending.append(ord_obj)
                    occ_syms.add(s["symbol"])
                    used_margin += req_margin

        # B. Process pending limit orders on bar cur_ts
        next_pending = []
        newly_filled = []
        for ord_o in pending:
            if cur_ts >= ord_o["expire_ts"]:
                continue
            bar = get_bar(ord_o["symbol"])
            if bar is None:
                next_pending.append(ord_o)
                continue
            bo, bh, bl, bc = bar
            lim = ord_o["limit_px"]
            filled = False
            if ord_o["side"] == "SHORT":
                filled = (bh > lim) if strict_cross else (bh >= lim)
                fill_px = max(bo, lim) if bo > lim else lim
            else:
                filled = (bl < lim) if strict_cross else (bl <= lim)
                fill_px = min(bo, lim) if bo < lim else lim

            if filled:
                # If slot_counts_pending=False, enforce open_pos cap at fill time
                if (not slot_counts_pending) and len(open_pos) + len(newly_filled) >= max_slots_base:
                    continue
                pos = {
                    "symbol": ord_o["symbol"], "side": ord_o["side"],
                    "signal_ts": ord_o["signal_ts"], "fill_ts": cur_ts,
                    "fill_px": fill_px, "sl_px": ord_o["sl_px"], "tp_px": ord_o["tp_px"],
                    "notional": ord_o["notional"], "time_stop_ts": cur_ts + ord_o["time_stop_ms"],
                    "prior_fr": ord_o.get("prior_fr"), "prior_fr_ts": ord_o.get("prior_fr_ts"),
                    "just_filled": True,
                }
                newly_filled.append(pos)
            else:
                next_pending.append(ord_o)
        pending = next_pending
        open_pos.extend(newly_filled)

        # C. Process open positions (SL / TP / Time-Stop) on bar cur_ts
        next_open = []
        unrealized_sum = 0.0
        for pos in open_pos:
            bar = get_bar(pos["symbol"])
            if bar is None:
                next_open.append(pos)
                continue
            bo, bh, bl, bc = bar
            side = pos["side"]
            fpx = pos["fill_px"]
            just_filled = pos.pop("just_filled", False)

            hit_sl = (bh >= pos["sl_px"]) if side == "SHORT" else (bl <= pos["sl_px"])
            hit_tp = (bl <= pos["tp_px"]) if side == "SHORT" else (bh >= pos["tp_px"])
            hit_ts = (cur_ts >= pos["time_stop_ts"])

            # Strict conservative: on fill bar, TP cannot trigger; if both SL & TP touch on any bar, SL wins!
            if just_filled:
                hit_tp = False
            elif hit_sl and hit_tp:
                ambiguous_bars += 1
                # Compute delta if TP had won instead of SL
                tp_gross = ((fpx - pos["tp_px"]) / fpx if side == "SHORT" else (pos["tp_px"] - fpx) / fpx) * pos["notional"]
                sl_gross = ((fpx - pos["sl_px"]) / fpx if side == "SHORT" else (pos["sl_px"] - fpx) / fpx) * pos["notional"]
                ambiguous_best_delta_1x += (tp_gross - sl_gross) + 0.0008 * pos["notional"]

            ex_reason = None
            ex_px = None
            is_maker_exit = False
            if hit_sl:
                ex_reason = "sl_fill_bar" if just_filled else "sl"
                ex_px = pos["sl_px"]
                is_maker_exit = False
            elif hit_tp:
                ex_reason = "tp"
                ex_px = pos["tp_px"]
                is_maker_exit = True
            elif hit_ts:
                ex_reason = "time_stop"
                ex_px = bc
                is_maker_exit = False

            if ex_reason is not None:
                exit_ts = cur_ts + step_ms  # closed at end of bar cur_ts
                gross_ret = ((fpx - ex_px) / fpx) if side == "SHORT" else ((ex_px - fpx) / fpx)
                gross_usdt = gross_ret * pos["notional"]

                # Real multi-cadence funding strictly in (fill_ts, exit_ts]
                sym = symbols[pos["symbol"]]
                fts, frt = sym["fts"], sym["frt"]
                i0 = np.searchsorted(fts, pos["fill_ts"], side="right")
                i1 = np.searchsorted(fts, exit_ts, side="right")
                n_fund_ev = int(i1 - i0)
                if n_fund_ev > 0:
                    sum_r = float(np.sum(frt[i0:i1]))
                    fund_usdt = (sum_r if side == "SHORT" else -sum_r) * pos["notional"]
                    # Log individual funding events for audit
                    if cfg.get("log_funding_detail", False):
                        for fi in range(i0, i1):
                            rt = float(frt[fi])
                            funding_ledger.append({
                                "symbol": pos["symbol"], "side": side, "fill_ts": pos["fill_ts"],
                                "fund_ts": int(fts[fi]), "rate": rt,
                                "fund_usdt": round((rt if side == "SHORT" else -rt) * pos["notional"], 4),
                            })
                else:
                    fund_usdt = 0.0
                    if (exit_ts - pos["fill_ts"]) >= 8 * 3_600_000:
                        missing_funding_trades += 1

                # Itemized costs (1x): maker fee 2bps, taker fee 5bps, slippage 5bps (only on taker)
                entry_fee_1x = 0.0002 * pos["notional"]
                entry_slip_1x = 0.0
                exit_fee_1x = (0.0002 if is_maker_exit else 0.0005) * pos["notional"]
                exit_slip_1x = (0.0 if is_maker_exit else 0.0005) * pos["notional"]
                total_fee_1x = entry_fee_1x + exit_fee_1x
                total_slip_1x = entry_slip_1x + exit_slip_1x
                cost_1x = total_fee_1x + total_slip_1x
                cost_2x = 2.0 * cost_1x  # ONLY fees + slippage doubled; funding NEVER doubled!

                net_1x = gross_usdt + fund_usdt - cost_1x
                net_2x = gross_usdt + fund_usdt - cost_2x
                cash_1x += net_1x
                cash_2x += net_2x
                d_ex = exit_ts // DAY_MS
                daily_realized_1x[d_ex] = daily_realized_1x.get(d_ex, 0.0) + net_1x

                closed_trades.append({
                    "symbol": pos["symbol"], "side": side,
                    "signal_ts": pos["signal_ts"], "fill_ts": pos["fill_ts"], "exit_ts": exit_ts,
                    "fill_px": round(fpx, 8), "sl_px": round(pos["sl_px"], 8), "tp_px": round(pos["tp_px"], 8),
                    "exit_px": round(ex_px, 8), "exit_reason": ex_reason,
                    "notional": round(pos["notional"], 2), "hold_h": round((exit_ts - pos["fill_ts"]) / 3_600_000.0, 2),
                    "n_fund_events": n_fund_ev,
                    "gross_usdt": round(gross_usdt, 4), "fee_1x": round(total_fee_1x, 4),
                    "slip_1x": round(total_slip_1x, 4), "fund_usdt": round(fund_usdt, 4),
                    "net_1x": round(net_1x, 4), "net_2x": round(net_2x, 4),
                    "prior_fr": pos.get("prior_fr"), "prior_fr_ts": pos.get("prior_fr_ts"),
                })
            else:
                # Mark-to-Market unrealized PnL at bar close
                u_ret = ((fpx - bc) / fpx) if side == "SHORT" else ((bc - fpx) / fpx)
                unrealized_sum += u_ret * pos["notional"]
                next_open.append(pos)

        open_pos = next_open
        mtm_1x = cash_1x + unrealized_sum
        mtm_2x = cash_2x + unrealized_sum
        if mtm_1x > peak_mtm_1x:
            peak_mtm_1x = mtm_1x
        slot_sum += len(open_pos)
        slot_steps += 1

        # Record daily MTM equity snapshot at 00:00 UTC
        if cur_ts % DAY_MS == 0:
            eq_curve_daily.append({
                "date_utc": datetime.datetime.utcfromtimestamp(cur_ts / 1000.0).strftime("%Y-%m-%d"),
                "ts_ms": cur_ts,
                "mtm_eq_1x": round(mtm_1x, 2),
                "mtm_eq_2x": round(mtm_2x, 2),
                "realized_eq_1x": round(cash_1x, 2),
                "open_pos": len(open_pos),
                "pending_ord": len(pending),
            })

        cur_ts += step_ms

    # Compute comprehensive split metrics including TRUE MTM MaxDD (USDT, %, and Duration days)
    def split_metrics(s_ms, e_ms):
        sub = [t for t in closed_trades if s_ms <= t["fill_ts"] < e_ms]
        eq_sub = [e for e in eq_curve_daily if s_ms <= e["ts_ms"] < e_ms]
        months = max(1e-6, (e_ms - s_ms) / (30.4375 * DAY_MS))
        n = len(sub)
        if n == 0:
            return {"n": 0, "tpm": 0.0, "wr": 0.0, "net_1x": 0.0, "net_2x": 0.0, "exp_1x": 0.0, "exp_2x": 0.0,
                    "pf_1x": 0.0, "pf_2x": 0.0, "gross": 0.0, "fee_1x": 0.0, "slip_1x": 0.0, "fund": 0.0,
                    "mtm_mdd_1x_u": 0.0, "mtm_mdd_1x_pct": 0.0, "mtm_mdd_2x_u": 0.0, "mtm_mdd_dur_d": 0}
        n1 = np.array([t["net_1x"] for t in sub], dtype=np.float64)
        n2 = np.array([t["net_2x"] for t in sub], dtype=np.float64)
        def _pf(a):
            pos, neg = np.sum(a[a > 0]), -np.sum(a[a < 0])
            return round(float(pos / neg), 3) if neg > 1e-9 else (99.0 if pos > 0 else 0.0)
        # True MTM MaxDD & Duration from daily MTM equity curve
        def _mtm_dd(vals):
            if len(vals) < 2:
                return 0.0, 0.0, 0
            pk = vals[0]
            max_u, max_p, cur_dur, max_dur = 0.0, 0.0, 0, 0
            for v in vals:
                if v >= pk:
                    pk = v
                    cur_dur = 0
                else:
                    cur_dur += 1
                    dd_u = pk - v
                    dd_p = (dd_u / pk * 100.0) if pk > 0 else 0.0
                    if dd_u > max_u: max_u = dd_u
                    if dd_p > max_p: max_p = dd_p
                    if cur_dur > max_dur: max_dur = cur_dur
            return round(float(max_u), 2), round(float(max_p), 2), int(max_dur)

        mdd1_u, mdd1_p, dur1 = _mtm_dd([e["mtm_eq_1x"] for e in eq_sub])
        mdd2_u, mdd2_p, dur2 = _mtm_dd([e["mtm_eq_2x"] for e in eq_sub])
        return {
            "n": n, "tpm": round(n / months, 1), "wr": round(float(np.mean(n1 > 0)) * 100.0, 2),
            "net_1x": round(float(np.sum(n1)), 2), "net_2x": round(float(np.sum(n2)), 2),
            "exp_1x": round(float(np.mean(n1)), 2), "exp_2x": round(float(np.mean(n2)), 2),
            "pf_1x": _pf(n1), "pf_2x": _pf(n2),
            "gross": round(float(sum(t["gross_usdt"] for t in sub)), 2),
            "fee_1x": round(float(sum(t["fee_1x"] for t in sub)), 2),
            "slip_1x": round(float(sum(t["slip_1x"] for t in sub)), 2),
            "fund": round(float(sum(t["fund_usdt"] for t in sub)), 2),
            "mtm_mdd_1x_u": mdd1_u, "mtm_mdd_1x_pct": mdd1_p, "mtm_mdd_2x_u": mdd2_u, "mtm_mdd_dur_d": dur1,
        }

    splits_out = {k: split_metrics(s, e) for k, (s, e) in SPLITS.items()}
    # Monthly PnL breakdown
    monthly = {}
    for t in closed_trades:
        ym = datetime.datetime.utcfromtimestamp(t["fill_ts"] / 1000.0).strftime("%Y-%m")
        m = monthly.setdefault(ym, {"n": 0, "net_1x": 0.0, "net_2x": 0.0, "fund": 0.0})
        m["n"] += 1
        m["net_1x"] = round(m["net_1x"] + t["net_1x"], 2)
        m["net_2x"] = round(m["net_2x"] + t["net_2x"], 2)
        m["fund"] = round(m["fund"] + t["fund_usdt"], 2)

    # Symbol stats: traded vs profitable
    sym_pnl = {}
    for t in closed_trades:
        sym_pnl[t["symbol"]] = sym_pnl.get(t["symbol"], 0.0) + t["net_1x"]

    summary = {
        "mode": mode, "raw_signals": total_raw_signals, "closed_trades": len(closed_trades),
        "avg_open_positions": round(slot_sum / max(1, slot_steps), 3),
        "post_only_rejected": post_only_rejected,
        "ambiguous_bars": ambiguous_bars, "ambiguous_best_delta_1x": round(ambiguous_best_delta_1x, 2),
        "missing_funding_trades": missing_funding_trades,
        "spike_triggers": spike_triggers,
        "unique_symbols_traded": len(sym_pnl),
        "profitable_symbols_count": sum(1 for v in sym_pnl.values() if v > 0),
        "splits": splits_out,
        "monthly_pnl": dict(sorted(monthly.items())),
        "runtime_s": round(time.time() - t0, 2),
    }
    return summary, closed_trades, eq_curve_daily, funding_ledger

def run_truncation_proof(symbols, btc_ctx):
    """Part 3: Prove zero-lookahead on 5 symbols by truncating future data at 2025-06-01."""
    cut_ms = _ms("2025-06-01")
    cfg = {"funding_veto": True, "min_fr": -0.0002, "btc_dual": True, "time_stop_h": 96}
    tested = sorted(symbols.keys())[:5]
    for inst_id in tested:
        sym = symbols[inst_id]
        s_full = [s for s in generate_signals_for_symbol(inst_id, sym, btc_ctx, cfg) if s["signal_ts"] < cut_ms]
        # Truncate all arrays strictly < cut_ms and recompute indicators from scratch
        m4 = sym["ts4"] < cut_ms
        c4_t, l4_t, vq4_t = sym["c4"][m4], sym["l4"][m4], sym["vq4"][m4]
        mf = sym["fts"] < cut_ms
        sym_t = {
            "ts4": sym["ts4"][m4], "o4": sym["o4"][m4], "h4": sym["h4"][m4], "l4": l4_t, "c4": c4_t, "vq4": vq4_t,
            "ts30": sym["ts30"], "o30": sym["o30"], "h30": sym["h30"], "l30": sym["l30"], "c30": sym["c30"],
            "fts": sym["fts"][mf], "frt": sym["frt"][mf], "fiv": sym["fiv"][mf],
            "ema55": ema_arr(c4_t, 55), "rsi14": rsi_wilder(c4_t, 14),
            "ll12": rolling_min(l4_t, 12), "ll24": rolling_min(l4_t, 24),
            "adv7": rolling_mean(vq4_t, 42) * 6.0, "rvol20": vq4_t / np.maximum(rolling_mean(vq4_t, 20), 1e-9),
            "ts30_min": sym["ts30_min"], "ts30_max": sym["ts30_max"],
        }
        s_trunc = generate_signals_for_symbol(inst_id, sym_t, btc_ctx, cfg)
        assert len(s_full) == len(s_trunc), f"Lookahead on {inst_id}: {len(s_full)} vs {len(s_trunc)}"
        for a, b in zip(s_full, s_trunc):
            assert a["signal_ts"] == b["signal_ts"] and abs(a["limit_px"] - b["limit_px"]) < 1e-12
    return {"passed": True, "symbols_tested": tested, "cut_utc": "2025-06-01 00:00 UTC"}

def main():
    symbols, btc_ctx = load_full_dataset()
    trunc_res = run_truncation_proof(symbols, btc_ctx)
    print(f"ZERO-LOOKAHEAD TRUNCATION PROOF PASSED: {trunc_res['symbols_tested']}")

    # R2A Experiment Matrix (all on identical 4H ∩ 30m intersection, chronological portfolio sim)
    r2a_runs = [
        ("B0_Combined_C3_4H",      {"include_long02": True,  "include_short": True}, "4h_touch"),
        ("B0_Combined_C3_30m",     {"include_long02": True,  "include_short": True, "log_funding_detail": True}, "30m_touch"),
        ("B0_OPT01_Short_4H",      {"include_long02": False, "include_short": True}, "4h_touch"),
        ("B0_OPT01_Short_30m",     {"include_long02": False, "include_short": True, "log_funding_detail": True}, "30m_touch"),
        ("S1_FundVeto_30m",        {"funding_veto": True, "min_fr": -0.0002}, "30m_touch"),
        ("S5_BTCDual_30m",         {"btc_dual": True}, "30m_touch"),
        ("S3_TimeStop96h_30m",     {"time_stop_h": 96}, "30m_touch"),
        ("C2_MAIN_4H",             {"funding_veto": True, "min_fr": -0.0002, "btc_dual": True, "time_stop_h": 96}, "4h_touch"),
        ("C2_MAIN_30m_touch",      {"funding_veto": True, "min_fr": -0.0002, "btc_dual": True, "time_stop_h": 96, "log_funding_detail": True}, "30m_touch"),
        ("C2_MAIN_30m_cross",      {"funding_veto": True, "min_fr": -0.0002, "btc_dual": True, "time_stop_h": 96}, "30m_cross"),
        ("C2_MAIN_30m_postonly",   {"funding_veto": True, "min_fr": -0.0002, "btc_dual": True, "time_stop_h": 96}, "30m_postonly"),
        ("C2_MAIN_30m_8hNormFR",   {"funding_veto": True, "min_fr": -0.0002, "funding_norm_8h": True, "btc_dual": True, "time_stop_h": 96}, "30m_touch"),
        ("C4_DEFENSIVE_4H",        {"funding_veto": True, "min_fr": -0.0002, "btc_dual": True, "time_stop_h": 96, "use_rvol": True, "min_rvol": 1.15}, "4h_touch"),
        ("C4_DEFENSIVE_30m_touch", {"funding_veto": True, "min_fr": -0.0002, "btc_dual": True, "time_stop_h": 96, "use_rvol": True, "min_rvol": 1.15, "log_funding_detail": True}, "30m_touch"),
    ]

    all_summaries = {}
    export_keys = {"B0_Combined_C3_30m", "B0_OPT01_Short_30m", "C2_MAIN_30m_touch", "C4_DEFENSIVE_30m_touch"}
    c2_sample_trades = []

    print(f"\n{'Run':<24} | {'IS 1x':>7} {'PF':>4} | {'OOS 1x':>7} {'PF':>4} {'MDD$':>6} | {'FWD 1x':>7} {'PF':>4} {'MDD$':>6} | {'ALL 1x':>8} {'ALL 2x':>8} {'MDD$':>6} {'MDD%':>5} {'Dur':>3} | {'Fund':>6} {'Amb':>3}")
    print("-" * 148)
    for name, cfg, mode in r2a_runs:
        summ, trades, eq_d, fund_l = run_chronological_replay(symbols, btc_ctx, cfg, mode=mode)
        all_summaries[name] = summ
        s_is, s_oo, s_fw, s_al = summ["splits"]["IS"], summ["splits"]["OOS"], summ["splits"]["FWD"], summ["splits"]["ALL"]
        print(f"{name:<24} | {s_is['net_1x']:7.0f} {s_is['pf_1x']:4.2f} | {s_oo['net_1x']:7.0f} {s_oo['pf_1x']:4.2f} {s_oo['mtm_mdd_1x_u']:6.0f} | {s_fw['net_1x']:7.0f} {s_fw['pf_1x']:4.2f} {s_fw['mtm_mdd_1x_u']:6.0f} | {s_al['net_1x']:8.0f} {s_al['net_2x']:8.0f} {s_al['mtm_mdd_1x_u']:6.0f} {s_al['mtm_mdd_1x_pct']:5.1f} {s_al['mtm_mdd_dur_d']:3d} | {s_al['fund']:6.0f} {summ['ambiguous_bars']:3d}")

        if name in export_keys:
            # Export per-trade CSV, daily MTM equity CSV, and funding detail CSV
            if trades:
                with open(os.path.join(R2_OUT, f"trades_{name}.csv"), "w", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=list(trades[0].keys()))
                    w.writeheader(); w.writerows(trades)
            if eq_d:
                with open(os.path.join(R2_OUT, f"equity_daily_{name}.csv"), "w", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=list(eq_d[0].keys()))
                    w.writeheader(); w.writerows(eq_d)
            if fund_l:
                with open(os.path.join(R2_OUT, f"funding_detail_{name}.csv"), "w", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=list(fund_l[0].keys()))
                    w.writeheader(); w.writerows(fund_l)
            if name == "C2_MAIN_30m_touch":
                # Pick 3 boundary trace examples: normal, funding-boundary (signal_ts % 8h == 0), time_stop exit
                for t in trades:
                    if len(c2_sample_trades) == 0 and t["exit_reason"] == "tp" and t["n_fund_events"] >= 1:
                        c2_sample_trades.append({"type": "normal_tp_with_funding", **t})
                    elif len(c2_sample_trades) == 1 and (t["signal_ts"] % (8 * 3_600_000) == 0) and t["prior_fr_ts"] is not None:
                        c2_sample_trades.append({"type": "funding_settlement_boundary", **t})
                    elif len(c2_sample_trades) == 2 and t["exit_reason"] == "time_stop":
                        c2_sample_trades.append({"type": "time_stop_96h_boundary", **t})

    out = {
        "truncation_proof": trunc_res,
        "r2a_summaries": all_summaries,
        "boundary_trade_examples": c2_sample_trades,
    }
    with open(os.path.join(R2_OUT, "r2a_results.json"), "w") as f:
        json.dump(out, f, indent=2)
    print(f"\nSaved R2A results & CSVs to {R2_OUT}")

if __name__ == "__main__":
    main()
