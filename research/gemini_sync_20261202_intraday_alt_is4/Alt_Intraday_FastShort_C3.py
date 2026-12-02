#!/usr/bin/env python3
"""
山寨幣日內快速時效空單候選腳本（Alt_Intraday_FastShort_C3.py v2.3.0）
========================================================================
研究狀態與風險邊界（請於任何操作前詳閱）：
  - 本腳本對應第 13 個候選假說「I-S4：日內 8H 快速掛單時效＋非對稱 5.5% 止盈空單」（C3 BTC 4H EMA200 閘門）。
  - I-S4（TTL=8H, TP=5.5%, SL=5.0%）目前屬 2023–2026 全歷史探索發現，尚未完成前進樣本外驗證；
    目前狀態：live_approved: false，不可用於取代正在執行的 OPT01（e88）。
  - 預設為 --check 唯讀檢查模式（禁止一切 POST）；欲啟動實盤必須同時傳入 --live 與設定環境變數
    ALT_INTRADAY_LIVE_APPROVED=1，且嚴禁與 OPT01 或其他策略腳本同時操作同一個 OKX 帳戶。

v2.0.0 安全修補（完整落實執行 #7337030419 與開單審核 #7337033753 全數意見）：
  1. 徹底移除已淘汰之 H-LC1 多單腿程式碼與舊 Combo 殘留字串；C3 多頭區（BTC > EMA200）安全暫停開新空單。
  2. 私有 GET 退避重試修復：HTTP 429 / 5xx / code 50011 最多重試 3 次，耗盡後一律明確 raise RuntimeError（絕不回傳 None）；POST 絕不重試。
  3. 全路徑停機鎖定（Latch Halt）：不論在 4H 掃描或 10 分鐘巡檢中，只要出現對帳失敗、posMode 無法辨識、日損益 API 失敗、
     發現無停損保護單的裸奔持倉，或私有 API 拋出例外，一律立即停止開單並退出常駐程序（exit code 3），須人工確認帳戶後重啟。
  4. 同幣占用涵蓋持倉、一般掛單與四類條件單（conditional / oco / trigger / move_order_stop），任一查詢失敗即停機鎖定。
  5. 單實例鎖改置於固定目錄（腳本同層 `OKX_Account_Shared_Trading.lock`），若系統無法載入 fcntl 或 msvcrt 直接拒絕啟動。
  6. 參數凍結於 I-S4 預設值（TTL=8H, TP=5.5%, SL=5.0%）；並檢查 set-leverage 回應與掃描錯誤率上限（>15% 不標記已掃描）。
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
import os
import re
import sys
import time
import urllib.parse
from decimal import Decimal, ROUND_DOWN
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

try:
    import requests
except ImportError:
    requests = None

SCRIPT_VERSION = "ALT-INTRADAY-IS4-2.3.0"
RELEASE_STATUS = "第 13 假說 I-S4 候選架構（live_approved: false；尚待前進紙上測試驗證；嚴禁與 OPT01 併用同帳戶）"

# =====================================================================
# 1. I-S4 凍結參數與風控常數（SL=5.0%, TP=5.5%, TTL=8H, Risk=150 U）
# =====================================================================
GLOBAL_MAX_SLOTS = 12
RISK_PER_TRADE_U = 150.0
DAILY_LOSS_LIMIT_U = 600.0
LEVERAGE = 10

# C3 BTC 4H EMA200 閘門
C3_BTC_INST = "BTC-USDT-SWAP"
C3_EMA_PERIOD = 200
C3_HISTORY_BARS = 1600

# I-S4 空單參數（對齊 OPT01 sim_50k_v3 訊號＋日內 8H TTL＋5.5% 止盈）
IS4_EMA_PERIOD = 55
IS4_LOOKBACK = 12
IS4_RSI_PERIOD = 14
IS4_RSI_LO = 20.0
IS4_RSI_HI = 40.0
IS4_MAX_CLOSE_POS = 0.35
IS4_ENTRY_MULT = 0.9995
IS4_DIST_MIN = 0.0
IS4_DIST_MAX = 0.15
IS4_SL_PCT = 0.05
IS4_TP_PCT = 0.055
IS4_TTL_HOURS = 8.0
IS4_CLORD_PREFIX = "IS4S"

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

SCRIPT_DIR = Path(__file__).resolve().parent
CONFIG_FILE = SCRIPT_DIR / "config.json"
STATE_FILE = SCRIPT_DIR / "alt_intraday_is4_state.json"
LOG_FILE = SCRIPT_DIR / "alt_intraday_is4.log"
LOCK_FILE = SCRIPT_DIR / "OKX_Account_Shared_Trading.lock"
USER_AGENT = "Alt-Intraday-IS4/2.2.0"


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
    """固定路徑跨平台單實例檔案鎖（Windows msvcrt + POSIX fcntl；缺模組即拒絕啟動）。"""
    def __init__(self, path: Path):
        self.path = path
        self.fp = None

    def __enter__(self):
        if fcntl is None and msvcrt is None:
            raise RuntimeError("系統無法載入 fcntl 或 msvcrt 檔案鎖模組，拒絕啟動。")
        self.fp = open(self.path, "a+", encoding="utf-8")
        try:
            if fcntl is not None:
                fcntl.flock(self.fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            else:
                self.fp.seek(0)
                msvcrt.locking(self.fp.fileno(), msvcrt.LK_NBLCK, 1)
            self.fp.seek(0)
            self.fp.truncate()
            self.fp.write(f"pid={os.getpid()} script={SCRIPT_VERSION}")
            self.fp.flush()
        except (BlockingIOError, OSError) as e:
            self.fp.close()
            self.fp = None
            raise RuntimeError(f"偵測到另一個帳戶交易程序正在執行（{self.path}），本輪中止。") from e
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
# 2. OKX API 客戶端（唯讀與實盤隔離＋限流退避＋失敗必拋例外）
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
        last_reason = "unknown"
        for attempt in range(4):
            try:
                r = self.session.get(url, timeout=15)
                if r.status_code == 429 or r.status_code >= 500:
                    last_reason = f"HTTP {r.status_code}"
                    time.sleep(0.5 * (2 ** attempt))
                    continue
                r.raise_for_status()
                data = r.json()
                if str(data.get("code", "0")) == "50011":
                    last_reason = "OKX code 50011 rate limit"
                    time.sleep(0.5 * (2 ** attempt))
                    continue
                return data
            except requests.HTTPError as e:
                raise RuntimeError(f"public_get HTTP 錯誤 {path}: {e}") from e
            except Exception as e:
                last_reason = str(e)
                time.sleep(0.4 * (attempt + 1))
        raise RuntimeError(f"public_get 重試耗盡 {path}: {last_reason}")

    def private_req(self, method: str, path: str, params: Optional[Dict[str, Any]] = None, body_obj: Any = None) -> Dict[str, Any]:
        if self.session is None:
            raise RuntimeError("缺少 requests 套件")
        m = method.upper()
        if m == "POST" and not self.allow_trading:
            raise PermissionError(f"唯讀模式禁止呼叫 POST {path}（須 --live 且設定 ALT_INTRADAY_LIVE_APPROVED=1）")
        if not (self.api_key and self.secret_key and self.passphrase):
            raise RuntimeError("缺少 config.json 的 OKX API 憑證")
        qs = f"?{urllib.parse.urlencode(params)}" if params else ""
        full_path = f"{path}{qs}"
        body = json.dumps(body_obj, separators=(",", ":")) if body_obj is not None else ""
        max_tries = 3 if m == "GET" else 1
        last_reason = "unknown"
        for attempt in range(max_tries):
            try:
                ts_iso = datetime.datetime.now(TZ_UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
                headers = {
                    "OK-ACCESS-KEY": self.api_key,
                    "OK-ACCESS-SIGN": self._sign(ts_iso, m, full_path, body),
                    "OK-ACCESS-TIMESTAMP": ts_iso,
                    "OK-ACCESS-PASSPHRASE": self.passphrase,
                }
                r = self.session.request(m, f"{BASE_URL}{full_path}", headers=headers, data=body if m == "POST" else None, timeout=15)
                if m == "GET" and (r.status_code == 429 or r.status_code >= 500):
                    last_reason = f"HTTP {r.status_code}"
                    time.sleep(0.5 * (2 ** attempt))
                    continue
                r.raise_for_status()
                data = r.json()
                if m == "GET" and str(data.get("code", "0")) == "50011":
                    last_reason = "OKX code 50011 rate limit"
                    time.sleep(0.5 * (2 ** attempt))
                    continue
                return data
            except Exception as e:
                last_reason = str(e)
                if m == "GET" and attempt + 1 < max_tries:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                raise RuntimeError(f"private_req 失敗 {m} {path}: {last_reason}") from e
        raise RuntimeError(f"private_req 重試耗盡 {m} {path}: {last_reason}")


# =====================================================================
# 3. 指標、C3 閘門、I-S4 空單訊號與含成本倉位計算純函式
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


def evaluate_c3_btc_regime(btc_4h_closed: List[Tuple[int, float, float, float, float, float]]) -> Tuple[Optional[bool], Dict[str, Any]]:
    if len(btc_4h_closed) < C3_HISTORY_BARS:
        return None, {"reason": "c3_history_short", "bars": len(btc_4h_closed)}
    closes = [b[4] for b in btc_4h_closed[-C3_HISTORY_BARS:]]
    ema200 = compute_ema(closes, C3_EMA_PERIOD)[-1]
    prev_close = closes[-1]
    allow_short = prev_close <= ema200
    return allow_short, {
        "prev_bar_ts": btc_4h_closed[-1][0],
        "btc_close": prev_close,
        "btc_ema200": round(ema200, 2),
        "allow_short": allow_short,
        "reason": "c3_allow_short_IS4" if allow_short else "c3_bull_pause_new_short",
    }


def evaluate_is4_short_signal(candles_4h: List[Tuple[int, float, float, float, float, float]]) -> Optional[Dict[str, Any]]:
    if len(candles_4h) < 120:
        return None
    closes = [b[4] for b in candles_4h]
    ema55 = compute_ema(closes, IS4_EMA_PERIOD)[-1]
    rsi14 = compute_wilder_rsi(closes, IS4_RSI_PERIOD)
    if rsi14 is None or not (IS4_RSI_LO <= rsi14 <= IS4_RSI_HI):
        return None
    ts, op, hi, lo, cl, _ = candles_4h[-1]
    if op >= ema55 or cl >= ema55 or hi <= lo:
        return None
    close_pos = (cl - lo) / (hi - lo)
    if close_pos > IS4_MAX_CLOSE_POS:
        return None
    pl = min(b[3] for b in candles_4h[-1 - IS4_LOOKBACK : -1])
    if cl > pl:
        return None
    raw_px = pl * IS4_ENTRY_MULT
    dist = (raw_px - cl) / cl if cl > 0 else -1.0
    if not (IS4_DIST_MIN <= dist <= IS4_DIST_MAX):
        return None
    return {
        "leg": "I-S4",
        "side": "short",
        "signal_bt": ts + H4_MS,
        "raw_entry_px": raw_px,
        "close_prev": cl,
        "ema55": ema55,
        "rsi14": rsi14,
        "close_pos": close_pos,
        "sort_key": -rsi14,
    }


def compute_is4_short_plan(raw_entry_px: float, spec: Dict[str, Any], risk_u: float = RISK_PER_TRADE_U) -> Optional[Dict[str, Any]]:
    try:
        tick = Decimal(str(spec["tickSz"]))
        lot = Decimal(str(spec["lotSz"]))
        min_sz = Decimal(str(spec["minSz"]))
        unit = Decimal(str(spec["ctVal"])) * Decimal(str(spec.get("ctMult", 1)))
        entry = (Decimal(str(raw_entry_px)) / tick).to_integral_value(rounding=ROUND_DOWN) * tick
        sl = (entry * (Decimal("1") + Decimal(str(IS4_SL_PCT))) / tick).to_integral_value(rounding=ROUND_DOWN) * tick
        tp = (entry * (Decimal("1") - Decimal(str(IS4_TP_PCT))) / tick).to_integral_value(rounding=ROUND_DOWN) * tick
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


def make_clord_id(inst_id: str, signal_bt: int) -> str:
    h = hashlib.sha256(f"{IS4_CLORD_PREFIX}:{inst_id}:{signal_bt}".encode("utf-8")).hexdigest()[:12]
    return f"{IS4_CLORD_PREFIX}{h}"


# =====================================================================
# 4. 狀態、嚴格對帳（含全類別條件單與保護單核對）、日停撤單與 8H 撤單
# =====================================================================
def load_state() -> Dict[str, Any]:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"last_bar_ms": 0}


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
    cleaned = re.sub(r",\s*([}\]])", r"\1", raw)
    d = json.loads(cleaned)
    return (
        str(d.get("API_KEY") or d.get("api_key") or "").strip(),
        str(d.get("SECRET_KEY") or d.get("secret_key") or "").strip(),
        str(d.get("PASSPHRASE") or d.get("passphrase") or "").strip(),
    )


def detect_pos_mode(client: OkxClient) -> Optional[str]:
    res = client.private_req("GET", "/api/v5/account/config")
    if res.get("code") == "0" and (res.get("data") or []):
        pm = res["data"][0].get("posMode")
        if pm in ("long_short_mode", "net_mode"):
            return pm
    return None


def fetch_closed_4h(client: OkxClient, inst_id: str, limit: int = 200) -> List[Tuple[int, float, float, float, float, float]]:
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


STABLE_GUARD_RANGE = 0.05
STABLE_GUARD_DAYS = 30
MIN_LISTING_DAYS = 60
H8_MS = 28_800_000


def fetch_taipei_d1_ts(client: OkxClient, inst_id: str, limit: int = 65) -> Set[int]:
    """Fetch closed Taipei 1D bar timestamps (UTC+8 00:00 aligned) for taipei_d1_60 check."""
    res = client.public_get("/api/v5/market/candles", {"instId": inst_id, "bar": "1D", "limit": str(limit)})
    if res.get("code") != "0":
        raise RuntimeError(f"取得 {inst_id} 1D 失敗: {res}")
    return {int(r[0]) for r in (res.get("data") or []) if len(r) >= 9 and str(r[8]) == "1"}


def check_taipei_d1_60(d1_ts: Set[int], signal_bar_ms: int) -> bool:
    """True iff all 60 consecutive closed Taipei 1D bars prior to signal_bar_ms's Taipei day exist."""
    dk = (int(signal_bar_ms) + H8_MS) // DAY_MS * DAY_MS - H8_MS
    return all((dk - d * DAY_MS) in d1_ts for d in range(1, MIN_LISTING_DAYS + 1))


