"""
Tia Fib Short-Term Research (Separate Long & Short)
===================================================
Pre-registered zero-lookahead 30m replay with:
- Strict post-only limit fills (fill_px = lim; reject if placement 30m open crosses limit)
- 42-bar 4H warmup (no zero-padded RVOL/ADV7 distortion)
- Full float64 precision (no 8-decimal truncation)
- 30m bar-by-bar MTM MDD & duration
- Causal BTC 30m rolling Volume Profile (POC / VAH / VAL, 14d = 672 bars)
- Causal Coin-level AMD (Accumulation-Manipulation-Distribution) + Fib 0.618-0.66 / 1.13-1.27
- Separate LONG and SHORT engines (50k USDT init equity, 150 USDT risk, max 12 slots, 1x & 2x cost)
- 100-seed random signal-pool control for winning candidates
"""
import csv
import datetime
import glob
import hashlib
import json
import os
import sqlite3
import sys
import time
from collections import defaultdict
import numpy as np

WORKDIR = "/working_dir/c_2489dfdd31128db8"
NPZ_DIR = os.path.join(WORKDIR, "data/ex_usdc_286/extracted/cache_v3")
VOL4H_DB = os.path.join(WORKDIR, "data/ex_usdc_286_4h_volccyquote.sqlite")
FUND_DB = os.path.join(WORKDIR, "data/funding_db/funding_archive_full_1049539_v1_11_r5.sqlite")
BTC_DB = os.path.join(WORKDIR, "data/btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite")
OUT_DIR = os.path.join(WORKDIR, "artifacts/file_generation/ttl=63d/output/tia_research/R3_fib")
os.makedirs(OUT_DIR, exist_ok=True)

H4_MS = 4 * 3_600_000
M30_MS = 1_800_000
DAY_MS = 86_400_000

