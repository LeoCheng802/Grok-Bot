#!/usr/bin/env python3
"""
H15 BTC / ETH / XAU 即時點位播報器 v2.1（不中斷、重開顯示快照但 TG 不重複推播、極簡單行）
輸出欄位：幣種、週期、時間、勝率、現價、方向、Entry、TP/SL
純 OKX 公開行情唯讀（零私鑰、絕不自動下單）｜700 根 K 棒完整 EMA200 暖機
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
UA = "H15-Spot-Scanner/2.1"
STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "h15_tg_sent_signals.json")

TG_BOT_TOKEN = os.environ.get("H15_TG_TOKEN", "").strip()
TG_CHAT_ID   = os.environ.get("H15_TG_CHAT_ID", "").strip()

STRATEGIES = [
    {"id": "XAU_1H", "coin": "XAU", "inst": "XAU-USDT-SWAP", "bar": "1H",    "tf": "1H", "wr": "71.4%", "sl_atr": 3.0, "tp1_rr": 1.0, "tp2_rr": 2.2, "arch": "XAU_1H_SFP"},
    {"id": "XAU_4H", "coin": "XAU", "inst": "XAU-USDT-SWAP", "bar": "4H",    "tf": "4H", "wr": "71.0%", "sl_atr": 3.0, "tp1_rr": 1.0, "tp2_rr": 0.0, "arch": "XAU_4H_CROSS"},
    {"id": "XAU_1D", "coin": "XAU", "inst": "XAU-USDT-SWAP", "bar": "1Dutc", "tf": "1D", "wr": "72.0%", "sl_atr": 2.0, "tp1_rr": 1.0, "tp2_rr": 0.0, "arch": "XAU_1D_PB"},
    {"id": "BTC_4H", "coin": "BTC", "inst": "BTC-USDT-SWAP", "bar": "4H",    "tf": "4H", "wr": "68.1%", "sl_atr": 3.0, "tp1_rr": 1.0, "tp2_rr": 2.2, "arch": "BTC_4H_MACD"},
    {"id": "BTC_1D", "coin": "BTC", "inst": "BTC-USDT-SWAP", "bar": "1Dutc", "tf": "1D", "wr": "70.0%", "sl_atr": 3.5, "tp1_rr": 0.8, "tp2_rr": 1.8, "arch": "BTC_1D_RSI4"},
    {"id": "ETH_1D", "coin": "ETH", "inst": "ETH-USDT-SWAP", "bar": "1Dutc", "tf": "1D", "wr": "69.6%", "sl_atr": 3.0, "tp1_rr": 0.8, "tp2_rr": 2.0, "arch": "ETH_1D_CCI"},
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
        urllib.request.urlopen(req, timeout=8).read()
        return True
    except Exception:
        return False


def fetch_live_price(inst_id):
    d = http_get_json(f"https://www.okx.com/api/v5/market/ticker?instId={inst_id}")
    arr = d.get("data", [])
    return float(arr[0]["last"]) if arr else None


def fetch_closed_candles(inst_id, bar, need=700):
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
        time.sleep(0.06)
    ordered = [rows[k] for k in sorted(rows.keys())]
    return ordered[-need:]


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


def check_signal(cfg, candles, live_px):
    ts = [x[0] for x in candles]
    o  = [x[1] for x in candles]
    h  = [x[2] for x in candles]
    l  = [x[3] for x in candles]
    c  = [x[4] for x in candles]
    n = len(c)
    if n < 205:
        return None, None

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

    def make_msg(idx):
        d = sigs[idx]
        if d == 0:
            return None
        tick = TICKS[cfg["inst"]]
        cur_p = live_px if live_px is not None else c[-1]
        entry_p = c[idx] if idx == n - 1 else o[idx + 1]
        rd = cfg["sl_atr"] * atr14[idx]
        sl_p = r_px(entry_p - d * rd, tick)
        tp1_p = r_px(entry_p + d * cfg["tp1_rr"] * rd, tick)
        if cfg["tp2_rr"] > 0:
            tp2_p = r_px(entry_p + d * cfg["tp2_rr"] * rd, tick)
            tp_str = f"TP1:{tp1_p} / TP2:{tp2_p} | SL:{sl_p}"
        else:
            tp_str = f"TP:{tp1_p} | SL:{sl_p}"
        t_str = datetime.fromtimestamp(ts[idx] / 1000, tz=TW_TZ).strftime("%Y-%m-%d %H:%M")
        dir_str = "做多 LONG" if d == 1 else "做空 SHORT"
        line = (
            f"幣種:{cfg['coin']} | 週期:{cfg['tf']} | 時間:{t_str} | 勝率:{cfg['wr']} | "
            f"現價:{r_px(cur_p, tick)} | 方向:{dir_str} | Entry:{r_px(entry_p, tick)} | {tp_str}"
        )
        sig_key = f"{cfg['id']}_{ts[idx]}_{d}"
        return (sig_key, line)

    latest = make_msg(n - 1)
    recent = None
    for j in range(n - 1, -1, -1):
        if sigs[j] != 0:
            recent = make_msg(j)
            break
    return latest, recent


def main():
    disable_windows_quickedit()
    parser = argparse.ArgumentParser()
    parser.add_argument("--interval", type=int, default=20, help="背景即時偵測秒數 (預設 20 秒)")
    parser.add_argument("--once", action="store_true", help="僅執行一次測試後退出")
    args = parser.parse_args()

    tg_sent = load_tg_sent()      # 永久紀錄：Telegram 絕不重複推播
    printed_session = set()       # 本次視窗紀錄：開窗先印一次現況，之後不重複刷屏

    now_s = datetime.now(TW_TZ).strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{now_s}] H15 即時點位偵測 v2.1 已啟動 (700根暖機｜每 {args.interval} 秒偵測｜重開顯示快照，TG絕不重推)")
    print("-" * 105)

    first_boot = True
    while True:
        live_prices = {}
        candle_cache = {}
        for cfg in STRATEGIES:
            try:
                inst, bar = cfg["inst"], cfg["bar"]
                if inst not in live_prices:
                    live_prices[inst] = fetch_live_price(inst)
                if (inst, bar) not in candle_cache:
                    candle_cache[(inst, bar)] = fetch_closed_candles(inst, bar, need=700)
                latest, recent = check_signal(cfg, candle_cache[(inst, bar)], live_prices[inst])

                # 每次啟動視窗時：畫面上必先顯示各策略最近一次點位快照（僅顯示於畫面，不重發 TG）
                if first_boot and latest is None and recent is not None:
                    r_key, r_line = recent
                    if r_key not in printed_session:
                        print(r_line)
                        printed_session.add(r_key)

                # 當根最新收線訊號：畫面在本視窗只印一次；Telegram 永久只推播一次
                if latest is not None:
                    l_key, l_line = latest
                    if l_key not in printed_session:
                        print(l_line)
                        printed_session.add(l_key)
                    if l_key not in tg_sent:
                        send_telegram(l_line)
                        tg_sent.add(l_key)
                        save_tg_sent(tg_sent)
                        if os.name == "nt":
                            try:
                                import winsound
                                winsound.Beep(1100, 300)
                            except Exception:
                                pass
            except Exception:
                pass

        first_boot = False
        if args.once:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