def stablecoin_guard(client: OkxClient, instruments: List[Dict[str, Any]], excluded_bases: Set[str]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """OPT01-identical stablecoin_guard: for non-excluded symbols with 'USD' in base, require 30 closed 1Dutc bars with 30d range >= 5%."""
    kept: List[Dict[str, Any]] = []
    isolated: List[Dict[str, Any]] = []
    for u in instruments:
        inst_id = str(u.get("instId", ""))
        base = inst_id.split("-")[0].upper() if "-" in inst_id else ""
        if base in excluded_bases:
            continue
        if "USD" in base:
            try:
                res = client.public_get("/api/v5/market/candles", {"instId": inst_id, "bar": "1Dutc", "limit": str(STABLE_GUARD_DAYS + 2)})
                rows = res.get("data") or []
                closed = [r for r in rows if len(r) >= 9 and str(r[8]) == "1"][:STABLE_GUARD_DAYS]
                if len(closed) < STABLE_GUARD_DAYS:
                    isolated.append({"instId": inst_id, "base": base, "reason": "insufficient_1dutc_bars"})
                    continue
                highs = [float(r[2]) for r in closed]
                lows = [float(r[3]) for r in closed]
                min_l = min(lows)
                rng = (max(highs) - min_l) / min_l if min_l > 0 else 0.0
                if rng < STABLE_GUARD_RANGE:
                    isolated.append({"instId": inst_id, "base": base, "reason": f"30d_range_{rng:.4f}_lt_0.05"})
                    continue
            except Exception as exc:
                isolated.append({"instId": inst_id, "base": base, "reason": f"guard_err:{type(exc).__name__}"})
                continue
        kept.append(u)
    return kept, isolated


def is_excluded_manual_inst(inst_id: str) -> bool:
    """檢查是否為 20 個預設排除 Base（BTC、ETH、穩定幣、XAU/XAG/PAXG 貴金屬等手動獨立部位，不屬山寨策略池）。"""
    base = str(inst_id or "").split("-")[0].upper() if "-" in str(inst_id or "") else str(inst_id or "").upper()
    return base in DEFAULT_EXCLUDED_BASES


def check_shared_daily_pnl(client: OkxClient, ts_now: int) -> Tuple[bool, float, Dict[str, Any]]:
    """計算當日（台北時間）山寨策略已實現損益（自動排除 BTC/ETH/貴金屬/穩定幣等 DEFAULT_EXCLUDED_BASES 手動部位帳單）。"""
    d_start = taipei_day_start_ms(ts_now)
    day_pnl = 0.0
    excluded_manual_pnl = 0.0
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
            chg = float(b.get("balChg") or 0.0) if b_type == "8" else (float(b.get("pnl") or 0.0) + float(b.get("fee") or 0.0))
            b_inst = str(b.get("instId") or "")
            if b_inst and is_excluded_manual_inst(b_inst):
                excluded_manual_pnl += chg
                continue
            day_pnl += chg
        if int(data[-1].get("ts", 0)) < d_start:
            break
        after = data[-1]["billId"]
        time.sleep(0.05)
    return (
        (day_pnl > -DAILY_LOSS_LIMIT_U),
        round(day_pnl, 2),
        {
            "daily_pnl_u": round(day_pnl, 2),
            "excluded_manual_pnl_u": round(excluded_manual_pnl, 2),
            "limit_u": -DAILY_LOSS_LIMIT_U,
        },
    )


def reconcile_account(client: OkxClient) -> Dict[str, Any]:
    """嚴格對帳：涵蓋持倉、一般掛單與四類條件單；自動跳過 DEFAULT_EXCLUDED_BASES（BTC/ETH/XAU 等手動部位）之保護單檢查與山寨槽位計數。"""
    pos_res = client.private_req("GET", "/api/v5/account/positions", {"instType": "SWAP"})
    ord_res = client.private_req("GET", "/api/v5/trade/orders-pending", {"instType": "SWAP"})
    if any(r.get("code") != "0" for r in (pos_res, ord_res)):
        return {"ok": False, "halt_reason": "UNKNOWN_HALT_API_ERROR"}

    algo_orders: List[Dict[str, Any]] = []
    for a_type in ("conditional", "oco", "trigger", "move_order_stop"):
        a_res = client.private_req("GET", "/api/v5/trade/orders-algo-pending", {"instType": "SWAP", "ordType": a_type})
        if a_res.get("code") != "0":
            return {"ok": False, "halt_reason": f"UNKNOWN_HALT_ALGO_API_ERROR_{a_type}"}
        algo_orders.extend(a_res.get("data") or [])

    active_pos = [p for p in (pos_res.get("data") or []) if abs(float(p.get("pos") or 0.0)) > 0]
    alt_active_pos = [p for p in active_pos if not is_excluded_manual_inst(p.get("instId", ""))]
    excluded_manual_pos = [p.get("instId", "") for p in active_pos if is_excluded_manual_inst(p.get("instId", ""))]
    pending_orders = ord_res.get("data") or []

    occupied_insts: Set[str] = set()
    for p in active_pos:
        occupied_insts.add(p["instId"])
    for o in pending_orders:
        occupied_insts.add(o["instId"])
    for a in algo_orders:
        if a.get("instId"):
            occupied_insts.add(a["instId"])

    # 僅核對「山寨策略池內（非 DEFAULT_EXCLUDED_BASES）」之既有持倉皆有方向／posSide 相符且累計保護張數 >= 持倉張數之停損條件單
    unprotected: List[str] = []
    for p in alt_active_pos:
        inst = p.get("instId", "")
        pos_val = float(p.get("pos") or 0.0)
        pos_abs = abs(pos_val)
        p_side = str(p.get("posSide") or "net").lower()
        expect_close_side = "buy" if (p_side == "short" or (p_side == "net" and pos_val < 0)) else "sell"
        covered_sz = 0.0
        for a in algo_orders:
            if a.get("instId") != inst or str(a.get("slTriggerPx") or "").strip() in ("", "0"):
                continue
            a_side = str(a.get("side") or "").lower()
            a_pos_side = str(a.get("posSide") or "net").lower()
            if a_side != expect_close_side:
                continue
            if p_side in ("long", "short") and a_pos_side not in ("", "net", p_side):
                continue
            if str(a.get("closeFraction") or "") == "1":
                covered_sz = pos_abs
                break
            covered_sz += abs(float(a.get("sz") or 0.0))
        if covered_sz + 1e-9 < pos_abs:
            unprotected.append(f"{inst}(pos={pos_abs},sl_sz={covered_sz})")
    if unprotected:
        return {"ok": False, "halt_reason": f"UNKNOWN_HALT_UNPROTECTED_POSITION:{','.join(sorted(set(unprotected)))}"}

    managed_pending = [o for o in pending_orders if str(o.get("clOrdId", "")).startswith(IS4_CLORD_PREFIX)]
    active_slots = len(alt_active_pos) + len(managed_pending)
    return {
        "ok": True,
        "active_pos": active_pos,
        "alt_active_pos": alt_active_pos,
        "excluded_manual_pos": sorted(set(excluded_manual_pos)),
        "managed_pending": managed_pending,
        "algo_orders": algo_orders,
        "occupied_insts": occupied_insts,
        "active_slots": active_slots,
    }


def cancel_expired_pending(client: OkxClient, rec: Dict[str, Any], ts_now: int, dry_run: bool) -> Tuple[int, Optional[str]]:
    """撤銷逾 8H（IS4_TTL_HOURS）仍未成交的 I-S4 限價空單並嚴格檢查交易所回應。"""
    cancelled = 0
    for o in rec["managed_pending"]:
        c_ts = int(o.get("cTime") or 0)
        if c_ts > 0 and (ts_now - c_ts) >= int(IS4_TTL_HOURS * H1_MS):
            if not dry_run:
                c_res = client.private_req("POST", "/api/v5/trade/cancel-order", body_obj={"instId": o["instId"], "ordId": o["ordId"]})
                d0 = (c_res.get("data") or [{}])[0]
                if c_res.get("code") != "0" or str(d0.get("sCode", "0")) not in ("0", "51400"):
                    return cancelled, f"UNKNOWN_HALT_CANCEL_FAILED:{o['instId']}:{d0.get('sCode') or c_res.get('code')}"
            cancelled += 1
    return cancelled, None


def is_latch_halt_status(status: str) -> bool:
    return status.startswith("UNKNOWN_HALT") or status in ("HALT_POS_MODE_UNKNOWN", "HALT_DAILY_PNL_API_ERROR")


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
        rec = reconcile_account(client)
        out["excluded_manual_pos"] = rec.get("excluded_manual_pos", [])
        if not rec["ok"]:
            out["status"] = rec["halt_reason"]
            return out
        pos_mode = detect_pos_mode(client)
        if pos_mode is None:
            out["status"] = "HALT_POS_MODE_UNKNOWN"
            return out
        out["pos_mode"] = pos_mode
        c_cnt, c_err = cancel_expired_pending(client, rec, ts_now, dry_run=dry_run)
        out["ttl_8h_cancelled"] = c_cnt
        if c_err:
            out["status"] = c_err
            return out
        pnl_ok, _, pnl_det = check_shared_daily_pnl(client, ts_now)
        out["daily_pnl"] = pnl_det
        if pnl_det.get("halt_reason"):
            out["status"] = pnl_det["halt_reason"]
            return out
        if not pnl_ok:
            cancelled = 0
            for o in rec["managed_pending"]:
                if not dry_run:
                    c_res = client.private_req("POST", "/api/v5/trade/cancel-order", body_obj={"instId": o["instId"], "ordId": o["ordId"]})
                    d0 = (c_res.get("data") or [{}])[0]
                    if c_res.get("code") != "0" or str(d0.get("sCode", "0")) not in ("0", "51400"):
                        out["status"] = f"UNKNOWN_HALT_DAILY_CANCEL_FAILED:{o['instId']}:{d0.get('sCode') or c_res.get('code')}"
                        return out
                cancelled += 1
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

    if active_slots >= GLOBAL_MAX_SLOTS:
        out["status"] = "SHARED_SLOTS_FULL_12"
        return out

    btc_4h = fetch_closed_4h(client, C3_BTC_INST, limit=C3_HISTORY_BARS)
    allow_short, c3_info = evaluate_c3_btc_regime(btc_4h)
    out["c3_regime"] = c3_info
    if allow_short is None:
        out["status"] = "HALT_C3_BTC_WARMUP_SHORT"
        return out
    if not allow_short:
        out["candidates_found"] = 0
        out["selected_count"] = 0
        out["selected_preview"] = []
        out["status"] = "C3_BULL_REGIME_PAUSE_NEW_SHORT"
        return out

    inst_res = client.public_get("/api/v5/public/instruments", {"instType": "SWAP"})
    if inst_res.get("code") != "0":
        out["status"] = "HALT_UNIVERSE_FETCH_FAILED"
        return out
    raw_universe = [
        u for u in (inst_res.get("data") or [])
        if u.get("state") == "live"
        and u.get("settleCcy") == "USDT"
        and u.get("ctType") == "linear"
        and ("instCategory" not in u or str(u.get("instCategory")) == "1")
        and u.get("instId", "").split("-")[0].upper() not in DEFAULT_EXCLUDED_BASES
    ]
    universe, isolated_stables = stablecoin_guard(client, raw_universe, DEFAULT_EXCLUDED_BASES)

    avail_slots = GLOBAL_MAX_SLOTS - active_slots
    candidates = []
    scan_stats: Dict[str, Any] = {
        "universe_count": len(universe),
        "isolated_stablecoins_count": len(isolated_stables),
        "blocked_by_taipei_d1_60_count": 0,
        "active_slots": active_slots,
        "occupied_count": len(occupied),
        "scanned_ok": 0,
        "fetch_errors": 0,
        "sample_error": "",
    }

    for u in universe:
        inst = u["instId"]
        if inst in occupied:
            continue
        try:
            c4 = fetch_closed_4h(client, inst, limit=150)
            scan_stats["scanned_ok"] += 1
            sig = evaluate_is4_short_signal(c4)
            if sig:
                d1_ts = fetch_taipei_d1_ts(client, inst)
                if not check_taipei_d1_60(d1_ts, sig["signal_bt"]):
                    scan_stats["blocked_by_taipei_d1_60_count"] += 1
                    continue
                plan = compute_is4_short_plan(sig["raw_entry_px"], u)
                if plan:
                    candidates.append({"inst_id": inst, "spec": u, "sig": sig, "plan": plan, "sort_key": sig["sort_key"]})
        except Exception as e:
            scan_stats["fetch_errors"] += 1
            if not scan_stats["sample_error"]:
                scan_stats["sample_error"] = f"{inst}: {e}"
        time.sleep(0.08)

    out["scan_stats"] = scan_stats
    if scan_stats["fetch_errors"] > max(5, int(0.15 * max(1, len(universe)))):
        out["status"] = "HALT_SCAN_FETCH_ERRORS_EXCEEDED"
        return out

    candidates.sort(key=lambda x: (x["sort_key"], x["inst_id"]))
    selected = candidates[:avail_slots]
    out["candidates_found"] = len(candidates)
    out["selected_count"] = len(selected)
    out["selected_preview"] = [{"inst_id": x["inst_id"], "leg": "I-S4", "side": "short", "plan": x["plan"]} for x in selected]

    if dry_run:
        out["status"] = "DRY_RUN_IS4_SHORT_OK"
        return out

    executed = []
    for item in selected:
        inst = item["inst_id"]
        sig = item["sig"]
        plan = item["plan"]
        max_lev = int(float(item["spec"].get("lever") or LEVERAGE))
        use_lev = str(min(LEVERAGE, max_lev))
        lev_body = {"instId": inst, "lever": use_lev, "mgnMode": "cross"}
        if pos_mode == "long_short_mode":
            lev_body["posSide"] = "short"
        lev_res = client.private_req("POST", "/api/v5/account/set-leverage", body_obj=lev_body)
        if lev_res.get("code") != "0":
            executed.append({"inst_id": inst, "leg": "I-S4", "ok": False, "reason": "SET_LEVERAGE_FAILED", "sMsg": lev_res.get("msg")})
            continue

        cl_id = make_clord_id(inst, sig["signal_bt"])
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
            "inst_id": inst, "leg": "I-S4", "ok": ok_flag, "clOrdId": cl_id,
            "code": res_o.get("code"), "sCode": d0.get("sCode"), "sMsg": d0.get("sMsg") or res_o.get("msg"),
        })

    state["last_bar_ms"] = cur_4h
    save_state(state, read_only=False)
    out["executed"] = executed
    out["status"] = "LIVE_EXECUTED_IS4_SHORT"
    return out


