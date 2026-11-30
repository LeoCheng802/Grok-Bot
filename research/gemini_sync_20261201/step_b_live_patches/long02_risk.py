"""Long02 專用原子風控帳本，不與 OPT01 或舊 F4V3 共用。
預設 12 槽、台北每日已實現現金流損失 600U；未知預留不自動釋放。
所有查證的成交費、成交損益與資金費依各自交易所時間入帳並冪等去重。
"""
import os
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D, ROUND_DOWN

SR_VERSION = 'LONG02-LIVE-CANDIDATE-1.0'
TAIPEI = timezone(timedelta(hours=8))   # 台灣無夏令時間，固定 UTC+8
ZERO = D(0)

# ------------------------------------------------------------------ 歸因
CAT_LONG = 'L02V1'
CAT_SHORT = 'UNUSED_L02_SHORT'
CAT_GROK = 'GROK'
CAT_LEGACY = 'LEGACY_O'      # O 開頭：既有交易
CAT_EXTERNAL = 'EXTERNAL'    # 其他前綴或無 clOrdId


def classify(cl_ord_id):
    c = (cl_ord_id or '').strip()
    role = 'entry'
    if c.startswith('BL02V1'):
        c,role = c[1:],'protect'
    if c.startswith('L02V1'):
        return CAT_LONG,role
    return CAT_EXTERNAL,role


def strategy_for_prefix(prefix):
    cat, _ = classify(prefix + '0')
    if cat not in (CAT_LONG, CAT_SHORT):
        raise ValueError(f'未知策略前綴 {prefix!r}')
    return cat


def order_ids(row):
    """一筆掛單 / 策略單可能帶的所有自訂 ID。"""
    return [row.get(k) for k in ('clOrdId', 'algoClOrdId', 'attachAlgoClOrdId') if row.get(k)]


def row_category(row):
    for cid in order_ids(row):
        return classify(cid)
    return CAT_EXTERNAL, 'entry'


# ------------------------------------------------------------------ 時間
def taipei_day(ms=None):
    """台北日期字串 YYYY-MM-DD，台北 00:00 換日。"""
    if ms is None:
        ms = int(time.time() * 1000)
    return datetime.fromtimestamp(ms / 1000, TAIPEI).strftime('%Y-%m-%d')


def taipei_day_start_ms(ms=None):
    if ms is None:
        ms = int(time.time() * 1000)
    d = datetime.fromtimestamp(ms / 1000, TAIPEI).replace(hour=0, minute=0, second=0, microsecond=0)
    return int(d.timestamp() * 1000)


# ------------------------------------------------------------------ 張數
def contracts_for_risk(risk_usdt, entry_px, stop_px, ct_val, ct_mult, lot_sz, min_sz,
                       maker_fee=D('0.00015'), taker_fee=D('0.00036'), slippage=D('0'),
                       include_costs=True):
    """每筆預計停損金額 → 張數（向下取整到 lotSz，低於 minSz 回 0）。

    基本：每張停損虧損 = |進場 − 停損| × ctVal × ctMult
    含成本（include_costs=True）：
        每張 = ctVal×ctMult × ( |進場 − 停損|
                               + 進場價 × maker_fee        # post_only 進場為 maker
                               + 停損價 × taker_fee        # 止損 slOrdPx=-1 為市價，taker
                               + 停損價 × slippage )       # 止損市價單預留滑價
    張數 = floor( risk / 每張 / lotSz ) × lotSz；< minSz → 0
    """
    entry_px, stop_px = D(str(entry_px)), D(str(stop_px))
    unit = D(str(ct_val)) * D(str(ct_mult or '1'))
    lot, min_sz = D(str(lot_sz)), D(str(min_sz))
    dist = abs(entry_px - stop_px)
    if unit <= 0 or entry_px <= 0 or stop_px <= 0 or dist <= 0 or lot <= 0:
        return ZERO
    per = dist
    if include_costs:
        per += entry_px * D(str(maker_fee)) + stop_px * (D(str(taker_fee)) + D(str(slippage)))
    per_contract = per * unit
    raw = D(str(risk_usdt)) / per_contract
    sz = (raw / lot).to_integral_value(rounding=ROUND_DOWN) * lot
    return sz if sz >= min_sz else ZERO


