#!/usr/bin/env python3
"""
H15 BTC / ETH / XAU 高勝率手動開單點位掃描器（純 OKX 公開行情唯讀版，零自動下單）
涵蓋 6 支 68%–71.4% 高勝率策略：
  1. XAU 1H (SFP 48H 掃盤 + EMA200 + 分批保本)
  2. XAU 4H (EMA 12/36 交叉 + EMA200)
  3. XAU 1D (EMA 10/30 回踩 + EMA100, 1Dutc)
  4. BTC 4H (MACD 縮腳轉向 + EMA100 + 分批保本)
  5. BTC 1D (EMA50/200 + RSI(4)<=15 + 分批保本, 1Dutc)
  6. ETH 1D (CCI(20)+/-100 + EMA100 + 分批保本, 1Dutc)
純 Python 3 內建標準函式庫（免 pip install），雙擊 .bat 即可執行！
"""
import argparse
import ctypes
import json
import math
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone, timedelta

TW_TZ = timezone(timedelta(hours=8))
UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"

# 可選：若想在「持續監控模式」收到手機 Telegram 通知，填入你的 Token 與 Chat ID（留空則只在視窗提示）
TG_BOT_TOKEN = os.environ.get("H15_TG_TOKEN", "").strip()
TG_CHAT_ID   = os.environ.get("H15_TG_CHAT_ID", "").strip()

STRATEGIES = [
    {"id": "XAU_1H", "inst": "XAU-USDT-SWAP", "bar": "1H",    "tf_lbl": "1H K棒", "name": "XAU 1H SFP掃盤",     "wr": "71.4%", "sl_atr": 3.0, "tp1_rr": 1.0, "tp2_rr": 2.2, "arch": "XAU_1H_SFP"},
    {"id": "XAU_4H", "inst": "XAU-USDT-SWAP", "bar": "4H",    "tf_lbl": "4H K棒", "name": "XAU 4H EMA交叉",     "wr": "71.0%", "sl_atr": 3.0, "tp1_rr": 1.0, "tp2_rr": 0.0, "arch": "XAU_4H_CROSS"},
    {"id": "XAU_1D", "inst": "XAU-USDT-SWAP", "bar": "1Dutc", "tf_lbl": "1D K棒", "name": "XAU 1D EMA回踩",     "wr": "69.2%", "sl_atr": 2.0, "tp1_rr": 1.0, "tp2_rr": 0.0, "arch": "XAU_1D_PB"},
    {"id": "BTC_4H", "inst": "BTC-USDT-SWAP", "bar": "4H",    "tf_lbl": "4H K棒", "name": "BTC 4H MACD轉向",    "wr": "68.1%", "sl_atr": 3.0, "tp1_rr": 1.0, "tp2_rr": 2.2, "arch": "BTC_4H_MACD"},
    {"id": "BTC_1D", "inst": "BTC-USDT-SWAP", "bar": "1Dutc", "tf_lbl": "1D K棒", "name": "BTC 1D RSI(4)回踩",  "wr": "70.0%", "sl_atr": 3.5, "tp1_rr": 0.8, "tp2_rr": 1.8, "arch": "BTC_1D_RSI4"},
    {"id": "ETH_1D", "inst": "ETH-USDT-SWAP", "bar": "1Dutc", "tf_lbl": "1D K棒", "name": "ETH 1D CCI極端回穿", "wr": "69.6%", "sl_atr": 3.0, "tp1_rr": 0.8, "tp2_rr": 2.0, "arch": "ETH_1D_CCI"},
]

DEFAULT_SPECS = {
    "BTC-USDT-SWAP": {"ctVal": 0.01,  "lotSz": 0.01, "minSz": 0.01, "tickSz": 0.1},
    "ETH-USDT-SWAP": {"ctVal": 0.1,   "lotSz": 0.01, "minSz": 0.01, "tickSz": 0.01},
    "XAU-USDT-SWAP": {"ctVal": 0.001, "lotSz": 1.0,  "minSz": 1.0,  "tickSz": 0.1},
}


