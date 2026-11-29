"""Long02 實盤候選：掃破收復後最多 6 根 4H 分時確認，限價做多。
明確啟動：python Long02.py --live；唯讀檢查：python Long02.py --check。
同目錄 config.json 使用 API_KEY/SECRET_KEY/PASSPHRASE；10x 全倉。
專用狀態 Long02_live.sqlite 與 Long02_risk.sqlite 勿刪除。禁止認領外部或舊版訂單。
只完成隔離合成測試；未執行真實帳戶驗收、不是實盤獲利保證。
"""
import argparse
import base64
import hashlib
import hmac
import json
import os
import queue
import sys
import sqlite3
import threading
import time
from datetime import datetime, timezone, timedelta
from decimal import Decimal as D, ROUND_DOWN
from pathlib import Path
from statistics import mean
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError

# Long02 專用風控模組（與本檔同目錄）
sys.path.insert(0, str(Path(__file__).resolve().parent))
import long02_risk as SR  # noqa: E402

ROOT = Path(__file__).resolve().parent
HOST = 'https://www.okx.com'
H4 = 14_400_000
DAY = 86_400_000
PREFIX = 'L02V1'
ZERO = D(0)
# [SR] 版本字串；啟動時另計算本檔與 long02_risk.py 的 sha256 一併寫入日誌
VERSION = SR.SR_VERSION
DISPLAY_VERSION = 'Long02-QUIET-ZH-1.2-ORDER-NOTICES-NOTICE-WORKER-C11'
STRATEGY = SR.strategy_for_prefix(PREFIX)

# 風控（v3）。原版是固定 5000U 名義 → 每筆風險固定 300U，且完全沒有總量上限。
# 這裡改成「固定風險金額」並加上總量天花板。全部可用環境變數覆蓋。
def _num(name, default):
    """環境變數轉 Decimal，錯誤時給出可讀訊息而不是 InvalidOperation。"""
    raw = os.getenv(name, default)
    try:
        value = D(str(raw).strip())
        if not value.is_finite():
            raise ValueError('非有限數值')
        return value
    except Exception:
        raise SystemExit(f'環境變數 {name}={raw!r} 不是有效數字') from None


RISK_PER_TRADE = _num('RISK_PER_TRADE_USDT', '150')      # 每筆最大虧損 U
MAX_TOTAL_RISK = _num('MAX_TOTAL_RISK_USDT', '1800')     # [SR] 全部未平倉風險上限 U (= 12 × 150，原 3600)
DAILY_LOSS_LIMIT = _num('DAILY_LOSS_LIMIT_USDT', '600')  # 單日已實現虧損上限 (= 4 × 每筆)
# 未成交掛單存活時數。到期自動撤單，釋放名額。
try:
    ORDER_TTL_HOURS = float(os.getenv('ORDER_TTL_HOURS', '48'))
except ValueError:
    raise SystemExit('ORDER_TTL_HOURS 必須是數字') from None
if not 0.5 <= ORDER_TTL_HOURS <= 168:
    raise SystemExit('ORDER_TTL_HOURS 必須介於 0.5 與 168 小時')
ORDER_TTL_MS = int(ORDER_TTL_HOURS * 3_600_000)
# 附加 TP/SL 生效前的觀察窗（秒）。父單部分成交時，OKX 可能還沒建立
# attachAlgoOrds；這段時間內不要撤餘單、也不要平倉。
try:
    PROTECTION_GRACE_SECONDS = float(os.getenv('PROTECTION_GRACE_SECONDS', '600'))
except ValueError:
    raise SystemExit('PROTECTION_GRACE_SECONDS 必須是數字') from None

# 連續虧損暫停：連虧 N 筆後停止開新倉 M 小時。
# LOSS_STREAK_LIMIT=0 可停用連虧暫停。
try:
    LOSS_STREAK_LIMIT = int(os.getenv('LOSS_STREAK_LIMIT', '3'))
    LOSS_STREAK_PAUSE_HOURS = float(os.getenv('LOSS_STREAK_PAUSE_HOURS', '24'))
except ValueError:
    raise SystemExit('LOSS_STREAK_LIMIT / LOSS_STREAK_PAUSE_HOURS 必須是數字') from None
if LOSS_STREAK_LIMIT < 0 or LOSS_STREAK_PAUSE_HOURS < 0:
    raise SystemExit('LOSS_STREAK_* 不可為負')
LOSS_STREAK_PAUSE_MS = int(LOSS_STREAK_PAUSE_HOURS*3_600_000)
if not 0 <= PROTECTION_GRACE_SECONDS <= 1800:
    raise SystemExit('PROTECTION_GRACE_SECONDS 必須介於 0 與 1800 秒')
TP_PCT = _num('TP_PCT', '0.025')
SL_PCT = _num('SL_PCT', '0.04')
if not (D(0) < TP_PCT < D(1) and D(0) < SL_PCT < D(1)):
    raise SystemExit('TP_PCT / SL_PCT 必須介於 0 與 1')
STOP_DIST = _num('STOP_DIST_PCT', str(SL_PCT))           # 與 SL_PCT 保持一致
# [SR] 張數成本：進場 post_only = maker；止損 slOrdPx=-1 市價 = taker；另預留止損滑價。
MAKER_FEE_RATE = _num('MAKER_FEE_RATE', '0.0002')
TAKER_FEE_RATE = _num('TAKER_FEE_RATE', '0.0005')
SLIPPAGE_PCT = _num('SLIPPAGE_PCT', '0.0005')
SIZE_INCLUDE_COSTS = True
if any(v < 0 for v in (MAKER_FEE_RATE,TAKER_FEE_RATE,SLIPPAGE_PCT)):
    raise SystemExit('成本預算不可為負')
# 濾網方向維持不變：多單只在價格高於 EMA60 時掛單，不在跌勢中接刀
try:
    LOOKBACK_BARS = int(os.getenv('LOOKBACK_BARS', '24'))
except ValueError:
    raise SystemExit('LOOKBACK_BARS 必須是整數') from None
if not 5 <= LOOKBACK_BARS <= 180:
    raise SystemExit('LOOKBACK_BARS 必須介於 5 與 180')

RSI_LO = _num('RSI_LO', '55')
RSI_HI = _num('RSI_HI', '85')
if not (D(0) <= RSI_LO < RSI_HI <= D(100)):
    raise SystemExit('RSI_LO / RSI_HI 必須介於 0 與 100 且 RSI_LO < RSI_HI')

ENTRY_LEVEL = D('0.618')  # 舊相依欄位，不參與 Long02 支撐限價
if not (D(0) < ENTRY_LEVEL < D(1)):
    raise SystemExit('ENTRY_LEVEL 必須介於 0 與 1')
try:
    MAX_OPEN_TRADES = int(os.getenv('MAX_OPEN_TRADES', '12'))
    MAX_NEW_ENTRIES_PER_DAY = int(os.getenv('MAX_NEW_ENTRIES_PER_DAY', '100'))
except ValueError:
    raise SystemExit('MAX_OPEN_TRADES / MAX_NEW_ENTRIES_PER_DAY 必須是整數') from None
if not (D(0) < RISK_PER_TRADE and D(0) < MAX_TOTAL_RISK
        and D(0) <= DAILY_LOSS_LIMIT
        and D(0) < STOP_DIST < D(1) and MAX_OPEN_TRADES > 0 and MAX_NEW_ENTRIES_PER_DAY >= 0):
    raise SystemExit('風控參數不合法：金額需為正、STOP_DIST_PCT 需介於 0 與 1、'
                     'MAX_OPEN_TRADES > 0、MAX_NEW_ENTRIES_PER_DAY >= 0')


default_notional = min(MAX_OPEN_TRADES * RISK_PER_TRADE / STOP_DIST,
                       MAX_TOTAL_RISK / max(STOP_DIST, SL_PCT))
MAX_TOTAL_NOTIONAL = _num('MAX_TOTAL_NOTIONAL_USDT', str(default_notional))
if not MAX_TOTAL_NOTIONAL.is_finite() or MAX_TOTAL_NOTIONAL <= 0:
    raise SystemExit('MAX_TOTAL_NOTIONAL_USDT 必須是有限正數')

EXCLUDED_BASES = frozenset({'BTC', 'ETH', 'XAU', 'USDC'})


def is_excluded(inst):
    return inst.partition('-')[0].upper() in EXCLUDED_BASES


LOG_DIR = Path(os.getenv('LONG02_LOG_DIR') or (ROOT / 'Long02_logs'))
_log_lock = threading.Lock()
_log_warned = False
CONSOLE_VERBOSE = False
_console_last = {}
_console_lock = threading.Lock()