def loss_at_stop(sz, entry_px, stop_px, ct_val, ct_mult='1', maker_fee=D('0.00015'),
                 taker_fee=D('0.00036'), slippage=D('0')):
    unit = D(str(ct_val)) * D(str(ct_mult or '1'))
    e, s = D(str(entry_px)), D(str(stop_px))
    return D(str(sz)) * unit * (abs(e - s) + e * D(str(maker_fee)) + s * (D(str(taker_fee)) + D(str(slippage))))


# ------------------------------------------------------------------ 損益
def cycle_pnl_from_positions_history(rows, inst, pos_side, since_ms):
    """account/positions-history：realizedPnl = pnl + fee + fundingFee (+ liqPenalty)。
    回傳 dict 或 None（查無）。"""
    hit = [r for r in rows if r.get('instId') == inst and r.get('posSide') == pos_side
           and int(r.get('uTime') or 0) >= since_ms and int(r.get('cTime') or 0) >= since_ms - 60_000]
    if not hit:
        return None
    gross = sum((D(r.get('pnl') or '0') for r in hit), ZERO)
    fee = sum((D(r.get('fee') or '0') for r in hit), ZERO)
    funding = sum((D(r.get('fundingFee') or '0') for r in hit), ZERO)
    liq = sum((D(r.get('liqPenalty') or '0') for r in hit), ZERO)
    net = sum((D(r['realizedPnl']) if r.get('realizedPnl') not in (None, '') else
               D(r.get('pnl') or '0') + D(r.get('fee') or '0') + D(r.get('fundingFee') or '0')
               for r in hit), ZERO)
    return dict(gross=gross, fee=fee, funding=funding + liq, net=net, source='positions-history')


def cycle_pnl_from_fills(fills, funding_bills, inst, pos_side, since_ms):
    """fills-history 的 fillPnl + fee，加 account/bills type=8 資金費 balChg。"""
    fs = [f for f in fills if f.get('instId') == inst and f.get('posSide', pos_side) == pos_side
          and int(f.get('ts') or f.get('fillTime') or 0) >= since_ms]
    if not fs:
        return None
    gross = sum((D(f.get('fillPnl') or '0') for f in fs), ZERO)
    fee = sum((D(f.get('fee') or '0') for f in fs), ZERO)   # OKX：負數為支出
    funding = ZERO
    ambiguous = False
    for b in funding_bills:
        if b.get('instId') != inst or int(b.get('ts') or 0) < since_ms or str(b.get('type')) != '8':
            continue
        side = b.get('posSide')
        if side and side != pos_side:
            continue
        if not side:
            ambiguous = True
        funding += D(b.get('balChg') or b.get('pnl') or '0')
    return dict(gross=gross, fee=fee, funding=funding, net=gross + fee + funding,
                source='fills+bills' + ('(funding posSide 不明)' if ambiguous else ''))