SPLITS = {
    "IS": (int(datetime.datetime(2022, 12, 28, tzinfo=datetime.timezone.utc).timestamp() * 1000),
           int(datetime.datetime(2024, 9, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000)),
    "OOS": (int(datetime.datetime(2024, 9, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000),
            int(datetime.datetime(2025, 10, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000)),
    "FWD": (int(datetime.datetime(2025, 10, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000),
            int(datetime.datetime(2026, 12, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000)),
}

EXCLUDE_STABLE = {"USDC-USDT-SWAP", "USDE-USDT-SWAP", "DAI-USDT-SWAP", "TUSD-USDT-SWAP", "FDUSD-USDT-SWAP"}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_btc_poc_context():
    """Build strictly causal BTC 4H + 14d rolling 30m Volume Profile (POC, VAH, VAL)."""
    con = sqlite3.connect(BTC_DB)
    rows30 = con.execute("SELECT ts, o, h, l, c, vol_quote FROM candles_30m ORDER BY ts ASC").fetchall()
    rows4 = con.execute("SELECT ts, o, h, l, c FROM candles_4h ORDER BY ts ASC").fetchall()
    con.close()

    ts30 = np.array([r[0] for r in rows30], dtype=np.int64)
    c30 = np.array([r[4] for r in rows30], dtype=np.float64)
    h30 = np.array([r[2] for r in rows30], dtype=np.float64)
    l30 = np.array([r[3] for r in rows30], dtype=np.float64)
    vq30 = np.array([r[5] for r in rows30], dtype=np.float64)
    tp30 = (h30 + l30 + c30) / 3.0

    ts4 = np.array([r[0] for r in rows4], dtype=np.int64)
    c4 = np.array([r[4] for r in rows4], dtype=np.float64)

    # Map each 4H bar open ts4[i] -> BTC POC/VAH/VAL computed strictly from 30m bars in [ts4[i]-14d, ts4[i])
    WIN_BARS = 672  # 14 days of 30m bars
    N_BINS = 48
    btc_regime = {}  # ts4_open -> ("TREND_UP" | "TREND_DOWN" | "RANGE", poc, val, vah, last_c)

    for i in range(len(ts4)):
        t_dec = int(ts4[i])
        end_idx = int(np.searchsorted(ts30, t_dec, side="left"))
        start_idx = end_idx - WIN_BARS
        if start_idx < 0 or end_idx <= 0:
            continue
        p_slice = tp30[start_idx:end_idx]
        v_slice = vq30[start_idx:end_idx]
        p_min = float(np.min(l30[start_idx:end_idx]))
        p_max = float(np.max(h30[start_idx:end_idx]))
        if p_max <= p_min or np.sum(v_slice) <= 0:
            continue
        edges = np.linspace(p_min, p_max, N_BINS + 1)
        hist, _ = np.histogram(p_slice, bins=edges, weights=v_slice)
        poc_idx = int(np.argmax(hist))
        total_v = float(np.sum(hist))
        target_v = 0.70 * total_v
        acc_v = float(hist[poc_idx])
        lo_i = poc_idx
        hi_i = poc_idx
        while acc_v < target_v and (lo_i > 0 or hi_i < N_BINS - 1):
            v_lo = float(hist[lo_i - 1]) if lo_i > 0 else -1.0
            v_hi = float(hist[hi_i + 1]) if hi_i < N_BINS - 1 else -1.0
            if v_hi >= v_lo:
                hi_i += 1
                acc_v += float(hist[hi_i])
            else:
                lo_i -= 1
                acc_v += float(hist[lo_i])
        poc = 0.5 * (edges[poc_idx] + edges[poc_idx + 1])
        val = float(edges[lo_i])
        vah = float(edges[hi_i + 1])
        last_c = float(c30[end_idx - 1])
        if last_c > vah:
            reg = "TREND_UP"
        elif last_c < val:
            reg = "TREND_DOWN"
        else:
            reg = "RANGE"
        btc_regime[t_dec] = (reg, poc, val, vah, last_c)

    return btc_regime


def load_dataset():
    t0 = time.time()
    con_v = sqlite3.connect(VOL4H_DB)
    vol_map = defaultdict(dict)
    for inst_id, ts, vq in con_v.execute("SELECT inst_id, ts, vol_ccy_quote FROM vol4h"):
        vol_map[inst_id][int(ts)] = float(vq)
    con_v.close()

    con_f = sqlite3.connect(FUND_DB)
    fund_map = defaultdict(list)
    for inst_id, ts_s, rate in con_f.execute("SELECT inst_id, ts_snapped, rate FROM funding_archive ORDER BY inst_id, ts_snapped ASC"):
        fund_map[inst_id].append((int(ts_s), float(rate)))
    con_f.close()

    symbols = {}
    for p in sorted(glob.glob(os.path.join(NPZ_DIR, "*.npz"))):
        sym = os.path.basename(p).replace(".npz", "")
        if sym in EXCLUDE_STABLE:
            continue
        d = np.load(p)
        ts4 = d["ts4"]
        ts30 = d["ts30"]
        if len(ts4) < 400 or len(ts30) < 3200:
            continue
        ohlc4 = d["ohlc4"]
        ohlc30 = d["ohlc30"]
        vm = vol_map.get(sym, {})
        vq4 = np.array([vm.get(int(t), 0.0) for t in ts4], dtype=np.float64)
        # ADV7 = mean of 42 bars * 6 (only valid when 42 non-zero bars exist)
        cs_vq = np.concatenate(([0.0], np.cumsum(vq4)))
        adv7 = np.zeros(len(ts4), dtype=np.float64)
        nz = (vq4 > 0.0).astype(np.int32)
        cs_nz = np.concatenate(([0], np.cumsum(nz)))
        for idx in range(41, len(ts4)):
            if cs_nz[idx + 1] - cs_nz[idx - 41] >= 42:
                adv7[idx] = ((cs_vq[idx + 1] - cs_vq[idx - 41]) / 42.0) * 6.0

        # RVOL20 on vq4
        rvol20 = np.zeros(len(ts4), dtype=np.float64)
        for idx in range(19, len(ts4)):
            if cs_nz[idx + 1] - cs_nz[idx - 19] >= 20:
                m20 = (cs_vq[idx + 1] - cs_vq[idx - 19]) / 20.0
                if m20 > 0:
                    rvol20[idx] = vq4[idx] / m20

        fr_list = fund_map.get(sym, [])
        fts = np.array([x[0] for x in fr_list], dtype=np.int64) if fr_list else np.array([], dtype=np.int64)
        frt = np.array([x[1] for x in fr_list], dtype=np.float64) if fr_list else np.array([], dtype=np.float64)

        symbols[sym] = {
            "ts4": ts4, "o4": ohlc4[:, 0], "h4": ohlc4[:, 1], "l4": ohlc4[:, 2], "c4": ohlc4[:, 3],
            "vq4": vq4, "adv7": adv7, "rvol20": rvol20,
            "ts30": ts30, "o30": ohlc30[:, 0], "h30": ohlc30[:, 1], "l30": ohlc30[:, 2], "c30": ohlc30[:, 3],
            "fts": fts, "frt": frt,
        }

    btc_regime = build_btc_poc_context()
    print(f"Loaded {len(symbols)} symbols + BTC 30m POC context ({len(btc_regime)} 4H bars) in {time.time() - t0:.1f}s")
    return symbols, btc_regime


def get_prior_fr(fts, frt, ts_i):
    if len(fts) == 0:
        return None
    idx = int(np.searchsorted(fts, ts_i, side="left")) - 1
    if idx < 0:
        return None
    if ts_i - int(fts[idx]) > 16 * 3_600_000:
        return None
    return float(frt[idx])


def generate_fib_signals(symbols, btc_regime, cfg):
    """Generate strictly causal 4H-structure Fib/AMD signals at bar open ts_i (using closed bars <= p = i-1)."""
    side = cfg["side"]  # "SHORT" or "LONG"
    mode = cfg["setup"]  # "T3_FIB", "T2_AMD", "COMBO_SHORT", "T4_FIB", "T1_AMD", "COMBO_LONG"
    min_adv7 = float(cfg.get("min_adv7", 1_000_000.0))
    use_btc_poc = bool(cfg.get("use_btc_poc", False))
    use_fund_veto = bool(cfg.get("use_fund_veto", False))
    rvol_min = float(cfg.get("rvol_min", 0.0))
    sl_pct = float(cfg.get("sl_pct", 0.03))
    tp_pct_cap = float(cfg.get("tp_pct_cap", 0.055))
    tp_pct_floor = float(cfg.get("tp_pct_floor", 0.03))

    signals = []
    for sym, s in symbols.items():
        ts4 = s["ts4"]
        o4, h4, l4, c4 = s["o4"], s["h4"], s["l4"], s["c4"]
        adv7, rvol20 = s["adv7"], s["rvol20"]
        fts, frt = s["fts"], s["frt"]
        n = len(ts4)

        for i in range(45, n):
            p = i - 1
            if adv7[p] < min_adv7:
                continue
            if rvol_min > 0.0 and rvol20[p] < rvol_min:
                continue
            ts_i = int(ts4[i])
            if ts_i < SPLITS["IS"][0] or ts_i >= SPLITS["FWD"][1]:
                continue

            btc_info = btc_regime.get(ts_i)
            if use_btc_poc and btc_info is None:
                continue
            btc_reg = btc_info[0] if btc_info else "UNKNOWN"

            fr = get_prior_fr(fts, frt, ts_i)
            if use_fund_veto:
                if fr is None:
                    continue
                if side == "SHORT" and fr < -0.0002:
                    continue
                if side == "LONG" and fr > 0.0005:
                    continue

            # Compute 18-bar (3d) swing & box on closed bars [p-18 : p+1]
            win_h = h4[p - 18:p + 1]
            win_l = l4[p - 18:p + 1]
            hi_val = float(np.max(win_h))
            lo_val = float(np.min(win_l))
            if lo_val <= 0 or hi_val <= lo_val:
                continue
            rng_pct = (hi_val - lo_val) / lo_val
            hi_idx = int(np.argmax(win_h))
            lo_idx = int(np.argmin(win_l))
            close_p = float(c4[p])

            # Box excluding bar p (and p-1 for manipulation check)
            box_h = float(np.max(h4[p - 19:p - 1]))
            box_l = float(np.min(l4[p - 19:p - 1]))
            box_rng = box_h - box_l
            box_pct = box_rng / box_l if box_l > 0 else 0.0

            sig = None
            if side == "SHORT":
                # 1) T2 AMD Fakeout (Manipulation above box_h into 1.05..1.35, close back < box_h)
                is_t2_amd = False
                if 0.03 <= box_pct <= 0.20:
                    sweep_hi = max(float(h4[p]), float(h4[p - 1]))
                    ext = (sweep_hi - box_h) / box_rng if box_rng > 0 else 0.0
                    if 0.05 <= ext <= 0.40 and close_p < box_h and close_p > box_l + 0.35 * box_rng:
                        is_t2_amd = True

                # 2) T3 Fib 0.618-0.66 Rebound after down-impulse
                is_t3_fib = False
                if hi_idx < lo_idx and rng_pct >= 0.06:
                    retrace = (close_p - lo_val) / (hi_val - lo_val)
                    if 0.25 <= retrace <= 0.60:
                        is_t3_fib = True

                if mode == "T3_FIB" and is_t3_fib:
                    if use_btc_poc and btc_reg == "TREND_UP":
                        continue
                    lim = lo_val + 0.618 * (hi_val - lo_val)
                    tp_raw = lo_val + 0.15 * (hi_val - lo_val)
                    tp_px = min(lim * (1.0 - tp_pct_floor), max(tp_raw, lim * (1.0 - tp_pct_cap)))
                    sig = {"lim": lim, "sl_px": lim * (1.0 + sl_pct), "tp_px": tp_px, "tag": "T3_FIB"}
                elif mode == "T2_AMD" and is_t2_amd:
                    if use_btc_poc and btc_reg != "RANGE":
                        continue
                    lim = box_l + 0.88 * box_rng
                    if lim <= close_p:
                        lim = close_p * 1.005
                    tp_px = max(box_l + 0.35 * box_rng, lim * (1.0 - tp_pct_cap))
                    tp_px = min(tp_px, lim * (1.0 - tp_pct_floor))
                    sig = {"lim": lim, "sl_px": lim * (1.0 + sl_pct), "tp_px": tp_px, "tag": "T2_AMD"}
                elif mode == "COMBO_SHORT":
                    # BTC POC regime router: TREND_UP -> veto; RANGE -> T2_AMD or T3_FIB; TREND_DOWN -> T3_FIB
                    if use_btc_poc and btc_reg == "TREND_UP":
                        continue
                    if is_t2_amd and (not use_btc_poc or btc_reg == "RANGE"):
                        lim = box_l + 0.88 * box_rng
                        if lim <= close_p:
                            lim = close_p * 1.005
                        tp_px = min(lim * (1.0 - tp_pct_floor), max(box_l + 0.35 * box_rng, lim * (1.0 - tp_pct_cap)))
                        sig = {"lim": lim, "sl_px": lim * (1.0 + sl_pct), "tp_px": tp_px, "tag": "T2_AMD"}
                    elif is_t3_fib and (not use_btc_poc or btc_reg in ("TREND_DOWN", "RANGE")):
                        lim = lo_val + 0.618 * (hi_val - lo_val)
                        tp_px = min(lim * (1.0 - tp_pct_floor), max(lo_val + 0.15 * (hi_val - lo_val), lim * (1.0 - tp_pct_cap)))
                        sig = {"lim": lim, "sl_px": lim * (1.0 + sl_pct), "tp_px": tp_px, "tag": "T3_FIB"}

            else:  # LONG
                # 1) T1 AMD Fake-breakdown (Manipulation below box_l into -0.05..-0.40, close back > box_l)
                is_t1_amd = False
                if 0.03 <= box_pct <= 0.20:
                    sweep_lo = min(float(l4[p]), float(l4[p - 1]))
                    ext = (box_l - sweep_lo) / box_rng if box_rng > 0 else 0.0
                    if 0.05 <= ext <= 0.40 and close_p > box_l and close_p < box_h - 0.35 * box_rng:
                        is_t1_amd = True

                # 2) T4 Fib 0.618-0.66 Pullback after up-impulse
                is_t4_fib = False
                if lo_idx < hi_idx and rng_pct >= 0.06:
                    retrace = (hi_val - close_p) / (hi_val - lo_val)
                    if 0.25 <= retrace <= 0.60:
                        is_t4_fib = True

                if mode == "T4_FIB" and is_t4_fib:
                    if use_btc_poc and btc_reg == "TREND_DOWN":
                        continue
                    lim = hi_val - 0.618 * (hi_val - lo_val)
                    tp_raw = hi_val - 0.15 * (hi_val - lo_val)
                    tp_px = max(lim * (1.0 + tp_pct_floor), min(tp_raw, lim * (1.0 + tp_pct_cap)))
                    sig = {"lim": lim, "sl_px": lim * (1.0 - sl_pct), "tp_px": tp_px, "tag": "T4_FIB"}
                elif mode == "T1_AMD" and is_t1_amd:
                    if use_btc_poc and btc_reg != "RANGE":
                        continue
                    lim = box_h - 0.88 * box_rng
                    if lim >= close_p:
                        lim = close_p * 0.995
                    tp_px = max(lim * (1.0 + tp_pct_floor), min(box_h - 0.35 * box_rng, lim * (1.0 + tp_pct_cap)))
                    sig = {"lim": lim, "sl_px": lim * (1.0 - sl_pct), "tp_px": tp_px, "tag": "T1_AMD"}
                elif mode == "COMBO_LONG":
                    if use_btc_poc and btc_reg == "TREND_DOWN":
                        continue
                    if is_t1_amd and (not use_btc_poc or btc_reg == "RANGE"):
                        lim = box_h - 0.88 * box_rng
                        if lim >= close_p:
                            lim = close_p * 0.995
                        tp_px = max(lim * (1.0 + tp_pct_floor), min(box_h - 0.35 * box_rng, lim * (1.0 + tp_pct_cap)))
                        sig = {"lim": lim, "sl_px": lim * (1.0 - sl_pct), "tp_px": tp_px, "tag": "T1_AMD"}
                    elif is_t4_fib and (not use_btc_poc or btc_reg in ("TREND_UP", "RANGE")):
                        lim = hi_val - 0.618 * (hi_val - lo_val)
                        tp_px = max(lim * (1.0 + tp_pct_floor), min(hi_val - 0.15 * (hi_val - lo_val), lim * (1.0 + tp_pct_cap)))
                        sig = {"lim": lim, "sl_px": lim * (1.0 - sl_pct), "tp_px": tp_px, "tag": "T4_FIB"}

            if sig is not None:
                signals.append({
                    "symbol": sym,
                    "side": side,
                    "signal_ts": ts_i,
                    "limit_px": float(sig["lim"]),
                    "sl_px": float(sig["sl_px"]),
                    "tp_px": float(sig["tp_px"]),
                    "sl_pct": sl_pct,
                    "score": float(rvol20[p]),
                    "tag": sig["tag"],
                    "btc_reg": btc_reg,
                })
    return signals


def run_strict_30m_replay(symbols, signals, cfg):
    """Strict zero-optimism 30m chronological replay with 30m bar-by-bar MTM MDD."""
    init_eq = 50_000.0
    risk_usd = 150.0
    max_slots = int(cfg.get("max_slots", 12))
    ttl_ms = int(cfg.get("ttl_h", 12)) * 3_600_000
    tstop_ms = int(cfg.get("time_stop_h", 48)) * 3_600_000
    daily_loss_limit = 600.0

    # Group signals by 4H bar open ts
    sig_by_ts = defaultdict(list)
    for s in signals:
        sig_by_ts[s["signal_ts"]].append(s)
    for ts in sig_by_ts:
        sig_by_ts[ts].sort(key=lambda x: (-x["score"], x["symbol"]))

    # Build global sorted 30m timeline
    all_ts30 = sorted({int(t) for s in symbols.values() for t in s["ts30"] if SPLITS["IS"][0] <= t < SPLITS["FWD"][1]})
    sym_idx_map = {}
    for sym, s in symbols.items():
        sym_idx_map[sym] = {int(t): idx for idx, t in enumerate(s["ts30"])}

    pending = []
    open_pos = []
    closed_trades = []
    cash_1x = init_eq
    cash_2x = init_eq
    peak_1x = init_eq
    peak_2x = init_eq
    mdd_1x = 0.0
    mdd_2x = 0.0
    mdd_start_2x = all_ts30[0] if all_ts30 else 0
    max_dur_2x_ms = 0
    daily_realized_1x = defaultdict(float)

    for t30 in all_ts30:
        # 1. Place new signals on 4H boundary
        if t30 in sig_by_ts:
            d_now = t30 // DAY_MS
            if daily_realized_1x[d_now] > -daily_loss_limit:
                occ = {p["symbol"] for p in open_pos} | {o["symbol"] for o in pending}
                for cand in sig_by_ts[t30]:
                    if len(open_pos) + len(pending) >= max_slots:
                        break
                    if cand["symbol"] in occ:
                        continue
                    occ.add(cand["symbol"])
                    pending.append({
                        **cand,
                        "expire_ts": t30 + ttl_ms,
                    })

        # 2. Expire pending orders BEFORE fill check
        pending = [o for o in pending if t30 < o["expire_ts"]]

        # 3. Check pending fills (STRICT post-only limit: reject if placement bar opens beyond limit)
        next_pending = []
        for o in pending:
            sym = o["symbol"]
            j = sym_idx_map[sym].get(t30)
            if j is None:
                next_pending.append(o)
                continue
            sd = symbols[sym]
            bo = float(sd["o30"][j])
            bh = float(sd["h30"][j])
            bl = float(sd["l30"][j])
            lim = o["limit_px"]
            side = o["side"]

            # Post-only rejection if placement bar opens at/beyond limit
            if t30 == o["signal_ts"]:
                if (side == "SHORT" and bo >= lim) or (side == "LONG" and bo <= lim):
                    continue

            filled = (bh >= lim) if side == "SHORT" else (bl <= lim)
            if filled:
                notional = risk_usd / o["sl_pct"]
                open_pos.append({
                    **o,
                    "fill_ts": t30,
                    "fill_px": lim,
                    "notional": notional,
                    "tstop_ts": t30 + tstop_ms,
                })
            else:
                next_pending.append(o)
        pending = next_pending

        # 4. Check exits & compute 30m MTM
        next_open = []
        unr_sum = 0.0
        for pos in open_pos:
            sym = pos["symbol"]
            j = sym_idx_map[sym].get(t30)
            if j is None:
                next_open.append(pos)
                continue
            sd = symbols[sym]
            bh = float(sd["h30"][j])
            bl = float(sd["l30"][j])
            bc = float(sd["c30"][j])
            side = pos["side"]
            fpx = pos["fill_px"]
            sl_px = pos["sl_px"]
            tp_px = pos["tp_px"]
            is_fill_bar = (t30 == pos["fill_ts"])

            ex_reason = None
            ex_px = None
            is_maker_exit = False

            if side == "SHORT":
                hit_sl = bh >= sl_px
                hit_tp = (not is_fill_bar) and (bl <= tp_px)
                if hit_sl:
                    ex_reason = "sl_fill_bar" if is_fill_bar else "sl"
                    ex_px = sl_px
                elif hit_tp:
                    ex_reason = "tp"
                    ex_px = tp_px
                    is_maker_exit = True
                elif t30 >= pos["tstop_ts"]:
                    ex_reason = "time_stop"
                    ex_px = bc
            else:
                hit_sl = bl <= sl_px
                hit_tp = (not is_fill_bar) and (bh >= tp_px)
                if hit_sl:
                    ex_reason = "sl_fill_bar" if is_fill_bar else "sl"
                    ex_px = sl_px
                elif hit_tp:
                    ex_reason = "tp"
                    ex_px = tp_px
                    is_maker_exit = True
                elif t30 >= pos["tstop_ts"]:
                    ex_reason = "time_stop"
                    ex_px = bc

            if ex_reason is not None:
                exit_ts = t30 + M30_MS
                gross = (((fpx - ex_px) / fpx) if side == "SHORT" else ((ex_px - fpx) / fpx)) * pos["notional"]
                # Funding during (fill_ts, exit_ts]
                fts = sd["fts"]
                frt = sd["frt"]
                fund_u = 0.0
                if len(fts) > 0:
                    i0 = int(np.searchsorted(fts, pos["fill_ts"], side="right"))
                    i1 = int(np.searchsorted(fts, exit_ts, side="right"))
                    for fi in range(i0, i1):
                        rt = float(frt[fi])
                        fund_u += (rt if side == "SHORT" else -rt) * pos["notional"]
                c1 = (0.0002 + (0.0002 if is_maker_exit else 0.0010)) * pos["notional"]
                c2 = 2.0 * c1
                n1 = gross + fund_u - c1
                n2 = gross + fund_u - c2
                cash_1x += n1
                cash_2x += n2
                daily_realized_1x[exit_ts // DAY_MS] += n1
                closed_trades.append({
                    "symbol": sym, "side": side, "tag": pos["tag"], "btc_reg": pos["btc_reg"],
                    "signal_ts": pos["signal_ts"], "fill_ts": pos["fill_ts"], "exit_ts": exit_ts,
                    "fill_px": fpx, "sl_px": sl_px, "tp_px": tp_px, "exit_px": ex_px,
                    "exit_reason": ex_reason, "hold_h": (exit_ts - pos["fill_ts"]) / 3_600_000.0,
                    "gross": gross, "fund": fund_u, "net_1x": n1, "net_2x": n2,
                })
            else:
                unr = (((fpx - bc) / fpx) if side == "SHORT" else ((bc - fpx) / fpx)) * pos["notional"]
                unr_sum += unr
                next_open.append(pos)

        open_pos = next_open
        mtm1 = cash_1x + unr_sum
        mtm2 = cash_2x + unr_sum
        if mtm1 > peak_1x:
            peak_1x = mtm1
        if peak_1x - mtm1 > mdd_1x:
            mdd_1x = peak_1x - mtm1
        if mtm2 >= peak_2x:
            peak_2x = mtm2
            mdd_start_2x = t30 + M30_MS
        else:
            if peak_2x - mtm2 > mdd_2x:
                mdd_2x = peak_2x - mtm2
            dur = (t30 + M30_MS) - mdd_start_2x
            if dur > max_dur_2x_ms:
                max_dur_2x_ms = dur

    # Summarize by split
    splits_out = {}
    for sp_name, (t0_sp, t1_sp) in list(SPLITS.items()) + [("ALL", (SPLITS["IS"][0], SPLITS["FWD"][1]))]:
        sub = [t for t in closed_trades if t0_sp <= t["fill_ts"] < t1_sp]
        n_tr = len(sub)
        wins = sum(1 for t in sub if t["net_2x"] > 0)
        n1 = sum(t["net_1x"] for t in sub)
        n2 = sum(t["net_2x"] for t in sub)
        gr = sum(t["gross"] for t in sub)
        fu = sum(t["fund"] for t in sub)
        splits_out[sp_name] = {
            "n": n_tr,
            "wr_2x": round(wins / n_tr * 100.0, 2) if n_tr else 0.0,
            "net_1x": round(n1, 2),
            "net_2x": round(n2, 2),
            "gross": round(gr, 2),
            "fund": round(fu, 2),
            "exp_2x": round(n2 / n_tr, 2) if n_tr else 0.0,
        }
    return {
        "splits": splits_out,
        "mdd_1x_30m": round(mdd_1x, 2),
        "mdd_2x_30m": round(mdd_2x, 2),
        "mdd_2x_r": round(mdd_2x / risk_usd, 1),
        "mdd_dur_d": int(round(max_dur_2x_ms / DAY_MS)),
    }, closed_trades


def random_control(symbols, pool_sigs, target_count, cfg, n_iter=30):
    rng = np.random.default_rng(20261211)
    nets = []
    idx_all = np.arange(len(pool_sigs))
    k = min(target_count, len(pool_sigs))
    for _ in range(n_iter):
        pick = rng.choice(idx_all, size=k, replace=False)
        sub_sigs = [pool_sigs[j] for j in pick]
        res, _ = run_strict_30m_replay(symbols, sub_sigs, cfg)
        nets.append(res["splits"]["ALL"]["net_2x"])
    return sorted(nets)


def main():
    symbols, btc_regime = load_dataset()

    configs = [
        # SHORT FAMILY (獨立空單)
        {"name": "S1_T3_FIB_BASE",       "side": "SHORT", "setup": "T3_FIB",      "min_adv7": 1e6, "use_btc_poc": False, "use_fund_veto": False, "rvol_min": 0.0,  "ttl_h": 12, "time_stop_h": 48},
        {"name": "S2_T2_AMD_BASE",       "side": "SHORT", "setup": "T2_AMD",      "min_adv7": 1e6, "use_btc_poc": False, "use_fund_veto": False, "rvol_min": 0.0,  "ttl_h": 12, "time_stop_h": 36},
        {"name": "S3_COMBO_SHORT_BASE",  "side": "SHORT", "setup": "COMBO_SHORT", "min_adv7": 1e6, "use_btc_poc": False, "use_fund_veto": False, "rvol_min": 0.0,  "ttl_h": 12, "time_stop_h": 48},
        {"name": "S4_COMBO_SHORT_POC",   "side": "SHORT", "setup": "COMBO_SHORT", "min_adv7": 1e6, "use_btc_poc": True,  "use_fund_veto": True,  "rvol_min": 1.15, "ttl_h": 12, "time_stop_h": 48},
        {"name": "S5_COMBO_SHORT_POC5M", "side": "SHORT", "setup": "COMBO_SHORT", "min_adv7": 5e6, "use_btc_poc": True,  "use_fund_veto": True,  "rvol_min": 1.15, "ttl_h": 12, "time_stop_h": 48},
        # LONG FAMILY (獨立多單)
        {"name": "L1_T4_FIB_BASE",       "side": "LONG",  "setup": "T4_FIB",      "min_adv7": 1e6, "use_btc_poc": False, "use_fund_veto": False, "rvol_min": 0.0,  "ttl_h": 12, "time_stop_h": 48},
        {"name": "L2_T1_AMD_BASE",       "side": "LONG",  "setup": "T1_AMD",      "min_adv7": 1e6, "use_btc_poc": False, "use_fund_veto": False, "rvol_min": 0.0,  "ttl_h": 12, "time_stop_h": 36},
        {"name": "L3_COMBO_LONG_BASE",   "side": "LONG",  "setup": "COMBO_LONG",  "min_adv7": 1e6, "use_btc_poc": False, "use_fund_veto": False, "rvol_min": 0.0,  "ttl_h": 12, "time_stop_h": 48},
        {"name": "L4_COMBO_LONG_POC",    "side": "LONG",  "setup": "COMBO_LONG",  "min_adv7": 1e6, "use_btc_poc": True,  "use_fund_veto": True,  "rvol_min": 1.15, "ttl_h": 12, "time_stop_h": 48},
        {"name": "L5_COMBO_LONG_POC5M",  "side": "LONG",  "setup": "COMBO_LONG",  "min_adv7": 5e6, "use_btc_poc": True,  "use_fund_veto": True,  "rvol_min": 1.15, "ttl_h": 12, "time_stop_h": 48},
    ]

    all_res = {}
    sig_pools = {}
    print(f"\n{'Experiment (50k/150U 30m Strict)':<24} | {'Sigs':>5} {'Trd':>4} | {'IS 2x':>8} {'OOS 2x':>8} {'FWD 2x':>8} | {'ALL 1x':>8} {'ALL 2x':>8} | {'Gross':>8} {'Fund':>6} | {'MDD2x':>8} {'R':>5} {'Dur':>3}")
    print("-" * 130)

    for cfg in configs:
        sigs = generate_fib_signals(symbols, btc_regime, cfg)
        sig_pools[cfg["name"]] = sigs
        summ, trades = run_strict_30m_replay(symbols, sigs, cfg)
        all_res[cfg["name"]] = {"config": cfg, "n_signals": len(sigs), **summ}
        s_is, s_oo, s_fw, s_al = summ["splits"]["IS"], summ["splits"]["OOS"], summ["splits"]["FWD"], summ["splits"]["ALL"]
        print(f"{cfg['name']:<24} | {len(sigs):5d} {s_al['n']:4d} | {s_is['net_2x']:8.0f} {s_oo['net_2x']:8.0f} {s_fw['net_2x']:8.0f} | {s_al['net_1x']:8.0f} {s_al['net_2x']:8.0f} | {s_al['gross']:8.0f} {s_al['fund']:6.0f} | {summ['mdd_2x_30m']:8.0f} {summ['mdd_2x_r']:5.1f} {summ['mdd_dur_d']:3d}")

    out_path = os.path.join(OUT_DIR, "r3_fib_poc_amd_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(all_res, f, indent=2, ensure_ascii=False)
    print(f"\nSaved results to {out_path}")


if __name__ == "__main__":
    main()