def console_update(message, key='cycle'):
    """僅去重畫面通知；不改交易狀態、Telegram 或檢查頻率。"""
    with _console_lock:
        if _console_last.get(key) == message:
            return
        _console_last[key] = message
        stamp = datetime.now(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S CST')
        print(f'[{stamp}] {message}', flush=True)


def log(*args, console=None, event_key='cycle'):
    """詳細訊息完整寫檔；預設僅指定的摘要／事件上畫面，--verbose 顯示全部。"""
    global _log_warned
    stamp = datetime.now().astimezone().isoformat(timespec='seconds')
    if CONSOLE_VERBOSE:
        print(stamp, *args, flush=True)
    elif console is not None:
        console_update(console, event_key)
    line = ' '.join([stamp, f'[{VERSION}]'] + [str(a) for a in args])
    try:
        with _log_lock:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            with open(LOG_DIR / f'{PREFIX}_{SR.taipei_day()}.log', 'a', encoding='utf-8') as fh:
                fh.write(line + '\n')
    except Exception as exc:
        if not _log_warned:
            _log_warned = True
            print('日誌寫檔失敗', type(exc).__name__, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- Telegram 通知
# 只送出「值得知道」的事件（掛單、成交、停損、風控觸發），不送一般掃描訊息。
#
# 設定優先序：
#   1. 環境變數 TG_TOKEN / TG_CHAT
#   2. config.json 的 TG_TOKEN / TG_CHAT（與 API_KEY 放同一個檔）
# 兩者都沒設 → 靜默停用，不影響交易。
def _cfg_value(settings, *names):
    """從 config.json 取值（先環境變數）。"""
    for n in names:
        v = os.getenv(n)
        if v and str(v).strip():
            return str(v).strip()
    for n in names:
        v = settings.get(n)
        if v and str(v).strip():
            return str(v).strip()
    return ''


_API_SETTINGS = {}


def _load_api_settings():
    """只為了讀 TG_TOKEN/TG_CHAT，把 config.json 內容快取起來備用。"""
    for candidate in (ROOT / 'config.json',):
        try:
            if candidate.is_file():
                data = json.loads(candidate.read_text(encoding='utf-8-sig'))
                if isinstance(data, dict):
                    return data
        except Exception:
            continue
    return {}


# [SR] 匯入時不讀 config.json（離線測試安全），main() 才呼叫 _init_telegram()。
TG_TOKEN = TG_CHAT = ''
TG_ENABLED = False


def _init_telegram(worker=True):
    global _API_SETTINGS, TG_TOKEN, TG_CHAT, TG_ENABLED, TG_REPORTER
    TG_REPORTER = None
    TG_ENABLED = False
    try:
        _API_SETTINGS = _load_api_settings()
        TG_REPORTER = _TelegramReporter(ROOT, _API_SETTINGS, '多單',
                                       lambda message: log(message, console=message), worker=worker)
        TG_TOKEN, TG_CHAT, TG_ENABLED = TG_REPORTER.token, TG_REPORTER.chat, TG_REPORTER.enabled
        message = ('Telegram 設定已載入｜成交與平倉通知已啟用。' if TG_ENABLED else
                   'Telegram 未設定：請檢查 config.json 的 TG_TOKEN 與 TG_CHAT。')
        log(message, console=message)
    except Exception as exc:
        message = 'Telegram 初始化失敗：'+type(exc).__name__+'；請檢查設定與通知檔案權限。'
        log(message, console=message)
    return TG_REPORTER


def notify(text):
    """Existing notices use the durable sender; never wait for Telegram in trading."""
    try:
        if TG_REPORTER is not None:
            TG_REPORTER.notice(text)
    except Exception:
        pass


class APIError(RuntimeError):
    pass


class SizeLimitRejected(APIError):
    pass


class Exchange:
    def __init__(self, config, read_only=False):
        self.config = config
        self.read_only = read_only

    def call(self, path, params=None, body=None, private=True, timeout=10):
        if body is not None and self.read_only:
            raise APIError('唯讀模式禁止任何 POST')
        route = '/api/v5/' + path
        if params:
            route += '?' + urlencode(params)
        method = 'GET' if body is None else 'POST'
        payload = '' if body is None else json.dumps(body, separators=(',', ':'))
        headers = {'Content-Type': 'application/json', 'User-Agent': 'Long02/1'}
        if private:
            stamp = datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
            message = (stamp + method + route + payload).encode()
            sig = hmac.new(self.config['SECRET_KEY'].encode(), message, hashlib.sha256).digest()
            headers.update({'OK-ACCESS-KEY': self.config['API_KEY'], 'OK-ACCESS-TIMESTAMP': stamp,
                            'OK-ACCESS-SIGN': base64.b64encode(sig).decode(), 'OK-ACCESS-PASSPHRASE': self.config['PASSPHRASE']})
        request = Request(HOST + route, headers=headers, method=method, data=payload.encode() if payload else None)
        try:
            with urlopen(request, timeout=timeout) as response:
                out = json.load(response)
        except HTTPError as e:
            raise APIError(f'{path} HTTP {e.code}: {e.read(500).decode(errors="replace")}') from e
        if path=='trade/order' and body and body.get('ordType')=='post_only':
            rows = out.get('data')
            if isinstance(rows,list) and len(rows)==1 and isinstance(rows[0],dict):
                row = rows[0]
                if str(row.get('sCode'))=='51004' and row.get('ordId')=='' and row.get('clOrdId')==body.get('clOrdId'):
                    raise SizeLimitRejected(row.get('sMsg') or '51004')
        if out.get('code') != '0':
            raise APIError(f'{path}: {out.get("code")} {out.get("msg")} {str(out.get("data"))[:300]}')
        for item in out['data']:
            if isinstance(item, dict) and item.get('sCode', '0') != '0':
                raise APIError(f'{path}: {item.get("sCode")} {item.get("sMsg")}')
        return out['data']

    def pages(self, path, params, key):
        rows = []
        params = dict(params, limit=100)
        while True:
            page = self.call(path, params)
            rows.extend(page)
            if len(page) < 100:
                return rows
            cursor = page[-1][key]
            if cursor == params.get('after'):
                raise RuntimeError('分頁未前進')
            params['after'] = cursor


def indicators(prices):
    ema = mean(prices[:60])
    for price in prices[60:]:
        ema += (price-ema)*2/61
    moves = [b-a for a,b in zip(prices,prices[1:])]
    gain = mean(max(0,v) for v in moves[:14])
    loss = mean(max(0,-v) for v in moves[:14])
    for v in moves[14:]:
        gain = (gain*13+max(0,v))/14
        loss = (loss*13+max(0,-v))/14
    return ema, 100*gain/(gain+loss) if gain+loss else 50.


def align(value, tick):
    return (value/tick).to_integral_value(rounding=ROUND_DOWN)*tick


def price_targets(avg, tick):
    return align(avg*(D(1)+TP_PCT),tick), align(avg*(D(1)-SL_PCT),tick)


def evaluate_long02(rows4, daily_rows, bar, tick):
    """純函式；回建最多 6 棒事件並只回傳當前 bar 的候選。

    每個歷史決策點僅用其先前 confirmed 4H/1D；先舊事件失效/確認消耗，
    再新事件登記。使用 186 根已收 4H 足以重建六棒視窗與 180 根指標窗。
    """
    rows = {int(r[0]): r for r in rows4 if len(r) >= 9}
    closed = {t:r for t,r in rows.items() if r[8] == '1' and t + H4 <= bar}
    days = {int(r[0]) for r in daily_rows if len(r) >= 9 and r[8] == '1'}
    if bar not in rows or not (D(str(tick)).is_finite() and D(str(tick)) > 0):
        return None
    pending = None
    answer = None
    for bt in range(bar-6*H4, bar+1, H4):
        prev = closed.get(bt-H4)
        if prev is None:
            pending = None
            continue
        close_s, low_s, open_s = float(prev[4]), float(prev[3]), float(prev[1])
        if pending:
            k = (bt-pending['t_struct'])//H4
            if k > 6 or close_s < pending['l_ref']:
                pending = None
        if pending:
            k = (bt-pending['t_struct'])//H4
            recent = []
            for j in range(1,181):
                row = closed.get(bt-j*H4)
                if row is None:
                    break
                recent.append(row)
            day = (bt+28_800_000)//DAY*DAY-28_800_000
            confirmed = False
            if len(recent) >= 60 and all(day-d*DAY in days for d in range(1,61)):
                closes = [float(r[4]) for r in reversed(recent)]
                ema, rsi = indicators(closes)
                confirmed = closes[-1] > ema and 55.0 <= rsi <= 85.0
            if confirmed:
                old_ref = pending['l_ref']
                pending = None  # 確認即消耗，價距不合仍不能留到下一棒
                if bt == bar:
                    op = float(rows[bar][1])
                    raw = round(old_ref,4)
                    if op > 0 and raw > 0:
                        dist = (op-raw)/op
                        px = align(D(str(raw)),D(str(tick)))
                        if .0005 <= dist <= .10 and 0 < float(px) < op:
                            answer = (px, rsi, dist)
            elif k == 6:
                pending = None
        prior = [closed.get(bt-j*H4) for j in range(2,26)]
        if all(r is not None for r in prior):
            ref = min(float(r[3]) for r in prior)
            if low_s < ref and close_s > ref and close_s > open_s:
                pending = {'t_struct':bt, 'l_ref':ref}
    return answer


def signal(api, sp, bar):
    candles = api.call('market/candles', dict(instId=sp['instId'],bar='4H',limit='200'),private=False)
    daily = api.call('market/candles',dict(instId=sp['instId'],bar='1D',limit='70'),private=False)
    return evaluate_long02(candles,daily,bar,sp['tickSz'])



# 掃描節奏。SCAN_INTERVAL_MINUTES=0 → 只在 4H 收盤後掃一次（原行為）。
# 設成 >0 則每 N 分鐘掃描一次（同一 4H 內重複掃描，委託用 clOrdId 去重，不會重複下單）。
try:
    _scan_interval_min = float(os.getenv('SCAN_INTERVAL_MINUTES', '0') or 0)
except ValueError:
    raise SystemExit('SCAN_INTERVAL_MINUTES 必須是數字') from None
if _scan_interval_min < 0:
    raise SystemExit('SCAN_INTERVAL_MINUTES 不可為負')
if 0 < _scan_interval_min < 1:
    raise SystemExit('SCAN_INTERVAL_MINUTES 至少 1 分鐘（避免 API 限速）')
SCAN_INTERVAL_MS = int(_scan_interval_min * 60_000)

# 偵測到訊號後，允許送單的時間窗（分鐘）。避免掃描跑很久後仍在舊價位下單。
try:
    _entry_window_min = float(os.getenv('ENTRY_WINDOW_MINUTES', '15') or 15)
except ValueError:
    raise SystemExit('ENTRY_WINDOW_MINUTES 必須是數字') from None
ENTRY_WINDOW_MS = max(60_000, int(_entry_window_min * 60_000))

# 相容舊名：enter() 預設 deadline 使用
SCAN_WINDOW = ENTRY_WINDOW_MS


# Long02 基準不加 BTC 濾網；其他值屬不同研究設定。
BTC_FILTER = (os.getenv('BTC_FILTER') or 'off').strip().lower()
if BTC_FILTER not in ('off', '10pct', '200ma'):
    raise SystemExit('BTC_FILTER 只接受 off / 10pct / 200ma')


def btc_allows(api, bar):
    """Optional BTC regime gate. Returns True when the filter is off."""
    if BTC_FILTER == 'off':
        return True
    day = (bar + 28_800_000)//DAY*DAY - 28_800_000
    if BTC_FILTER == '10pct':
        rows = api.call('market/candles', dict(instId='BTC-USDT-SWAP', bar='1D', limit=10), private=False)
        closes = {int(row[0]):D(row[4]) for row in rows if row[8]=='1'}
        days = [day-i*DAY for i in range(1,9)]
        return all(t in closes for t in days) and closes[days[0]] > closes[days[-1]]*D('1.10')
    # 200ma: latest completed BTC daily close above its own 200-day mean.
    rows = api.call('market/candles', dict(instId='BTC-USDT-SWAP', bar='1D', limit=250), private=False)
    hist = sorted(((int(r[0]), D(r[4])) for r in rows if r[8]=='1'), key=lambda x: x[0])
    prior = [c for t, c in hist if t < day]
    if len(prior) < 200:
        return False
    return prior[-1] > sum(prior[-200:], D(0)) / 200


def scanner(api, events):
    previous_bar = None
    while True:
        try:
            now = int(time.time()*1000)
            bar = now//H4*H4
            if previous_bar == bar or not (2000 <= now-bar < ENTRY_WINDOW_MS):
                time.sleep(1)
                continue
            previous_bar = bar
            specs = api.call('public/instruments',dict(instType='SWAP'),private=False)
            deadline = bar + ENTRY_WINDOW_MS
            candidates = []
            for sp in specs:
                if int(time.time()*1000) >= deadline:
                    break
                if (sp.get('state') != 'live' or sp.get('ctType') != 'linear' or
                    sp.get('settleCcy') != 'USDT' or is_excluded(sp['instId'])):
                    continue
                try:
                    result = signal(api,sp,bar)
                    if result:
                        px,rsi,depth = result
                        candidates.append((depth,sp,px))
                except Exception as exc:
                    log('行情略過',sp['instId'],type(exc).__name__)
                time.sleep(.08)
            candidates.sort(key=lambda x:(-x[0],x[1]['instId']))
            for depth,sp,px in candidates:
                events.put((bar,sp,px,deadline))
            log('Long02 當前已收 4H 分時確認',len(candidates),'筆；先深度後合約名排序',
                console=f'多單掃描完成｜符合條件 {len(candidates)} 個，依序核對進場。', event_key='scanner')
        except Exception as exc:
            log('掃描暫停',type(exc).__name__, console='多單訊號掃描暫停，稍後重試；詳見日誌。', event_key='scanner')
            time.sleep(5)



def order_size(sp, px, sl=None):
    """[SR] 固定風險金額 → 張數。

    每張停損虧損 = ctVal×ctMult × ( |進場−停損| + 進場×MAKER_FEE_RATE
                                   + 停損×(TAKER_FEE_RATE+SLIPPAGE_PCT) )
    （SIZE_INCLUDE_COSTS=0 時只用 |進場−停損|）。停損距離取 max(|px−sl|, px×STOP_DIST)。
    取整規則不變：向下取整到 lotSz；再受總名義上限、maxLmtSz 限制；< minSz → 0。
    """
    lot = D(sp['lotSz'])
    unit = D(sp['ctVal'])*D(sp.get('ctMult') or '1')
    if unit<=0 or px<=0 or STOP_DIST<=0:
        return ZERO
    floor_dist = px*STOP_DIST
    if sl is None or abs(px-sl) < floor_dist:
        below = sl is None or sl < px
        sl = px-floor_dist if below else px+floor_dist
    sz = SR.contracts_for_risk(RISK_PER_TRADE, px, sl, sp['ctVal'], sp.get('ctMult') or '1', lot, '0',
                               MAKER_FEE_RATE, TAKER_FEE_RATE, SLIPPAGE_PCT, include_costs=SIZE_INCLUDE_COSTS)
    # 名義額上限（避免小幣 / 低價幣張數爆量）
    notional = sz*unit*px
    if notional>MAX_TOTAL_NOTIONAL:
        sz = (MAX_TOTAL_NOTIONAL/(unit*px)/lot).to_integral_value(rounding=ROUND_DOWN)*lot
    cap = D(sp.get('maxLmtSz') or '0')
    if cap>0:
        sz = min(sz,align(cap,lot))
    return sz if sz>=D(sp['minSz']) else ZERO


def fmt(value):
    return format(value,'f')


def client_id(inst,bar):
    return PREFIX + hashlib.sha256(f'{inst}:{bar}'.encode()).hexdigest()[:23]


def risk_budget(mgr, proposed):
    if mgr.unresolved or mgr.db.execute("select 1 from stats where k like 'settlement_pending:%' or k like 'ownership_tainted:%'").fetchone():
        return False, '送單、所有權或真實結算待確認，停止全部新增'
    if getattr(mgr, 'uncovered', {}):
        return False, '既有部位保護單尚未確認，停止全部新增'
    occupied = set(mgr.pos) | {i for i, rows in mgr.pending.items() if rows}
    # 名額由 Long02 專用帳本 reserve() 原子判斷；無帳本時才退回原本地計數。
    if getattr(mgr, 'ledger', None) is None and len(occupied) >= MAX_OPEN_TRADES:
        return False, '活動合約數已滿'
    used = ZERO
    for inst in occupied:
        unit = mgr._ctval_cache.get(inst)
        if unit is None:
            rows = mgr.api.call('public/instruments', dict(instType='SWAP', instId=inst), private=False)
            spec = next(r for r in rows if r['instId']==inst)
            unit = D(spec['ctVal'])*D(spec.get('ctMult') or '1')
            if unit <= 0:
                raise ValueError(f'{inst} 合約面值無效')
            mgr._ctval_cache[inst] = unit
        position = mgr.pos.get(inst)
        if position:
            used += abs(D(position['pos']))*unit*max(D(position['avgPx']),D(position.get('markPx') or position['avgPx']))
        for order in mgr.pending.get(inst, []):
            remaining = D(order['sz'])-D(order['accFillSz'])
            price = D(order['px'])
            if remaining < 0 or price <= 0:
                return False, f'{inst} 掛單金額無法確認'
            used += remaining*unit*price
    if used+proposed > MAX_TOTAL_NOTIONAL:
        return False, (f'總名義額度不足：已用 {used:,.2f} U，本單 {proposed:,.2f} U，'
                       f'上限 {MAX_TOTAL_NOTIONAL:,.2f} U，尚可使用 {max(ZERO, MAX_TOTAL_NOTIONAL-used):,.2f} U')
    if (used+proposed)*max(STOP_DIST, SL_PCT) > MAX_TOTAL_RISK:
        return False, '總計畫風險額度不足'
    return True, ''


def daily_state(mgr):
    """回傳 (今日已實現損益, 今日新增筆數)。跨日自動歸零。"""
    day = SR.taipei_day()   # [SR] 台北 00:00 換日（原為 UTC）
    row = mgr.db.execute("select v from stats where k='day'").fetchone()
    pnl = mgr.db.execute("select v from stats where k='day_pnl'").fetchone()
    cnt = mgr.db.execute("select v from stats where k='day_cnt'").fetchone()
    if not row or row[0] != str(day):
        return D(0), 0, day
    return D(pnl[0]) if pnl else D(0), int(cnt[0]) if cnt else 0, day


def bump_daily(mgr, day, pnl_delta=None, count_delta=0):
    cur_pnl, cur_cnt, stored = daily_state(mgr)
    if stored != day:
        cur_pnl, cur_cnt = D(0), 0
    np = cur_pnl + (D(str(pnl_delta)) if pnl_delta is not None else D(0))
    nc = cur_cnt + count_delta
    with mgr.db:
        mgr.db.execute("insert or replace into stats values('day',?)",(str(day),))
        mgr.db.execute("insert or replace into stats values('day_pnl',?)",(fmt(np),))
        mgr.db.execute("insert or replace into stats values('day_cnt',?)",(str(nc),))


def entry_gate(mgr, proposed):
    """所有新增倉前的統一檢查。回傳 (可否, 原因)。"""
    day = SR.taipei_day()   # [SR]
    pnl, cnt, stored = daily_state(mgr)
    if stored != day:
        pnl, cnt = D(0), 0
    limit = DAILY_LOSS_LIMIT
    if getattr(mgr, 'ledger', None) is not None:
        # Long02 獨立帳本、扣已查證手續費與資金費後的台北當日現金流
        pnl, limit = mgr.ledger.day_net_pnl(), mgr.ledger.daily_loss_limit
    if pnl <= -limit:
        key = 'warned_loss_%s' % day
        row = mgr.db.execute("select 1 from stats where k=?", (key,)).fetchone()
        if not row:
            mgr.db.execute("insert or replace into stats values(?,?)", (key, '1'))
            mgr.db.commit()
            notify(f'🚫 <b>風控停止新增</b>\n今日已實現虧損 {float(pnl):.1f}U '
                   f'達上限 -{float(DAILY_LOSS_LIMIT):.0f}U\n已停止開新倉')
        return False, f'今日已實現虧損 {pnl}U 達上限 -{limit}U（Long02獨立帳本、台北日），停止新增'
    if cnt >= MAX_NEW_ENTRIES_PER_DAY:
        return False, f'今日新增 {cnt} 筆已達上限 {MAX_NEW_ENTRIES_PER_DAY}'
    if LOSS_STREAK_LIMIT > 0:
        row = mgr.db.execute("select v from stats where k='pause_until'").fetchone()
        until = int(float(row[0])) if row else 0
        if until and int(time.time()*1000) < until:
            left = (until-int(time.time()*1000))/60_000
            return False, f'連續虧損暫停中（剩 {left:.0f} 分鐘）'
    return risk_budget(mgr, proposed)


def index_by_inst(rows):
    result = {}
    for row in rows:
        result.setdefault(row['instId'], []).append(row)
    return result


class Manager:
    def __init__(self, api, db, pos_side="net", shared=False):
        self.shared = True  # 所有帳戶一律要求正向歸因，子帳戶也不能認領外部部位
        self.unresolved = set()
        self.final_fills = {}
        self.pos_side = pos_side
        self.api, self.db = api, db
        self.uncovered = {}
        self.alert = set()
        self.next_leverage = set()
        self._record_close_pending = {}
        self._ctval_cache = {}
        self.ledger = None   # [SR] main() 指派 SR.RiskLedger
        self.display_protected = set()   # 僅供畫面顯示，不參與交易判斷
        db.executescript("""
        CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY, inst TEXT, bar INTEGER, tick TEXT, phase TEXT, sent REAL);
        CREATE TABLE IF NOT EXISTS sizes(inst TEXT PRIMARY KEY, qty TEXT);
        CREATE TABLE IF NOT EXISTS accepted_orders(cid TEXT PRIMARY KEY, ord_id TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS seen_legs(inst TEXT, algo TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS binding(uid TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS stats(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS closed(inst TEXT, bar INTEGER, pnl TEXT, closed_ms INTEGER, PRIMARY KEY(inst,bar));
        """)

    def record(self, sql, args):
        with self.db:
            self.db.execute(sql,args)

    def cancel(self, inst, rows, reason='策略管理撤回進場掛單'):
        for r in rows:
            cid=r.get('clOrdId')
            own=self.db.execute("select a.ord_id from accepted_orders a join orders o on o.id=a.cid where a.cid=? and o.inst=? and o.phase in ('intent','active')",(cid,inst)).fetchone()
            if not own or own[0]!=r.get('ordId'):
                raise APIError('撤單所有權/交易所ordId未確認')
            _telegram_order_event('observe_order', r, reason=reason, cancel_started=True)
            try:
                receipt = self.api.call('trade/cancel-order',body=dict(instId=inst,ordId=r['ordId']))
            except Exception:
                _telegram_order_event('cancel_reply', r, False)
                raise
            accepted = (isinstance(receipt,list) and len(receipt)==1 and isinstance(receipt[0],dict)
                        and receipt[0].get('sCode')=='0'
                        and receipt[0].get('ordId')==r['ordId'])
            _telegram_order_event('cancel_reply', r, accepted)

    def owns_position(self, inst, orders, position):
        # Positive identification by the actual filled quantity and cost of our entries.
        # After an ambiguous partial exit, leave the symbol blocked until flat.
        qty = ZERO
        cost = ZERO
        for cid, symbol, _, _, phase, _ in orders.values():
            if symbol != inst or phase not in ('intent','active'):
                continue
            fill = self.final_fills.get(cid)
            if fill is None:
                row = self.api.call('trade/order',dict(instId=inst,clOrdId=cid))[0]
                accepted = self.db.execute('select ord_id from accepted_orders where cid=?',(cid,)).fetchone()
                if (not accepted or row.get('ordId')!=accepted[0] or row['clOrdId'] != cid or row['instId'] != inst or
                    row['side'] != 'buy' or row['posSide'] != self.pos_side or row['tdMode'] != 'cross'):
                    return False
                _telegram_order(row)
                fill = D(row['accFillSz']), D(row.get('avgPx') or '0')
                if row['state'] in ('filled','canceled','mmp_canceled'):
                    self.final_fills[cid] = fill
            qty += fill[0]
            cost += fill[0]*fill[1]
        # 張數必須完全相符（避免歸屬錯誤），但均價用寬鬆容差：
        # 交易所 avgPx 與本地累計 cost/qty 會有小數尾差（實測到 4e-5），
        # 1e-8 的容差會誤判成「不是我們的部位」而永久封鎖該幣。
        held = abs(D(position['pos']))
        if qty <= 0 or qty != held:
            return False
        avg = D(position['avgPx'])
        if avg <= 0:
            return True
        return abs(cost/qty-avg) <= max(avg*D('0.0005'), D('0.00000001'))

    def sync(self):
        self.display_protected = set()
        api = self.api
        pending = api.pages('trade/orders-pending',dict(instType='SWAP'),'ordId')
        algos = []
        for kind in ('oco','conditional','trigger','move_order_stop'):
            algos.extend(api.pages('trade/orders-algo-pending',dict(instType='SWAP',ordType=kind),'algoId'))
        # 只算「本策略方向」的掛單。否則空單會把多單的掛單算進自己的名額，
        # 反之亦然（多空同時跑時會互相吃掉額度）。
        self.foreign_order_insts = {r['instId'] for r in pending if not is_excluded(r['instId']) and r.get('posSide')!=self.pos_side}
        all_pending, all_algos = list(pending), list(algos)   # [SR] 對帳與外部單紀錄用
        pending = [r for r in pending
                   if not is_excluded(r['instId']) and r.get('posSide') == self.pos_side]
        # 同樣只保留本方向的保護單；別方向的 OCO 屬於另一個策略，不該干擾核對。
        algos = [r for r in algos
                 if not is_excluded(r['instId']) and r.get('posSide') in (self.pos_side, '', None)]
        poses = [r for r in api.call('account/positions',dict(instType='SWAP')) if not is_excluded(r['instId']) and D(r['pos'])]
        self.pos = {}
        self.blocked = set(self.foreign_order_insts)
        self.protection_pending = set()
        for r in poses:
            if r['instId'] in self.pos or r['posSide']!=self.pos_side or r['mgnMode']!='cross' or D(r['pos'])<0:
                self.blocked.add(r['instId'])
                continue
            self.pos[r['instId']] = r
        self.pending = index_by_inst(pending)
        grouped = index_by_inst(algos)
        orders = {r[0]:r for r in self.db.execute('select id,inst,bar,tick,phase,sent from orders') if not is_excluded(r[1])}
        expired = set()
        now = int(time.time()*1000)
        for row in pending:
            saved = orders.get(row['clOrdId'])
            if saved and saved[1] == row.get('instId') and saved[4] in ('intent','active'):
                accepted = self.db.execute('select ord_id from accepted_orders where cid=?',(row['clOrdId'],)).fetchone()
                if (accepted and row.get('ordId') == accepted[0] and row.get('side') == 'buy'
                        and row.get('posSide') == self.pos_side and row.get('tdMode') == 'cross'):
                    _telegram_order(row)
            # 用「下單時間」(sent，秒) 判斷 TTL，不是 bar（K 線時間）。
            # 原本用 bar 會讓 TTL 隨 K 線位移，最多偏差一根 4H。
            placed_ms = int(float(saved[5])*1000) if saved and saved[5] else 0
            if saved and saved[4] in ('intent','active') and saved[1]==row['instId'] and placed_ms and now >= placed_ms + ORDER_TTL_MS:
                # 到期撤單：釋放名額。撤單成功後「不」封鎖該幣，
                # 否則這一輪即使有訊號也進不去，等於 TTL 反而卡住自己。
                try:
                    self.cancel(row['instId'],[row],reason='掛單超過原有效期限')
                    expired.add(row['ordId'])
                    # 保留原單，直到查單確認終態並核對持倉。
                    log(row['instId'], '掛單超過 %.1f 小時已送撤單，等待成交與終態核對' % ORDER_TTL_HOURS)
                except Exception as exc:
                    # 撤單結果不明 → 保守封鎖，等下一輪確認
                    self.blocked.add(row['instId'])
                    log('%s 到期撤單失敗，暫時封鎖：%s',row['instId'],exc)
        known = {v[1] for v in orders.values() if v[4] in ('intent','active')}
        valid_children = {'B'+cid for cid in orders}
        for row in pending:
            if row['clOrdId'] not in orders:
                self.blocked.add(row['instId'])
        for row in algos:
            if row.get('algoClOrdId') not in valid_children and row.get('attachAlgoClOrdId') not in valid_children:
                self.blocked.add(row['instId'])
        self.blocked.update(set(self.pos)-known)
        ambiguous = {inst for inst in self.pos if sum(r['instId']==inst and r['posSide']==self.pos_side for r in poses)>1}
        for cid,inst,bar,tick,phase,sent in orders.values():
            if phase!='intent':
                continue
            try:
                detail = api.call('trade/order',dict(instId=inst,clOrdId=cid))[0]
                if (detail.get('clOrdId') != cid or detail.get('instId') != inst or
                    detail.get('side') != 'buy' or detail.get('posSide') != self.pos_side or
                    not detail.get('ordId')):
                    raise APIError('查回單識別不符')
                self.record('insert or ignore into accepted_orders values(?,?)',(cid,detail['ordId']))
                accepted = self.db.execute('select ord_id from accepted_orders where cid=?',(cid,)).fetchone()
                if not accepted or accepted[0]!=detail['ordId']:
                    raise APIError('查回ordId與持久紀錄不同')
                _telegram_order(detail)
                self.record('update orders set phase=? where id=?',('active',cid))
            except APIError as e:
                # Ambiguous submission must never be retried with a fresh ID.
                self.blocked.add(inst)  # 查無/逾時不是拒單證據；永遠保留 intent 及預留槽
        owned = {cid for cid,row in orders.items() if row[4] in ('intent','active')}
        visible = {r['clOrdId'] for r in pending}
        # 部分成交已可見、持倉快照尚未跟上時，暫停新增。
        pending_fills = {r['clOrdId'] for r in pending if r['clOrdId'] in owned and
                         D(r.get('accFillSz') or '0') > abs(D(self.pos.get(r['instId'],{}).get('pos') or '0'))}
        self.unresolved = pending_fills | {cid for cid in owned if orders[cid][4]=='intent' or
                           (cid not in visible and orders[cid][1] not in self.pos)}
        for inst in known:
            if inst in ambiguous:
                self.blocked.add(inst)
                continue
            try:
                if self.shared and inst in self.pos and not self.owns_position(inst,orders,self.pos[inst]):
                    self.blocked.add(inst)
                    continue
                children = {'B'+cid for cid in owned if orders[cid][1]==inst}
                legs = grouped.get(inst,[])
                own_legs = [r for r in legs if r.get('algoClOrdId') in children or r.get('attachAlgoClOrdId') in children]
                self.protect(inst, orders, own_legs, has_external=len(own_legs)!=len(legs))
            except Exception as e:
                self.blocked.add(inst)
                log('保護單核對異常',inst,e)
        if self.shared:
            # 只撤「確實不該存在」的掛單。
            # 保護單尚未生效（self.protection_pending）不算，否則會在
            # 部分成交的空窗期把餘單撤掉，造成有部位卻沒有後續成交機會。
            for inst in self.blocked:
                if inst in getattr(self,'protection_pending',set()):
                    continue
                ours = [r for r in self.pending.get(inst,[]) if r['clOrdId'] in orders and r['ordId'] not in expired]
                if ours:
                    self.cancel(inst,ours,reason='合約暫停新增，撤回本策略掛單')
        self._ledger_sync(all_pending, poses, all_algos)
        self._sync_cash_events(orders)
        if self.blocked and self.blocked!=self.alert:
            log('以下合約暫停新增掛單',sorted(self.blocked))
        self.alert = self.blocked.copy()

    def protect(self,inst,orders,legs,has_external=False):
        working = [r for r in self.pending.get(inst,[]) if r['clOrdId'] in orders and orders[r['clOrdId']][4] in ('intent','active')]
        position = self.pos.get(inst)
        qty = abs(D(position['pos'])) if position else ZERO
        old = self.db.execute('select qty from sizes where inst=?',(inst,)).fetchone()
        old_qty = D(old[0]) if old else ZERO
        previous = {r[0] for r in self.db.execute('select algo from seen_legs where inst=?',(inst,))}
        current = {leg['algoId'] for leg in legs}
        partial = any(r['state']=='partially_filled' for r in working)
        # 部分成交不要立刻撤餘單：attachAlgoOrds 要等父單結束才生效，
        # 這段空窗期撤單會造成「有部位、沒保護」，反而更危險。
        # 只有在「持倉已減少」或「保護單消失」這兩個確定的情況下才撤。
        cancel_remaining = False
        if working and (qty<old_qty or previous-current):
            disappeared = previous-current
            # 保護單消失 = 可能已觸發止盈/停損 → 撤掉餘單避免重新開倉
            # 沒有消失 = 只是持倉變動，先不撤
            cancel_remaining = bool(disappeared)
            for algo in disappeared:
                try:
                    detail = self.api.call('trade/order-algo',dict(algoId=algo))[0]
                    cancel_remaining |= detail.get('actualSide')!='tp' or detail['state']!='effective'
                except (APIError,OSError,IndexError):
                    cancel_remaining = True
        if working and cancel_remaining:
            self.cancel(inst,working,reason='持倉或保護單變動，撤回餘單')
            self.blocked.add(inst)
            return
        with self.db:
            self.db.execute('delete from seen_legs where inst=?',(inst,))
            self.db.executemany('insert into seen_legs values(?,?)',[(inst,x) for x in current])
        if not qty:
            self.uncovered.pop(inst,None)
            if working or legs:
                return
            terminal = []
            any_fills = False
            for cid,_,_,_,phase,_ in [r for r in orders.values() if r[1]==inst and r[4]=='active']:
                detail = self.api.call('trade/order',dict(instId=inst,clOrdId=cid))[0]
                saved_id = self.db.execute('select ord_id from accepted_orders where cid=?',(cid,)).fetchone()
                if (not saved_id or detail.get('ordId')!=saved_id[0] or detail.get('clOrdId')!=cid or detail.get('instId')!=inst or
                    detail.get('side')!='buy' or detail.get('posSide')!=self.pos_side or
                    detail.get('accFillSz') in (None,'') or detail['state'] not in ('filled','canceled','mmp_canceled')):
                    self.blocked.add(inst)
                    return
                _telegram_order(detail)
                if time.time()*1000-int(detail['uTime'])<15000:
                    self.blocked.add(inst)
                    return
                terminal.append((cid,detail))
                any_fills |= D(detail['accFillSz']) > 0
            fresh = self.api.call('account/positions',dict(instId=inst))
            if any(D(r['pos']) for r in fresh):
                self.blocked.add(inst)
                return
            if any_fills and not self._record_close(inst,orders):
                self.blocked.add(inst)
                return
            for cid,detail in terminal:
                self.record('update orders set phase=? where id=?',('done',cid))
                if self.ledger is not None and not D(detail['accFillSz']):
                    self.ledger.update_fill(cid,'0',True)
            self.record('insert or replace into sizes values(?,?)',(inst,'0'))
            return
        self._record_close_pending[inst] = (qty, D(position['avgPx']), orders)
        self.record('insert or replace into sizes values(?,?)',(inst,fmt(qty)))
        tick = D(next(r[3] for r in reversed(list(orders.values())) if r[1]==inst and r[4] in ('intent','active')))
        tp,sl = price_targets(D(position['avgPx']),tick)
        tp_qty = sl_qty = ZERO
        seen = set()
        for leg in legs:
            aid = leg.get('algoId')
            if not aid or aid in seen or leg.get('side')!='sell' or leg.get('state')!='live':
                continue
            kind = leg.get('ordType')
            has_tp = bool(leg.get('tpTriggerPx'))
            has_sl = bool(leg.get('slTriggerPx'))
            if not ((kind=='oco' and has_tp and has_sl) or
                    (kind=='conditional' and has_tp!=has_sl)):
                continue
            seen.add(aid)
            size = qty if leg.get('closeFraction')=='1' else D(leg.get('sz') or '0')
            if size <= 0:
                continue
            changes = {}
            for prefix, target in (('tp',tp),('sl',sl)):
                trigger = leg.get(prefix+'TriggerPx')
                if not trigger:
                    continue
                if D(trigger)!=target:
                    changes['new'+prefix.capitalize()+'TriggerPx'] = fmt(target)
                    changes['new'+prefix.capitalize()+'OrdPx'] = '-1'
                elif leg.get(prefix+'OrdPx')=='-1' and leg.get(prefix+'TriggerPxType','last')=='last':
                    if prefix=='tp':
                        tp_qty += size
                    else:
                        sl_qty += size
            if changes:
                log(inst,'保護價格與策略目標不同；停止新增並請人工核對，不自動修改')
        covered = min(tp_qty,sl_qty)
        if tp_qty==qty and sl_qty==qty:
            self.display_protected.add(inst)
            self.uncovered.pop(inst,None)
            self.protection_pending.discard(inst)
            return
        # 保護單不足。可能是：(a) 附加單還沒生效（父單仍活著）、(b) 真的缺保護。
        # 先給一個觀察窗，不要在第一次看到 covered=0 就撤單或平倉。
        since = self.uncovered.setdefault(inst,time.monotonic())
        waited = time.monotonic()-since
        if working and waited < PROTECTION_GRACE_SECONDS:
            # 父單還活著、附加保護尚未出現 → 只標記「待生效」，不封鎖、不撤單。
            self.protection_pending.add(inst)
            log(inst, '保護待生效（持倉 %s，已驗證 %s）；父單仍活躍，等 %.0f/%.0f 秒'
                % (fmt(qty), fmt(covered), waited, PROTECTION_GRACE_SECONDS))
            return
        self.protection_pending.discard(inst)
        self.blocked.add(inst)
        log('保護數量待核對',inst,'持倉',fmt(qty),'已核對止盈',fmt(tp_qty),'已核對止損',fmt(sl_qty))
        if has_external:
            log(inst,'另有歸屬未確認的保護單，請人工核對；已封鎖新增', 'TP',fmt(tp_qty),'SL',fmt(sl_qty))
            return
        log(inst,'保護尚未確認：保留現有訂單，停止新增；未新增自動市價平倉政策')

    def _track_streak(self, pnl):
        """連續虧損計數；達門檻就設定暫停到期時間。"""
        if LOSS_STREAK_LIMIT <= 0:
            return
        row = self.db.execute("select v from stats where k='loss_streak'").fetchone()
        streak = int(row[0]) if row else 0
        if pnl < 0:
            streak += 1
        else:
            streak = 0
        with self.db:
            self.db.execute("insert or replace into stats values('loss_streak',?)", (str(streak),))
            if streak >= LOSS_STREAK_LIMIT:
                until = int(time.time()*1000) + LOSS_STREAK_PAUSE_MS
                self.db.execute("insert or replace into stats values('pause_until',?)", (str(until),))
                self.db.execute("insert or replace into stats values('loss_streak','0')")
        if streak >= LOSS_STREAK_LIMIT:
            log('連續虧損 %d 筆，暫停開新倉 %.1f 小時' % (streak, LOSS_STREAK_PAUSE_HOURS))
            notify(f'⏸ <b>連續虧損暫停</b>\n連虧 {streak} 筆，'
                   f'停止開新倉 {LOSS_STREAK_PAUSE_HOURS:g} 小時')

    # ------------------------------------------------------------ [SR] 共用帳本
    def _ledger_sync(self, all_pending, poses, all_algos):
        if self.ledger is None:
            return
        local = {r[0]: r[1] for r in self.db.execute(
            "select id,inst from orders where phase in ('intent','active')") if not is_excluded(r[1])}
        res = self.ledger.reconcile(STRATEGY, self.pos_side, local, all_pending, poses, all_algos)
        if res['added'] or res['released']:
            log('Long02獨立風控對帳', '補登', res['added'], '釋放', res['released'])
        if res['over_capacity']:
            log('Long02獨立風控：實際佔格超過上限（交易所既有單），停止新增直到回落',
                self.ledger.used_slots(), '/', self.ledger.max_slots)

    def _cycle_since(self, inst, orders):
        # 只取本週期（快照中仍為 intent/active）的送單時間；舊週期 done 列不納入
        sent = [float(r[5]) for r in (orders or {}).values() if r[1] == inst and r[4] in ('intent','active') and r[5]]
        if sent:
            return int(min(sent) * 1000)
        row = self.ledger.db.execute('select reserved_ms from slots where strategy=? and inst=? and pos_side=?',
                                     (STRATEGY, inst, self.pos_side)).fetchone() if self.ledger else None
        return int(row[0]) if row and row[0] else int(time.time()*1000) - 7*DAY

    def _exchange_cycle_pnl(self, inst, since, orders, require_closed=True):
        """只接受父 ordId→附 algo→實際出場 ordId 的完整鏈，不以 posId/時間窗認領。"""
        # account/bills 僅涵蓋最近 7 日；不能把更老的缺頁當成零資金費。
        if since < int(time.time()*1000) - 7*DAY + 60_000:
            return None
        if self.db.execute('select 1 from stats where k=?',('ownership_tainted:'+inst,)).fetchone():
            return None
        parents = {}
        exits = set()
        for cid,symbol,_,_,phase,_ in orders.values():
            if symbol != inst or phase != 'active':
                continue
            rows = self.api.call('trade/order',dict(instId=inst,clOrdId=cid))
            if len(rows) != 1:
                return None
            p = rows[0]
            if p.get('clOrdId') != cid or p.get('instId') != inst or p.get('side') != 'buy' or p.get('posSide') != self.pos_side:
                return None
            accepted = self.db.execute('select ord_id from accepted_orders where cid=?',(cid,)).fetchone()
            if not accepted or p.get('ordId')!=accepted[0]:
                return None
            if not p.get('ordId') or not self.db.execute('select 1 from stats where k=?',('entry_flat_confirmed:'+cid,)).fetchone():
                return None
            if p.get('accFillSz') in (None,''):
                return None
            parents[p['ordId']] = D(p['accFillSz'])
            if not parents[p['ordId']].is_finite() or parents[p['ordId']] < 0:
                return None
            _telegram_order(p)
            if not parents[p['ordId']]:
                continue
            for attach in p.get('attachAlgoOrds') or []:
                aid = attach.get('attachAlgoId') or attach.get('algoId')
                if not aid:
                    continue
                algos = self.api.call('trade/order-algo',dict(algoId=aid))
                if len(algos) != 1:
                    return None
                a = algos[0]
                if (a.get('instId') != inst or a.get('side') != 'sell' or
                    a.get('posSide') != self.pos_side or
                    ('B'+cid) not in (a.get('algoClOrdId'),a.get('attachAlgoClOrdId'))):
                    return None
                ids = a.get('ordIdList') or []
                if not isinstance(ids,list) or not all(isinstance(x,str) and x for x in ids):
                    return None
                exits.update(ids)
        if not parents or (require_closed and not exits):
            return None
        fills = self.api.pages('trade/fills-history',dict(instType='SWAP',instId=inst,begin=str(since)),'billId')
        fills = [f for f in fills if f.get('instId') == inst and int(f.get('ts') or f.get('fillTime') or '0') >= since]
        allowed = set(parents)|exits
        own_fills = [f for f in fills if f.get('ordId') in allowed]
        if not own_fills:
            return None
        end = max(int(f.get('ts') or f.get('fillTime')) for f in own_fills) if require_closed else int(time.time()*1000)
        fills = [f for f in fills if int(f.get('ts') or f.get('fillTime')) <= end]
        if any(f.get('ordId') not in allowed or f.get('posSide') != self.pos_side for f in fills):
            return None
        in_qty = sum((D(f['fillSz']) for f in fills if f['ordId'] in parents and f.get('side')=='buy'),ZERO)
        out_qty = sum((D(f['fillSz']) for f in fills if f['ordId'] in exits and f.get('side')=='sell'),ZERO)
        expected_open = ZERO if require_closed else abs(D(self.pos.get(inst,{}).get('pos') or '0'))
        if in_qty <= 0 or in_qty-out_qty != expected_open or in_qty != sum(parents.values(),ZERO):
            return None
        bills = self.api.pages('account/bills',dict(instType='SWAP',instId=inst,type='8',begin=str(since),end=str(end)),'billId')
        entry_ts = min(int(f.get('ts') or f.get('fillTime')) for f in fills if f['ordId'] in parents)
        bills = [b for b in bills if b.get('instId')==inst and entry_ts < int(b.get('ts') or '0') <= end]
        # bills 沒有文件化 posSide；只有進場前全方向空倉且整週期無任何外來 fill
        # 才能將此 inst 的資金費歸入本單。若交易所提供矛盾方向則拒絕。
        if any((b.get('posSide') not in (None,'',self.pos_side)) or b.get('balChg') in (None,'') or b.get('ccy')!='USDT' for b in bills):
            return None
        if any(f.get('fee') in (None,'') or f.get('fillPnl') in (None,'') or f.get('feeCcy')!='USDT' for f in fills):
            return None
        if any(not D(str(f[k])).is_finite() for f in fills for k in ('fillSz','fillPnl','fee')) or any(not D(str(b['balChg'])).is_finite() for b in bills):
            return None
        gross = sum((D(f['fillPnl']) for f in fills),ZERO)
        fee = sum((D(f['fee']) for f in fills),ZERO)
        funding = sum((D(b['balChg']) for b in bills),ZERO)
        events = []
        for f in fills:
            eid = f.get('billId') or (str(f.get('ordId'))+':'+str(f.get('tradeId')))
            if not eid or eid.endswith(':None'):
                return None
            events.append(('fill:'+eid,int(f.get('ts') or f.get('fillTime')),D(f['fillPnl']),D(f['fee']),ZERO))
        for b in bills:
            if not b.get('billId'):
                return None
            events.append(('bill:'+b['billId'],int(b['ts']),ZERO,ZERO,D(b['balChg'])))
        return dict(gross=gross,fee=fee,funding=funding,net=gross+fee+funding,source='exact-parent-algo-order-fills+bills',ts=end,events=events)

    def _book_events(self, inst, got):
        if self.ledger is None:
            raise RuntimeError('缺少專用風控帳本')
        for eid,ts,gross,fee,funding in got['events']:
            self.ledger.record_pnl(STRATEGY+':'+eid,STRATEGY,inst,ts,gross,fee,funding,source=got['source'])

    def _sync_cash_events(self, orders):
        now = time.monotonic()
        last = getattr(self,'_cash_sync_last',0)
        if now-last < 60:
            return
        self._cash_sync_last = now
        for inst,p in self.pos.items():
            if inst in self.blocked:
                continue
            if not any(r[1]==inst and r[4]=='active' for r in orders.values()):
                continue
            try:
                got = self._exchange_cycle_pnl(inst,self._cycle_since(inst,orders),orders,require_closed=False)
            except Exception as exc:
                log('持倉現金流核對失敗',inst,type(exc).__name__)
                got = None
            if got is None:
                self.record('insert or replace into stats values(?,?)',('settlement_pending:'+inst,'open'))
            else:
                self._book_events(inst,got)
                self.record('delete from stats where k=?',('settlement_pending:'+inst,))

    def _record_close(self, inst, orders):
        since = self._cycle_since(inst,orders)
        try:
            got = self._exchange_cycle_pnl(inst,since,orders)
        except Exception as exc:
            log('真實結算來源待核對',inst,type(exc).__name__)
            got = None
        if not got:
            self.record('insert or replace into stats values(?,?)',('settlement_pending:'+inst,str(since)))
            log(inst,'真實出場鏈/費用/資金費尚不能歸因，保留槽並停止新增，不以估算或零代替')
            return False
        event = f'{STRATEGY}:{inst}:{self.pos_side}:{since}'
        self._book_events(inst,got)
        added = self.ledger.close_cycle(STRATEGY,inst,self.pos_side,event,got['ts'],ZERO,ZERO,ZERO,ZERO,'cycle-release;cash-events-booked-separately') if self.ledger else True
        _telegram_close(event, inst, got['net'], got['ts'])
        self.record('delete from stats where k=?',('settlement_pending:'+inst,))
        if added:
            self._track_streak(got['net'])
            log('已驗證平倉淨損益',inst,fmt(got['net']),
                console=f"{inst}：平倉已核對，淨損益 {got['net']:+.2f} USDT。", event_key=('close',event))
        return True

    def enter(self,bar,sp,px,deadline=None):
        if deadline is None:
            deadline = bar + SCAN_WINDOW
        inst = sp['instId']
        if is_excluded(inst) or (inst in self.blocked if self.shared else bool(self.blocked)) or self.pending.get(inst) or int(time.time()*1000)>=deadline:
            return
        cid = client_id(inst,bar)
        # 同一確認棒只允許一次送單。
        prior = self.db.execute('select phase from orders where id=?',(cid,)).fetchone()
        if self.db.execute("SELECT 1 FROM orders WHERE inst=? AND phase IN ('intent','active') LIMIT 1", (inst,)).fetchone():
            return
        if prior:
            return  # 每一策略/合約/確認棒只准一次；已終態亦不能重送
        position = self.pos.get(inst)
        if position:
            return
        tp,sl = price_targets(px,D(sp['tickSz']))
        sz = order_size(sp,px,sl)   # [SR] 用實際停損價
        if not sz or not (0<sl<px<tp):
            return
        unit = D(sp['ctVal'])*D(sp.get('ctMult') or '1')
        self._ctval_cache[inst] = unit
        ok, why = entry_gate(self, sz*px*unit)
        if not ok:
            log('略過進場',inst,why)
            return
        if self.shared:
            settings = self.api.call('account/leverage-info',dict(instId=inst,mgnMode='cross'))
            valid = [r for r in settings if r['instId']==inst and r['mgnMode']=='cross' and
                     r.get('posSide','') in ('','net',self.pos_side)]
            if not valid or any(D(r['lever'])!=10 for r in valid):
                log('略過訊號，此合約全倉槓桿未確認為 10 倍',inst)
                return
        elif inst not in self.next_leverage:
            self.api.call('account/set-leverage',body=dict(instId=inst,lever='10',mgnMode='cross'))
            self.next_leverage.add(inst)
        # 最後一刻重新核對同幣所有方向與委託，外部交易不認領、不更改。
        positions = self.api.call('account/positions',dict(instId=inst))
        pending = self.api.pages('trade/orders-pending',dict(instType='SWAP',instId=inst),'ordId')
        algos = []
        for kind in ('oco','conditional','trigger','move_order_stop'):
            algos += self.api.pages('trade/orders-algo-pending',dict(instType='SWAP',instId=inst,ordType=kind),'algoId')
        if any(D(r.get('pos') or '0') for r in positions) or pending or algos:
            log('同幣已有部位/委託，不新增',inst)
            return
        balances = self.api.call('account/balance',dict(ccy='USDT'))
        details = [r for b in balances for r in (b.get('details') or []) if r.get('ccy')=='USDT']
        if len(details)!=1:
            log('USDT 可用保證金無法確認',inst)
            return
        raw_available = details[0].get('availEq')
        if raw_available in (None,''):
            raw_available = details[0].get('availBal')
        try:
            available = D(str(raw_available))
        except Exception:
            return
        needed = sz*px*unit*(D('0.1')+MAKER_FEE_RATE)
        if not available.is_finite() or available < needed:
            log('可用USDT不足，停止本筆新增',inst)
            return
        if int(time.time()*1000) >= deadline:
            return
        if self.ledger is not None:
            # [SR] 原子：檢查日虧 + Long02 名額 → 預留。失敗即不送單。
            ok, why = self.ledger.reserve(STRATEGY, inst, self.pos_side, cid, sz)
            if not ok:
                log('略過進場',inst,why)
                return
        with self.db:
            self.db.execute('insert into orders values(?,?,?,?,?,?)',(cid,inst,bar,sp['tickSz'],'intent',time.time()))
            self.db.execute('insert or replace into stats values(?,?)',('entry_flat_confirmed:'+cid,str(int(time.time()*1000))))
        self.unresolved.add(cid)
        try:
            receipt = self.api.call('trade/order',body=dict(instId=inst,tdMode='cross',posSide=self.pos_side,side='buy',
                ordType='post_only',px=fmt(px),sz=fmt(sz),clOrdId=cid,attachAlgoOrds=[dict(
                attachAlgoClOrdId='B'+cid,tpTriggerPx=fmt(tp),tpOrdPx='-1',slTriggerPx=fmt(sl),slOrdPx='-1',
                tpTriggerPxType='last',slTriggerPxType='last')]))
            if len(receipt)!=1 or not receipt[0].get('ordId') or receipt[0].get('clOrdId')!=cid:
                raise APIError('送單回應無完整同單識別，保留 intent')
        except SizeLimitRejected as exc:
            self.record('update orders set phase=? where id=?',('rejected',cid))
            self.unresolved.discard(cid)
            if self.ledger is not None:
                self.ledger.release(cid, 'rejected_51004')   # [SR]
            log('交易所張數限制 51004，略過本根訊號',inst,exc)
            return
        except APIError as exc:
            # 交易所明確拒單（有 sCode、無 ordId）→ 標記 done，不封鎖幣種、不重試。
            # 只有「回應不明」才留在 intent 等下輪核對。
            msg = str(exc)
            if 'sCode' in msg and 'ordId' in msg and "'ordId': ''" in msg:
                self.record('update orders set phase=? where id=?',('done',cid))
                self.unresolved.discard(cid)
                if self.ledger is not None:
                    self.ledger.release(cid, 'rejected')   # [SR]
                log('明確拒單',inst,msg[:180])
                notify(f'⚠️ <b>拒單</b> {inst}\n<code>{msg[:160]}</code>')
                return
            raise
        self.record('insert into accepted_orders values(?,?)',(cid,receipt[0]['ordId']))
        self.record('update orders set phase=? where id=?',('active',cid))
        if self.ledger is not None:
            self.ledger.mark_live(cid, ord_id=receipt[0]['ordId'], sz=sz)   # [SR]
        self.pending.setdefault(inst, []).append(dict(clOrdId=cid, sz=fmt(sz), accFillSz='0', px=fmt(px)))
        self.unresolved.discard(cid)
        bump_daily(self, SR.taipei_day(), count_delta=1)
        risk_u = float(SR.loss_at_stop(sz, px, sl, sp['ctVal'], sp.get('ctMult') or '1', MAKER_FEE_RATE,
                                       TAKER_FEE_RATE, SLIPPAGE_PCT if SIZE_INCLUDE_COSTS else 0))   # [SR]
        log('已送出掛多',inst,fmt(px),fmt(sz),'風險≈%.0fU'%risk_u,cid,
            console=f'{inst}：掛多已受理｜價格 {fmt(px)}｜數量 {fmt(sz)} 張。', event_key=('entry',cid))
        _telegram_order_event('observe_order',dict(instId=inst,ordId=receipt[0]['ordId'],clOrdId=cid,
                              side='buy',posSide=self.pos_side,tdMode='cross',px=fmt(px),sz=fmt(sz),
                              cTime=str(int(time.time()*1000)),state='live',accFillSz='0',
                              attachAlgoOrds=[dict(tpTriggerPx=fmt(tp),slTriggerPx=fmt(sl))]))


def account_status(acc):
    uid, main_uid = acc.get('uid'), acc.get('mainUid')
    role = '未知' if not uid or not main_uid else ('主帳戶' if uid == main_uid else '子帳戶')
    mode = acc.get('posMode', '')
    level = acc.get('acctLv', '')
    levels = {'1':'現貨', '2':'合約', '3':'跨幣種保證金', '4':'組合保證金'}
    modes = {'net_mode':'淨持倉', 'long_short_mode':'雙向持倉'}
    log('帳戶診斷', role, levels.get(level,'未知帳戶模式'), f'acctLv={level}',
        modes.get(mode,'未知持倉模式'), f'posMode={mode}')
    errors = []
    if role == '未知':
        errors.append('無法從 OKX 回應核對帳戶身分')
    if level not in ('2','3'):
        errors.append('此版本支援合約模式或跨幣種保證金模式')
    if mode not in modes:
        errors.append('無法辨識持倉模式')
    return ('long' if mode == 'long_short_mode' else 'net'), errors


def code_fingerprint():
    def h(p):
        return hashlib.sha256(Path(p).read_bytes()).hexdigest()
    return h(__file__), h(SR.__file__)


def report_manager_summary(mgr):
    """只讀取本輪快照與帳本，顯示變更摘要；不額外查交易所或呼叫進場風控。"""
    try:
        local = dict(mgr.db.execute("select id,inst from orders where phase in ('intent','active')"))
        local_insts = set(local.values())
        positions = {i:p for i,p in mgr.pos.items() if i in local_insts}
        pending = [r for group in mgr.pending.values() for r in group if r.get('clOrdId') in local]
        pnl, count, _ = daily_state(mgr)
        limit = DAILY_LOSS_LIMIT
        occupied = len(local_insts)
        capacity = MAX_OPEN_TRADES
        if mgr.ledger is not None:
            pnl, limit = mgr.ledger.day_net_pnl(), mgr.ledger.daily_loss_limit
            occupied, capacity = mgr.ledger.used_slots(), mgr.ledger.max_slots
        unsettled = bool(mgr.db.execute("select 1 from stats where k like 'settlement_pending:%' or k like 'ownership_tainted:%'").fetchone())
        pause = mgr.db.execute("select v from stats where k='pause_until'").fetchone()
        reasons = []
        if mgr.unresolved or unsettled:
            reasons.append('訂單、歸屬或平倉損益仍待核對')
        if mgr.uncovered:
            reasons.append('持倉止盈、止損尚未確認：'+'、'.join(sorted(mgr.uncovered)))
        if pnl <= -limit:
            reasons.append('今日虧損已達上限')
        if count >= MAX_NEW_ENTRIES_PER_DAY:
            reasons.append('今日新增筆數已達上限')
        if LOSS_STREAK_LIMIT > 0 and pause and int(float(pause[0])) > int(time.time()*1000):
            reasons.append('連續虧損暫停中')
        if occupied >= capacity:
            reasons.append('活動名額已滿')
        in_window = 2000 <= int(time.time()*1000) % H4 < ENTRY_WINDOW_MS
        title = ('多單暫停開新單' if reasons else
                 '多單持倉管理與訊號核對中' if in_window else '多單持倉管理中，尚未到進場時段')
        lines = [f'{title}｜今日新增 {count} 筆']
        lines += ['• '+reason+'。' for reason in reasons]
        if mgr.blocked:
            lines.append('• 暫停新增的標的：'+'、'.join(sorted(mgr.blocked))+'。')
        if mgr.display_protected:
            lines.append('• '+'、'.join(sorted(mgr.display_protected))+'：止盈、止損保護已確認。')
        if positions:
            lines.append('• 持倉：'+'、'.join(f"{inst} {fmt(abs(D(p['pos'])))} 張" for inst,p in sorted(positions.items()))+'。')
        amount = '損益仍待核對' if unsettled else f'今日帳本淨損益 {pnl:+.2f} USDT'
        lines.append(f'• 本策略活動 {occupied}/{capacity} 個｜掛單 {len(pending)} 筆｜{amount}。')
        summary = '\n'.join(lines)
        log(summary, console=summary)
    except Exception as exc:
        # 顯示失敗不更動交易判斷；不可顯示舊摘要來假裝本輪核對成功。
        log('摘要讀取失敗', type(exc).__name__, str(exc),
            console='多單摘要暫時無法取得；詳見日誌，背景管理仍會繼續。')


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
    """Copy only the three signing fields in the main thread; the worker builds its own read-only Exchange (own urlopen calls, POST refused)."""
    config = {key: trading.config[key] for key in ('API_KEY', 'SECRET_KEY', 'PASSPHRASE')}   # only what a signed read-only GET needs
    return lambda: Exchange(config, read_only=True)


def _tg_poll_query(api, identity, timeout):
    try:
        rows = api.call('trade/order',dict(instId=identity['instId'],ordId=identity['ordId']),timeout=timeout)
    except Exception as exc:
        if _tg_poll_is_rate_limited(exc):
            raise _TgPollRateLimited('rate limited') from None
        raise
    if len(rows) != 1:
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


def main():
    global CONSOLE_VERBOSE
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true',help='明確啟動正式盤')
    parser.add_argument('--check',action='store_true',help='只讀取帳戶模式並列出啟動條件')
    parser.add_argument('--telegram-test',action='store_true',help='只測試 Telegram，不連線交易所')
    parser.add_argument('--confirm',action='store_true',help='啟動前額外要求輸入 LIVE（預設不需要）')
    parser.add_argument('--verbose',action='store_true',help='顯示每輪詳細紀錄；預設僅顯示有變更的繁體中文摘要')
    args=parser.parse_args()
    CONSOLE_VERBOSE = args.verbose
    with _console_lock:
        _console_last.clear()
    if sum((args.live,args.check,args.telegram_test)) > 1:
        parser.error('--live、--check、--telegram-test 不可並用')
    if args.telegram_test:
        reporter = _init_telegram(worker=False)
        raise SystemExit(0 if reporter and reporter.test() else 2)
    if not args.live and not args.check:
        parser.print_help()
        return
    # --live 明確啟動正式盤；--check 硬禁 POST。
    # 若仍想保留二段確認，加上 --confirm。
    if args.confirm and not args.check:
        try:
            if input('即將送出真實訂單，輸入 LIVE 確認：').strip() != 'LIVE':
                return
        except EOFError:
            return
    log('版本', VERSION, DISPLAY_VERSION)   # [SR]
    start_message = 'Long02 多單啟動｜'+('唯讀檢查' if args.check else '實盤交易')+'｜正在核對帳戶'
    log(start_message, console=start_message, event_key='startup')
    api=Exchange(json.loads((ROOT/'config.json').read_text(encoding='utf-8-sig')),read_only=args.check)
    acc=api.call('account/config')[0]
    pos_side, errors = account_status(acc)
    if errors:
        raise SystemExit('；'.join(errors))
    if args.check:
        log('帳戶模式檢查通過，唯讀檢查完成。', console='帳戶模式檢查通過，唯讀檢查完成。', event_key='check')
        return
    # An exclusive SQLite transaction on a separate file prevents simultaneous local runners.
    lock=sqlite3.connect(ROOT/'Long02_live.lock.sqlite',timeout=0)
    lock.execute('BEGIN EXCLUSIVE')
    db=sqlite3.connect(ROOT/'Long02_live.sqlite')
    mgr=Manager(api,db,pos_side,shared=True)
    uid=acc['uid']
    bound=db.execute('select uid from binding').fetchone()
    if bound and uid!=bound[0]:
        raise SystemExit('狀態檔屬於其他帳戶')
    mgr.record('insert or ignore into binding values(?)',(uid,))
    _init_telegram()   # [SR]
    mgr.ledger = SR.RiskLedger.from_env(ROOT/'Long02_risk.sqlite')   # Long02 專用
    log('版本｜%s｜%s sha256=%s｜long02_risk.py sha256=%s' % ((VERSION, Path(__file__).name) + code_fingerprint()))
    log('Long02獨立風控｜帳本=%s｜Long02 名額=%d｜日虧上限=%sU（台北 00:00 換日）｜計入分類=%s｜外部單計入=%s'
        % (mgr.ledger.path, mgr.ledger.max_slots, fmt(mgr.ledger.daily_loss_limit),
           ','.join(mgr.ledger.counted), mgr.ledger.count_external))
    log('張數成本｜maker=%s taker=%s 滑價=%s 啟用=%s' % (fmt(MAKER_FEE_RATE), fmt(TAKER_FEE_RATE),
        fmt(SLIPPAGE_PCT), SIZE_INCLUDE_COSTS))
    log(f'策略參數｜BTC 過濾={BTC_FILTER}')
    log('候選排序｜進場越深優先（取前 %d 筆）' % MAX_OPEN_TRADES)
    log('Long02｜24棒掃破收復→6棒內分時確認｜EMA60 RSI55～85｜TP2.5% SL4%｜支撐限價')
    log('掛單時效｜%.1f 小時未成交自動撤單並釋放名額' % ORDER_TTL_HOURS)
    log('連續虧損｜%s' % (f'連虧 {LOSS_STREAK_LIMIT} 筆暫停 {LOSS_STREAK_PAUSE_HOURS:g} 小時'
                          if LOSS_STREAK_LIMIT > 0 else '停用'))
    log('Telegram 通知｜%s' % ('已啟用' if TG_ENABLED else '未設定（TG_TOKEN / TG_CHAT）'))
    log('掃描節奏｜%s｜進場時窗=%d 分鐘'
        % ('每 %g 分鐘定時掃描' % _scan_interval_min if SCAN_INTERVAL_MS else '僅 4H 收盤後掃描',
           int(ENTRY_WINDOW_MS//60_000)))
    log('風控｜每筆風險=%sU｜同時上限=%d 筆｜總風險上限=%sU｜總名義上限=%sU｜'
        '單日虧損上限=%sU｜單日新增上限=%d 筆'
        % (fmt(RISK_PER_TRADE), MAX_OPEN_TRADES, fmt(MAX_TOTAL_RISK),
           fmt(MAX_TOTAL_NOTIONAL), fmt(DAILY_LOSS_LIMIT), MAX_NEW_ENTRIES_PER_DAY))
    log('帳戶檢查通過；只在當前4H開盤後2秒至15分鐘內掃描，逾窗等下一棒。')
    events=queue.Queue()
    scanner_started = False
    while True:
        try:
            mgr.sync()
            if not scanner_started:
                threading.Thread(target=scanner,args=(api,events),daemon=True).start()
                scanner_started = True
            # 一次把佇列排空。原本每 2 秒只處理 1 筆，54 個候選要 108 秒，
            # 常常還沒處理完就超過進場時窗，導致「有候選卻沒掛單」。
            budget = 20          # 單輪最多處理筆數，避免長時間卡住 watchdog
            handled = 0
            while handled < budget:
                try:
                    args=events.get_nowait()
                except queue.Empty:
                    break
                if not args:
                    continue
                if not (mgr.shared or not mgr.blocked):
                    break
                try:
                    mgr.enter(*args)
                except Exception as e:
                    log('送單失敗，續處理下一筆', e,
                        console='多單送單未完成，已保留核對紀錄；詳見日誌。', event_key='entry-error')
                handled += 1
            report_manager_summary(mgr)
        except Exception as e:
            log('本輪暫停送單，重新核對',e,
                console='多單本輪核對失敗，已暫停本輪新增；稍後重試。')
        _telegram_poll_orders(api)
        time.sleep(2)


if __name__=='__main__':
    try:
        main()
    except (Exception, SystemExit) as exc:
        if isinstance(exc, SystemExit) and exc.code in (None, 0):
            raise
        print('啟動或執行失敗：', exc, file=sys.stderr, flush=True)
        if len(sys.argv) == 1 and sys.stdin and sys.stdin.isatty():
            input('按 Enter 離開：')
        raise SystemExit(1)