# ------------------------------------------------------------------ 帳本
class RiskLedger:
    def __init__(self, path, max_slots=12, daily_loss_limit=D('600'),
                 counted=(CAT_LONG, CAT_SHORT), count_external=False,
                 reserve_grace_ms=0, timeout=30.0, clock=None):
        self.path = str(path)
        self.max_slots = int(max_slots)
        self.daily_loss_limit = D(str(daily_loss_limit))
        self.counted = tuple(counted)
        self.count_external = bool(count_external)
        self.reserve_grace_ms = int(reserve_grace_ms)
        if self.max_slots<=0 or not self.daily_loss_limit.is_finite() or self.daily_loss_limit<=0 or CAT_LONG not in self.counted:
            raise ValueError('Long02 名額/日虧限額必須為正且 counted 必須包含本策略')
        self.clock = clock or (lambda: int(time.time() * 1000))
        self.db = sqlite3.connect(self.path, timeout=timeout, isolation_level=None)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute(f'PRAGMA busy_timeout={int(timeout*1000)}')
        self._tx(self._schema)

    @classmethod
    def from_env(cls, default_path):
        def num(name, default):
            return D(str(os.getenv(name, default)).strip())
        counted = tuple(x.strip() for x in os.getenv('LONG02_SR_COUNTED_CATEGORIES', f'{CAT_LONG},{CAT_SHORT}').split(',') if x.strip())
        return cls(os.getenv('LONG02_SR_LEDGER_PATH', str(default_path)),
                   max_slots=int(os.getenv('LONG02_SR_MAX_SLOTS', '12')),
                   daily_loss_limit=num('LONG02_SR_DAILY_LOSS_LIMIT_USDT', '600'),
                   counted=counted,
                   count_external=os.getenv('LONG02_SR_COUNT_EXTERNAL', '0').strip() in ('1', 'true', 'yes'))

    # -------------------------------------------------------------- 交易
    def _tx(self, fn, *a, **kw):
        """BEGIN IMMEDIATE：取得寫鎖後才讀取，保證「檢查 → 預留」原子。"""
        for attempt in range(200):
            try:
                self.db.execute('BEGIN IMMEDIATE')
                break
            except sqlite3.OperationalError as e:
                if 'locked' not in str(e) and 'busy' not in str(e):
                    raise
                time.sleep(0.01)
        else:
            raise sqlite3.OperationalError('風控帳本鎖定逾時')
        try:
            out = fn(*a, **kw)
            self.db.execute('COMMIT')
            return out
        except BaseException:
            self.db.execute('ROLLBACK')
            raise

    def _schema(self):
        for sql in (
            """CREATE TABLE IF NOT EXISTS slots(
                 strategy TEXT NOT NULL, inst TEXT NOT NULL, pos_side TEXT NOT NULL,
                 cl_ord_id TEXT UNIQUE, ord_id TEXT, state TEXT NOT NULL,
                 sz TEXT, filled_sz TEXT DEFAULT '0', reserved_ms INTEGER, updated_ms INTEGER,
                 note TEXT, PRIMARY KEY(strategy, inst, pos_side))""",
            """CREATE TABLE IF NOT EXISTS pnl_events(
                 event_id TEXT PRIMARY KEY, strategy TEXT, inst TEXT, day TEXT, ts_ms INTEGER,
                 gross TEXT, fee TEXT, funding TEXT, net TEXT, source TEXT)""",
            """CREATE TABLE IF NOT EXISTS external_seen(
                 key TEXT PRIMARY KEY, category TEXT, kind TEXT, inst TEXT, pos_side TEXT,
                 cl_ord_id TEXT, first_ms INTEGER, last_ms INTEGER)""",
            """CREATE TABLE IF NOT EXISTS journal(
                 ts_ms INTEGER, strategy TEXT, inst TEXT, event TEXT, detail TEXT)""",
            """CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)""",
        ):
            self.db.execute(sql)
        self.db.execute("INSERT OR IGNORE INTO meta VALUES('schema', ?)", (SR_VERSION,))

    def _journal(self, strategy, inst, event, detail=''):
        self.db.execute('INSERT INTO journal VALUES(?,?,?,?,?)', (self.clock(), strategy, inst, event, str(detail)[:500]))

    # -------------------------------------------------------------- 查詢
    def _used(self):
        q = 'SELECT COUNT(*) FROM slots WHERE strategy IN (%s)' % ','.join('?' * len(self.counted))
        n = self.db.execute(q, self.counted).fetchone()[0] if self.counted else 0
        if self.count_external:
            n += self.db.execute(
                "SELECT COUNT(DISTINCT inst||'|'||pos_side) FROM external_seen").fetchone()[0]
        return n

    def used_slots(self):
        return self._tx(self._used)

    def slots(self, strategy=None):
        q = 'SELECT strategy,inst,pos_side,cl_ord_id,ord_id,state,sz,filled_sz,note FROM slots'
        rows = self.db.execute(q + (' WHERE strategy=?' if strategy else '') + ' ORDER BY strategy,inst',
                               (strategy,) if strategy else ()).fetchall()
        keys = ('strategy', 'inst', 'pos_side', 'cl_ord_id', 'ord_id', 'state', 'sz', 'filled_sz', 'note')
        return [dict(zip(keys, r)) for r in rows]

    def _day_net(self, now_ms=None):
        day = taipei_day(self.clock() if now_ms is None else now_ms)
        q = 'SELECT net FROM pnl_events WHERE day=? AND strategy IN (%s)' % ','.join('?' * len(self.counted))
        return sum((D(r[0]) for r in self.db.execute(q, (day,) + self.counted)), ZERO)

    def day_net_pnl(self, now_ms=None):
        return self._tx(self._day_net, now_ms)

    def loss_limit_hit(self, now_ms=None):
        return self.day_net_pnl(now_ms) <= -self.daily_loss_limit

    def precheck(self, strategy, inst, pos_side):
        """非原子的預檢（只供提早略過）；真正判斷在 reserve()。"""
        return self._tx(self._check, strategy, inst, pos_side)

    def _check(self, strategy, inst, pos_side):
        net = self._day_net()
        if net <= -self.daily_loss_limit:
            return False, f'共用風控：台北 {taipei_day(self.clock())} 已實現 {net}U 達上限 -{self.daily_loss_limit}U，停止新增'
        if self.db.execute('SELECT 1 FROM slots WHERE strategy=? AND inst=? AND pos_side=?',
                           (strategy, inst, pos_side)).fetchone():
            return False, f'共用風控：{strategy} {inst} {pos_side} 已佔格'
        used = self._used()
        if strategy in self.counted and used >= self.max_slots:
            return False, f'Long02 獨立風控名額已滿 {used}/{self.max_slots}'
        return True, ''

    # -------------------------------------------------------------- 寫入
    def reserve(self, strategy, inst, pos_side, cl_ord_id, sz=None):
        """原子：檢查日虧 → 檢查名額 → 寫入 reserved。"""
        def run():
            ok, why = self._check(strategy, inst, pos_side)
            if not ok:
                self._journal(strategy, inst, 'reserve_denied', why)
                return False, why
            now = self.clock()
            self.db.execute('INSERT INTO slots(strategy,inst,pos_side,cl_ord_id,state,sz,filled_sz,reserved_ms,updated_ms)'
                            " VALUES(?,?,?,?,'reserved',?,'0',?,?)",
                            (strategy, inst, pos_side, cl_ord_id, None if sz is None else str(sz), now, now))
            self._journal(strategy, inst, 'reserve', cl_ord_id)
            return True, ''
        return self._tx(run)

    def mark_live(self, cl_ord_id, ord_id=None, sz=None):
        def run():
            self.db.execute("UPDATE slots SET state='live', ord_id=COALESCE(?,ord_id), sz=COALESCE(?,sz), updated_ms=?"
                            " WHERE cl_ord_id=? AND state='reserved'",
                            (ord_id, None if sz is None else str(sz), self.clock(), cl_ord_id))
        self._tx(run)

    def release(self, cl_ord_id, reason):
        def run():
            row = self.db.execute('SELECT strategy,inst FROM slots WHERE cl_ord_id=?', (cl_ord_id,)).fetchone()
            self.db.execute('DELETE FROM slots WHERE cl_ord_id=?', (cl_ord_id,))
            if row:
                self._journal(row[0], row[1], 'release', f'{cl_ord_id} {reason}')
            return bool(row)
        return self._tx(run)

    def update_fill(self, cl_ord_id, acc_fill_sz, parent_terminal):
        """部分成交 / 全部成交。成交量 > 0 不釋放；父單終結且 0 成交才釋放。"""
        acc = D(str(acc_fill_sz or '0'))
        def run():
            if acc > 0:
                state = 'position' if parent_terminal else 'partial'
                self.db.execute('UPDATE slots SET state=?, filled_sz=?, updated_ms=? WHERE cl_ord_id=?',
                                (state, format(acc, 'f'), self.clock(), cl_ord_id))
                return state
            if parent_terminal:
                row = self.db.execute('SELECT strategy,inst FROM slots WHERE cl_ord_id=?', (cl_ord_id,)).fetchone()
                self.db.execute('DELETE FROM slots WHERE cl_ord_id=?', (cl_ord_id,))
                if row:
                    self._journal(row[0], row[1], 'release', f'{cl_ord_id} canceled_no_fill')
                return 'released'
            return 'live'
        return self._tx(run)

    def record_pnl(self, event_id, strategy, inst, ts_ms, gross, fee=ZERO, funding=ZERO, net=None, source=''):
        """冪等入帳（event_id 重複則忽略），日期以台北 00:00 換日。"""
        def run():
            return self._record_pnl(event_id, strategy, inst, ts_ms, gross, fee, funding, net, source)
        return self._tx(run)

    def _record_pnl(self, event_id, strategy, inst, ts_ms, gross, fee, funding, net, source):
        gross, fee, funding = D(str(gross)), D(str(fee)), D(str(funding))
        net = gross + fee + funding if net is None else D(str(net))
        if any(not x.is_finite() for x in (gross,fee,funding,net)):
            raise ValueError('拒絕非有限損益，不記為零')
        cur = self.db.execute('INSERT OR IGNORE INTO pnl_events VALUES(?,?,?,?,?,?,?,?,?,?)',
                              (event_id, strategy, inst, taipei_day(ts_ms), ts_ms, format(gross, 'f'),
                               format(fee, 'f'), format(funding, 'f'), format(net, 'f'), source))
        if cur.rowcount:
            self._journal(strategy, inst, 'pnl', f'{event_id} net={net} src={source}')
        return bool(cur.rowcount)

    def close_cycle(self, strategy, inst, pos_side, event_id, ts_ms, gross, fee=ZERO, funding=ZERO, net=None, source=''):
        """平倉：損益入帳與釋放名額在同一交易，避免「格已釋放、虧損未入帳」的空窗。"""
        def run():
            added = self._record_pnl(event_id, strategy, inst, ts_ms, gross, fee, funding, net, source)
            self.db.execute('DELETE FROM slots WHERE strategy=? AND inst=? AND pos_side=?', (strategy, inst, pos_side))
            self._journal(strategy, inst, 'release', f'{event_id} closed')
            return added
        return self._tx(run)

    # -------------------------------------------------------------- 對帳
    def reconcile(self, strategy, pos_side, local_active, exchange_pending, exchange_positions,
                  exchange_algos=(), now_ms=None):
        """重啟或每輪核對：本地狀態 + 交易所快照 → 佔格。

        local_active      {clOrdId: instId}，本地 orders 表 phase in (intent, active)
        exchange_pending  交易所全部未成交一般掛單（不分方向、不分策略）
        exchange_positions 交易所全部非零持倉
        exchange_algos    交易所全部策略委託（僅作外部紀錄）
        規則：
          1. 交易所上有本策略前綴的掛單 → 必佔格（live / partial）
          2. 本地仍 active 的單 → 必佔格；有部位 → position；否則保留原狀態
          3. 帳本有、但交易所無單、無部位、本地也不再 active → 釋放
             （同策略只有一個 process 會對帳自己的格，且 enter() 與 sync() 在同一執行緒，
              因此 reserved 無本地紀錄＝在「預留→寫 intent」之間當機，尚未送單，可直接釋放；
              reserve_grace_ms 預設 0，可調大作保守緩衝）
          4. 帳本有、本地已 done、但交易所仍有部位 → 保留為 position（寧可多算）
          5. 外部單（O / 其他 / 未列入 counted 的分類）只寫 external_seen，不改帳本格、不改單
        回傳 dict(added, released, updated, over_capacity, external)。
        """
        now = self.clock() if now_ms is None else now_ms

        def run():
            res = dict(added=[], released=[], updated=[], over_capacity=False, external=0)
            own_pending = {}
            for r in exchange_pending:
                cat, role = classify(r.get('clOrdId'))
                if cat == strategy and role == 'entry' and r.get('posSide') == pos_side:
                    own_pending[r['clOrdId']] = r
            pos_insts = {p['instId'] for p in exchange_positions
                         if p.get('posSide') == pos_side and D(p.get('pos') or '0') != 0}
            existing = {r[0]: r for r in self.db.execute(
                'SELECT inst,cl_ord_id,state,reserved_ms FROM slots WHERE strategy=? AND pos_side=?',
                (strategy, pos_side))}
            want = {}   # inst -> (cid, state, filled)
            for cid, r in own_pending.items():
                acc = D(r.get('accFillSz') or '0')
                want[r['instId']] = (cid, 'partial' if acc > 0 else 'live', acc)
            for cid, inst in local_active.items():
                if inst in want:
                    continue
                if inst in pos_insts:
                    want[inst] = (cid, 'position', None)
                elif inst in existing:
                    want[inst] = (cid, existing[inst][2], None)
                else:
                    want[inst] = (cid, 'reserved', None)
            for inst, (cid, state, acc) in want.items():
                if inst in existing:
                    if existing[inst][2] != state or existing[inst][1] != cid:
                        self.db.execute('UPDATE slots SET state=?, cl_ord_id=?, filled_sz=COALESCE(?,filled_sz), updated_ms=?'
                                        ' WHERE strategy=? AND inst=? AND pos_side=?',
                                        (state, cid, None if acc is None else format(acc, 'f'), now, strategy, inst, pos_side))
                        res['updated'].append((inst, state))
                    elif acc is not None:
                        self.db.execute('UPDATE slots SET filled_sz=? WHERE strategy=? AND inst=? AND pos_side=?',
                                        (format(acc, 'f'), strategy, inst, pos_side))
                else:
                    # 另一筆同 clOrdId 的舊列（理論上不會）先刪，保證不重複
                    self.db.execute('DELETE FROM slots WHERE cl_ord_id=?', (cid,))
                    self.db.execute('INSERT INTO slots(strategy,inst,pos_side,cl_ord_id,state,filled_sz,reserved_ms,updated_ms,note)'
                                    " VALUES(?,?,?,?,?,?,?,?,'recovered')",
                                    (strategy, inst, pos_side, cid, state, format(acc or ZERO, 'f'), now, now))
                    res['added'].append((inst, state))
                    self._journal(strategy, inst, 'recover', f'{cid} {state}')
            for inst, (_, cid, state, reserved_ms) in existing.items():
                if inst in want:
                    continue
                if inst in pos_insts:
                    if state != 'position':
                        self.db.execute("UPDATE slots SET state='position', updated_ms=? WHERE strategy=? AND inst=? AND pos_side=?",
                                        (now, strategy, inst, pos_side))
                        res['updated'].append((inst, 'position'))
                    continue
                # Only release an orphaned 'reserved' slot (crash between reserve() and local intent write)
                # after a conservative grace window; never auto-release live/partial/position slots.
                if state == 'reserved' and reserved_ms and (now - int(reserved_ms)) > max(self.reserve_grace_ms, 60_000):
                    self.db.execute('DELETE FROM slots WHERE strategy=? AND inst=? AND pos_side=? AND state=?',
                                    (strategy, inst, pos_side, 'reserved'))
                    res['released'].append((inst, 'orphan_reserved'))
                    self._journal(strategy, inst, 'release_orphan_reserved', f'{cid} age_ms={now - int(reserved_ms)}')
                continue
            # 外部單紀錄（只記錄）
            self.db.execute('DELETE FROM external_seen')
            for kind, rows, key in (('order', exchange_pending, 'ordId'), ('algo', exchange_algos, 'algoId')):
                for r in rows:
                    cat, _ = row_category(r)
                    if cat in (CAT_LONG, CAT_SHORT) or cat in self.counted:
                        continue
                    cid = (order_ids(r) or [''])[0]
                    self.db.execute('INSERT OR REPLACE INTO external_seen VALUES(?,?,?,?,?,?,?,?)',
                                    (f'{kind}:{r.get(key) or cid}', cat, kind, r.get('instId'), r.get('posSide') or 'net',
                                     cid, now, now))
                    res['external'] += 1
            owned = {(r[0], r[1]) for r in self.db.execute('SELECT inst,pos_side FROM slots')}
            for p in exchange_positions:
                if D(p.get('pos') or '0') == 0:
                    continue
                k = (p['instId'], p.get('posSide') or 'net')
                if k in owned:
                    continue
                self.db.execute('INSERT OR REPLACE INTO external_seen VALUES(?,?,?,?,?,?,?,?)',
                                (f'pos:{k[0]}:{k[1]}', CAT_EXTERNAL, 'position', k[0], k[1], '', now, now))
                res['external'] += 1
            res['over_capacity'] = self._used() > self.max_slots
            if res['added'] or res['released'] or res['over_capacity']:
                self._journal(strategy, '*', 'reconcile', res)
            return res
        return self._tx(run)