def run_patrol(client: OkxClient, dry_run: bool) -> Dict[str, Any]:
    ts_now = now_ms()
    out: Dict[str, Any] = {"patrol": True, "ts_utc": datetime.datetime.fromtimestamp(ts_now / 1000, tz=TZ_UTC).isoformat()}
    has_auth = bool(client.api_key and client.secret_key and client.passphrase)
    if not has_auth:
        out["status"] = "PATROL_SKIPPED_NO_AUTH"
        return out
    rec = reconcile_account(client)
    if not rec["ok"]:
        out["status"] = rec["halt_reason"]
        return out
    pos_mode = detect_pos_mode(client)
    if pos_mode is None:
        out["status"] = "HALT_POS_MODE_UNKNOWN"
        return out
    out["active_slots"] = rec["active_slots"]
    out["max_slots"] = GLOBAL_MAX_SLOTS
    c_cnt, c_err = cancel_expired_pending(client, rec, ts_now, dry_run=dry_run)
    out["ttl_8h_cancelled"] = c_cnt
    if c_err:
        out["status"] = c_err
        return out
    pnl_ok, _, pnl_det = check_shared_daily_pnl(client, ts_now)
    out["daily_pnl"] = pnl_det
    if pnl_det.get("halt_reason"):
        out["status"] = pnl_det["halt_reason"]
        return out
    if not pnl_ok:
        cancelled = 0
        for o in rec["managed_pending"]:
            if not dry_run:
                c_res = client.private_req("POST", "/api/v5/trade/cancel-order", body_obj={"instId": o["instId"], "ordId": o["ordId"]})
                d0 = (c_res.get("data") or [{}])[0]
                if c_res.get("code") != "0" or str(d0.get("sCode", "0")) not in ("0", "51400"):
                    out["status"] = f"UNKNOWN_HALT_DAILY_CANCEL_FAILED:{o['instId']}:{d0.get('sCode') or c_res.get('code')}"
                    return out
            cancelled += 1
        out["daily_halt_cancelled_pending"] = cancelled
        out["status"] = "HALT_SHARED_DAILY_LOSS_600U"
    else:
        out["status"] = "PATROL_OK"
    return out


