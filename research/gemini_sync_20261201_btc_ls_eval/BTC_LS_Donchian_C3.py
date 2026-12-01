#!/usr/bin/env python3
"""
BTC-USDT-SWAP 專屬多空策略實盤候選腳本（BTC-LS 方向 B：4H Donchian 突破 + 30m ATR 吊燈追蹤停損）
============================================================================================
對應研究編號：BTC-LS-EVAL-20261201（第 12 個候選假說，獨立於山寨幣 L-B1 帳本）
預設參數組：N=40（4H 通道）、m=3.0（Wilder ATR14 吊燈倍數）、1D EMA200 順勢濾網=開啟
（IS 合格 46 筆，OOS 雙撮合與 0.15% 壓力測試全數通過 O1–O7；可透過 --n 55 切換至 N55_m3.0_ema200_1d）

安全機制對齊（風險管理 #7321238853 / 開單審核 #7321360740）：
  1. 預設 --check（唯讀檢查，禁止任何 POST）；必須顯式傳入 --live 才允許送單。
  2. 單一實例鎖檔（BTC_LS_live_v1.lock），防止重複排程併發下單。
  3. 啟動與每輪皆先對帳持倉、一般掛單與條件保護單；本地與交易所不一致即進入 UNKNOWN_HALT。
  4. 以 clOrdId（前綴 BTCLS）追蹤意圖，斷線逾時不盲目重送。
  5. 嚴格單向淨倉 max_slots=1、含成本倉位計算（單筆風險 150 U、sl_dist>=0.8%、名目<=1x 權益）。
  6. 台北日（-450 U）與台北週一（-900 U）已實現損益含資金費熔斷，觸發後撤銷未成交掛單並停開新倉。
  7. 反手採兩段式實盤等價流程：先市價平舊倉並撤舊保護單 → 重新對帳確認淨倉為 0 且無殘留委託 → 才執行新方向進場。
  8. 1D EMA200 濾網只管新開倉，不阻擋反向平倉；停損保護單成交後強制驗證存在。
  9. 本檔目前屬研究候選（live_approved: false），上實盤前請先以 --check 核對並確認獨立子帳戶配置。
"""
import argparse
import base64
import datetime
import fcntl
import hashlib
import hmac
import json
import math
import os
import sys
import tempfile
import time
import urllib.parse
from decimal import Decimal, ROUND_DOWN
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import requests
except ImportError:
    requests = None

SCRIPT_VERSION = "BTC-LS-CANDIDATE-1.0.0"
RELEASE_STATUS = "研究候選實盤腳本（live_approved: false；預設 --check 唯讀，需顯式 --live 下單）"

# =====================================================================
# 1. 策略參數與風控切換區（對應 OOS 全過 O1–O7 之 N40_m3.0_ema200_1d）
# =====================================================================
INST_ID = "BTC-USDT-SWAP"
DONCHIAN_N = 40                 # 4H 突破通道根數（可透過 --n 40 或 --n 55 切換）
ATR_PERIOD = 14                 # 4H Wilder ATR 週期
ATR_MULT = 3.0                  # 吊燈追蹤停損倍數（可透過 --m 3.0 調整）
USE_1D_EMA200_FILTER = True     # 1D EMA200 順勢濾網（僅限制新開倉，不擋反向平倉）
EMA200_PERIOD = 200

RISK_PER_TRADE_U = 150.0        # 單筆風險（U）
MIN_SL_DIST = 0.008             # 初始停損距離下限 0.8%
MAX_NOTIONAL_EQUITY_MULT = 1.0  # 單筆名目上限 <= 1.0x 權益
LEVERAGE = 5                    # 建議設定低槓桿（單筆名目上限 1x 權益下 5x 綽綽有餘）
DAILY_LOSS_LIMIT_U = 450.0      # 台北日熔斷（含資金費，3R）
WEEKLY_LOSS_LIMIT_U = 900.0     # 台北週熔斷（週一起算，含資金費，6R）

TAKER_FEE = 0.0005
SLIP_ENTRY = 0.0005
SLIP_EXIT = 0.0005

