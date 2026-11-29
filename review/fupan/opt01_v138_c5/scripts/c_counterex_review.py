"""Reviewer (復盤) offline counterexamples for candidate C. Reuses the submitter's harness classes (fake transport,
DB proxy) from test_notice_worker.py, but every test below is written by the reviewer.
Usage: python3 c_counterex_review.py OPT01_Short.py Long02.py [-v]   (cwd = tree containing proposals/telegram-notifications)
No network, no main(), no real Telegram, no exchange writes."""
import sys, importlib.util, threading, time, statistics, unittest
from urllib.parse import urlparse, parse_qs
from unittest.mock import Mock
OPT, LONG = sys.argv[1], sys.argv[2]
extra = sys.argv[3:]
sys.argv = [sys.argv[0], OPT, LONG]
spec = importlib.util.spec_from_file_location('tnw', 'proposals/telegram-notifications/test_notice_worker.py')
T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)
sys.argv = [sys.argv[0]] + extra

def qs(url): return {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}

class CX:
    # A. exact GET: 3 due orders -> exactly 3 GETs, only instId+ordId, no other endpoint, never the trading client, never main thread
    def test_A_exact_get_only_three_orders(self):
        self.poison_trading()
        rows = self.register(3); self.answer({r['ordId']: r for r in rows})
        self.settle()
        calls = self.t.calls
        self.assertEqual(len(calls), 3, calls)
        for c in calls:
            self.assertEqual(c['method'], 'GET'); self.assertIsNone(c['data']); self.assertNotEqual(c['thread'], T.MAIN)
            self.assertEqual(urlparse(c['url']).path, '/api/v5/trade/order')
            self.assertEqual(set(qs(c['url'])), {'instId', 'ordId'}); self.assertEqual(qs(c['url'])['instId'], 'TEST-USDT-SWAP')
        self.assertEqual({qs(c['url'])['ordId'] for c in calls}, {'o1', 'o2', 'o3'})
        self.assertEqual([k for k in self.keys() if k.startswith(('canceled', 'cancel-filled', 'fill'))], [])
    # B. foreign / mismatched identity in a worker result is rejected; control order still works
    def test_B_foreign_identity_rejected(self):
        rows = self.register(5)
        bad = {'o1': dict(rows[0], state='canceled', clOrdId='FOREIGN'),
               'o2': dict(rows[1], state='canceled', side='buy' if self.side == 'sell' else 'sell'),
               'o3': dict(rows[2], state='canceled', instId='OTHER-USDT-SWAP'),
               'o4': dict(rows[3], state='canceled', ordId='zzz'),
               'o5': dict(rows[4], state='canceled')}
        self.answer(bad)
        def due_only(ids):
            with self.r.db:
                self.r.db.execute('update order_notices set next_check=?', (time.time() + 3600,))
                for i in ids: self.r.db.execute('update order_notices set next_check=0 where ord_id=?', (i,))
        for group in (('o1', 'o2', 'o5'), ('o3', 'o4')):      # snapshot limit is 3/round: poll in two batches
            due_only(group); self.settle()
        ks = self.keys()
        for k in ('canceled:o1', 'canceled:o2', 'canceled:o3', 'canceled:o4', 'canceled:zzz'): self.assertNotIn(k, ks, k)
        self.assertIn('canceled:o5', ks)
    # C. cancel ACK is not a terminal state on the worker path; only a queried 'canceled' confirms
    def test_C_ack_not_terminal_on_worker_path(self):
        row = self.register(1)[0]
        self.r.cancel_reply(row, True)
        self.assertIn('cancel-ack:o1', self.keys())
        for state_rows in ({'o1': dict(row, state='live')}, {}):          # still live / order not found
            self.answer(state_rows); self.due(); self.settle()
            self.assertNotIn('canceled:o1', self.keys()); self.assertNotIn('cancel-filled:o1', self.keys())
            self.assertEqual(self.r.db.execute("select terminal from order_notices where ord_id='o1'").fetchone()[0], 0)
        self.answer({'o1': dict(row, state='canceled')}); self.due(); self.settle()
        self.assertIn('canceled:o1', self.keys())
    # D. late result from an abandoned generation (query returns AFTER restart) must not create a notice, and
    #    the new generation's own answer for the same order is the only one applied (no fake cancel / fake fill)
    def test_D_old_generation_late_result_no_fake_notice(self):
        m = self.module; clock = [1000.0]; m._tg_poll_clock = lambda: clock[0]; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0
        row = self.register(1)[0]
        gate = threading.Event(); n = [0]
        def behave(method, url):
            n[0] += 1
            if n[0] == 1: gate.wait(10); return 200, {'code': '0', 'data': [dict(row, state='canceled', accFillSz='10')]}   # gen1: late 'filled-cancel'
            return 200, {'code': '0', 'data': [dict(row, state='live')]}                                                       # gen2: truth = live
        self.t.behave = behave
        m._telegram_poll_orders(self.trading); w = self.worker(); gen1 = w.thread
        self.assertTrue(T.wait_until(lambda: w.beat['busy_since'] is not None))
        clock[0] += m.TG_POLL_STUCK_SECONDS + 1; m._telegram_poll_orders(self.trading)          # restart
        self.assertIsNot(w.thread, gen1)
        gate.set(); gen1.join(3)                                                                # gen1 answers late
        self.due(); clock[0] += 61; self.settle()
        ks = self.keys()
        self.assertNotIn('canceled:o1', ks); self.assertNotIn('cancel-filled:o1', ks)
        self.assertEqual([k for k in ks if k.startswith('fill')], [])
        self.assertEqual(self.r.db.execute("select terminal from order_notices where ord_id='o1'").fetchone()[0], 0)
    # E. worker cannot build its client -> thread stays alive, every order UNKNOWN, no retry of make_client, no trading effect
    def test_E_make_client_failure(self):
        m = self.module; built = [0]
        def bad_factory(trading):
            def mk(): built[0] += 1; raise RuntimeError('synthetic client build failure')
            return mk
        orig = m._tg_poll_make_client; m._tg_poll_make_client = bad_factory; self.addCleanup(setattr, m, '_tg_poll_make_client', orig)
        self.poison_trading(); self.register(2)
        for _ in range(3):
            self.settle(); self.due(); time.sleep(0.05)
        w = self.worker()
        self.assertEqual(self.t.calls, []); self.assertEqual(built[0], 1)                       # built exactly once, never retried
        self.assertTrue(w.thread.is_alive()); self.assertEqual(w.counts['restarts'], 0); self.assertFalse(w.disabled)
        self.assertTrue(any('client-unavailable' in str(c.args[0]) for c in self.warn.call_args_list))
        self.assertEqual([k for k in self.keys() if not k.startswith('accepted:')], [])
        self.assertEqual(self.r.db.execute('select count(*) from order_notices where terminal=0').fetchone()[0], 2)
        print(f'\n[E {self.name}] make_client built {built[0]}x over 3 rounds; restarts={w.counts["restarts"]}; permanent client-unavailable until process restart')
    # F. thread residue bound + lifetime restart cap does not decay: 8 consecutive stuck generations
    def test_F_thread_residue_and_permanent_disable(self):
        m = self.module; clock = [1000.0]; m._tg_poll_clock = lambda: clock[0]; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0
        m.TG_POLL_MAX_RESTARTS = 5
        self.t.behave = lambda method, url: (self.release.wait(30), (200, {'code': '0', 'data': []}))[1]
        for i in range(1, 9):
            self.register(1, ordId=f'f{i}', clOrdId=f'F{i}')
            m._telegram_poll_orders(self.trading); w = self.worker()
            T.wait_until(lambda: w.beat['busy_since'] is not None, 2.0)
            clock[0] += m.TG_POLL_STUCK_SECONDS + 1; m._telegram_poll_orders(self.trading)
        alive = [t for t in threading.enumerate() if t.name.startswith('telegram-poll-') and t.is_alive()]
        self.assertTrue(w.disabled); self.assertEqual(w.counts['restarts'], 5)
        self.assertLessEqual(len(alive), 6)
        self.release.set(); time.sleep(0.3)
        clock[0] += 3600; self.register(1, ordId='late', clOrdId='LATE'); self.t.behave = lambda m_, u: (200, {'code': '0', 'data': []})
        m._telegram_poll_orders(self.trading); m._telegram_poll_orders(self.trading)
        self.assertTrue(w.disabled)                                                              # never recovers within process
        print(f'\n[F {self.name}] alive poll threads at disable: {len(alive)} (<=6); restarts={w.counts["restarts"]}; disabled stays True 1h later (no decay)')
    # G. real default rate cap: 3 orders, default TG_POLL_RATE_PER_SECOND (1.0) -> query starts >= ~1s apart
    def test_G_default_rate_cap_one_per_second(self):
        m = self.module; m.TG_POLL_RATE_PER_SECOND = 1.0
        rows = self.register(3); self.answer({r['ordId']: r for r in rows})
        times = []; inner = self.t.behave
        self.t.behave = lambda method, url: (times.append(time.monotonic()), inner(method, url))[1]
        m._telegram_poll_orders(self.trading); w = self.worker()
        T.wait_until(lambda: len(times) >= 3, 6.0)
        gaps = [round(b - a, 2) for a, b in zip(times, times[1:])]
        self.assertEqual(len(times), 3); self.assertTrue(all(g >= 0.95 for g in gaps), gaps)
        print(f'\n[G {self.name}] query start gaps at default 1/s: {gaps}')
    # H. failed transport for 3 orders: round returns, orders stay open, no cancel/fill notices (adapts old poll_budget read-only assertions)
    def test_H_failure_leaves_orders_open_no_notices(self):
        self.register(3)
        self.t.behave = lambda method, url: (_ for _ in ()).throw(RuntimeError('synthetic transport failure'))
        t0 = time.monotonic(); self.settle(); dt = time.monotonic() - t0
        self.assertEqual(self.r.db.execute('select count(*) from order_notices where terminal=0').fetchone()[0], 3)
        self.assertEqual([k.split(':')[0] for k in self.keys() if k.split(':')[0] in ('canceled', 'cancel-filled', 'fill')], [])
        for c in self.t.calls: self.assertEqual(c['method'], 'GET'); self.assertEqual(set(qs(c['url'])), {'instId', 'ordId'})
    # I. main-entry blocking: (1) uncontended cost; (2) RLock held elsewhere blocks the main entry for as long as it is held
    def test_I_main_entry_sqlite_and_lock_blocking(self):
        m = self.module; self.register(3)
        w_calls = []; self.t.behave = lambda method, url: (200, {'code': '0', 'data': []})
        m._telegram_poll_orders(self.trading); time.sleep(0.5)                                  # warm up worker
        durs = []
        for _ in range(200):
            self.due(); t0 = time.perf_counter(); m._telegram_poll_orders(self.trading); durs.append(time.perf_counter() - t0)
        durs.sort(); med, p99, mx = statistics.median(durs), durs[int(len(durs) * .99)], durs[-1]
        held = threading.Event(); done = threading.Event()
        def hold():
            with self.r.lock: held.set(); done.wait(5)
        th = threading.Thread(target=hold); th.start(); held.wait(2)
        self.due(); t0 = time.perf_counter()
        timer = threading.Timer(1.5, done.set); timer.start()
        m._telegram_poll_orders(self.trading); blocked = time.perf_counter() - t0
        th.join(); timer.cancel()
        print(f'\n[I {self.name}] uncontended main-entry cost (200 rounds, 3 due orders, file SQLite): median {med*1000:.2f} ms, p99 {p99*1000:.2f} ms, max {mx*1000:.2f} ms; '
              f'with reporter RLock held elsewhere 1.5 s -> main entry blocked {blocked:.2f} s')
        self.assertGreaterEqual(blocked, 1.3)      # documents: main entry DOES wait on the notification RLock
        self.assertLess(med, 0.05)

class CXShort(CX, T.ShortBase, unittest.TestCase): pass
class CXLong(CX, T.LongBase, unittest.TestCase): pass
if __name__ == '__main__':
    unittest.main()
