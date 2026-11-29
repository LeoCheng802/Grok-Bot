"""Synthetic offline tests for isolating the Telegram order-notice poll (補查) from trading management.
Usage: python test_notice_worker.py /path/OPT01_Short.py /path/Long02.py   (Long02 needs the real long02_risk.py beside it)
Written for candidate C (background notice worker). On candidate B (synchronous poll) the C-only tests fail by design
("B: no isolated worker") and the slow-query test reproduces B's blocking (expected FAIL on B).
Fake transport only: OPT01 requests.Session.request and Long02 urlopen are replaced in-process; the real
OkxClient.private_req / Exchange.call code runs on top. No network, no main(), no exchange writes, no real Telegram.
"""
import ast, io, json, os, socket, sys, tempfile, threading, time, types, unittest, importlib.util
from pathlib import Path
import sqlite3   # C10: real second connection for outbox lock tests
from unittest.mock import Mock
from urllib.error import HTTPError
PATHS = [Path(p) for p in sys.argv[1:3]]; del sys.argv[1:1 + len(PATHS)]
def deny(*a, **k): raise AssertionError('Real network prohibited')
socket.socket.connect = deny
for key in list(os.environ):
    if any(w in key.upper() for w in ('TOKEN', 'SECRET', 'PASSPHRASE', 'API_KEY', 'TG_CHAT', 'TELEGRAM')): os.environ.pop(key)
def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
S = load(PATHS[0], 'nw_short'); L = load(PATHS[1], 'nw_long')
SETTINGS = {'TG_TOKEN': 'synthetic-token', 'TG_CHAT': 'synthetic-chat'}
CREDS = dict(API_KEY='synthetic-key', SECRET_KEY='synthetic-secret', PASSPHRASE='synthetic-pass')
SLOW_SECONDS = 12.0        # one synthetic order query that hangs 12 s (sync requests are not interrupted by a budget)
LOOP_BOUND_SECONDS = 1.0   # acceptance: 3 management rounds must all run within this bound despite the slow query
MAIN = threading.main_thread().ident
FORBIDDEN_TOKENS = {'save_state', 'load_state', 'PROTECTION_ACKED', 'PROTECTED', 'RiskLedger', 'SR', 'Manager',
                    'run_cycle', 'reconcile_intents', 'cancel-order', 'cancel-batch-orders', 'cancel-algos', 'order-algo',
                    'close-position', 'amend-order', 'batch-orders', 'POST', 'daily', 'halt'}
_quiet = threading.excepthook
C11_NEEDLE_GLOBAL = '補查交接失敗'   # C11: marker of the hand-off failure warning

def has_c(m): return hasattr(m, '_TelegramPollWorker')
def console_idle(w, timeout):
    """C8: bounded wait for the console consumer's completion signal (Condition), not a sleep loop.
    Falls back to bounded polling only on C7, which has no completion signal."""
    c = getattr(w, 'console', None)
    if c is None: return True
    if hasattr(c, 'wait_idle'): return c.wait_idle(timeout)
    return wait_until(lambda: c.done_seq >= c.seq, timeout)