def format_cycle_summary_zh(res: Dict[str, Any]) -> str:
    mode_zh = "實盤交易" if res.get("mode") == "LIVE" else "唯讀檢查"
    pos_zh = "雙向持倉" if res.get("pos_mode") == "long_short_mode" else ("單向持倉" if res.get("pos_mode") == "net_mode" else "未登入")
    dp = (res.get("daily_pnl") or {}).get("daily_pnl_u", "N/A")
    lim = (res.get("daily_pnl") or {}).get("limit_u", -DAILY_LOSS_LIMIT_U)
    c3 = res.get("c3_regime") or {}
    btc_c, btc_e = c3.get("btc_close", "-"), c3.get("btc_ema200", "-")
    leg_zh = "允許 I-S4 空單（BTC <= EMA200）" if c3.get("allow_short") is True else ("多頭區暫停新空（BTC > EMA200）" if c3.get("allow_short") is False else "未就緒")
    ss = res.get("scan_stats") or {}
    lines = [
        f"【I-S4 掃描摘要】模式：{mode_zh}（{pos_zh}）｜狀態：{res.get('status')}",
        f"  ├─ 帳戶風控：今日損益 {dp} U（熔斷線 {lim} U）｜槽位 {ss.get('active_slots', 0)}/{GLOBAL_MAX_SLOTS}（占用 {ss.get('occupied_count', 0)} 檔）｜8H逾時撤單 {res.get('ttl_8h_cancelled', 0)} 筆",
        f"  ├─ C3 閘門 ：BTC 4H {btc_c} / EMA200 {btc_e} ➔ {leg_zh}",
        f"  └─ 市場掃描：共 {ss.get('universe_count', 0)} 檔｜成功掃描 {ss.get('scanned_ok', 0)} 檔（錯誤 {ss.get('fetch_errors', 0)} 檔）｜新訊號 {res.get('candidates_found', 0)} 檔｜選入 {res.get('selected_count', 0)} 檔",
    ]
    execs = {x.get("inst_id"): x for x in (res.get("executed") or []) if isinstance(x, dict)}
    for item in (res.get("selected_preview") or []):
        inst = item.get("inst_id", "")
        p = item.get("plan") or {}
        ex = execs.get(inst)
        ex_str = (" ➔ 下單成功" if ex.get("ok") else f" ➔ 下單失敗 ({ex.get('sMsg') or ex.get('reason')})") if ex else ""
        lines.append(f"      • {inst} [I-S4 空] 進場 {p.get('entry_px_str')}｜停損 {p.get('sl_px_str')}｜止盈 {p.get('tp_px_str')}｜張數 {p.get('sz_str')}（約 {p.get('notional_u')} U）{ex_str}")
    return "\n".join(lines)