def disable_windows_quickedit():
    if os.name != "nt":
        return
    try:
        kernel32 = ctypes.windll.kernel32
        h = kernel32.GetStdHandle(-10)  # STD_INPUT_HANDLE
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(h, ctypes.byref(mode)):
            new_mode = (mode.value & ~0x0040) | 0x0080  # disable QUICK_EDIT, enable EXTENDED_FLAGS
            kernel32.SetConsoleMode(h, new_mode)
    except Exception:
        pass


def http_get_json(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def send_telegram(text):
    if not TG_BOT_TOKEN or not TG_CHAT_ID:
        return
    try:
        url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage"
        payload = json.dumps({"chat_id": TG_CHAT_ID, "text": text}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json", "User-Agent": UA}, method="POST")
        urllib.request.urlopen(req, timeout=10).read()
    except Exception:
        pass


def fetch_specs():
    specs = {k: dict(v) for k, v in DEFAULT_SPECS.items()}
    try:
        d = http_get_json("https://www.okx.com/api/v5/public/instruments?instType=SWAP")
        for row in d.get("data", []):
            iid = row.get("instId")
            if iid in specs:
                specs[iid] = {
                    "ctVal": float(row.get("ctVal", specs[iid]["ctVal"])),
                    "lotSz": float(row.get("lotSz", specs[iid]["lotSz"])),
                    "minSz": float(row.get("minSz", specs[iid]["minSz"])),
                    "tickSz": float(row.get("tickSz", specs[iid]["tickSz"])),
                }
    except Exception:
        pass
    return specs


def fetch_live_price(inst_id):
    try:
        d = http_get_json(f"https://www.okx.com/api/v5/market/ticker?instId={inst_id}")
        arr = d.get("data", [])
        if arr:
            return float(arr[0]["last"])
    except Exception:
        pass
    return None


def fetch_closed_candles(inst_id, bar, need=350):
    """Fetch confirmed closed candles (oldest -> newest) from OKX public API."""
    rows = {}
    after = ""
    # First call /market/candles for newest, then /market/history-candles
    for step in range(6):
        if step == 0:
            url = f"https://www.okx.com/api/v5/market/candles?instId={inst_id}&bar={bar}&limit=100"
        else:
            url = f"https://www.okx.com/api/v5/market/history-candles?instId={inst_id}&bar={bar}&limit=100&after={after}"
        d = http_get_json(url)
        arr = d.get("data", [])
        if not arr:
            break
        for c in arr:
            if c[8] == "1":  # strictly confirmed closed bar
                ts = int(c[0])
                rows[ts] = (ts, float(c[1]), float(c[2]), float(c[3]), float(c[4]))
        after = arr[-1][0]
        if len(rows) >= need:
            break
        time.sleep(0.08)
    ordered = [rows[k] for k in sorted(rows.keys())]
    return ordered[-need:]


# === Pure-Python Technical Indicators (matches Pine v6 & optimizer) ===
def calc_ema(vals, n):
    out = [None] * len(vals)
    if len(vals) < n:
        return out
    alpha = 2.0 / (n + 1.0)
    out[n - 1] = sum(vals[:n]) / n
    for i in range(n, len(vals)):
        out[i] = alpha * vals[i] + (1.0 - alpha) * out[i - 1]
    return out


def calc_rma(vals, n):
    out = [None] * len(vals)
    if len(vals) < n:
        return out
    alpha = 1.0 / n
    out[n - 1] = sum(vals[:n]) / n
    for i in range(n, len(vals)):
        out[i] = alpha * vals[i] + (1.0 - alpha) * out[i - 1]
    return out


def calc_atr(h, l, c, n=14):
    tr = [h[0] - l[0]]
    for i in range(1, len(c)):
        tr.append(max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])))
    return calc_rma(tr, n)


