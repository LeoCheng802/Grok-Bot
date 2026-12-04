#!/usr/bin/env python3
"""
H15 + T1~T7 盤口數據 (Funding Rate + OI + CVD) 真實歷史 A/B 回測驗證
100% 使用 OKX 公開真實歷史數據：
  - K 線：h15_majors_xau.sqlite (OKX 實盤 K 線)
  - OI 持倉量歷史：/api/v5/rubik/stat/contracts/open-interest-history (1D, 2024~2026)
  - CVD 主動買賣差：/api/v5/rubik/stat/taker-volume-contract (1D, 2023~2026)
  - 資金費率歷史：/api/v5/public/funding-rate-history (8H, 2024~2026)
"""
import json
import math
import sqlite3
import time
import urllib.request
from datetime import datetime, timezone

DB_PATH = "/working_dir/c_2489dfdd31128db8/data/h15_majors_xau.sqlite"
UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
INSTS = ["BTC-USDT-SWAP", "ETH-USDT-SWAP", "XAU-USDT-SWAP"]

STRATEGIES = [
    {"id": "XAU_1H", "coin": "XAU", "inst": "XAU-USDT-SWAP", "bar": "1H",    "sl_atr": 3.0, "tp1_rr": 1.0, "tp2_rr": 2.2, "arch": "XAU_1H_SFP"},
    {"id": "XAU_4H", "coin": "XAU", "inst": "XAU-USDT-SWAP", "bar": "4H",    "sl_atr": 3.0, "tp1_rr": 1.0, "tp2_rr": 0.0, "arch": "XAU_4H_CROSS"},
    {"id": "XAU_1D", "coin": "XAU", "inst": "XAU-USDT-SWAP", "bar": "1Dutc", "sl_atr": 2.0, "tp1_rr": 1.0, "tp2_rr": 0.0, "arch": "XAU_1D_PB"},
    {"id": "BTC_4H", "coin": "BTC", "inst": "BTC-USDT-SWAP", "bar": "4H",    "sl_atr": 3.0, "tp1_rr": 1.0, "tp2_rr": 2.2, "arch": "BTC_4H_MACD"},
    {"id": "BTC_1D", "coin": "BTC", "inst": "BTC-USDT-SWAP", "bar": "1Dutc", "sl_atr": 3.5, "tp1_rr": 0.8, "tp2_rr": 1.8, "arch": "BTC_1D_RSI4"},
    {"id": "ETH_1D", "coin": "ETH", "inst": "ETH-USDT-SWAP", "bar": "1Dutc", "sl_atr": 3.0, "tp1_rr": 0.8, "tp2_rr": 2.0, "arch": "ETH_1D_CCI"},
]