def format_countdown(ms_left: int) -> str:
    sec = max(0, int(ms_left // 1000))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def run_daemon_loop(client: OkxClient, dry_run: bool, poll_sec: int = 60, patrol_sec: int = 600, bar_buffer_sec: int = 15) -> int:
    state = load_state()
    last_scanned_bar_ms = int(state.get("last_bar_ms") or 0)
    startup_scan_pending = True
    last_patrol_ts = 0.0
    mode_label = "唯讀檢查" if dry_run else "實盤交易"
    log(f"I-S4 (TTL=8H, TP=5.5%, SL=5.0%) 常駐模式啟動｜{mode_label}｜啟動先執行第一輪掃描｜每根 4H +{bar_buffer_sec}s 自動掃描｜每 {patrol_sec}s 巡檢（按 Ctrl+C 停止）")
    try:
        while True:
            ts_now = now_ms()
            cur_4h = (ts_now // H4_MS) * H4_MS
            next_4h = cur_4h + H4_MS
            due_for_scan = startup_scan_pending or (ts_now >= cur_4h + bar_buffer_sec * 1000 and last_scanned_bar_ms < cur_4h)
            if due_for_scan:
                try:
                    res = run_cycle(client, dry_run=dry_run)
                except Exception as e:
                    log(f"⛔ 觸發安全停機鎖定（4H 掃描/對帳發生未預期例外）：{e}。程序停止開單並退出，請人工確認帳戶後重啟。")
                    return 3
                log(json.dumps(res, ensure_ascii=False, default=str), console=False)
                for line in format_cycle_summary_zh(res).splitlines():
                    log(line)
                st = str(res.get("status") or "")
                if is_latch_halt_status(st):
                    log(f"⛔ 觸發安全停機鎖定（{st}）：常駐程序停止開單並退出，請人工確認帳戶後重啟。")
                    return 3
                if st.startswith(("LIVE_EXECUTED_", "DRY_RUN_", "SHARED_SLOTS_FULL_", "HALT_SHARED_DAILY_LOSS_", "C3_BULL_REGIME_PAUSE_")):
                    startup_scan_pending = False
                    last_scanned_bar_ms = cur_4h
                    last_patrol_ts = time.time()
                    log(f"本根 4H 掃描完成（{st}），進入常駐待機｜距下次 4H 掃描 {format_countdown(next_4h + bar_buffer_sec * 1000 - now_ms())}")
            elif time.time() - last_patrol_ts >= patrol_sec:
                try:
                    p_res = run_patrol(client, dry_run=dry_run)
                except Exception as e:
                    log(f"⛔ 觸發安全停機鎖定（定時巡檢對帳例外）：{e}。程序停止開單並退出，請人工確認帳戶後重啟。")
                    return 3
                p_st = str(p_res.get("status") or "")
                if is_latch_halt_status(p_st):
                    log(f"⛔ 觸發安全停機鎖定（定時巡檢回報 {p_st}）：常駐程序停止開單並退出，請人工確認帳戶後重啟。")
                    return 3
                last_patrol_ts = time.time()
                dp = (p_res.get("daily_pnl") or {}).get("daily_pnl_u", "N/A")
                slots = f"{p_res.get('active_slots', '-')}/{p_res.get('max_slots', GLOBAL_MAX_SLOTS)}"
                log(f"【定時巡檢】狀態：{p_st}｜槽位 {slots}｜今日損益 {dp} U｜8H逾時撤單 {p_res.get('ttl_8h_cancelled', 0)} 筆｜距下次 4H 掃描 {format_countdown(next_4h + bar_buffer_sec * 1000 - now_ms())}")
            time.sleep(max(5, int(poll_sec)))
    except KeyboardInterrupt:
        log("收到 Ctrl+C，I-S4 常駐模式安全停止。")
        return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=f"I-S4 山寨日內快速時效空單候選 {SCRIPT_VERSION}（預設 --check 唯讀；參數凍結 TTL=8H, TP=5.5%, SL=5.0%）")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--check", "--dry-run", dest="check", action="store_true", default=True, help="唯讀檢查，禁止任何 POST（預設）")
    modes.add_argument("--live", action="store_true", help="啟動真實交易（須同時設定 ALT_INTRADAY_LIVE_APPROVED=1；嚴禁與 OPT01 併用同帳戶）")
    parser.add_argument("--loop", action="store_true", help="強制啟動常駐模式")
    parser.add_argument("--once", action="store_true", help="只執行單次掃描後結束")
    parser.add_argument("--poll-sec", type=int, default=60, help="常駐輪詢間隔秒數（預設 60）")
    parser.add_argument("--patrol-sec", type=int, default=600, help="4H 期間輕量巡檢間隔秒數（預設 600）")
    args = parser.parse_args(argv)

    is_live = bool(args.live)
    if is_live and not is_live_env_approved():
        print("⛔ 拒絕啟動實盤：I-S4 屬第 13 個候選假說，尚未完成前進紙上測試驗證；除 --live 外須顯式設定 ALT_INTRADAY_LIVE_APPROVED=1。")
        return 2

    use_loop = (is_live and not args.once) or bool(args.loop)
    api_key, secret, passphrase = load_credentials()
    client = OkxClient(api_key, secret, passphrase, allow_trading=is_live)
    with InstanceLock(LOCK_FILE):
        if use_loop:
            return run_daemon_loop(client, dry_run=not is_live, poll_sec=args.poll_sec, patrol_sec=args.patrol_sec)
        res = run_cycle(client, dry_run=not is_live)
        log(json.dumps(res, ensure_ascii=False, default=str), console=False)
        for line in format_cycle_summary_zh(res).splitlines():
            log(line)
        return 3 if is_latch_halt_status(str(res.get("status") or "")) else 0


if __name__ == "__main__":
    raise SystemExit(main())