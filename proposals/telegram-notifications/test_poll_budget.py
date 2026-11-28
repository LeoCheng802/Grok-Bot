"""Synthetic offline regression for the Telegram order-notice poll that runs synchronously in the
main loop of OPT01 (and Long02 when given). It delays the NEXT management round; it does not skip it.
Usage: python test_poll_budget.py /path/OPT01_Short.py [/path/Long02.py]   (Long02 needs long02_risk.py beside it)
No exchange writes, no network, no main(), no real Telegram. Fake client + fixed clock.
Acceptance (fixed here, not read from the modules): 3 due orders that all time out -> total wait per round <= 6 s.
"""
import ast, os, socket, sys, tempfile, unittest, importlib.util
from pathlib import Path
from unittest.mock import Mock
PATHS = [Path(p) for p in sys.argv[1:3]]; del sys.argv[1:1 + len(PATHS)]
def deny(*a, **k): raise AssertionError('Real network prohibited')
socket.socket.connect = deny
for key in list(os.environ):
    if any(w in key.upper() for w in ('TOKEN', 'SECRET', 'PASSPHRASE', 'API_KEY', 'TG_CHAT', 'TELEGRAM')): os.environ.pop(key)
def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
S = load(PATHS[0], 'poll_short')
L = load(PATHS[1], 'poll_long') if len(PATHS) > 1 else None
SETTINGS = {'TG_TOKEN': 'synthetic-token', 'TG_CHAT': 'synthetic-chat'}
ROUND_LIMIT_SECONDS = 6.0

class Clock:
    def __init__(self): self.t = 1000.0
    def __call__(self): return self.t

class ShortTimeoutClient:
    """OPT01 OkxClient stand-in: each query hangs its full timeout, then returns a transport error."""
    OLD_FIXED = 15.0      # requests timeout used when the caller passes none (pre-B path)
    def __init__(self, clock): self.clock, self.calls, self.waited = clock, [], 0.0
    def private_req(self, method, path, params=None, body_dict=None, timeout=None):
        self.calls.append((method, path, dict(params or {}), body_dict))
        wait = self.OLD_FIXED if timeout is None else float(sum(timeout) if isinstance(timeout, tuple) else timeout)
        self.waited += wait; self.clock.t += wait
        return {'code': 'error', 'msg': 'timeout', 'data': [], 'transport_error': True}

class LongTimeoutApi:
    """Long02 API stand-in: each query hangs, then raises like urlopen on timeout."""
    OLD_FIXED = 10.0      # urlopen timeout used when the caller passes none (pre-B path)
    def __init__(self, clock): self.clock, self.calls, self.waited = clock, [], 0.0
    def call(self, path, params=None, body=None, private=True, timeout=None):
        self.calls.append(('POST' if body is not None else 'GET', path, dict(params or {}), body))
        wait = self.OLD_FIXED if timeout is None else 2.0 * float(timeout)   # connect + read each up to timeout
        self.waited += wait; self.clock.t += wait
        raise TimeoutError('synthetic timeout')

class Base:
    module = None; name = ''; side = ''; pos = ''; client_cls = None; poll_get = ('GET', '/api/v5/trade/order')
    def setUp(self):
        m = self.module
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.clock = Clock(); self.old_clock = getattr(m, '_tg_poll_clock', None)
        if self.old_clock is not None: m._tg_poll_clock = self.clock
        self.r = m._TelegramReporter(self.tmp.name, SETTINGS, self.name, Mock(), worker=False); m.TG_REPORTER = self.r
        for i in range(3):
            self.r.observe_order(dict(ordId=f'o{i}', clOrdId=f'SYNTH{i}', instId='TEST-USDT-SWAP', side=self.side,
                                      posSide=self.pos, tdMode='cross', sz='10', accFillSz='0', px='1', state='live',
                                      cTime=str(self.r.order_notices_started_ms + 1), uTime=str(self.r.order_notices_started_ms + 2)))
        with self.r.db: self.r.db.execute('update order_notices set next_check=0')
        self.client = self.client_cls(self.clock)
    def tearDown(self):
        if self.old_clock is not None: self.module._tg_poll_clock = self.old_clock
        self.module.TG_REPORTER = None; self.r.db.close()
    def test_three_timeouts_stay_within_round_limit(self):
        self.module._telegram_poll_orders(self.client)
        self.assertLessEqual(self.client.waited, ROUND_LIMIT_SECONDS,
                             f'poll waited {self.client.waited:.1f}s for {len(self.client.calls)} queries')
    def test_poll_failure_returns_and_is_read_only(self):
        self.module._telegram_poll_orders(self.client)   # must not raise into the management loop
        self.assertTrue(self.client.calls)
        for method, path, params, body in self.client.calls:
            self.assertEqual(method, 'GET'); self.assertIsNone(body); self.assertIn(path, ('/api/v5/trade/order', 'trade/order'))
            self.assertEqual(set(params), {'instId', 'ordId'})
        self.assertEqual(self.r.db.execute('select count(*) from order_notices where terminal=0').fetchone()[0], 3)
        kinds = [k.split(':')[0] for k, in self.r.db.execute('select id from outbox')]
        self.assertNotIn('canceled', kinds); self.assertNotIn('cancel-filled', kinds)
    def test_poll_call_in_main_is_not_inside_a_try(self):
        tree = ast.parse(Path(self.module.__file__).read_text(encoding='utf-8'))
        main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
        def find(node, in_try):
            for c in ast.iter_child_nodes(node):
                if isinstance(c, ast.Call) and getattr(c.func, 'id', '') == '_telegram_poll_orders': yield in_try
                yield from find(c, in_try or isinstance(c, ast.Try))
        hits = list(find(main, False)); self.assertEqual(hits, [False])

class ShortTests(Base, unittest.TestCase):
    module, name, side, pos, client_cls = S, '空單', 'sell', 'short', ShortTimeoutClient

if L is not None:
    class LongTests(Base, unittest.TestCase):
        module, name, side, pos, client_cls = L, '多單', 'buy', 'long', LongTimeoutApi

if __name__ == '__main__':
    unittest.main()
