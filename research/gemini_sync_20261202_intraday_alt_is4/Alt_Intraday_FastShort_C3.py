#!/usr/bin/env python3
"""
L-B1 + H-LC1 共用風控合併帳本實盤候選腳本（Combo_LB1_HLC1_Shared.py）
========================================================================
重要風險揭露（請務必於任何實盤操作前詳閱）：
  - 本腳本對應回測表之「L-B1 + H-LC1 共用風控合併帳本」（hlc1_eval_results.json，miss_8h=0）。
  - 雖於 2026 MTM 表現突出（bar_open +20,085.73 U / delay1bar +16,680.15 U），但全期保守撮合
    delay1bar 之 MTM MDD 高達 47.86%（遠超 30% 上限），全期淨利僅 +4,681.10 U（PF 1.009，
    低於單跑 L-B1 之 +7,846.38 U / MDD 20.22%），H-LC1 腿已於研究階段依約淘汰（#7303964684）。
  - 目前狀態：live_approved: false。預設為 --check 唯讀檢查（禁止一切 POST）；欲啟動真實下單，
    必須同時傳入 --live 且設定環境變數 ALT_INTRADAY_LIVE_APPROVED=1。

雙腿共用風控規格（100% 對齊回測口徑）：
  1. C3 BTC 4H EMA200 閘門（1,600 根已收盤 4H 暖機，只管新開倉，不干涉既有持倉與掛單）：
     - BTC 4H 前一根收盤 <= EMA200 → 僅允許 L-B1 空單腿開新單。
     - BTC 4H 前一根收盤 >  EMA200 → 僅允許 H-LC1 多單腿開新單。
  2. 空單腿 L-B1（OPT01 sim_50k_v3）：
     - 4H EMA55、entry_mult=0.9995、dist ∈ [0%, 15%]、open < EMA55、RSI14 ∈ [20, 40]、close_pos <= 0.35。
     - 限價空單（TTL 24H），SL=5%、TP=5%，含成本名目倉位約 2,926.83 U（risk=150 U）。
  3. 多單腿 H-LC1（4H N=42 新鮮突破市價多單）：
     - 先排除穩定幣與 BTC/ETH/貴金屬，取 6 根已收盤 4H volCcyQuote（24H 成交額）排名前 30 檔（Top 30）。
     - 嚴格新鮮突破（2a）：prev_close > max(前 42 根 4H 最高價) 且更前一根尚未突破。
     - 市價進場（taker），SL=5%（以實際成交均價 avgPx 附掛並驗證保護單，失敗即市價緊急平倉），
       無固定止盈，持倉滿 72 小時強制市價平倉。
  4. 共用帳本風控：
     - 共用最大槽位 GLOBAL_MAX_SLOTS = 12（雙腿持倉 + 未成交進場掛單合計）。
     - 同幣跨腿互斥 same_inst_policy = "block_any"（任一腿已占用標的，另一腿不得再開單）。
     - 台北日（UTC+8）共用已實現損益（含資金費）<= -600 U 時立即停開新倉並撤銷所有未成交進場掛單。
"""
import argparse
import base64
import datetime
try:
    import fcntl
except ImportError:
    fcntl = None
try:
    import msvcrt
except ImportError:
    msvcrt = None
import hashlib
import hmac
import json
import math
import os
import re
import sys
import tempfile
import time
import urllib.parse
from decimal import Decimal, ROUND_DOWN
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

try:
    import requests
except ImportError:
    requests = None

SCRIPT_VERSION = "ALT-INTRADAY-IS4-1.0.0"
RELEASE_STATUS = "高回撤研究實驗腳本（delay1bar MDD 47.86%；live_approved: false；須 --live 且 ALT_INTRADAY_LIVE_APPROVED=1）"

# =====================================================================
# 1. 共用風控與雙腿策略參數區
# =====================================================================
GLOBAL_MAX_SLOTS = 12
RISK_PER_TRADE_U = 150.0
DAILY_LOSS_LIMIT_U = 600.0
LEVERAGE = 10

# C3 BTC 4H EMA200 閘門
C3_BTC_INST = "BTC-USDT-SWAP"
C3_EMA_PERIOD = 200
C3_HISTORY_BARS = 1600

# 腿 1：L-B1 空單（OPT01 sim_50k_v3）
LB1_EMA_PERIOD = 55
LB1_LOOKBACK = 12
LB1_RSI_PERIOD = 14
LB1_RSI_LO = 20.0
LB1_RSI_HI = 40.0
LB1_MAX_CLOSE_POS = 0.35
LB1_ENTRY_MULT = 0.9995
LB1_DIST_MIN = 0.0
LB1_DIST_MAX = 0.15
LB1_SL_PCT = 0.05
LB1_TP_PCT = 0.055  # I-S4 日內非對稱止盈 5.5%（可由 --tp-pct 切換 0.05 / 0.055 / 0.06）
LB1_TTL_HOURS = 8.0   # I-S4 日內快速掛單時效 8H（兩根 4H 未成交即撤單，可由 --ttl-hours 切換 8 / 12 / 24）
LB1_MIN_LISTING_DAYS = 60
LB1_CLORD_PREFIX = "IS4S"

# 腿 2：H-LC1 多單（C3 多頭 4H N=42 新鮮突破市價多單）
HLC1_BREAKOUT_N = 42
HLC1_TOP_K = 30
HLC1_TURNOVER_BARS = 6
HLC1_SL_PCT = 0.05
HLC1_MAX_HOLD_HOURS = 72.0
HLC1_CLORD_PREFIX = "CBLG"

MANAGED_PREFIXES = (LB1_CLORD_PREFIX, HLC1_CLORD_PREFIX)

# 成本假設（實盤保守口徑）
MAKER_FEE = 0.0002
TAKER_FEE = 0.0005
SLIP_MKT = 0.0005

DEFAULT_EXCLUDED_BASES: Set[str] = {
    "BTC", "ETH", "USDC", "USDT", "DAI", "TUSD", "FDUSD", "USDG", "PYUSD", "USDE", "USD1", "RLUSD",
    "XAU", "XAG", "XAUT", "PAXG",
    "USDP", "EURC", "USTC", "BUSD",
}

BASE_URL = "https://www.okx.com"
TZ_UTC = datetime.timezone.utc
TZ_TAIPEI = datetime.timezone(datetime.timedelta(hours=8))

H1_MS = 3_600_000
H4_MS = 14_400_000
DAY_MS = 86_400_000
TAIPEI_OFF_MS = 8 * H1_MS
ENTRY_WINDOW_MS = 15 * 60 * 1000

SCRIPT_DIR = Path(__file__).resolve().parent
CONFIG_FILE = SCRIPT_DIR / "config.json"
STATE_FILE = SCRIPT_DIR / "alt_intraday_is4_state.json"
LOG_FILE = SCRIPT_DIR / "alt_intraday_is4.log"
LOCK_FILE = Path(tempfile.gettempdir()) / "OKX_Account_Shared_Trading.lock"
USER_AGENT = "Combo-LB1-HLC1/1.0.0"


