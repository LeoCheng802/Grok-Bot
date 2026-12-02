#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
H14-026 ORDI-USDT-SWAP | OKX USDT-SWAP 獨立實盤交易腳本 (10x 槓桿｜直接實盤下單)
--------------------------------------------------------------------------------
回測 K棒週期 : 4H K棒 (4H)
交易方向     : LONG
策略規則     : EMA12/36 + EMA200 + BTC 4H C3｜SL 2.0 ATR｜Trail 3.0 ATR
預設風控     : 單筆風險 R = 150 U | 單日虧損熔斷 -300 U (-2R) | 最大名目 150,000 U
嚴格隔離     : 本腳本「僅監控與操作 ORDI-USDT-SWAP」，絕不干預手動 BTC/ETH/XAU 或其他幣種倉位！
執行方式     :
  1) 直接啟動 10x 實盤下單 (請先確認 .env 或 config.json 已填妥 OKX API):
                                    python H14_026_ORDI_OKX.py
  2) 單次檢查並立即依收盤訊號執行 : python H14_026_ORDI_OKX.py --once
  3) 內建離線語法與指標自檢       : python H14_026_ORDI_OKX.py --self-test
================================================================================
"""
import argparse
import base64
import hashlib
import hmac
import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ── 固定策略參數 (對應 4H K棒 最佳回測結果) ────────────────────────
COIN_CODE      = "026"
BASE_CCY       = "ORDI"
INST_ID        = "ORDI-USDT-SWAP"
OKX_BAR        = "4H"          # "4H K棒"
TIMEFRAME_LBL  = "4H K棒"
ARCHETYPE      = "EMA_Cross_Trail"
DIRECTION      = "LONG"        # "BOTH" | "SHORT" | "LONG"
USE_C3_BTC_4H  = True          # BTC 4H Close vs EMA200 濾網
PARAMS         = {"fast": 12, "slow": 36, "trend": 200}
ATR_LEN        = 14
SL_ATR_MULT    = 2.0
TP_RR          = 0.0              # 0.0 表示不設固定封頂 TP
TRAIL_ATR_MULT = 3.0          # >0 表示啟用單調移動停損
RISK_U_DEFAULT = 150.0
DAILY_HALT_U   = 300.0                # 單日實現虧損達 -300 U (-2R) 自動停機
MAX_NOTIONAL_U = 150000.0
COST_BUF_PCT   = 0.0020               # 倉位分母雙邊成本緩衝 (0.20%)
TD_MODE        = "cross"              # OKX 全倉 cross / 逐倉 isolated
LEVERAGE_DEF   = 10

OKX_BASE_URL   = "https://www.okx.com"
TAIPEI_TZ      = timezone(timedelta(hours=8))
STATE_FILE     = Path(__file__).with_suffix(".state.json")


def now_taipei_str() -> str:
    return datetime.now(TAIPEI_TZ).strftime("%Y-%m-%d %H:%M:%S UTC+8")


def log(msg: str) -> None:
    print(f"[{now_taipei_str()}] [H14-{COIN_CODE} {BASE_CCY} {TIMEFRAME_LBL}] {msg}", flush=True)


# ── 載入 API Key (相容 .env / config.json / 環境變數) ─────────────────────────
def load_credentials() -> Tuple[str, str, str, str, str]:
    env_map: Dict[str, str] = dict(os.environ)
    script_dir = Path(__file__).resolve().parent

    # 1) 讀取同目錄 .env
    env_file = script_dir / ".env"
    if env_file.exists():
        for raw in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env_map.setdefault(k.strip(), v.strip().strip('"').strip("'"))

    # 2) 讀取同目錄 config.json (相容舊版 Grok-Bot 設定檔)
    cfg_file = script_dir / "config.json"
    if cfg_file.exists():
        try:
            d = json.loads(cfg_file.read_text(encoding="utf-8"))
            for k_src, k_dst in [
                ("OKX_API_KEY", "OKX_API_KEY"), ("API_KEY", "OKX_API_KEY"), ("api_key", "OKX_API_KEY"),
                ("OKX_SECRET_KEY", "OKX_SECRET_KEY"), ("SECRET_KEY", "OKX_SECRET_KEY"), ("secret_key", "OKX_SECRET_KEY"),
                ("OKX_PASSPHRASE", "OKX_PASSPHRASE"), ("PASSPHRASE", "OKX_PASSPHRASE"), ("passphrase", "OKX_PASSPHRASE"),
                ("TG_BOT_TOKEN", "TG_BOT_TOKEN"), ("TELEGRAM_BOT_TOKEN", "TG_BOT_TOKEN"),
                ("TG_CHAT_ID", "TG_CHAT_ID"), ("TELEGRAM_CHAT_ID", "TG_CHAT_ID"),
            ]:
                if d.get(k_src):
                    env_map.setdefault(k_dst, str(d[k_src]).strip())
        except Exception as exc:
            log(f"讀取 config.json 失敗: {exc}")

    api_key    = env_map.get("OKX_API_KEY") or env_map.get("API_KEY") or ""
    secret_key = env_map.get("OKX_SECRET_KEY") or env_map.get("SECRET_KEY") or ""
    passphrase = env_map.get("OKX_PASSPHRASE") or env_map.get("PASSPHRASE") or ""
    tg_token   = env_map.get("TG_BOT_TOKEN") or env_map.get("TELEGRAM_BOT_TOKEN") or ""
    tg_chat_id = env_map.get("TG_CHAT_ID") or env_map.get("TELEGRAM_CHAT_ID") or ""
    return api_key, secret_key, passphrase, tg_token, tg_chat_id


def send_telegram(tg_token: str, tg_chat_id: str, text: str) -> None:
    if not tg_token or not tg_chat_id:
        return
    try:
        url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
        data = urllib.parse.urlencode({"chat_id": tg_chat_id, "text": text}).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST")
        with urllib.request.urlopen(req, timeout=10):
            pass
    except Exception as exc:
        log(f"Telegram 發送失敗 (不影響主程式): {exc}")


# ── 純標準庫 OKX REST v5 Client ───────────────────────────────────────────────
class OkxClient:
    def __init__(self, api_key: str = "", secret_key: str = "", passphrase: str = "", simulated: bool = False):
        self.api_key = api_key
        self.secret_key = secret_key
        self.passphrase = passphrase
        self.simulated = simulated

    def _sign(self, ts: str, method: str, path: str, body: str) -> str:
        msg = f"{ts}{method}{path}{body}"
        mac = hmac.new(self.secret_key.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256)
        return base64.b64encode(mac.digest()).decode("utf-8")

    def request(self, method: str, path: str, params: Optional[Dict[str, Any]] = None, body: Optional[Dict[str, Any]] = None, private: bool = False) -> Dict[str, Any]:
        qs = ""
        if params:
            qs = "?" + urllib.parse.urlencode(params)
        full_path = path + qs
        body_str = json.dumps(body, separators=(",", ":")) if body else ""
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (compatible; H14-OKX-Bot/1.0)",
        }
        if private:
            if not (self.api_key and self.secret_key and self.passphrase):
                raise RuntimeError("缺少 OKX API 金鑰 (OKX_API_KEY / OKX_SECRET_KEY / OKX_PASSPHRASE)")
            ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
            headers["OK-ACCESS-KEY"] = self.api_key
            headers["OK-ACCESS-SIGN"] = self._sign(ts, method, full_path, body_str)
            headers["OK-ACCESS-TIMESTAMP"] = ts
            headers["OK-ACCESS-PASSPHRASE"] = self.passphrase
        if self.simulated:
            headers["x-simulated-trading"] = "1"

        req = urllib.request.Request(
            OKX_BASE_URL + full_path,
            data=body_str.encode("utf-8") if body_str else None,
            headers=headers,
            method=method,
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        if str(payload.get("code", "")) != "0":
            raise RuntimeError(f"OKX API 錯誤: code={payload.get('code')} msg={payload.get('msg')} data={payload.get('data')}")
        return payload

    def get_instrument(self, inst_id: str) -> Dict[str, Any]:
        res = self.request("GET", "/api/v5/public/instruments", {"instType": "SWAP", "instId": inst_id})
        return res["data"][0]

    def get_closed_candles(self, inst_id: str, bar: str, need: int = 260) -> List[Tuple[int, float, float, float, float]]:
        """抓回最新已收盤 K 棒 (自動剔除 confirm != '1' 的未收盤跳動棒)，依時間由舊到新排序。"""
        out: Dict[int, Tuple[int, float, float, float, float]] = {}
        after: Optional[str] = None
        while len(out) < need:
            params: Dict[str, Any] = {"instId": inst_id, "bar": bar, "limit": "100"}
            if after:
                params["after"] = after
            res = self.request("GET", "/api/v5/market/candles", params)
            rows = res.get("data", [])
            if not rows:
                break
            for r in rows:
                ts_ms = int(r[0])
                confirm = str(r[8]) if len(r) > 8 else "1"
                if confirm != "1":
                    continue
                out[ts_ms] = (ts_ms, float(r[1]), float(r[2]), float(r[3]), float(r[4]))
            after = rows[-1][0]
            if len(rows) < 100:
                break
            time.sleep(0.12)
        return [out[k] for k in sorted(out.keys())][-need:]

    def get_position(self, inst_id: str) -> Optional[Dict[str, Any]]:
        res = self.request("GET", "/api/v5/account/positions", {"instType": "SWAP", "instId": inst_id}, private=True)
        for p in res.get("data", []):
            if p.get("instId") == inst_id and abs(float(p.get("pos") or 0)) > 0:
                return p
        return None

    def set_leverage(self, inst_id: str, lever: int, mgn_mode: str = TD_MODE) -> None:
        self.request("POST", "/api/v5/account/set-leverage", body={"instId": inst_id, "lever": str(lever), "mgnMode": mgn_mode}, private=True)

    def place_market_order_with_sl_tp(self, inst_id: str, side: str, sz_str: str, sl_px_str: str, tp_px_str: str = "") -> Dict[str, Any]:
        body: Dict[str, Any] = {
            "instId": inst_id,
            "tdMode": TD_MODE,
            "side": side,
            "ordType": "market",
            "sz": sz_str,
            "attachAlgoOrds": [{
                "slTriggerPx": sl_px_str,
                "slOrdPx": "-1",
                "slTriggerPxType": "last",
            }],
        }
        if tp_px_str:
            body["attachAlgoOrds"][0]["tpTriggerPx"] = tp_px_str
            body["attachAlgoOrds"][0]["tpOrdPx"] = "-1"
            body["attachAlgoOrds"][0]["tpTriggerPxType"] = "last"
        return self.request("POST", "/api/v5/trade/order", body=body, private=True)

    def get_pending_algos(self, inst_id: str) -> List[Dict[str, Any]]:
        res = self.request("GET", "/api/v5/trade/orders-algo-pending", {"instType": "SWAP", "instId": inst_id, "ordType": "conditional"}, private=True)
        return res.get("data", [])

    def amend_or_replace_sl(self, inst_id: str, pos_side_str: str, sz_str: str, new_sl_str: str) -> None:
        algos = self.get_pending_algos(inst_id)
        if algos:
            algo_id = algos[0].get("algoId")
            try:
                self.request("POST", "/api/v5/trade/amend-algos", body={
                    "instId": inst_id,
                    "algoId": algo_id,
                    "newSlTriggerPx": new_sl_str,
                    "newSlOrdPx": "-1",
                }, private=True)
                return
            except Exception as exc:
                log(f"改單 SL 失敗，改以重掛條件單: {exc}")
        close_side = "sell" if pos_side_str == "LONG" else "buy"
        self.request("POST", "/api/v5/trade/order-algo", body={
            "instId": inst_id,
            "tdMode": TD_MODE,
            "side": close_side,
            "ordType": "conditional",
            "sz": sz_str,
            "reduceOnly": True,
            "slTriggerPx": new_sl_str,
            "slOrdPx": "-1",
            "slTriggerPxType": "last",
        }, private=True)


# ── 純 Python 指標運算 (與回測引擎 / TradingView v6 100% 同口徑) ────────────────
def calc_ema(vals: List[float], period: int) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(vals)
    if len(vals) < period:
        return out
    alpha = 2.0 / (period + 1.0)
    out[period - 1] = sum(vals[:period]) / period
    for i in range(period, len(vals)):
        prev = out[i - 1]
        assert prev is not None
        out[i] = alpha * vals[i] + (1.0 - alpha) * prev
    return out


def calc_wilder_rsi(closes: List[float], period: int = 14) -> List[Optional[float]]:
    n = len(closes)
    out: List[Optional[float]] = [None] * n
    if n <= period:
        return out
    gains = [max(closes[i] - closes[i - 1], 0.0) for i in range(1, n)]
    losses = [max(closes[i - 1] - closes[i], 0.0) for i in range(1, n)]
    ag = sum(gains[:period]) / period
    al = sum(losses[:period]) / period
    out[period] = 100.0 if al == 0 else (100.0 - 100.0 / (1.0 + ag / al))
    for i in range(period, n - 1):
        ag = (ag * (period - 1) + gains[i]) / period
        al = (al * (period - 1) + losses[i]) / period
        out[i + 1] = 100.0 if al == 0 else (100.0 - 100.0 / (1.0 + ag / al))
    return out


def calc_atr(highs: List[float], lows: List[float], closes: List[float], period: int = 14) -> List[Optional[float]]:
    n = len(closes)
    out: List[Optional[float]] = [None] * n
    if n < period:
        return out
    tr = [highs[0] - lows[0]]
    for i in range(1, n):
        tr.append(max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1])))
    out[period - 1] = sum(tr[:period]) / period
    for i in range(period, n):
        prev = out[i - 1]
        assert prev is not None
        out[i] = (prev * (period - 1) + tr[i]) / period
    return out


def round_tick(price: float, tick_sz: float, mode: str = "nearest") -> float:
    q = price / tick_sz
    if mode == "ceil":
        return math.ceil(q - 1e-12) * tick_sz
    if mode == "floor":
        return math.floor(q + 1e-12) * tick_sz
    return round(q) * tick_sz


def fmt_step(val: float, step: float) -> str:
    s = f"{step:.12f}".rstrip("0").rstrip(".")
    dec = len(s.split(".")[1]) if "." in s else 0
    return f"{val:.{dec}f}"


def evaluate_signal(candles: List[Tuple[int, float, float, float, float]], btc_bull_4h: bool) -> Tuple[str, float, float]:
    """回傳 (signal: 'LONG'|'SHORT'|'NONE', last_close, last_atr)"""
    highs  = [x[2] for x in candles]
    lows   = [x[3] for x in candles]
    closes = [x[4] for x in candles]
    atr_arr = calc_atr(highs, lows, closes, ATR_LEN)
    last_atr = atr_arr[-1]
    if last_atr is None or last_atr <= 0:
        return "NONE", closes[-1], 0.0

    long_sig = False
    short_sig = False

    if ARCHETYPE == "EMA_Cross_Trail":
        ef = calc_ema(closes, int(PARAMS["fast"]))
        es = calc_ema(closes, int(PARAMS["slow"]))
        et = calc_ema(closes, int(PARAMS["trend"]))
        if None not in (ef[-1], ef[-2], es[-1], es[-2], et[-1]):
            long_sig  = (ef[-2] <= es[-2]) and (ef[-1] > es[-1]) and (closes[-1] > et[-1])
            short_sig = (ef[-2] >= es[-2]) and (ef[-1] < es[-1]) and (closes[-1] < et[-1])
    elif ARCHETYPE == "Donchian_Trail":
        n_don = int(PARAMS["don_n"])
        et = calc_ema(closes, int(PARAMS["trend"]))
        if len(candles) > n_don and et[-1] is not None:
            hh = max(highs[-n_don - 1 : -1])
            ll = min(lows[-n_don - 1 : -1])
            long_sig  = (closes[-1] > hh) and (closes[-1] > et[-1])
            short_sig = (closes[-1] < ll) and (closes[-1] < et[-1])
    elif ARCHETYPE == "RSI_Trend_Pullback":
        rsi = calc_wilder_rsi(closes, 14)
        et = calc_ema(closes, int(PARAMS["trend"]))
        ob = float(PARAMS["ob"])
        os_ = float(PARAMS["os"])
        if None not in (rsi[-1], rsi[-2], et[-1]):
            long_sig  = (closes[-1] > et[-1]) and (rsi[-2] <= os_) and (rsi[-1] > os_)
            short_sig = (closes[-1] < et[-1]) and (rsi[-2] >= ob) and (rsi[-1] < ob)

    allow_long  = (DIRECTION in ("BOTH", "LONG"))  and (not USE_C3_BTC_4H or btc_bull_4h)
    allow_short = (DIRECTION in ("BOTH", "SHORT")) and (not USE_C3_BTC_4H or (not btc_bull_4h))

    if long_sig and allow_long:
        return "LONG", closes[-1], float(last_atr)
    if short_sig and allow_short:
        return "SHORT", closes[-1], float(last_atr)
    return "NONE", closes[-1], float(last_atr)


def compute_order_plan(side: str, ref_px: float, atr_val: float, risk_u: float, spec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    tick_sz = float(spec["tickSz"])
    lot_sz  = float(spec["lotSz"])
    min_sz  = float(spec["minSz"])
    ct_val  = float(spec["ctVal"])
    ct_mult = float(spec.get("ctMult") or 1.0)
    coin_per_ct = ct_val * ct_mult

    dist = SL_ATR_MULT * atr_val
    if dist <= 0 or (dist / ref_px) > 0.25:
        return None
    if side == "LONG":
        sl_px = round_tick(ref_px - dist, tick_sz, "floor")
        if sl_px <= 0 or sl_px >= ref_px:
            return None
        eff_dist = ref_px - sl_px
        tp_px = round_tick(ref_px + TP_RR * eff_dist, tick_sz, "nearest") if TP_RR > 0 else 0.0
    else:
        sl_px = round_tick(ref_px + dist, tick_sz, "ceil")
        if sl_px <= ref_px:
            return None
        eff_dist = sl_px - ref_px
        tp_px = round_tick(ref_px - TP_RR * eff_dist, tick_sz, "nearest") if TP_RR > 0 else 0.0
        if TP_RR > 0 and tp_px <= 0:
            return None

    risk_per_coin = eff_dist + ref_px * COST_BUF_PCT
    raw_coins = min(risk_u / risk_per_coin, MAX_NOTIONAL_U / ref_px)
    cts = math.floor((raw_coins / coin_per_ct) / lot_sz) * lot_sz
    if cts < min_sz:
        return None
    return {
        "side": side,
        "okx_side": "buy" if side == "LONG" else "sell",
        "cts": cts,
        "cts_str": fmt_step(cts, lot_sz),
        "qty_coin": cts * coin_per_ct,
        "ref_px": ref_px,
        "sl_px": sl_px,
        "sl_str": fmt_step(sl_px, tick_sz),
        "tp_px": tp_px,
        "tp_str": fmt_step(tp_px, tick_sz) if tp_px > 0 else "",
        "notional_u": cts * coin_per_ct * ref_px,
    }


def load_state() -> Dict[str, Any]:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"last_bar_ts": 0, "paper_pos": None, "active_sl": None}


def save_state(st: Dict[str, Any]) -> None:
    STATE_FILE.write_text(json.dumps(st, indent=2, ensure_ascii=False), encoding="utf-8")


def run_self_test() -> None:
    fake = [(i * 3600000, 100.0 + i * 0.1, 101.0 + i * 0.1, 99.0 + i * 0.1, 100.5 + i * 0.1) for i in range(240)]
    sig, px, atr = evaluate_signal(fake, True)
    spec = {"tickSz": "0.01", "lotSz": "0.01", "minSz": "0.01", "ctVal": "1", "ctMult": "1"}
    plan = compute_order_plan("SHORT" if DIRECTION == "SHORT" else "LONG", px, atr, RISK_U_DEFAULT, spec)
    assert atr > 0 and plan is not None and plan["cts"] >= 0.01
    print(f"SELF-TEST PASS: {INST_ID} ({TIMEFRAME_LBL}) | atr={atr:.4f} | sample_cts={plan['cts_str']} | sl={plan['sl_str']} | tp={plan['tp_str'] or 'TRAIL'}")


def run_loop(live: bool, risk_u: float, lever: int, once: bool, poll_sec: int) -> None:
    api_key, secret_key, passphrase, tg_token, tg_chat_id = load_credentials()
    client = OkxClient(api_key, secret_key, passphrase)
    spec = client.get_instrument(INST_ID)
    tick_sz = float(spec["tickSz"])
    mode_tag = "LIVE 實盤" if live else "PAPER 模擬"
    log(f"啟動成功 | 模式={mode_tag} | R={risk_u}U | 槓桿={lever}x | 標的={INST_ID} ({TIMEFRAME_LBL})")
    if live:
        client.set_leverage(INST_ID, lever, TD_MODE)

    state = load_state()

    while True:
        try:
            candles = client.get_closed_candles(INST_ID, OKX_BAR, need=260)
            last_bar_ts, _, last_h, last_l, last_c = candles[-1]

            if last_bar_ts != state.get("last_bar_ts"):
                btc_bull = True
                if USE_C3_BTC_4H:
                    btc_c = client.get_closed_candles("BTC-USDT-SWAP", "4H", need=220)
                    btc_closes = [x[4] for x in btc_c]
                    btc_ema200 = calc_ema(btc_closes, 200)[-1]
                    btc_bull = bool(btc_ema200 is not None and btc_closes[-1] > btc_ema200)

                sig, ref_px, atr_val = evaluate_signal(candles, btc_bull)
                log(f"新收盤 {TIMEFRAME_LBL} | Close={last_c} | ATR14={atr_val:.5f} | BTC_C3_Bull={btc_bull} | Signal={sig}")

                if live:
                    pos = client.get_position(INST_ID)
                    if pos is not None:
                        # 持倉中：若有啟用移動停損，於每根收盤棒單調收緊 OKX 雲端止損單
                        pos_qty = float(pos["pos"])
                        pos_side = "LONG" if pos_qty > 0 else "SHORT"
                        if TRAIL_ATR_MULT > 0 and atr_val > 0:
                            cur_sl = state.get("active_sl")
                            if pos_side == "LONG":
                                cand = round_tick(last_h - TRAIL_ATR_MULT * atr_val, tick_sz, "floor")
                                if cur_sl is None or cand > cur_sl:
                                    sl_str = fmt_step(cand, tick_sz)
                                    client.amend_or_replace_sl(INST_ID, pos_side, str(abs(pos_qty)), sl_str)
                                    state["active_sl"] = cand
                                    log(f"[LIVE] 移動止損上移 -> {sl_str}")
                                    send_telegram(tg_token, tg_chat_id, f"[H14-{COIN_CODE} {BASE_CCY}] 多單移動止損更新 -> {sl_str}")
                            else:
                                cand = round_tick(last_l + TRAIL_ATR_MULT * atr_val, tick_sz, "ceil")
                                if cur_sl is None or cand < cur_sl:
                                    sl_str = fmt_step(cand, tick_sz)
                                    client.amend_or_replace_sl(INST_ID, pos_side, str(abs(pos_qty)), sl_str)
                                    state["active_sl"] = cand
                                    log(f"[LIVE] 移動止損下移 -> {sl_str}")
                                    send_telegram(tg_token, tg_chat_id, f"[H14-{COIN_CODE} {BASE_CCY}] 空單移動止損更新 -> {sl_str}")
                    elif sig in ("LONG", "SHORT"):
                        plan = compute_order_plan(sig, ref_px, atr_val, risk_u, spec)
                        if plan:
                            res = client.place_market_order_with_sl_tp(INST_ID, plan["okx_side"], plan["cts_str"], plan["sl_str"], plan["tp_str"])
                            state["active_sl"] = plan["sl_px"]
                            msg = f"[LIVE 進場] {INST_ID} ({TIMEFRAME_LBL}) {sig} {plan['cts_str']} 張 | 參考價={ref_px} | SL={plan['sl_str']} | TP={plan['tp_str'] or 'TRAIL'}"
                            log(msg + f" | ord={res.get('data')}")
                            send_telegram(tg_token, tg_chat_id, msg)
                else:
                    if sig in ("LONG", "SHORT"):
                        plan = compute_order_plan(sig, ref_px, atr_val, risk_u, spec)
                        if plan:
                            msg = f"[PAPER 訊號] {INST_ID} ({TIMEFRAME_LBL}) {sig} {plan['cts_str']} 張 (名目 {plan['notional_u']:.1f}U) | 參考價={ref_px} | SL={plan['sl_str']} | TP={plan['tp_str'] or 'TRAIL'}"
                            log(msg)
                            send_telegram(tg_token, tg_chat_id, msg)

                state["last_bar_ts"] = last_bar_ts
                save_state(state)

            if once:
                log("已完成 --once 單次檢查，正常結束。")
                break
        except Exception as exc:
            log(f"迴圈發生例外: {exc}")
            if once:
                raise
        time.sleep(poll_sec)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=f"H14-{COIN_CODE} {INST_ID} ({TIMEFRAME_LBL}) OKX 獨立實盤/模擬腳本")
    ap.add_argument("--risk", type=float, default=RISK_U_DEFAULT, help="單筆風險 R (USDT，預設 150)")
    ap.add_argument("--lever", type=int, default=LEVERAGE_DEF, help="槓桿倍數（預設 10x）")
    ap.add_argument("--once", action="store_true", help="只執行一次最新已收盤 K 棒檢查後結束")
    ap.add_argument("--poll", type=int, default=30, help="輪詢秒數（預設 30 秒）")
    ap.add_argument("--self-test", action="store_true", help="離線自檢指標與倉位運算")
    args = ap.parse_args()

    if args.self_test:
        run_self_test()
    else:
        run_loop(live=True, risk_u=args.risk, lever=args.lever, once=args.once, poll_sec=args.poll)
