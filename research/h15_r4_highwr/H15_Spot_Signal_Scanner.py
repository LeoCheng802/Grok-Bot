#!/usr/bin/env python3
"""
H15 BTC / ETH / XAU 即時點位播報器 v3.0 (內建 T1~T7 即時盤口費率 + OI + CVD 引擎)
升級重點 (v2.3 -> v3.0)：
  1. 內建 OKX 公開盤口數據引擎（免 API Key、純唯讀）：即時抓取資金費率 (Funding Rate)、持倉量變化 (OI 1H/1D)、主動買賣差 (CVD 1H/1D)。
  2. 依據 T1~T7 盤口規則自動標註三級燈號（★盤口共振 / ○盤口中性 / ⚠盤口否決），幫助實戰區分加碼、標準倉、或減半倉觀望。
  3. 完整保留 v2.3 核心：尚未止盈/止損點位全數同步推播、h15_tg_sent_signals.json 永不重推、已觸及 TP/SL 自動過濾、700 根 K 棒增量快取不撞限流。
"""
import argparse
import ctypes
import json
import math
import os
import time
import urllib.request
from datetime import datetime, timezone, timedelta

TW_TZ = timezone(timedelta(hours=8))
UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "h15_tg_sent_signals.json")

TG_BOT_TOKEN = os.environ.get("H15_TG_TOKEN", "").strip()
TG_CHAT_ID   = os.environ.get("H15_TG_CHAT_ID", "").strip()

STRATEGIES = [
    {"id": "XAU_1H", "coin": "XAU", "inst": "XAU-USDT-SWAP", "bar": "1H",    "tf": "1H", "of_p": "1H", "wr": "71.4%", "sl_atr": 3.0, "tp1_rr": 1.0, "tp2_rr": 2.2, "arch": "XAU_1H_SFP"},
    {"id": "XAU_4H", "coin": "XAU", "inst": "XAU-USDT-SWAP", "bar": "4H",    "tf": "4H", "of_p": "1H", "wr": "71.0%", "sl_atr": 3.0, "tp1_rr": 1.0, "tp2_rr": 0.0, "arch": "XAU_4H_CROSS"},
    {"id": "XAU_1D", "coin": "XAU", "inst": "XAU-USDT-SWAP", "bar": "1Dutc", "tf": "1D", "of_p": "1D", "wr": "72.0%", "sl_atr": 2.0, "tp1_rr": 1.0, "tp2_rr": 0.0, "arch": "XAU_1D_PB"},
    {"id": "BTC_4H", "coin": "BTC", "inst": "BTC-USDT-SWAP", "bar": "4H",    "tf": "4H", "of_p": "1H", "wr": "68.1%", "sl_atr": 3.0, "tp1_rr": 1.0, "tp2_rr": 2.2, "arch": "BTC_4H_MACD"},
    {"id": "BTC_1D", "coin": "BTC", "inst": "BTC-USDT-SWAP", "bar": "1Dutc", "tf": "1D", "of_p": "1D", "wr": "70.0%", "sl_atr": 3.5, "tp1_rr": 0.8, "tp2_rr": 1.8, "arch": "BTC_1D_RSI4"},
    {"id": "ETH_1D", "coin": "ETH", "inst": "ETH-USDT-SWAP", "bar": "1Dutc", "tf": "1D", "of_p": "1D", "wr": "69.6%", "sl_atr": 3.0, "tp1_rr": 0.8, "tp2_rr": 2.0, "arch": "ETH_1D_CCI"},
]

TICKS = {"BTC-USDT-SWAP": 0.1, "ETH-USDT-SWAP": 0.01, "XAU-USDT-SWAP": 0.1}


def disable_windows_quickedit():
    if os.name != "nt":
        return
    try:
        k32 = ctypes.windll.kernel32
        h = k32.GetStdHandle(-10)
        mode = ctypes.c_uint32()
        if k32.GetConsoleMode(h, ctypes.byref(mode)):
            k32.SetConsoleMode(h, (mode.value & ~0x0040) | 0x0080)
    except Exception:
        pass


def load_tg_sent():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            pass
    return set()