def calc_rsi(c, n=14):
    gains = [0.0]
    losses = [0.0]
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]
        gains.append(d if d > 0 else 0.0)
        losses.append(-d if d < 0 else 0.0)
    ag = calc_rma(gains, n)
    al = calc_rma(losses, n)
    out = [None] * len(c)
    for i in range(len(c)):
        if ag[i] is not None and al[i] is not None:
            if al[i] <= 1e-12:
                out[i] = 100.0
            else:
                rs = ag[i] / al[i]
                out[i] = 100.0 - (100.0 / (1.0 + rs))
    return out


def calc_macd_hist(c):
    e12 = calc_ema(c, 12)
    e26 = calc_ema(c, 26)
    macd = [0.0 if (e12[i] is None or e26[i] is None) else (e12[i] - e26[i]) for i in range(len(c))]
    sig = calc_ema(macd, 9)
    return [None if sig[i] is None else (macd[i] - sig[i]) for i in range(len(c))]


def calc_cci(h, l, c, n=20):
    tp = [(h[i] + l[i] + c[i]) / 3.0 for i in range(len(c))]
    out = [None] * len(c)
    for i in range(n - 1, len(c)):
        w = tp[i - n + 1 : i + 1]
        ma = sum(w) / n
        mad = sum(abs(x - ma) for x in w) / n
        out[i] = (tp[i] - ma) / (0.015 * mad) if mad > 1e-12 else 0.0
    return out


def round_tick(px, tick):
    if tick <= 0:
        return round(px, 2)
    dec = max(0, int(round(-math.log10(tick))))
    return round(round(px / tick) * tick, dec)


def calc_contracts(entry_px, risk_dist, risk_u, spec, max_lev=10.0, equity=50000.0):
    ct_val = spec["ctVal"]
    lot_sz = spec["lotSz"]
    min_sz = spec["minSz"]
    if risk_dist <= 0 or ct_val <= 0:
        return 0.0, 0.0
    raw_ct = risk_u / (risk_dist * ct_val)
    max_ct = (equity * max_lev) / (entry_px * ct_val)
    ct = min(raw_ct, max_ct)
    ct = math.floor(ct / lot_sz) * lot_sz
    if ct < min_sz:
        ct = min_sz
    dec = max(0, int(round(-math.log10(lot_sz)))) if lot_sz < 1 else 0
    ct = round(ct, dec)
    notional = ct * ct_val * entry_px
    return ct, notional


