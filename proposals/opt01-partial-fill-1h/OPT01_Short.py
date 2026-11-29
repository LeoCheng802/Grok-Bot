#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OPT01 空單實盤候選：python OPT01_Short.py --live
實際 OKX REST 交易程式；--check 僅查詢，無參數只顯示使用方法。
預設 R1：單筆風險150 USDT、台北午夜日虧600 USDT、最多12個本策略活動標的、10x全倉。
訊號：RETEST24 + 已收4H收盤位置<=0.35；新訂單使用獨立OP01前綴，不接管舊R24訂單。
沿用原交易版的動態排除池、實盤滑價準備0.0005與最多約699根指標暖機；不等同286標的歷史模型。
交易所實際受理、排隊成交及部分成交附掛保護尚未透過帳戶驗證；本交付不代表實盤安全驗收通過。
只管理能由本機intent/ledger與交易所訂單交叉確認的本策略訂單。保留state檔，不可刪除來解除未知。
部分成交單自掛單建立滿一小時後，撤銷剩餘量並依原價補保護；不認領、撤改或平掉外部部位。
本檔與Long02各自記帳，不宣稱共用50,000本金／共同12槽／共同600日限已驗證。
v1.2：跨日基準缺失時，以近七日已全平、雙向全倉空單的完整帳單核對重建；不符合條件仍暫停。
當日基準獨立保存；自動補保護只限確認已撤單、身分及持倉核對通過的本策略部分成交單。
"""

import argparse
import base64
import datetime
import hashlib
import hmac
import json
import math
import os
import re
import sys
import time
import uuid
from urllib.parse import urlencode
from decimal import Decimal, ROUND_DOWN
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np

try:  # requests 僅實盤需要；離線測試以 mock client 注入
    import requests  # type: ignore
except Exception:  # pragma: no cover
    requests = None  # type: ignore

SCRIPT_VERSION = "OPT01-LIVE-CANDIDATE-1.3.6-UNKNOWN-HALT+1.3.5-ORDER-NOTICES-PORT-C11-NOTICE-WORKER"
RELEASE_STATUS = "實盤交易程式；已做隔離合成檢查，尚未帳戶實測"

# =====================================================================
# 1. 使用者切換區
# =====================================================================
PROFILE = "R1"
DEMO_TRADING = False
COUNT_EXTERNAL_SLOTS = False

STRATEGY_FAMILY = "OPT01"
PROFILES = {
    "R1": {"name": "OPT01-R1", "risk_per_trade": 150.0, "daily_loss_limit": 600.0,
           "max_slots": 12, "clord_prefix": "OP01R1"},
    "R2": {"name": "OPT01-R2", "risk_per_trade": 100.0, "daily_loss_limit": 400.0,
           "max_slots": 12, "clord_prefix": "OP01R2"},
}
MANAGED_PREFIXES: Tuple[str, ...] = tuple(p["clord_prefix"] for p in PROFILES.values())
FAMILY_MAX_SLOTS = 12   # 家族共用槽位上限（R1/R2 不可疊加為 24）

# 訊號口徑
SIGNAL_SPEC = "sim_50k_v3"          # "sim_50k_v3"（Q28/Q29 回測口徑）或 "signals_v2_legacy"（v1.0 口徑）
SIGNAL_SPECS = {
    "sim_50k_v3":        {"ema_period": 55, "entry_mult": 0.9995, "dist_min": 0.0,    "dist_max": 0.15,
                          "require_open_below": True,  "listing_check": "taipei_d1_60"},
    "signals_v2_legacy": {"ema_period": 60, "entry_mult": 1.0,    "dist_min": 0.0005, "dist_max": 0.10,
                          "require_open_below": False, "listing_check": "count_60"},
}
LEVERAGE = 10
LOOKBACK = 12
RSI_PERIOD = 14
RSI_LO = 20.0
RSI_HI = 40.0
SL_PCT = 0.05
TP_PCT = 0.05
TTL_HOURS = 24
PARTIAL_FILL_TIMEOUT_SECONDS = 3600  # 原掛單建立起算；僅適用已部分成交，完全未成交仍為24小時
ENABLE_PARTIAL_FILL_TIMEOUT = True
MIN_LISTING_DAYS = 60
INDICATOR_BARS = 600                 # 已收盤 4H 暖機根數（EMA55 殘差 ≈ (54/56)^540 ≈ 3e-9）

MAKER_FEE = 0.0002
TAKER_FEE = 0.0005
SLIP_MKT = 0.0005                    # 實盤保守停損滑價（回測為 0.0003）

DEFAULT_EXCLUDED_BASES = {
    "BTC", "ETH", "USDC", "USDT", "DAI", "TUSD", "FDUSD", "USDG", "PYUSD", "USDE", "USD1", "RLUSD",
    "XAU", "XAG", "XAUT", "PAXG",
    # 沿用來源交易程式的額外排除清單；與固定歷史母體不同
    "USDP", "EURC", "USTC", "BUSD",
}
EXCLUDED_BASES = set(DEFAULT_EXCLUDED_BASES)   # 執行時 ∪ --exclude-file
STABLE_GUARD_RANGE = 0.05                      # 名稱含 USD 未列名標的：30 日高低波幅 < 5%（=TP/SL 門檻）→ 隔離
STABLE_GUARD_DAYS = 30

BASE_URL = "https://www.okx.com"
TZ_TAIPEI = datetime.timezone(datetime.timedelta(hours=8))
SCRIPT_DIR = Path(__file__).resolve().parent
CONFIG_FILE = SCRIPT_DIR / "config.json"
STATE_FILE = SCRIPT_DIR / "opt01_live_state.json"
LOG_FILE = SCRIPT_DIR / "opt01_live.log"
CONSOLE_VERBOSE = False             # 預設僅顯示繁體中文摘要；--verbose 顯示詳細紀錄
# 機器層級家族鎖：即使 R1/R2 放在不同資料夾，同一台機器上也只允許一個 OPT01 程序執行一輪
import tempfile as _tempfile
LOCK_FILE = Path(_tempfile.gettempdir()) / "OPT01_live_family_v1.lock"

H4_MS = 14_400_000
DAY_MS = 86_400_000
H8_MS = 28_800_000
TTL_MS = TTL_HOURS * 3600 * 1000
PNL_MAX_PAGES = 50
LIST_MAX_PAGES = 20
# 51603 寬限不代表未受理；51603 不論經過多久都不得視為「確認未下單」（UNKNOWN-RECOVERY-01）
LEDGER_RETENTION_MS = 3 * DAY_MS
INTENT_RETENTION_MS = 3 * DAY_MS
INTENT_MAX_RESOLVED = 500
ORDERS_HISTORY_WINDOW_MS = 7 * DAY_MS      # orders-history 僅近 7 日；更早開倉無法核對 → 未知
MARGIN_BUFFER = 1.10
SKIP_SET_LEVERAGE = False
_STATE_READ_ONLY = False                   # --check：save_state() 不寫檔
CLORD_RE = re.compile(r"^OP01R[12]\d{14}[0-9a-f]{8}(TS)?$")
OPT01_MAX_CLOSE_POS = 0.35
ENTRY_WINDOW_MS = 15 * 60 * 1000
MANAGE_INTERVAL_SECONDS = 30

OCCUPANCY_ALGO_TYPES: Tuple[str, ...] = ("conditional", "oco", "trigger", "move_order_stop")
PROTECTION_ALGO_TYPES: Tuple[str, ...] = ("oco", "conditional")   # 附掛 TP/SL 成交後的型別；trigger/move_order_stop 不算保護

INTENT_PENDING = "PENDING_SUBMIT"
INTENT_UNKNOWN = "UNKNOWN_SUBMIT"
INTENT_ACKED = "ACKED"
INTENT_CONFIRMED = "CONFIRMED"
INTENT_REJECTED = "RESOLVED_REJECTED"
INTENT_CANCELED = "RESOLVED_CANCELED"
INTENT_NOT_PLACED = "RESOLVED_NOT_PLACED"     # 保留狀態標籤；不自動產生
INTENT_MANUAL = "RESOLVED_MANUAL_CLEARED"     # 人工核對後顯式解除
UNRESOLVED_INTENT = {INTENT_PENDING, INTENT_UNKNOWN}
LIVE_INTENT = {INTENT_PENDING, INTENT_UNKNOWN, INTENT_ACKED, INTENT_CONFIRMED}


class LockContention(RuntimeError):
    pass


# =====================================================================
# 2. 日誌 / 狀態（耐久原子寫入）/ 單例鎖
# =====================================================================
def now_taipei() -> datetime.datetime:
    return datetime.datetime.now(TZ_TAIPEI)


def now_ms() -> int:
    return int(time.time() * 1000)


def log(msg: str, force_console: bool = False) -> None:
    line = f"[{now_taipei().strftime('%Y-%m-%d %H:%M:%S CST')}] {msg}"
    if CONSOLE_VERBOSE or force_console:
        print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def _empty_state() -> Dict[str, Any]:
    return {
        "schema": "opt01-live-state-v1.0",
        "strategy_family": STRATEGY_FAMILY,
        "last_bar_ms": 0,
        "active_profile": None,
        "profile_history": [],      # [{ts_ms, from, to}]
        "managed_insts": {},        # instId -> 最新 ledger 摘要（相容 v1.0）
        "ledger": {},               # clOrdId -> {strategy_family, profile, owner_prefix, instId, created_ms, ..., status}
        "intents": {},              # clOrdId -> write-ahead intent
        "placed_bars": {},          # "{bar_ms}:{instId}" -> clOrdId
        "clord_seq": {},            # "{prefix}:{bar_ms}" -> 已用最大序號
        "partial_fill_actions": {}, # 撤餘單／補保護的耐久紀錄；未知送單不得重送
    }


def load_state() -> Dict[str, Any]:
    base = _empty_state()
    if STATE_FILE.exists():
        # 狀態檔損毀 ≠ 空狀態：拋例外讓呼叫端停手，不得以空白狀態續跑
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("strategy_family") != STRATEGY_FAMILY:
            raise RuntimeError("狀態檔策略不符或損毀；不可當空白狀態使用")
        for k, v in base.items():
            data.setdefault(k, v)
        return data
    return base


def save_state(state: Dict[str, Any]) -> None:
    """耐久原子寫入：寫 tmp → flush → fsync → os.replace → fsync 目錄（POSIX）。--dry-run 時不寫檔。"""
    if _STATE_READ_ONLY:
        return
    tmp = STATE_FILE.with_name(STATE_FILE.name + ".tmp")
    data = json.dumps(state, indent=2, ensure_ascii=False)
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, STATE_FILE)
    if os.name == "posix":
        try:
            dfd = os.open(str(STATE_FILE.parent), os.O_RDONLY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
        except Exception:
            pass


class SingleInstanceLock:
    """跨平台非阻塞單例鎖。取鎖失敗拋 LockContention。"""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.fh = None

    def __enter__(self):
        self.fh = open(self.path, "a+")
        try:
            if os.name == "nt":
                import msvcrt
                self.fh.seek(0)
                msvcrt.locking(self.fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (OSError, IOError) as e:
            self.fh.close()
            self.fh = None
            raise LockContention(f"另一個 OPT01 程序正持有鎖 {self.path}: {e}")
        try:
            self.fh.seek(0)
            self.fh.truncate()
            self.fh.write(f"pid={os.getpid()} ts_ms={now_ms()}\n")
            self.fh.flush()
        except Exception:
            pass
        return self

    def __exit__(self, *exc):
        if self.fh is not None:
            try:
                if os.name == "nt":
                    import msvcrt
                    self.fh.seek(0)
                    msvcrt.locking(self.fh.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self.fh.fileno(), fcntl.LOCK_UN)
            finally:
                self.fh.close()
                self.fh = None
        return False


def floor_step(val: float, step: float) -> str:
    if step <= 0:
        return f"{val:.8f}".rstrip("0").rstrip(".")
    d_val = Decimal(str(val))
    d_step = Decimal(str(step))
    q = (d_val / d_step).to_integral_value(rounding=ROUND_DOWN) * d_step
    return format(q.normalize(), "f")


def is_managed_clord(cl: Any) -> bool:
    """OPT01格式：profile前綴 + UTC年月日時分秒 + 隨機8位 + 可選TS。格式本身不代表所有權。"""
    return bool(CLORD_RE.match(str(cl or "")))


def is_similar_prefix_clord(cl: Any) -> bool:
    """OP01相似前綴只能作未知提示，不能作為訂單所有權。"""
    s = str(cl or "")
    return s.upper().startswith("OP01") and not is_managed_clord(s)


def prefix_profile(cl: str) -> Optional[str]:
    for k, p in PROFILES.items():
        if str(cl).startswith(p["clord_prefix"]):
            return k
    return None


def ok_item(res: Dict[str, Any]) -> bool:
    """單筆交易類回應：頂層 code=="0" 且 data[0].sCode=="0" 才算成功。"""
    if not isinstance(res, dict) or res.get("code") != "0":
        return False
    data = res.get("data") or []
    return bool(data) and str(data[0].get("sCode", "")) == "0"


# =====================================================================
# 3. OKX API
# =====================================================================
class OkxClient:
    def __init__(self, api_key: str = "", secret_key: str = "", passphrase: str = "", demo: bool = False, allow_trading: bool = False):
        self.allow_trading = bool(allow_trading)
        self.api_key, self.secret_key, self.passphrase, self.demo = api_key, secret_key, passphrase, demo
        self.session = requests.Session() if requests is not None else None
        if self.session is not None:
            self.session.headers.update({"User-Agent": "curl/8.0"})

    @property
    def has_auth(self) -> bool:
        return bool(self.api_key and self.secret_key and self.passphrase)

    def _iso_ts(self) -> str:
        return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"

    def public_get(self, path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        url = BASE_URL + path
        for attempt in range(3):
            try:
                r = self.session.get(url, params=params, timeout=15)
                r.raise_for_status()
                return r.json()
            except Exception as e:
                if attempt == 2:
                    return {"code": "error", "msg": str(e), "data": []}
                time.sleep(0.5 * (attempt + 1))
        return {"code": "error", "msg": "unknown", "data": []}

    def private_req(self, method: str, path: str, params: Optional[Dict[str, Any]] = None,
                    body_dict: Optional[Dict[str, Any]] = None, timeout: Any = 15) -> Dict[str, Any]:
        if not self.has_auth:
            return {"code": "no_auth", "msg": "config.json 未設定 API 憑證", "data": []}
        method = method.upper()
        if method != "GET" and not self.allow_trading:
            raise RuntimeError("唯讀模式禁止交易／帳戶寫入")
        req_path = path
        if method == "GET" and params:
            qs = urlencode({k: v for k, v in params.items() if v is not None})
            if qs:
                req_path = f"{path}?{qs}"
        body = json.dumps(body_dict, separators=(",", ":")) if (method == "POST" and body_dict is not None) else ""
        ts = self._iso_ts()
        sign = base64.b64encode(hmac.new(self.secret_key.encode(), f"{ts}{method}{req_path}{body}".encode(),
                                         hashlib.sha256).digest()).decode()
        headers = {"OK-ACCESS-KEY": self.api_key, "OK-ACCESS-SIGN": sign, "OK-ACCESS-TIMESTAMP": ts,
                   "OK-ACCESS-PASSPHRASE": self.passphrase, "Content-Type": "application/json"}
        if self.demo:
            headers["x-simulated-trading"] = "1"
        try:
            r = self.session.request(method, BASE_URL + req_path, headers=headers,
                                     data=body if method == "POST" else None, timeout=timeout)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            # 傳輸層錯誤 / 逾時：送單結果「未知」，呼叫端不得視為失敗或成功
            return {"code": "error", "msg": str(e), "data": [], "transport_error": True}


def load_config_credentials() -> Tuple[str, str, str]:
    if not CONFIG_FILE.exists():
        return "", "", ""
    cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8-sig"))
    api_key = cfg.get("API_KEY") or cfg.get("api_key") or cfg.get("apiKey") or ""
    secret = cfg.get("SECRET_KEY") or cfg.get("secret_key") or cfg.get("secretKey") or ""
    passphrase = cfg.get("PASSPHRASE") or cfg.get("passphrase") or ""
    return api_key.strip(), secret.strip(), passphrase.strip()


# =====================================================================
# 4. 指標（逐行對齊 sim_50k_v3.indicators / audit_v3_1_full.indicators）
# =====================================================================
def calc_indicators(closes: np.ndarray, ema_period: Optional[int] = None) -> Tuple[np.ndarray, np.ndarray]:
    ema_period = int(ema_period or SIGNAL_SPECS[SIGNAL_SPEC]["ema_period"])
    n = len(closes)
    ema = np.full(n, np.nan)
    rsi = np.full(n, np.nan)
    if n < ema_period:
        return ema, rsi
    k = 2.0 / (ema_period + 1.0)
    ema[ema_period - 1] = float(np.mean(closes[:ema_period]))
    for i in range(ema_period, n):
        ema[i] = closes[i] * k + ema[i - 1] * (1.0 - k)
    df = np.diff(closes)
    g = float(np.mean(np.maximum(df[:RSI_PERIOD], 0.0)))
    lo = float(np.mean(np.maximum(-df[:RSI_PERIOD], 0.0)))
    rsi[RSI_PERIOD] = 100.0 * g / (g + lo) if (g + lo) else 50.0
    for i in range(RSI_PERIOD, n - 1):
        d = df[i]
        g = (g * (RSI_PERIOD - 1.0) + (d if d > 0 else 0.0)) / RSI_PERIOD
        lo = (lo * (RSI_PERIOD - 1.0) + (-d if d < 0 else 0.0)) / RSI_PERIOD
        rsi[i + 1] = 100.0 * g / (g + lo) if (g + lo) else 50.0
    return ema, rsi


def align_tick_float(px: float, t: float) -> float:
    return math.floor(px / t) * t if t > 0 else px


def align_tick_str(px: float, t: float) -> str:
    """與回測 align_tick 相同的 tick 索引 n = floor(px/t)（含其浮點行為），再以 Decimal 輸出精確字串。"""
    if t <= 0:
        return floor_step(px, 0)
    n = math.floor(px / t)
    return format((Decimal(n) * Decimal(str(t))).normalize(), "f")


def evaluate_signal(closed_bars: List[List[Any]], cur_bar: List[Any], tick_sz: float,
                    d1_ts: Optional[Set[int]] = None, spec_name: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    純函式：給定由舊到新的已收盤 4H K 線（OKX 格式 [ts,o,h,l,c,...]）與當根（未收盤）K 線，
    依 SIGNAL_SPEC 計算是否產生 breakout_retest_short 掛單訊號。
    """
    sp = SIGNAL_SPECS[spec_name or SIGNAL_SPEC]
    ema_period = sp["ema_period"]
    if len(closed_bars) < max(ema_period, LOOKBACK + 1) + 1:
        return None
    bt = int(cur_bar[0])
    if int(closed_bars[-1][0]) != bt - H4_MS:
        return None
    if any(int(r[0]) != bt - (len(closed_bars) - i) * H4_MS or str(r[8]) != "1" for i, r in enumerate(closed_bars)):
        return None
    closes = np.array([float(x[4]) for x in closed_bars], dtype=float)
    lows = np.array([float(x[3]) for x in closed_bars], dtype=float)
    ema, rsi = calc_indicators(closes, ema_period)
    cp, ep, rp = float(closes[-1]), float(ema[-1]), float(rsi[-1])
    if not all(math.isfinite(x) for x in (cp, ep, rp, tick_sz)) or tick_sz <= 0:
        return None
    if cp >= ep or not (RSI_LO <= rp <= RSI_HI):
        return None
    if sp["listing_check"] == "taipei_d1_60":
        if d1_ts is None:
            return None
        dk = (bt + H8_MS) // DAY_MS * DAY_MS - H8_MS
        if not all((dk - d * DAY_MS) in d1_ts for d in range(1, MIN_LISTING_DAYS + 1)):
            return None
    else:
        if d1_ts is None or len(d1_ts) < MIN_LISTING_DAYS:
            return None
    h_prev, l_prev = float(closed_bars[-1][2]), float(closed_bars[-1][3])
    bar_range = h_prev - l_prev
    if not all(math.isfinite(x) for x in (h_prev, l_prev)) or bar_range <= 0:
        return None
    close_pos = (cp - l_prev) / bar_range
    if close_pos < 0 or close_pos > OPT01_MAX_CLOSE_POS:
        return None
    op = float(cur_bar[1])
    if not math.isfinite(op) or op <= 0:
        return None
    pl = float(np.min(lows[-(LOOKBACK + 1):-1]))
    if sp["require_open_below"]:
        if not (cp < pl and op < pl):
            return None
    elif cp >= pl:
        return None
    raw_px = pl * sp["entry_mult"]
    dist = (raw_px - op) / op
    if not (sp["dist_min"] <= dist <= sp["dist_max"]):
        return None
    px_str = align_tick_str(raw_px, tick_sz)
    entry_px = float(px_str)
    if entry_px <= 0:
        return None
    return {"sort_key": -rp, "bar_ms": bt, "entry_px": entry_px, "entry_px_str": px_str, "raw_px": raw_px,
            "close_prev": cp, "ema": ep, "rsi14": rp, "op": op, "pl": pl, "dist_pct": dist * 100.0,
            "signal_spec": spec_name or SIGNAL_SPEC, "candidate": "RETEST24_OPT_01_BEARISH_CLOSE_POS", "close_position": close_pos}


# =====================================================================
# 5. 標的池 / 分頁查詢 / 對帳 / 撤單 / 日虧
# =====================================================================
def fetch_universe(client) -> List[Dict[str, Any]]:
    res = client.public_get("/api/v5/public/instruments", {"instType": "SWAP"})
    if res.get("code") != "0":
        raise RuntimeError(f"取得 SWAP 標的失敗: {res}")
    out = []
    for item in res.get("data", []):
        if item.get("state") != "live" or item.get("settleCcy") != "USDT":
            continue
        if item.get("ctType") != "linear":
            continue
        if "instCategory" in item and str(item.get("instCategory")) != "1":
            continue
        inst_id = item["instId"]
        if inst_id.split("-")[0].upper() in EXCLUDED_BASES:
            continue
        out.append({"instId": inst_id, "ctVal": float(item["ctVal"]), "lotSz": float(item["lotSz"]),
                    "minSz": float(item["minSz"]), "tickSz": float(item["tickSz"]),
                    "ctMult": float(item.get("ctMult") or 1), "maxLmtSz": float(item.get("maxLmtSz") or 0)})
    return out


def load_exclude_file(path: Optional[str]) -> Set[str]:
    """--exclude-file：每行一個 base（# 註解），或 JSON 陣列；讀取失敗直接拋例外（fail-closed，不以空清單續跑）。"""
    if not path:
        return set()
    txt = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(txt)
        if isinstance(data, list):
            return {str(x).strip().upper() for x in data if str(x).strip()}
    except ValueError:
        pass
    out = set()
    for line in txt.splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            out.add(line.upper())
    return out