def save_tg_sent(sent_set):
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(sorted(list(sent_set))[-500:], f, ensure_ascii=False)
    except Exception:
        pass


def http_get_json(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def send_telegram(text):
    if not TG_BOT_TOKEN or not TG_CHAT_ID:
        return False
    try:
        url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage"
        payload = json.dumps({"chat_id": TG_CHAT_ID, "text": text}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json", "User-Agent": UA}, method="POST")
        with urllib.request.urlopen(req, timeout=8) as r:
            res = json.loads(r.read().decode("utf-8"))
            return bool(res.get("ok"))
    except Exception:
        return False


def fetch_live_price(inst_id):
    d = http_get_json(f"https://www.okx.com/api/v5/market/ticker?instId={inst_id}")
    arr = d.get("data", [])
    return float(arr[0]["last"]) if arr else None


def fetch_orderflow_snapshot(of_cache, inst_id, period="1H"):
    """
    抓取 OKX 公開盤口三合一數據（資金費率 + OI 變化% + CVD 主動買賣差），
    內建 60 秒節流快取避免撞限流。
    """
    key = (inst_id, period)
    now_t = time.time()
    if key in of_cache and (now_t - of_cache[key]["ts"]) < 60:
        return of_cache[key]["val"]

    res = {"fr": None, "oi_chg_pct": None, "cvd_delta": None}
    try:
        d_fr = http_get_json(f"https://www.okx.com/api/v5/public/funding-rate?instId={inst_id}", timeout=8)
        arr = d_fr.get("data", [])
        if arr:
            res["fr"] = float(arr[0]["fundingRate"])
    except Exception:
        pass

    try:
        d_oi = http_get_json(
            f"https://www.okx.com/api/v5/rubik/stat/contracts/open-interest-history?instId={inst_id}&period={period}&limit=4",
            timeout=8,
        )
        arr = d_oi.get("data", [])
        if len(arr) >= 2:
            # OKX returns newest first: arr[0] latest, arr[1] previous
            oi_now, oi_prev = float(arr[0][3]), float(arr[1][3])
            if oi_prev > 0:
                res["oi_chg_pct"] = (oi_now - oi_prev) / oi_prev * 100.0
    except Exception:
        pass

    try:
        d_cvd = http_get_json(
            f"https://www.okx.com/api/v5/rubik/stat/taker-volume-contract?instId={inst_id}&period={period}&limit=3",
            timeout=8,
        )
        arr = d_cvd.get("data", [])
        if arr:
            # arr[0] = [ts, sellVol, buyVol]
            sv, bv = float(arr[0][1]), float(arr[0][2])
            res["cvd_delta"] = bv - sv
    except Exception:
        pass

    of_cache[key] = {"ts": now_t, "val": res}
    return res


def fmt_compact(v):
    av = abs(v)
    sign = "+" if v >= 0 else "-"
    if av >= 1e9:
        return f"{sign}{av/1e9:.1f}B"
    if av >= 1e6:
        return f"{sign}{av/1e6:.1f}M"
    if av >= 1e3:
        return f"{sign}{av/1e3:.1f}K"
    return f"{sign}{av:.0f}"


def format_orderflow_tag(d, period, st):
    """依據 T1~T7 盤口規則輸出精簡單行標籤。"""
    if not st or (st["fr"] is None and st["oi_chg_pct"] is None and st["cvd_delta"] is None):
        return "盤口:暫無數據"

    fr = st["fr"]
    oi_chg = st["oi_chg_pct"]
    cvd = st["cvd_delta"]

    fr_s = f"費率:{fr*100:+.3f}%" if fr is not None else "費率:N/A"
    oi_s = f"OI({period}):{oi_chg:+.2f}%" if oi_chg is not None else f"OI({period}):N/A"
    cvd_s = f"CVD({period}):{fmt_compact(cvd)}" if cvd is not None else f"CVD({period}):N/A"

    oi_up = (oi_chg is not None and oi_chg > 0.0)
    oi_dn = (oi_chg is not None and oi_chg < 0.0)
    cvd_dn = (cvd is not None and cvd < 0.0)

    tag = "○中性(標準倉)"
    if d == -1:  # SHORT
        if fr is not None and fr <= -0.00005:
            tag = "⚠否決(負費率防逼空|減半或觀望)"
        elif oi_up and cvd_dn:
            tag = "⚠否決(OI↑CVD↓擁擠空|減半或觀望)"
        elif (fr is not None and fr >= 0.00005) and (oi_dn or cvd_dn):
            tag = "★共振(正費率+順勢|可優先)"
        elif oi_dn and cvd_dn:
            tag = "★共振(OI↓CVD↓弱勢順空)"
    else:        # LONG
        if fr is not None and fr >= 0.0003:
            tag = "⚠否決(正費率過熱|減半或觀望)"
        elif oi_dn and cvd_dn:
            tag = "⚠否決(OI↓CVD↓多頭減倉|減半或觀望)"
        elif oi_up and cvd_dn:
            tag = "★共振(OI↑CVD↓看漲吸收|可優先)"
        elif fr is not None and fr <= 0.0:
            tag = "★共振(負/中性費率逼空潛力)"
        elif oi_up:
            tag = "★共振(OI↑資金進場)"

    return f"{fr_s} | {oi_s} | {cvd_s} | 盤口:{tag}"


def fetch_closed_candles_cached(cache_dict, inst_id, bar, need=700):
    key = (inst_id, bar)
    if key not in cache_dict or len(cache_dict[key]) < 210:
        rows = {}
        after = ""
        for step in range(9):
            if step == 0:
                url = f"https://www.okx.com/api/v5/market/candles?instId={inst_id}&bar={bar}&limit=100"
            else:
                url = f"https://www.okx.com/api/v5/market/history-candles?instId={inst_id}&bar={bar}&limit=100&after={after}"
            d = http_get_json(url)
            arr = d.get("data", [])
            if not arr:
                break
            for c in arr:
                if c[8] == "1":
                    ts = int(c[0])
                    rows[ts] = (ts, float(c[1]), float(c[2]), float(c[3]), float(c[4]))
            after = arr[-1][0]
            if len(rows) >= need:
                break
            time.sleep(0.08)
        cache_dict[key] = [rows[k] for k in sorted(rows.keys())][-need:]
    else:
        url = f"https://www.okx.com/api/v5/market/candles?instId={inst_id}&bar={bar}&limit=5"
        d = http_get_json(url)
        rows = {x[0]: x for x in cache_dict[key]}
        for c in d.get("data", []):
            if c[8] == "1":
                ts = int(c[0])
                rows[ts] = (ts, float(c[1]), float(c[2]), float(c[3]), float(c[4]))
        cache_dict[key] = [rows[k] for k in sorted(rows.keys())][-need:]
    return cache_dict[key]


def calc_ema(vals, n):
    out = [None] * len(vals)
    if len(vals) < n:
        return out
    a = 2.0 / (n + 1.0)
    out[n - 1] = sum(vals[:n]) / n
    for i in range(n, len(vals)):
        out[i] = a * vals[i] + (1.0 - a) * out[i - 1]
    return out


def calc_rma(vals, n):
    out = [None] * len(vals)
    if len(vals) < n:
        return out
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


def r_px(px, tick):
    dec = max(0, int(round(-math.log10(tick))))
    return f"{round(round(px / tick) * tick, dec):.{dec}f}"


def is_already_finished(d, sl_val, tp1_val, h, l, idx, live_px):
    n = len(h)
    for j in range(idx + 1, n):
        if d == 1:
            if h[j] >= tp1_val or l[j] <= sl_val:
                return True
        else:
            if l[j] <= tp1_val or h[j] >= sl_val:
                return True
    if live_px is not None:
        if d == 1 and (live_px >= tp1_val or live_px <= sl_val):
            return True
        if d == -1 and (live_px <= tp1_val or live_px >= sl_val):
            return True
    return False


def get_active_signal(cfg, candles, live_px, of_cache):
    """回傳該策略目前唯一有效的（尚未止盈、尚未止損）點位訊號＋即時 T1~T7 盤口標籤。"""
    ts = [x[0] for x in candles]
    o  = [x[1] for x in candles]
    h  = [x[2] for x in candles]
    l  = [x[3] for x in candles]
    c  = [x[4] for x in candles]
    n = len(c)
    if n < 205:
        return None

    atr14 = calc_atr(h, l, c, 14)
    arch = cfg["arch"]
    sigs = [0] * n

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

    idx = None
    for j in range(n - 1, -1, -1):
        if sigs[j] != 0:
            idx = j
            break
    if idx is None:
        return None

    d = sigs[idx]
    tick = TICKS[cfg["inst"]]
    cur_p = live_px if live_px is not None else c[-1]
    entry_p = c[idx] if idx == n - 1 else o[idx + 1]
    rd = cfg["sl_atr"] * atr14[idx]
    sl_val = entry_p - d * rd
    tp1_val = entry_p + d * cfg["tp1_rr"] * rd

    if is_already_finished(d, sl_val, tp1_val, h, l, idx, live_px):
        return None

    of_st = fetch_orderflow_snapshot(of_cache, cfg["inst"], period=cfg["of_p"])
    of_str = format_orderflow_tag(d, cfg["of_p"], of_st)

    sl_p = r_px(sl_val, tick)
    tp1_p = r_px(tp1_val, tick)
    if cfg["tp2_rr"] > 0:
        tp2_p = r_px(entry_p + d * cfg["tp2_rr"] * rd, tick)
        tp_str = f"TP1:{tp1_p} / TP2:{tp2_p} | SL:{sl_p}"
    else:
        tp_str = f"TP:{tp1_p} | SL:{sl_p}"
    t_str = datetime.fromtimestamp(ts[idx] / 1000, tz=TW_TZ).strftime("%Y-%m-%d %H:%M")
    dir_str = "做多 LONG" if d == 1 else "做空 SHORT"
    line = (
        f"幣種:{cfg['coin']} | 週期:{cfg['tf']} | 時間:{t_str} | 勝率:{cfg['wr']} | "
        f"現價:{r_px(cur_p, tick)} | 方向:{dir_str} | Entry:{r_px(entry_p, tick)} | {tp_str} | {of_str}"
    )
    sig_key = f"{cfg['id']}_{ts[idx]}_{d}"
    return (sig_key, line)


def main():
    disable_windows_quickedit()
    parser = argparse.ArgumentParser()
    parser.add_argument("--interval", type=int, default=20, help="背景即時偵測秒數 (預設 20 秒)")
    parser.add_argument("--once", action="store_true", help="僅執行一次測試後退出")
    args = parser.parse_args()

    tg_sent = load_tg_sent()
    printed_session = set()
    candle_cache = {}
    of_cache = {}

    now_s = datetime.now(TW_TZ).strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{now_s}] H15 即時點位偵測 v3.0 已啟動 (內建 OKX 即時費率 + OI + CVD T1~T7 盤口分級｜TG絕不重推)")
    print("-" * 130)

    first_boot = True
    while True:
        live_prices = {}
        for cfg in STRATEGIES:
            try:
                inst, bar = cfg["inst"], cfg["bar"]
                if inst not in live_prices:
                    live_prices[inst] = fetch_live_price(inst)
                candles = fetch_closed_candles_cached(candle_cache, inst, bar, need=700)
                active_sig = get_active_signal(cfg, candles, live_prices[inst], of_cache)

                if active_sig is not None:
                    s_key, s_line = active_sig
                    if s_key not in printed_session:
                        print(s_line)
                        printed_session.add(s_key)
                    if s_key not in tg_sent:
                        if send_telegram(s_line):
                            tg_sent.add(s_key)
                            save_tg_sent(tg_sent)
                        if os.name == "nt":
                            try:
                                import winsound
                                winsound.Beep(1100, 300)
                            except Exception:
                                pass
            except Exception:
                pass

        if first_boot and not printed_session:
            print("(目前 6 支策略皆無尚未止盈/止損之進行中點位，等待新訊號觸發...)")
        first_boot = False
        if args.once:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