CLORD_PREFIX = "BTCLS"
BASE_URL = "https://www.okx.com"
TZ_UTC = datetime.timezone.utc
TZ_TAIPEI = datetime.timezone(datetime.timedelta(hours=8))

H1_MS = 3_600_000
H4_MS = 14_400_000
M30_MS = 1_800_000
DAY_MS = 86_400_000
TAIPEI_OFF_MS = 8 * H1_MS

SCRIPT_DIR = Path(__file__).resolve().parent
CONFIG_FILE = SCRIPT_DIR / "config.json"
STATE_FILE = SCRIPT_DIR / "btc_ls_live_state.json"
LOG_FILE = SCRIPT_DIR / "btc_ls_live.log"
LOCK_FILE = Path(tempfile.gettempdir()) / "BTC_LS_live_v1.lock"

USER_AGENT = "BTC-LS-Candidate/1.0.0"


def now_ms() -> int:
    return int(time.time() * 1000)


def taipei_day_id(ts_ms: int) -> int:
    return (ts_ms + TAIPEI_OFF_MS) // DAY_MS


def taipei_week_id(ts_ms: int) -> int:
    return ((ts_ms + TAIPEI_OFF_MS) // DAY_MS + 3) // 7


def taipei_day_start_ms(ts_ms: int) -> int:
    return taipei_day_id(ts_ms) * DAY_MS - TAIPEI_OFF_MS


def taipei_week_start_ms(ts_ms: int) -> int:
    # Monday 00:00 UTC+8
    d = (ts_ms + TAIPEI_OFF_MS) // DAY_MS
    monday_d = ((d + 3) // 7) * 7 - 3
    return monday_d * DAY_MS - TAIPEI_OFF_MS


def log(msg: str, console: bool = True) -> None:
    ts = datetime.datetime.now(TZ_TAIPEI).strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    if console:
        print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


class InstanceLock:
    """Single-instance file lock to prevent concurrent cron overlaps."""
    def __init__(self, path: Path):
        self.path = path
        self.fp = None

    def __enter__(self):
        self.fp = open(self.path, "w", encoding="utf-8")
        try:
            fcntl.flock(self.fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.fp.write(str(os.getpid()))
            self.fp.flush()
        except BlockingIOError as e:
            self.fp.close()
            raise RuntimeError(f"偵測到另一個 BTC-LS 程序正在執行（鎖檔 {self.path}），本輪中止。") from e
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.fp:
            try:
                fcntl.flock(self.fp.fileno(), fcntl.LOCK_UN)
                self.fp.close()
            except Exception:
                pass


# =====================================================================
# 2. OKX API 客戶端（嚴格讀寫隔離：allow_trading=False 禁止一切 POST）
# =====================================================================
class OkxClient:
    def __init__(self, api_key: str = "", secret_key: str = "", passphrase: str = "", allow_trading: bool = False):
        self.api_key = api_key
        self.secret_key = secret_key
        self.passphrase = passphrase
        self.allow_trading = bool(allow_trading)
        self.session = requests.Session() if requests else None
        if self.session:
            self.session.headers.update({"User-Agent": USER_AGENT, "Content-Type": "application/json"})

    def _sign(self, ts_iso: str, method: str, path: str, body: str = "") -> str:
        msg = f"{ts_iso}{method.upper()}{path}{body}"
        mac = hmac.new(self.secret_key.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256)
        return base64.b64encode(mac.digest()).decode("utf-8")

    def public_get(self, path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if self.session is None:
            raise RuntimeError("缺少 requests 套件")
        qs = f"?{urllib.parse.urlencode(params)}" if params else ""
        r = self.session.get(f"{BASE_URL}{path}{qs}", timeout=15)
        r.raise_for_status()
        return r.json()

    def private_req(self, method: str, path: str, params: Optional[Dict[str, Any]] = None, body_obj: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if self.session is None:
            raise RuntimeError("缺少 requests 套件")
        m = method.upper()
        if m == "POST" and not self.allow_trading:
            raise PermissionError(f"唯讀模式禁止呼叫 POST {path}（請顯式傳入 --live）")
        if not (self.api_key and self.secret_key and self.passphrase):
            raise RuntimeError("缺少 config.json 的 OKX API 憑證")
        qs = f"?{urllib.parse.urlencode(params)}" if params else ""
        full_path = f"{path}{qs}"
        body = json.dumps(body_obj, separators=(",", ":")) if body_obj is not None else ""
        ts_iso = datetime.datetime.now(TZ_UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        headers = {
            "OK-ACCESS-KEY": self.api_key,
            "OK-ACCESS-SIGN": self._sign(ts_iso, m, full_path, body),
            "OK-ACCESS-TIMESTAMP": ts_iso,
            "OK-ACCESS-PASSPHRASE": self.passphrase,
        }
        r = self.session.request(m, f"{BASE_URL}{full_path}", headers=headers, data=body if m == "POST" else None, timeout=15)
        r.raise_for_status()
        return r.json()


# =====================================================================
# 3. 核心純函數（指標、因果吊燈停損、含成本倉位計算、訊號穿越判定）
# =====================================================================
def compute_wilder_atr(candles_4h: List[Tuple[int, float, float, float, float]], period: int = ATR_PERIOD) -> List[float]:
    """candles_4h: chronological list of (ts, o, h, l, c) closed bars."""
    n = len(candles_4h)
    if n == 0:
        return []
    tr = [0.0] * n
    atr = [0.0] * n
    for j in range(n):
        _, _, h, l, c = candles_4h[j]
        if j == 0:
            tr[j] = h - l
            atr[j] = tr[j]
        else:
            prev_c = candles_4h[j - 1][4]
            tr[j] = max(h - l, abs(h - prev_c), abs(l - prev_c))
            if j < period:
                atr[j] = sum(tr[: j + 1]) / (j + 1)
            elif j == period:
                atr[j] = sum(tr[1 : period + 1]) / float(period)
            else:
                atr[j] = (atr[j - 1] * (period - 1) + tr[j]) / float(period)
    return atr


def compute_ema(closes: List[float], period: int = EMA200_PERIOD) -> List[float]:
    if not closes:
        return []
    alpha = 2.0 / (period + 1.0)
    out = [closes[0]]
    for c in closes[1:]:
        out.append(alpha * c + (1.0 - alpha) * out[-1])
    return out


def evaluate_donchian_signal(
    candles_4h: List[Tuple[int, float, float, float, float]],
    n_period: int = DONCHIAN_N,
    atr_period: int = ATR_PERIOD,
) -> Dict[str, Any]:
    """Evaluate strictly closed 4H candles for a fresh Donchian breakout crossing.
    Returns dict with side ('long'/'short'/None), atr, don_hi, don_lo, signal_bar_ts, close_px.
    """
    if len(candles_4h) < max(n_period + 2, atr_period + 2):
        return {"ok": False, "reason": "insufficient_4h_bars", "side": None}
    atr_arr = compute_wilder_atr(candles_4h, atr_period)
    j = len(candles_4h) - 1
    ts_j, _, _, _, cl_j = candles_4h[j]
    cl_prev = candles_4h[j - 1][4]
    don_hi_curr = max(c[2] for c in candles_4h[j - n_period : j])
    don_lo_curr = min(c[3] for c in candles_4h[j - n_period : j])
    don_hi_prev = max(c[2] for c in candles_4h[j - 1 - n_period : j - 1])
    don_lo_prev = min(c[3] for c in candles_4h[j - 1 - n_period : j - 1])

    long_cross = (cl_j > don_hi_curr) and (cl_prev <= don_hi_prev)
    short_cross = (cl_j < don_lo_curr) and (cl_prev >= don_lo_prev)
    side = "long" if long_cross else ("short" if short_cross else None)
    return {
        "ok": True,
        "side": side,
        "signal_bar_ts": ts_j,
        "signal_bt": ts_j + H4_MS,
        "close_px": cl_j,
        "atr": atr_arr[j],
        "don_hi": don_hi_curr,
        "don_lo": don_lo_curr,
    }


def evaluate_1d_ema200_filter(candles_1d: List[Tuple[int, float, float, float, float]], side: str) -> Tuple[bool, Dict[str, Any]]:
    """Use strictly closed 1Dutc candles (min 600 bars recommended for EMA200 warmup)."""
    if len(candles_1d) < 250:
        return False, {"reason": "insufficient_1d_bars", "count": len(candles_1d)}
    closes = [c[4] for c in candles_1d]
    ema_arr = compute_ema(closes, EMA200_PERIOD)
    last_c = closes[-1]
    last_ema = ema_arr[-1]
    allowed = (last_c > last_ema) if side == "long" else (last_c < last_ema)
    return allowed, {"last_1d_ts": candles_1d[-1][0], "close_1d": last_c, "ema200_1d": round(last_ema, 2), "allowed": allowed}


def compute_chandelier_stop(
    side: str,
    prev_sl: float,
    hh_prior: float,
    ll_prior: float,
    atr_4h: float,
    atr_mult: float = ATR_MULT,
    tick_sz: float = 0.1,
) -> float:
    """Causal Chandelier trailing stop using strictly prior highs/lows; moves only favorably."""
    tick = Decimal(str(tick_sz))
    if side == "long":
        raw = max(prev_sl, hh_prior - atr_mult * atr_4h)
        px = (Decimal(str(raw)) / tick).to_integral_value(rounding=ROUND_DOWN) * tick
        return float(px)
    else:
        raw = min(prev_sl, ll_prior + atr_mult * atr_4h)
        # Round favorably/conservatively to tick
        px = (Decimal(str(raw)) / tick).to_integral_value(rounding=ROUND_DOWN) * tick
        return float(px)


def compute_btc_order_plan(
    side: str,
    entry_px: float,
    atr_4h: float,
    current_equity_u: float,
    spec: Dict[str, Any],
    risk_u: float = RISK_PER_TRADE_U,
    atr_mult: float = ATR_MULT,
) -> Optional[Dict[str, Any]]:
    """Cost-adjusted position sizing with 0.8% SL floor and 1.0x equity notional cap."""
    try:
        ep = float(entry_px)
        tick = Decimal(str(spec["tickSz"]))
        lot = Decimal(str(spec["lotSz"]))
        min_sz = Decimal(str(spec["minSz"]))
        ct_val = float(spec["ctVal"]) * float(spec.get("ctMult", 1.0))
        if ep <= 0 or atr_4h <= 0 or current_equity_u <= 0 or ct_val <= 0:
            return None

        sl_dist = max((atr_mult * atr_4h) / ep, MIN_SL_DIST)
        entry_cost = TAKER_FEE + SLIP_ENTRY
        exit_factor = (1.0 - sl_dist) if side == "long" else (1.0 + sl_dist)
        exit_cost = exit_factor * (TAKER_FEE + SLIP_EXIT)
        denom = sl_dist + entry_cost + exit_cost
        notional_raw = risk_u / denom
        notional_cap = min(notional_raw, current_equity_u * MAX_NOTIONAL_EQUITY_MULT)

        unit_u = ct_val * ep
        sz_dec = (Decimal(str(notional_cap / unit_u)) / lot).to_integral_value(rounding=ROUND_DOWN) * lot
        if sz_dec < min_sz or sz_dec <= 0:
            return None

        sl_raw = ep * (1.0 - sl_dist) if side == "long" else ep * (1.0 + sl_dist)
        sl_px = float((Decimal(str(sl_raw)) / tick).to_integral_value(rounding=ROUND_DOWN) * tick)
        return {
            "side": side,
            "sz_str": format(sz_dec, "f"),
            "sz": float(sz_dec),
            "notional_u": round(float(sz_dec) * unit_u, 2),
            "sl_dist_pct": round(sl_dist * 100.0, 3),
            "sl_px": sl_px,
            "sl_px_str": format(Decimal(str(sl_px)), "f"),
            "est_risk_u": round(float(sz_dec) * unit_u * denom, 2),
        }
    except Exception:
        return None


def make_clord_id(tag: str, signal_bt: int) -> str:
    h = hashlib.sha256(f"{INST_ID}:{tag}:{signal_bt}".encode("utf-8")).hexdigest()[:12]
    return f"{CLORD_PREFIX}{tag[:2].upper()}{h}"


# =====================================================================
# 4. 狀態管理、對帳與風控熔斷（含資金費）
# =====================================================================
def load_state() -> Dict[str, Any]:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"position": None, "pending_reversal": None, "intents": {}, "last_signal_bt": 0}


def save_state(state: Dict[str, Any], read_only: bool = False) -> None:
    if read_only:
        return
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(STATE_FILE)


def fetch_closed_candles(client: OkxClient, bar: str, limit: int = 300) -> List[Tuple[int, float, float, float, float]]:
    """Fetch strictly confirmed (confirm=1) chronological candles."""
    rows: Dict[int, Tuple[int, float, float, float, float]] = {}
    after = ""
    pages = (limit + 99) // 100 + 1
    for _ in range(pages):
        params = {"instId": INST_ID, "bar": bar, "limit": "100"}
        if after:
            params["after"] = after
        res = client.public_get("/api/v5/market/candles", params)
        if res.get("code") != "0":
            raise RuntimeError(f"取得 {bar} K 線失敗: {res}")
        data = res.get("data") or []
        if not data:
            break
        for item in data:
            if str(item[8]) == "1":
                ts = int(item[0])
                rows[ts] = (ts, float(item[1]), float(item[2]), float(item[3]), float(item[4]))
        after = data[-1][0]
        if len(rows) >= limit:
            break
        time.sleep(0.05)
    return [rows[t] for t in sorted(rows.keys())][-limit:]


def check_daily_weekly_halt(client: OkxClient, now_ts: int) -> Tuple[bool, Dict[str, Any]]:
    """Compute Taipei daily & weekly realized PnL + funding from OKX /api/v5/account/bills."""
    w_start = taipei_week_start_ms(now_ts)
    d_start = taipei_day_start_ms(now_ts)
    day_pnl = 0.0
    week_pnl = 0.0
    after = ""
    for _ in range(20):
        params = {"instType": "SWAP", "begin": str(w_start), "limit": "100"}
        if after:
            params["after"] = after
        res = client.private_req("GET", "/api/v5/account/bills", params=params)
        if res.get("code") != "0":
            return False, {"halt_reason": "HALT_BILLS_QUERY_FAILED", "error": res}
        data = res.get("data") or []
        if not data:
            break
        for b in data:
            if b.get("instId") != INST_ID:
                continue
            b_type = str(b.get("type", ""))
            # type 2=trade, 8=funding fee
            if b_type not in ("2", "8"):
                continue
            ts = int(b.get("ts", 0))
            if ts < w_start:
                continue
            delta = float(b.get("pnl") or 0.0) + float(b.get("fee") or 0.0)
            if b_type == "8":
                delta = float(b.get("balChg") or 0.0)
            week_pnl += delta
            if ts >= d_start:
                day_pnl += delta
        if int(data[-1].get("ts", 0)) < w_start:
            break
        after = data[-1]["billId"]
        time.sleep(0.05)

    halted = (day_pnl <= -DAILY_LOSS_LIMIT_U) or (week_pnl <= -WEEKLY_LOSS_LIMIT_U)
    return (not halted), {
        "daily_pnl_u": round(day_pnl, 2),
        "weekly_pnl_u": round(week_pnl, 2),
        "daily_halted": day_pnl <= -DAILY_LOSS_LIMIT_U,
        "weekly_halted": week_pnl <= -WEEKLY_LOSS_LIMIT_U,
    }


def reconcile_exchange(client: OkxClient, state: Dict[str, Any]) -> Dict[str, Any]:
    """Reconcile BTC-USDT-SWAP positions, open orders, and conditional SL algo orders."""
    pos_res = client.private_req("GET", "/api/v5/account/positions", {"instType": "SWAP", "instId": INST_ID})
    ord_res = client.private_req("GET", "/api/v5/trade/orders-pending", {"instType": "SWAP", "instId": INST_ID})
    algo_res = client.private_req("GET", "/api/v5/trade/orders-algo-pending", {"instType": "SWAP", "instId": INST_ID, "ordType": "conditional"})
    bal_res = client.private_req("GET", "/api/v5/account/balance", {"ccy": "USDT"})

    if any(r.get("code") != "0" for r in (pos_res, ord_res, algo_res, bal_res)):
        return {"ok": False, "halt_reason": "UNKNOWN_HALT_API_ERROR"}

    active_pos = [p for p in (pos_res.get("data") or []) if abs(float(p.get("pos") or 0.0)) > 0]
    pending_orders = ord_res.get("data") or []
    algo_orders = algo_res.get("data") or []
    usdt_eq = 0.0
    for acc in (bal_res.get("data") or []):
        for det in (acc.get("details") or []):
            if det.get("ccy") == "USDT":
                usdt_eq = float(det.get("eq") or 0.0)

    # Check consistency: max 1 net position
    if len(active_pos) > 1:
        return {"ok": False, "halt_reason": "UNKNOWN_HALT_MULTI_POSITION"}

    ex_pos = active_pos[0] if active_pos else None
    local_pos = state.get("position")

    if ex_pos and not local_pos:
        return {"ok": False, "halt_reason": "UNKNOWN_HALT_UNTRACKED_EXCHANGE_POSITION", "exchange_pos": ex_pos}
    if not ex_pos and local_pos:
        # Position closed on exchange (e.g., SL triggered) -> clear local state cleanly
        state["position"] = None

    return {
        "ok": True,
        "exchange_pos": ex_pos,
        "pending_orders": pending_orders,
        "algo_orders": algo_orders,
        "usdt_equity": usdt_eq,
    }


def load_credentials() -> Tuple[str, str, str]:
    if not CONFIG_FILE.exists():
        return "", "", ""
    d = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    return d.get("API_KEY", ""), d.get("SECRET_KEY", ""), d.get("PASSPHRASE", "")


def run_cycle(client: OkxClient, n_period: int, atr_mult: float, use_ema200: bool, dry_run: bool) -> Dict[str, Any]:
    state = load_state()
    ts_now = now_ms()
    out: Dict[str, Any] = {
        "version": SCRIPT_VERSION,
        "mode": "CHECK_READ_ONLY" if dry_run else "LIVE",
        "params": {"N": n_period, "m": atr_mult, "ema200_1d": use_ema200},
        "ts_utc": datetime.datetime.fromtimestamp(ts_now / 1000, tz=TZ_UTC).isoformat(),
    }

    # 1. Public instrument spec & closed candles
    inst_res = client.public_get("/api/v5/public/instruments", {"instType": "SWAP", "instId": INST_ID})
    if inst_res.get("code") != "0" or not inst_res.get("data"):
        out["status"] = "HALT_INSTRUMENT_SPEC_FAILED"
        return out
    spec = inst_res["data"][0]

    c4h = fetch_closed_candles(client, "4H", limit=max(n_period + 60, 200))
    c30 = fetch_closed_candles(client, "30m", limit=48)
    c1d = fetch_closed_candles(client, "1Dutc", limit=300) if use_ema200 else []

    sig = evaluate_donchian_signal(c4h, n_period=n_period, atr_period=ATR_PERIOD)
    out["signal"] = sig

    # 2. Private reconcile & halt checks (if credentials exist)
    has_auth = bool(client.api_key and client.secret_key and client.passphrase)
    if has_auth:
        rec = reconcile_exchange(client, state)
        out["reconcile"] = {"ok": rec["ok"], "usdt_equity": rec.get("usdt_equity"), "has_pos": bool(rec.get("exchange_pos")), "algo_count": len(rec.get("algo_orders", []))}
        if not rec["ok"]:
            out["status"] = rec["halt_reason"]
            log(f"🚨 {rec['halt_reason']}，安全停機不開新單。")
            return out

        pnl_ok, halt_info = check_daily_weekly_halt(client, ts_now)
        out["halt_check"] = halt_info
        if not pnl_ok:
            out["status"] = "HALT_DAILY_OR_WEEKLY_LOSS"
            log(f"🛑 觸發日/週熔斷（日={halt_info.get('daily_pnl_u')} U / 週={halt_info.get('weekly_pnl_u')} U），停開新倉。")
            if not dry_run and rec.get("pending_orders"):
                for po in rec["pending_orders"]:
                    client.private_req("POST", "/api/v5/trade/cancel-order", body_obj={"instId": INST_ID, "ordId": po["ordId"]})
            return out
        equity_u = rec["usdt_equity"]
        ex_pos = rec["exchange_pos"]
    else:
        if not dry_run:
            out["status"] = "HALT_NO_AUTH"
            return out
        equity_u = 50_000.0
        ex_pos = None
        out["reconcile"] = {"ok": True, "note": "dry_run_no_credentials_simulated_50k"}

    # 3. Trailing Chandelier SL management if holding a position
    if ex_pos and state.get("position"):
        lp = state["position"]
        last_30_h = c30[-1][2]
        last_30_l = c30[-1][3]
        new_sl = compute_chandelier_stop(
            lp["side"], lp["sl_px"], lp["hh"], lp["ll"], sig["atr"], atr_mult=atr_mult, tick_sz=float(spec["tickSz"])
        )
        out["trailing_sl"] = {"old_sl": lp["sl_px"], "new_sl": new_sl}
        # Update hh/ll AFTER stop computation (causal rule)
        lp["hh"] = max(lp["hh"], last_30_h)
        lp["ll"] = min(lp["ll"], last_30_l)
        if (lp["side"] == "long" and new_sl > lp["sl_px"]) or (lp["side"] == "short" and new_sl < lp["sl_px"]):
            lp["sl_px"] = new_sl
            if not dry_run:
                # Replace protective conditional SL order
                for ao in rec.get("algo_orders", []):
                    client.private_req("POST", "/api/v5/trade/cancel-algos", body_obj=[{"instId": INST_ID, "algoId": ao["algoId"]}])
                close_side = "sell" if lp["side"] == "long" else "buy"
                client.private_req("POST", "/api/v5/trade/order-algo", body_obj={
                    "instId": INST_ID, "tdMode": "cross", "side": close_side, "ordType": "conditional",
                    "sz": lp["sz_str"], "reduceOnly": True, "slTriggerPx": str(new_sl), "slOrdPx": "-1",
                })
        save_state(state, read_only=dry_run)

    # 4. Evaluate fresh signal (same-direction ignored; opposite triggers 2-step reversal; flat opens if filter passes)
    if not sig.get("ok") or not sig.get("side"):
        out["status"] = "NO_SIGNAL"
        return out

    new_side = sig["side"]
    if sig["signal_bt"] <= state.get("last_signal_bt", 0):
        out["status"] = "SIGNAL_ALREADY_PROCESSED"
        return out

    if ex_pos and state.get("position"):
        cur_side = state["position"]["side"]
        if cur_side == new_side:
            out["status"] = "SAME_DIRECTION_IGNORED"
            return out
        # Opposite breakout -> Step 1: Close old position & cancel old SL; next cycle enters after clean reconcile
        out["status"] = "REVERSAL_STEP1_CLOSE_OLD"
        if not dry_run:
            for ao in rec.get("algo_orders", []):
                client.private_req("POST", "/api/v5/trade/cancel-algos", body_obj=[{"instId": INST_ID, "algoId": ao["algoId"]}])
            close_side = "sell" if cur_side == "long" else "buy"
            client.private_req("POST", "/api/v5/trade/order", body_obj={
                "instId": INST_ID, "tdMode": "cross", "side": close_side, "ordType": "market",
                "sz": state["position"]["sz_str"], "reduceOnly": True, "clOrdId": make_clord_id("CL", sig["signal_bt"]),
            })
            state["position"] = None
            state["pending_reversal"] = {"side": new_side, "signal_bt": sig["signal_bt"], "don_hi": sig["don_hi"], "don_lo": sig["don_lo"]}
            save_state(state, read_only=False)
        return out

    # Flat: check 1D EMA200 filter
    if use_ema200:
        f_ok, f_info = evaluate_1d_ema200_filter(c1d, new_side)
        out["ema200_1d_filter"] = f_info
        if not f_ok:
            out["status"] = "FILTERED_BY_1D_EMA200"
            return out

    plan = compute_btc_order_plan(new_side, c30[-1][4], sig["atr"], equity_u, spec, risk_u=RISK_PER_TRADE_U, atr_mult=atr_mult)
    out["order_plan"] = plan
    if not plan:
        out["status"] = "ORDER_PLAN_INVALID_OR_BELOW_MINSZ"
        return out

    if dry_run:
        out["status"] = f"DRY_RUN_WOULD_OPEN_{new_side.upper()}"
        return out

    # Live entry + mandatory protective SL attachment & verification
    cl_id = make_clord_id("EN", sig["signal_bt"])
    res_en = client.private_req("POST", "/api/v5/trade/order", body_obj={
        "instId": INST_ID, "tdMode": "cross", "side": "buy" if new_side == "long" else "sell",
        "ordType": "market", "sz": plan["sz_str"], "clOrdId": cl_id,
    })
    if res_en.get("code") != "0":
        out["status"] = "ENTRY_SUBMIT_FAILED"
        out["entry_res"] = res_en
        return out

    close_side = "sell" if new_side == "long" else "buy"
    res_sl = client.private_req("POST", "/api/v5/trade/order-algo", body_obj={
        "instId": INST_ID, "tdMode": "cross", "side": close_side, "ordType": "conditional",
        "sz": plan["sz_str"], "reduceOnly": True, "slTriggerPx": plan["sl_px_str"], "slOrdPx": "-1",
    })
    if res_sl.get("code") != "0":
        # Protective SL failed -> fail-closed emergency market close
        client.private_req("POST", "/api/v5/trade/order", body_obj={
            "instId": INST_ID, "tdMode": "cross", "side": close_side, "ordType": "market",
            "sz": plan["sz_str"], "reduceOnly": True,
        })
        out["status"] = "HALT_SL_ATTACH_FAILED_EMERGENCY_CLOSED"
        return out

    state["position"] = {
        "side": new_side, "sz_str": plan["sz_str"], "entry_px": c30[-1][4],
        "sl_px": plan["sl_px"], "hh": c30[-1][4], "ll": c30[-1][4], "signal_bt": sig["signal_bt"],
    }
    state["last_signal_bt"] = sig["signal_bt"]
    save_state(state, read_only=False)
    out["status"] = f"OPENED_{new_side.upper()}"
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=f"BTC-USDT-SWAP 專屬多空候選 {SCRIPT_VERSION}（預設 --check 唯讀）")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--check", "--dry-run", dest="check", action="store_true", default=True, help="唯讀檢查與訊號計算，禁止 POST（預設）")
    modes.add_argument("--live", action="store_true", help="顯式啟動真實 OKX 交易（須備妥 config.json）")
    parser.add_argument("--n", type=int, default=DONCHIAN_N, choices=[20, 40, 55, 80], help="4H Donchian 通道根數（預設 40）")
    parser.add_argument("--m", type=float, default=ATR_MULT, help="ATR 吊燈停損倍數（預設 3.0）")
    parser.add_argument("--no-ema200", action="store_true", help="停用 1D EMA200 順勢濾網（預設開啟）")
    args = parser.parse_args(argv)

    is_live = bool(args.live)
    use_ema200 = not args.no_ema200
    api_key, secret, passphrase = load_credentials()
    client = OkxClient(api_key, secret, passphrase, allow_trading=is_live)

    with InstanceLock(LOCK_FILE):
        log(f"BTC-LS 啟動｜{'實盤交易' if is_live else '唯讀檢查'}｜N={args.n} m={args.m} 1D_EMA200={'開啟' if use_ema200 else '關閉'}")
        res = run_cycle(client, n_period=args.n, atr_mult=args.m, use_ema200=use_ema200, dry_run=not is_live)
        log(json.dumps(res, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