def eval_strategy(cfg, candles, live_px, spec, risk_u):
    ts = [x[0] for x in candles]
    o  = [x[1] for x in candles]
    h  = [x[2] for x in candles]
    l  = [x[3] for x in candles]
    c  = [x[4] for x in candles]
    n = len(c)

    atr14 = calc_atr(h, l, c, 14)
    arch = cfg["arch"]
    sigs = [0] * n  # 1=LONG, -1=SHORT

    if arch == "XAU_1H_SFP":
        et = calc_ema(c, 200)
        r14 = calc_rsi(c, 14)
        for i in range(50, n):
            if et[i] is None or r14[i] is None or atr14[i] is None:
                continue
            prev_hi = max(h[i - 48 : i])
            prev_lo = min(l[i - 48 : i])
            if l[i] < prev_lo and c[i] > prev_lo and c[i] > o[i] and r14[i] <= 45 and c[i] > et[i]:
                sigs[i] = 1
            elif h[i] > prev_hi and c[i] < prev_hi and c[i] < o[i] and r14[i] >= 55 and c[i] < et[i]:
                sigs[i] = -1

    elif arch == "XAU_4H_CROSS":
        ef = calc_ema(c, 12)
        es = calc_ema(c, 36)
        et = calc_ema(c, 200)
        for i in range(201, n):
            if None in (ef[i], es[i], ef[i - 1], es[i - 1], et[i], atr14[i]):
                continue
            if ef[i - 1] <= es[i - 1] and ef[i] > es[i] and c[i] > et[i]:
                sigs[i] = 1
            elif ef[i - 1] >= es[i - 1] and ef[i] < es[i] and c[i] < et[i]:
                sigs[i] = -1

    elif arch == "XAU_1D_PB":
        ef = calc_ema(c, 10)
        es = calc_ema(c, 30)
        et = calc_ema(c, 100)
        for i in range(101, n):
            if None in (ef[i], es[i], et[i], atr14[i]):
                continue
            if c[i] > et[i] and ef[i] > es[i] and l[i] <= ef[i] and c[i] > ef[i]:
                sigs[i] = 1
            elif c[i] < et[i] and ef[i] < es[i] and h[i] >= ef[i] and c[i] < ef[i]:
                sigs[i] = -1

    elif arch == "BTC_4H_MACD":
        et = calc_ema(c, 100)
        r14 = calc_rsi(c, 14)
        mh = calc_macd_hist(c)
        for i in range(102, n):
            if None in (et[i], r14[i], mh[i], mh[i - 1], mh[i - 2], atr14[i]):
                continue
            if mh[i] < 0 and mh[i] > mh[i - 1] and mh[i - 1] <= mh[i - 2] and r14[i] <= 48 and c[i] > o[i] and c[i] > et[i]:
                sigs[i] = 1
            elif mh[i] > 0 and mh[i] < mh[i - 1] and mh[i - 1] >= mh[i - 2] and r14[i] >= 52 and c[i] < o[i] and c[i] < et[i]:
                sigs[i] = -1

    elif arch == "BTC_1D_RSI4":
        e50 = calc_ema(c, 50)
        e200 = calc_ema(c, 200)
        r4 = calc_rsi(c, 4)
        for i in range(201, n):
            if None in (e50[i], e200[i], r4[i], r4[i - 1], atr14[i]):
                continue
            if e50[i] > e200[i] and r4[i - 1] <= 15 and r4[i] > 15 and c[i] > o[i]:
                sigs[i] = 1
            elif e50[i] < e200[i] and r4[i - 1] >= 85 and r4[i] < 85 and c[i] < o[i]:
                sigs[i] = -1

    elif arch == "ETH_1D_CCI":
        et = calc_ema(c, 100)
        cc = calc_cci(h, l, c, 20)
        for i in range(101, n):
            if None in (et[i], cc[i], cc[i - 1], atr14[i]):
                continue
            if cc[i - 1] <= -100 and cc[i] > -100 and c[i] > o[i] and c[i] > et[i]:
                sigs[i] = 1
            elif cc[i - 1] >= 100 and cc[i] < 100 and c[i] < o[i] and c[i] < et[i]:
                sigs[i] = -1

    last_idx = n - 1
    fresh_sig = sigs[last_idx]

    # Find most recent signal (could be fresh_sig or earlier)
    recent_idx = None
    for i in range(last_idx, -1, -1):
        if sigs[i] != 0:
            recent_idx = i
            break

    tick = spec["tickSz"]
    cur_px = live_px if live_px is not None else c[last_idx]
    cur_atr = atr14[last_idx] if atr14[last_idx] is not None else 0.0

    res = {
        "cfg": cfg,
        "cur_px": round_tick(cur_px, tick),
        "bar_time": datetime.fromtimestamp(ts[last_idx] / 1000, tz=TW_TZ).strftime("%m-%d %H:%M"),
        "fresh_sig": fresh_sig,
        "fresh_ts": ts[last_idx],
        "cur_1r": round_tick(cfg["sl_atr"] * cur_atr, tick),
        "recent": None,
    }

    if recent_idx is not None:
        d = sigs[recent_idx]
        # Entry reference: if fresh_sig, use live_px; if historical, use next bar open (or close if last bar)
        entry_px = cur_px if recent_idx == last_idx else o[recent_idx + 1]
        r_dist = cfg["sl_atr"] * atr14[recent_idx]
        sl_px = round_tick(entry_px - d * r_dist, tick)
        tp1_px = round_tick(entry_px + d * cfg["tp1_rr"] * r_dist, tick)
        tp2_px = round_tick(entry_px + d * cfg["tp2_rr"] * r_dist, tick) if cfg["tp2_rr"] > 0 else None
        be_px = round_tick(entry_px + d * 0.05 * r_dist, tick) if cfg["tp2_rr"] > 0 else None
        ct, notional = calc_contracts(entry_px, r_dist, risk_u, spec)

        # Check whether historical signal already hit SL or TP on subsequent bars
        hist_status = "★ 剛收線新訊號！可參考進場" if recent_idx == last_idx else "進行中（尚未觸及 SL/TP）"
        if recent_idx < last_idx:
            tp1_hit = False
            for j in range(recent_idx + 1, n):
                if d == 1:
                    if l[j] <= (be_px if tp1_hit else sl_px):
                        hist_status = "已於保本平倉 (TP1已達)" if tp1_hit else "已觸及止損 SL"
                        break
                    if tp2_px is not None and not tp1_hit and h[j] >= tp1_px:
                        tp1_hit = True
                        hist_status = "已達 TP1(平半倉)，剩餘半倉移保本中"
                    if tp2_px is not None and h[j] >= tp2_px:
                        hist_status = "已全部止盈 TP2"
                        break
                    if tp2_px is None and h[j] >= tp1_px:
                        hist_status = "已止盈 TP"
                        break
                else:
                    if h[j] >= (be_px if tp1_hit else sl_px):
                        hist_status = "已於保本平倉 (TP1已達)" if tp1_hit else "已觸及止損 SL"
                        break
                    if tp2_px is not None and not tp1_hit and l[j] <= tp1_px:
                        tp1_hit = True
                        hist_status = "已達 TP1(平半倉)，剩餘半倉移保本中"
                    if tp2_px is not None and l[j] <= tp2_px:
                        hist_status = "已全部止盈 TP2"
                        break
                    if tp2_px is None and l[j] <= tp1_px:
                        hist_status = "已止盈 TP"
                        break

        res["recent"] = {
            "dir": "做多 LONG" if d == 1 else "做空 SHORT",
            "dir_num": d,
            "sig_time": datetime.fromtimestamp(ts[recent_idx] / 1000, tz=TW_TZ).strftime("%Y-%m-%d %H:%M"),
            "bars_ago": last_idx - recent_idx,
            "entry_px": round_tick(entry_px, tick),
            "sl_px": sl_px,
            "tp1_px": tp1_px,
            "tp2_px": tp2_px,
            "be_px": be_px,
            "contracts": ct,
            "notional_u": round(notional, 1),
            "margin_10x": round(notional / 10.0, 1),
            "status": hist_status,
        }
    return res