def now_ms() -> int:
    return int(time.time() * 1000)


def is_live_env_approved() -> bool:
    return os.getenv("ALT_INTRADAY_LIVE_APPROVED", "0").strip().lower() in ("1", "true", "yes", "on")


def taipei_day_start_ms(ts_ms: int) -> int:
    d = (ts_ms + TAIPEI_OFF_MS) // DAY_MS
    return d * DAY_MS - TAIPEI_OFF_MS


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
    """Cross-platform single-instance file lock (Windows msvcrt + POSIX fcntl)."""
    def __init__(self, path: Path):
        self.path = path
        self.fp = None

    def __enter__(self):
        self.fp = open(self.path, "a+", encoding="utf-8")
        try:
            if fcntl is not None:
                fcntl.flock(self.fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            elif msvcrt is not None:
                self.fp.seek(0)
                msvcrt.locking(self.fp.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                raise RuntimeError("無法載入 fcntl 或 msvcrt 檔案鎖模組，拒絕啟動")
            self.fp.seek(0)
            self.fp.truncate()
            self.fp.write(str(os.getpid()))
            self.fp.flush()
        except (BlockingIOError, OSError) as e:
            self.fp.close()
            self.fp = None
            raise RuntimeError(f"偵測到另一個 Combo_LB1_HLC1 程序正在執行（{self.path}），本輪中止。") from e
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.fp:
            try:
                if fcntl is not None:
                    fcntl.flock(self.fp.fileno(), fcntl.LOCK_UN)
                elif msvcrt is not None:
                    self.fp.seek(0)
                    msvcrt.locking(self.fp.fileno(), msvcrt.LK_UNLCK, 1)
            except Exception:
                pass
            try:
                self.fp.close()
            except Exception:
                pass
            self.fp = None


# =====================================================================
# 2. OKX API 客戶端（唯讀與實盤嚴格隔離）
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
        url = f"{BASE_URL}{path}{qs}"
        last_err: Optional[Exception] = None
        for attempt in range(4):
            try:
                r = self.session.get(url, timeout=15)
                if r.status_code == 429 or r.status_code >= 500:
                    time.sleep(0.5 * (2 ** attempt))
                    continue
                r.raise_for_status()
                data = r.json()
                if str(data.get("code", "0")) == "50011":  # OKX Rate limit exceeded
                    time.sleep(0.5 * (2 ** attempt))
                    continue
                return data
            except Exception as e:
                last_err = e
                time.sleep(0.4 * (attempt + 1))
        raise RuntimeError(f"public_get 失敗 {path}: {last_err}")

    def private_req(self, method: str, path: str, params: Optional[Dict[str, Any]] = None, body_obj: Any = None) -> Dict[str, Any]:
        if self.session is None:
            raise RuntimeError("缺少 requests 套件")
        m = method.upper()
        if m == "POST" and not self.allow_trading:
            raise PermissionError(f"唯讀模式禁止呼叫 POST {path}（請傳入 --live 且設定 ALT_INTRADAY_LIVE_APPROVED=1）")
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
        max_tries = 3 if m == "GET" else 1
        last_err: Optional[Exception] = None
        for attempt in range(max_tries):
            try:
                ts_iso = datetime.datetime.now(TZ_UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
                headers["OK-ACCESS-TIMESTAMP"] = ts_iso
                headers["OK-ACCESS-SIGN"] = self._sign(ts_iso, m, full_path, body)
                r = self.session.request(m, f"{BASE_URL}{full_path}", headers=headers, data=body if m == "POST" else None, timeout=15)
                if m == "GET" and (r.status_code == 429 or r.status_code >= 500):
                    time.sleep(0.5 * (2 ** attempt))
                    continue
                r.raise_for_status()
                data = r.json()
                if m == "GET" and str(data.get("code", "0")) == "50011":
                    time.sleep(0.5 * (2 ** attempt))
                    continue
                return data
            except Exception as e:
                last_err = e
                if m == "GET" and attempt + 1 < max_tries:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                raise


# =====================================================================
# 3. 指標、C3 閘門、雙腿訊號與含成本倉位計算純函式
# =====================================================================
def compute_ema(values: List[float], period: int) -> List[float]:
    if not values:
        return []
    alpha = 2.0 / (period + 1.0)
    out = [values[0]]
    for v in values[1:]:
        out.append(alpha * v + (1.0 - alpha) * out[-1])
    return out


def compute_wilder_rsi(closes: List[float], period: int = 14) -> Optional[float]:
    if len(closes) < period + 1:
        return None
    gains, losses = [], []
    for i in range(1, period + 1):
        d = closes[i] - closes[i - 1]
        gains.append(max(d, 0.0))
        losses.append(max(-d, 0.0))
    avg_g = sum(gains) / period
    avg_l = sum(losses) / period
    for i in range(period + 1, len(closes)):
        d = closes[i] - closes[i - 1]
        avg_g = (avg_g * (period - 1) + max(d, 0.0)) / period
        avg_l = (avg_l * (period - 1) + max(-d, 0.0)) / period
    if avg_l == 0.0:
        return 100.0 if avg_g > 0 else 50.0
    rs = avg_g / avg_l
    return 100.0 - (100.0 / (1.0 + rs))


def evaluate_c3_btc_regime(btc_4h_closed: List[Tuple[int, float, float, float, float, float]]) -> Tuple[Optional[str], Dict[str, Any]]:
    """Evaluate C3 BTC 4H EMA200 regime from >= 1,600 closed 4H candles.
    Returns ('short' if close <= ema200 else 'long', info_dict), or (None, info) on warmup failure.
    """
    if len(btc_4h_closed) < C3_HISTORY_BARS:
        return None, {"reason": "c3_history_short", "bars": len(btc_4h_closed)}
    closes = [b[4] for b in btc_4h_closed[-C3_HISTORY_BARS:]]
    ema200 = compute_ema(closes, C3_EMA_PERIOD)[-1]
    prev_close = closes[-1]
    active_leg = "short" if prev_close <= ema200 else "long"
    return active_leg, {
        "prev_bar_ts": btc_4h_closed[-1][0],
        "btc_close": prev_close,
        "btc_ema200": round(ema200, 2),
        "active_leg": active_leg,
        "reason": "c3_allow_short_LB1" if active_leg == "short" else "c3_allow_long_HLC1",
    }


def evaluate_lb1_short_signal(candles_4h: List[Tuple[int, float, float, float, float, float]]) -> Optional[Dict[str, Any]]:
    """OPT01 sim_50k_v3 short signal on strictly closed 4H bars (min 150 bars; 600 recommended)."""
    if len(candles_4h) < 120:
        return None
    closes = [b[4] for b in candles_4h]
    ema55 = compute_ema(closes, LB1_EMA_PERIOD)[-1]
    rsi14 = compute_wilder_rsi(closes, LB1_RSI_PERIOD)
    if rsi14 is None or not (LB1_RSI_LO <= rsi14 <= LB1_RSI_HI):
        return None
    ts, op, hi, lo, cl, _ = candles_4h[-1]
    if op >= ema55 or cl >= ema55:
        return None
    if hi <= lo:
        return None
    close_pos = (cl - lo) / (hi - lo)
    if close_pos > LB1_MAX_CLOSE_POS:
        return None
    # Prior 12 bars low (excluding current closed bar)
    pl = min(b[3] for b in candles_4h[-1 - LB1_LOOKBACK : -1])
    if cl > pl:
        return None
    raw_px = pl * LB1_ENTRY_MULT
    dist = (raw_px - cl) / cl if cl > 0 else -1.0
    if not (LB1_DIST_MIN <= dist <= LB1_DIST_MAX):
        return None
    return {
        "leg": "L-B1",
        "side": "short",
        "signal_bt": ts + H4_MS,
        "raw_entry_px": raw_px,
        "close_prev": cl,
        "ema55": ema55,
        "rsi14": rsi14,
        "close_pos": close_pos,
        "sort_key": -rsi14,
    }


def evaluate_hlc1_long_signal(candles_4h: List[Tuple[int, float, float, float, float, float]]) -> Optional[Dict[str, Any]]:
    """H-LC1 fresh N=42 4H close breakout long signal + 6-bar 24H turnover (volCcyQuote)."""
    if len(candles_4h) < HLC1_BREAKOUT_N + 2:
        return None
    # Require all 6 closed 4H bars volCcyQuote > 0
    last6_vols = [b[5] for b in candles_4h[-HLC1_TURNOVER_BARS:]]
    if len(last6_vols) < HLC1_TURNOVER_BARS or any(v <= 0 for v in last6_vols):
        return None
    turnover_24h = sum(last6_vols)

    j = len(candles_4h) - 1
    ts_j, _, _, _, cl_j, _ = candles_4h[j]
    cl_prev = candles_4h[j - 1][4]
    hi_curr = max(b[2] for b in candles_4h[j - HLC1_BREAKOUT_N : j])
    hi_prev = max(b[2] for b in candles_4h[j - 1 - HLC1_BREAKOUT_N : j - 1])

    # Fresh breakout (2a): current close breaks above N=42 high, prior close did not
    if not (cl_j > hi_curr and cl_prev <= hi_prev):
        return None
    return {
        "leg": "H-LC1",
        "side": "long",
        "signal_bt": ts_j + H4_MS,
        "ref_entry_px": cl_j,
        "turnover_24h": turnover_24h,
        "don_hi_42": hi_curr,
    }


def compute_lb1_short_plan(raw_entry_px: float, spec: Dict[str, Any], risk_u: float = RISK_PER_TRADE_U) -> Optional[Dict[str, Any]]:
    """Cost-adjusted maker short limit order plan (notional ~2,926.83 U for 150 U risk)."""
    try:
        tick = Decimal(str(spec["tickSz"]))
        lot = Decimal(str(spec["lotSz"]))
        min_sz = Decimal(str(spec["minSz"]))
        unit = Decimal(str(spec["ctVal"])) * Decimal(str(spec.get("ctMult", 1)))
        entry = (Decimal(str(raw_entry_px)) / tick).to_integral_value(rounding=ROUND_DOWN) * tick
        sl = (entry * (Decimal("1") + Decimal(str(LB1_SL_PCT))) / tick).to_integral_value(rounding=ROUND_DOWN) * tick
        tp = (entry * (Decimal("1") - Decimal(str(LB1_TP_PCT))) / tick).to_integral_value(rounding=ROUND_DOWN) * tick
        if not (0 < tp < entry < sl):
            return None
        per_c = unit * ((sl - entry) + entry * Decimal(str(MAKER_FEE)) + sl * (Decimal(str(TAKER_FEE)) + Decimal(str(SLIP_MKT))))
        sz = (Decimal(str(risk_u)) / per_c / lot).to_integral_value(rounding=ROUND_DOWN) * lot
        if sz < min_sz or sz <= 0:
            return None
        return {
            "entry_px_str": format(entry, "f"),
            "sl_px_str": format(sl, "f"),
            "tp_px_str": format(tp, "f"),
            "sz_str": format(sz, "f"),
            "notional_u": round(float(sz * unit * entry), 2),
        }
    except Exception:
        return None


def compute_hlc1_long_plan(ref_entry_px: float, spec: Dict[str, Any], risk_u: float = RISK_PER_TRADE_U) -> Optional[Dict[str, Any]]:
    """Cost-adjusted taker long market order plan (SL=5%, no fixed TP, 72H max hold)."""
    try:
        tick = Decimal(str(spec["tickSz"]))
        lot = Decimal(str(spec["lotSz"]))
        min_sz = Decimal(str(spec["minSz"]))
        unit = Decimal(str(spec["ctVal"])) * Decimal(str(spec.get("ctMult", 1)))
        entry = Decimal(str(ref_entry_px))
        sl = (entry * (Decimal("1") - Decimal(str(HLC1_SL_PCT))) / tick).to_integral_value(rounding=ROUND_DOWN) * tick
        if not (0 < sl < entry):
            return None
        per_c = unit * ((entry - sl) + entry * (Decimal(str(TAKER_FEE)) + Decimal(str(SLIP_MKT))) + sl * (Decimal(str(TAKER_FEE)) + Decimal(str(SLIP_MKT))))
        sz = (Decimal(str(risk_u)) / per_c / lot).to_integral_value(rounding=ROUND_DOWN) * lot
        if sz < min_sz or sz <= 0:
            return None
        return {
            "sl_px_str": format(sl, "f"),
            "sz_str": format(sz, "f"),
            "notional_u": round(float(sz * unit * entry), 2),
        }
    except Exception:
        return None


def make_clord_id(prefix: str, inst_id: str, signal_bt: int) -> str:
    h = hashlib.sha256(f"{prefix}:{inst_id}:{signal_bt}".encode("utf-8")).hexdigest()[:12]
    return f"{prefix}{h}"


# =====================================================================
# 4. 狀態、共用對帳、日停撤單與 72H/24H 逾時管理
# =====================================================================
def load_state() -> Dict[str, Any]:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"hlc1_open": {}, "lb1_pending": {}, "intents": {}, "last_bar_ms": 0}


def save_state(state: Dict[str, Any], read_only: bool = False) -> None:
    if read_only:
        return
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(STATE_FILE)


def load_credentials() -> Tuple[str, str, str]:
    if not CONFIG_FILE.exists():
        return "", "", ""
    raw = CONFIG_FILE.read_text(encoding="utf-8-sig")
    # 容錯移除 JSON 物件或陣列結尾多餘的逗號（trailing comma）
    cleaned = re.sub(r",\s*([}\]])", r"\1", raw)
    d = json.loads(cleaned)
    api_key = str(d.get("API_KEY") or d.get("api_key") or "").strip()
    secret = str(d.get("SECRET_KEY") or d.get("secret_key") or "").strip()
    passphrase = str(d.get("PASSPHRASE") or d.get("passphrase") or "").strip()
    return api_key, secret, passphrase


def detect_pos_mode(client: OkxClient) -> Optional[str]:
    """Detect OKX account position mode: 'long_short_mode' (雙向) or 'net_mode' (單向). Fail-closed if missing."""
    res = client.private_req("GET", "/api/v5/account/config")
    if res.get("code") == "0" and (res.get("data") or []):
        pm = res["data"][0].get("posMode")
        if pm in ("long_short_mode", "net_mode"):
            return pm
    return None


def fetch_closed_4h(client: OkxClient, inst_id: str, limit: int = 200) -> List[Tuple[int, float, float, float, float, float]]:
    """Return chronological confirmed 4H tuples: (ts, o, h, l, c, volCcyQuote).
    Uses /api/v5/market/candles first, then automatically falls back to /api/v5/market/history-candles
    so >1,440 bars (e.g., 1,600-bar C3 BTC EMA200 warmup) always complete cleanly.
    """
    rows: Dict[int, Tuple[int, float, float, float, float, float]] = {}
    after = ""
    endpoint = "/api/v5/market/candles"
    max_pages = (limit + 99) // 100 + 6
    for _ in range(max_pages):
        params = {"instId": inst_id, "bar": "4H", "limit": "100"}
        if after:
            params["after"] = after
        res = client.public_get(endpoint, params)
        if res.get("code") != "0":
            raise RuntimeError(f"取得 {inst_id} 4H 失敗 ({endpoint}): {res}")
        data = res.get("data") or []
        if not data:
            if endpoint == "/api/v5/market/candles" and len(rows) < limit:
                endpoint = "/api/v5/market/history-candles"
                continue
            break
        for it in data:
            if str(it[8]) == "1":
                ts = int(it[0])
                rows[ts] = (ts, float(it[1]), float(it[2]), float(it[3]), float(it[4]), float(it[7]))
        next_after = data[-1][0]
        if next_after == after:
            if endpoint == "/api/v5/market/candles" and len(rows) < limit:
                endpoint = "/api/v5/market/history-candles"
                continue
            break
        after = next_after
        if len(rows) >= limit:
            break
        time.sleep(0.11)
    return [rows[t] for t in sorted(rows.keys())][-limit:]


def check_shared_daily_pnl(client: OkxClient, ts_now: int) -> Tuple[bool, float, Dict[str, Any]]:
    """Compute Taipei daily realized PnL + funding across all SWAP instruments."""
    d_start = taipei_day_start_ms(ts_now)
    day_pnl = 0.0
    after = ""
    for _ in range(25):
        params = {"instType": "SWAP", "begin": str(d_start), "limit": "100"}
        if after:
            params["after"] = after
        res = client.private_req("GET", "/api/v5/account/bills", params=params)
        if res.get("code") != "0":
            return False, 0.0, {"halt_reason": "HALT_DAILY_PNL_API_ERROR"}
        data = res.get("data") or []
        if not data:
            break
        for b in data:
            b_type = str(b.get("type", ""))
            if b_type not in ("2", "8"):
                continue
            ts = int(b.get("ts", 0))
            if ts < d_start:
                continue
            if b_type == "8":
                day_pnl += float(b.get("balChg") or 0.0)
            else:
                day_pnl += float(b.get("pnl") or 0.0) + float(b.get("fee") or 0.0)
        if int(data[-1].get("ts", 0)) < d_start:
            break
        after = data[-1]["billId"]
        time.sleep(0.04)
    return (day_pnl > -DAILY_LOSS_LIMIT_U), round(day_pnl, 2), {"daily_pnl_u": round(day_pnl, 2), "limit_u": -DAILY_LOSS_LIMIT_U}


def reconcile_shared_account(client: OkxClient, state: Dict[str, Any]) -> Dict[str, Any]:
    """Reconcile all active SWAP positions, pending entry orders, and conditional SL algos."""
    pos_res = client.private_req("GET", "/api/v5/account/positions", {"instType": "SWAP"})
    ord_res = client.private_req("GET", "/api/v5/trade/orders-pending", {"instType": "SWAP"})
    algo_orders: List[Dict[str, Any]] = []
    for a_type in ("conditional", "oco", "trigger", "move_order_stop"):
        a_res = client.private_req("GET", "/api/v5/trade/orders-algo-pending", {"instType": "SWAP", "ordType": a_type})
        if a_res.get("code") != "0":
            return {"ok": False, "halt_reason": f"UNKNOWN_HALT_ALGO_API_ERROR_{a_type}"}
        algo_orders.extend(a_res.get("data") or [])
    if any(r.get("code") != "0" for r in (pos_res, ord_res)):
        return {"ok": False, "halt_reason": "UNKNOWN_HALT_API_ERROR"}

    active_pos = [p for p in (pos_res.get("data") or []) if abs(float(p.get("pos") or 0.0)) > 0]
    pending_orders = ord_res.get("data") or []

    occupied_insts: Set[str] = set()
    for p in active_pos:
        occupied_insts.add(p["instId"])
    for o in pending_orders:
        occupied_insts.add(o["instId"])
    for a in algo_orders:
        if a.get("instId"):
            occupied_insts.add(a["instId"])

    # Clean up local hlc1_open records that were already closed on exchange
    live_pos_ids = {p["instId"] for p in active_pos}
    for inst in list((state.get("hlc1_open") or {}).keys()):
        if inst not in live_pos_ids:
            del state["hlc1_open"][inst]

    # Shared slot count = active positions + managed pending entry orders
    managed_pending = [o for o in pending_orders if str(o.get("clOrdId", "")).startswith(MANAGED_PREFIXES)]
    active_slots = len(active_pos) + len(managed_pending)

    return {
        "ok": True,
        "active_pos": active_pos,
        "managed_pending": managed_pending,
        "algo_orders": algo_orders,
        "occupied_insts": occupied_insts,
        "active_slots": active_slots,
    }


def manage_timeouts(client: OkxClient, state: Dict[str, Any], rec: Dict[str, Any], ts_now: int, dry_run: bool, pos_mode: str = "net_mode") -> Dict[str, int]:
    """1) Close H-LC1 longs held >= 72H; 2) Cancel L-B1 pending limit orders aged >= 24H."""
    stats = {"hlc1_72h_closed": 0, "lb1_24h_cancelled": 0}
    pos_by_inst = {p["instId"]: p for p in rec["active_pos"]}
    algos_by_inst: Dict[str, List[Dict[str, Any]]] = {}
    for a in rec["algo_orders"]:
        algos_by_inst.setdefault(a["instId"], []).append(a)

    # 1. H-LC1 72H max-hold expiry
    for inst, meta in list((state.get("hlc1_open") or {}).items()):
        open_ts = int(meta.get("open_ts_ms", 0))
        if open_ts > 0 and (ts_now - open_ts) >= int(HLC1_MAX_HOLD_HOURS * H1_MS):
            p = pos_by_inst.get(inst)
            if p and float(p.get("pos") or 0.0) > 0:
                stats["hlc1_72h_closed"] += 1
                if not dry_run:
                    sz_str = str(abs(float(p["pos"])))
                    cl_body = {"instId": inst, "tdMode": "cross", "side": "sell", "ordType": "market", "sz": sz_str}
                    if pos_mode == "long_short_mode":
                        cl_body["posSide"] = "long"
                    else:
                        cl_body["reduceOnly"] = True
                    cl_res = client.private_req("POST", "/api/v5/trade/order", body_obj=cl_body)
                    if cl_res.get("code") == "0":
                        c_list = [{"instId": inst, "algoId": a["algoId"]} for a in algos_by_inst.get(inst, []) if a.get("algoId")]
                        if c_list:
                            client.private_req("POST", "/api/v5/trade/cancel-algos", body_obj=c_list)
                        del state["hlc1_open"][inst]

    # 2. L-B1 24H pending order TTL cancel
    for o in rec["managed_pending"]:
        c_ts = int(o.get("cTime") or 0)
        if c_ts > 0 and (ts_now - c_ts) >= int(LB1_TTL_HOURS * H1_MS):
            stats["lb1_24h_cancelled"] += 1
            if not dry_run:
                client.private_req("POST", "/api/v5/trade/cancel-order", body_obj={"instId": o["instId"], "ordId": o["ordId"]})

    return stats


def run_cycle(client: OkxClient, dry_run: bool) -> Dict[str, Any]:
    state = load_state()
    ts_now = now_ms()
    cur_4h = (ts_now // H4_MS) * H4_MS
    out: Dict[str, Any] = {
        "version": SCRIPT_VERSION,
        "mode": "CHECK_READ_ONLY" if dry_run else "LIVE",
        "ts_utc": datetime.datetime.fromtimestamp(ts_now / 1000, tz=TZ_UTC).isoformat(),
    }

    if not dry_run and not is_live_env_approved():
        out["status"] = "HALT_LIVE_ENV_NOT_APPROVED"
        return out

    has_auth = bool(client.api_key and client.secret_key and client.passphrase)
    if has_auth:
        rec = reconcile_shared_account(client, state)
        if not rec["ok"]:
            out["status"] = rec["halt_reason"]
            return out
        pos_mode = detect_pos_mode(client)
        if pos_mode is None:
            out["status"] = "HALT_POS_MODE_UNKNOWN"
            return out
        out["pos_mode"] = pos_mode
        out["timeouts"] = manage_timeouts(client, state, rec, ts_now, dry_run=dry_run, pos_mode=pos_mode)
        pnl_ok, day_pnl, pnl_det = check_shared_daily_pnl(client, ts_now)
        out["daily_pnl"] = pnl_det
        if not pnl_ok:
            # Daily -600 U halt -> cancel all resting managed pending entry orders, block new entries
            cancelled = 0
            for o in rec["managed_pending"]:
                cancelled += 1
                if not dry_run:
                    client.private_req("POST", "/api/v5/trade/cancel-order", body_obj={"instId": o["instId"], "ordId": o["ordId"]})
            out["daily_halt_cancelled_pending"] = cancelled
            out["status"] = "HALT_SHARED_DAILY_LOSS_600U"
            save_state(state, read_only=dry_run)
            return out
        occupied = rec["occupied_insts"]
        active_slots = rec["active_slots"]
    else:
        if not dry_run:
            out["status"] = "HALT_NO_AUTH"
            return out
        pos_mode = "net_mode"
        occupied = set()
        active_slots = 0
        out["reconcile"] = {"note": "dry_run_no_credentials"}

    if active_slots >= GLOBAL_MAX_SLOTS:
        out["status"] = "SHARED_SLOTS_FULL_12"
        return out

    # 1. C3 BTC 4H EMA200 Regime Gate
    btc_4h = fetch_closed_4h(client, C3_BTC_INST, limit=C3_HISTORY_BARS)
    active_leg, c3_info = evaluate_c3_btc_regime(btc_4h)
    out["c3_regime"] = c3_info
    if active_leg is None:
        out["status"] = "HALT_C3_BTC_WARMUP_SHORT"
        return out

    # 2. Fetch live SWAP universe excluding BTC/ETH/stablecoins/metals
    inst_res = client.public_get("/api/v5/public/instruments", {"instType": "SWAP"})
    if inst_res.get("code") != "0":
        out["status"] = "HALT_UNIVERSE_FETCH_FAILED"
        return out
    universe = [
        u for u in (inst_res.get("data") or [])
        if u.get("state") == "live"
        and u.get("settleCcy") == "USDT"
        and u.get("ctType") == "linear"
        and ("instCategory" not in u or str(u.get("instCategory")) == "1")
        and u.get("instId", "").split("-")[0].upper() not in DEFAULT_EXCLUDED_BASES
    ]

    # 3. Scan ONLY the active leg permitted by C3 gate
    avail_slots = GLOBAL_MAX_SLOTS - active_slots
    candidates = []
    scan_stats: Dict[str, Any] = {
        "universe_count": len(universe),
        "active_slots": active_slots,
        "occupied_count": len(occupied),
        "scanned_ok": 0,
        "fetch_errors": 0,
        "sample_error": "",
    }

    if active_leg != "short":
        out["candidates_found"] = 0
        out["selected_count"] = 0
        out["selected_preview"] = []
        out["status"] = "C3_BULL_REGIME_PAUSE_NEW_SHORT"
        return out

    if active_leg == "short":
        # L-B1 short scan
        for u in universe:
            inst = u["instId"]
            if inst in occupied:
                continue
            try:
                c4 = fetch_closed_4h(client, inst, limit=150)
                scan_stats["scanned_ok"] += 1
                sig = evaluate_lb1_short_signal(c4)
                if sig:
                    plan = compute_lb1_short_plan(sig["raw_entry_px"], u)
                    if plan:
                        candidates.append({"inst_id": inst, "spec": u, "sig": sig, "plan": plan, "sort_key": sig["sort_key"]})
            except Exception as e:
                scan_stats["fetch_errors"] += 1
                if not scan_stats["sample_error"]:
                    scan_stats["sample_error"] = f"{inst}: {e}"
            time.sleep(0.08)
        candidates.sort(key=lambda x: (x["sort_key"], x["inst_id"]))
    else:
        # H-LC1 long scan: rank Top-30 by 6-bar 4H volCcyQuote FIRST, then evaluate fresh N=42 breakout
        scored = []
        for u in universe:
            inst = u["instId"]
            try:
                c4 = fetch_closed_4h(client, inst, limit=HLC1_BREAKOUT_N + 5)
                scan_stats["scanned_ok"] += 1
                if len(c4) >= HLC1_TURNOVER_BARS:
                    v6 = [b[5] for b in c4[-HLC1_TURNOVER_BARS:]]
                    if all(v > 0 for v in v6):
                        scored.append((sum(v6), inst, u, c4))
            except Exception as e:
                scan_stats["fetch_errors"] += 1
                if not scan_stats["sample_error"]:
                    scan_stats["sample_error"] = f"{inst}: {e}"
            time.sleep(0.08)
        scored.sort(key=lambda x: (-x[0], x[1]))
        for tv, inst, u, c4 in scored[:HLC1_TOP_K]:
            if inst in occupied:
                continue
            sig = evaluate_hlc1_long_signal(c4)
            if sig:
                plan = compute_hlc1_long_plan(sig["ref_entry_px"], u)
                if plan:
                    candidates.append({"inst_id": inst, "spec": u, "sig": sig, "plan": plan, "sort_key": -tv})

    out["scan_stats"] = scan_stats
    if scan_stats["fetch_errors"] > max(5, int(0.15 * max(1, len(universe)))):
        out["status"] = "HALT_SCAN_FETCH_ERRORS_EXCEEDED"
        return out
    selected = candidates[:avail_slots]
    out["candidates_found"] = len(candidates)
    out["selected_count"] = len(selected)
    out["selected_preview"] = [{"inst_id": x["inst_id"], "leg": x["sig"]["leg"], "side": x["sig"]["side"], "plan": x["plan"]} for x in selected]

    if dry_run:
        out["status"] = f"DRY_RUN_ACTIVE_LEG_{active_leg.upper()}"
        return out

    # Live execution (only reached when --live AND ALT_INTRADAY_LIVE_APPROVED=1)
    executed = []
    for item in selected:
        inst = item["inst_id"]
        sig = item["sig"]
        plan = item["plan"]
        max_lev = int(float(item["spec"].get("lever") or LEVERAGE))
        use_lev = str(min(LEVERAGE, max_lev))
        lev_body = {"instId": inst, "lever": use_lev, "mgnMode": "cross"}
        if pos_mode == "long_short_mode":
            lev_body["posSide"] = "short" if sig["leg"] == "L-B1" else "long"
        lev_res = client.private_req("POST", "/api/v5/account/set-leverage", body_obj=lev_body)
        if lev_res.get("code") != "0":
            executed.append({"inst_id": inst, "leg": "I-S4", "ok": False, "reason": "SET_LEVERAGE_FAILED", "msg": lev_res.get("msg")})
            continue

        if sig["leg"] == "L-B1":
            cl_id = make_clord_id(LB1_CLORD_PREFIX, inst, sig["signal_bt"])
            ord_body = {
                "instId": inst, "tdMode": "cross", "side": "sell", "ordType": "limit",
                "px": plan["entry_px_str"], "sz": plan["sz_str"], "clOrdId": cl_id,
                "attachAlgoOrds": [{"tpTriggerPx": plan["tp_px_str"], "tpOrdPx": "-1", "slTriggerPx": plan["sl_px_str"], "slOrdPx": "-1"}],
            }
            if pos_mode == "long_short_mode":
                ord_body["posSide"] = "short"
            res_o = client.private_req("POST", "/api/v5/trade/order", body_obj=ord_body)
            d0 = (res_o.get("data") or [{}])[0]
            ok_flag = (res_o.get("code") == "0" and str(d0.get("sCode", "0")) == "0")
            executed.append({
                "inst_id": inst, "leg": "L-B1", "ok": ok_flag, "clOrdId": cl_id,
                "code": res_o.get("code"), "sCode": d0.get("sCode"), "sMsg": d0.get("sMsg") or res_o.get("msg"),
            })
        else:
            cl_id = make_clord_id(HLC1_CLORD_PREFIX, inst, sig["signal_bt"])
            ord_body = {
                "instId": inst, "tdMode": "cross", "side": "buy", "ordType": "market", "sz": plan["sz_str"], "clOrdId": cl_id,
            }
            if pos_mode == "long_short_mode":
                ord_body["posSide"] = "long"
            res_o = client.private_req("POST", "/api/v5/trade/order", body_obj=ord_body)
            d0 = (res_o.get("data") or [{}])[0]
            if res_o.get("code") == "0" and str(d0.get("sCode", "0")) == "0" and d0.get("ordId"):
                oid = d0.get("ordId")
                chk = client.private_req("GET", "/api/v5/trade/order", {"instId": inst, "ordId": oid, "clOrdId": cl_id})
                fill = (chk.get("data") or [{}])[0]
                fill_sz = str(fill.get("accFillSz") or plan["sz_str"])
                fill_px = float(fill.get("avgPx") or sig["ref_entry_px"])
                tick = Decimal(str(item["spec"]["tickSz"]))
                sl_px_str = format((Decimal(str(fill_px * (1.0 - HLC1_SL_PCT))) / tick).to_integral_value(rounding=ROUND_DOWN) * tick, "f")
                sl_body = {
                    "instId": inst, "tdMode": "cross", "side": "sell", "ordType": "conditional",
                    "sz": fill_sz, "slTriggerPx": sl_px_str, "slOrdPx": "-1",
                }
                if pos_mode == "long_short_mode":
                    sl_body["posSide"] = "long"
                else:
                    sl_body["reduceOnly"] = True
                res_sl = client.private_req("POST", "/api/v5/trade/order-algo", body_obj=sl_body)
                if res_sl.get("code") != "0":
                    em_body = {"instId": inst, "tdMode": "cross", "side": "sell", "ordType": "market", "sz": fill_sz}
                    if pos_mode == "long_short_mode":
                        em_body["posSide"] = "long"
                    else:
                        em_body["reduceOnly"] = True
                    client.private_req("POST", "/api/v5/trade/order", body_obj=em_body)
                    executed.append({"inst_id": inst, "leg": "H-LC1", "ok": False, "reason": "SL_ATTACH_FAILED_EMERGENCY_CLOSED", "sl_res": res_sl})
                else:
                    state.setdefault("hlc1_open", {})[inst] = {"open_ts_ms": now_ms(), "sz_str": fill_sz, "avg_px": fill_px, "sl_px_str": sl_px_str}
                    executed.append({"inst_id": inst, "leg": "H-LC1", "ok": True, "clOrdId": cl_id, "sl_px_str": sl_px_str})
            else:
                executed.append({
                    "inst_id": inst, "leg": "H-LC1", "ok": False, "clOrdId": cl_id,
                    "code": res_o.get("code"), "sCode": d0.get("sCode"), "sMsg": d0.get("sMsg") or res_o.get("msg"),
                })

    state["last_bar_ms"] = cur_4h
    save_state(state, read_only=False)
    out["executed"] = executed
    out["status"] = f"LIVE_EXECUTED_{active_leg.upper()}"
    return out


def run_patrol(client: OkxClient, dry_run: bool) -> Dict[str, Any]:
    """Lightweight maintenance patrol between 4H closes: timeouts (72H/24H) + shared -600 U daily halt."""
    state = load_state()
    ts_now = now_ms()
    out: Dict[str, Any] = {
        "patrol": True,
        "ts_utc": datetime.datetime.fromtimestamp(ts_now / 1000, tz=TZ_UTC).isoformat(),
    }
    has_auth = bool(client.api_key and client.secret_key and client.passphrase)
    if not has_auth:
        out["status"] = "PATROL_SKIPPED_NO_AUTH"
        return out
    rec = reconcile_shared_account(client, state)
    if not rec["ok"]:
        out["status"] = rec["halt_reason"]
        return out
    pos_mode = detect_pos_mode(client)
    if pos_mode is None:
        out["status"] = "HALT_POS_MODE_UNKNOWN"
        return out
    out["active_slots"] = rec["active_slots"]
    out["max_slots"] = GLOBAL_MAX_SLOTS
    out["timeouts"] = manage_timeouts(client, state, rec, ts_now, dry_run=dry_run, pos_mode=pos_mode)
    pnl_ok, day_pnl, pnl_det = check_shared_daily_pnl(client, ts_now)
    out["daily_pnl"] = pnl_det
    if not pnl_ok:
        cancelled = 0
        for o in rec["managed_pending"]:
            cancelled += 1
            if not dry_run:
                client.private_req("POST", "/api/v5/trade/cancel-order", body_obj={"instId": o["instId"], "ordId": o["ordId"]})
        out["daily_halt_cancelled_pending"] = cancelled
        out["status"] = "HALT_SHARED_DAILY_LOSS_600U"
    else:
        out["status"] = "PATROL_OK"
    save_state(state, read_only=dry_run)
    return out


def format_cycle_summary_zh(res: Dict[str, Any]) -> str:
    """將整串英文 JSON 執行結果轉為簡潔易讀的繁體中文摘要。"""
    mode_zh = "實盤交易" if res.get("mode") == "LIVE" else "唯讀檢查"
    pos_zh = "雙向持倉" if res.get("pos_mode") == "long_short_mode" else ("單向持倉" if res.get("pos_mode") == "net_mode" else "未登入")
    dp = (res.get("daily_pnl") or {}).get("daily_pnl_u", "N/A")
    lim = (res.get("daily_pnl") or {}).get("limit_u", -DAILY_LOSS_LIMIT_U)

    c3 = res.get("c3_regime") or {}
    btc_c = c3.get("btc_close", "-")
    btc_e = c3.get("btc_ema200", "-")
    leg = c3.get("active_leg")
    leg_zh = "L-B1 空單腿（BTC <= EMA200）" if leg == "short" else ("H-LC1 多單腿（BTC > EMA200）" if leg == "long" else f"未就緒 ({c3.get('reason', '-')})")

    ss = res.get("scan_stats") or {}
    u_cnt = ss.get("universe_count", 0)
    s_ok = ss.get("scanned_ok", 0)
    occ = ss.get("occupied_count", 0)
    slots = ss.get("active_slots", 0)
    errs = ss.get("fetch_errors", 0)

    tmo = res.get("timeouts") or {}
    c72 = tmo.get("hlc1_72h_closed", 0)
    c24 = tmo.get("lb1_24h_cancelled", 0)

    cand = res.get("candidates_found", 0)
    sel = res.get("selected_count", 0)
    st = str(res.get("status") or "")
    st_map = {
        "LIVE_EXECUTED_SHORT": "實盤空單腿掃描完成",
        "LIVE_EXECUTED_LONG": "實盤多單腿掃描完成",
        "DRY_RUN_ACTIVE_LEG_SHORT": "唯讀空單腿掃描完成",
        "DRY_RUN_ACTIVE_LEG_LONG": "唯讀多單腿掃描完成",
        "SHARED_SLOTS_FULL_12": "共用 12 槽位已滿（暫停新開倉）",
        "HALT_SHARED_DAILY_LOSS_600U": "觸發日虧損 -600 U 熔斷（已撤未成交單並停開新倉）",
        "HALT_C3_BTC_WARMUP_SHORT": "BTC 4H 歷史 K 線不足 1,600 根（暫停）",
    }
    st_zh = st_map.get(st, st)

    lines = [
        f"【掃描摘要】模式：{mode_zh}（{pos_zh}）｜狀態：{st_zh}",
        f"  ├─ 帳戶風控：今日已實現損益 {dp} U（熔斷線 {lim} U）｜共用槽位 {slots}/{GLOBAL_MAX_SLOTS}（已占用標的 {occ} 檔）｜72H平倉 {c72} 筆｜24H撤單 {c24} 筆",
        f"  ├─ C3 閘門 ：BTC 4H 收盤 {btc_c} / EMA200 {btc_e} ➔ 啟動【{leg_zh}】",
        f"  └─ 市場掃描：共 {u_cnt} 檔加密合約｜成功掃描 {s_ok} 檔（扣除已占用 {occ} 檔，錯誤 {errs} 檔）｜新訊號 {cand} 檔｜本輪選入 {sel} 檔",
    ]
    previews = res.get("selected_preview") or []
    execs = {x.get("inst_id"): x for x in (res.get("executed") or []) if isinstance(x, dict)}
    for item in previews:
        inst = item.get("inst_id", "")
        side_zh = "空單" if item.get("side") == "short" else "多單"
        p = item.get("plan") or {}
        ep = p.get("entry_px_str", "市價")
        sl = p.get("sl_px_str", "-")
        tp = p.get("tp_px_str", "無(72H平倉)")
        sz = p.get("sz_str", "-")
        nom = p.get("notional_u", "-")
        ex = execs.get(inst)
        if ex:
            ex_str = "下單成功" if ex.get("ok") else f"下單失敗 ({ex.get('sMsg') or ex.get('reason') or ex.get('sCode')})"
            lines.append(f"      • {inst} [{item.get('leg')} {side_zh}] 進場 {ep}｜停損 {sl}｜止盈 {tp}｜張數 {sz}（約 {nom} U）➔ {ex_str}")
        else:
            lines.append(f"      • {inst} [{item.get('leg')} {side_zh}] 進場 {ep}｜停損 {sl}｜止盈 {tp}｜張數 {sz}（約 {nom} U）")
    return "\n".join(lines)


def format_countdown(ms_left: int) -> str:
    sec = max(0, int(ms_left // 1000))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def run_daemon_loop(client: OkxClient, dry_run: bool, poll_sec: int = 60, patrol_sec: int = 600, bar_buffer_sec: int = 15) -> int:
    """Continuous daemon mode: immediate startup scan, then full 4H scan after each 4H close (+15s) + periodic maintenance patrol."""
    state = load_state()
    last_scanned_bar_ms = int(state.get("last_bar_ms") or 0)
    startup_scan_pending = True
    last_patrol_ts = 0.0
    mode_label = "唯讀檢查" if dry_run else "實盤交易"
    log(f"山寨日內短線 I-S4 (Fast-TTL 8H + TP 5.5%) 常駐模式啟動｜{mode_label}｜啟動即先執行第一輪掃描｜之後每根 4H 收盤 +{bar_buffer_sec}s 自動掃描｜每 {patrol_sec}s 巡檢（按 Ctrl+C 停止）")
    try:
        while True:
            ts_now = now_ms()
            cur_4h = (ts_now // H4_MS) * H4_MS
            next_4h = cur_4h + H4_MS
            due_for_scan = startup_scan_pending or (ts_now >= cur_4h + bar_buffer_sec * 1000 and last_scanned_bar_ms < cur_4h)
            if due_for_scan:
                try:
                    if startup_scan_pending:
                        log("開始執行啟動後第一輪 4H 掃描...")
                    res = run_cycle(client, dry_run=dry_run)
                    log(json.dumps(res, ensure_ascii=False, default=str), console=False)
                    for line in format_cycle_summary_zh(res).splitlines():
                        log(line)
                    st = str(res.get("status") or "")
                    if st.startswith("UNKNOWN_HALT") or st in ("HALT_POS_MODE_UNKNOWN", "HALT_DAILY_PNL_API_ERROR"):
                        log(f"⛔ 觸發安全停機鎖定（{st}）：對帳或關鍵帳戶狀態異常，常駐程序停止開單並退出，請人工確認帳戶後重啟。")
                        return 3
                    if st.startswith(("LIVE_EXECUTED_", "DRY_RUN_ACTIVE_LEG_", "SHARED_SLOTS_FULL_", "HALT_SHARED_DAILY_LOSS_", "C3_BULL_REGIME_PAUSE_")):
                        startup_scan_pending = False
                        last_scanned_bar_ms = cur_4h
                        last_patrol_ts = time.time()
                        next_cd = format_countdown(next_4h + bar_buffer_sec * 1000 - now_ms())
                        log(f"本根 4H 掃描完成（{st}），進入常駐待機｜距下次 4H 掃描 {next_cd}")
                    else:
                        log(f"本輪狀態為 {st}，將於 {poll_sec} 秒後重試。")
                except Exception as e:
                    log(f"4H 掃描異常（將於 {poll_sec} 秒後自動重試）：{e}")
            elif time.time() - last_patrol_ts >= patrol_sec:
                try:
                    p_res = run_patrol(client, dry_run=dry_run)
                    last_patrol_ts = time.time()
                    next_cd = format_countdown(next_4h + bar_buffer_sec * 1000 - now_ms())
                    dp = (p_res.get("daily_pnl") or {}).get("daily_pnl_u", "N/A")
                    slots = f"{p_res.get('active_slots', '-')}/{p_res.get('max_slots', GLOBAL_MAX_SLOTS)}"
                    tmo = p_res.get("timeouts") or {}
                    p_st_zh = "正常" if p_res.get("status") == "PATROL_OK" else p_res.get("status")
                    log(f"【定時巡檢】狀態：{p_st_zh}｜共用槽位 {slots}｜今日損益 {dp} U｜72H到時平倉 {tmo.get('hlc1_72h_closed', 0)} 筆｜24H逾時撤單 {tmo.get('lb1_24h_cancelled', 0)} 筆｜距下次 4H 掃描 {next_cd}")
                except Exception as e:
                    log(f"巡檢異常（將於下次輪詢重試）：{e}")
            time.sleep(max(5, int(poll_sec)))
    except KeyboardInterrupt:
        log("收到 Ctrl+C，山寨日內短線 I-S4 (Fast-TTL 8H + TP 5.5%) 常駐模式安全停止。")
        return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=f"L-B1 + H-LC1 共用風控合併帳本 {SCRIPT_VERSION}（預設 --check 唯讀；--live 預設自動常駐）")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--check", "--dry-run", dest="check", action="store_true", default=True, help="唯讀檢查，禁止任何 POST（預設）")
    modes.add_argument("--live", action="store_true", help="啟動真實交易（預設常駐輪詢；須同時設定 ALT_INTRADAY_LIVE_APPROVED=1）")
    parser.add_argument("--loop", action="store_true", help="強制啟動常駐模式（--check 搭配 --loop 可唯讀常駐）")
    parser.add_argument("--once", action="store_true", help="只執行單次掃描後結束（關閉 --live 預設常駐）")
    parser.add_argument("--ttl-hours", type=float, default=8.0, choices=[8.0, 12.0, 24.0], help="限價空單有效時效小時數（預設 8.0 = I-S4；可選 12.0 = I-S2 或 24.0 = L-B1）")
    parser.add_argument("--tp-pct", type=float, default=0.055, choices=[0.05, 0.055, 0.06], help="止盈比例（預設 0.055 = 5.5%%；可選 0.05 或 0.06）")
    parser.add_argument("--poll-sec", type=int, default=60, help="常駐輪詢間隔秒數（預設 60）")
    parser.add_argument("--patrol-sec", type=int, default=600, help="4H 期間輕量巡檢間隔秒數（預設 600 = 10 分鐘）")
    args = parser.parse_args(argv)
    global LB1_TTL_HOURS, LB1_TP_PCT
    LB1_TTL_HOURS = float(args.ttl_hours)
    LB1_TP_PCT = float(args.tp_pct)

    is_live = bool(args.live)
    if is_live and not is_live_env_approved():
        print("⛔ 拒絕啟動實盤：本組合 delay1bar 回測 MTM MDD 達 47.86%，除 --live 外須顯式設定環境變數 ALT_INTRADAY_LIVE_APPROVED=1。")
        return 2

    use_loop = (is_live and not args.once) or bool(args.loop)
    api_key, secret, passphrase = load_credentials()
    client = OkxClient(api_key, secret, passphrase, allow_trading=is_live)
    with InstanceLock(LOCK_FILE):
        if use_loop:
            return run_daemon_loop(client, dry_run=not is_live, poll_sec=args.poll_sec, patrol_sec=args.patrol_sec)
        log(f"山寨日內短線 I-S4 (Fast-TTL 8H + TP 5.5%) 啟動｜{'實盤交易（單次）' if is_live else '唯讀檢查（單次）'}")
        res = run_cycle(client, dry_run=not is_live)
        log(json.dumps(res, ensure_ascii=False, default=str), console=False)
        for line in format_cycle_summary_zh(res).splitlines():
            log(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