def stablecoin_guard(client, universe: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """名稱含 USD 且未列名之標的：近 30 根 1D 高低波幅 < STABLE_GUARD_RANGE 或資料不可得 → 隔離告警。"""
    kept: List[Dict[str, Any]] = []
    isolated: List[Dict[str, Any]] = []
    for u in universe:
        base = u["instId"].split("-")[0].upper()
        if "USD" not in base or base in EXCLUDED_BASES:
            kept.append(u)
            continue
        r = client.public_get("/api/v5/market/candles",
                              {"instId": u["instId"], "bar": "1Dutc", "limit": str(STABLE_GUARD_DAYS)})
        rows = r.get("data") or [] if r.get("code") == "0" else []
        try:
            hi = max(float(x[2]) for x in rows)
            lo = min(float(x[3]) for x in rows)
            rng = (hi - lo) / lo if lo > 0 else 0.0
        except (ValueError, IndexError, TypeError):
            rng = None
        if rng is None or rng < STABLE_GUARD_RANGE:
            isolated.append({"instId": u["instId"], "range_30d": rng})
            log(f"🚨 HALT_STABLECOIN_ANOMALY：{u['instId']} 疑似穩定幣（30 日波幅 {rng}）→ 隔離不交易，請確認後加入排除清單。")
        else:
            kept.append(u)
    return kept, isolated


def _paged_list(client, path: str, params: Dict[str, Any], cursor_key: str) -> Tuple[bool, List[Dict[str, Any]]]:
    """以 after=<最後一筆 id> 分頁，直到回傳 < 100 筆；任何一頁失敗 → (False, [])。"""
    rows: List[Dict[str, Any]] = []
    after: Optional[str] = None
    for _ in range(LIST_MAX_PAGES):
        p = dict(params)
        p["limit"] = "100"
        if after:
            p["after"] = after
        r = client.private_req("GET", path, p)
        if r.get("code") != "0":
            return False, []
        data = r.get("data", []) or []
        rows.extend(data)
        if len(data) < 100:
            return True, rows
        after = str(data[-1].get(cursor_key, ""))
        if not after:
            return False, []
    return False, []


def _ledger_entries_for(state: Dict[str, Any], inst: str) -> List[Dict[str, Any]]:
    out = []
    for cl, e in state.get("ledger", {}).items():
        if e.get("strategy_family") == STRATEGY_FAMILY and e.get("instId") == inst:
            out.append(e)
    for cl, it in state.get("intents", {}).items():
        if it.get("strategy_family") == STRATEGY_FAMILY and it.get("instId") == inst and it.get("status") in LIVE_INTENT:
            out.append(it)
    return out


def _position_is_ours(state: Dict[str, Any], p: Dict[str, Any]) -> Optional[bool]:
    """三態：True=本策略；False=非本策略；None=所有權未知（cTime 缺失/0 且同幣有家族紀錄）。"""
    inst = p.get("instId")
    pos_side = str(p.get("posSide", ""))
    pos_val = float(p.get("pos", "0") or "0")
    short = pos_side == "short" or (pos_side == "net" and pos_val < 0)
    if not short:
        return False
    try:
        c_time = int(p.get("cTime", "0") or "0")
    except (TypeError, ValueError):
        c_time = 0
    ents = _ledger_entries_for(state, inst)
    if c_time <= 0:
        return None                              # G-4：cTime 缺失/0 → 所有權未知，不認領
    for e in ents:
        created = int(e.get("created_ms", 0))
        # 與日虧歸因同一成交窗：委託建立後、逾時撤單（+60s 緩衝）前開倉者才算本策略持倉
        if created - 5000 <= c_time <= created + TTL_MS + 60_000:
            return True
    return False


def owns_order(state: Dict[str, Any], order: Dict[str, Any]) -> bool:
    cl = str(order.get("clOrdId") or "")
    if not is_managed_clord(cl) or cl.endswith("TS"):
        return False
    for e in (state.get("ledger", {}).get(cl), state.get("intents", {}).get(cl)):
        if e and e.get("strategy_family") == STRATEGY_FAMILY and e.get("instId") == order.get("instId"):
            if str(e.get("ordId") or "") and str(e["ordId"]) == str(order.get("ordId") or ""):
                return True
    return False


def owns_algo(state: Dict[str, Any], algo: Dict[str, Any], algo_cl: Any) -> bool:
    cl = str(algo_cl or "")
    if not is_managed_clord(cl) or not cl.endswith("TS"):
        return False
    parent = cl[:-2]
    for e in (state.get("ledger", {}).get(parent), state.get("intents", {}).get(parent)):
        if e and e.get("strategy_family") == STRATEGY_FAMILY and e.get("instId") == algo.get("instId") and e.get("ordId"):
            return True
    return False


def confirm_live_position_ownership(client, state: Dict[str, Any], position: Dict[str, Any]):
    inst = str(position.get("instId") or "")
    ctime = int(position.get("cTime") or 0)
    known = {str(e.get("clOrdId")): e for e in _ledger_entries_for(state, inst)
             if int(e.get("created_ms") or 0)-5000 <= ctime <= int(e.get("created_ms") or 0)+TTL_MS+60_000}
    own_size = 0.0
    own_ord = set()
    for cl, e in known.items():
        if not is_managed_clord(cl) or not e.get("ordId"):
            continue
        res = client.private_req("GET", "/api/v5/trade/order", {"instId": inst, "ordId": e["ordId"]})
        rows = res.get("data") or []
        if res.get("code") != "0" or not rows:
            return False, "own_order_unavailable"
        o = rows[0]
        if not owns_order(state,o) or not _is_short_open(o):
            return False, "own_order_identity_mismatch"
        filled = _f(o.get("accFillSz"))
        if filled is None or filled < 0:
            return False, "fill_size_unknown"
        _telegram_order(o)
        own_size += filled
        own_ord.add(str(o["ordId"]))
    size = _f(position.get("pos"))
    if size is None or own_size <= 0 or abs(size) > own_size + 1e-9:
        return False, "position_exceeds_known_fills"
    if now_ms() - ctime > ORDERS_HISTORY_WINDOW_MS:
        return False, "ownership_history_too_old"
    ok, hist = _orders_history(client,inst,{})
    if not ok:
        return False, "foreign_fill_history_unknown"
    for o in hist:
        if _is_short_open(o) and (_f(o.get("accFillSz")) or 0) > 0 and _fill_ts(o) >= ctime-5000:
            if str(o.get("ordId")) not in own_ord:
                return False, "mixed_position_external_fill"
    return True, "exact_own_order_fills"


def reconcile_account(client, state: Dict[str, Any]) -> Dict[str, Any]:
    """
    全帳對帳（持倉 + 一般掛單 + 條件/OCO/觸發/移動止損 algo 單，皆分頁）。
    回傳 {ok, occupied, active_insts, active_slots, family_pending}。
    active_insts = 家族持倉 instId ∪ 家族掛單 instId ∪ 未決意圖 instId（唯一實體計 1 槽）。
    """
    pos_res = client.private_req("GET", "/api/v5/account/positions", {"instType": "SWAP"})
    if pos_res.get("code") != "0":
        log(f"⚠️ 對帳失敗 (positions): {pos_res.get('code')} {pos_res.get('msg')}")
        return {"ok": False}
    ok_o, orders = _paged_list(client, "/api/v5/trade/orders-pending", {"instType": "SWAP"}, "ordId")
    if not ok_o:
        log("⚠️ 對帳失敗 (orders-pending)")
        return {"ok": False}
    algos: List[Dict[str, Any]] = []
    for ot in OCCUPANCY_ALGO_TYPES:
        ok_a, rows = _paged_list(client, "/api/v5/trade/orders-algo-pending",
                                 {"instType": "SWAP", "ordType": ot}, "algoId")
        if not ok_a:
            log(f"⚠️ 對帳失敗 (algo-{ot})；任何 algo 型別查詢失敗皆保守停開新倉")
            return {"ok": False, "failed": f"algo-{ot}"}
        for r_ in rows:
            r_ = dict(r_)
            r_["_queried_ordType"] = ot
            algos.append(r_)

    occupied: Set[str] = set()
    fam_pos: Set[str] = set()
    all_pos: Set[str] = set()
    ownership_unknown: List[Dict[str, Any]] = []
    unknown_pos_insts: Set[str] = set()
    positions = pos_res.get("data", []) or []
    for p in positions:
        if abs(float(p.get("pos", "0") or "0")) > 0:
            occupied.add(p["instId"])
            all_pos.add(p["instId"])
            own = _position_is_ours(state, p)
            if own is True:
                verified, reason = confirm_live_position_ownership(client, state, p)
                if verified:
                    fam_pos.add(p["instId"])
                else:
                    unknown_pos_insts.add(p["instId"])
                    ownership_unknown.append({"kind": "position", "instId": p["instId"], "reason": reason})
            elif own is None:
                unknown_pos_insts.add(p["instId"])
                ownership_unknown.append({"kind": "position", "instId": p["instId"], "reason": "cTime_missing",
                                          "posId": p.get("posId")})

    fam_pending: List[Dict[str, Any]] = []
    fam_pend_insts: Set[str] = set()
    all_pend: Set[str] = set()
    for o in orders:
        occupied.add(o["instId"])
        all_pend.add(o["instId"])
        cl = o.get("clOrdId")
        if owns_order(state, o):
            if _is_short_open(o):
                _telegram_order(o)
            fam_pending.append(o)
            fam_pend_insts.add(o["instId"])
        elif is_managed_clord(cl) or is_similar_prefix_clord(cl):
            ownership_unknown.append({"kind": "order", "instId": o["instId"], "clOrdId": cl,
                                      "reason": "similar_prefix"})
    fam_algo_insts: Set[str] = set()
    for a in algos:
        if a.get("instId"):
            occupied.add(a["instId"])
            ids = (a.get("algoClOrdId"), a.get("attachAlgoClOrdId"))
            # 成交後附掛 TP/SL 會轉為 algoClOrdId = <clOrdId>TS 的獨立 algo 單 → 嚴格格式才是所有權證據
            if any(owns_algo(state, a, x) for x in ids):
                fam_algo_insts.add(a["instId"])
            elif any(is_managed_clord(x) or is_similar_prefix_clord(x) for x in ids):
                ownership_unknown.append({"kind": "algo", "instId": a["instId"],
                                          "clOrdId": next(x for x in ids if is_managed_clord(x) or is_similar_prefix_clord(x)),
                                          "reason": "similar_prefix"})
    if ownership_unknown:
        log(f"🚨 HALT_OWNERSHIP_UNKNOWN：{ownership_unknown}；只列占用、不認領、不操作，停開新倉。")

    intent_insts = {it["instId"] for it in state.get("intents", {}).values()
                    if it.get("status") in UNRESOLVED_INTENT}
    occupied |= intent_insts

    active_insts = fam_pos | fam_pend_insts | intent_insts
    active_slots = len(all_pos | all_pend | intent_insts) if COUNT_EXTERNAL_SLOTS else len(active_insts)

    # 更新 ledger / managed_insts 狀態（只標記，不刪除，日虧歸因需要歷史）
    t = now_ms()
    for cl, e in state.get("ledger", {}).items():
        inst = e.get("instId")
        e["live"] = inst in active_insts
        if e["live"]:
            e["last_seen_ms"] = t
    state["managed_insts"] = {}
    for cl, e in state.get("ledger", {}).items():
        if e.get("live"):
            prev = state["managed_insts"].get(e["instId"])
            if prev is None or e.get("created_ms", 0) >= prev.get("created_ms", 0):
                state["managed_insts"][e["instId"]] = {k: e.get(k) for k in
                                                      ("clOrdId", "ordId", "profile", "owner_prefix",
                                                       "strategy_family", "created_ms", "bar_ms")}
    # Minor①：依最後在場時間（last_seen_ms，無則 created_ms）清理
    for cl in [cl for cl, e in state.get("ledger", {}).items()
               if not e.get("live") and
               t - int(e.get("last_seen_ms") or e.get("created_ms") or t) > LEDGER_RETENTION_MS]:
        del state["ledger"][cl]
    _prune_intents(state, t, active_insts)

    return {"ok": True, "occupied": occupied, "active_insts": active_insts, "active_slots": active_slots,
            "family_pending": fam_pending, "orders": orders, "algos": algos, "positions": positions,
            "family_positions": sorted(fam_pos), "ownership_unknown": ownership_unknown}


def _prune_intents(state: Dict[str, Any], t: int, active_insts: Set[str]) -> None:
    """保留：未結案（PENDING/UNKNOWN）、當日（台北）建立/結案、仍在場者；其餘超過保留期清除，並設數量上限。"""
    day0 = int(now_taipei().replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)
    ints = state.get("intents", {})

    def ts(it: Dict[str, Any]) -> int:
        return int(max(int(it.get("resolved_ms") or 0), int(it.get("last_seen_ms") or 0),
                       int(it.get("created_ms") or 0)))

    def keep(cl: str, it: Dict[str, Any]) -> bool:
        if it.get("status") in UNRESOLVED_INTENT or it.get("protection_unverified"):
            return True
        if ts(it) >= day0:
            return True
        if it.get("instId") in active_insts and it.get("status") in LIVE_INTENT:
            return True
        return False

    removable = [cl for cl, it in ints.items() if not keep(cl, it)]
    expired = [cl for cl in removable if t - ts(ints[cl]) > INTENT_RETENTION_MS]
    for cl in expired:
        del ints[cl]
    rest = sorted([cl for cl in removable if cl in ints], key=lambda c: ts(ints[c]))
    while len(rest) > INTENT_MAX_RESOLVED:
        del ints[rest.pop(0)]


def _partial_decimal(value: Any) -> Decimal:
    if value is None or value == "" or isinstance(value, bool):
        raise ValueError("missing_number")
    d = Decimal(str(value))
    if not d.is_finite():
        raise ValueError("invalid_number")
    return d


def _partial_original_plan(state: Dict[str, Any], cl: str) -> Dict[str, Any]:
    entries = [e for e in (state.get("ledger", {}).get(cl), state.get("intents", {}).get(cl)) if e]
    if not entries or not is_managed_clord(cl) or cl.endswith("TS"):
        raise ValueError("original_plan_missing")
    fields = ("instId", "ordId", "px", "sz", "tp_px", "sl_px")
    first = entries[0]
    for e in entries:
        if e.get("strategy_family") != STRATEGY_FAMILY or e.get("clOrdId") != cl:
            raise ValueError("original_plan_identity_mismatch")
        if any(str(e.get(k)) != str(first.get(k)) for k in fields):
            raise ValueError("original_plan_conflict")
    if not first.get("instId") or not first.get("ordId"):
        raise ValueError("original_plan_identity_missing")
    tp, px, sl, sz = (_partial_decimal(first.get(k)) for k in ("tp_px", "px", "sl_px", "sz"))
    if not 0 < tp < px < sl or sz <= 0:
        raise ValueError("original_plan_price_invalid")
    return dict(first)


def _partial_read_order(client, state: Dict[str, Any], plan: Dict[str, Any]) -> Dict[str, Any]:
    res = client.private_req("GET", "/api/v5/trade/order", {"instId": plan["instId"], "ordId": plan["ordId"]})
    data = res.get("data") or []
    if str(res.get("code")) != "0" or len(data) != 1:
        raise ValueError("parent_order_unavailable")
    o = data[0]
    if (str(o.get("ordId")) != str(plan["ordId"]) or o.get("clOrdId") != plan["clOrdId"] or
            o.get("instId") != plan["instId"] or not owns_order(state, o) or not _is_short_open(o) or
            o.get("tdMode") != "cross" or o.get("ordType") not in ("post_only", "limit") or
            _partial_decimal(o.get("px")) != _partial_decimal(plan["px"]) or
            _partial_decimal(o.get("sz")) != _partial_decimal(plan["sz"])):
        raise ValueError("parent_order_identity_mismatch")
    filled, total = _partial_decimal(o.get("accFillSz")), _partial_decimal(o.get("sz"))
    if not 0 <= filled <= total or total <= 0:
        raise ValueError("parent_fill_unknown")
    return o


def _partial_position(rec: Dict[str, Any], plan: Dict[str, Any], order: Dict[str, Any],
                      job: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    inst = plan["instId"]
    if not rec.get("ok") or any(x.get("instId") == inst for x in rec.get("ownership_unknown") or []):
        raise ValueError("position_ownership_unverified")
    rows = []
    for p in rec.get("positions") or []:
        if p.get("instId") != inst:
            continue
        n = _partial_decimal(p.get("pos"))
        if n != 0 and (p.get("posSide") == "short" or (p.get("posSide") == "net" and n < 0)):
            rows.append(p)
    if not rows:
        return None
    if len(rows) != 1 or inst not in (rec.get("family_positions") or []):
        raise ValueError("position_ownership_unverified")
    p = rows[0]
    if p.get("mgnMode") != "cross" or p.get("posSide") != order.get("posSide") or not p.get("posId"):
        raise ValueError("position_mode_unverified")
    ctime = int(_partial_decimal(p.get("cTime")))
    order_start = int(_partial_decimal(order.get("cTime")))
    order_stop = int(_partial_decimal(order.get("uTime")))
    if not order_start - 5000 <= ctime <= order_stop:
        raise ValueError("position_episode_mismatch")
    pos_key = f"{p['posId']}|{ctime}|{p['posSide']}"
    if job.get("position_key") and job["position_key"] != pos_key:
        raise ValueError("position_episode_mismatch")
    size = abs(_partial_decimal(p["pos"]))
    if size > _partial_decimal(order.get("accFillSz")):
        raise ValueError("position_exceeds_parent_fill")
    if any(o.get("instId") == inst and o.get("side", "sell") == "sell"
           for o in rec.get("orders", rec.get("family_pending")) or []):
        raise ValueError("entry_order_still_pending")
    job["position_key"] = pos_key
    return p


def _partial_matching_protection(rec: Dict[str, Any], plan: Dict[str, Any], position: Dict[str, Any]) -> bool:
    expected_id = plan["clOrdId"] + "TS"
    required = abs(_partial_decimal(position["pos"]))
    cover = {"tp": Decimal("0"), "sl": Decimal("0")}
    seen = set()
    for a in rec.get("algos") or []:
        if (a.get("algoClOrdId") or a.get("attachAlgoClOrdId")) != expected_id:
            continue
        try:
            kind = a.get("ordType") or a.get("_queried_ordType")
            if (a.get("instId") != plan["instId"] or a.get("state") != "live" or
                    kind not in ("oco", "conditional") or a.get("side") != "buy" or a.get("tdMode") != "cross" or
                    a.get("posSide") != position["posSide"] or
                    (position["posSide"] == "net" and str(a.get("reduceOnly")).lower() != "true")):
                continue
            identity = a.get("algoId") or (expected_id, kind, a.get("tpTriggerPx"), a.get("slTriggerPx"))
            if identity in seen:
                continue
            seen.add(identity)
            qty = required if str(a.get("closeFraction")) == "1" else _partial_decimal(a.get("sz"))
            if qty <= 0:
                continue
            for leg in ("tp", "sl"):
                # OKX 單向 conditional 同時帶 TP/SL 時只執行 SL；不能將 TP 當有效保護。
                if leg == "tp" and kind == "conditional" and position["posSide"] == "net" and _px_set(a.get("slTriggerPx")):
                    continue
                if (_px_set(a.get(leg + "TriggerPx")) and
                        _partial_decimal(a[leg + "TriggerPx"]) == _partial_decimal(plan[leg + "_px"]) and
                        str(a.get(leg + "OrdPx")) == "-1" and a.get(leg + "TriggerPxType", "last") == "last"):
                    cover[leg] += qty
        except (ValueError, TypeError, ArithmeticError):
            continue
    return cover["tp"] >= required and cover["sl"] >= required


def manage_partial_fill_timeout(client, state: Dict[str, Any], rec: Dict[str, Any], dry_run: bool) -> Dict[str, Any]:
    """先確認撤餘單終態，再以現有持倉張數補原價 OCO；任何保護送單嘗試皆先耐久記錄。

    不重新計算價格、不追單、不自動平倉、不接管外部保護。API 逾時後只查單，絕不盲目重送。
    即使今日損益未知仍可處理已驗明的本策略部位；新開倉繼續受原風控管制。
    """
    out = {"halt": False, "items": [], "cancel_confirmed": 0, "protection_verified": 0, "dry_run": 0}
    if not ENABLE_PARTIAL_FILL_TIMEOUT:
        return out
    stored = state.get("partial_fill_actions") or {}
    candidates = {str(o.get("clOrdId")) for o in (rec.get("family_pending") or [])
                  if owns_order(state, o) and o.get("state") == "partially_filled"}
    candidates |= {cl for cl, e in state.get("ledger", {}).items() if e.get("protection_unverified")}
    candidates |= {cl for cl, j in stored.items() if j.get("status") not in ("PROTECTED", "POSITION_CLOSED")}
    for cl in sorted(candidates):
        if stored.get(cl, {}).get("status") in ("PROTECTED", "POSITION_CLOSED"):
            continue
        job = dict(stored.get(cl) or {})
        item = {"instId": job.get("instId", ""), "clOrdId": cl}

        def persist() -> None:
            if not dry_run and job.get("order_created_ms"):
                state.setdefault("partial_fill_actions", {})[cl] = dict(job)
                save_state(state)

        def stop(reason: str) -> None:
            out["halt"] = True
            item.update(status="WAIT", reason=reason)
            job["last_error"] = reason
            persist()

        try:
            plan = _partial_original_plan(state, cl)
            item["instId"] = plan["instId"]
            job.setdefault("instId", plan["instId"])
            job.setdefault("ordId", str(plan["ordId"]))
            job.setdefault("clOrdId", cl)
            if job["instId"] != plan["instId"] or job["ordId"] != str(plan["ordId"]):
                raise ValueError("action_identity_mismatch")
            order = _partial_read_order(client, state, plan)
            created = int(_partial_decimal(order.get("cTime")))
            filled = _partial_decimal(order.get("accFillSz"))
            total = _partial_decimal(order.get("sz"))
            if not stored.get(cl):
                if (created <= 0 or now_ms() - created < PARTIAL_FILL_TIMEOUT_SECONDS * 1000 or
                        not 0 < filled < total or order.get("state") not in ("partially_filled", "canceled", "mmp_canceled")):
                    continue
                job.update(status="CANCEL_PENDING", created_ms=now_ms(), order_created_ms=created,
                           tp_px=plan["tp_px"], sl_px=plan["sl_px"], protection_clord=cl + "TS")
            if (str(job.get("tp_px")) != str(plan["tp_px"]) or str(job.get("sl_px")) != str(plan["sl_px"]) or
                    job.get("protection_clord") != cl + "TS"):
                raise ValueError("action_plan_mismatch")
            if dry_run:
                item.update(status="WOULD_REPAIR", tp_px=plan["tp_px"], sl_px=plan["sl_px"], filled=str(filled),
                            remaining=str(total-filled))
                out["dry_run"] += 1
                out["items"].append(item)
                continue
            persist()                              # 撤單之前保存；重啟後仍能接續已撤的部分成交單
            if order.get("state") in ("live", "partially_filled"):
                job.update(status="CANCEL_REQUESTED", cancel_requested_ms=now_ms())
                persist()
                _telegram_order_event('observe_order', order, reason='部分成交超過一小時，撤回餘單', cancel_started=True)
                response = client.private_req("POST", "/api/v5/trade/cancel-order",
                                              body_dict={"instId": plan["instId"], "ordId": plan["ordId"]})
                _telegram_order_event('cancel_reply', order, ok_item(response) and
                                      str((response.get('data') or [{}])[0].get('ordId') or '') == str(order['ordId']))
                job["cancel_response"] = response
                persist()
                # ACK、拒絕或逾時都不代表最終狀態；必須再次查原訂單。
                for attempt in range(3):
                    order = _partial_read_order(client, state, plan)
                    if order.get("state") in ("canceled", "mmp_canceled", "filled"):
                        break
                    if attempt < 2:
                        time.sleep(0.2)
            if order.get("state") not in ("canceled", "mmp_canceled", "filled"):
                stop("cancel_not_final")
                out["items"].append(item)
                continue
            _telegram_order(order)
            filled = _partial_decimal(order.get("accFillSz"))
            job["final_order_state"] = order["state"]
            job["final_filled"] = str(filled)
            job["cancel_confirmed_ms"] = now_ms()
            persist()
            if order["state"] != "filled":
                out["cancel_confirmed"] += 1
            current = reconcile_account(client, state)
            position = _partial_position(current, plan, order, job)
            if position is None:
                job["status"] = "POSITION_CLOSED"
                item["status"] = "POSITION_CLOSED"
                persist()
                out["items"].append(item)
                continue
            if _partial_matching_protection(current, plan, position):
                job["status"] = "PROTECTED"
                item.update(status="PROTECTED", filled=str(abs(_partial_decimal(position["pos"]))),
                            tp_px=plan["tp_px"], sl_px=plan["sl_px"])
                out["protection_verified"] += 1
                persist()
                out["items"].append(item)
                continue
            # 撤單競態變成全部成交：只等待原附掛保護，避免另外再掛一組。
            if order["state"] == "filled" or filled == total:
                job["status"] = "FILLED_WAIT_PROTECTION"
                stop("filled_wait_original_protection")
                out["items"].append(item)
                continue
            if job.get("protection_attempt_ms"):
                # 包括持久化後、送出前當機的情況：未知時只查，不假定先前沒送出。
                query = {"algoId": job["algoId"]} if job.get("algoId") else {"algoClOrdId": cl + "TS"}
                job["last_algo_query"] = client.private_req("GET", "/api/v5/trade/order-algo", query)
                stop("protection_submission_unverified")
                out["items"].append(item)
                continue
            # 任何既存同側平倉條件單，皆先停止補單，避免與手動單或延後出現的附掛單重複。
            existing = [a for a in current.get("algos") or [] if a.get("instId") == plan["instId"] and
                        a.get("side") == "buy" and a.get("posSide", "net") == position["posSide"]]
            if existing:
                stop("existing_protection_requires_review")
                out["items"].append(item)
                continue
            ticker = client.public_get("/api/v5/market/ticker", {"instId": plan["instId"]})
            ticks = ticker.get("data") or []
            if (str(ticker.get("code")) != "0" or len(ticks) != 1 or ticks[0].get("instId") != plan["instId"] or
                    abs(now_ms() - int(_partial_decimal(ticks[0].get("ts")))) > 60000):
                raise ValueError("latest_price_unverified")
            last = _partial_decimal(ticks[0].get("last"))
            if not _partial_decimal(plan["tp_px"]) < last < _partial_decimal(plan["sl_px"]):
                stop("original_trigger_already_crossed")
                out["items"].append(item)
                continue
            size = format(abs(_partial_decimal(position["pos"])), "f")
            payload = {"instId": plan["instId"], "tdMode": "cross", "side": "buy", "posSide": position["posSide"],
                       "ordType": "oco", "sz": size, "reduceOnly": True, "cxlOnClosePos": True,
                       "algoClOrdId": cl + "TS", "tpTriggerPx": str(plan["tp_px"]), "tpOrdPx": "-1",
                       "tpTriggerPxType": "last", "slTriggerPx": str(plan["sl_px"]), "slOrdPx": "-1", "slTriggerPxType": "last"}
            job.update(status="PROTECTION_SUBMITTING", protection_attempt_ms=now_ms(), protection_payload=payload)
            persist()                              # 必須先保存，再送出；任何後續例外都不得重送
            response = client.private_req("POST", "/api/v5/trade/order-algo", body_dict=payload)
            job["protection_response"] = response
            data = response.get("data") or []
            if ok_item(response) and data[0].get("algoId") and data[0].get("algoClOrdId", cl + "TS") == cl + "TS":
                job.update(status="PROTECTION_ACKED", algoId=str(data[0]["algoId"]))
            else:
                job["status"] = "PROTECTION_UNKNOWN_OR_REJECTED"
            persist()
            # 只將實際重新查到且覆蓋目前持倉的 OCO 標為完成，不能以 ACK 直接解除風控。
            fresh = reconcile_account(client, state)
            fresh_pos = _partial_position(fresh, plan, order, job)
            if fresh_pos is None:
                job["status"] = "POSITION_CLOSED"
                item["status"] = "POSITION_CLOSED"
            elif _partial_matching_protection(fresh, plan, fresh_pos):
                job["status"] = "PROTECTED"
                item.update(status="PROTECTED", filled=str(abs(_partial_decimal(fresh_pos["pos"]))),
                            tp_px=plan["tp_px"], sl_px=plan["sl_px"])
                out["protection_verified"] += 1
            else:
                stop("protection_submission_unverified")
            persist()
        except (ValueError, TypeError, ArithmeticError) as exc:
            stop(str(exc))
        out["items"].append(item)
    return out


def cancel_expired_family_orders(client, family_pending: List[Dict[str, Any]], dry_run: bool,
                                 state: Dict[str, Any]) -> Dict[str, Any]:
    """撤銷所有 OPT01 家族（不分 R1/R2）逾時掛單。回傳統計；絕不回傳可用於扣槽的數字。"""
    t = now_ms()
    stats = {"attempted": 0, "confirmed": 0, "failed": 0, "dry_run": 0, "items": []}
    for o in family_pending:
        if not owns_order(state, o):
            continue
        c_time = int(o.get("cTime", "0") or "0")
        if not (c_time > 0 and (t - c_time) >= TTL_MS):
            continue
        inst, ord_id, cl = o["instId"], o.get("ordId", ""), o.get("clOrdId", "")
        if dry_run:
            log(f"[DRY-RUN] 家族掛單逾時 {TTL_HOURS}h，模擬撤單: {inst} {cl}")
            stats["dry_run"] += 1
            continue
        stats["attempted"] += 1
        _telegram_order_event('observe_order', o, reason='掛單超過原有效期限', cancel_started=True)
        res = client.private_req("POST", "/api/v5/trade/cancel-order", body_dict={"instId": inst, "ordId": ord_id})
        good = ok_item(res)
        _telegram_order_event('cancel_reply', o, good and str((res.get('data') or [{}])[0].get('ordId') or '') == str(ord_id))
        stats["items"].append({"instId": inst, "clOrdId": cl, "ok": good,
                               "code": res.get("code"),
                               "sCode": (res.get("data") or [{}])[0].get("sCode") if res.get("data") else None})
        if good:
            stats["confirmed"] += 1
            log(f"🧹 逾時撤單成功 ({TTL_HOURS}h, {prefix_profile(cl)}): {inst} {cl}")
            e = state.get("ledger", {}).get(cl)
            if e is not None:
                e["cancel_ack_ms"] = t
                save_state(state)
        else:
            stats["failed"] += 1
            log(f"⚠️ 逾時撤單失敗（code/sCode 非 0）: {inst} {cl} -> {res}")
    return stats


def cancel_family_entries_on_daily_halt(client, family_pending: List[Dict[str, Any]], dry_run: bool,
                                        state: Dict[str, Any]) -> Dict[str, Any]:
    """
    CHECKLIST-D：日虧停機時撤回 OPT01 全家族（R1/R2）未成交進場掛單。
    - 只處理 orders-pending 中 clOrdId 為家族前綴的一般委託；algo（TP/SL、外部條件單、移動止損）一律不碰。
    - 不平倉、不碰外部（非 OPT01）委託。
    - 每筆檢查 code 與 sCode；失敗不假裝成功、不刪紀錄。
    - dry_run：只列擬撤清單，不送撤單。
    """
    t = now_ms()
    stats: Dict[str, Any] = {"dry_run": dry_run, "would_cancel": [], "attempted": 0, "confirmed": 0,
                             "failed": 0, "items": []}
    for o in family_pending:
        cl = str(o.get("clOrdId", ""))
        if not owns_order(state, o) or o.get("state", "live") not in ("live", "partially_filled"):
            continue
        inst, ord_id = o["instId"], o.get("ordId", "")
        if dry_run:
            stats["would_cancel"].append({"instId": inst, "clOrdId": cl, "ordId": ord_id})
            log(f"[DRY-RUN] 日虧停機擬撤家族進場掛單: {inst} {cl}")
            continue
        stats["attempted"] += 1
        _telegram_order_event('observe_order', o, reason='觸及當日虧損限制，撤回進場掛單', cancel_started=True)
        res = client.private_req("POST", "/api/v5/trade/cancel-order", body_dict={"instId": inst, "ordId": ord_id})
        good = ok_item(res)
        _telegram_order_event('cancel_reply', o, good and str((res.get('data') or [{}])[0].get('ordId') or '') == str(ord_id))
        s_code = (res.get("data") or [{}])[0].get("sCode") if res.get("data") else None
        item = {"instId": inst, "clOrdId": cl, "ok": good, "code": res.get("code"), "sCode": s_code,
                "accFillSz_before": o.get("accFillSz")}
        stats["items"].append(item)
        ents = [e for e in (state.get("ledger", {}).get(cl), state.get("intents", {}).get(cl)) if e is not None]
        if good:
            stats["confirmed"] += 1
            filled = float(o.get("accFillSz", "0") or "0")
            for e in ents:
                e["cancel_ack_ms"] = t
                e["cancel_reason"] = "DAILY_LOSS_HALT"
                # 撤單ACK非最終狀態；不以撤前accFillSz清除意圖。下一輪查單確認終態。
                if filled <= 0:
                    e["status"] = INTENT_UNKNOWN
                # 已部分成交：保留原狀態，持倉仍受家族槽位 / TP/SL 檢核管理
            log(f"🧹 日虧停機撤單成功 ({prefix_profile(cl)}): {inst} {cl}")
        else:
            stats["failed"] += 1
            for e in ents:
                e["cancel_failed_ms"] = t
                e["cancel_failed_reason"] = f"DAILY_LOSS_HALT code={res.get('code')} sCode={s_code}"
            log(f"⚠️ 日虧停機撤單失敗（不視為成功、保留紀錄）: {inst} {cl} -> {res}")
        save_state(state)                                   # 每筆轉換立即持久化
    return stats


def _row_short(r: Dict[str, Any]) -> bool:
    side = str(r.get("posSide", ""))
    return side == "short" or (side == "net" and str(r.get("direction", "")) == "short")


def _f(v: Any) -> Optional[float]:
    try:
        if v in (None, ""):
            return None
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def _orders_history(client, inst: str, cache: Dict[str, Any]) -> Tuple[bool, List[Dict[str, Any]]]:
    if inst not in cache:
        cache[inst] = _paged_list(client, "/api/v5/trade/orders-history", {"instType": "SWAP", "instId": inst},
                                  "ordId")
    return cache[inst]


def _is_short_open(o: Dict[str, Any]) -> bool:
    ps = str(o.get("posSide", "net"))
    return str(o.get("side", "")) == "sell" and ps in ("short", "net", "")


def _fill_ts(o: Dict[str, Any]) -> int:
    for k in ("fillTime", "uTime", "cTime"):
        v = _f(o.get(k))
        if v:
            return int(v)
    return 0


def _created_ms(e: Dict[str, Any]) -> int:
    """帳本／意圖建立時間；缺失、非數字、<=0 一律回 0（視為未知，不得當成可靠時間）。"""
    v = _f(e.get("created_ms"))
    return int(v) if v is not None and v > 0 else 0


def _order_time_span(o: Dict[str, Any]) -> Optional[Tuple[int, int]]:
    """已成交委託「可能有成交」的時間區間 = [cTime, max(fillTime, uTime, cTime)]。

    只讀 cTime／fillTime／uTime 三欄，不假設存在逐筆成交陣列，也不假設首筆成交時間欄位。
    cTime 缺失，或 fillTime 與 uTime 皆缺失 → None（未知，呼叫端必須保守處理）。
    成交落在此三欄時間戳之外的情形，離線無法排除（待來源證據）。
    """
    c = _f(o.get("cTime"))
    later = [x for x in (_f(o.get("fillTime")), _f(o.get("uTime")), c) if x is not None and x > 0]
    if c is None or c <= 0 or len([k for k in ("fillTime", "uTime") if (_f(o.get(k)) or 0) > 0]) == 0:
        return None
    return int(c), int(max(later))


def _span_vs_window(o: Dict[str, Any], lo: int, hi: int) -> str:
    """回傳 'unknown'（時間缺失）、'outside'（整段在 [lo,hi] 外）、'inside'（整段在內）、'straddle'（部分重疊／跨界）。"""
    span = _order_time_span(o)
    if span is None:
        return "unknown"
    a, b = span
    if b < lo or a > hi:
        return "outside"
    if lo <= a and b <= hi:
        return "inside"
    return "straddle"


def _row_size(rows: List[Dict[str, Any]]) -> Optional[float]:
    vals = [x for r in rows for x in (_f(r.get("openMaxPos")), _f(r.get("closeTotalPos"))) if x is not None]
    return max(vals) if vals else None


def _verify_position_ownership(client, cache: Dict[str, Any], entries: List[Dict[str, Any]],
                               inst: str, c_time: int, rows: List[Dict[str, Any]]) -> Tuple[bool, Dict[str, Any]]:
    """G-4：以 orders-history 交叉核對倉位是否「純本策略」。任何無法確認 → (False, 原因)。"""
    last_u = max(int(_f(r.get("uTime")) or 0) for r in rows)
    size = _row_size(rows)
    if size is None:
        return False, {"reason": "size_fields_missing(openMaxPos/closeTotalPos)"}
    if now_ms() - c_time > ORDERS_HISTORY_WINDOW_MS:
        return False, {"reason": "opened_before_orders_history_window"}
    ok, hist = _orders_history(client, inst, cache)
    if not ok:
        return False, {"reason": "orders_history_unavailable"}
    ours_cl = {str(e.get("clOrdId")) for e in entries if e.get("instId") == inst and
               _created_ms(e) - 5000 <= c_time <= _created_ms(e) + TTL_MS + 60_000}
    ours_ord = {str(e.get("ordId")) for e in entries if e.get("instId") == inst and e.get("ordId") and
                str(e.get("clOrdId")) in ours_cl}
    ours_sz = 0.0
    ext_sz = 0.0
    ext_ids: List[str] = []
    det_unknown_time: List[str] = []
    for o in hist:
        filled = _f(o.get("accFillSz")) or 0.0
        if filled <= 0 or not _is_short_open(o):
            continue
        cl = str(o.get("clOrdId") or "")
        if cl in ours_cl or str(o.get("ordId")) in ours_ord:
            ours_sz += filled
            continue
        # v1.3.5：不再只看單一 fillTime；成交可能跨界或時間缺失 → 一律視為落入持倉期間（保守）。
        rel = _span_vs_window(o, c_time - 5000, last_u)
        if rel != "outside":
            ext_sz += filled
            ext_ids.append(cl or str(o.get("ordId")))
            if rel == "unknown":
                det_unknown_time.append(cl or str(o.get("ordId")))
    det = {"pos_size": size, "ours_filled": ours_sz, "foreign_open_filled": ext_sz, "foreign_ids": ext_ids[:10],
           "foreign_time_unknown": len(det_unknown_time)}
    if ext_sz > 0:
        det["reason"] = "mixed_source_same_position"
        return False, det
    if size > ours_sz + 1e-9:
        det["reason"] = "position_size_exceeds_strategy_fills"
        return False, det
    return True, det


def _order_in_state(state: Optional[Dict[str, Any]], o: Dict[str, Any]) -> bool:
    """委託出現在本機帳本／意圖（依 clOrdId 或 ordId）→ 不得當成外部；與 clOrdId 格式無關。"""
    if not state:
        return False
    cl = str(o.get("clOrdId") or "")
    oid = str(o.get("ordId") or "")
    for bucket in ("ledger", "intents"):
        d = state.get(bucket, {}) or {}
        if cl and cl in d:
            return True
        if oid and any(str(v.get("ordId") or "") == oid for v in d.values() if isinstance(v, dict)):
            return True
    return False


def _explained_as_external(client, cache: Dict[str, Any], r: Dict[str, Any],
                           state: Optional[Dict[str, Any]] = None) -> Tuple[bool, Dict[str, Any]]:
    """當日空單平倉須能由 orders-history 完整解釋為非本策略成交，否則未知。

    v1.3.5：成交區間須整段落在持倉期間內才算證據；跨界或時間缺失 → 未知。
    給了 state 時，出現在本機帳本／意圖的委託一律不算外部。"""
    inst = str(r.get("instId"))
    c_time = int(_f(r.get("cTime")) or 0)
    u_time = int(_f(r.get("uTime")) or 0)
    size = _row_size([r])
    if size is None or c_time <= 0:
        return False, {"instId": inst, "reason": "size_or_ctime_missing"}
    if now_ms() - c_time > ORDERS_HISTORY_WINDOW_MS:
        return False, {"instId": inst, "reason": "opened_before_orders_history_window"}
    ok, hist = _orders_history(client, inst, cache)
    if not ok:
        return False, {"instId": inst, "reason": "orders_history_unavailable"}
    ext = 0.0
    for o in hist:
        filled = _f(o.get("accFillSz")) or 0.0
        if filled <= 0 or not _is_short_open(o):
            continue
        rel = _span_vs_window(o, c_time - 5000, u_time)
        if rel == "outside":
            continue
        if rel in ("unknown", "straddle"):
            return False, {"instId": inst, "reason": "fill_time_unknown_or_straddles_position_window", "relation": rel}
        cl = o.get("clOrdId")
        if is_managed_clord(cl) or is_similar_prefix_clord(cl) or _order_in_state(state, o):
            return False, {"instId": inst, "reason": "strategy_or_similar_prefix_fill", "clOrdId": cl}
        ext += filled
    if ext + 1e-9 < size:
        return False, {"instId": inst, "reason": "close_not_explained_by_orders_history",
                       "pos_size": size, "explained": ext}
    return True, {"instId": inst, "explained": ext}


def recover_closed_position_baseline(client, state: Dict[str, Any], latest: Dict[str, Any],
                                     begin_ms: int, history: List[Dict[str, Any]],
                                     rec: Optional[Dict[str, Any]], cache: Dict[str, Any]) -> Tuple[Optional[float], Dict[str, Any]]:
    """唯讀重建已全平空倉的午夜基準；完整帳單、歸屬與各累計分項不符即拒絕。

    只支援近七日、雙向模式的 USDT 全倉永續普通平倉；不猜測單向、強平、混倉資料。
    呼叫前仍須通過 _verify_position_ownership。不下單、不補保護、不改交易所帳戶。
    API 契約：https://www.okx.com/docs-v5/en/#trading-account-rest-api-get-bills-details-last-7-days
    """
    inst = str(latest.get("instId") or "")
    pos_id = str(latest.get("posId") or "")
    start = int(_f(latest.get("cTime")) or 0)
    stop = int(_f(latest.get("uTime")) or 0)
    fetched_at = now_ms()

    def fail(reason: str, **diagnostic: Any) -> Tuple[Optional[float], Dict[str, Any]]:
        return None, {"ok": False, "reason": reason, **diagnostic}

    if (rec is None or not rec.get("ok") or rec.get("ownership_unknown") or
            not pos_id or not inst.endswith("-USDT-SWAP") or
            latest.get("posSide") != "short" or latest.get("mgnMode") != "cross" or
            str(latest.get("type")) != "2" or
            not fetched_at - 7 * DAY_MS < start < begin_ms <= stop <= fetched_at):
        return fail("recovery_scope_unverified")
    # 帳單沒有 posId：只有能排除同幣其他倉位重疊時，才可按生命週期歸屬資金費。
    for row in history:
        if row.get("instId") != inst:
            continue
        c = int(_f(row.get("cTime")) or 0)
        u = int(_f(row.get("uTime")) or 0)
        if c <= 0 or u < c:
            return fail("position_timeline_unknown")
        if str(row.get("posId")) == pos_id and c == start:
            if row.get("posSide") != "short" or row.get("mgnMode") != "cross":
                return fail("position_identity_conflict")
            continue
        if c <= stop and u >= start:
            return fail("overlapping_position_history")
    for row in rec.get("positions") or []:
        if row.get("instId") != inst:
            continue
        sz = _f(row.get("pos"))
        c = int(_f(row.get("cTime")) or 0)
        if sz is None or (sz != 0 and (c <= 0 or c <= stop)):
            return fail("overlapping_live_position")

    ok, orders = _orders_history(client, inst, cache)
    if not ok:
        return fail("orders_history_unavailable")
    by_id = {str(o.get("ordId")): o for o in orders if o.get("ordId")}
    bills: Dict[str, Dict[str, Any]] = {}
    after = None
    pages = 0
    for pages in range(1, PNL_MAX_PAGES + 1):
        params = {"instType": "SWAP", "instId": inst, "begin": str(start),
                  "end": str(fetched_at), "limit": "100"}
        if after:
            params["after"] = after
        res = client.private_req("GET", "/api/v5/account/bills", params)
        if str(res.get("code")) != "0" or not isinstance(res.get("data"), list):
            return fail("bills_query_failed")
        data = res["data"]
        ids = []
        for bill in data:
            bid = str(bill.get("billId") or "")
            if not bid.isdigit() or int(bid) <= 0 or (after and int(bid) >= int(after)):
                return fail("bills_pagination_invalid")
            if bid in bills and bills[bid] != bill:
                return fail("bill_id_conflict")
            bills[bid] = bill
            ids.append(int(bid))
        if len(data) < 100:
            break
        after = str(min(ids))
        time.sleep(0.25)
    else:
        return fail("bills_page_limit")
    if not bills:
        return fail("bills_empty")

    def dec(value: Any) -> Decimal:
        if value is None or value == "" or isinstance(value, bool):
            raise ValueError("missing decimal")
        d = Decimal(str(value))
        if not d.is_finite():
            raise ValueError("nonfinite decimal")
        return d

    try:
        expected = {k: dec(latest.get(k)) for k in ("pnl", "fee", "fundingFee", "realizedPnl", "openMaxPos", "closeTotalPos")}
        if any(latest.get(k) not in (None, "", "0", 0) and dec(latest[k]) != 0
               for k in ("liqPenalty", "settledPnl")):
            return fail("special_pnl_not_supported")
        pnl_sum = fee_sum = fund_sum = base = Decimal("0")
        opened = closed = Decimal("0")
        selected = []
        verified_time_offsets = []
        for bid, bill in bills.items():
            ts = int(dec(bill.get("ts")))
            if ts < start or ts > fetched_at or bill.get("instId") != inst:
                return fail("bill_scope_mismatch")
            subtype = str(bill.get("subType"))
            if subtype in ("4", "6"):
                ft = int(dec(bill.get("fillTime")))
                if ft > stop:
                    continue                         # 已平倉後的另一輪成交，不屬本生命週期
                # 持倉建立不是成交事件本身，不用毫秒差門檻判斷歸屬。
                # 開空成交若較早，需同台北日期、原單及擴展區間核對，且完整金額數量相符。
                opening_offset = (subtype == "4" and 0 < ft < start and
                                  (ft + H8_MS) // DAY_MS == (start + H8_MS) // DAY_MS)
                if (ft < start and not opening_offset) or ts < ft:
                    # 保留原始診斷；不輸出完整帳戶/API 回應。
                    violations = []
                    if ft < start:
                        violations.append("fill_before_position_creation")
                    if ts < ft:
                        violations.append("bill_before_fill")
                    return fail("bill_time_unverified", time_diagnostic={
                        "violations": violations, "instId": inst, "posId": pos_id,
                        "billId": bid, "ordId": str(bill.get("ordId") or ""), "subType": subtype,
                        "position_created_ms": start, "position_updated_ms": stop,
                        "fill_time_ms": ft, "bill_time_ms": ts,
                        "day_begin_ms": begin_ms, "fetched_at_ms": fetched_at,
                        "fill_minus_position_created_ms": ft - start,
                        "bill_minus_fill_ms": ts - ft,
                    })
                oid = str(bill.get("ordId") or "")
                order = by_id.get(oid)
                if (not order or order.get("instId") != inst or order.get("posSide") != "short" or
                        order.get("tdMode") != "cross" or order.get("side") != ("sell" if subtype == "4" else "buy")):
                    return fail("bill_order_identity_unverified")
                if subtype == "4" and not owns_order(state, order):
                    return fail("bill_open_order_not_owned")
                if opening_offset:
                    # 原開倉單必須早已存在；仍須通過後續完整數量及各項損益核對。
                    order_created = dec(order.get("cTime"))
                    if order_created != order_created.to_integral_value() or not 0 < order_created <= ft:
                        return fail("opening_order_time_unverified")
                    # 較早成交不能落入另一輪持倉；原先只檢查 start..stop，這裡補 ft..start。
                    for previous in history:
                        if previous.get("instId") != inst:
                            continue
                        pc = int(_f(previous.get("cTime")) or 0)
                        pu = int(_f(previous.get("uTime")) or 0)
                        if str(previous.get("posId")) == pos_id and pc == start:
                            continue
                        if pc <= start and pu >= ft:
                            return fail("opening_window_overlaps_position")
                    for other in orders:
                        if (other.get("instId") == inst and _is_short_open(other) and
                                (_f(other.get("accFillSz")) or 0) > 0 and not owns_order(state, other)):
                            # v1.3.5：外部單成交區間與 [ft, start] 重疊、跨界或時間缺失 → 一律拒絕。
                            if _span_vs_window(other, ft, start) != "outside":
                                return fail("opening_window_foreign_fill")
                    verified_time_offsets.append({
                        "billId": bid, "ordId": oid, "fill_time_ms": ft,
                        "position_created_ms": start, "order_created_ms": int(order_created),
                        "fill_minus_position_created_ms": ft - start,
                    })
                p, fee, qty = dec(bill.get("pnl")), dec(bill.get("fee")), dec(bill.get("sz"))
                if qty <= 0 or (subtype == "4" and p != 0):
                    return fail("bill_trade_value_invalid")
                if subtype == "4":
                    opened += qty
                else:
                    closed += qty
                pnl_sum += p
                fee_sum += fee
                value = p + fee
            elif subtype in ("173", "174"):
                if ts > stop:
                    continue
                p, fee = dec(bill.get("pnl")), dec(bill.get("fee"))
                if fee != 0:
                    return fail("funding_fee_field_unexpected")
                fund_sum += p
                value = p
            else:
                if ts > stop:
                    continue
                return fail("bill_type_not_supported")
            if bill.get("ccy") != "USDT" or bill.get("instType") != "SWAP":
                return fail("bill_currency_or_type_mismatch")
            if abs(dec(bill.get("balChg")) - value) > Decimal("0.00000001"):
                return fail("bill_balance_change_mismatch")
            # 依帳單入帳時間分日；午夜當下屬於新的一日，不能扣進昨日基準。
            if ts < begin_ms:
                base += value
            selected.append(bid)
        if opened <= 0 or opened != closed or opened != expected["openMaxPos"] or closed != expected["closeTotalPos"]:
            return fail("bill_quantity_mismatch")
        actual = {"pnl": pnl_sum, "fee": fee_sum, "fundingFee": fund_sum,
                  "realizedPnl": pnl_sum + fee_sum + fund_sum}
        if any(abs(actual[k] - expected[k]) > Decimal("0.00000001") for k in actual):
            return fail("bills_cumulative_pnl_mismatch")
        baseline = float(base)
        if not math.isfinite(baseline):
            return fail("baseline_nonfinite")
    except (ValueError, TypeError, ArithmeticError):
        return fail("bill_value_missing_or_invalid")
    return baseline, {"ok": True, "source": "closed_position_bills_verified", "pages": pages,
                      "bill_count": len(selected), "bill_ids": selected, "baseline": str(base),
                      "begin_ms": begin_ms, "position_close_ms": stop, "verified_at_ms": fetched_at,
                      "component_totals": {k: str(v) for k, v in actual.items()},
                      "verified_time_offsets": verified_time_offsets}


def check_daily_realized_pnl(client, state: Dict[str, Any],
                             rec: Optional[Dict[str, Any]] = None) -> Tuple[bool, Optional[float], Dict[str, Any]]:
    """
    OPT01 家族台北當日已實現損益；所有權／數值／跨日基準未知時回傳 pnl=None。
    回傳 (pnl_ok, attributed_pnl, detail)。detail["halt_reason"] 於 pnl_ok=False 時給出。
    """
    t0 = now_taipei().replace(hour=0, minute=0, second=0, microsecond=0)
    begin_ms = int(t0.timestamp() * 1000)
    if rec is not None and rec.get("ownership_unknown"):
        return False, None, {"halt_reason": "HALT_PNL_OWNERSHIP_UNKNOWN", "error": "ownership_unknown_in_reconcile",
                            "items": rec.get("ownership_unknown")}
    entries = [e for e in list(state.get("ledger", {}).values()) + list(state.get("intents", {}).values())
               if e.get("strategy_family") == STRATEGY_FAMILY]

    def attributable(r: Dict[str, Any]) -> bool:
        if not _row_short(r):
            return False
        c = int(_f(r.get("cTime")) or 0)
        if c <= 0:
            return False
        for e in entries:
            if e.get("instId") != r.get("instId"):
                continue
            created = _created_ms(e)
            if created - 5000 <= c <= created + TTL_MS + 60_000:
                return True
        return False

    rows: List[Dict[str, Any]] = []
    seen: Set[Tuple[str, ...]] = set()
    after: Optional[str] = None
    pages = 0
    complete = False
    while pages < PNL_MAX_PAGES:
        params: Dict[str, Any] = {"instType": "SWAP", "limit": "100"}
        if after:
            params["after"] = after
        res = client.private_req("GET", "/api/v5/account/positions-history", params)
        pages += 1
        if res.get("code") != "0":
            log(f"⚠️ positions-history 第 {pages} 頁失敗: {res.get('code')} {res.get('msg')}")
            return False, None, {"pages": pages, "error": res.get("msg"), "halt_reason": "HALT_PNL_UNKNOWN"}
        data = res.get("data", []) or []
        for r in data:
            if _row_short(r) and (_f(r.get("uTime")) is None or _f(r.get("cTime")) is None
                                  or _f(r.get("uTime")) <= 0 or _f(r.get("cTime")) <= 0):
                return False, None, {"pages": pages, "error": "position_history_timestamp_unknown", "halt_reason": "HALT_PNL_UNKNOWN"}
            key = (str(r.get("instId")), str(r.get("posId", "")), str(r.get("cTime", "")),
                   str(r.get("uTime", "")), str(r.get("realizedPnl", "")))
            if key not in seen:
                seen.add(key)
                rows.append(r)
        if len(data) < 100:
            complete = True
            break
        oldest = min(int(_f(r.get("uTime")) or 0) for r in data)
        # C2：延伸分頁至「今日有紀錄之歸因倉位」最早 cTime，以取得 00:00 前基準列
        floor = begin_ms
        for r in rows:
            if int(_f(r.get("uTime")) or 0) >= begin_ms and attributable(r):
                opened_at = int(_f(r.get("cTime")) or begin_ms)
                floor = min(floor, opened_at)
                # 需涵蓋原進場單建立起的其他持倉，才能核對早於持倉建立的成交歸屬。
                for e in entries:
                    created = _created_ms(e)
                    if (e.get("instId") == r.get("instId") and created > 0 and
                            created - 5000 <= opened_at <= created + TTL_MS + 60_000):
                        floor = min(floor, created)
        if oldest < floor:
            complete = True
            break
        after = str(oldest)
    if not complete:
        return False, None, {"pages": pages, "error": "page_limit", "halt_reason": "HALT_PNL_UNKNOWN"}

    today_short = [r for r in rows if int(_f(r.get("uTime")) or 0) >= begin_ms and _row_short(r)]
    cache: Dict[str, Any] = {}
    detail: Dict[str, Any] = {"pages": pages, "rows": len(rows), "begin_ms": begin_ms}

    # G-4 S2：本機 state 無任何家族紀錄，但當日有空單平倉 → 必須能完整解釋為外部，否則未知
    if not entries:
        checks = []
        for r in today_short:
            ok_x, dx = _explained_as_external(client, cache, r)
            checks.append(dx)
            if not ok_x:
                log(f"⛔ HALT_PNL_OWNERSHIP_UNKNOWN：本機 state 無家族紀錄，當日空單平倉無法確認非本策略 {dx}")
                return False, None, {**detail, "halt_reason": "HALT_PNL_OWNERSHIP_UNKNOWN",
                                    "error": "state_lost_unverifiable", "check": dx}
        return True, 0.0, {**detail, "matched": 0, "state_empty_confirmed_external": checks}

    groups: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}
    excluded = 0
    excluded_external_proven: List[Dict[str, Any]] = []
    for r in rows:
        if attributable(r):
            groups.setdefault((str(r.get("instId")), str(r.get("posId", "")), str(r.get("cTime", ""))), []).append(r)
        elif int(_f(r.get("uTime")) or 0) >= begin_ms:
            excluded += 1
            # G-4：本策略委託成交併入「非本策略開倉」之倉位（同 posId 先有外部倉） → 無法拆分 → 未知
            if _row_short(r):
                c = int(_f(r.get("cTime")) or 0)
                u = int(_f(r.get("uTime")) or 0)
                for e in entries:
                    if e.get("instId") != r.get("instId"):
                        continue
                    st = e.get("status")
                    filled_ev = (_f(e.get("accFillSz")) or 0) > 0 or st in (INTENT_ACKED, INTENT_CONFIRMED,
                                                                            INTENT_PENDING, INTENT_UNKNOWN)
                    if st == INTENT_CANCELED and (_f(e.get("accFillSz")) or 0) <= 0:
                        filled_ev = False
                    if filled_ev and c > 0 and c + 5000 < _created_ms(e) <= u:
                        log(f"⛔ HALT_PNL_OWNERSHIP_UNKNOWN：{r.get('instId')} 本策略委託可能併入既有外部倉位 posId={r.get('posId')}")
                        return False, None, {**detail, "halt_reason": "HALT_PNL_OWNERSHIP_UNKNOWN",
                                            "error": "strategy_fill_into_foreign_position",
                                            "posId": r.get("posId"), "instId": r.get("instId")}
                # v1.3.5：「未配對」不等於「已證明外部」。同幣有本策略紀錄時，被排除的當日空單持倉必須有
                # 正面證據（orders-history 完整解釋為非本策略成交）才可排除；否則今日損益未知 → 停止新增。
                # 同幣不等於本策略所有；排除外部倉位也不代表認領或處理其損益／訂單。
                related = [e for e in entries if e.get("instId") == r.get("instId")]
                if related:
                    for e in related:
                        st = e.get("status")
                        # 只有「已明確結案且無成交」才可略過；狀態缺失／其他狀態一律視為可能相關（保守）。
                        no_fill_resolved = (st in (INTENT_CANCELED, INTENT_REJECTED, INTENT_NOT_PLACED) and
                                            (_f(e.get("accFillSz")) or 0) <= 0)
                        if not no_fill_resolved and _created_ms(e) <= 0:
                            log(f"⛔ HALT_PNL_OWNERSHIP_UNKNOWN：{r.get('instId')} 本機帳本建立時間缺失，無法排除當日空單持倉屬於本策略")
                            return False, None, {**detail, "halt_reason": "HALT_PNL_OWNERSHIP_UNKNOWN",
                                                "error": "ledger_created_time_missing",
                                                "instId": r.get("instId")}
                    ok_x, dx = _explained_as_external(client, cache, r, state)
                    if not ok_x:
                        log(f"⛔ HALT_PNL_OWNERSHIP_UNKNOWN：{r.get('instId')} 當日空單持倉未配對本策略，但無法證明為外部 {dx.get('reason')}")
                        return False, None, {**detail, "halt_reason": "HALT_PNL_OWNERSHIP_UNKNOWN",
                                            "error": "excluded_position_not_proven_external",
                                            "instId": r.get("instId"), "check": dx}
                    excluded_external_proven.append({"instId": r.get("instId"), "explained": dx.get("explained")})

    marks = state.setdefault("pnl_marks", {})
    day_baselines = state.setdefault("pnl_day_baselines", {})
    total = 0.0
    matched = 0
    per_pos = []
    t = now_ms()
    for (inst, pos_id, c_str), g in groups.items():
        g.sort(key=lambda r: int(_f(r.get("uTime")) or 0))
        today = [r for r in g if int(_f(r.get("uTime")) or 0) >= begin_ms]
        if not today:
            continue
        ok_o, dv = _verify_position_ownership(client, cache, entries, inst, int(c_str or 0), g)
        if not ok_o:
            log(f"⛔ HALT_PNL_OWNERSHIP_UNKNOWN：{inst} posId={pos_id} {dv}；不把合併倉位 realizedPnl 計入本策略。")
            return False, None, {**detail, "halt_reason": "HALT_PNL_OWNERSHIP_UNKNOWN",
                                "error": dv.get("reason"), "instId": inst, "posId": pos_id, "verify": dv}
        before = [r for r in g if int(_f(r.get("uTime")) or 0) < begin_ms]
        mk = f"{inst}|{pos_id}|{c_str}"
        # Notifications reuse verified source records; daily-baseline failure is separate.
        if TG_REPORTER is not None:
            hist_ok, history = _orders_history(client, inst, cache)
            if hist_ok:
                for order in history:
                    if owns_order(state, order) and _is_short_open(order):
                        _telegram_order(order)
            latest = today[-1]
            net = _f(latest.get("realizedPnl"))
            if str(latest.get("type")) == "2" and net is not None:
                _telegram_close(mk, inst, net, int(_f(latest.get("uTime")) or 0))
        day_key = f"{begin_ms}|{mk}"
        base_src = "opened_today_zero_baseline"
        base = 0.0
        recovery = None
        saved_base = day_baselines.get(day_key)
        if saved_base is not None:
            base = _f(saved_base.get("baseline"))
            base_src = saved_base.get("source", "saved_daily_baseline")
        elif before:
            base = _f(before[-1].get("realizedPnl"))
            base_src = "history_before_00"
        elif mk in marks and 0 < int(_f(marks[mk].get("uTime")) or 0) < begin_ms:
            base = _f(marks[mk].get("realizedPnl"))
            base_src = "state_pnl_marks"
        elif int(c_str or 0) < begin_ms:
            base, recovery = recover_closed_position_baseline(client, state, today[-1], begin_ms, rows, rec, cache)
            if base is None:
                return False, None, {**detail, "halt_reason": "HALT_PNL_UNKNOWN", "error": "cross_day_baseline_missing",
                                     "instId": inst, "posId": pos_id, "recovery": recovery}
            base_src = "closed_position_bills_verified"
        if base is None:
            return False, None, {**detail, "halt_reason": "HALT_PNL_UNKNOWN", "error": "baseline_pnl_missing_or_nonfinite", "instId": inst, "posId": pos_id}
        # 當日基準與最新累計值分開保存；同一日再次掃描不覆寫午夜基準。
        if saved_base is None:
            day_baselines[day_key] = {"baseline": base, "source": base_src, "begin_ms": begin_ms,
                                      "instId": inst, "posId": pos_id, "cTime": c_str,
                                      "recovery": recovery}
        today_values = [_f(row.get("realizedPnl")) for row in today]
        if any(value is None for value in today_values):
            return False, None, {**detail, "halt_reason": "HALT_PNL_UNKNOWN", "error": "realized_pnl_missing_or_nonfinite", "instId": inst, "posId": pos_id}
        last = today_values[-1]
        inc = last - base
        if not math.isfinite(inc) or not math.isfinite(total + inc):
            return False, None, {**detail, "halt_reason": "HALT_PNL_UNKNOWN", "error": "pnl_arithmetic_nonfinite"}
        total += inc
        matched += 1
        per_pos.append({"instId": inst, "posId": pos_id, "cum_today_last": last, "baseline": base,
                        "baseline_src": base_src, "increment": inc, "verify": dv, "recovery": recovery})
        marks[mk] = {"realizedPnl": last, "uTime": int(_f(today[-1].get("uTime")) or 0), "seen_ms": t}
    for k in [k for k, v in marks.items() if t - int(v.get("seen_ms", t)) > 7 * DAY_MS]:
        del marks[k]
    for k in [k for k, v in day_baselines.items() if begin_ms - int(v.get("begin_ms", begin_ms)) > 7 * DAY_MS]:
        del day_baselines[k]
    return True, total, {**detail, "matched": matched, "excluded": excluded,
                         "excluded_external_proven": len(excluded_external_proven), "positions": per_pos}


def detect_pos_mode(client) -> Optional[str]:
    res = client.private_req("GET", "/api/v5/account/config")
    if res.get("code") == "0" and res.get("data"):
        return res["data"][0].get("posMode", "long_short_mode")
    return None


# =====================================================================
# 6. 意圖對帳（啟動時）
# =====================================================================
def _px_set(v: Any) -> bool:
    try:
        return v not in (None, "") and math.isfinite(float(v)) and float(v) > 0
    except (TypeError, ValueError):
        return False


def _is_family_protection_algo(a: Dict[str, Any]) -> bool:
    ot = a.get("ordType") or a.get("_queried_ordType")
    return ot in PROTECTION_ALGO_TYPES and (is_managed_clord(a.get("algoClOrdId")) or
                                            is_managed_clord(a.get("attachAlgoClOrdId")))


def _protection_status(inst: str, pos_sz: float, algos: List[Dict[str, Any]]) -> Dict[str, Any]:
    """雙邊 TP/SL 齊全且數量覆蓋持倉才算 complete。sz 空白/0 或 closeFraction=="1" 視為全倉。"""
    tp_cover = sl_cover = 0.0
    tp_full = sl_full = False
    ids = []
    for a in algos:
        if a.get("instId") != inst or not _is_family_protection_algo(a):
            continue
        ids.append(a.get("algoClOrdId") or a.get("attachAlgoClOrdId"))
        full = str(a.get("closeFraction", "")) == "1"
        try:
            sz = float(a.get("sz") or 0)
        except (TypeError, ValueError):
            sz = 0.0
        if not math.isfinite(sz) or sz < 0:
            continue
        if a.get("side") not in ("buy",) or a.get("posSide", "net") not in ("short", "net"):
            continue
        if _px_set(a.get("tpTriggerPx")):
            tp_full = tp_full or full
            tp_cover += sz
        if _px_set(a.get("slTriggerPx")):
            sl_full = sl_full or full
            sl_cover += sz
    eps = 1e-9
    tp_ok = tp_full or tp_cover + eps >= pos_sz
    sl_ok = sl_full or sl_cover + eps >= pos_sz
    has_tp = tp_full or tp_cover > 0
    has_sl = sl_full or sl_cover > 0
    return {"complete": bool(has_tp and has_sl and tp_ok and sl_ok), "has_tp": has_tp, "has_sl": has_sl,
            "tp_covers_pos": tp_ok, "sl_covers_pos": sl_ok, "pos_sz": pos_sz, "protection_algos": ids}


def check_family_protection(state: Dict[str, Any], rec: Dict[str, Any]) -> Dict[str, Any]:
    """
    EXTRA-02：對所有 OPT01 持倉回查交易所 TP/SL（資料取自本輪 reconcile_account 的分頁 algo 清單）。
    只讀、只標記；絕不補單、撤單或平倉。回傳 {halt, verified, unverified, closed}。
    """
    out: Dict[str, Any] = {"halt": False, "verified": [], "unverified": [], "closed": []}
    fam_pos = set(rec.get("family_positions") or [])
    # pos_sz：只累加「空方」倉位張數（posSide=short，或單向持倉模式 posSide=net 且 pos<0）。
    # 本策略只做空，附掛 TP/SL 只保護空倉；同幣外部多倉不屬本策略、也不由本策略 TP/SL 保護，故不計入。
    # 若某家族幣種的空方張數為 0（理論上不會發生），_protection_status 以 pos_sz=0 計算時仍要求 tp 與 sl 皆存在。
    pos_sz: Dict[str, float] = {}
    for p in rec.get("positions") or []:
        if p.get("instId") not in fam_pos:
            continue
        side = str(p.get("posSide", ""))
        v = float(p.get("pos", "0") or "0")
        if side == "short" or (side == "net" and v < 0):
            pos_sz[p["instId"]] = pos_sz.get(p["instId"], 0.0) + abs(v)
    tracked = [e for e in list(state.get("ledger", {}).values()) + list(state.get("intents", {}).values())
               if e.get("strategy_family") == STRATEGY_FAMILY]
    t = now_ms()
    for inst in sorted(fam_pos):
        st = _protection_status(inst, pos_sz.get(inst, 0.0), [a for a in (rec.get("algos") or []) if any(owns_algo(state, a, a.get(k)) for k in ("algoClOrdId", "attachAlgoClOrdId"))])
        ents = [e for e in tracked if e.get("instId") == inst]
        if st["complete"]:
            for e in ents:
                e.pop("protection_unverified", None)
                e["protection_verified_ms"] = t
            out["verified"].append({"instId": inst, **st})
        else:
            # 保留交易所當輪進場單證據，區分部分成交與一般保護缺失；不把附掛設定當作有效保護。
            st["entry_orders"] = [{k: o.get(k) for k in ("ordId", "state", "sz", "accFillSz", "px")}
                                  for o in (rec.get("family_pending") or []) if o.get("instId") == inst]
            st["unmatched_protection_count"] = len([a for a in (rec.get("algos") or [])
                if a.get("instId") == inst and a.get("side") == "buy" and
                a.get("posSide", "net") in ("short", "net") and
                (a.get("tpTriggerPx") or a.get("slTriggerPx")) and
                not any(owns_algo(state, a, a.get(k)) for k in ("algoClOrdId", "attachAlgoClOrdId"))])
            for e in ents:
                e["protection_unverified"] = True
                e["protection_detail"] = st
            out["unverified"].append({"instId": inst, **st})
            out["halt"] = True
            log(f"🚨 {inst} OPT01 持倉 TP/SL 保護未齊全 {st}；本輪仍未確認保護，停開新倉，請檢查。")
    for e in tracked:
        if e.get("protection_unverified") and e.get("instId") not in fam_pos:
            e.pop("protection_unverified", None)
            e["position_closed_seen_ms"] = t
            out["closed"].append(e.get("clOrdId"))
    return out


def _promote(state: Dict[str, Any], it: Dict[str, Any], order: Dict[str, Any], status: str) -> None:
    cl = it["clOrdId"]
    order_id = str(order.get("ordId") or "").strip()
    if (not order_id or str(order.get("clOrdId") or "") != cl
            or str(order.get("instId") or "") != str(it.get("instId") or "")
            or (it.get("ordId") and str(it["ordId"]) != order_id)):
        raise ValueError("交易所訂單識別不完整或不符合持久意圖，禁止升級")
    it["status"] = status
    it["ordId"] = order.get("ordId", it.get("ordId", ""))
    it["resolved_ms"] = now_ms()
    entry = dict(it)
    entry["exchange_state"] = order.get("state")
    entry["accFillSz"] = order.get("accFillSz")
    state.setdefault("ledger", {})[cl] = entry
    state.setdefault("placed_bars", {})[f"{it['bar_ms']}:{it['instId']}"] = cl
    if _is_short_open(order):
        _telegram_order(order)


def reconcile_intents(client, state: Dict[str, Any]) -> Dict[str, Any]:
    """每輪啟動先處理所有 PENDING_SUBMIT / UNKNOWN_SUBMIT 意圖。任何未知 → halt=True。"""
    out = {"halt": False, "resolved": [], "unknown": []}
    for cl, it in list(state.get("intents", {}).items()):
        if it.get("status") not in UNRESOLVED_INTENT:
            continue      # 保護單檢核統一由 check_family_protection() 處理（含 ACKED / CONFIRMED）
        inst = it["instId"]
        r = client.private_req("GET", "/api/v5/trade/order", {"instId": inst, "clOrdId": cl})
        code = str(r.get("code"))
        data = r.get("data") or []
        o = data[0] if (code == "0" and data) else None
        if o is not None and (str(o.get("clOrdId") or "") != cl or str(o.get("instId") or "") != inst
                              or not str(o.get("ordId") or "").strip()
                              or (it.get("ordId") and str(it["ordId"]) != str(o.get("ordId")))):
            o = None                                   # 回傳非同一 clOrdId → 不採信
        if o is not None:
            st = o.get("state")
            try:
                filled = float(o.get("accFillSz", "0") or "0")
            except (TypeError, ValueError):
                filled = None
            if filled is None or not math.isfinite(filled) or filled < 0:
                it["status"] = INTENT_UNKNOWN
                out["unknown"].append(cl)
                out["halt"] = True
            elif st in ("live", "partially_filled", "filled") or (st in ("canceled", "mmp_canceled") and filled > 0):
                _promote(state, it, o, INTENT_CONFIRMED)
                out["resolved"].append({"clOrdId": cl, "result": INTENT_CONFIRMED, "state": st})
            elif st in ("canceled", "mmp_canceled") and filled == 0:
                if _is_short_open(o):
                    _telegram_order(o)
                it["status"] = INTENT_CANCELED          # 已證明未受理(b)：同 clOrdId 終態撤銷且 0 成交
                it["resolved_ms"] = now_ms()
                it["resolve_evidence"] = {"state": st, "accFillSz": o.get("accFillSz"), "ordId": o.get("ordId")}
                out["resolved"].append({"clOrdId": cl, "result": INTENT_CANCELED})
            else:
                it["status"] = INTENT_UNKNOWN
                out["unknown"].append(cl)
                out["halt"] = True
        else:
            # 51603、逾時、5xx、限流均可能已受理但暫不可見：維持未知、鎖槽、停開
            it["status"] = INTENT_UNKNOWN
            it["last_query_error"] = f"{code} {r.get('msg')}"
            it["last_query_ms"] = now_ms()
            out["unknown"].append(cl)
            out["halt"] = True
            log(f"⛔ 意圖 {cl} 狀態未知（{code} {r.get('msg')}）；本輪停開新倉，不重送、不撤單、不平倉。")
        save_state(state)   # 每筆狀態轉換立即持久化
    return out


# =====================================================================
# 7. 訊號掃描
# =====================================================================
def fetch_4h_history(client, inst: str, n_closed: int = INDICATOR_BARS) -> Optional[List[List[Any]]]:
    r = client.public_get("/api/v5/market/candles", {"instId": inst, "bar": "4H", "limit": "300"})
    if r.get("code") != "0" or not r.get("data"):
        return None
    bars = {int(x[0]): x for x in r["data"]}
    while len(bars) < n_closed + 1:
        oldest = min(bars)
        h = client.public_get("/api/v5/market/history-candles",
                              {"instId": inst, "bar": "4H", "after": str(oldest), "limit": "100"})
        if h.get("code") != "0":
            return None      # 歷史不完整 → 指標可能偏離，略過此標的
        d = h.get("data") or []
        if not d:
            break            # 已到上市起點
        old_count = len(bars)
        for x in d:
            bars[int(x[0])] = x
        if len(bars) == old_count:
            return None  # 重複游標不得無限分頁
        if len(d) < 100:
            break
    return [bars[k] for k in sorted(bars)]


def scan_candidates(client, universe: List[Dict[str, Any]], occupied: Set[str]) -> Tuple[int, List[Dict[str, Any]]]:
    candidates: List[Dict[str, Any]] = []
    latest_bar_ms = 0
    for idx, info in enumerate(universe, 1):
        inst = info["instId"]
        if inst in occupied:
            continue
        raw4 = fetch_4h_history(client, inst)
        if not raw4 or len(raw4) < 3:
            continue
        if str(raw4[-1][8]) != "0":
            continue
        cur_bar, closed_bars = raw4[-1], raw4[:-1]
        bt = int(cur_bar[0])
        latest_bar_ms = max(latest_bar_ms, bt)
        r1d = client.public_get("/api/v5/market/candles", {"instId": inst, "bar": "1D", "limit": "65"})
        if r1d.get("code") != "0":
            continue
        d1_ts = {int(x[0]) for x in r1d.get("data", []) if len(x) > 8 and str(x[8]) == "1"}
        sig = evaluate_signal(closed_bars, cur_bar, info["tickSz"], d1_ts)
        if sig is None:
            continue
        sig.update({"instId": inst, "spec": info, "ema60": sig["ema"]})
        candidates.append(sig)
        if idx % 15 == 0:
            time.sleep(0.25)
    candidates.sort(key=lambda x: x["sort_key"])
    return latest_bar_ms, candidates


# =====================================================================
# 8. 張數與下單
# =====================================================================
def compute_order_plan(cand: Dict[str, Any], risk_u: float) -> Optional[Dict[str, Any]]:
    spec = cand["spec"]
    try:
        entry = Decimal(str(cand["entry_px"]))
        tick = Decimal(str(spec["tickSz"]))
        lot = Decimal(str(spec["lotSz"]))
        unit = Decimal(str(spec["ctVal"])) * Decimal(str(spec.get("ctMult", 1)))
        risk = Decimal(str(risk_u))
        if any(not v.is_finite() or v <= 0 for v in (entry, tick, lot, unit, risk)):
            return None
        sl = (entry * (1 + Decimal(str(SL_PCT))) / tick).to_integral_value(rounding=ROUND_DOWN) * tick
        tp = (entry * (1 - Decimal(str(TP_PCT))) / tick).to_integral_value(rounding=ROUND_DOWN) * tick
        if not (0 < tp < entry < sl):
            return None
        per_contract = unit * ((sl-entry) + entry*Decimal(str(MAKER_FEE)) + sl*(Decimal(str(TAKER_FEE))+Decimal(str(SLIP_MKT))))
        size = (risk / per_contract / lot).to_integral_value(rounding=ROUND_DOWN) * lot
        cap = Decimal(str(spec.get("maxLmtSz") or 0))
        if cap.is_finite() and cap > 0:
            size = min(size, (cap / lot).to_integral_value(rounding=ROUND_DOWN)*lot)
        min_size = Decimal(str(spec["minSz"]))
        if not min_size.is_finite() or size < min_size or size <= 0:
            return None
        return {"sz_str": format(size, "f"), "sz": float(size), "notional_u": float(size*unit*entry),
                "est_sl_loss_u": float(size*per_contract), "sl_px_str": format(sl,"f"), "tp_px_str": format(tp,"f")}
    except (ValueError, TypeError, ArithmeticError):
        return None


def is_sync_explicit_reject(res: Any) -> bool:
    """已證明未受理(a)：code ∈ {0,1,2} 且 data[0].sCode 非空非 "0" 且 data[0] 無 ordId。
    僅頂層錯誤碼（無 sCode／空 data）、或帶 ordId、或逾時斷線 → 一律不是明確拒單（維持 UNKNOWN_SUBMIT）。"""
    if not isinstance(res, dict) or str(res.get("code")) not in ("0", "1", "2"):
        return False
    data = res.get("data")
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        return False
    s_code = str(data[0].get("sCode") if data[0].get("sCode") is not None else "").strip()
    if s_code in ("", "0"):
        return False
    if str(data[0].get("ordId") or "").strip():
        return False
    return True


def estimate_initial_margin(notional_u: float, lever: float) -> float:
    """E2：初始保證金 = notional/lever + 進出場手續費緩衝，再乘 MARGIN_BUFFER。"""
    return (notional_u / max(float(lever), 1.0) + notional_u * (MAKER_FEE + TAKER_FEE)) * MARGIN_BUFFER


def fetch_avail_usdt(client) -> Optional[float]:
    """E2：GET /api/v5/account/balance?ccy=USDT → details[USDT].availEq（缺則 availBal）；失敗/缺值 → None。"""
    res = client.private_req("GET", "/api/v5/account/balance", {"ccy": "USDT"})
    if not isinstance(res, dict) or res.get("code") != "0" or not res.get("data"):
        return None
    for d in (res["data"][0].get("details") or []):
        if str(d.get("ccy")) == "USDT":
            v = _f(d.get("availEq"))
            if v is None:
                v = _f(d.get("availBal"))
            return v
    return None


def ensure_leverage(client, inst: str, pos_mode: Optional[str], occupied: Set[str]) -> bool:
    """Minor③：已占用幣種絕不碰；--skip-set-leverage 不查不設；現值已 10x 不 POST；查詢失敗 → 跳過該筆。"""
    if inst in occupied:
        return False
    if SKIP_SET_LEVERAGE:
        return True
    li = client.private_req("GET", "/api/v5/account/leverage-info", {"instId": inst, "mgnMode": "cross"})
    if li.get("code") != "0" or not li.get("data"):
        log(f"  ⚠️ 查詢槓桿失敗，跳過 {inst}: {li.get('code')} {li.get('msg')}")
        return False
    rows = li["data"]
    if pos_mode == "long_short_mode":
        rows = [r for r in rows if str(r.get("posSide", "short")) in ("short", "")] or rows
    if rows and all(abs((_f(r.get("lever")) or 0) - LEVERAGE) < 1e-9 for r in rows):
        log(f"  ℹ️ {inst} 槓桿已為 {LEVERAGE}x，略過 set-leverage")
        return True
    lev_body: Dict[str, Any] = {"instId": inst, "lever": str(LEVERAGE), "mgnMode": "cross"}
    if pos_mode == "long_short_mode":
        lev_body["posSide"] = "short"
    lev_res = client.private_req("POST", "/api/v5/account/set-leverage", body_dict=lev_body)
    if lev_res.get("code") != "0":
        log(f"  ⚠️ 設定槓桿失敗，跳過 {inst}: {lev_res}")
        return False
    return True


def next_clord_id(state: Dict[str, Any], prefix: str, bar_ms: int) -> str:
    # Pending-only uniqueness is insufficient: never reuse an ID after restart/history rollover.
    if prefix not in MANAGED_PREFIXES:
        raise ValueError("不合法策略前綴")
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d%H%M%S")
    return prefix + ts + uuid.uuid4().hex[:8]


def _record_profile_switch(state: Dict[str, Any], profile_key: str) -> None:
    prev = state.get("active_profile")
    if prev != profile_key:
        state.setdefault("profile_history", []).append({"ts_ms": now_ms(), "from": prev, "to": profile_key})
        state["active_profile"] = profile_key
        log(f"🔁 profile 切換紀錄: {prev} -> {profile_key}（另一 profile 遺留部位仍計入家族槽位並受逾時管理）")


def resolve_unknown_intent(client, cl_ord_id: str, reason: str, operator: str = "manual") -> Dict[str, Any]:
    """
    人工核對交易所（委託、成交、持倉）後顯式解除單一未決意圖；寫入 state.intent_audit 審計紀錄。
    安全規則：只處理 PENDING_SUBMIT / UNKNOWN_SUBMIT；原因必填；持單例鎖；
    先查單：若交易所顯示同 clOrdId 委託存在或有成交 → 拒絕解除並轉 CONFIRMED（交由正常流程管理）。
    """
    reason = (reason or "").strip()
    if not reason:
        return {"ok": False, "error": "resolve_reason_required"}
    with SingleInstanceLock(LOCK_FILE):
        state = load_state()
        it = state.get("intents", {}).get(cl_ord_id)
        if it is None:
            return {"ok": False, "error": "intent_not_found"}
        if it.get("status") not in UNRESOLVED_INTENT:
            return {"ok": False, "error": f"intent_not_unresolved:{it.get('status')}"}
        q = {"code": None}
        if client is not None and getattr(client, "has_auth", False):
            q = client.private_req("GET", "/api/v5/trade/order", {"instId": it["instId"], "clOrdId": cl_ord_id})
            data = q.get("data") or []
            if str(q.get("code")) == "0" and data and str(data[0].get("clOrdId") or cl_ord_id) == cl_ord_id:
                o = data[0]
                filled = float(o.get("accFillSz", "0") or "0")
                if o.get("state") in ("live", "partially_filled", "filled") or filled > 0:
                    _promote(state, it, o, INTENT_CONFIRMED)
                    save_state(state)
                    log(f"⛔ 人工解除被拒：{cl_ord_id} 在交易所存在（{o.get('state')} accFillSz={filled}），已轉 CONFIRMED。")
                    return {"ok": False, "error": "order_exists_on_exchange", "promoted": INTENT_CONFIRMED}
        prev = it.get("status")
        t = now_ms()
        it["status"] = INTENT_MANUAL
        it["resolved_ms"] = t
        it["manual_resolve"] = {"reason": reason, "operator": operator, "ts_ms": t}
        rec = {"ts_ms": t, "ts_taipei": datetime.datetime.fromtimestamp(t / 1000, tz=TZ_TAIPEI).strftime("%Y-%m-%d %H:%M:%S UTC+8"),
               "clOrdId": cl_ord_id, "instId": it.get("instId"), "from_status": prev, "to_status": INTENT_MANUAL,
               "reason": reason, "operator": operator, "exchange_query_code": q.get("code"),
               "script_version": SCRIPT_VERSION}
        state.setdefault("intent_audit", []).append(rec)
        save_state(state)
        log(f"📝 人工解除未決意圖 {cl_ord_id}: {prev} -> {INTENT_MANUAL}；原因：{reason}")
        return {"ok": True, "audit": rec}


def run_cycle(client, profile_key: str, dry_run: bool) -> Dict[str, Any]:
    """整輪以單例鎖包覆；回傳結果 dict（供測試與日誌）。--dry-run 全程不寫共用狀態檔。"""
    global _STATE_READ_ONLY
    prev_ro = _STATE_READ_ONLY
    _STATE_READ_ONLY = bool(dry_run)
    try:
        with SingleInstanceLock(LOCK_FILE):
            return _run_cycle_locked(client, profile_key, dry_run)
    except LockContention as e:
        log(f"⛔ 鎖競爭：{e}；本程序中止，不開單。")
        return {"status": "LOCK_CONTENTION", "placed": 0}
    finally:
        _STATE_READ_ONLY = prev_ro


def _run_cycle_locked(client, profile_key: str, dry_run: bool) -> Dict[str, Any]:
    prof = PROFILES[profile_key]
    risk_u, daily_limit, prefix = prof["risk_per_trade"], prof["daily_loss_limit"], prof["clord_prefix"]
    max_slots = min(prof["max_slots"], FAMILY_MAX_SLOTS)
    result: Dict[str, Any] = {"status": "OK", "profile": profile_key, "placed": 0, "placed_clords": []}
    log(f"=== {SCRIPT_VERSION} 開始 | 模式={profile_key} | 風險={risk_u}U | 日虧限={daily_limit}U | "
        f"家族上限={max_slots}槽 | DRY_RUN={dry_run} | 訊號口徑={SIGNAL_SPEC} ===")

    state = load_state()
    _record_profile_switch(state, profile_key)
    save_state(state)

    occupied: Set[str] = set()
    active_slots = 0
    pos_mode: Optional[str] = "long_short_mode"

    if client.has_auth:
        # (a) 先對帳所有未決意圖
        ir = reconcile_intents(client, state)
        result["intent_reconcile"] = ir
        # (b) 全帳對帳 → 逾時撤單 → 再次對帳重算槽位
        rec = reconcile_account(client, state)
        if not rec["ok"]:
            save_state(state)
            result["status"] = "HALT_RECONCILE_FAILED"
            return result
        partial = manage_partial_fill_timeout(client, state, rec, dry_run)
        result["partial_fill_management"] = partial
        if partial["items"]:
            rec = reconcile_account(client, state)
            if not rec["ok"]:
                save_state(state)
                result["status"] = "HALT_POST_PARTIAL_RECONCILE_FAILED"
                return result
        cstats = cancel_expired_family_orders(client, rec["family_pending"], dry_run, state)
        result["cancel"] = cstats
        rec2 = reconcile_account(client, state)
        save_state(state)
        if not rec2["ok"]:
            result["status"] = "HALT_POST_CANCEL_RECONCILE_FAILED"
            return result
        occupied, active_slots = rec2["occupied"], rec2["active_slots"]
        result["active_slots_after_reconcile"] = active_slots
        prot = check_family_protection(state, rec2)
        save_state(state)
        result["protection"] = prot
        result["ownership_unknown"] = rec2.get("ownership_unknown") or []
        halts: List[str] = []
        if partial["halt"]:
            halts.append("HALT_PARTIAL_FILL_MANAGEMENT")
        if prot["halt"]:
            halts.append("HALT_PROTECTION_UNVERIFIED")
        if result["ownership_unknown"]:
            halts.append("HALT_OWNERSHIP_UNKNOWN")
        if ir["halt"]:
            log("⛔ 存在狀態未知之意圖，本輪停開新倉。")
            halts.append("HALT_UNKNOWN_INTENT")
        # 即使保護／所有權／意圖異常仍核對日虧；只有明確自己的掛單可因日限撤回
        pnl_ok, daily_pnl, pdet = check_daily_realized_pnl(client, state, rec2)
        save_state(state)
        result["daily_pnl"] = {"ok": pnl_ok, "pnl": daily_pnl, **pdet}
        if not pnl_ok:
            log(f"⛔ 今日已實現損益未知（{pdet.get('halt_reason')}），保守停開新倉。")
            halts.append(pdet.get("halt_reason") or "HALT_PNL_UNKNOWN")
        else:
            log(f"帳戶現況：全帳占用 {len(occupied)} 檔 | OPT01 家族槽位 {active_slots}/{max_slots} | "
                f"家族今日已實現 {daily_pnl:+.2f} U")
        if pnl_ok and daily_pnl <= -daily_limit:
            log(f"🛑 家族今日虧損達上限 ({daily_pnl:.2f} <= -{daily_limit:.2f})，今日停開新倉並撤回家族未成交進場掛單。")
            hstats = cancel_family_entries_on_daily_halt(client, rec2["family_pending"], dry_run, state)
            result["daily_halt_cancel"] = hstats
            if hstats["attempted"] > 0:
                rec3 = reconcile_account(client, state)       # 撤單後重新對帳（部分成交 / 撤單失敗留存正確狀態）
                result["post_halt_reconcile_ok"] = bool(rec3.get("ok"))
                if rec3.get("ok"):
                    result["active_slots_after_halt_cancel"] = rec3["active_slots"]
            save_state(state)
            halts.insert(0, "HALT_DAILY_LOSS")
        if halts:
            result["halt_reasons"] = halts
            result["status"] = halts[0]
            save_state(state)
            return result
        pos_mode = detect_pos_mode(client)
        if pos_mode is None:
            result["status"] = "HALT_POS_MODE_UNKNOWN"
            return result
    else:
        if not dry_run:
            log("⛔ 未找到有效 config.json 憑證，無法執行實盤模式。")
            result["status"] = "HALT_NO_AUTH"
            return result
        log("ℹ️ 未載入 config.json，以公開資料乾跑（未扣除帳戶既有占用）。")

    if active_slots >= max_slots:
        log(f"ℹ️ 家族槽位已滿 ({active_slots}/{max_slots})，本輪不開新單。")
        result["status"] = "SLOTS_FULL"
        return result

    current_bar = now_ms() // H4_MS * H4_MS
    if not current_bar + 2000 <= now_ms() <= current_bar + ENTRY_WINDOW_MS:
        result["status"] = "MANAGEMENT_ONLY_OUTSIDE_ENTRY_WINDOW"
        return result

    universe = fetch_universe(client)
    universe, isolated = stablecoin_guard(client, universe)
    if isolated:
        result["stablecoin_isolated"] = isolated
        result["alerts"] = result.get("alerts", []) + ["HALT_STABLECOIN_ANOMALY"]
    bar_ms, cands = scan_candidates(client, universe, occupied)
    result["candidates"] = len(cands)
    if not cands:
        state["last_bar_ms"] = max(state.get("last_bar_ms", 0), bar_ms)
        save_state(state)
        return result

    avail_u: Optional[float] = None
    if client.has_auth:
        avail_u = fetch_avail_usdt(client)
        if avail_u is None:
            log("⛔ HALT_BALANCE_UNKNOWN：無法取得 USDT 可用保證金，停開新倉。")
            result["status"] = "HALT_BALANCE_UNKNOWN"
            save_state(state)
            return result
        result["avail_usdt"] = avail_u
    reserved_u = 0.0
    result["margin_skipped"] = []
    free_slots = max_slots - active_slots
    for c in cands:
        if result["placed"] >= free_slots:
            break
        inst = c["instId"]
        if c["bar_ms"] != current_bar or now_ms() > current_bar + ENTRY_WINDOW_MS:
            continue
        if inst in occupied:
            continue
        dedup_key = f"{c['bar_ms']}:{inst}"
        if dedup_key in state.get("placed_bars", {}):
            continue
        plan = compute_order_plan(c, risk_u)
        if not plan:
            continue
        need_u = estimate_initial_margin(plan["notional_u"], LEVERAGE)
        if avail_u is not None and need_u > avail_u - reserved_u:
            log(f"  ⚠️ 可用保證金不足，跳過 {inst}：需 {need_u:.2f}U，可用 {avail_u - reserved_u:.2f}U（已預留 {reserved_u:.2f}U）")
            result["margin_skipped"].append({"instId": inst, "need_u": round(need_u, 4),
                                             "free_u": round(avail_u - reserved_u, 4)})
            continue
        summary = (f"{inst} SHORT post_only @ {c['entry_px_str']} | SL {plan['sl_px_str']} | TP {plan['tp_px_str']} "
                   f"| sz={plan['sz_str']} | 預估停損={plan['est_sl_loss_u']:.1f}U | RSI={c['rsi14']:.1f}")
        if dry_run:
            log(f"  [DRY-RUN 候選] {summary}")
            result["placed"] += 1
            reserved_u += need_u
            continue

        if not ensure_leverage(client, inst, pos_mode, occupied):
            continue

        cl_id = next_clord_id(state, prefix, c["bar_ms"])
        intent = {"clOrdId": cl_id, "instId": inst, "profile": profile_key, "owner_prefix": prefix,
                  "strategy_family": STRATEGY_FAMILY, "bar_ms": c["bar_ms"], "sz": plan["sz_str"],
                  "px": c["entry_px_str"], "sl_px": plan["sl_px_str"], "tp_px": plan["tp_px_str"],
                  "created_ms": now_ms(), "status": INTENT_PENDING, "script_version": SCRIPT_VERSION}
        state.setdefault("intents", {})[cl_id] = intent
        state.setdefault("placed_bars", {})[dedup_key] = cl_id
        save_state(state)                                  # ← write-ahead：送單前耐久落盤

        payload: Dict[str, Any] = {
            "instId": inst, "tdMode": "cross", "side": "sell", "ordType": "post_only",
            "px": c["entry_px_str"], "sz": plan["sz_str"], "clOrdId": cl_id,
            "attachAlgoOrds": [{"attachAlgoClOrdId": f"{cl_id}TS",
                                "tpTriggerPx": plan["tp_px_str"], "tpOrdPx": "-1", "tpTriggerPxType": "last",
                                "slTriggerPx": plan["sl_px_str"], "slOrdPx": "-1", "slTriggerPxType": "last"}],
        }
        if pos_mode == "long_short_mode":
            payload["posSide"] = "short"
        ord_res = client.private_req("POST", "/api/v5/trade/order", body_dict=payload)
        if (ok_item(ord_res) and str(ord_res["data"][0].get("ordId") or "")
                and str(ord_res["data"][0].get("clOrdId") or cl_id) == cl_id):
            intent["status"] = INTENT_ACKED
            intent["ordId"] = ord_res["data"][0].get("ordId", "")
            state.setdefault("ledger", {})[cl_id] = dict(intent)
            state.setdefault("managed_insts", {})[inst] = {k: intent.get(k) for k in
                                                          ("clOrdId", "ordId", "profile", "owner_prefix",
                                                           "strategy_family", "created_ms", "bar_ms")}
            occupied.add(inst)
            save_state(state)
            _telegram_order_event('observe_order', dict(payload, ordId=intent['ordId'],
                                  cTime=str(intent['created_ms']), state='live', accFillSz='0',
                                  posSide=payload.get('posSide','net')))
            reserved_u += need_u
            result["placed"] += 1
            result["placed_clords"].append(cl_id)
            log(f"  ✅ 已受理 [{cl_id}] {summary}")
        elif is_sync_explicit_reject(ord_res):
            intent["status"] = INTENT_REJECTED
            intent["reject"] = {"code": ord_res.get("code"), "sCode": ord_res["data"][0].get("sCode"),
                                "sMsg": ord_res["data"][0].get("sMsg")}
            save_state(state)
            log(f"  ❌ 交易所明確拒單 {inst}: {intent['reject']}")
        else:
            intent["status"] = INTENT_UNKNOWN
            intent["last_submit_error"] = f"{ord_res.get('code')} {ord_res.get('msg')}"
            reserved_u += need_u
            occupied.add(inst)
            save_state(state)
            log(f"  ⛔ 送單結果未知 {inst} ({intent['last_submit_error']})；停止本輪後續送單，下輪先對帳。")
            result["status"] = "HALT_SUBMIT_UNKNOWN"
            break

    state["last_bar_ms"] = max(state.get("last_bar_ms", 0), bar_ms)
    save_state(state)
    log(f"=== 本輪結束（處理 {result['placed']} 筆）===")
    return result


def seconds_until_next_4h_close() -> float:
    now = now_taipei()
    next_hour = ((now.hour // 4) + 1) * 4
    if next_hour >= 24:
        target = (now + datetime.timedelta(days=1)).replace(hour=0, minute=1, second=30, microsecond=0)
    else:
        target = now.replace(hour=next_hour, minute=1, second=30, microsecond=0)
    return max(5.0, (target - now).total_seconds())


def format_cycle_summary(result: Dict[str, Any], dry_run: bool = False) -> str:
    """僅格式化顯示，不修改回傳資料、帳戶狀態或交易判斷。"""
    status = result.get("status", "")
    labels = {
        "HALT_PROTECTION_UNVERIFIED": "持倉止盈、止損保護未確認",
        "HALT_PNL_UNKNOWN": "今日損益無法確認",
        "HALT_PNL_OWNERSHIP_UNKNOWN": "無法確認損益是否屬於本策略",
        "HALT_OWNERSHIP_UNKNOWN": "無法確認部分持倉或委託是否屬於本策略",
        "HALT_UNKNOWN_INTENT": "有先前送單結果尚未確認",
        "HALT_SUBMIT_UNKNOWN": "本輪送單結果未確認，已停止後續送單",
        "HALT_DAILY_LOSS": "今日虧損已達上限",
        "HALT_RECONCILE_FAILED": "帳戶資料核對失敗",
        "HALT_POST_CANCEL_RECONCILE_FAILED": "撤單後帳戶資料核對失敗",
        "HALT_POST_PARTIAL_RECONCILE_FAILED": "部分成交處理後，帳戶資料核對失敗",
        "HALT_PARTIAL_FILL_MANAGEMENT": "部分成交單的撤單或保護仍待確認",
        "HALT_POS_MODE_UNKNOWN": "無法確認帳戶持倉模式",
        "HALT_BALANCE_UNKNOWN": "無法取得可用保證金",
        "HALT_NO_AUTH": "缺少有效的交易所連線憑證",
        "LOCK_CONTENTION": "已有另一個同策略程式執行中",
    }
    reasons = list(dict.fromkeys(result.get("halt_reasons") or []))
    if status in labels or str(status).startswith("HALT_"):
        if status not in reasons:
            reasons.insert(0, status)
    if reasons:
        title = "暫停開新單"
    elif status == "SLOTS_FULL":
        title = "活動名額已滿，本輪不開新單"
    elif status == "MANAGEMENT_ONLY_OUTSIDE_ENTRY_WINDOW":
        title = "持倉管理中，尚未到進場時段"
    elif status == "OK":
        title = "本輪完成"
        if result.get("candidates") == 0:
            title += "，沒有符合條件的進場訊號"
    else:
        title = f"狀態未識別（{status or '未提供'}），請查看詳細紀錄"
    placed = result.get("placed", 0)
    count = f"模擬候選 {placed} 筆，未實際下單" if dry_run else f"新單已受理 {placed} 筆"
    lines = [f"{title}｜{count}"]
    for item in (result.get("partial_fill_management") or {}).get("items") or []:
        inst = item.get("instId") or "未知標的"
        step = item.get("status")
        if step == "WOULD_REPAIR":
            lines.append(f"• {inst}：已部分成交且掛單滿1小時，預計撤餘單並按原價補保護（唯讀，未執行）。")
        elif step == "PROTECTED":
            lines.append(f"• {inst}：剩餘掛單已結束，{item.get('filled')} 張持倉保護已確認；止盈 {item.get('tp_px')}、止損 {item.get('sl_px')}。")
        elif step == "POSITION_CLOSED":
            lines.append(f"• {inst}：已無該筆空倉，不另掛保護單。")
        else:
            reasons_zh = {
                "cancel_not_final": "撤單尚未確認完成，暫不補保護",
                "parent_order_unavailable": "原進場單查詢失敗",
                "position_ownership_unverified": "持倉歸屬尚未確認",
                "entry_order_still_pending": "同幣仍有進場掛單，暫不補保護",
                "filled_wait_original_protection": "撤單前已全部成交，等待原附掛保護確認",
                "protection_submission_unverified": "保護單送出結果尚未確認；只查詢、不重複送單，請查看詳細紀錄",
                "existing_protection_requires_review": "已有其他保護或平倉條件單，需先核對，避免重複",
                "original_trigger_already_crossed": "現價已達原止盈或止損價，請立即人工確認；未改價或直接平倉",
                "latest_price_unverified": "無法確認最新市價，暫不補保護",
            }
            lines.append(f"• {inst}：{reasons_zh.get(item.get('reason'), '部分成交處理未通過核對，請查看詳細紀錄')}。")
    prot = result.get("protection") or {}
    pnl = result.get("daily_pnl") or {}
    for reason in reasons:
        if reason == "HALT_PROTECTION_UNVERIFIED" and prot.get("unverified"):
            for item in prot["unverified"]:
                missing = []
                for key, name in (("tp", "止盈"), ("sl", "止損")):
                    if not item.get(f"has_{key}"):
                        missing.append(f"{name}未確認")
                    elif not item.get(f"{key}_covers_pos"):
                        missing.append(f"{name}未覆蓋全部持倉")
                lines.append(f"• {item.get('instId', '未知標的')}：{'、'.join(missing) or '保護未確認'}，請檢查。")
                for order in item.get("entry_orders") or []:
                    if order.get("state") == "partially_filled":
                        lines.append(f"  進場單部分成交：{order.get('accFillSz', '?')}/{order.get('sz', '?')} 張；剩餘掛單仍在。")
                if item.get("unmatched_protection_count"):
                    lines.append("  查到其他止盈止損單，但尚未確認屬於本策略，沒有自動接管。")
        elif reason in ("HALT_PNL_UNKNOWN", "HALT_PNL_OWNERSHIP_UNKNOWN"):
            errors = {
                "cross_day_baseline_missing": "缺少跨日損益基準，今日損益無法計算",
                "baseline_pnl_missing_or_nonfinite": "損益基準資料異常，今日損益無法計算",
                "realized_pnl_missing_or_nonfinite": "已實現損益資料異常",
                "pnl_arithmetic_nonfinite": "損益計算結果異常",
                "page_limit": "損益查詢尚未取得完整資料",
                "position_history_timestamp_unknown": "歷史持倉時間資料不完整",
            }
            prefix = f"{pnl['instId']}：" if pnl.get("instId") else ""
            lines.append(f"• {prefix}{errors.get(pnl.get('error'), labels[reason])}。")
            recovery = pnl.get("recovery") or {}
            if recovery and not recovery.get("ok"):
                recovery_labels = {
                    "recovery_scope_unverified": "目前倉位不符合自動重建條件",
                    "bills_query_failed": "交易所帳單查詢失敗",
                    "bills_empty": "查不到可核對的帳單",
                    "bills_cumulative_pnl_mismatch": "帳單與持倉累計損益不一致",
                    "bill_quantity_mismatch": "帳單成交數量與持倉紀錄不一致",
                    "overlapping_position_history": "同幣歷史倉位重疊，無法安全分帳",
                    "overlapping_live_position": "同幣仍有重疊持倉，無法安全分帳",
                    "bill_order_identity_unverified": "帳單與訂單身分尚未核對成功",
                    "bill_time_unverified": "帳單、成交與持倉時間核對未通過",
                    "opening_order_time_unverified": "原開倉單建立時間無法核對",
                    "opening_window_overlaps_position": "較早成交與另一輪持倉時間重疊",
                    "opening_window_foreign_fill": "較早成交期間有外部成交或歸屬不明",
                }
                lines.append("  " + recovery_labels.get(recovery.get("reason"), "帳單核對未通過，原因已寫入詳細紀錄") + "，維持暫停。")
                timing = recovery.get("time_diagnostic") or {}
                for violation, field, label in (
                    ("fill_before_position_creation", "fill_minus_position_created_ms", "成交時間比持倉建立時間早"),
                    ("bill_before_fill", "bill_minus_fill_ms", "帳單時間比成交時間早"),
                ):
                    delta = timing.get(field)
                    if violation in (timing.get("violations") or []) and isinstance(delta, int) and delta < 0:
                        lines.append(f"  {label} {-delta} 毫秒；原始時間已記入 opt01_live.log。")
        else:
            lines.append(f"• {labels.get(reason, '其他停止原因（' + str(reason) + '）')}。")
    if prot.get("verified"):
        names = "、".join(str(x.get("instId", "未知標的")) for x in prot["verified"])
        lines.append(f"• {names}：止盈、止損保護已確認。")
    if pnl.get("ok"):
        for position in pnl.get("positions") or []:
            offsets = (position.get("recovery") or {}).get("verified_time_offsets") or []
            if offsets:
                lines.append(f"• {position.get('instId', '未知標的')}：成交與持倉建立有時間差；訂單及帳單已核對一致，不因此停單。")
    facts = []
    slots = result.get("active_slots_after_halt_cancel", result.get("active_slots_after_reconcile"))
    if slots is not None:
        facts.append(f"核對時活動標的 {slots} 個（掛單與持倉合計）")
    if pnl.get("ok") and pnl.get("pnl") is not None:
        facts.append(f"今日已實現損益 {pnl['pnl']:+.2f} USDT")
    if facts:
        lines.append("• " + "；".join(facts) + "。")
    for key, name in (("cancel", "逾時撤單"), ("daily_halt_cancel", "日虧停機撤單")):
        stats = result.get(key) or {}
        if stats.get("attempted") or stats.get("dry_run"):
            if dry_run:
                lines.append(f"• {name}：預計 {stats.get('dry_run', 0)} 筆，未實際撤單。")
            else:
                lines.append(f"• {name}：已受理 {stats.get('confirmed', 0)} 筆，失敗 {stats.get('failed', 0)} 筆；最終狀態仍需核對。")
    if result.get("post_halt_reconcile_ok") is False:
        lines.append("• 日虧撤單後核對失敗，活動數量尚未確認。")
    if result.get("margin_skipped"):
        lines.append(f"• 保證金不足，略過 {len(result['margin_skipped'])} 個標的。")
    if "HALT_STABLECOIN_ANOMALY" in (result.get("alerts") or []):
        lines.append("• 疑似穩定幣的標的已排除，請查看詳細紀錄。")
    return "\n".join(lines)


def cycle_notification_key(result: Dict[str, Any], summary: str) -> str:
    """比較摘要及交易識別／持倉數量；不將每輪查詢時間當作新通知。"""
    def rows(items, fields):
        return sorted(json.dumps({k: item.get(k) for k in fields}, sort_keys=True, default=str)
                      for item in items or [])

    protection = result.get("protection") or {}
    evidence = {
        "summary": summary,
        "day": now_taipei().date().isoformat(),
        "positions": rows((protection.get("verified") or []) + (protection.get("unverified") or []),
                          ("instId", "pos_sz", "complete", "has_tp", "has_sl", "tp_covers_pos", "sl_covers_pos")),
        "placed_clords": sorted(result.get("placed_clords") or []),
    }
    for name in ("cancel", "daily_halt_cancel", "partial_fill_management"):
        evidence[name] = rows((result.get(name) or {}).get("items"),
                              ("instId", "ordId", "clOrdId", "status", "reason", "filled", "confirmed", "ok", "code", "sCode"))
    return json.dumps(evidence, ensure_ascii=False, sort_keys=True)


# Telegram sender is isolated from exchange writes and runs in its own thread.
import sqlite3 as _tg_sqlite
import threading as _tg_threading
import urllib.request as _tg_http
import urllib.error as _tg_http_error
import datetime as _tg_datetime
import re as _tg_re


class _TelegramReporter:
    """Persistent notification outbox; no exchange API or trading-state writes."""
    def __init__(self, root, settings, name, warn, worker=True):
        def value(*keys):
            for source in (os.environ, settings):
                for key in keys:
                    if str(source.get(key) or '').strip():
                        return str(source[key]).strip()
            return ''
        self.token = value('TG_TOKEN', 'TELEGRAM_BOT_TOKEN', 'TELEGRAM_TOKEN')
        self.chat = value('TG_CHAT', 'TELEGRAM_CHAT_ID', 'TG_CHAT_ID')
        self.topic = value('TG_THREAD_ID', 'TELEGRAM_MESSAGE_THREAD_ID')
        if self.topic and (not self.topic.isdigit() or int(self.topic) <= 0):
            raise ValueError('Telegram topic must be a positive integer')
        self.name, self.warn = name, warn
        self.enabled = bool(self.token and self.chat)
        self.lock = _tg_threading.RLock()
        self.wake = _tg_threading.Event()
        self.last_warning = None
        if not self.enabled:
            return
        identity = hashlib.sha256((value('API_KEY', 'api_key', 'apiKey')+'|'+self.token+'|'+self.chat+'|'+self.topic).encode()).hexdigest()[:16]
        self.db = _tg_sqlite.connect(Path(root)/(('Long02' if name=='多單' else 'OPT01')+'_telegram_'+identity+'.sqlite'), timeout=0.2, check_same_thread=False)
        self.db.executescript('''
            CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT);
            CREATE TABLE IF NOT EXISTS fill_marks(ord_id TEXT PRIMARY KEY,qty TEXT);
            CREATE TABLE IF NOT EXISTS outbox(id TEXT PRIMARY KEY,body TEXT,status TEXT,
                attempts INTEGER,next_try REAL,message_id TEXT);
            CREATE TABLE IF NOT EXISTS order_notices(ord_id TEXT PRIMARY KEY,identity TEXT,
                reason TEXT,cancel_started INTEGER,terminal INTEGER,next_check REAL);
        ''')
        with self.db:
            self.db.execute('insert or ignore into meta values(?,?)', ('started_ms', str(int(time.time()*1000))))
            self.db.execute("update outbox set status='pending' where status='sending' and next_try<=?", (time.time(),))
        self.started_ms = int(self.db.execute("select v from meta where k='started_ms'").fetchone()[0])
        with self.db:
            self.db.execute('insert or ignore into meta values(?,?)', ('order_notices_started_ms',str(int(time.time()*1000))))
        self.order_notices_started_ms = int(self.db.execute("select v from meta where k='order_notices_started_ms'").fetchone()[0])
        if worker:
            _tg_threading.Thread(target=self._worker, daemon=True, name='telegram-'+name).start()

    def _warn(self, message):
        message = str(message)
        for secret in (self.token, self.chat):
            if secret:
                message = message.replace(secret, '[隱藏]')
        if message != self.last_warning:
            self.last_warning = message
            try:
                self.warn(message)
            except Exception:
                pass

    def event(self, key, message, event_ms=None):
        if not self.enabled:
            return
        try:
            if event_ms is not None and int(event_ms) < self.started_ms:
                return  # 首次啟用前舊紀錄不補發；之後重啟保留既有追蹤起點。
            with self.lock, self.db:
                self.db.execute('insert or ignore into outbox values(?,?,?,?,?,?)',
                                (str(key), str(message)[:3900], 'pending', 0, 0, ''))
            self.wake.set()
        except Exception as exc:
            self._warn('Telegram 通知暫存失敗：'+type(exc).__name__+'；交易流程不受影響。')

    def order(self, row):
        """Caller must first verify original entry order ownership and direction."""
        if not self.enabled:
            return
        try:
            from decimal import Decimal
            oid = str(row.get('ordId') or '')
            qty = Decimal(str(row.get('accFillSz') or '0'))
            total = Decimal(str(row.get('sz') or '0'))
            stamp = int(row.get('fillTime') or 0)
            if stamp <= 0:
                stamp = int(row.get('uTime') or 0)
            if not oid or not qty.is_finite() or not total.is_finite() or not 0 < qty <= total or stamp <= 0:
                return
            with self.lock, self.db:
                previous = self.db.execute('select qty from fill_marks where ord_id=?', (oid,)).fetchone()
                if previous and qty <= Decimal(previous[0]):
                    return
                q = format(qty.normalize(), 'f')
                if stamp >= self.started_ms:
                    status = '全部成交' if qty == total else '部分成交'
                    average = str(row.get('avgPx') or '待核對')
                    when = _tg_datetime.datetime.fromtimestamp(stamp/1000, _tg_datetime.timezone(_tg_datetime.timedelta(hours=8))).strftime('%m/%d %H:%M:%S')
                    key = 'fill:'+oid+':'+q
                    event_id = hashlib.sha256(key.encode()).hexdigest()[:8]
                    message = f'{self.name}｜{status}\n{row.get("instId", "未知標的")}\n累計成交 {q} 張｜均價 {average}\n台北 {when}｜事件 {event_id}'
                    self.db.execute('insert or ignore into outbox values(?,?,?,?,?,?)', (key,message,'pending',0,0,''))
                self.db.execute('insert or replace into fill_marks values(?,?)', (oid,q))
            self.wake.set()
        except Exception as exc:
            self._warn('Telegram 成交通知紀錄失敗：'+type(exc).__name__+'；詳情待下輪核對。')

    def observe_order(self, row, reason='', cancel_started=False):
        """Only caller-verified own entry orders; notification state never controls trades."""
        if not self.enabled:
            return
        try:
            from decimal import Decimal
            oid, inst, cid = (str(row.get(k) or '') for k in ('ordId','instId','clOrdId'))
            expected = 'buy' if self.name == '多單' else 'sell'
            direction = 'long' if self.name == '多單' else 'short'
            if not all((oid, inst, cid)) or row.get('side') != expected or (row.get('posSide') or 'net') not in (direction,'net'):
                return
            identity = {k:row.get(k,'') for k in ('ordId','instId','clOrdId','side','posSide','tdMode')}
            identity['posSide'] = identity['posSide'] or 'net'
            now = time.time()
            terminal = row.get('state') in ('filled','canceled','mmp_canceled')
            with self.lock, self.db:
                self.db.execute('insert or ignore into order_notices values(?,?,?,?,?,?)',
                                (oid,json.dumps(identity),reason,int(cancel_started),0,now+30))
                saved = self.db.execute('select identity,reason,cancel_started,terminal from order_notices where ord_id=?',(oid,)).fetchone()
                old = json.loads(saved[0])
                if any(old.get(k)!=identity.get(k) for k in ('instId','clOrdId','side','posSide')):
                    return
                why = saved[1] or reason or '交易所回報撤單，原因未確認'
                requested = bool(saved[2] or cancel_started)
                self.db.execute('update order_notices set reason=?,cancel_started=?,next_check=? where ord_id=?',
                                (saved[1] or reason,int(requested),now+30,oid))
                def put(kind, body):
                    key = kind+':'+oid
                    event_id = hashlib.sha256(key.encode()).hexdigest()[:8]
                    self.db.execute('insert or ignore into outbox values(?,?,?,?,?,?)',
                                    (key,self.name+'｜'+body+'\n事件 '+event_id,'pending',0,0,''))
                created = int(row.get('cTime') or 0)
                if created >= self.order_notices_started_ms:
                    label = '掛單已受理（查單確認）' if terminal else '掛單已受理（尚未確認成交）'
                    body = label+'\n'+inst+'\n價格 '+str(row.get('px') or '待核對')+'｜委託 '+str(row.get('sz') or '待核對')+' 張'
                    attach = (row.get('attachAlgoOrds') or [{}])[0]
                    if attach.get('tpTriggerPx') and attach.get('slTriggerPx'):
                        body += '\n止盈 '+str(attach['tpTriggerPx'])+'｜止損 '+str(attach['slTriggerPx'])
                    put('accepted',body)
                if terminal and not saved[3]:
                    if row.get('accFillSz') in (None,'') or row.get('sz') in (None,''):
                        return
                    qty,total = Decimal(str(row.get('accFillSz') or '0')),Decimal(str(row.get('sz') or '0'))
                    if not qty.is_finite() or not total.is_finite() or not 0 <= qty <= total or total <= 0:
                        return
                    updated = int(row.get('uTime') or 0)
                    if updated >= self.order_notices_started_ms:
                        if row['state'] in ('canceled','mmp_canceled'):
                            put('canceled',f'撤單已確認\n{inst}\n已成交 {qty:f} 張｜已撤回 {total-qty:f} 張\n原因：{why}')
                        elif requested:
                            put('cancel-filled',f'撤單核對：已全部成交\n{inst}\n成交 {qty:f} 張｜無剩餘委託可撤\n原因：{why}')
                    self.db.execute('update order_notices set terminal=1 where ord_id=?',(oid,))
            self.wake.set()
        except Exception as exc:
            self._warn('Telegram 掛撤單紀錄失敗：'+type(exc).__name__+'；交易流程不受影響。')

    def cancel_reply(self, row, accepted):
        if not self.enabled:
            return
        try:
            oid = str(row.get('ordId') or '')
            with self.lock:
                saved = self.db.execute('select reason,terminal from order_notices where ord_id=?',(oid,)).fetchone()
            if not saved or saved[1]:
                return
            kind = 'cancel-ack' if accepted else 'cancel-unknown'
            status = '撤單申請已受理，等待確認' if accepted else '撤單未確認，等待查單'
            self.event(kind+':'+oid, f'{self.name}｜{status}\n{row.get("instId")}\n原因：{saved[0]}')
        except Exception as exc:
            self._warn('Telegram 撤單回報暫存失敗：'+type(exc).__name__)

    def poll_orders(self, fetch):
        """Bounded read-only reconciliation after trading management; no resubmits."""
        if not self.enabled:
            return
        try:
            with self.lock:
                due = self.db.execute('select ord_id,identity from order_notices where terminal=0 and next_check<=? order by next_check limit 3',(time.time(),)).fetchall()
            for oid, raw in due:
                with self.lock, self.db:
                    self.db.execute('update order_notices set next_check=? where ord_id=?',(time.time()+60,oid))
                try:
                    identity = json.loads(raw)
                    row = fetch(identity)  # Fetch exact ordId, never infer canceled from absence.
                    if not isinstance(row,dict) or any(str(row.get(k) or ('net' if k=='posSide' else '')) != str(identity.get(k) or ('net' if k=='posSide' else '')) for k in ('ordId','instId','clOrdId','side','posSide')):
                        raise ValueError('order identity mismatch')
                    self.observe_order(row)
                    self.order(row)
                except Exception:
                    self._warn('Telegram 掛撤單狀態暫未確認；保留紀錄，稍後重查。')
        except Exception as exc:
            self._warn('Telegram 掛撤單核對失敗：'+type(exc).__name__)

    def poll_snapshot(self, limit=3):
        """Main thread only (C): snapshot of own registered open orders due for a read-only check.
        next_check is pushed +60 s before the query, as in B; an order not answered waits >= 60 s."""
        if not self.enabled:
            return []
        out = []
        try:
            with self.lock:
                due = self.db.execute('select ord_id,identity from order_notices where terminal=0 and next_check<=? order by next_check limit ?',(time.time(),int(limit))).fetchall()
            for oid, raw in due:
                with self.lock, self.db:
                    self.db.execute('update order_notices set next_check=? where ord_id=?',(time.time()+60,oid))
                try:
                    out.append((oid, dict(json.loads(raw))))
                except Exception:
                    self._warn('Telegram 掛撤單紀錄無法解析；保留紀錄，稍後重查。')
        except Exception as exc:
            self._warn('Telegram 掛撤單核對失敗：'+type(exc).__name__)
        return out

    def poll_apply(self, identity, row):
        """Main thread only (C): apply one exact-ordId worker result to notification records only."""
        if not self.enabled:
            return
        try:
            if not isinstance(row,dict) or any(str(row.get(k) or ('net' if k=='posSide' else '')) != str(identity.get(k) or ('net' if k=='posSide' else '')) for k in ('ordId','instId','clOrdId','side','posSide')):
                raise ValueError('order identity mismatch')
            self.observe_order(row)
            self.order(row)
        except Exception:
            self._warn('Telegram 掛撤單狀態暫未確認；保留紀錄，稍後重查。')

    def poll_unknown(self, oid, reason):
        """Notification layer only (C): state UNKNOWN -> no guessed cancel/fill notice, no trading-state write."""
        if not self.enabled:
            return
        self._warn('Telegram 掛撤單狀態未知（'+str(reason)+'）；不推測撤單或成交，稍後重查。')

    def closed(self, key, inst, net, stamp):
        try:
            from decimal import Decimal
            amount = Decimal(str(net))
            if not amount.is_finite():
                return
            event_id = hashlib.sha256(str(key).encode()).hexdigest()[:8]
            self.event('closed:'+str(key), f'{self.name}｜平倉已核對\n{inst}\n本次持倉淨損益 {amount:+.2f} USDT\n事件 {event_id}', stamp)
        except Exception:
            self._warn('Telegram 平倉通知數值無法核對。')

    def notice(self, message):
        # Existing Long02 HTML messages become plain text; no formatting injection.
        text = _tg_re.sub(r'</?(?:b|code)>', '', str(message))
        day = _tg_datetime.datetime.now(_tg_datetime.timezone(_tg_datetime.timedelta(hours=8))).date().isoformat()
        self.event('notice:'+hashlib.sha256((day+text).encode()).hexdigest(), self.name+'｜'+text)

    def _request(self, method, payload):
        try:
            request = _tg_http.Request('https://api.telegram.org/bot'+self.token+'/'+method,
                data=json.dumps(payload).encode(), headers={'Content-Type':'application/json'}, method='POST')
            with _tg_http.urlopen(request, timeout=8) as response:
                reply = json.loads(response.read())
                return reply if isinstance(reply, dict) else {'ok':False,'description':'回覆格式錯誤'}
        except _tg_http_error.HTTPError as exc:
            try:
                reply = json.loads(exc.read())
                return reply if isinstance(reply, dict) else {'ok':False,'description':'回覆格式錯誤'}
            except Exception:
                return {'ok':False,'error_code':exc.code,'description':'HTTP error'}
        except Exception:
            # Never log exception text: urllib exceptions can contain the bot token URL.
            return {'ok':False,'description':'網路連線或回覆逾時'}

    def _send(self, message):
        payload = {'chat_id':self.chat,'text':message}
        if self.topic:
            payload['message_thread_id'] = int(self.topic)
        return self._request('sendMessage',payload)

    def test(self):
        if not self.enabled:
            self._warn('Telegram 未設定：請檢查 config.json 的 TG_TOKEN 與 TG_CHAT。')
            return False
        me = self._request('getMe',{})
        if not me.get('ok'):
            self._warn('Telegram Bot 身分檢查失敗：'+str(me.get('description','未知原因')))
            return False
        result = me.get('result') or {}
        bot = result.get('username') or result.get('first_name') or '已驗證 Bot'
        sent = self._send(f'{self.name}腳本｜Telegram 連線測試成功\n此訊息由 {bot} 發送；未操作交易所。')
        if not sent.get('ok') or (sent.get('result') or {}).get('message_id') is None:
            self._warn('Telegram 測試發送失敗：'+str(sent.get('description','未知原因')))
            return False
        self._warn('Telegram 測試成功｜'+str(bot)+'｜訊息已送出。')
        return True

    def _drain_one(self):
        with self.lock, self.db:
            self.db.execute("update outbox set status='pending' where status='sending' and next_try<=?", (time.time(),))
            row = self.db.execute("select id,body,attempts from outbox where status='pending' and next_try<=? order by rowid limit 1", (time.time(),)).fetchone()
            if not row:
                return False
            key, message, attempts = row
            changed = self.db.execute("update outbox set status='sending',next_try=? where id=? and status='pending'", (time.time()+60,key)).rowcount
            if not changed:
                return False
        reply = self._send(message)
        with self.lock, self.db:
            if reply.get('ok') and (reply.get('result') or {}).get('message_id') is not None:
                self.db.execute("update outbox set status='sent',message_id=? where id=?", (str(reply['result']['message_id']),key))
                if self.last_warning:
                    self._warn('Telegram 通知發送已恢復。')
                    self.last_warning = None
            else:
                delay = max(30, min(3600, 30*(2**min(attempts,7))), int((reply.get('parameters') or {}).get('retry_after') or 0))
                self.db.execute("update outbox set status='pending',attempts=?,next_try=? where id=?", (attempts+1,time.time()+delay,key))
                self._warn('Telegram 未送達，將自動重試：'+str(reply.get('description','未取得成功回覆')))
        return True

    def _worker(self):
        while True:
            try:
                sent = self._drain_one()
            except Exception as exc:
                self._warn('Telegram 發送程序異常：'+type(exc).__name__)
                sent = False
            if sent:
                time.sleep(1.5)  # Only this daemon waits; never delay the trading loop.
            else:
                self.wake.wait(3)
            self.wake.clear()


TG_REPORTER = None


def _telegram_order_event(method, *args, **kwargs):
    try:
        if TG_REPORTER is not None:
            getattr(TG_REPORTER, method)(*args, **kwargs)
    except Exception:
        pass  # Notifications cannot change trading decisions or retry orders.


def _telegram_order(row):
    try:
        if TG_REPORTER is not None:
            TG_REPORTER.observe_order(row)
            TG_REPORTER.order(row)
    except Exception:
        pass  # A notification must never change trading/ownership decisions.


def _telegram_close(key, inst, net, stamp):
    try:
        if TG_REPORTER is not None:
            TG_REPORTER.closed(key, inst, net, stamp)
    except Exception:
        pass

# End isolated Telegram sender.


def _init_telegram(worker=True):
    global TG_REPORTER
    TG_REPORTER = None
    try:
        settings = json.loads(CONFIG_FILE.read_text(encoding="utf-8-sig")) if CONFIG_FILE.exists() else {}
        TG_REPORTER = _TelegramReporter(SCRIPT_DIR, settings, '空單',
                                       lambda message: log(message, force_console=True), worker=worker)
        message = ('Telegram 設定已載入｜成交與平倉通知已啟用。' if TG_REPORTER.enabled else
                   'Telegram 未設定：請檢查 config.json 的 TG_TOKEN 與 TG_CHAT。')
        log(message, force_console=True)
    except Exception as exc:
        log('Telegram 初始化失敗：'+type(exc).__name__+'；請檢查設定與通知檔案權限。', force_console=True)
    return TG_REPORTER


# 通知補查（C）：唯讀查單移到背景 worker，主迴圈只做不等待的交接，不再於主執行緒等查單回覆。
# 1. 隔離：worker 在自己的執行緒內自建唯讀 client（獨立 HTTP 連線、只准 GET），不共用交易 client 與其鎖，
#    也不開、不讀 SQLite；通知 SQLite 只由主執行緒讀寫（既有 Telegram 發送執行緒照舊，與本 worker 無關）。
#    主迴圈把自己已登記的單做成快照交給 worker；worker 不選單。
# 2. 佇列：請求與結果佇列都有上限；主執行緒只用 put_nowait／get_nowait，滿了就丟棄並計數、該單標成未知。
# 3. 新鮮度：結果帶 req_id 與查詢時間；超過 TTL、已被取代或重複的結果一律丟棄。
# 4. 逾時與重啟：單次查單逾時 2 秒，但它不是硬上限（DNS、分段讀取可超過）；watchdog 偵測卡住、死掉或建立 client 失敗的 worker，
#    以滑動視窗（每 30 分鐘最多 5 次）遞增間隔重啟；restart-limit 要等最舊的重啟滿 30 分鐘，lingering-threads 要等舊執行緒結束，
#    都不保證立即恢復；停用或降級期間每個固定 30 分鐘時間桶最多寫一則告警到 outbox（交界處可能緊接，寫入不等於送達）；
#    被放棄的卡住執行緒最多同時 5 條，每條只計一次。查不到、過期、worker 失效的單只在通知層標成「未知」：不推測撤單／成交，
#    不回寫保護、對帳、日虧或任何交易狀態，也不觸發任何交易動作。
# 5. 速率：限速與 429／50011／50061 退避狀態由 supervisor 持有、跨世代保留（執行緒安全，不碰 SQLite）；
#    同一 supervisor 的各世代共用 _TgPollLimiter，但與交易共用同一把 API key，不是全域協調；limiter 用的是會阻塞的 Lock（臨界區不睡眠），取鎖不保證零等待。
# 6. 舊的同步 _TelegramReporter.poll_orders 原封保留作為 B 的相容參考（舊測試仍呼叫它）；C 的主路徑（_telegram_poll_orders）不使用它。
import queue as _tg_queue
import atexit as _tg_atexit

TG_POLL_REQUEST_TIMEOUT_SECONDS = 2.0     # 單次查單 socket 逾時；不是整筆請求的硬上限
TG_POLL_SNAPSHOT_LIMIT = 3                # 每輪最多交出幾筆到期的單
TG_POLL_QUEUE_MAX = 8                     # 請求／結果佇列上限
TG_POLL_RESULT_TTL_SECONDS = 120.0        # 結果查詢時間超過此值即視為過期
TG_POLL_PENDING_TIMEOUT_SECONDS = 150.0   # 交出後久未回覆即標未知
TG_POLL_STUCK_SECONDS = 30.0              # 單筆查詢超過此值視為 worker 卡住
TG_POLL_RATE_PER_SECOND = 1.0             # worker 查單速率上限
TG_POLL_RATE_BACKOFF_MAX_SECONDS = 60.0   # 限流退避上限
TG_POLL_MAX_RESTARTS = 5                  # 滑動視窗內最多重啟次數
TG_POLL_RESTART_WINDOW_SECONDS = 1800.0   # 滑動視窗長度；因 restart-limit 冷卻時，最舊的重啟滿此時長後才可再重啟（lingering-threads 另需舊執行緒結束）
TG_POLL_MAX_LINGERING = 5                 # 被放棄、仍未結束的舊世代執行緒上限；達上限不再重啟
TG_POLL_ALERT_INTERVAL_SECONDS = 1800.0   # 停用或降級期間，每個固定時間桶最多寫一則告警到 outbox（相鄰兩桶交界可能前後緊接；寫入 outbox 不等於已送達）
TG_POLL_RESTART_BACKOFF_SECONDS = 5.0     # 重啟間隔起點，每次加倍
TG_POLL_JOIN_SECONDS = 1.0                # 關閉時最多等 worker 多久
TG_POLL_LOCK_SKIP_WARN = 3                # C6：補查入口連續幾輪拿不到通知鎖就回報降級並發本機 console 警示（鎖外、不碰 SQLite）
TG_POLL_CONSOLE_QUEUE_MAX = 4             # C7：鎖外 console 警示的交接佇列上限（主執行緒只 put_nowait，滿了丟棄並計數）
TG_POLL_CONSOLE_ATTEMPTS = 3              # C7／C8：同一時間桶內 console 警示最多交接幾次（總數，含第一次；失敗後重試也算在內）
TG_POLL_CONSOLE_POLL_SECONDS = 0.5        # C8／C9：consumer 等佇列的輪詢間隔；不是關閉的硬時限（卡住中的輸出要等它返回）
TG_POLL_SHORT_PENDING_MAX = 1000          # C9：未達門檻短段的待交接段數上限（等下一份忙碌摘要）；超過只計 overflow
_tg_poll_clock = time.monotonic
_TG_POLL_WORKER = None


class _TgPollRateLimited(RuntimeError):
    pass


def _tg_poll_is_rate_limited(text):
    return bool(_tg_re.search(r'(?:HTTP |^)429\b|Too Many Requests|(?:^|: )(?:50011|50061)\b', str(text or '')))


class _TgPollLimiter:
    """Rate cap and 429 backoff shared by every worker generation. Thread-safe; touches no SQLite or trading state."""
    def __init__(self):
        self.lock = _tg_threading.Lock()
        self.next_slot, self.backoff, self.blocked_until = 0.0, 0.0, 0.0

    def blocked(self, now):
        with self.lock:
            return now < self.blocked_until

    def reserve(self, now):
        with self.lock:
            start = max(now, self.next_slot)
            self.next_slot = start + 1.0 / TG_POLL_RATE_PER_SECOND
            return start - now

    def success(self):
        with self.lock:
            self.backoff = 0.0

    def limited(self, now):
        with self.lock:
            self.backoff = min(TG_POLL_RATE_BACKOFF_MAX_SECONDS, max(2.0, self.backoff * 2))
            self.blocked_until = now + self.backoff


class _TgConsoleOut:
    """C7/C8: bounded hand-off of local console warnings to ONE daemon consumer thread (started once, never respawned).
    The main thread only calls offer() (put_nowait, never waits) and close() (sets a flag, never waits). The consumer
    may block inside console/log output; that blocks the consumer, not the main loop. 'accepted' means the console
    callback returned normally; the callback itself may still decide not to print (Long02 console_update dedups).
    Single writer per field: main writes seq/offered/dropped_full/attempt*/closed_pending, the consumer writes
    done_seq/sent_bucket/output_*/close_discarded/exited. The Condition is only for tests/diagnostics (wait_idle)."""
    def __init__(self, name):
        self.queue = _tg_queue.Queue(maxsize=TG_POLL_CONSOLE_QUEUE_MAX)
        self.seq = self.offered = self.dropped_full = 0
        self.inflight_bucket, self.attempt_bucket, self.attempts = None, None, 0
        self.done_seq = self.output_ok = self.output_failed = self.close_discarded = 0
        self.closed_pending = None             # items not yet processed when close() was called (main writes)
        self.sent_bucket, self.exited = None, False
        self.stop = _tg_threading.Event()
        self.cond = _tg_threading.Condition()
        self.thread = _tg_threading.Thread(target=self._run, daemon=True, name='telegram-console-'+str(name))
        self.thread.start()

    def offer(self, bucket, output, message):
        """Main thread: queue one warning for this bucket unless already accepted, in flight, closed or out of
        attempts (TG_POLL_CONSOLE_ATTEMPTS is the TOTAL per bucket, first try included)."""
        if self.stop.is_set():
            return False
        if self.sent_bucket == bucket or (self.inflight_bucket == bucket and self.done_seq < self.seq):
            return False
        if self.attempt_bucket != bucket:
            self.attempt_bucket, self.attempts = bucket, 0
        if self.attempts >= TG_POLL_CONSOLE_ATTEMPTS:
            return False
        try:
            self.queue.put_nowait((self.seq + 1, bucket, output, message))
        except _tg_queue.Full:
            self.dropped_full += 1
            return False
        self.seq += 1
        self.inflight_bucket, self.attempts, self.offered = bucket, self.attempts + 1, self.offered + 1
        return True

    def _finish(self, seq):
        self.done_seq = seq
        with self.cond:
            self.cond.notify_all()

    def _run(self):
        try:
            while not self.stop.is_set():
                try:
                    item = self.queue.get(timeout=TG_POLL_CONSOLE_POLL_SECONDS)
                except _tg_queue.Empty:
                    continue
                if item is None or self.stop.is_set():
                    if item is not None:
                        self.close_discarded += 1
                        self._finish(item[0])
                    break
                seq, bucket, output, message = item
                try:
                    output(message)
                    self.sent_bucket = bucket      # accepted only after the callback returned
                    self.output_ok += 1
                except Exception:
                    self.output_failed += 1        # not accepted; a later skip in the same bucket may retry
                finally:
                    self._finish(seq)
            while True:                            # closed: discard what is left without output, and count it
                try:
                    item = self.queue.get_nowait()
                except _tg_queue.Empty:
                    break
                if item is not None:
                    self.close_discarded += 1
                    self._finish(item[0])
        finally:
            self.exited = True
            with self.cond:
                self.cond.notify_all()

    def wait_idle(self, timeout):
        """Tests/diagnostics only (never called on the main loop): bounded wait for the completion signal."""
        with self.cond:
            return self.cond.wait_for(lambda: self.done_seq >= self.seq or self.exited, timeout)

    def problems(self):
        return self.dropped_full + self.output_failed

    def stats(self):
        return dict(offered=self.offered, dropped_full=self.dropped_full, accepted=self.output_ok, output_ok=self.output_ok,
                    output_failed=self.output_failed, queued=max(self.seq - self.done_seq, 0), sent_bucket=self.sent_bucket,
                    close_discarded=self.close_discarded, closed_pending=self.closed_pending, exited=self.exited)

    def close(self):
        """Never waits: set the stop flag (the consumer sees it within TG_POLL_CONSOLE_POLL_SECONDS after any output in
        progress returns), try a wake-up sentinel, record how many items were still unprocessed."""
        if self.closed_pending is None:
            self.closed_pending = max(self.seq - self.done_seq, 0)
        self.stop.set()
        try:
            self.queue.put_nowait(None)
        except _tg_queue.Full:
            pass


class _TelegramPollWorker:
    """Read-only order lookups for Telegram notices. Never trades, never touches SQLite or trading state."""
    def __init__(self, make_client, query, name):
        self.make_client, self.query, self.name = make_client, query, name
        self.seq = 0
        self.pending = {}      # main thread only: ord_id -> (req_id, identity, submitted_at)
        self.unknown = []      # main thread only: (ord_id, reason)
        self.counts = dict(submitted=0, dropped_requests=0, superseded=0, stale=0, duplicate=0,
                           unknown=0, restarts=0, rate_limited=0, dropped_results=0, lock_skipped=0)
        self.limiter = _TgPollLimiter()   # owned here, shared by all generations
        self.restarts, self.next_restart = 0, 0.0
        self.restart_times, self.abandoned = [], []   # main thread only: sliding window; stuck generations still alive
        self.disabled, self.disabled_reason, self.closed, self.last_exit = False, '', False, ''
        self._unreported_drops = 0
        self.lock_skip_streak = 0          # main thread only (C6): consecutive notice-lock skips
        self.lock_streak_start = None      # main thread only (C8): wall time of the first miss of the current streak
        self.console_reported = 0          # main thread only (C8): console drops+failures already written to the outbox
        self.lock_busy = None              # main thread only (C7): pending aggregate of busy episodes until written to outbox
        self.pending_short_episodes = self.pending_short_skips = self.pending_short_overflow = 0  # main thread only (C9)
        self.general_pending = None        # main thread only (C10): (key, body) of a general alert whose outbox write failed
        self.last_outbox_error = None      # main thread only (C10): (exception type name, wall time) of the last failed write
        self.counts.update(lock_summary_written=0, lock_summary_deferred=0, lock_short_episodes=0, lock_short_skips=0, lock_short_overflow=0,
                           console_alert_written=0, console_alert_deferred=0,
                           # C10: 'deferred' = this bucket already has that row (NOT a failure); '*_db_failed' = the
                           # select/insert raised (row not written, kept pending and retried in a later round)
                           lock_summary_db_failed=0, console_alert_db_failed=0, general_alert_written=0,
                           general_alert_deferred=0, general_alert_db_failed=0, general_alert_superseded=0,
                           outbox_db_failed=0, notice_round_failed=0)
        self.console = _TgConsoleOut(name)  # C7: the only consumer thread for lock-miss console warnings
        self.thread = None
        self._start()

    def _start(self):
        self.stop = _tg_threading.Event()
        self._drops_seen = 0   # main thread only: part of this generation's beat['dropped_results'] already counted
        self.requests = _tg_queue.Queue(maxsize=TG_POLL_QUEUE_MAX)
        self.results = _tg_queue.Queue(maxsize=TG_POLL_QUEUE_MAX)
        self.beat = {'busy_since': None, 'dropped_results': 0, 'exit': ''}
        self.thread = _tg_threading.Thread(target=self._run, args=(self.stop, self.requests, self.results, self.beat),
                                           daemon=True, name='telegram-poll-'+str(self.name))
        self.thread.start()

    def _run(self, stop, requests, results, beat):
        try:
            client = self.make_client()   # own instance, created in this thread
        except Exception:
            beat['exit'] = 'client-init-failed'   # thread ends; the watchdog sees a dead worker and restarts or alerts
            return
        limiter = self.limiter
        while not stop.is_set():
            try:
                item = requests.get(timeout=0.5)
            except _tg_queue.Empty:
                continue
            if item is None or stop.is_set():
                break
            req_id, oid, identity = item
            queried_at, status, reason, row = _tg_poll_clock(), 'unknown', 'query-failed', None
            if limiter.blocked(queried_at):
                reason = 'rate-limit-backoff'
            else:
                wait = limiter.reserve(queried_at)
                if wait > 0 and stop.wait(wait):
                    break
                queried_at = _tg_poll_clock()
                if limiter.blocked(queried_at):
                    reason = 'rate-limit-backoff'
                else:
                    beat['busy_since'] = queried_at
                    try:
                        row = self.query(client, identity, TG_POLL_REQUEST_TIMEOUT_SECONDS)
                        status, reason = 'ok', ''
                        limiter.success()
                    except _TgPollRateLimited:
                        limiter.limited(_tg_poll_clock())
                        reason = 'rate-limited'
                    except Exception:
                        reason = 'query-failed'
                    finally:
                        beat['busy_since'] = None
            if stop.is_set():
                break
            try:
                results.put_nowait(dict(req_id=req_id, ord_id=oid, queried_at=queried_at, status=status, reason=reason, row=row))
            except _tg_queue.Full:
                beat['dropped_results'] += 1

    def _unknown(self, oid, reason):
        self.pending.pop(oid, None)
        self.unknown.append((oid, reason))
        self.counts['unknown'] += 1

    def _flush_drops(self):
        total = int(self.beat.get('dropped_results', 0))
        delta, self._drops_seen = max(total - self._drops_seen, 0), total
        self.counts['dropped_results'] += delta       # cumulative across generations
        self._unreported_drops += delta

    def _try_restart(self, now):
        self.restart_times = [t for t in self.restart_times if now - t < TG_POLL_RESTART_WINDOW_SECONDS]
        self.abandoned = [t for t in self.abandoned if t.is_alive()]
        if len(self.restart_times) >= TG_POLL_MAX_RESTARTS:
            self.disabled, self.disabled_reason = True, 'restart-limit'
            return
        if len(self.abandoned) >= TG_POLL_MAX_LINGERING:
            self.disabled, self.disabled_reason = True, 'lingering-threads'
            return
        if now < self.next_restart:
            if self.disabled:          # C5: caps cleared but backoff still running; do not keep a stale reason
                self.disabled_reason = 'restart-backoff'
            return
        self.disabled, self.disabled_reason = False, ''
        self.restart_times.append(now)
        self.restarts += 1
        self.counts['restarts'] += 1
        self.next_restart = now + TG_POLL_RESTART_BACKOFF_SECONDS * (2 ** (len(self.restart_times) - 1))
        self._flush_drops()
        self._start()

    def supervise(self):
        """Main thread watchdog: never joins or waits on the worker."""
        if self.closed:
            return
        now = _tg_poll_clock()
        self._flush_drops()
        if self.disabled:                  # cooling down: restart-limit waits for the window, lingering-threads for old threads to end
            self._try_restart(now)
            return
        dead = self.thread is None or not self.thread.is_alive()
        busy = self.beat.get('busy_since')
        stuck = busy is not None and now - busy > TG_POLL_STUCK_SECONDS
        why = (self.beat.get('exit') or 'worker-dead') if dead else 'worker-stuck'
        for oid, (_req, _identity, sent) in list(self.pending.items()):
            if dead or stuck or now - sent > TG_POLL_PENDING_TIMEOUT_SECONDS:
                self._unknown(oid, why if (dead or stuck) else 'no-result')
        if not (dead or stuck):
            return
        self.last_exit = why
        self.stop.set()            # abandon this generation; its queues are dropped with it
        if stuck and not dead and not any(t is self.thread for t in self.abandoned):
            self.abandoned.append(self.thread)   # C4: count each stuck thread once (supervise repeats during backoff)
        self._try_restart(now)

    def health(self, include_console=True):
        """Main thread: (kind, reason) while the poll is disabled or degraded, else None. include_console=False (C9 H-1)
        leaves out notice-console-drop, which has its own outbox key, so a deferred console-drop alert can never hide
        a restart / worker-dead reason from the general alert of the same bucket."""
        if self.closed:
            return None
        if self.disabled:
            return ('disabled', self.disabled_reason)
        if self.stop.is_set():
            return ('degraded', self.last_exit or 'worker-restarting')
        if self.lock_skip_streak >= TG_POLL_LOCK_SKIP_WARN:   # C6: the poll entry keeps losing the notice lock
            return ('degraded', 'notice-lock-busy')
        if include_console and self.console.problems() > self.console_reported:  # C8: console hand-off drops/failures not yet in the outbox
            return ('degraded', 'notice-console-drop')
        if any(_tg_poll_clock() - t < TG_POLL_RESTART_WINDOW_SECONDS for t in self.restart_times):
            return ('degraded', self.last_exit or 'worker-restarted')
        return None

    def note_lock_skip(self, now_wall):
        """Main thread (C7): record a skipped round into the fixed-size busy summary (no per-event list)."""
        self.counts['lock_skipped'] += 1
        self.lock_skip_streak += 1
        if self.lock_skip_streak == 1:
            self.lock_streak_start = now_wall       # C8: the summary starts at the first miss, not the threshold miss
        if self.lock_skip_streak < TG_POLL_LOCK_SKIP_WARN:
            return
        b = self.lock_busy
        if b is None:
            b = self.lock_busy = dict(episodes=0, skips=0, max_streak=0, first_ts=self.lock_streak_start or now_wall,
                                      last_ts=now_wall, short_episodes=self.pending_short_episodes,
                                      short_skips=self.pending_short_skips, short_overflow=self.pending_short_overflow)
            # C9: short streaks waiting for a summary move into it; it is kept until written (then cleared)
            self.pending_short_episodes = self.pending_short_skips = self.pending_short_overflow = 0
        if self.lock_skip_streak == TG_POLL_LOCK_SKIP_WARN:
            b['episodes'] += 1
            b['skips'] += TG_POLL_LOCK_SKIP_WARN
        else:
            b['skips'] += 1
        b['max_streak'] = max(b['max_streak'], self.lock_skip_streak)
        b['last_ts'] = now_wall

    def note_lock_won(self):
        """Main thread (C8/C9): the poll entry got the lock; close the current streak. Every short streak (1..WARN-1
        misses) goes into the next busy summary: into the pending summary if there is one, else into a bounded
        hand-off counter that the next summary takes over. Beyond TG_POLL_SHORT_PENDING_MAX episodes only the
        overflow is counted (also carried into the summary)."""
        streak, self.lock_skip_streak, self.lock_streak_start = self.lock_skip_streak, 0, None
        if not 0 < streak < TG_POLL_LOCK_SKIP_WARN:
            return
        self.counts['lock_short_episodes'] += 1
        self.counts['lock_short_skips'] += streak
        b = self.lock_busy
        held = b['short_episodes'] if b is not None else self.pending_short_episodes
        if held >= TG_POLL_SHORT_PENDING_MAX:
            self.counts['lock_short_overflow'] += 1
            if b is not None:
                b['short_overflow'] += 1
            else:
                self.pending_short_overflow += 1
        elif b is not None:
            b['short_episodes'] += 1
            b['short_skips'] += streak
        else:
            self.pending_short_episodes += 1
            self.pending_short_skips += streak

    def stats(self):
        """Main thread (C7): counters for notice-lock skips, the pending busy summary and the console hand-off."""
        out = dict(self.counts, lock_skip_streak=self.lock_skip_streak,
                   lock_busy_pending=dict(self.lock_busy) if self.lock_busy else None,
                   pending_short_episodes=self.pending_short_episodes, pending_short_skips=self.pending_short_skips,
                   pending_short_overflow=self.pending_short_overflow)
        # C10: three separate views. pending = still to be written (retried, nothing lost yet); db failures = writes
        # that raised; drops = items really discarded. deferred=0 does not mean there was no failure.
        out['outbox_pending'] = dict(lock_busy_summary=self.lock_busy is not None,
                                     console_drop=max(0, self.console.problems() - self.console_reported),
                                     general_alert=self.general_pending[0] if self.general_pending else None)
        out['outbox_db_failures'] = dict(total=self.counts['outbox_db_failed'], lock_summary=self.counts['lock_summary_db_failed'],
                                         console_alert=self.counts['console_alert_db_failed'],
                                         general_alert=self.counts['general_alert_db_failed'],
                                         notice_round=self.counts['notice_round_failed'], last_error=self.last_outbox_error)
        cst = self.console.stats()
        out['drops'] = dict(requests=self.counts.get('dropped_requests', 0), results=self.counts.get('dropped_results', 0),
                            console_queue_full=cst['dropped_full'], console_close_discarded=cst['close_discarded'],
                            short_streak_overflow=self.counts['lock_short_overflow'],
                            general_alert_superseded=self.counts['general_alert_superseded'])
        out.update(('console_'+k, v) for k, v in cst.items())
        return out

    def submit(self, oid, identity):
        if oid in self.pending:
            self.counts['duplicate'] += 1
            return
        if self.disabled or self.closed or self.stop.is_set():
            self._unknown(oid, 'worker-unavailable')
            return
        self.seq += 1
        try:
            self.requests.put_nowait((self.seq, oid, dict(identity)))
        except _tg_queue.Full:
            self.counts['dropped_requests'] += 1
            self._unknown(oid, 'queue-full')
            return
        self.pending[oid] = (self.seq, dict(identity), _tg_poll_clock())
        self.counts['submitted'] += 1

    def drain(self):
        out = []
        while True:
            try:
                res = self.results.get_nowait()
            except _tg_queue.Empty:
                return out
            oid = res.get('ord_id')
            slot = self.pending.get(oid)
            if slot is None or slot[0] != res.get('req_id'):
                self.counts['superseded'] += 1
                continue
            if res.get('reason') == 'rate-limited':
                self.counts['rate_limited'] += 1
            if _tg_poll_clock() - float(res.get('queried_at') or 0) > TG_POLL_RESULT_TTL_SECONDS:
                self.counts['stale'] += 1
                self._unknown(oid, 'stale')
            elif res.get('status') != 'ok':
                self._unknown(oid, res.get('reason') or 'query-failed')
            else:
                self.pending.pop(oid, None)
                out.append((oid, slot[1], res.get('row')))

    def new_result_drops(self):
        """Main thread: result-queue drops (all generations) not yet shown to the user."""
        self._flush_drops()
        shown, self._unreported_drops = self._unreported_drops, 0
        return shown

    def take_unknown(self):
        items, self.unknown = self.unknown, []
        return items

    def shutdown(self):
        self.disabled = self.closed = True
        self.console.close()
        self.stop.set()
        try:
            self.requests.put_nowait(None)
        except _tg_queue.Full:
            pass
        if self.thread is not None and self.thread is not _tg_threading.current_thread():
            self.thread.join(TG_POLL_JOIN_SECONDS)


_TG_POLL_RECOVERY = {
    'restart-limit': '恢復條件：30 分鐘滑動視窗內的重啟次數用完；最舊一次重啟滿 30 分鐘、且殘留舊執行緒未達上限時，watchdog 才會再重啟。',
    'lingering-threads': '恢復條件：被放棄的舊查單執行緒仍卡住且已達上限；要等這些舊執行緒結束（數量低於上限）才會再重啟，不會因時間視窗過去而自動恢復；若一直卡住就一直停用，直到程式重啟。',
    'restart-backoff': '恢復條件：停用上限已解除，等重啟退避時間到後由 watchdog 重啟。',
    'client-init-failed': '狀態：建立唯讀查單連線失敗；watchdog 依退避重試，視窗內失敗達上限後改為停用（restart-limit）。',
    'notice-console-drop': '狀態：鎖外 console 警示的交接佇列曾滿或 console 回呼曾失敗；console 恢復後新的警示會再交接，已遺失的不補發。同一時間桶已寫過這類告警時，計數保留到下一桶再寫。',
    'notice-lock-busy': '狀態：補查入口曾連續多輪拿不到通知鎖而略過（被其他執行緒占用）；鎖空出後的回合才恢復收取與交出，忙碌摘要也要等拿到鎖才寫入 outbox（同一時間桶已寫過就保留到下一桶）。鎖被占用期間無法寫入本告警，只能交接一則本機 console 警示（不保證顯示）。',
}


def _tg_poll_alert_text(name, health, recent_restart=False):
    """C5: alert body with a recovery condition that matches the reason (no blanket 'resumes after the window')."""
    kind, reason = health[0], str(health[1])
    if kind == 'disabled':
        state = '已停用'
        recovery = _TG_POLL_RECOVERY.get(reason, '恢復條件：視停用原因而定，不保證自動恢復。')
    else:
        state = '降級（worker 曾失效，已或正在重啟）'
        recovery = _TG_POLL_RECOVERY.get(reason, '狀態：watchdog 依退避重啟 worker；視窗內重啟次數用完會改為停用。')
        if recent_restart:   # C6: worker running again; degraded only because a restart is still inside the 30-min window
            recovery += ('\n目前 worker 執行中；這則是因為最近 30 分鐘視窗內曾重啟（原因見上）。視窗內每個時間桶都可能再發一則，'
                         '不代表現在仍故障；最後一次重啟滿 30 分鐘後停止。')
    return (name+'｜掛撤單通知補查'+state+'\n原因：'+reason+'\n'+recovery+
            '\n重啟後還要補查入口之後成功取得通知鎖，才會重新交出與套用查單結果，不保證立即恢復。'
            '\n新的掛撤單通知可能延遲或標成未知；這只影響通知補查。'
            '\n本告警寫入 outbox 後由既有發送執行緒送出，不保證送達；每個固定 30 分鐘時間桶最多一則，相鄰兩桶交界可能前後緊接。')


def _tg_poll_lock_busy_text(name, busy):
    """C7: outbox text for the aggregated notice-lock-busy summary (times in UTC+8)."""
    fmt = lambda ts: time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(float(ts) + 8 * 3600))
    return (name+'｜掛撤單通知補查曾因通知鎖被占用而略過（notice-lock-busy）'
            '\n累計：'+str(busy['episodes'])+' 段、共 '+str(busy['skips'])+' 輪；最長連續 '+str(busy['max_streak'])+' 輪；'
            '另有未達門檻的短暫略過 '+str(busy.get('short_episodes', 0))+' 段、'+str(busy.get('short_skips', 0))+' 輪'
            +('（超過上限未計入 '+str(busy['short_overflow'])+' 段）' if busy.get('short_overflow') else '')+'；'
            '首次（該段第一輪）'+fmt(busy['first_ts'])+'、最後 '+fmt(busy['last_ts'])+'（台北時間，UTC+8）'
            '\n'+_TG_POLL_RECOVERY['notice-lock-busy']+
            '\n這只影響通知補查；交易路徑上的通知掛鉤仍可能等同一把鎖。略過期間的單沒有被判定為任何終態。'
            '\n本告警寫入 outbox 後由既有發送執行緒送出，不保證送達；同一時間桶已寫過時，摘要保留到下一個時間桶再寫。')


def _tg_poll_console_drop_text(name, st):
    """C8: outbox text for console hand-off problems (cumulative counters)."""
    return (name+'｜掛撤單通知補查的本機 console 警示有遺失（notice-console-drop）'
            '\n累計：交接佇列滿而丟棄 '+str(st['dropped_full'])+' 則、console 回呼失敗 '+str(st['output_failed'])+' 則、'
            '回呼已接受 '+str(st['accepted'])+' 則（接受不等於畫面一定顯示）。'
            '\n'+_TG_POLL_RECOVERY['notice-console-drop']+
            '\n這只影響本機 console 警示，不影響交易；本告警寫入 outbox 後由既有發送執行緒送出，不保證送達。')


def _tg_poll_outbox_write(reporter, key, body):
    """Main thread with the notice lock held (C7/C10). Returns ('written', None) if a new outbox row was inserted now,
    ('exists', None) if this key is already there (same bucket: deferred, not a failure), or ('failed', error type)
    if the select/insert raised (e.g. the outbox SQLite is locked by another connection). Never raises, so one failed
    write cannot skip the other independent alerts of the round. Each statement waits at most the reporter
    connection's busy timeout (existing sqlite3 timeout, 0.2 s); there is no retry loop inside a round."""
    try:
        with reporter.lock:                    # RLock, already held by the caller
            if reporter.db.execute('select 1 from outbox where id=?', (key,)).fetchone() is not None:
                return 'exists', None
            with reporter.db:
                cur = reporter.db.execute('insert or ignore into outbox values(?,?,?,?,?,?)',
                                          (str(key), str(body)[:3900], 'pending', 0, 0, ''))
            if cur.rowcount != 1:
                return 'exists', None
        reporter.wake.set()
        return 'written', None
    except Exception as exc:
        return 'failed', type(exc).__name__


def _tg_poll_note_write(worker, prefix, status, error):
    """Main thread (C10): count one alert write outcome; True only when a row was written."""
    if status == 'written':
        worker.counts[prefix+'_written'] += 1
        return True
    if status == 'exists':
        worker.counts[prefix+'_deferred'] += 1
    else:
        worker.counts[prefix+'_db_failed'] += 1
        worker.counts['outbox_db_failed'] += 1
        worker.last_outbox_error = (error, time.time())
    return False


def _tg_poll_make_client(trading):
    """Copy credentials in the main thread; the worker builds its own GET-only OkxClient (own requests.Session)."""
    creds = (str(trading.api_key), str(trading.secret_key), str(trading.passphrase), bool(trading.demo))
    return lambda: OkxClient(creds[0], creds[1], creds[2], demo=creds[3], allow_trading=False)


def _tg_poll_query(client, identity, timeout):
    response = client.private_req('GET','/api/v5/trade/order',
                                  {'instId':identity['instId'],'ordId':identity['ordId']},
                                  timeout=(timeout, timeout))
    if str(response.get('code')) in ('50011','50061') or _tg_poll_is_rate_limited(response.get('msg') if response.get('transport_error') else ''):
        raise _TgPollRateLimited('rate limited')
    rows = response.get('data') or []
    if response.get('code') != '0' or len(rows) != 1:
        raise ValueError('order query unavailable')
    return rows[0]


def _telegram_poll_orders(client):
    """Main loop (C): hand off and collect only; never waits for an order query, never waits for the notice lock."""
    global _TG_POLL_WORKER
    reporter = TG_REPORTER
    if reporter is None or not getattr(reporter, 'enabled', False):
        return
    try:
        worker = _TG_POLL_WORKER
        if worker is None:
            worker = _TG_POLL_WORKER = _TelegramPollWorker(_tg_poll_make_client(client), _tg_poll_query, reporter.name)
            _tg_atexit.register(worker.shutdown)
        worker.supervise()
        # 補查入口不排隊等通知鎖：鎖被別的執行緒（例如發送執行緒）占用時，本輪略過，下一輪再收取與交出。
        # 這只涵蓋補查入口；交易路徑上的 observe_order／cancel_reply／order／closed 仍會等同一把鎖（既有行為，未修）。
        if not reporter.lock.acquire(blocking=False):
            now_wall = time.time()
            worker.note_lock_skip(now_wall)
            if worker.lock_skip_streak >= TG_POLL_LOCK_SKIP_WARN:
                # C7：鎖外的本機警示只交接給單一 console 執行緒（put_nowait，不等待）；每個固定時間桶最多顯示一則，
                # 輸出成功才算顯示；拿到鎖不會重置這個去重狀態。
                worker.console.offer(int(now_wall // TG_POLL_ALERT_INTERVAL_SECONDS), reporter.warn,
                                     reporter.name+'｜掛撤單通知補查已連續 '+str(worker.lock_skip_streak)+
                                     ' 輪拿不到通知鎖而略過（notice-lock-busy）。鎖空出前無法寫入 Telegram 告警，只能顯示這則本機警示；'
                                     '交易路徑上的通知掛鉤仍可能等同一把鎖。')
            return
        worker.note_lock_won()
        handoff_failed = None   # C11：記下收取／交出失敗的例外型別；警示等釋放通知鎖後才輸出
        try:
            try:   # C10：通知收取／交出失敗（例如 outbox SQLite 被鎖）不再跳過同輪的獨立告警
                for _oid, identity, row in worker.drain():
                    reporter.poll_apply(identity, row)
                for oid, identity in reporter.poll_snapshot(TG_POLL_SNAPSHOT_LIMIT):
                    worker.submit(oid, identity)
                drops = worker.new_result_drops()
                if drops:
                    reporter._warn('Telegram 補查結果佇列已滿，丟棄 '+str(drops)+' 筆結果；相關單將標成未知，稍後重查。')
                for oid, reason in worker.take_unknown():
                    reporter.poll_unknown(oid, reason)
            except Exception as exc:
                worker.counts['notice_round_failed'] += 1
                worker.last_outbox_error = (type(exc).__name__, time.time())
                handoff_failed = type(exc).__name__   # C11：不在持鎖時同步輸出 _warn（console／log 檔沒有時限）
            bucket = int(time.time() // TG_POLL_ALERT_INTERVAL_SECONDS)
            # C7／C10：忙碌摘要用自己的 key；只有真的新增一列才清除；同桶已有＝deferred，寫入失敗＝db_failed，兩者都保留待寫
            if worker.lock_busy:
                st, err = _tg_poll_outbox_write(reporter, 'poll-alert:degraded:notice-lock-busy:'+str(bucket),
                                                _tg_poll_lock_busy_text(reporter.name, worker.lock_busy))
                if _tg_poll_note_write(worker, 'lock_summary', st, err):
                    worker.lock_busy = None
            # C8／C10：console 交接丟棄／輸出失敗，每桶最多一則；沒寫成就保留到之後的回合
            if worker.console.problems() > worker.console_reported:
                problems = worker.console.problems()
                st, err = _tg_poll_outbox_write(reporter, 'poll-alert:degraded:notice-console-drop:'+str(bucket),
                                                _tg_poll_console_drop_text(reporter.name, worker.console.stats()))
                if _tg_poll_note_write(worker, 'console_alert', st, err):
                    worker.console_reported = problems
            # 一般停用／降級告警：每個固定時間桶最多一則（insert or ignore 去重；交界處可能緊接），寫進既有 outbox，由發送執行緒送出，不保證送達。
            # C9 H-1：不含 notice-console-drop。C10：寫入失敗時保留這一則（只留最新一則，被取代的計 superseded）到之後的回合重試。
            health = worker.health(include_console=False)
            if health:
                recent = (health[0] == 'degraded' and health[1] != 'notice-lock-busy' and not worker.stop.is_set()
                          and worker.thread is not None and worker.thread.is_alive())
                item = ('poll-alert:'+health[0]+':'+str(bucket), _tg_poll_alert_text(reporter.name, health, recent))
                if worker.general_pending and worker.general_pending[0] != item[0]:
                    worker.counts['general_alert_superseded'] += 1
            else:
                item = worker.general_pending
            if item:
                st, err = _tg_poll_outbox_write(reporter, item[0], item[1])
                _tg_poll_note_write(worker, 'general_alert', st, err)
                worker.general_pending = item if st == 'failed' else None
        finally:
            reporter.lock.release()
            if handoff_failed is not None:   # C11：鎖已釋放；_telegram_order_event 自己吞例外，不影響已記的失敗計數
                _telegram_order_event('_warn', 'Telegram 掛撤單補查交接失敗：'+handoff_failed+'；交易流程不受影響。')
    except Exception as exc:
        _telegram_order_event('_warn', 'Telegram 掛撤單補查交接失敗：'+type(exc).__name__+'；交易流程不受影響。')


def main(argv=None) -> int:
    global CONSOLE_VERBOSE
    parser = argparse.ArgumentParser(description=f"OPT01 空單 {SCRIPT_VERSION}；--live 啟動實盤，--check 唯讀")
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--live", action="store_true", help="啟動真實OKX交易")
    modes.add_argument("--check", "--dry-run", dest="check", action="store_true", help="僅查詢與列候選，禁止POST")
    modes.add_argument("--telegram-test", action="store_true", help="只測試 Telegram，不連線交易所")
    parser.add_argument("--profile", choices=["R1", "R2"], default=PROFILE)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--exclude-file", default=None)
    parser.add_argument("--verbose", action="store_true", help="每輪顯示詳細紀錄；預設摘要僅在內容或交易狀態變更時顯示")
    args = parser.parse_args(argv)
    CONSOLE_VERBOSE = args.verbose
    if args.telegram_test:
        reporter = _init_telegram(worker=False)
        return 0 if reporter and reporter.test() else 2
    EXCLUDED_BASES.update(load_exclude_file(args.exclude_file))
    api_key, secret, passphrase = load_config_credentials()
    if not (api_key and secret and passphrase):
        print("缺少同目錄config.json的API_KEY / SECRET_KEY / PASSPHRASE；未啟動。")
        return 2
    if requests is None:
        print("缺少requests套件，請先安裝requirements.txt。")
        return 2
    client = OkxClient(api_key, secret, passphrase, demo=False, allow_trading=args.live)
    log(f"OPT01 空單啟動｜{'實盤交易' if args.live else '唯讀檢查'}｜方案 {args.profile}", force_console=True)
    if args.live:
        _init_telegram()
    last_notification = None                 # 每次啟動先顯示一次；不寫入交易 state
    while True:
        try:
            result = run_cycle(client, args.profile, dry_run=not args.live)
            log(json.dumps(result, ensure_ascii=False, default=str))
            summary = format_cycle_summary(result, dry_run=not args.live)
            notification = ("cycle", cycle_notification_key(result, summary))
            log(summary, force_console=notification != last_notification)
            last_notification = notification
        except KeyboardInterrupt:
            log("已停止程式；交易所既有委託及保護單保留。", force_console=True)
            return 0
        except Exception as exc:
            log(f"本輪失敗，未開後續新單：{type(exc).__name__}: {exc}")
            notification = ("error", type(exc).__name__, str(exc))
            log("本輪執行異常，已停止後續開單；請查看 opt01_live.log。",
                force_console=notification != last_notification)
            last_notification = notification
            if args.once or args.check:
                return 2
        if args.live:
            _telegram_poll_orders(client)
        if args.once or args.check:
            return 0
        time.sleep(MANAGE_INTERVAL_SECONDS)


if __name__ == "__main__":
    raise SystemExit(main())