def print_report(results, risk_u):
    now_str = datetime.now(TW_TZ).strftime("%Y-%m-%d %H:%M:%S UTC+8")
    print("=" * 92)
    print(f"  H15 主流幣與黃金 高勝率點位掃描器 (純公開行情唯讀｜絕不自動下單)  |  R = {risk_u:.0f} USDT")
    print(f"  掃描時間：{now_str}")
    print("=" * 92)

    fresh_list = [r for r in results if r["fresh_sig"] != 0]
    if fresh_list:
        print("\n  ★★★ 當前有最新觸發訊號！請核對下方開倉位與 SL / TP ★★★")
    else:
        print("\n  [目前最新收盤 K 棒無新訊號 — 以下列出 6 支策略現價與「最近一次訊號 / 持倉參考點位」]")

    for r in results:
        c = r["cfg"]
        rec = r["recent"]
        print("-" * 92)
        tag = ">>> ★ 新訊號觸發 <<<" if r["fresh_sig"] != 0 else "等待下一個訊號"
        print(f"[{c['name']}] ({c['inst']} | {c['tf_lbl']} | 歷史勝率 {c['wr']})  現價: {r['cur_px']}  |  {tag}")
        if rec:
            print(f"  最近訊號：{rec['sig_time']} ({rec['bars_ago']} 根前)  方向：【{rec['dir']}】  狀態：{rec['status']}")
            if rec["tp2_px"] is not None:
                print(f"  ► 開倉參考價 (Entry)：{rec['entry_px']}")
                print(f"  ► 止損位置   (SL)   ：{rec['sl_px']}   (達 TP1 後止損移至保本 {rec['be_px']})")
                print(f"  ► 第一止盈   (TP1)  ：{rec['tp1_px']}   (先平 50% 鎖利並移保本)")
                print(f"  ► 第二止盈   (TP2)  ：{rec['tp2_px']}   (剩餘 50% 目標)")
            else:
                print(f"  ► 開倉參考價 (Entry)：{rec['entry_px']}")
                print(f"  ► 止損位置   (SL)   ：{rec['sl_px']}")
                print(f"  ► 止盈目標   (TP)   ：{rec['tp1_px']}   (全倉 100% 止盈)")
            print(f"  ► 建議開倉量 (R={risk_u:.0f}U)：{rec['contracts']} 張  (名義價值約 {rec['notional_u']:,.0f} U ｜ 10x 保證金約 {rec['margin_10x']:,.0f} U)")
        else:
            print(f"  近期 350 根 K 棒內無觸發訊號 ｜ 當前 1R 止損距離參考：±{r['cur_1r']}")
    print("=" * 92)
    print("  風控提醒：同幣種（如 XAU 1H/4H/1D 或 BTC 4H/1D）同一時間最多只參考 1 筆，方向相反不開單。")
    print("=" * 92)