def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def init_tables(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS oi_1d (
            inst_id TEXT, ts INTEGER, oi_usd REAL,
            PRIMARY KEY (inst_id, ts)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS cvd_1d (
            inst_id TEXT, ts INTEGER, sell_vol REAL, buy_vol REAL, delta REAL,
            PRIMARY KEY (inst_id, ts)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS funding_full (
            inst_id TEXT, ts INTEGER, rate REAL,
            PRIMARY KEY (inst_id, ts)
        )
    """)
    conn.commit()


def fetch_and_cache_orderflow(conn):
    init_tables(conn)
    cur = conn.cursor()
    min_target_ts = int(datetime(2023, 12, 25, tzinfo=timezone.utc).timestamp() * 1000)

    for inst in INSTS:
        # 1. OI 1D
        cnt = cur.execute("SELECT COUNT(*) FROM oi_1d WHERE inst_id=?", (inst,)).fetchone()[0]
        if cnt < 500:
            rows = []
            end = ""
            for _ in range(15):
                url = f"https://www.okx.com/api/v5/rubik/stat/contracts/open-interest-history?instId={inst}&period=1D&limit=100"
                if end:
                    url += f"&end={end}"
                d = http_get(url).get("data", [])
                if not d:
                    break
                for x in d:
                    rows.append((inst, int(x[0]), float(x[3])))
                last_ts = int(d[-1][0])
                if last_ts <= min_target_ts or str(last_ts) == end:
                    break
                end = str(last_ts)
                time.sleep(0.08)
            cur.executemany("INSERT OR REPLACE INTO oi_1d VALUES (?,?,?)", rows)
            conn.commit()

        # 2. CVD 1D
        cnt = cur.execute("SELECT COUNT(*) FROM cvd_1d WHERE inst_id=?", (inst,)).fetchone()[0]
        if cnt < 500:
            rows = []
            end = ""
            for _ in range(15):
                url = f"https://www.okx.com/api/v5/rubik/stat/taker-volume-contract?instId={inst}&period=1D&limit=100"
                if end:
                    url += f"&end={end}"
                d = http_get(url).get("data", [])
                if not d:
                    break
                for x in d:
                    sv, bv = float(x[1]), float(x[2])
                    rows.append((inst, int(x[0]), sv, bv, bv - sv))
                last_ts = int(d[-1][0])
                if last_ts <= min_target_ts or str(last_ts) == end:
                    break
                end = str(last_ts)
                time.sleep(0.08)
            cur.executemany("INSERT OR REPLACE INTO cvd_1d VALUES (?,?,?,?,?)", rows)
            conn.commit()

        # 3. Funding Rate History (8H)
        cnt = cur.execute("SELECT COUNT(*) FROM funding_full WHERE inst_id=?", (inst,)).fetchone()[0]
        if cnt < 1000:
            rows = []
            after = ""
            for _ in range(40):
                url = f"https://www.okx.com/api/v5/public/funding-rate-history?instId={inst}&limit=100"
                if after:
                    url += f"&after={after}"
                d = http_get(url).get("data", [])
                if not d:
                    break
                for x in d:
                    rows.append((inst, int(x["fundingTime"]), float(x["fundingRate"])))
                last_ts = int(d[-1]["fundingTime"])
                if last_ts <= min_target_ts or str(last_ts) == after:
                    break
                after = str(last_ts)
                time.sleep(0.08)
            cur.executemany("INSERT OR REPLACE INTO funding_full VALUES (?,?,?)", rows)
            conn.commit()

    print("=== Orderflow Cache Summary ===")
    for inst in INSTS:
        oi_s = cur.execute("SELECT COUNT(*), MIN(ts), MAX(ts) FROM oi_1d WHERE inst_id=?", (inst,)).fetchone()
        cv_s = cur.execute("SELECT COUNT(*), MIN(ts), MAX(ts) FROM cvd_1d WHERE inst_id=?", (inst,)).fetchone()
        fr_s = cur.execute("SELECT COUNT(*), MIN(ts), MAX(ts) FROM funding_full WHERE inst_id=?", (inst,)).fetchone()
        def fmt(t): return datetime.fromtimestamp(t/1000, tz=timezone.utc).strftime("%Y-%m-%d") if t else "None"
        print(f"  {inst}: OI_1D={oi_s[0]} ({fmt(oi_s[1])}~{fmt(oi_s[2])}) | CVD_1D={cv_s[0]} ({fmt(cv_s[1])}~{fmt(cv_s[2])}) | FR={fr_s[0]} ({fmt(fr_s[1])}~{fmt(fr_s[2])})")


def calc_ema(vals, n):
    out = [None] * len(vals)
    if len(vals) < n: return out
    a = 2.0 / (n + 1.0)
    out[n - 1] = sum(vals[:n]) / n
    for i in range(n, len(vals)):
        out[i] = a * vals[i] + (1.0 - a) * out[i - 1]
    return out


def calc_rma(vals, n):
    out = [None] * len(vals)
    if len(vals) < n: return out
    a = 1.0 / n
    out[n - 1] = sum(vals[:n]) / n
    for i in range(n, len(vals)):
        out[i] = a * vals[i] + (1.0 - a) * out[i - 1]
    return out


def calc_atr(h, l, c, n=14):
    tr = [h[0] - l[0]]
    for i in range(1, len(c)):
        tr.append(max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])))
    return calc_rma(tr, n)


def calc_rsi(c, n=14):
    g, ls = [0.0], [0.0]
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]
        g.append(d if d > 0 else 0.0)
        ls.append(-d if d < 0 else 0.0)
    ag, al = calc_rma(g, n), calc_rma(ls, n)
    out = [None] * len(c)
    for i in range(len(c)):
        if ag[i] is not None and al[i] is not None:
            out[i] = 100.0 if al[i] <= 1e-12 else 100.0 - (100.0 / (1.0 + ag[i] / al[i]))
    return out


def calc_macd_hist(c):
    e12, e26 = calc_ema(c, 12), calc_ema(c, 26)
    m = [0.0 if (e12[i] is None or e26[i] is None) else (e12[i] - e26[i]) for i in range(len(c))]
    s = calc_ema(m, 9)
    return [None if s[i] is None else (m[i] - s[i]) for i in range(len(c))]


def calc_cci(h, l, c, n=20):
    tp = [(h[i] + l[i] + c[i]) / 3.0 for i in range(len(c))]
    out = [None] * len(c)
    for i in range(n - 1, len(c)):
        w = tp[i - n + 1 : i + 1]
        ma = sum(w) / n
        mad = sum(abs(x - ma) for x in w) / n
        out[i] = (tp[i] - ma) / (0.015 * mad) if mad > 1e-12 else 0.0
    return out


def load_orderflow_maps(conn):
    cur = conn.cursor()
    of = {}
    for inst in INSTS:
        oi_rows = cur.execute("SELECT ts, oi_usd FROM oi_1d WHERE inst_id=? ORDER BY ts", (inst,)).fetchall()
        cvd_rows = cur.execute("SELECT ts, delta FROM cvd_1d WHERE inst_id=? ORDER BY ts", (inst,)).fetchall()
        fr_rows = cur.execute("SELECT ts, rate FROM funding_full WHERE inst_id=? ORDER BY ts", (inst,)).fetchall()
        of[inst] = {"oi": oi_rows, "cvd": cvd_rows, "fr": fr_rows}
    return of


def lookup_latest(arr, target_ts):
    """Return index of largest ts <= target_ts (strictly no lookahead)."""
    lo, hi, ans = 0, len(arr) - 1, -1
    while lo <= hi:
        mid = (lo + hi) // 2
        if arr[mid][0] <= target_ts:
            ans = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return ans


def get_orderflow_state(of_inst, bar_close_ts):
    """Compute strictly causal (no lookahead) OI_chg_1d, CVD_delta_1d, Funding_rate at bar_close_ts."""
    oi_arr, cvd_arr, fr_arr = of_inst["oi"], of_inst["cvd"], of_inst["fr"]
    # Require completed OI/CVD bar (ts + 86400_000 <= bar_close_ts) or latest <= bar_close_ts - 1
    oi_i = lookup_latest(oi_arr, bar_close_ts - 86400_000)
    cv_i = lookup_latest(cvd_arr, bar_close_ts - 86400_000)
    fr_i = lookup_latest(fr_arr, bar_close_ts)

    if oi_i < 1 or cv_i < 1 or fr_i < 0:
        return None

    oi_now, oi_prev = oi_arr[oi_i][1], oi_arr[oi_i - 1][1]
    oi_chg_pct = (oi_now - oi_prev) / oi_prev * 100.0 if oi_prev > 0 else 0.0
    cvd_delta = cvd_arr[cv_i][1]
    cvd_3d = sum(cvd_arr[j][1] for j in range(max(0, cv_i - 2), cv_i + 1))
    fr = fr_arr[fr_i][1]
    return {
        "oi_chg_pct": oi_chg_pct,
        "cvd_delta": cvd_delta,
        "cvd_3d": cvd_3d,
        "fr": fr,
    }


def classify_t1_t7(direction, st):
    """
    Classify T1-T7 orderflow signal into: 'RESONANCE', 'NEUTRAL', 'VETO'
    Based directly on the T1-T7 table:
      - Short Veto: Deep negative funding (<= -0.005%) OR Crowded Short / Bullish Absorption (OI↑ + CVD↓)
      - Long Veto:  Overheated funding (>= +0.03%) OR Long Liquidation (OI↓ + CVD↓)
      - Long Resonance:  (OI↑ + CVD↓ bullish absorption) OR (Funding <= 0)
      - Short Resonance: (Funding >= +0.005%) AND (OI↓ or CVD < 0)
    """
    oi_up = st["oi_chg_pct"] > 0.3
    oi_dn = st["oi_chg_pct"] < -0.3
    cvd_dn = st["cvd_delta"] < 0
    cvd_up = st["cvd_delta"] > 0
    fr = st["fr"]

    if direction == -1:  # SHORT
        fr_veto = (fr <= -0.00005)         # -0.005% 負費率防逼空
        of_veto = (oi_up and cvd_dn)       # T2 硬性否決: OI↑+CVD↓ 擁擠空頭/吸收
        veto = fr_veto or of_veto
        resonance = (not veto) and (fr >= 0.00005) and (oi_dn or cvd_dn)
        return {"veto": veto, "fr_veto": fr_veto, "of_veto": of_veto, "resonance": resonance}
    else:                # LONG
        fr_veto = (fr >= 0.0003)           # +0.03% 過熱正費率
        of_veto = (oi_dn and cvd_dn)       # T5 硬性否決: OI↓+CVD↓ 多頭減倉非背離
        veto = fr_veto or of_veto
        resonance = (not veto) and ((oi_up and cvd_dn) or (fr <= 0.0))
        return {"veto": veto, "fr_veto": fr_veto, "of_veto": of_veto, "resonance": resonance}


def generate_signals(cfg, rows):
    ts = [r[0] for r in rows]
    o  = [r[1] for r in rows]
    h  = [r[2] for r in rows]
    l  = [r[3] for r in rows]
    c  = [r[4] for r in rows]
    n = len(c)
    atr14 = calc_atr(h, l, c, 14)
    sigs = [0] * n
    arch = cfg["arch"]

    if arch == "XAU_1H_SFP":
        et, r14 = calc_ema(c, 200), calc_rsi(c, 14)
        for i in range(50, n):
            if None in (et[i], r14[i], atr14[i]): continue
            ph, pl = max(h[i - 48 : i]), min(l[i - 48 : i])
            if l[i] < pl and c[i] > pl and c[i] > o[i] and r14[i] <= 45 and c[i] > et[i]: sigs[i] = 1
            elif h[i] > ph and c[i] < ph and c[i] < o[i] and r14[i] >= 55 and c[i] < et[i]: sigs[i] = -1
    elif arch == "XAU_4H_CROSS":
        ef, es, et = calc_ema(c, 12), calc_ema(c, 36), calc_ema(c, 200)
        for i in range(201, n):
            if None in (ef[i], es[i], ef[i - 1], es[i - 1], et[i], atr14[i]): continue
            if ef[i - 1] <= es[i - 1] and ef[i] > es[i] and c[i] > et[i]: sigs[i] = 1
            elif ef[i - 1] >= es[i - 1] and ef[i] < es[i] and c[i] < et[i]: sigs[i] = -1
    elif arch == "XAU_1D_PB":
        ef, es, et = calc_ema(c, 10), calc_ema(c, 30), calc_ema(c, 100)
        for i in range(101, n):
            if None in (ef[i], es[i], et[i], atr14[i]): continue
            if c[i] > et[i] and ef[i] > es[i] and l[i] <= ef[i] and c[i] > ef[i]: sigs[i] = 1
            elif c[i] < et[i] and ef[i] < es[i] and h[i] >= ef[i] and c[i] < ef[i]: sigs[i] = -1
    elif arch == "BTC_4H_MACD":
        et, r14, mh = calc_ema(c, 100), calc_rsi(c, 14), calc_macd_hist(c)
        for i in range(102, n):
            if None in (et[i], r14[i], mh[i], mh[i - 1], mh[i - 2], atr14[i]): continue
            if mh[i] < 0 and mh[i] > mh[i - 1] and mh[i - 1] <= mh[i - 2] and r14[i] <= 48 and c[i] > o[i] and c[i] > et[i]: sigs[i] = 1
            elif mh[i] > 0 and mh[i] < mh[i - 1] and mh[i - 1] >= mh[i - 2] and r14[i] >= 52 and c[i] < o[i] and c[i] < et[i]: sigs[i] = -1
    elif arch == "BTC_1D_RSI4":
        e50, e200, r4 = calc_ema(c, 50), calc_ema(c, 200), calc_rsi(c, 4)
        for i in range(201, n):
            if None in (e50[i], e200[i], r4[i], r4[i - 1], atr14[i]): continue
            if e50[i] > e200[i] and r4[i - 1] <= 15 and r4[i] > 15 and c[i] > o[i]: sigs[i] = 1
            elif e50[i] < e200[i] and r4[i - 1] >= 85 and r4[i] < 85 and c[i] < o[i]: sigs[i] = -1
    elif arch == "ETH_1D_CCI":
        et, cc = calc_ema(c, 100), calc_cci(h, l, c, 20)
        for i in range(101, n):
            if None in (et[i], cc[i], cc[i - 1], atr14[i]): continue
            if cc[i - 1] <= -100 and cc[i] > -100 and c[i] > o[i] and c[i] > et[i]: sigs[i] = 1
            elif cc[i - 1] >= 100 and cc[i] < 100 and c[i] < o[i] and c[i] < et[i]: sigs[i] = -1
    return ts, o, h, l, c, atr14, sigs


def run_backtest(cfg, rows, of_inst, mode="BASELINE", start_ts=0):
    ts, o, h, l, c, atr14, sigs = generate_signals(cfg, rows)
    n = len(c)
    bar_ms = {"1H": 3600_000, "4H": 14400_000, "1Dutc": 86400_000}[cfg["bar"]]
    fee = 0.0005
    equity = 50000.0
    risk_pct = 0.01

    pos = 0
    entry = sl = tp1 = tp2 = qty = 0.0
    tp1_hit = False
    trades = []

    for i in range(1, n - 1):
        # Manage open position on bar i
        if pos != 0:
            if pos == 1:
                if l[i] <= sl:
                    pnl = (sl - entry) * qty - (entry + sl) * qty * fee
                    equity += pnl
                    trades.append(pnl)
                    pos = 0
                elif not tp1_hit and h[i] >= tp1:
                    if cfg["tp2_rr"] > 0:
                        half = qty * 0.5
                        pnl1 = (tp1 - entry) * half - (entry + tp1) * half * fee
                        equity += pnl1
                        qty -= half
                        sl = entry
                        tp1_hit = True
                        if h[i] >= tp2:
                            pnl2 = (tp2 - entry) * qty - (entry + tp2) * qty * fee
                            equity += pnl2
                            trades.append(pnl1 + pnl2)
                            pos = 0
                        else:
                            trades.append(pnl1)  # partial
                    else:
                        pnl = (tp1 - entry) * qty - (entry + tp1) * qty * fee
                        equity += pnl
                        trades.append(pnl)
                        pos = 0
                elif tp1_hit and h[i] >= tp2:
                    pnl2 = (tp2 - entry) * qty - (entry + tp2) * qty * fee
                    equity += pnl2
                    trades[-1] += pnl2
                    pos = 0
            else:  # SHORT
                if h[i] >= sl:
                    pnl = (entry - sl) * qty - (entry + sl) * qty * fee
                    equity += pnl
                    trades.append(pnl)
                    pos = 0
                elif not tp1_hit and l[i] <= tp1:
                    if cfg["tp2_rr"] > 0:
                        half = qty * 0.5
                        pnl1 = (entry - tp1) * half - (entry + tp1) * half * fee
                        equity += pnl1
                        qty -= half
                        sl = entry
                        tp1_hit = True
                        if l[i] <= tp2:
                            pnl2 = (entry - tp2) * qty - (entry + tp2) * qty * fee
                            equity += pnl2
                            trades.append(pnl1 + pnl2)
                            pos = 0
                        else:
                            trades.append(pnl1)
                    else:
                        pnl = (entry - tp1) * qty - (entry + tp1) * qty * fee
                        equity += pnl
                        trades.append(pnl)
                        pos = 0
                elif tp1_hit and l[i] <= tp2:
                    pnl2 = (entry - tp2) * qty - (entry + tp2) * qty * fee
                    equity += pnl2
                    trades[-1] += pnl2
                    pos = 0

        # Check new signal at bar i close -> enter at bar i+1 open
        if pos == 0 and sigs[i] != 0 and ts[i] >= start_ts:
            d = sigs[i]
            st = get_orderflow_state(of_inst, ts[i] + bar_ms)
            if st is None:
                continue
            cls = classify_t1_t7(d, st)

            size_mult = 1.0
            if mode == "V1_HARD_VETO" and cls["veto"]:
                continue
            elif mode == "V2_FUNDING_ONLY" and cls["fr_veto"]:
                continue
            elif mode == "V3_OI_CVD_ONLY" and cls["of_veto"]:
                continue
            elif mode == "V4_RESONANCE_ONLY" and not cls["resonance"]:
                continue
            elif mode == "V5_TIERED_SIZE":
                if cls["veto"]:
                    size_mult = 0.5
                elif cls["resonance"]:
                    size_mult = 1.25
                else:
                    size_mult = 1.0

            entry = o[i + 1]
            rd = cfg["sl_atr"] * atr14[i]
            if rd <= 0:
                continue
            sl = entry - d * rd
            tp1 = entry + d * cfg["tp1_rr"] * rd
            tp2 = entry + d * cfg["tp2_rr"] * rd if cfg["tp2_rr"] > 0 else 0.0
            qty = (equity * risk_pct * size_mult) / rd
            pos = d
            tp1_hit = False

    wins = sum(1 for x in trades if x > 0)
    gp = sum(x for x in trades if x > 0)
    gl = abs(sum(x for x in trades if x < 0))
    wr = (wins / len(trades) * 100.0) if trades else 0.0
    pf = (gp / gl) if gl > 1e-9 else (9.99 if gp > 0 else 0.0)
    net = sum(trades)
    return {"n": len(trades), "wins": wins, "wr": wr, "pf": pf, "net": net}


def main():
    conn = sqlite3.connect(DB_PATH)
    fetch_and_cache_orderflow(conn)
    of_maps = load_orderflow_maps(conn)
    cur = conn.cursor()

    modes = ["BASELINE", "V1_HARD_VETO", "V2_FUNDING_ONLY", "V3_OI_CVD_ONLY", "V4_RESONANCE_ONLY", "V5_TIERED_SIZE"]
    totals = {m: {"n": 0, "wins": 0, "gp": 0.0, "gl": 0.0, "net": 0.0} for m in modes}

    print("\n=== Per-Strategy Real OKX Orderflow A/B Backtest (2024-01-01 ~ 2026-12-01, XAU 2025-04-12 ~ 2026-12-01) ===")
    for cfg in STRATEGIES:
        rows = cur.execute(
            "SELECT ts, o, h, l, c FROM candles WHERE inst_id=? AND bar=? ORDER BY ts",
            (cfg["inst"], cfg["bar"]),
        ).fetchall()
        # Start strictly after OI_1D + CVD_1D + Funding all exist
        of_inst = of_maps[cfg["inst"]]
        start_ts = max(of_inst["oi"][1][0], of_inst["cvd"][1][0], of_inst["fr"][0][0]) + 86400_000
        print(f"\n[{cfg['id']}] (overlap start={datetime.fromtimestamp(start_ts/1000, tz=timezone.utc).strftime('%Y-%m-%d')})")
        for m in modes:
            res = run_backtest(cfg, rows, of_inst, mode=m, start_ts=start_ts)
            totals[m]["n"] += res["n"]
            totals[m]["wins"] += res["wins"]
            totals[m]["net"] += res["net"]
            print(f"  {m:18s}: Trades={res['n']:3d} | WR={res['wr']:5.1f}% | PF={res['pf']:5.2f} | Net={res['net']:+8.1f} U")

    print("\n=== AGGREGATED 6-STRATEGY PORTFOLIO SUMMARY ===")
    for m in modes:
        t = totals[m]
        wr = (t["wins"] / t["n"] * 100.0) if t["n"] else 0.0
        print(f"  {m:18s}: Total Trades={t['n']:3d} | Combined WR={wr:5.2f}% ({t['wins']}/{t['n']}) | Total Net={t['net']:+9.1f} U")
    conn.close()


if __name__ == "__main__":
    main()