def wait_until(pred, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred(): return True
        time.sleep(0.02)
    return pred()

class Crash(BaseException):
    """Escapes `except Exception` inside the worker -> the worker thread dies."""

class Transport:
    """Records every exchange request with its thread; `behave(method, url)` returns (status, json) or sleeps/raises."""
    def __init__(self): self.calls, self.behave, self.lock = [], (lambda method, url: (200, {'code': '0', 'data': []})), threading.Lock()
    def record(self, method, url, data, owner):
        with self.lock: self.calls.append(dict(thread=threading.get_ident(), method=method, url=url, data=data, owner=owner, at=time.monotonic()))

class FakeResp:
    def __init__(self, status, payload): self.status_code, self.payload = status, payload
    def raise_for_status(self):
        if self.status_code >= 400:
            import requests; raise requests.HTTPError(f'{self.status_code} Client Error: Too Many Requests for url: synthetic')
    def json(self): return self.payload

class DBProxy:
    """Wraps the reporter's notification SQLite connection and records which thread touches it."""
    def __init__(self, db, uses): self._db, self._uses = db, uses
    def _mark(self): self._uses.append(threading.get_ident())
    def execute(self, *a, **k): self._mark(); return self._db.execute(*a, **k)
    def __enter__(self): self._mark(); return self._db.__enter__()
    def __exit__(self, *a): self._mark(); return self._db.__exit__(*a)
    def close(self): return self._db.close()
    def __getattr__(self, name): self._mark(); return getattr(self._db, name)

class Base:
    module = None; name = ''; side = ''; pos = ''
    OVERRIDES = dict(TG_POLL_RATE_PER_SECOND=50.0)
    def setUp(self):
        m = self.module
        threading.excepthook = lambda args: None if issubclass(args.exc_type, Crash) else _quiet(args)
        self.saved = {k: getattr(m, k) for k in ('TG_POLL_RATE_PER_SECOND', 'TG_POLL_QUEUE_MAX', 'TG_POLL_MAX_RESTARTS',
                                                  'TG_POLL_RESTART_BACKOFF_SECONDS', 'TG_POLL_RESTART_WINDOW_SECONDS', 'TG_POLL_MAX_LINGERING',
                                                  'TG_POLL_ALERT_INTERVAL_SECONDS', '_tg_poll_clock', '_tg_poll_make_client') if hasattr(m, k)}
        for k, v in self.OVERRIDES.items():
            if hasattr(m, k): setattr(m, k, v)
        if hasattr(m, '_TG_POLL_WORKER'): m._TG_POLL_WORKER = None
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.warn = Mock(); self.r = m._TelegramReporter(self.tmp.name, SETTINGS, self.name, self.warn, worker=False); m.TG_REPORTER = self.r
        self.db_uses = []; self.r.db = DBProxy(self.r.db, self.db_uses)
        self.t = Transport(); self.release = threading.Event(); self.addCleanup(self.release.set)
        self.trading = self.make_trading(); self.install_transport()
    def tearDown(self):
        m = self.module
        try:
            w = getattr(m, '_TG_POLL_WORKER', None)
            if w is not None:
                try: w.shutdown()
                except RuntimeError: pass            # a test replaced w.thread with a never-started stand-in
                m._TG_POLL_WORKER = None
            self.release.set(); self.uninstall_transport()
        finally:
            for k, v in self.saved.items(): setattr(m, k, v)
            m.TG_REPORTER = None; self.r.db.close(); threading.excepthook = _quiet
    # --- helpers
    def row(self, i=1, **changes):
        base = dict(ordId=f'o{i}', clOrdId=f'SYNTH{i}', instId='TEST-USDT-SWAP', side=self.side, posSide=self.pos, tdMode='cross',
                    sz='10', accFillSz='0', px='1.23', state='live', cTime=str(self.r.order_notices_started_ms + 1),
                    uTime=str(self.r.order_notices_started_ms + 2))
        base.update(changes); return base
    def register(self, n=1, **changes):
        rows = [self.row(i, **changes) for i in range(1, n + 1)]
        for row in rows: self.r.observe_order(row)
        self.due(); return rows
    def due(self):
        with self.r.db: self.r.db.execute('update order_notices set next_check=0')
    def keys(self): return [k for k, in self.r.db.execute('select id from outbox order by rowid')]
    def worker(self): return getattr(self.module, '_TG_POLL_WORKER', None)
    def need_c(self):
        if not has_c(self.module): self.fail('B: no isolated worker (feature absent in this candidate)')
    def answer(self, rows_by_ord):
        def behave(method, url):
            for oid, row in rows_by_ord.items():
                if 'ordId=' + oid in url: return 200, {'code': '0', 'data': [row]}
            return 200, {'code': '0', 'data': []}
        self.t.behave = behave
    def settle(self):
        """Run the main-side poll, let a C worker answer, then run the main side again to apply results."""
        m = self.module; m._telegram_poll_orders(self.trading)
        w = self.worker()
        if w is not None:
            wait_until(lambda: not w.pending or w.results.qsize() >= len(w.pending) or not w.thread.is_alive(), 5.0)
            m._telegram_poll_orders(self.trading)
    def order_calls(self): return [c for c in self.t.calls if 'trade/order' in c['url']]

class ShortBase(Base):
    module, name, side, pos = S, '空單', 'sell', 'short'
    def make_trading(self):
        c = S.OkxClient(CREDS['API_KEY'], CREDS['SECRET_KEY'], CREDS['PASSPHRASE'], demo=False, allow_trading=True)
        self.trading_session = c.session; return c
    def install_transport(self):
        import requests
        t, self.orig = self.t, requests.Session.request; trading_session = self.trading_session
        def fake(sess, method, url, headers=None, data=None, timeout=None, **kw):
            t.record(method, url, data, 'trading' if sess is trading_session else 'other')
            status, payload = t.behave(method, url)
            return FakeResp(status, payload)
        requests.Session.request = fake
    def uninstall_transport(self):
        import requests; requests.Session.request = self.orig
    def poison_trading(self): self.trading.private_req = Mock(side_effect=AssertionError('trading client used for notice poll'))

class LongBase(Base):
    module, name, side, pos = L, '多單', 'buy', 'long'
    def make_trading(self): return L.Exchange(dict(CREDS), read_only=False)
    def install_transport(self):
        t, self.orig = self.t, L.urlopen
        def fake(request, timeout=None):
            t.record(request.get_method(), request.full_url, request.data, 'unknown')
            status, payload = t.behave(request.get_method(), request.full_url)
            if status >= 400: raise HTTPError(request.full_url, status, 'Too Many Requests', {}, io.BytesIO(json.dumps(payload).encode()))
            return _Ctx(io.BytesIO(json.dumps(payload).encode()))
        L.urlopen = fake
    def uninstall_transport(self): L.urlopen = self.orig
    def poison_trading(self): self.trading.call = Mock(side_effect=AssertionError('trading client used for notice poll'))

class _Ctx:
    def __init__(self, body): self.body = body
    def __enter__(self): return self.body
    def __exit__(self, *a): return False

class Tests:
    # 1. slow query must not delay the management loop (B: expected FAIL, reproduces the block)
    def test_slow_query_does_not_delay_management_loop(self):
        self.register(1)
        def slow(method, url):
            if 'trade/order' in url: self.release.wait(SLOW_SECONDS)
            return 200, {'code': '0', 'data': []}
        self.t.behave = slow
        manage_times, start = [], time.monotonic()
        for _ in range(3):                         # stand-in for: run_cycle / Manager work, then the notice poll
            manage_times.append(time.monotonic() - start)
            self.module._telegram_poll_orders(self.trading)
        elapsed = time.monotonic() - start
        self.assertLess(elapsed, LOOP_BOUND_SECONDS, f'3 management rounds took {elapsed:.1f}s (rounds at {manage_times})')
        self.assertNotIn('canceled:o1', self.keys())
    # 2. queries go through the worker's own GET-only client, never the trading client; exact ordId GET only
    def test_worker_uses_own_client_get_only(self):
        self.need_c(); self.poison_trading()
        row = self.register(1)[0]; self.answer({'o1': dict(row, state='canceled')})
        self.settle()
        calls = self.order_calls(); self.assertEqual(len(calls), 1)
        c = calls[0]
        self.assertEqual(c['method'], 'GET'); self.assertIsNone(c['data']); self.assertNotEqual(c['thread'], MAIN)
        self.assertIn('/api/v5/trade/order?', c['url']); self.assertIn('ordId=o1', c['url']); self.assertIn('instId=TEST-USDT-SWAP', c['url'])
        if self.module is S: self.assertEqual(c['owner'], 'other')     # not the trading requests.Session
        own = self.module._tg_poll_make_client(self.trading)()
        self.assertIsNot(own, self.trading)
        if self.module is S: self.assertFalse(own.allow_trading); self.assertIsNot(own.session, self.trading.session)
        else: self.assertTrue(own.read_only)
        self.assertIn('canceled:o1', self.keys())
    # 3. worker thread never touches SQLite; main thread is the only user of the notification DB
    def test_no_sqlite_from_worker_thread(self):
        connects = []; orig = self.module._tg_sqlite.connect
        self.module._tg_sqlite.connect = lambda *a, **k: (connects.append(threading.get_ident()), orig(*a, **k))[1]
        try:
            row = self.register(2)[0]; self.answer({'o1': dict(row, state='canceled')}); self.db_uses.clear()
            self.settle()
        finally: self.module._tg_sqlite.connect = orig
        self.assertTrue(self.db_uses); self.assertEqual(set(self.db_uses), {MAIN}); self.assertEqual(connects, [])
        self.assertTrue(self.order_calls())
    # 4. bounded queues: full -> drop + count, never block
    def test_queue_full_drops_without_blocking(self):
        self.need_c(); self.module.TG_POLL_QUEUE_MAX = 1
        self.register(3)
        def block(method, url): self.release.wait(10); return 200, {'code': '0', 'data': []}
        self.t.behave = block
        start = time.monotonic(); self.module._telegram_poll_orders(self.trading); elapsed = time.monotonic() - start
        w = self.worker(); self.assertLess(elapsed, 0.5)
        self.assertGreaterEqual(w.counts['dropped_requests'], 1); self.assertLessEqual(w.requests.qsize(), 1)
        self.assertTrue(any('未知' in str(c.args[0]) for c in self.warn.call_args_list))
        self.assertEqual(self.r.db.execute('select count(*) from order_notices where terminal=0').fetchone()[0], 3)
    # 4b. result-queue drops are surfaced (counter is read and warned), never blocking the worker or main loop
    def test_result_queue_drop_is_counted_and_warned(self):
        self.need_c(); m = self.module; m.TG_POLL_QUEUE_MAX = 1
        m._telegram_poll_orders(self.trading); w = self.worker()          # creates the worker; nothing is due yet
        self.assertIsNotNone(w); rows = [self.row(1), self.row(2)]
        self.answer({r['ordId']: r for r in rows})
        w.submit('o1', {k: rows[0].get(k, '') for k in ('ordId', 'instId', 'clOrdId', 'side', 'posSide', 'tdMode')})
        self.assertTrue(wait_until(lambda: w.results.qsize() == 1))
        w.submit('o2', {k: rows[1].get(k, '') for k in ('ordId', 'instId', 'clOrdId', 'side', 'posSide', 'tdMode')})
        self.assertTrue(wait_until(lambda: w.beat['dropped_results'] >= 1))   # worker dropped it instead of waiting
        self.assertTrue(w.thread.is_alive())
        m._telegram_poll_orders(self.trading)
        self.assertEqual(w.counts['dropped_results'], 1)
        self.assertTrue(any('丟棄' in str(c.args[0]) for c in self.warn.call_args_list))
        self.assertIn('o2', w.pending)                  # no result -> later marked unknown by the watchdog, notification only
        self.assertEqual(w.new_result_drops(), 0)       # delta semantics: not re-reported
    # 2b. properties of the three old tests' later assertions (they stop at the first failing assertion on C):
    #     test_poll_failure_returns_and_is_read_only (rest), test_reconciliation_uses_exact_order_get_only (rest)
    def test_failed_queries_keep_three_orders_open_read_only(self):
        from urllib.parse import urlparse, parse_qs
        self.need_c(); self.poison_trading(); self.register(3)
        self.t.behave = lambda method, url: (200, {'code': '1', 'msg': 'synthetic failure', 'data': []})
        self.settle()                                                  # must not raise into the management loop
        calls = self.order_calls(); self.assertEqual(len(calls), 3)
        for c in calls:
            self.assertEqual(c['method'], 'GET'); self.assertIsNone(c['data'])
            u = urlparse(c['url']); self.assertEqual(u.path, '/api/v5/trade/order')
            self.assertEqual(set(parse_qs(u.query)), {'instId', 'ordId'})
            self.assertEqual(parse_qs(u.query)['instId'], ['TEST-USDT-SWAP'])   # exact instId, as in the old reconciliation test
        self.assertEqual(sorted(parse_qs(urlparse(c['url']).query)['ordId'][0] for c in calls), ['o1', 'o2', 'o3'])
        self.assertEqual(self.r.db.execute('select count(*) from order_notices where terminal=0').fetchone()[0], 3)
        kinds = [k.split(':')[0] for k in self.keys()]
        self.assertNotIn('canceled', kinds); self.assertNotIn('cancel-filled', kinds)
    def test_reconciliation_exact_get_and_foreign_or_mismatch_ignored(self):
        self.need_c(); row = self.register(1)[0]
        self.answer({'o1': dict(row, state='canceled', clOrdId='foreign')}); self.settle()   # identity mismatch
        self.assertNotIn('canceled:o1', self.keys())
        self.due(); self.answer({'o1': dict(row, state='canceled')}); self.settle()
        self.assertIn('canceled:o1', self.keys())
        calls = self.order_calls(); self.assertTrue(all(c['method'] == 'GET' for c in calls))
    # 5. freshness: stale result discarded -> UNKNOWN, no notice from it
    def test_stale_result_discarded(self):
        self.need_c(); clock = [1000.0]; self.module._tg_poll_clock = lambda: clock[0]
        row = self.register(1)[0]; self.answer({'o1': dict(row, state='canceled')})
        self.module._telegram_poll_orders(self.trading); w = self.worker()
        self.assertTrue(wait_until(lambda: w.results.qsize() == 1))
        clock[0] += self.module.TG_POLL_RESULT_TTL_SECONDS + 1
        self.module._telegram_poll_orders(self.trading)
        self.assertEqual(w.counts['stale'], 1); self.assertNotIn('canceled:o1', self.keys())
        self.assertEqual(self.r.db.execute("select terminal from order_notices where ord_id='o1'").fetchone()[0], 0)
    # 5b. duplicates / superseded results are ignored (dedupe)
    def test_duplicate_and_superseded_results_ignored(self):
        self.need_c(); row = self.register(1)[0]; self.answer({'o1': dict(row, state='canceled', accFillSz='3')})
        self.settle(); w = self.worker(); self.assertIn('canceled:o1', self.keys())
        bogus = dict(req_id=w.seq, ord_id='o1', queried_at=self.module._tg_poll_clock(), status='ok', reason='', row=dict(row, state='filled', accFillSz='10'))
        w.results.put_nowait(dict(bogus)); w.results.put_nowait(dict(bogus, req_id=999))
        self.module._telegram_poll_orders(self.trading)
        self.assertEqual(w.counts['superseded'], 2); self.assertEqual(self.keys().count('canceled:o1'), 1); self.assertNotIn('cancel-filled:o1', self.keys())
    # 6. crash -> watchdog marks UNKNOWN, restarts (bounded), then works again
    def test_worker_crash_restart_and_unknown(self):
        self.need_c(); m = self.module; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0; m.TG_POLL_MAX_RESTARTS = 2
        row = self.register(1)[0]
        def crash(method, url): raise Crash()
        self.t.behave = crash
        m._telegram_poll_orders(self.trading); w = self.worker(); first = w.thread
        self.assertTrue(wait_until(lambda: not first.is_alive()))
        m._telegram_poll_orders(self.trading)
        self.assertEqual(w.counts['restarts'], 1); self.assertIsNot(w.thread, first); self.assertTrue(w.thread.is_alive())
        self.assertTrue(any('worker-dead' in str(c.args[0]) for c in self.warn.call_args_list))
        self.assertEqual([k for k in self.keys() if not k.startswith(('accepted:', 'poll-alert:'))], [])   # C2: a degraded alert is allowed, a cancel/fill notice is not
        self.answer({'o1': dict(row, state='canceled')}); self.due(); self.settle()
        self.assertIn('canceled:o1', self.keys())
        # bounded: keep crashing -> after MAX restarts the worker is disabled, orders stay UNKNOWN (notification only)
        self.t.behave = crash
        for i in range(2, 6):
            self.register(1, ordId=f'x{i}', clOrdId=f'X{i}'); cur = w.thread
            m._telegram_poll_orders(self.trading); wait_until(lambda: not cur.is_alive(), 2.0); m._telegram_poll_orders(self.trading)
        self.assertTrue(w.disabled); self.assertEqual(w.counts['restarts'], 2)
    # 6b. stuck worker (query hangs beyond the stuck threshold) -> abandoned, UNKNOWN, fresh generation
    def test_stuck_worker_detected_and_replaced(self):
        self.need_c(); m = self.module; clock = [1000.0]; m._tg_poll_clock = lambda: clock[0]; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0
        row = self.register(1)[0]
        def block(method, url): self.release.wait(10); return 200, {'code': '0', 'data': [dict(row, state='canceled')]}
        self.t.behave = block
        m._telegram_poll_orders(self.trading); w = self.worker(); first, old_results = w.thread, w.results
        self.assertTrue(wait_until(lambda: w.beat['busy_since'] is not None))
        clock[0] += m.TG_POLL_STUCK_SECONDS + 1; m._telegram_poll_orders(self.trading)
        self.assertEqual(w.counts['restarts'], 1); self.assertIsNot(w.thread, first); self.assertFalse(w.pending)
        self.release.set(); first.join(3)
        self.assertEqual(old_results.qsize(), 0)          # abandoned generation publishes nothing
        m._telegram_poll_orders(self.trading); self.assertNotIn('canceled:o1', self.keys())
    # 6c. restart schedule with a fake clock: first restart immediate, then gaps 5/10/20/40 s, 5 restarts max (6 generations)
    def test_restart_schedule_fake_clock(self):
        self.need_c(); m = self.module; clock = [1000.0]; m._tg_poll_clock = lambda: clock[0]
        self.assertEqual((m.TG_POLL_MAX_RESTARTS, m.TG_POLL_RESTART_BACKOFF_SECONDS), (5, 5.0))
        m._telegram_poll_orders(self.trading); w = self.worker(); generations = [w.thread]
        self.assertEqual(w.next_restart, 0.0)
        def kill_and_supervise(at):
            clock[0] = 1000.0 + at; before = w.restarts
            w.thread = threading.Thread(target=lambda: None)          # never started -> reported dead
            w.supervise()
            if w.restarts != before: generations.append(w.thread)
            return w.restarts - before
        offsets = [(0, 1), (4.9, 0), (5, 1), (14.9, 0), (15, 1), (34.9, 0), (35, 1), (74.9, 0), (75, 1), (154.9, 0), (155, 0), (1799.9, 0)]   # cap reached: cooling down (C2: not a lifetime cap)
        for at, expected in offsets: self.assertEqual(kill_and_supervise(at), expected, f'at +{at}s')
        self.assertEqual(w.restarts, 5); self.assertTrue(w.disabled); self.assertEqual(len(generations), 6); self.assertEqual(getattr(w, 'disabled_reason', None), 'restart-limit')
        self.assertEqual(w.next_restart, 1000.0 + 75 + 80)             # the 80 s written on the 5th restart never allows a 6th
        for g in generations[1:]: self.assertTrue(g.daemon)
        w.thread = generations[-1]                                      # drop the never-started stand-in so teardown can join
    # ---- C2 (復盤 review of fcb36e71): each test below FAILS on 75b42b94 and PASSES on C2 ----
    def _kill(self, w):
        """Make the current generation look dead (never-started thread); supervise() then abandons/restarts it."""
        w.thread = threading.Thread(target=lambda: None)
    # C2-1. restart cap is a sliding window, not a lifetime cap: cool down, then resume; alert while disabled/degraded
    def test_c2_restart_window_slides_and_resumes_with_alert(self):
        self.need_c(); m = self.module; clock = [1000.0]; m._tg_poll_clock = lambda: clock[0]
        m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0; m.TG_POLL_MAX_RESTARTS = 2; m.TG_POLL_RESTART_WINDOW_SECONDS = 600.0
        row = self.register(1)[0]
        m._telegram_poll_orders(self.trading); w = self.worker()
        for _ in range(2): self._kill(w); clock[0] += 1; m._telegram_poll_orders(self.trading)
        self.assertEqual(w.restarts, 2); self.assertFalse(w.disabled)
        self._kill(w); clock[0] += 1; m._telegram_poll_orders(self.trading)
        self.assertTrue(w.disabled); self.assertEqual(getattr(w, 'disabled_reason', None), 'restart-limit'); self.assertEqual(w.restarts, 2)
        alerts = [k for k in self.keys() if k.startswith('poll-alert:disabled:')]
        self.assertEqual(len(alerts), 1)
        body = self.r.db.execute("select body from outbox where id=?", (alerts[0],)).fetchone()[0]
        self.assertIn('已停用', body); self.assertIn('restart-limit', body); self.assertNotIn('synthetic', body)
        m._telegram_poll_orders(self.trading)                                   # same time bucket: no duplicate
        self.assertEqual(len([k for k in self.keys() if k.startswith('poll-alert:disabled:')]), 1)
        # periodic: a later time bucket while still disabled sends again (wall clock shifted, no real send)
        real = time.time; shift = [m.TG_POLL_ALERT_INTERVAL_SECONDS + 5]
        time.time = lambda: real() + shift[0]
        try: m._telegram_poll_orders(self.trading)
        finally: time.time = real
        self.assertEqual(len([k for k in self.keys() if k.startswith('poll-alert:disabled:')]), 2)
        clock[0] += 590                                                           # still inside the window
        m._telegram_poll_orders(self.trading); self.assertTrue(w.disabled)
        clock[0] += 15                                                            # both restarts aged out -> resume
        m._telegram_poll_orders(self.trading)
        self.assertFalse(w.disabled); self.assertTrue(w.thread.is_alive()); self.assertEqual(w.restarts, 3)
        self.answer({'o1': dict(row, state='canceled')}); self.due(); self.settle()
        self.assertIn('canceled:o1', self.keys())                                 # polling works again after cool-down
        self.assertTrue(any(k.startswith('poll-alert:degraded:') for k in self.keys()))   # recent restarts -> degraded alert
    # C2-1b. lingering (abandoned, still-blocked) threads are capped under the sliding window
    def test_c2_lingering_threads_bounded(self):
        self.need_c(); m = self.module; clock = [1000.0]; m._tg_poll_clock = lambda: clock[0]
        m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0; m.TG_POLL_MAX_RESTARTS = 50; m.TG_POLL_MAX_LINGERING = 2
        self.register(1)
        def block(method, url): self.release.wait(20); return 200, {'code': '0', 'data': []}
        self.t.behave = block; generations = []
        m._telegram_poll_orders(self.trading); w = self.worker(); generations.append(w.thread)
        for _ in range(6):
            self.due(); m._telegram_poll_orders(self.trading)
            wait_until(lambda: w.beat['busy_since'] is not None, 1.0)
            clock[0] += m.TG_POLL_STUCK_SECONDS + 1; m._telegram_poll_orders(self.trading)
            if w.thread not in generations: generations.append(w.thread)
        self.assertEqual(getattr(w, 'disabled_reason', None), 'lingering-threads'); self.assertTrue(w.disabled)
        self.assertLessEqual(sum(t.is_alive() for t in generations), m.TG_POLL_MAX_LINGERING + 1)
        self.assertLessEqual(len(generations), m.TG_POLL_MAX_LINGERING + 1)
        self.assertTrue(any(k.startswith('poll-alert:disabled:') for k in self.keys()))
        self.release.set()
        wait_until(lambda: not any(t.is_alive() for t in w.abandoned), 3.0)       # abandoned threads end once their request returns
        m._telegram_poll_orders(self.trading); self.assertFalse(w.disabled)       # and polling resumes
    # C4 (執行 static review of b161befa): one stuck thread supervised many times during backoff is counted once
    def test_c4_same_stuck_thread_counted_once(self):
        self.need_c(); m = self.module; clock = [1000.0]; m._tg_poll_clock = lambda: clock[0]
        m.TG_POLL_RESTART_BACKOFF_SECONDS = 1000.0; m.TG_POLL_MAX_RESTARTS = 50; m.TG_POLL_MAX_LINGERING = 3
        self.register(1)
        def block(method, url): self.release.wait(20); return 200, {'code': '0', 'data': []}
        self.t.behave = block
        m._telegram_poll_orders(self.trading); w = self.worker()
        for _ in range(2):                         # gen1 stuck -> immediate restart; gen2 stuck -> backoff blocks restart
            self.due(); m._telegram_poll_orders(self.trading)
            wait_until(lambda: w.beat['busy_since'] is not None, 1.0)
            clock[0] += m.TG_POLL_STUCK_SECONDS + 1; m._telegram_poll_orders(self.trading)
        stuck = w.thread; self.assertEqual(w.restarts, 1); self.assertTrue(stuck.is_alive())
        for _ in range(6):                         # repeated supervise of the same stuck gen2 while still in backoff
            clock[0] += 1; w.supervise()
        self.assertIs(w.thread, stuck); self.assertEqual(w.restarts, 1)
        self.assertEqual(len(w.abandoned), len({id(t) for t in w.abandoned}))
        self.assertEqual(len(w.abandoned), 2)
        self.assertNotEqual(getattr(w, 'disabled_reason', None), 'lingering-threads')
        self.release.set()
    # C5-1 (GPT v1.19 #1): DEFAULT backoff (5/10/20/40/80 s), default caps; the same stuck thread supervised every
    # second while the 40 s backoff runs must be counted once, must not trip lingering-threads, and polling must
    # recover once the stuck threads end. FAILS on b161befa (duplicate appends), PASSES on C4/C5.
    def test_c5_default_backoff_stuck_thread_counted_once_then_recovers(self):
        self.need_c(); m = self.module; clock = [1000.0]; m._tg_poll_clock = lambda: clock[0]
        self.assertEqual((m.TG_POLL_RESTART_BACKOFF_SECONDS, m.TG_POLL_MAX_RESTARTS, m.TG_POLL_MAX_LINGERING,
                          m.TG_POLL_STUCK_SECONDS), (5.0, 5, 5, 30.0))           # defaults, nothing overridden
        m._telegram_poll_orders(self.trading); w = self.worker()
        for at in (1000.0, 1005.0, 1015.0):          # 3 dead generations (idle, no order queried) -> restarts 1..3
            self._kill(w); clock[0] = at; w.supervise()
        self.assertEqual(w.restarts, 3); self.assertEqual(w.next_restart, 1035.0); self.assertEqual(w.abandoned, [])
        row = self.register(1)[0]
        def block(method, url): self.release.wait(20); return 200, {'code': '0', 'data': []}
        self.t.behave = block
        stuck_threads = []
        for _ in range(2):                           # gen4 stuck -> restart 4 (next gap 40 s); gen5 stuck inside that gap
            self.due(); m._telegram_poll_orders(self.trading)
            self.assertTrue(wait_until(lambda: w.beat['busy_since'] is not None, 2.0))
            stuck_threads.append(w.thread)
            clock[0] += m.TG_POLL_STUCK_SECONDS + 1; m._telegram_poll_orders(self.trading)
        self.assertEqual(w.restarts, 4); self.assertIs(w.thread, stuck_threads[1])
        self.assertEqual(w.next_restart, clock[0] - (m.TG_POLL_STUCK_SECONDS + 1) + 40.0)
        while clock[0] + 1 < w.next_restart:          # main loop keeps supervising the same stuck gen5 every second
            clock[0] += 1; m._telegram_poll_orders(self.trading)
            self.assertEqual(len(w.abandoned), 2, f'abandoned counted {len(w.abandoned)} entries for 2 distinct stuck threads')
            self.assertFalse(w.disabled, f'disabled early: {w.disabled_reason}')
        self.assertEqual(len({id(t) for t in w.abandoned}), 2)
        clock[0] = w.next_restart; m._telegram_poll_orders(self.trading)       # backoff over -> restart 5
        self.assertEqual(w.restarts, 5); self.assertFalse(w.disabled); self.assertNotIn(w.thread, stuck_threads)
        self.release.set()
        self.assertTrue(wait_until(lambda: not any(t.is_alive() for t in stuck_threads), 3.0))
        m._telegram_poll_orders(self.trading); self.assertEqual([t for t in w.abandoned if t.is_alive()], [])   # pruned lazily at the next restart check
        self.answer({'o1': dict(row, state='canceled')}); self.due(); self.settle()
        self.assertIn('canceled:o1', self.keys())                               # polling recovered and delivered
    # C5-2 (GPT v1.19 #2): alert body states the recovery condition for its own reason; lingering-threads must not
    # claim it resumes when the window ages out. FAILS on afba1be (one blanket text), PASSES on C5.
    def _alert_bodies(self, kind):
        return [b for k, b in self.r.db.execute('select id, body from outbox order by rowid') if k.startswith('poll-alert:'+kind+':')]
    def test_c5_alert_recovery_text_per_reason(self):
        self.need_c(); m = self.module; clock = [1000.0]; m._tg_poll_clock = lambda: clock[0]
        m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0; m.TG_POLL_MAX_RESTARTS = 50; m.TG_POLL_MAX_LINGERING = 2
        self.register(1)
        def block(method, url): self.release.wait(20); return 200, {'code': '0', 'data': []}
        self.t.behave = block
        m._telegram_poll_orders(self.trading); w = self.worker()
        for _ in range(4):
            if w.disabled: break
            self.due(); m._telegram_poll_orders(self.trading)
            wait_until(lambda: w.beat['busy_since'] is not None, 1.0)
            clock[0] += m.TG_POLL_STUCK_SECONDS + 1; m._telegram_poll_orders(self.trading)
        self.assertEqual(w.disabled_reason, 'lingering-threads')
        body = self._alert_bodies('disabled')[-1]
        self.assertIn('lingering-threads', body)
        self.assertNotIn('視窗過後自動恢復', body)                              # the old blanket claim
        self.assertIn('舊查單執行緒', body); self.assertIn('結束', body); self.assertIn('不會因時間視窗過去而自動恢復', body)
        self.assertIn('通知鎖', body); self.assertIn('不保證立即恢復', body)
        self.assertIn('不保證送達', body); self.assertIn('固定 30 分鐘時間桶', body)
        self.release.set(); wait_until(lambda: not any(t.is_alive() for t in w.abandoned), 3.0)
        # restart-limit: the recovery condition is the sliding window ageing out
        m.TG_POLL_MAX_RESTARTS = w.restarts; real = time.time
        time.time = lambda: real() + m.TG_POLL_ALERT_INTERVAL_SECONDS + 5      # new time bucket (no real send)
        try:
            self.release.clear(); self.t.behave = lambda method, url: (200, {'code': '0', 'data': []})
            if not w.disabled: self._kill(w)
            clock[0] += 1; m._telegram_poll_orders(self.trading)
        finally: time.time = real
        self.assertEqual(w.disabled_reason, 'restart-limit')
        body = self._alert_bodies('disabled')[-1]
        self.assertIn('restart-limit', body); self.assertNotIn('視窗過後自動恢復', body)
        self.assertIn('最舊一次重啟滿 30 分鐘', body); self.assertNotIn('不會因時間視窗過去而自動恢復', body)
    # C5-3: once the lingering threads have ended but the restart backoff is still running, the reason no longer
    # says lingering-threads (its alert would wrongly ask to wait for threads). FAILS on afba1be, PASSES on C5.
    def test_c5_reason_after_lingering_cleared_is_backoff(self):
        self.need_c(); m = self.module; clock = [1000.0]; m._tg_poll_clock = lambda: clock[0]
        m.TG_POLL_RESTART_BACKOFF_SECONDS = 100.0; m.TG_POLL_MAX_LINGERING = 1
        m._telegram_poll_orders(self.trading); w = self.worker()
        self._kill(w); w.supervise(); self.assertEqual((w.restarts, w.next_restart), (1, 1100.0))
        self.register(1)
        def block(method, url): self.release.wait(20); return 200, {'code': '0', 'data': []}
        self.t.behave = block
        self.due(); m._telegram_poll_orders(self.trading)
        self.assertTrue(wait_until(lambda: w.beat['busy_since'] is not None, 2.0)); stuck = w.thread
        clock[0] += m.TG_POLL_STUCK_SECONDS + 1; m._telegram_poll_orders(self.trading)
        self.assertTrue(w.disabled); self.assertEqual(w.disabled_reason, 'lingering-threads')
        self.release.set(); self.assertTrue(wait_until(lambda: not stuck.is_alive(), 3.0))
        clock[0] += 1; m._telegram_poll_orders(self.trading)
        self.assertTrue(w.disabled); self.assertEqual(w.disabled_reason, 'restart-backoff')
        self.assertEqual(w.health(), ('disabled', 'restart-backoff'))
        clock[0] = 1100.0; m._telegram_poll_orders(self.trading)
        self.assertFalse(w.disabled); self.assertEqual(w.restarts, 2); self.assertTrue(w.thread.is_alive())
    # C2-2. client construction failure is handled by the watchdog (restart + alert), not a permanently useless worker
    def test_c2_client_init_failure_restarts_and_alerts(self):
        self.need_c(); m = self.module; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0; m.TG_POLL_MAX_RESTARTS = 2
        def bad_factory(trading):
            def make(): raise RuntimeError('synthetic client init failure')
            return make
        m._tg_poll_make_client = bad_factory; self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker()
        self.assertTrue(wait_until(lambda: not w.thread.is_alive()))
        m._telegram_poll_orders(self.trading)
        self.assertGreaterEqual(w.counts['restarts'], 1)
        self.assertTrue(any('client-init-failed' in str(c.args[0]) for c in self.warn.call_args_list) or
                        any('client-init-failed' in b for b, in self.r.db.execute('select body from outbox')))
        for _ in range(6): wait_until(lambda: not w.thread.is_alive(), 1.0); m._telegram_poll_orders(self.trading)
        self.assertTrue(w.disabled); self.assertEqual(w.counts['restarts'], 2)
        self.assertTrue(any(k.startswith('poll-alert:disabled:') for k in self.keys()))
        self.assertEqual(self.order_calls(), [])                                   # nothing was queried with a missing client
        self.assertNotIn('canceled:o1', self.keys())
    # C2-3. rate cap and 429 backoff persist across generations (supervisor-owned)
    def test_c2_rate_limit_state_survives_restart(self):
        self.need_c(); m = self.module; m.TG_POLL_RATE_PER_SECOND = 2.0; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0
        row = self.register(1)[0]; done = dict(row, state='canceled'); self.answer({'o1': done}); self.settle(); w = self.worker()
        first = self.order_calls(); self.assertEqual(len(first), 1)
        self._kill(w); self.register(1, ordId='p2', clOrdId='SYNTHP2'); self.answer({'o1': done, 'p2': self.row(1, ordId='p2', clOrdId='SYNTHP2', state='canceled')})
        self.settle(); self.assertEqual(w.restarts, 1)
        calls = self.order_calls(); self.assertEqual(len(calls), 2)
        self.assertGreaterEqual(calls[1]['at'] - calls[0]['at'], 0.45, 'new generation restarted the 2/s limiter from zero')
        # backoff after 429 also survives a restart: the new generation sends nothing while blocked
        self.t.behave = lambda method, url: (429, {'code': '50011', 'msg': 'Too Many Requests', 'data': []})
        self.register(1, ordId='p3', clOrdId='SYNTHP3'); self.settle(); self.assertGreaterEqual(w.counts['rate_limited'], 1)
        sent = len(self.order_calls()); self._kill(w); self.register(1, ordId='p4', clOrdId='SYNTHP4')
        self.settle(); self.assertEqual(w.restarts, 2)
        self.assertEqual(len(self.order_calls()), sent, 'new generation queried during the 429 backoff')
        self.assertTrue(any('rate-limit-backoff' in str(c.args[0]) for c in self.warn.call_args_list))
    # C2-4. dropped_results is cumulative across generations (flushed before restart)
    def test_c2_dropped_results_cumulative_across_restart(self):
        self.need_c(); m = self.module; m.TG_POLL_QUEUE_MAX = 1; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0
        m._telegram_poll_orders(self.trading); w = self.worker(); rows = [self.row(1), self.row(2)]
        ident = lambda r: {k: r.get(k, '') for k in ('ordId', 'instId', 'clOrdId', 'side', 'posSide', 'tdMode')}
        self.answer({r['ordId']: r for r in rows})
        w.submit('o1', ident(rows[0])); self.assertTrue(wait_until(lambda: w.results.qsize() == 1))
        w.submit('o2', ident(rows[1])); self.assertTrue(wait_until(lambda: w.beat['dropped_results'] >= 1))
        self._kill(w); m._telegram_poll_orders(self.trading)                       # restart; main never read the old beat
        self.assertEqual(w.restarts, 1); self.assertEqual(w.counts['dropped_results'], 1)
        self.assertTrue(any('丟棄 1' in str(c.args[0]) for c in self.warn.call_args_list))
        w.submit('o3', ident(self.row(3))); self.assertTrue(wait_until(lambda: w.results.qsize() == 1))
        w.submit('o4', ident(self.row(4))); self.assertTrue(wait_until(lambda: w.beat['dropped_results'] >= 1))
        self.assertEqual(w.new_result_drops(), 1); self.assertEqual(w.counts['dropped_results'], 2)
    # C2-5. the worker receives only the fields a signed read-only GET needs, never unrelated config keys
    def test_c2_worker_gets_only_required_credentials(self):
        self.need_c(); m = self.module; seen = []
        if m is L:
            extra = dict(CREDS, TG_TOKEN='synthetic-token-x', TG_CHAT='synthetic-chat-x', OTHER_SETTING='synthetic-other')
            trading = L.Exchange(extra, read_only=False); orig = L.Exchange
            def spy(config, read_only=False): seen.append((dict(config), read_only, threading.get_ident())); return orig(config, read_only=read_only)
            L.Exchange = spy
        else:
            trading = S.OkxClient(CREDS['API_KEY'], CREDS['SECRET_KEY'], CREDS['PASSPHRASE'], demo=False, allow_trading=True)
            trading.extra_setting = 'synthetic-other'; orig = S.OkxClient
            def spy(*a, **k): seen.append(((a, k), k.get('allow_trading'), threading.get_ident())); return orig(*a, **k)
            S.OkxClient = spy
        try:
            self.trading = trading; row = self.register(1)[0]; self.answer({'o1': dict(row, state='canceled')}); self.settle()
        finally:
            if m is L: L.Exchange = orig
            else: S.OkxClient = orig
        self.assertEqual(len(seen), 1); self.assertNotEqual(seen[0][2], MAIN)
        if m is L:
            self.assertEqual(set(seen[0][0]), {'API_KEY', 'SECRET_KEY', 'PASSPHRASE'}); self.assertTrue(seen[0][1])
        else:
            self.assertFalse(seen[0][1]); self.assertEqual(set(seen[0][0][1]), {'demo', 'allow_trading'})
        self.assertIn('canceled:o1', self.keys())
    # C2-6. the poll entry does not wait for the notice lock (pre-existing 1.5 s hold used to block the main loop 1.5 s)
    def test_c2_poll_entry_does_not_wait_for_notice_lock(self):
        m = self.module; row = self.register(1)[0]; self.answer({'o1': dict(row, state='canceled')})
        held, done = threading.Event(), threading.Event()
        def holder():
            with self.r.lock: held.set(); done.wait(1.5)
        threading.Thread(target=holder, daemon=True).start(); self.assertTrue(held.wait(2))
        start = time.monotonic(); m._telegram_poll_orders(self.trading); took = time.monotonic() - start
        self.assertLess(took, 0.5, f'poll entry blocked {took:.2f}s on the notice lock')
        w = self.worker(); self.assertEqual(w.counts['lock_skipped'], 1); self.assertEqual(w.counts['submitted'], 0)
        done.set(); time.sleep(0.1); self.settle()                                # skipped round loses nothing
        self.assertIn('canceled:o1', self.keys())
    # 7. rate cap + 429/50011 backoff: worker spaces queries; during backoff it sends nothing
    def test_rate_cap_and_rate_limit_backoff(self):
        self.need_c(); m = self.module; m.TG_POLL_RATE_PER_SECOND = 4.0
        rows = self.register(3); self.answer({r['ordId']: r for r in rows})
        times = []; inner = self.t.behave
        def timed(method, url): times.append(time.monotonic()); return inner(method, url)
        self.t.behave = timed; self.settle()
        self.assertEqual(len(times), 3)
        self.assertTrue(all(b - a >= 0.24 for a, b in zip(times, times[1:])), times)
        before = len(self.order_calls())
        self.t.behave = lambda method, url: (429, {'code': '50011', 'msg': 'Too Many Requests', 'data': []})
        self.due(); self.settle()
        w = self.worker(); self.assertEqual(len(self.order_calls()), before + 1); self.assertGreaterEqual(w.counts['rate_limited'], 1)
        reasons = ' '.join(str(c.args[0]) for c in self.warn.call_args_list)
        self.assertIn('rate-limit', reasons)
        self.assertEqual(self.r.db.execute('select count(*) from order_notices where terminal=0').fetchone()[0], 3)
    # 8. UNKNOWN / stale / failed results never flow back into trading state, protection, reconciliation or daily loss
    def test_unknown_never_touches_trading_state(self):
        m = self.module; called = []
        targets = [(m, n) for n, f in vars(m).items() if isinstance(f, types.FunctionType) and f.__module__ == m.__name__
                   and not n.startswith(('_telegram', '_tg_'))]
        if m is L: targets += [(m.SR, n) for n, f in vars(m.SR).items() if isinstance(f, types.FunctionType)]
        originals = [(o, n, getattr(o, n)) for o, n in targets]
        for o, n, f in originals:
            setattr(o, n, (lambda n, f: lambda *a, **k: (called.append(n), f(*a, **k))[1])(n, f))
        try:
            self.register(2); self.t.behave = lambda method, url: (200, {'code': '1', 'msg': 'synthetic failure', 'data': []})
            self.settle(); self.due()
            self.t.behave = lambda method, url: (200, {'code': '0', 'data': []}); self.settle()
        finally:
            for o, n, f in originals: setattr(o, n, f)
        self.assertEqual(called, []); self.assertEqual([k for k in self.keys() if not k.startswith('accepted:')], [])
        if has_c(m):
            tree = ast.parse(Path(m.__file__).read_text(encoding='utf-8')); tokens = set()
            for node in tree.body:
                if getattr(node, 'name', '') in ('_TelegramPollWorker', '_telegram_poll_orders', '_tg_poll_make_client', '_tg_poll_query'):
                    for n in ast.walk(node):
                        if isinstance(n, ast.Name): tokens.add(n.id)
                        elif isinstance(n, ast.Attribute): tokens.add(n.attr)
                        elif isinstance(n, ast.Constant) and isinstance(n.value, str): tokens.add(n.value)
            self.assertEqual(tokens & FORBIDDEN_TOKENS, set())
            self.assertFalse(any('/trade/' in t and t not in ('/api/v5/trade/order',) for t in tokens if isinstance(t, str)))
    # 9. cancel ACK vs cancel confirmed stays distinct on the worker result path
    def test_cancel_ack_vs_confirmed_on_result_path(self):
        row = self.row(1); self.r.observe_order(row, reason='逾時', cancel_started=True); self.r.cancel_reply(row, True)
        self.assertIn('cancel-ack:o1', self.keys()); self.due()
        self.answer({'o1': dict(row, state='live')}); self.settle(); self.assertNotIn('canceled:o1', self.keys())
        self.due(); self.t.behave = lambda method, url: (200, {'code': '1', 'msg': 'x', 'data': []}); self.settle()
        self.assertNotIn('canceled:o1', self.keys()); self.assertNotIn('cancel-filled:o1', self.keys())
        self.due(); self.answer({'o1': dict(row, state='canceled', accFillSz='0')}); self.settle()
        body = dict(self.r.db.execute('select id,body from outbox').fetchall())
        self.assertIn('撤單已確認', body.get('canceled:o1', '')); self.assertIn('等待確認', body['cancel-ack:o1'])
    # 10. main side is non-blocking and shutdown is bounded
    def test_main_side_nonblocking_and_bounded_shutdown(self):
        self.need_c(); m = self.module
        tree = ast.parse(Path(m.__file__).read_text(encoding='utf-8'))
        cls = next(n for n in tree.body if getattr(n, 'name', '') == '_TelegramPollWorker')
        main_side = [n for n in cls.body if getattr(n, 'name', '') in ('submit', 'drain', 'supervise', 'take_unknown', '_unknown', '_try_restart', '_flush_drops', 'health', 'new_result_drops')]
        main_side.append(next(n for n in tree.body if getattr(n, 'name', '') == '_telegram_poll_orders'))
        for fn in main_side:
            for n in ast.walk(fn):   # queue/thread calls on the main side must be the *_nowait forms; no sleeps or waits
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
                    owner = getattr(n.func.value, 'attr', getattr(n.func.value, 'id', ''))
                    if owner in ('requests', 'results', 'thread', 'stop'): self.assertNotIn(n.func.attr, ('get', 'put', 'join', 'wait'), fn.name)
                    self.assertNotIn(n.func.attr, ('sleep', 'wait', 'join'), fn.name)
        run = next(n for n in cls.body if getattr(n, 'name', '') == '_run')
        names = {n.id for n in ast.walk(run) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(run) if isinstance(n, ast.Attribute)}
        self.assertEqual(names & {'db', 'TG_REPORTER', 'poll_snapshot', '_tg_sqlite', 'reporter', 'observe_order', 'order'}, set())
        self.register(1)
        def block(method, url): self.release.wait(10); return 200, {'code': '0', 'data': []}
        self.t.behave = block; m._telegram_poll_orders(self.trading); w = self.worker()
        self.assertTrue(w.thread.daemon); self.assertTrue(wait_until(lambda: w.beat['busy_since'] is not None))
        start = time.monotonic(); w.shutdown(); took = time.monotonic() - start
        self.assertLess(took, m.TG_POLL_JOIN_SECONDS + 0.5); self.assertTrue(w.disabled)
        m._telegram_poll_orders(self.trading); self.assertEqual(w.counts['submitted'], 1)

    # ======================= C5 integration (GPT v1.20) =======================
    # Each test drives the real poll entry _telegram_poll_orders (the function the management loop calls) with the
    # real worker, the real _TelegramReporter (SQLite outbox) and the real private_req / Exchange.call on top of the
    # fake transport. Alerts are checked only in the outbox: Telegram delivery is NOT verified. Scope items 1 (default
    # backoff dedupe + recovery) and parts of 3/4/5 are covered by earlier tests; see the README coverage map.
    # C5I-2. client construction fails twice, then succeeds: the watchdog restarts, the degraded alert carries the
    # client-init recovery text, and polling works again with the worker's own GET-only client.
    def test_c5i_client_init_failure_then_recovers(self):
        self.need_c(); m = self.module; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0; self.poison_trading()
        real_factory = self.saved['_tg_poll_make_client']; failures = [2]
        def flaky_factory(trading):
            make_real = real_factory(trading)
            def make():
                if failures[0] > 0:
                    failures[0] -= 1; raise RuntimeError('synthetic client init failure')
                return make_real()
            return make
        m._tg_poll_make_client = flaky_factory
        row = self.register(1)[0]; self.answer({'o1': dict(row, state='canceled')})
        m._telegram_poll_orders(self.trading); w = self.worker()
        for _ in range(6):            # a failing generation may already be dead within the same round, so poll until settled
            if failures[0] == 0 and w.restarts == 2: break
            wait_until(lambda: not w.thread.is_alive(), 3.0); m._telegram_poll_orders(self.trading)
        self.assertEqual(w.restarts, 2); self.assertEqual(failures[0], 0)
        self.assertTrue(wait_until(lambda: w.thread.is_alive() and w.beat['exit'] == '', 1.0))
        self.assertFalse(w.disabled); self.assertEqual(self.order_calls(), [])
        alerts = [b for k, b in self.r.db.execute('select id, body from outbox') if k.startswith('poll-alert:degraded:')]
        self.assertEqual(len(alerts), 1); self.assertIn('client-init-failed', alerts[0]); self.assertIn('建立唯讀查單連線失敗', alerts[0])
        self.assertIn('不保證送達', alerts[0])
        self.assertTrue(any('client-init-failed' in str(c.args[0]) for c in self.warn.call_args_list))   # o1 marked UNKNOWN, notice layer only
        self.assertNotIn('canceled:o1', self.keys())
        self.due(); self.settle()
        self.assertIn('canceled:o1', self.keys())                                   # recovered: synthetic poll -> outbox
        calls = self.order_calls(); self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]['method'], 'GET'); self.assertIsNone(calls[0]['data']); self.assertNotEqual(calls[0]['thread'], MAIN)
        if m is S: self.assertEqual(calls[0]['owner'], 'other')
    # C5I-3. 429 / 50011 / 50061 through the real request code: the shared limiter keeps its backoff across a restart
    # (no burst from the new generation), the backoff keeps doubling across generations, and polling resumes after it.
    RATE_LIMIT_VARIANTS = (('http429', 429, {'code': '50011', 'msg': 'Too Many Requests', 'data': []}),
                           ('code50011', 200, {'code': '50011', 'msg': 'Request too frequent', 'data': []}),
                           ('code50061', 200, {'code': '50061', 'msg': 'Sub-account rate limit exceeded', 'data': []}))
    def test_c5i_rate_limit_codes_survive_restart(self):
        self.need_c(); m = self.module; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0
        clock = [1000.0]; m._tg_poll_clock = lambda: clock[0]
        for tag, status, payload in self.RATE_LIMIT_VARIANTS:
            with self.subTest(variant=tag):
                old = self.worker()
                if old is not None: old.shutdown(); m._TG_POLL_WORKER = None
                a = self.register(1, ordId=tag + 'a', clOrdId=tag.upper() + 'A')[0]
                self.t.behave = lambda method, url: (status, payload)
                self.settle(); w = self.worker(); lim = w.limiter
                self.assertGreaterEqual(w.counts['rate_limited'], 1); self.assertEqual(lim.backoff, 2.0); self.assertTrue(lim.blocked(clock[0]))
                sent = len(self.order_calls())
                self._kill(w); b = self.register(1, ordId=tag + 'b', clOrdId=tag.upper() + 'B')[0]; self.settle()
                self.assertEqual(w.restarts, 1); self.assertIs(w.limiter, lim)
                self.assertEqual(len(self.order_calls()), sent, 'new generation queried during the rate-limit backoff')
                clock[0] += 2.5; self.due(); self.settle()                              # backoff over: the new generation queries again
                self.assertGreater(len(self.order_calls()), sent)
                self.assertEqual(lim.backoff, 4.0, 'backoff restarted from zero in the new generation')
                clock[0] += 5.0; self.answer({tag + 'a': dict(a, state='canceled'), tag + 'b': dict(b, state='canceled')})
                self.due(); self.settle()
                self.assertIn('canceled:' + tag + 'a', self.keys()); self.assertIn('canceled:' + tag + 'b', self.keys())
                self.assertEqual(lim.backoff, 0.0)
                self.assertTrue(all(c['method'] == 'GET' and c['thread'] != MAIN for c in self.order_calls()))
    # C5I-4. notice lock busy: the round is skipped without waiting, the watchdog still runs (supervise is before the
    # lock), the outbox alert and the UNKNOWN warnings are deferred to the next round that gets the lock.
    # Correction (C6): on 799f22ab/2b3f8b47 the 'degraded' health seen here came only from the restart inside the window,
    # not from the lock skips. Since C6, 3 consecutive skips report ('degraded', 'notice-lock-busy') and print one
    # console warning outside the lock; see test_c6_lock_held_20_rounds_is_surfaced.
    def test_c5i_lock_busy_skips_round_watchdog_and_alert_deferred(self):
        self.need_c(); m = self.module; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0
        row = self.register(1)[0]; self.answer({'o1': dict(row, state='canceled')})
        m._telegram_poll_orders(self.trading); w = self.worker()
        self.assertTrue(wait_until(lambda: not w.pending or w.results.qsize() >= 1, 3.0))
        self._kill(w); self.warn.reset_mock()
        held, done = threading.Event(), threading.Event()
        def holder():
            with self.r.lock: held.set(); done.wait(5)
        threading.Thread(target=holder, daemon=True).start(); self.assertTrue(held.wait(2))
        try:
            for i in range(3):
                start = time.monotonic(); m._telegram_poll_orders(self.trading); took = time.monotonic() - start
                self.assertLess(took, 0.5, f'round {i}: poll entry blocked {took:.2f}s')
            self.assertEqual(w.counts['lock_skipped'], 3); self.assertEqual(w.restarts, 1)   # watchdog ran without the lock
            self.assertTrue(w.thread.is_alive()); self.assertEqual(w.health(), ('degraded', 'notice-lock-busy'))   # C6
            self.assertEqual([k for k in self.keys() if k.startswith('poll-alert:')], [])   # alert needs the lock: deferred
            self.assertTrue(w.unknown)                                                      # UNKNOWN queued, not yet reported
            console_idle(w, 3.0)   # C7/C8: console output runs on its own thread; bounded wait on its completion signal (assertions unchanged)
            warned = [str(c.args[0]) for c in self.warn.call_args_list]
            self.assertEqual(len(warned), 1); self.assertIn('notice-lock-busy', warned[0])  # only the out-of-lock console warning
        finally:
            done.set()
        self.assertTrue(wait_until(lambda: self.r.lock.acquire(blocking=False) and (self.r.lock.release() or True), 2.0))
        m._telegram_poll_orders(self.trading)
        self.assertTrue(any(k.startswith('poll-alert:degraded:') for k in self.keys()))
        self.assertTrue(any('worker-dead' in str(c.args[0]) for c in self.warn.call_args_list)); self.assertEqual(w.unknown, [])
        self.due(); self.settle(); self.assertIn('canceled:o1', self.keys())
    # C5I-5a. management touch point: main() calls the poll entry once per loop iteration, after the management try
    # block, with the same exchange object the management code uses (OPT01: only with --live). Static: main() is never run.
    def test_c5i_management_loop_calls_poll_entry(self):
        self.need_c(); m = self.module
        tree = ast.parse(Path(m.__file__).read_text(encoding='utf-8'))
        main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
        loop = next(n for n in ast.walk(main) if isinstance(n, ast.While))
        calls = [n for n in ast.walk(main) if isinstance(n, ast.Call) and getattr(n.func, 'id', '') == '_telegram_poll_orders']
        self.assertEqual(len(calls), 1)
        stmt_index = None
        for i, stmt in enumerate(loop.body):
            if calls[0] in list(ast.walk(stmt)): stmt_index = i
        self.assertIsNotNone(stmt_index)
        tries = [i for i, stmt in enumerate(loop.body) if isinstance(stmt, ast.Try)]
        self.assertTrue(tries and tries[0] < stmt_index)                               # after the management try block
        self.assertFalse(any(calls[0] in list(ast.walk(loop.body[i])) for i in tries))   # not inside it
        arg = calls[0].args[0].id
        if m is S:
            self.assertEqual(arg, 'client')
            self.assertTrue(any(isinstance(n, ast.Call) and getattr(n.func, 'id', '') == 'run_cycle' and n.args[0].id == 'client' for n in ast.walk(loop)))
            guard = loop.body[stmt_index]; self.assertIsInstance(guard, ast.If); self.assertEqual(ast.unparse(guard.test), 'args.live')
        else:
            self.assertEqual(arg, 'api')
            self.assertTrue(any(isinstance(n, ast.Call) and getattr(n.func, 'id', '') == 'Manager' and n.args[0].id == 'api' for n in ast.walk(main)))
    # C5I-5b. the call site is outside the management try block, so the poll entry must never raise into the loop:
    # failures in the worker, the reporter or the alert path are caught, warned once, and the notice lock is released.
    def test_c5i_poll_entry_never_raises_and_releases_lock(self):
        self.need_c(); m = self.module; self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker()
        def boom(*a, **k): raise RuntimeError('synthetic failure')
        for target, name in ((w, 'supervise'), (self.r, 'poll_snapshot'), (w, 'health')):
            with self.subTest(failing=name):
                orig = getattr(target, name); setattr(target, name, boom); self.warn.reset_mock(); self.r.last_warning = None   # _warn drops consecutive repeats by design
                try: m._telegram_poll_orders(self.trading)                                 # must not raise
                finally: setattr(target, name, orig)
                self.assertTrue(any('交接失敗' in str(c.args[0]) for c in self.warn.call_args_list), name)
                got = []
                t = threading.Thread(target=lambda: got.append(self.r.lock.acquire(timeout=1) and (self.r.lock.release() or True)))
                t.start(); t.join(2); self.assertEqual(got, [True], name + ': notice lock left held')
    # C5I-5c. UNKNOWN from every worker failure mode (stuck, dead, client-init failure, rate limit, query failure)
    # stays in the notice layer: no module/trading function is called, the trading client is never used, no
    # cancel/fill notice is produced, and the worker only ever sends GET /api/v5/trade/order.
    def test_c5i_unknown_from_all_failure_modes_stays_in_notice_layer(self):
        self.need_c(); m = self.module; self.poison_trading(); called = []
        clock = [1000.0]; m._tg_poll_clock = lambda: clock[0]; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0
        targets = [(m, n) for n, f in vars(m).items() if isinstance(f, types.FunctionType) and f.__module__ == m.__name__
                   and not n.startswith(('_telegram', '_tg_'))]
        if m is L: targets += [(m.SR, n) for n, f in vars(m.SR).items() if isinstance(f, types.FunctionType)]
        originals = [(o, n, getattr(o, n)) for o, n in targets]
        real_factory = self.saved['_tg_poll_make_client']; fail_init = [False]
        def factory(trading):
            make_real = real_factory(trading)
            def make():
                if fail_init[0]: fail_init[0] = False; raise RuntimeError('synthetic client init failure')
                return make_real()
            return make
        m._tg_poll_make_client = factory
        for o, n, f in originals:
            setattr(o, n, (lambda n, f: lambda *a, **k: (called.append(n), f(*a, **k))[1])(n, f))
        try:
            self.register(2)
            def block(method, url): self.release.wait(10); return 200, {'code': '0', 'data': []}
            self.t.behave = block; m._telegram_poll_orders(self.trading); w = self.worker()            # stuck
            self.assertTrue(wait_until(lambda: w.beat['busy_since'] is not None, 2.0))
            clock[0] += m.TG_POLL_STUCK_SECONDS + 1; m._telegram_poll_orders(self.trading)
            self.release.set(); self.t.behave = lambda method, url: (200, {'code': '1', 'msg': 'synthetic failure', 'data': []})
            self.due(); self.settle()                                                                 # query-failed
            self.t.behave = lambda method, url: (200, {'code': '50011', 'msg': 'Request too frequent', 'data': []})
            clock[0] += 1; self.due(); self.settle()                                                   # rate-limited
            self._kill(w); clock[0] += 70; self.due(); m._telegram_poll_orders(self.trading)          # dead
            fail_init[0] = True; self._kill(w); clock[0] += 1; m._telegram_poll_orders(self.trading)   # restart with failing client
            wait_until(lambda: not w.thread.is_alive(), 2.0); self.due(); m._telegram_poll_orders(self.trading)
        finally:
            for o, n, f in originals: setattr(o, n, f)
        reasons = ' '.join(str(c.args[0]) for c in self.warn.call_args_list)
        for r in ('worker-stuck', 'query-failed', 'rate-limit'):
            self.assertIn(r, reasons)
        self.assertEqual(called, [])
        self.assertEqual([k for k in self.keys() if not k.startswith(('accepted:', 'poll-alert:'))], [])
        self.assertEqual(self.r.db.execute('select count(*) from order_notices where terminal=0').fetchone()[0], 2)
        from urllib.parse import urlparse
        self.assertTrue(self.order_calls())
        for c in self.t.calls:
            self.assertEqual((c['method'], urlparse(c['url']).path, c['data']), ('GET', '/api/v5/trade/order', None))
            self.assertNotEqual(c['thread'], MAIN)

    # ======================= C6 (復盤 review of 799f22ab, N2 + info) =======================
    # C6-1. 復盤's repro: another thread holds the notice lock for good, 20 rounds, no restart. Before C6: 20 silent
    # skips, 0 warnings, health() None, and the alert (written inside the lock) can never be written. Now: each round
    # still returns at once, the 3rd consecutive skip reports ('degraded','notice-lock-busy') and prints ONE console
    # warning from outside the lock (no SQLite), at most one more per fixed time bucket; once the lock is free the next
    # round writes the outbox alert with the lock-specific recovery text (outbox only; Telegram delivery not verified).
    def test_c6_lock_held_20_rounds_is_surfaced(self):
        self.need_c(); m = self.module; self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); self.warn.reset_mock()
        held, done = threading.Event(), threading.Event()
        def holder():
            with self.r.lock: held.set(); done.wait(30)
        threading.Thread(target=holder, daemon=True).start(); self.assertTrue(held.wait(2))
        self.db_uses.clear(); real = time.time
        try:
            for i in range(20):
                if i == 10: time.time = lambda: real() + m.TG_POLL_ALERT_INTERVAL_SECONDS   # next fixed bucket
                start = time.monotonic(); m._telegram_poll_orders(self.trading); took = time.monotonic() - start
                self.assertLess(took, 0.5, f'round {i}: poll entry blocked {took:.2f}s')
            self.assertEqual(w.counts['lock_skipped'], 20); self.assertEqual(w.restarts, 0)
            console_idle(w, 3.0)   # C7/C8: console output runs on its own thread; bounded wait on its completion signal (assertions unchanged)
            lock_warnings = [str(c.args[0]) for c in self.warn.call_args_list if '通知鎖' in str(c.args[0])]
            self.assertEqual(len(lock_warnings), 2, f'console warnings about the busy notice lock: {lock_warnings}')
            self.assertIn('notice-lock-busy', lock_warnings[0]); self.assertIn('連續 3 輪', lock_warnings[0])
            self.assertEqual(w.health(), ('degraded', 'notice-lock-busy'))
            self.assertEqual(self.db_uses, [])                                            # skipped rounds never touch SQLite
            self.assertEqual([k for k in self.keys() if k.startswith('poll-alert:')], [])  # cannot be written while held
        finally:
            time.time = real; done.set()
        self.assertTrue(wait_until(lambda: self.r.lock.acquire(blocking=False) and (self.r.lock.release() or True), 2.0))
        m._telegram_poll_orders(self.trading)
        bodies = [b for k, b in self.r.db.execute('select id, body from outbox') if k.startswith('poll-alert:degraded:')]
        self.assertEqual(len(bodies), 1); self.assertIn('notice-lock-busy', bodies[0])
        self.assertIn('鎖被占用期間無法寫入本告警', bodies[0]); self.assertIn('不保證送達', bodies[0])
        self.assertEqual(w.lock_skip_streak, 0); self.assertIsNone(w.health())         # recovered, no restart in window
    # C6-2 (info item, kept conservative): after one restart the worker runs again but health() stays 'degraded' while
    # the restart is inside the 30-min window, so the next time bucket gets one more degraded alert. Kept; the alert now
    # says the worker is running and why the alert repeats. Wording test (fails on 2b3f8b47 only because the text is new).
    def test_c6_recent_restart_alert_says_worker_running(self):
        self.need_c(); m = self.module; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0
        m._telegram_poll_orders(self.trading); w = self.worker()
        self._kill(w); m._telegram_poll_orders(self.trading)
        self.assertEqual(w.restarts, 1); self.assertTrue(w.thread.is_alive())
        real = time.time; time.time = lambda: real() + m.TG_POLL_ALERT_INTERVAL_SECONDS
        try: m._telegram_poll_orders(self.trading)
        finally: time.time = real
        bodies = [b for k, b in self.r.db.execute('select id, body from outbox') if k.startswith('poll-alert:degraded:')]
        self.assertEqual(len(bodies), 2)                                                # one per fixed bucket, documented
        for b in bodies: self.assertIn('最近 30 分鐘視窗內曾重啟', b); self.assertIn('不代表現在仍故障', b)

    # ======================= C7 (GPT v1.22 review of C6) =======================
    def _hold_notice_lock(self):
        """Another thread takes the real notice lock and keeps it until the returned release() is called."""
        held, done = threading.Event(), threading.Event()
        def holder():
            with self.r.lock: held.set(); done.wait(30)
        t = threading.Thread(target=holder, daemon=True); t.start(); self.assertTrue(held.wait(2))
        def release():
            done.set(); t.join(2)
        self.addCleanup(done.set)
        return release
    def _console_settled(self, w):
        return console_idle(w, 3.0)
    def _bodies(self, needle):
        return [b for k, b in self.r.db.execute('select id, body from outbox order by rowid') if needle in b]
    # C7-1. the lock-miss warning goes through the REAL console path (OPT01: log() -> print(flush) on a stdout that
    # blocks; Long02: log() while another thread holds the real _log_lock). The poll round must still return at once.
    # FAILS on c1b530bd (warn called synchronously on the main thread).
    def test_c7_slow_real_console_does_not_block_poll_round(self):
        self.need_c(); m = self.module; self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker()
        console_free = threading.Event(); self.addCleanup(console_free.set)
        if m is S:
            saved_log_file = m.LOG_FILE; m.LOG_FILE = Path(self.tmp.name) / 'opt01_live.log'
            class SlowStdout(io.StringIO):
                def write(self, text): console_free.wait(3.0); return super().write(text)
            saved_stdout = sys.stdout; sys.stdout = SlowStdout()
            self.r.warn = lambda message: m.log(message, force_console=True)            # the callback _init_telegram installs
            def restore(): sys.stdout = saved_stdout; m.LOG_FILE = saved_log_file
        else:
            saved_dir = m.LOG_DIR; m.LOG_DIR = Path(self.tmp.name) / 'logs'
            log_held = threading.Event()
            def hold_log():
                with m._log_lock: log_held.set(); console_free.wait(3.0)
            threading.Thread(target=hold_log, daemon=True).start(); self.assertTrue(log_held.wait(2))
            self.r.warn = lambda message: m.log(message, console=message)                # the callback _init_telegram installs
            def restore(): m.LOG_DIR = saved_dir
        release = self._hold_notice_lock()
        try:
            for i in range(5):
                start = time.monotonic(); m._telegram_poll_orders(self.trading); took = time.monotonic() - start
                self.assertLess(took, 0.5, f'round {i}: poll entry blocked {took:.2f}s on the console output')
            self.assertEqual(w.counts['lock_skipped'], 5)
            st = w.stats(); self.assertEqual(st['console_offered'], 1); self.assertEqual(st['console_output_ok'], 0)   # still blocked
            self.assertEqual(sum(t.name.startswith('telegram-console-') and t.is_alive() for t in threading.enumerate()
                                 if t.name.endswith(str(m.TG_REPORTER.name))), 1)            # one consumer, no growth
            console_free.set()
            self.assertTrue(wait_until(lambda: w.stats()['console_output_ok'] == 1, 5.0))
            self.assertEqual(w.stats()['console_output_failed'], 0)
        finally:
            console_free.set(); release(); restore()
    # C7-2. alternating 3 misses / 1 success inside ONE fixed bucket: at most one console warning for the bucket;
    # winning the lock does not reset the dedup state. FAILS on c1b530bd (one warning per episode).
    def test_c7_alternating_miss_win_one_warning_per_bucket(self):
        self.need_c(); m = self.module; self.register(1)
        base = (int(time.time() // m.TG_POLL_ALERT_INTERVAL_SECONDS) + 0.5) * m.TG_POLL_ALERT_INTERVAL_SECONDS
        real = time.time; time.time = lambda: base                                       # frozen in the middle of one bucket
        try:
            m._telegram_poll_orders(self.trading); w = self.worker(); self.warn.reset_mock()
            for _ in range(6):
                release = self._hold_notice_lock()
                for _ in range(3): m._telegram_poll_orders(self.trading)
                self._console_settled(w); release()
                m._telegram_poll_orders(self.trading)
            self._console_settled(w)
        finally:
            time.time = real
        warned = [str(c.args[0]) for c in self.warn.call_args_list if 'notice-lock-busy' in str(c.args[0])]
        self.assertEqual(len(warned), 1, f'{len(warned)} console warnings in one bucket')
        self.assertEqual(w.counts['lock_skipped'], 18)
    # C7-2b. a console output that raises is not counted as shown: it is counted as a failure and a later skip in the
    # same bucket retries (bounded). FAILS on c1b530bd (bucket marked before the call; exception swallowed, no retry).
    def test_c7_failed_console_output_not_counted_as_shown(self):
        self.need_c(); m = self.module; self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); calls = []
        def flaky(message):
            calls.append(message)
            if len(calls) == 1: raise OSError('synthetic console failure')
        self.r.warn = flaky
        base = (int(time.time() // m.TG_POLL_ALERT_INTERVAL_SECONDS) + 0.5) * m.TG_POLL_ALERT_INTERVAL_SECONDS
        real = time.time; time.time = lambda: base; release = self._hold_notice_lock()
        try:
            for _ in range(3): m._telegram_poll_orders(self.trading)
            self._console_settled(w)
            for _ in range(3): m._telegram_poll_orders(self.trading); self._console_settled(w)
        finally:
            time.time = real; release()
        self.assertEqual(len(calls), 2, f'console output attempts: {len(calls)}')
        st = w.stats(); self.assertEqual((st['console_output_failed'], st['console_output_ok']), (1, 1))
    # C7-3a. a busy episode must not be lost when restart health has precedence after the lock comes back.
    # FAILS on c1b530bd (the degraded alert carries the restart reason only; the busy episode is not written).
    def test_c7_lock_busy_summary_survives_restart_precedence(self):
        self.need_c(); m = self.module; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0; self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker()
        release = self._hold_notice_lock()
        try:
            self._kill(w)
            for _ in range(4): m._telegram_poll_orders(self.trading)
            self.assertEqual(w.restarts, 1)
        finally:
            release()
        m._telegram_poll_orders(self.trading)
        self.assertTrue(self._bodies('notice-lock-busy'), 'busy episode lost under restart precedence')
        self.assertTrue(self._bodies('worker-dead'))                                     # the restart alert is still written
        body = self._bodies('notice-lock-busy')[0]; self.assertIn('共 4 輪', body); self.assertIn('最長連續 4 輪', body)
    # C7-3b. a same-bucket poll-alert:degraded row (from an earlier restart) must not suppress the busy summary.
    # FAILS on c1b530bd (same unique key -> insert or ignore drops it).
    def test_c7_lock_busy_summary_not_suppressed_by_same_bucket_degraded_key(self):
        self.need_c(); m = self.module; clock = [1000.0]; m._tg_poll_clock = lambda: clock[0]
        m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0; m.TG_POLL_RESTART_WINDOW_SECONDS = 5.0; self.register(1)
        base = (int(time.time() // m.TG_POLL_ALERT_INTERVAL_SECONDS) + 0.5) * m.TG_POLL_ALERT_INTERVAL_SECONDS
        real = time.time; time.time = lambda: base
        try:
            m._telegram_poll_orders(self.trading); w = self.worker()
            self._kill(w); m._telegram_poll_orders(self.trading)
            self.assertTrue(any(k.startswith('poll-alert:degraded:') for k in self.keys()))
            clock[0] += 10; m._telegram_poll_orders(self.trading); self.assertIsNone(w.health())   # restart aged out
            release = self._hold_notice_lock()
            for _ in range(3): m._telegram_poll_orders(self.trading)
            release(); m._telegram_poll_orders(self.trading)
        finally:
            time.time = real
        self.assertTrue(self._bodies('notice-lock-busy'), 'busy summary suppressed by the same-bucket degraded key')
    # C7-3c. a second busy episode in the same bucket is kept as a pending summary and written in the next bucket.
    # FAILS on c1b530bd (second episode silently dropped).
    def test_c7_second_episode_same_bucket_kept_pending(self):
        self.need_c(); m = self.module; self.register(1)
        base = (int(time.time() // m.TG_POLL_ALERT_INTERVAL_SECONDS) + 0.5) * m.TG_POLL_ALERT_INTERVAL_SECONDS
        now = [base]; real = time.time; time.time = lambda: now[0]
        try:
            m._telegram_poll_orders(self.trading); w = self.worker()
            for n in (3, 4):
                release = self._hold_notice_lock()
                for _ in range(n): m._telegram_poll_orders(self.trading)
                release(); m._telegram_poll_orders(self.trading)
            self.assertEqual(len(self._bodies('notice-lock-busy')), 1)
            pending = w.stats()['lock_busy_pending'] if hasattr(w, 'stats') else None
            now[0] += m.TG_POLL_ALERT_INTERVAL_SECONDS; m._telegram_poll_orders(self.trading)
        finally:
            time.time = real
        bodies = self._bodies('notice-lock-busy')
        self.assertEqual(len(bodies), 2, 'second busy episode in the same bucket was lost')
        self.assertIn('共 4 輪', bodies[1]); self.assertEqual((pending or {}).get('skips'), 4)
        self.assertIsNone(w.stats()['lock_busy_pending'])

    # ======================= C8 (復盤 C7 review 7250782946 + GPT v1.23) =======================
    def _mid_bucket(self, k=0):
        m = self.module
        return (int(time.time() // m.TG_POLL_ALERT_INTERVAL_SECONDS) + k + 0.5) * m.TG_POLL_ALERT_INTERVAL_SECONDS
    # C8-G1a. queue-full drops of the console hand-off are surfaced: one outbox alert with the counts on the next round
    # that gets the lock; if this bucket already has that alert, health() keeps reporting notice-console-drop and the
    # counts are written in the next bucket. FAILS on 131845af (drops only in stats(); nothing written, health None).
    def test_c8_console_queue_drops_surfaced(self):
        # no registered orders: the pre-existing synchronous reporter._warn (UNKNOWN etc.) would call the same slow
        # callback on the main thread; that remaining limit is documented, not exercised here
        self.need_c(); m = self.module
        m._telegram_poll_orders(self.trading); w = self.worker()
        stuck = threading.Event(); self.addCleanup(stuck.set); entered = threading.Event()
        def slow(message): entered.set(); stuck.wait(10)
        self.r.warn = slow
        now = [self._mid_bucket()]; real = time.time; time.time = lambda: now[0]
        try:
            release = self._hold_notice_lock()
            for k in range(m.TG_POLL_CONSOLE_QUEUE_MAX + 3):              # one warning per new bucket while the console is stuck
                now[0] = self._mid_bucket(k)
                for _ in range(3 if k == 0 else 1): m._telegram_poll_orders(self.trading)
                if k == 0: self.assertTrue(entered.wait(2))
            self.assertEqual(w.health(), ('degraded', 'notice-lock-busy'))       # lock streak has precedence
            release(); m._telegram_poll_orders(self.trading)
            first = self._bodies('notice-console-drop'); dropped = w.stats()['console_dropped_full']
            self.assertEqual(len(first), 1, 'console queue drops were never surfaced')
            self.assertGreaterEqual(dropped, 2); self.assertIn('交接佇列滿而丟棄 '+str(dropped)+' 則', first[0])
            self.assertIn('不保證送達', first[0]); self.assertIsNone(w.health())
            release = self._hold_notice_lock()                                    # same bucket, console still stuck -> more drops
            for _ in range(3): m._telegram_poll_orders(self.trading)
            release(); m._telegram_poll_orders(self.trading)
            self.assertGreater(w.stats()['console_dropped_full'], dropped)
            self.assertEqual(len(self._bodies('notice-console-drop')), 1)        # bucket already has it: deferred, not lost
            self.assertEqual(w.health(), ('degraded', 'notice-console-drop')); self.assertEqual(w.counts['console_alert_deferred'], 1)
            now[0] = self._mid_bucket(m.TG_POLL_CONSOLE_QUEUE_MAX + 3); m._telegram_poll_orders(self.trading)
            self.assertEqual(len(self._bodies('notice-console-drop')), 2); self.assertIsNone(w.health())
        finally:
            time.time = real; stuck.set()
    # C8-G1b. console callback failures are surfaced the same way; TG_POLL_CONSOLE_ATTEMPTS (3) is the total per bucket.
    # FAILS on 131845af.
    def test_c8_console_output_failures_surfaced(self):
        self.need_c(); m = self.module; self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker()
        def broken(message): raise OSError('synthetic console failure')
        self.r.warn = broken
        real = time.time; base = self._mid_bucket(); time.time = lambda: base
        try:
            release = self._hold_notice_lock()
            for _ in range(8): m._telegram_poll_orders(self.trading); self._console_settled(w)
            release(); m._telegram_poll_orders(self.trading)
        finally:
            time.time = real
        bodies = self._bodies('notice-console-drop'); self.assertEqual(len(bodies), 1, 'console output failures were never surfaced')
        self.assertIn('console 回呼失敗 3 則', bodies[0]); self.assertEqual(w.console.output_failed, 3)
        self.assertTrue(self._bodies('notice-lock-busy')); self.assertIsNone(w.health())
    # C8-G2. close() with a full queue and a blocked consumer: close never waits, the consumer still exits after the
    # blocked output returns, and the discarded items are counted. FAILS on 131845af (sentinel dropped, thread lives on).
    def test_c8_close_with_full_queue_consumer_exits(self):
        self.need_c(); m = self.module
        m._telegram_poll_orders(self.trading); w = self.worker(); c = w.console
        stuck = threading.Event(); self.addCleanup(stuck.set); entered = threading.Event(); shown = []
        def slow(message): entered.set(); stuck.wait(10); shown.append(message)
        self.assertTrue(c.offer(1, slow, 'first')); self.assertTrue(entered.wait(2))
        for b in range(2, 2 + m.TG_POLL_CONSOLE_QUEUE_MAX): self.assertTrue(c.offer(b, slow, f'queued {b}'))
        self.assertFalse(c.offer(99, slow, 'overflow')); self.assertTrue(c.queue.full())
        start = time.monotonic(); c.close(); took = time.monotonic() - start
        self.assertLess(took, 0.1, f'close() blocked {took:.3f}s')
        stuck.set(); c.thread.join(3.0)                                          # test-side bounded join only
        self.assertFalse(c.thread.is_alive(), 'console consumer did not exit after close() with a full queue')
        self.assertEqual(shown, ['first'])                                       # nothing output after close
        st = w.stats(); self.assertEqual(st['console_close_discarded'], m.TG_POLL_CONSOLE_QUEUE_MAX)
        self.assertEqual(st['console_closed_pending'], m.TG_POLL_CONSOLE_QUEUE_MAX + 1); self.assertTrue(st['console_exited'])
    # C8-G3. the busy summary starts at the FIRST miss of the streak, and short (sub-threshold) streaks are counted.
    # FAILS on 131845af (first time = the 3rd miss; short streaks not counted).
    def test_c8_busy_summary_starts_at_first_miss_and_counts_short_streaks(self):
        self.need_c(); m = self.module; self.register(1)
        base = self._mid_bucket(); now = [base]; real = time.time; time.time = lambda: now[0]
        try:
            m._telegram_poll_orders(self.trading); w = self.worker()
            release = self._hold_notice_lock()
            for i in range(4): now[0] = base + 10 * i; m._telegram_poll_orders(self.trading)
            release(); now[0] = base + 50; m._telegram_poll_orders(self.trading)         # summary written in this bucket
            release = self._hold_notice_lock()
            for i in range(2): now[0] = base + 60 + i; m._telegram_poll_orders(self.trading)   # short streak (2 < 3)
            release(); now[0] = base + 70; m._telegram_poll_orders(self.trading)
        finally:
            time.time = real
        body = self._bodies('notice-lock-busy')[0]
        first = time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(base + 8 * 3600))
        self.assertIn(first, body, 'summary does not start at the first miss')
        self.assertEqual(w.counts.get('lock_short_episodes'), 1); self.assertEqual(w.counts.get('lock_short_skips'), 2)

    # ======================= C9 (GPT v1.24 on 519a5540) =======================
    def _busy_rows(self):
        return [b for k, b in self.r.db.execute("select id, body from outbox where id like 'poll-alert:degraded:notice-lock-busy:%' order by rowid")]
    def _drop_rows(self):
        return [b for k, b in self.r.db.execute("select id, body from outbox where id like 'poll-alert:degraded:notice-console-drop:%' order by rowid")]
    def _episode(self, misses, now, at):
        """`misses` rounds while another thread holds the real notice lock, then one round that gets it."""
        m = self.module; release = self._hold_notice_lock()
        for i in range(misses): now[0] = at + i; m._telegram_poll_orders(self.trading)
        release(); now[0] = at + misses; m._telegram_poll_orders(self.trading)
    # C9-1a. short streak -> lock won -> long streak: the summary carries the short streak.
    # FAILS on 519a5540 (with no pending summary the short streak only went into the cumulative counts).
    def test_c9_short_then_won_then_long_summary_includes_short(self):
        self.need_c(); m = self.module
        base = self._mid_bucket(); now = [base]; real = time.time; time.time = lambda: now[0]
        try:
            m._telegram_poll_orders(self.trading); w = self.worker()
            self._episode(2, now, base + 10)                       # short: 2 < TG_POLL_LOCK_SKIP_WARN
            self._episode(3, now, base + 20)                       # long: summary written in this bucket
        finally:
            time.time = real
        rows = self._busy_rows(); self.assertEqual(len(rows), 1)
        self.assertIn('另有未達門檻的短暫略過 1 段、2 輪', rows[0], 'short streak before the long one is missing from the summary')
        self.assertEqual(w.stats().get('pending_short_episodes'), 0)
    # C9-1b. a summary was just written (cleared) -> short streak -> long streak in the SAME bucket (deferred, the
    # summary keeps the short streak) -> next bucket: written with it, then cleared only after that write.
    # FAILS on 519a5540 (the short streak after the cleared summary never reaches a summary).
    def test_c9_short_after_cleared_summary_goes_into_next_summary(self):
        self.need_c(); m = self.module
        base = self._mid_bucket(); now = [base]; real = time.time; time.time = lambda: now[0]
        try:
            m._telegram_poll_orders(self.trading); w = self.worker()
            self._episode(3, now, base + 10); self.assertEqual(len(self._busy_rows()), 1); self.assertIsNone(w.lock_busy)
            self._episode(2, now, base + 20)                                            # short, no pending summary
            self.assertEqual(w.stats().get('pending_short_episodes'), 1, 'short streak not kept for the next summary')
            self._episode(3, now, base + 30)                                            # same bucket: deferred
            self.assertEqual(len(self._busy_rows()), 1)
            pend = w.stats()['lock_busy_pending']; self.assertEqual((pend['short_episodes'], pend['short_skips']), (1, 2))
            self.assertEqual(w.stats().get('pending_short_episodes'), 0)
            now[0] = self._mid_bucket(1); m._telegram_poll_orders(self.trading)            # next bucket: written, then cleared
        finally:
            time.time = real
        rows = self._busy_rows(); self.assertEqual(len(rows), 2)
        self.assertIn('另有未達門檻的短暫略過 1 段、2 輪', rows[1]); self.assertIsNone(w.lock_busy)
    # C9-1c. the hand-off counter is bounded: beyond TG_POLL_SHORT_PENDING_MAX episodes only the overflow is counted,
    # and the overflow is carried into the next summary. FAILS on 519a5540 (no bound, no overflow count).
    def test_c9_short_pending_bounded_with_overflow_count(self):
        self.need_c(); m = self.module
        had = hasattr(m, 'TG_POLL_SHORT_PENDING_MAX'); old = getattr(m, 'TG_POLL_SHORT_PENDING_MAX', None)
        m.TG_POLL_SHORT_PENDING_MAX = 2
        self.addCleanup(lambda: setattr(m, 'TG_POLL_SHORT_PENDING_MAX', old) if had else delattr(m, 'TG_POLL_SHORT_PENDING_MAX'))
        base = self._mid_bucket(); now = [base]; real = time.time; time.time = lambda: now[0]
        try:
            m._telegram_poll_orders(self.trading); w = self.worker()
            for k in range(4): self._episode(1 + k % 2, now, base + 10 * (k + 1))        # 4 short streaks: 1, 2, 1, 2 misses
            st = w.stats()
            self.assertEqual((st.get('pending_short_episodes'), st.get('pending_short_skips'), st.get('pending_short_overflow')), (2, 3, 2))
            self.assertEqual(st.get('lock_short_overflow'), 2); self.assertEqual(st['lock_short_episodes'], 4)
            self._episode(3, now, base + 100)
        finally:
            time.time = real
        rows = self._busy_rows(); self.assertEqual(len(rows), 1)
        self.assertIn('另有未達門檻的短暫略過 2 段、3 輪（超過上限未計入 2 段）', rows[0])
        st = w.stats(); self.assertEqual((st['pending_short_episodes'], st['pending_short_overflow']), (0, 0)); self.assertIsNone(w.lock_busy)
    # C9-2. (behaviour; also passes on 519a5540) the console-drop alert is written only in a round that gets the lock;
    # while the lock is held health() shows notice-lock-busy; a second problem in the same bucket is deferred.
    def test_c9_drop_alert_needs_lock_and_defers_in_bucket(self):
        self.need_c(); m = self.module
        def broken(message): raise OSError('synthetic console failure')
        base = self._mid_bucket(); now = [base]; real = time.time; time.time = lambda: now[0]
        try:
            m._telegram_poll_orders(self.trading); w = self.worker(); self.r.warn = broken
            release = self._hold_notice_lock()
            for i in range(3): now[0] = base + i; m._telegram_poll_orders(self.trading)
            self.assertTrue(console_idle(w, 3.0)); self.assertEqual(w.console.output_failed, 1)
            self.assertEqual(w.health(), ('degraded', 'notice-lock-busy')); self.assertEqual(self._drop_rows(), [])   # no lock: not written
            release(); now[0] = base + 5; m._telegram_poll_orders(self.trading)
            self.assertEqual(len(self._drop_rows()), 1); self.assertIsNone(w.health())
            self._episode(3, now, base + 10); console_idle(w, 3.0)                        # another failure, same bucket
            self.assertEqual(w.console.output_failed, 2); m._telegram_poll_orders(self.trading)
            self.assertEqual(len(self._drop_rows()), 1); self.assertEqual(w.health(), ('degraded', 'notice-console-drop'))
            self.assertGreaterEqual(w.counts['console_alert_deferred'], 1)
            now[0] = self._mid_bucket(1); m._telegram_poll_orders(self.trading)
            self.assertEqual(len(self._drop_rows()), 2); self.assertIn('console 回呼失敗 2 則', self._drop_rows()[1]); self.assertIsNone(w.health())
        finally:
            time.time = real
    # C9-3. (behaviour; also passes on 519a5540) health() with several reasons at once reports the highest one:
    # disabled > worker stopped/restarting > notice-lock-busy > notice-console-drop > recent restart.
    def test_c9_health_precedence_with_all_reasons(self):
        self.need_c(); m = self.module
        m._telegram_poll_orders(self.trading); w = self.worker(); c = w.console
        def broken(message): raise OSError('synthetic console failure')
        self.assertTrue(c.offer(1, broken, 'x')); self.assertTrue(console_idle(w, 3.0)); self.assertEqual(c.output_failed, 1)
        stop = w.stop; set_stop = threading.Event(); set_stop.set()
        w.disabled, w.disabled_reason, w.stop, w.lock_skip_streak, w.last_exit = True, 'synthetic', set_stop, m.TG_POLL_LOCK_SKIP_WARN, ''
        w.restart_times = [m._tg_poll_clock()]
        try:
            seen = [w.health()]; w.disabled = False
            seen.append(w.health()); w.stop = stop
            seen.append(w.health()); w.lock_skip_streak = 0
            seen.append(w.health()); w.console_reported = c.problems()
            seen.append(w.health()); w.restart_times = []
            seen.append(w.health())
        finally:
            w.stop = stop; w.disabled = False
        self.assertEqual(seen, [('disabled', 'synthetic'), ('degraded', 'worker-restarting'), ('degraded', 'notice-lock-busy'),
                                ('degraded', 'notice-console-drop'), ('degraded', 'worker-restarted'), None])
    # C9-4. (behaviour; also passes on 519a5540) supervisor shutdown with a full console queue: shutdown returns at once,
    # the consumer ends after the stuck output returns, nothing else is printed, and the counts are recorded.
    def test_c9_shutdown_with_full_queue_consumer_exits_and_counts(self):
        self.need_c(); m = self.module
        m._telegram_poll_orders(self.trading); w = self.worker(); c = w.console
        stuck = threading.Event(); self.addCleanup(stuck.set); entered = threading.Event(); shown = []
        def slow(message): entered.set(); stuck.wait(10); shown.append(message)
        self.assertTrue(c.offer(1, slow, 'first')); self.assertTrue(entered.wait(2))
        for b in range(2, 2 + m.TG_POLL_CONSOLE_QUEUE_MAX): self.assertTrue(c.offer(b, slow, f'queued {b}'))
        self.assertTrue(c.queue.full())
        start = time.monotonic(); w.shutdown(); took = time.monotonic() - start; m._TG_POLL_WORKER = None
        self.assertLess(took, 1.0, f'shutdown blocked {took:.3f}s')
        self.assertTrue(c.thread.is_alive())                                     # still inside the stuck output
        stuck.set(); c.thread.join(3.0)                                          # test-side bounded join only
        self.assertFalse(c.thread.is_alive()); self.assertEqual(shown, ['first'])
        st = c.stats(); self.assertEqual(st['close_discarded'], m.TG_POLL_CONSOLE_QUEUE_MAX)
        self.assertEqual(st['closed_pending'], m.TG_POLL_CONSOLE_QUEUE_MAX + 1); self.assertTrue(st['exited']); self.assertFalse(c.offer(9, slow, 'late'))
    # C9-5. (behaviour; also passes on 519a5540) rate limit (429) and UNKNOWN (query failure) are not terminal states:
    # no cancel/fill notice, the order stays tracked, and a later real answer still produces the terminal notice.
    # The management touch point is the real main() loop call (checked statically; main() is never run).
    def test_c9_rate_limit_and_unknown_not_terminal_then_recover(self):
        self.need_c(); m = self.module; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0
        clock = [1000.0]; m._tg_poll_clock = lambda: clock[0]
        row = self.register(1)[0]; tag, status, payload = self.RATE_LIMIT_VARIANTS[0]
        terminal = lambda: [k for k in self.keys() if k.split(':')[0] in ('canceled', 'filled', 'partially_filled') and k.endswith(':o1')]
        tracked = lambda: self.r.db.execute("select count(*) from order_notices where ord_id='o1'").fetchone()[0]
        self.t.behave = lambda method, url: (status, payload); self.settle(); w = self.worker()
        self.assertGreaterEqual(w.counts['rate_limited'], 1); self.assertEqual(terminal(), [])
        clock[0] += 2.5; self.t.behave = lambda method, url: (200, {'code': '0', 'data': []}); self.due(); self.settle()   # query failure -> UNKNOWN
        self.assertGreaterEqual(w.counts['unknown'], 1); self.assertEqual(terminal(), [])
        self.assertEqual(tracked(), 1)                                                 # still tracked, not closed
        clock[0] += 10.0; self.answer({'o1': dict(row, state='canceled')}); self.due(); self.settle()
        self.assertIn('canceled:o1', self.keys())
        self.assertTrue(all(c['method'] == 'GET' and c['thread'] != MAIN for c in self.order_calls()))
        tree = ast.parse(Path(m.__file__).read_text(encoding='utf-8'))
        main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
        loop = next(n for n in ast.walk(main) if isinstance(n, ast.While))
        self.assertEqual(len([n for n in ast.walk(loop) if isinstance(n, ast.Call) and getattr(n.func, 'id', '') == '_telegram_poll_orders']), 1)


    # C9-H1 (復盤 C8 review, H-1). a console-drop alert deferred in this bucket must not hold back the restart /
    # worker-dead alert of the same bucket (separate keys, neither blocks the other); the drop alert itself is still
    # written only in a round that gets the lock, once per bucket, never duplicated.
    # FAILS on 519a5540 and on the first C9 5f1e3a14 (deferred notice-console-drop outranked the restart reason).
    def test_c9_h1_deferred_drop_does_not_delay_restart_alert(self):
        self.need_c(); m = self.module; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0
        def broken(message): raise OSError('synthetic console failure')
        base = self._mid_bucket(); now = [base]; real = time.time; time.time = lambda: now[0]
        bucket = int(base // m.TG_POLL_ALERT_INTERVAL_SECONDS)
        general = lambda: [b for k, b in self.r.db.execute('select id, body from outbox order by rowid') if k == 'poll-alert:degraded:' + str(bucket)]
        try:
            m._telegram_poll_orders(self.trading); w = self.worker(); self.r.warn = broken
            self._episode(3, now, base + 1); console_idle(w, 3.0)                       # 1st failure -> drop alert written
            self.assertEqual(len(self._drop_rows()), 1)
            self._episode(3, now, base + 10); console_idle(w, 3.0)                      # 2nd failure, same bucket
            m._telegram_poll_orders(self.trading)
            self.assertEqual(len(self._drop_rows()), 1); self.assertGreaterEqual(w.counts['console_alert_deferred'], 1)
            self.assertEqual(general(), [])
            self._kill(w); now[0] = base + 20; m._telegram_poll_orders(self.trading)      # worker-dead -> restart, same bucket
            self.assertEqual(w.restarts, 1)
            rows = general()
            self.assertEqual(len(rows), 1, 'restart / worker-dead alert held back by the deferred console-drop alert')
            self.assertIn('worker-dead', rows[0])
            for i in range(3): now[0] = base + 30 + i; m._telegram_poll_orders(self.trading)   # same bucket: no duplicates
            self.assertEqual(len(general()), 1); self.assertEqual(len(self._drop_rows()), 1)
            now[0] = self._mid_bucket(1); m._telegram_poll_orders(self.trading)          # next bucket: deferred drop written once
            self.assertEqual(len(self._drop_rows()), 2); self.assertIn('console 回呼失敗 2 則', self._drop_rows()[1])
            m._telegram_poll_orders(self.trading); self.assertEqual(len(self._drop_rows()), 2)
            self.assertEqual(w.health(), ('degraded', 'worker-dead'))                     # recent restart still in the window
        finally:
            time.time = real

    # ======================= C10 (J-1: outbox write failures visible and isolated) =======================
    def _db_path(self):
        return [r for r in self.r.db.execute('pragma database_list')][0][2]
    def _general_rows(self, bucket):
        return [k for k in self.keys() if k == 'poll-alert:degraded:' + str(bucket)]
    def _three_alerts_pending(self, now):
        """Real state for three independent alerts: a console output failure (console-drop), a dead worker that is
        restarted (general worker-dead alert) and 3 notice-lock misses (busy summary, written on the next won round).
        Returns release() of the notice lock; the busy summary is written by the first round after release()."""
        m = self.module; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0
        m._telegram_poll_orders(self.trading); w = self.worker(); c = w.console
        def broken(message): raise OSError('synthetic console failure')
        self.assertTrue(c.offer(-1, broken, 'x')); self.assertTrue(console_idle(w, 3.0)); self.assertEqual(c.output_failed, 1)
        self._kill(w); release = self._hold_notice_lock()
        for i in range(3): now[0] += 1; m._telegram_poll_orders(self.trading)
        self.assertEqual(w.restarts, 1); self.assertTrue(w.lock_busy)
        return w, release
    # C10-1. outbox SQLite exclusively locked by a REAL second connection: every alert is
    # still attempted in the same round; each failure is counted as a DB failure (not 'deferred'), all three stay
    # pending (visible in stats), nothing is reported as written; after the lock is gone the next round writes them.
    # FAILS on 833df3a5 (the failing select ended the whole round: no attempt, no failure count, deferred stays 0).
    def test_c10_locked_outbox_failures_counted_pending_then_written(self):
        self.need_c(); m = self.module
        base = self._mid_bucket(); now = [base]; real = time.time; time.time = lambda: now[0]
        bucket = int(base // m.TG_POLL_ALERT_INTERVAL_SECONDS)
        locker = sqlite3.connect(self._db_path(), timeout=0); self.addCleanup(locker.close)
        try:
            w, release = self._three_alerts_pending(now)
            locker.execute('BEGIN EXCLUSIVE')
            release(); t0 = time.monotonic(); m._telegram_poll_orders(self.trading); took = time.monotonic() - t0
            st = w.stats(); c = w.counts
            print(f'\n[C10-1 {self.name}] locked outbox round took {took:.3f}s; db failures={st.get("outbox_db_failures")}; pending={st.get("outbox_pending")}')
            self.assertEqual((c.get('lock_summary_db_failed'), c.get('console_alert_db_failed'), c.get('general_alert_db_failed')), (1, 1, 1),
                             'locked outbox: alerts not attempted / failures not counted')
            self.assertEqual(c.get('outbox_db_failed'), 3)
            self.assertEqual((c['lock_summary_deferred'], c['console_alert_deferred'], c.get('general_alert_deferred')), (0, 0, 0))
            self.assertEqual((c['lock_summary_written'], c['console_alert_written'], c.get('general_alert_written')), (0, 0, 0))
            self.assertEqual(st['outbox_pending'], dict(lock_busy_summary=True, console_drop=1, general_alert='poll-alert:degraded:' + str(bucket)))
            self.assertEqual(st['outbox_db_failures']['last_error'][0], 'OperationalError')
            self.assertLess(took, 3.0)
            locker.rollback()
            self.assertEqual([k for k in self.keys() if k.startswith('poll-alert:')], [])   # nothing was written while locked
            now[0] += 1; m._telegram_poll_orders(self.trading)
            self.assertEqual(len(self._busy_rows()), 1); self.assertEqual(len(self._drop_rows()), 1); self.assertEqual(len(self._general_rows(bucket)), 1)
            self.assertIn('worker-dead', [b for k, b in self.r.db.execute('select id, body from outbox') if k == 'poll-alert:degraded:' + str(bucket)][0])
            st = w.stats(); self.assertEqual(st['outbox_pending'], dict(lock_busy_summary=False, console_drop=0, general_alert=None))
            self.assertEqual(st['outbox_db_failures']['total'], 3)                     # history kept, not reset by success
        finally:
            time.time = real
    # C10-2. one alert's INSERT fails for real (SQLite trigger RAISE(ABORT) on the busy-summary key): the other two
    # alerts of the same round are written; the failure is a DB failure, not 'deferred'; the summary stays pending and
    # is written in the next round once the insert works. FAILS on 833df3a5 (counted as deferred, no failure count).
    def test_c10_one_insert_fails_others_written_same_round(self):
        self.need_c(); m = self.module
        base = self._mid_bucket(); now = [base]; real = time.time; time.time = lambda: now[0]
        bucket = int(base // m.TG_POLL_ALERT_INTERVAL_SECONDS)
        try:
            w, release = self._three_alerts_pending(now)
            with self.r.db:
                self.r.db.execute("create trigger c10_fail before insert on outbox when NEW.id like 'poll-alert:degraded:notice-lock-busy:%' "
                                  "begin select raise(abort, 'synthetic insert failure'); end")
            release(); now[0] += 1; m._telegram_poll_orders(self.trading)
            c = w.counts
            self.assertEqual(len(self._drop_rows()), 1); self.assertEqual(len(self._general_rows(bucket)), 1)   # independent alerts written
            self.assertEqual(self._busy_rows(), [])
            self.assertEqual(c.get('lock_summary_db_failed'), 1, 'insert failure counted as deferred, not as a failure')
            self.assertEqual(c['lock_summary_deferred'], 0); self.assertTrue(w.lock_busy)
            with self.r.db: self.r.db.execute('drop trigger c10_fail')
            now[0] += 1; m._telegram_poll_orders(self.trading)
            self.assertEqual(len(self._busy_rows()), 1); self.assertIsNone(w.lock_busy)
            self.assertEqual(len(self._drop_rows()), 1); self.assertEqual(len(self._general_rows(bucket)), 1)   # no duplicates
        finally:
            time.time = real
    # C10-3. a general (worker-dead) alert whose write failed is kept and written later even if health() has cleared
    # by then (restart window over). FAILS on 833df3a5 (the alert was simply gone once health() was None).
    def test_c10_failed_general_alert_kept_after_health_clears(self):
        self.need_c(); m = self.module; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0
        clock = [1000.0]; m._tg_poll_clock = lambda: clock[0]
        base = self._mid_bucket(); now = [base]; real = time.time; time.time = lambda: now[0]
        bucket = int(base // m.TG_POLL_ALERT_INTERVAL_SECONDS)
        try:
            m._telegram_poll_orders(self.trading); w = self.worker()
            with self.r.db:
                self.r.db.execute("create trigger c10_fail before insert on outbox when NEW.id = 'poll-alert:degraded:" + str(bucket) + "' "
                                  "begin select raise(abort, 'synthetic insert failure'); end")
            self._kill(w); m._telegram_poll_orders(self.trading)
            self.assertEqual(w.restarts, 1); self.assertEqual(self._general_rows(bucket), [])
            with self.r.db: self.r.db.execute('drop trigger c10_fail')
            clock[0] += m.TG_POLL_RESTART_WINDOW_SECONDS + 1; self.assertIsNone(w.health())          # reason gone
            m._telegram_poll_orders(self.trading)
            rows = self._general_rows(bucket); self.assertEqual(len(rows), 1, 'failed general alert was lost once health() cleared')
            self.assertEqual(w.counts.get('general_alert_db_failed'), 1); self.assertEqual(w.counts.get('general_alert_written'), 1)
            self.assertIsNone(w.stats()['outbox_pending']['general_alert'])
            m._telegram_poll_orders(self.trading); self.assertEqual(len(self._general_rows(bucket)), 1)
        finally:
            time.time = real

    # ======================= C11 (J-1 follow-up: hand-off failure warning emitted after the notice lock is released) =======================
    def _c11_real_console(self):
        """Install the REAL warn callback that _init_telegram installs (OPT01: log(force_console=True); Long02:
        log(console=message) -> console_update) on a REAL stdout replacement whose write() blocks on the hand-off
        warning until the test opens the gate. Returns (gate, entered, out, log_text, restore)."""
        m = self.module; gate, entered = threading.Event(), threading.Event(); self.addCleanup(gate.set)
        class SlowStdout(io.StringIO):
            def write(s, text):
                if C11_NEEDLE_GLOBAL in text: entered.set(); gate.wait(5.0)
                return super().write(text)
        out = SlowStdout(); saved_stdout = sys.stdout
        if m is S:
            saved_log = m.LOG_FILE; log_file = m.LOG_FILE = Path(self.tmp.name) / 'opt01_live.log'
            self.r.warn = lambda message: m.log(message, force_console=True)            # the callback _init_telegram installs
            def log_text(): return log_file.read_text(encoding='utf-8') if log_file.exists() else ''
            def restore_log(): m.LOG_FILE = saved_log
        else:
            saved_dir = m.LOG_DIR; log_dir = m.LOG_DIR = Path(self.tmp.name) / 'logs'; m._console_last.clear()
            self.r.warn = lambda message: m.log(message, console=message)                # the callback _init_telegram installs
            def log_text(): return ''.join(p.read_text(encoding='utf-8') for p in sorted(log_dir.glob('*.log'))) if log_dir.exists() else ''
            def restore_log(): m.LOG_DIR = saved_dir
        self.r.last_warning = None; sys.stdout = out
        def restore():
            gate.set(); sys.stdout = saved_stdout; restore_log()
        return gate, entered, out, log_text, restore
    def _c11_inject_drain_failure(self, w):
        def drain(): raise ValueError('synthetic drain failure')
        w.drain = drain
    def _c11_try_lock(self, timeout):
        """A second thread tries to take the same notice RLock; returns (acquired, waited seconds)."""
        res = {}
        def competitor():
            t0 = time.monotonic(); got = self.r.lock.acquire(timeout=timeout); res['waited'] = time.monotonic() - t0
            res['got'] = got
            if got: self.r.lock.release()
        t = threading.Thread(target=competitor, daemon=True); t.start(); t.join(timeout + 2.0)
        return res.get('got', False), res.get('waited')
    # C11-1. injected drain ValueError + REAL reporter._warn + REAL log callback + stdout whose write() blocks: while the
    # 「補查交接失敗」 print has not returned, another thread must be able to take the same notice RLock. The failure is
    # still counted under the lock, the warning appears exactly once (stdout and log file), and the three independent
    # outbox alerts of the same round are still written. FAILS on 0eebe071 (the warning is printed while the lock is held).
    def test_c11_handoff_failure_warning_after_lock_release(self):
        self.need_c(); m = self.module
        base = self._mid_bucket(); now = [base]; real = time.time; time.time = lambda: now[0]
        bucket = int(base // m.TG_POLL_ALERT_INTERVAL_SECONDS)
        try:
            w, release = self._three_alerts_pending(now); release(); self.assertTrue(console_idle(w, 3.0))
            self._c11_inject_drain_failure(w)
            gate, entered, out, log_text, restore = self._c11_real_console()
            try:
                errors = []
                def run():
                    try: m._telegram_poll_orders(self.trading)
                    except BaseException as exc: errors.append(exc)
                now[0] += 1; runner = threading.Thread(target=run, daemon=True); runner.start()
                self.assertTrue(entered.wait(5.0), 'hand-off failure warning was never printed')
                got, waited = self._c11_try_lock(1.0)
                print_pending = runner.is_alive()
                gate.set(); runner.join(5.0)
            finally:
                restore()
            print(f'\n[C11-1 {self.name}] competitor got notice lock while warning print blocked: {got} (waited {waited:.3f}s); print still pending: {print_pending}')
            self.assertTrue(print_pending, 'print returned before the competitor tried the lock (test did not block output)')
            self.assertTrue(got, 'notice lock still held while the synchronous 補查交接失敗 warning was being printed')
            self.assertFalse(runner.is_alive()); self.assertEqual(errors, [])
            c = w.counts
            self.assertEqual(c['notice_round_failed'], 1); self.assertEqual(w.last_outbox_error[0], 'ValueError')
            self.assertEqual(out.getvalue().count('Telegram 掛撤單補查交接失敗：ValueError'), 1, 'warning missing or emitted twice on stdout')
            self.assertEqual(log_text().count('Telegram 掛撤單補查交接失敗：ValueError'), 1, 'warning missing or emitted twice in the log file')
            self.assertEqual(len(self._busy_rows()), 1); self.assertEqual(len(self._drop_rows()), 1); self.assertEqual(len(self._general_rows(bucket)), 1)
            self.assertEqual((c['lock_summary_written'], c['console_alert_written'], c.get('general_alert_written')), (1, 1, 1))
            self.assertTrue(self._c11_try_lock(0.5)[0], 'notice lock left held after the round')
        finally:
            time.time = real
    # C11-2. same injected failure plus one alert whose INSERT really fails (SQLite trigger): the other two alerts are
    # still written in the same round, the failed one is a DB failure and stays pending, the hand-off warning appears
    # once and the lock is free during its print. FAILS on 0eebe071 (lock held during the print).
    def test_c11_handoff_failure_and_one_insert_failure_others_written(self):
        self.need_c(); m = self.module
        base = self._mid_bucket(); now = [base]; real = time.time; time.time = lambda: now[0]
        bucket = int(base // m.TG_POLL_ALERT_INTERVAL_SECONDS)
        try:
            w, release = self._three_alerts_pending(now); release(); self.assertTrue(console_idle(w, 3.0))
            with self.r.db:
                self.r.db.execute("create trigger c11_fail before insert on outbox when NEW.id like 'poll-alert:degraded:notice-lock-busy:%' "
                                  "begin select raise(abort, 'synthetic insert failure'); end")
            self._c11_inject_drain_failure(w)
            gate, entered, out, log_text, restore = self._c11_real_console()
            try:
                now[0] += 1; runner = threading.Thread(target=lambda: m._telegram_poll_orders(self.trading), daemon=True); runner.start()
                self.assertTrue(entered.wait(5.0), 'hand-off failure warning was never printed')
                got, waited = self._c11_try_lock(1.0); gate.set(); runner.join(5.0)
            finally:
                restore()
            self.assertTrue(got, 'notice lock still held while the synchronous 補查交接失敗 warning was being printed')
            c = w.counts
            self.assertEqual(len(self._drop_rows()), 1); self.assertEqual(len(self._general_rows(bucket)), 1); self.assertEqual(self._busy_rows(), [])
            self.assertEqual(c.get('lock_summary_db_failed'), 1); self.assertEqual(c['lock_summary_deferred'], 0); self.assertTrue(w.lock_busy)
            self.assertEqual(c['notice_round_failed'], 1)
            self.assertEqual(out.getvalue().count('Telegram 掛撤單補查交接失敗：ValueError'), 1)
        finally:
            time.time = real
    # C11-3. behaviour (passes on 0eebe071 too): if the post-release warning itself raises, nothing escapes the poll entry,
    # the lock is not left held, the failure counts are kept, the alerts are written, and the outer except does not
    # emit a second warning for the same failure.
    def test_c11_warning_that_raises_keeps_counts_and_lock_free(self):
        self.need_c(); m = self.module
        base = self._mid_bucket(); now = [base]; real = time.time; time.time = lambda: now[0]
        bucket = int(base // m.TG_POLL_ALERT_INTERVAL_SECONDS)
        try:
            w, release = self._three_alerts_pending(now); release(); self.assertTrue(console_idle(w, 3.0))
            self._c11_inject_drain_failure(w)
            calls = []
            def raising_warn(message): calls.append(message); raise OSError('synthetic warn failure')
            self.r._warn = raising_warn
            now[0] += 1; m._telegram_poll_orders(self.trading)
            self.assertEqual([x for x in calls if C11_NEEDLE_GLOBAL in x], ['Telegram 掛撤單補查交接失敗：ValueError；交易流程不受影響。'])
            self.assertEqual(w.counts['notice_round_failed'], 1); self.assertEqual(w.last_outbox_error[0], 'ValueError')
            self.assertEqual(len(self._busy_rows()), 1); self.assertEqual(len(self._drop_rows()), 1); self.assertEqual(len(self._general_rows(bucket)), 1)
            self.assertTrue(self._c11_try_lock(0.5)[0], 'notice lock left held after the warning raised')
        finally:
            time.time = real
    # C11-4. behaviour (passes on 0eebe071 too): a DIFFERENT later exception in the locked region (health() raises) keeps
    # the existing outer-except warning; the hand-off failure is warned once, the later one once, the lock is free.
    def test_c11_later_different_exception_keeps_outer_warning(self):
        self.need_c(); m = self.module
        m._telegram_poll_orders(self.trading); w = self.worker()
        self._c11_inject_drain_failure(w)
        def health(include_console=True): raise KeyError('synthetic health failure')
        w.health = health
        calls = []; self.r.last_warning = None; self.r.warn = calls.append
        m._telegram_poll_orders(self.trading)
        self.assertEqual([x for x in calls if C11_NEEDLE_GLOBAL in x],
                         ['Telegram 掛撤單補查交接失敗：ValueError；交易流程不受影響。', 'Telegram 掛撤單補查交接失敗：KeyError；交易流程不受影響。'])
        self.assertEqual(w.counts['notice_round_failed'], 1)
        self.assertTrue(self._c11_try_lock(0.5)[0], 'notice lock left held after the later exception')

class ShortTests(Tests, ShortBase, unittest.TestCase): pass
class LongTests(Tests, LongBase, unittest.TestCase): pass

if __name__ == '__main__':
    unittest.main()