def run_once(risk_u, specs, notified_set):
    live_prices = {}
    candle_cache = {}
    results = []

    for cfg in STRATEGIES:
        inst = cfg["inst"]
        bar = cfg["bar"]
        if inst not in live_prices:
            live_prices[inst] = fetch_live_price(inst)
        ck = (inst, bar)
        if ck not in candle_cache:
            candle_cache[ck] = fetch_closed_candles(inst, bar, need=350)
        res = eval_strategy(cfg, candle_cache[ck], live_prices[inst], specs[inst], risk_u)
        results.append(res)

        if res["fresh_sig"] != 0 and res["recent"]:
            nk = (cfg["id"], res["fresh_ts"])
            if nk not in notified_set:
                notified_set.add(nk)
                rec = res["recent"]
                tp_line = f"TP1(50%保本): {rec['tp1_px']} / TP2: {rec['tp2_px']}" if rec["tp2_px"] else f"TP: {rec['tp1_px']}"
                msg = (
                    f"★ [H15 點位訊號] {cfg['name']} ({cfg['tf_lbl']})\n"
                    f"方向: {rec['dir']}\n"
                    f"建議開倉: {rec['entry_px']}\n"
                    f"止損 SL: {rec['sl_px']}\n"
                    f"{tp_line}\n"
                    f"建議張數(R={risk_u:.0f}U): {rec['contracts']} 張"
                )
                send_telegram(msg)
                if os.name == "nt":
                    try:
                        import winsound
                        winsound.Beep(1000, 350)
                    except Exception:
                        pass

    print_report(results, risk_u)
    return results


def main():
    disable_windows_quickedit()
    parser = argparse.ArgumentParser(description="H15 BTC/ETH/XAU 高勝率點位掃描器")
    parser.add_argument("--risk", type=float, default=150.0, help="單筆固定風險 R (USDT)，預設 150")
    parser.add_argument("--watch", action="store_true", help="持續每 60 秒自動監控模式")
    parser.add_argument("--interval", type=int, default=60, help="監控輪詢間隔（秒），預設 60")
    args = parser.parse_args()

    specs = fetch_specs()
    notified = set()

    if not args.watch:
        run_once(args.risk, specs, notified)
        return

    print("啟動持續監控模式（按 Ctrl+C 結束）...")
    while True:
        try:
            if os.name == "nt":
                os.system("cls")
            run_once(args.risk, specs, notified)
        except Exception as e:
            print(f"[輪詢錯誤] {e}")
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
