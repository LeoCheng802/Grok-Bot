"""Reviewer (復盤) offline counterexamples #2 for candidate C: restart timing, per-generation rate/backoff state,
per-generation dropped_results counter. Reuses the submitter's harness (fake transport) from test_notice_worker.py.
Usage: python3 c_counterex_review2.py OPT01_Short.py Long02.py [-v]"""
import sys, importlib.util, threading, time, unittest
OPT, LONG = sys.argv[1], sys.argv[2]; extra = sys.argv[3:]
sys.argv = [sys.argv[0], OPT, LONG]
spec = importlib.util.spec_from_file_location('tnw', 'proposals/telegram-notifications/test_notice_worker.py')
T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)
sys.argv = [sys.argv[0]] + extra

class CX2:
    # K. restart timing with the DEFAULT backoff constant (5 s base) on a fake clock: first restart immediate, then >=5,10,20,40 s; 6th generation never
    def test_K_restart_gaps_default_backoff(self):
        m = self.module; clock = [1000.0]; m._tg_poll_clock = lambda: clock[0]
        self.assertEqual(m.TG_POLL_RESTART_BACKOFF_SECONDS, 5.0); self.assertEqual(m.TG_POLL_MAX_RESTARTS, 5)
        def crash(method, url): raise T.Crash()
        self.t.behave = crash
        self.register(1); m._telegram_poll_orders(self.trading); w = self.worker()
        self.assertEqual(w.next_restart, 0.0)
        gens = [w.thread]; restart_times = []; t_ref = clock[0]
        for i in range(8):
            T.wait_until(lambda: not w.thread.is_alive(), 3.0)
            before = w.restarts; waited = 0
            while w.restarts == before and not w.disabled and waited < 200:
                m._telegram_poll_orders(self.trading)
                if w.restarts == before and not w.disabled: clock[0] += 1.0; waited += 1
            if w.disabled and w.restarts == before: break
            restart_times.append(clock[0]); gens.append(w.thread)
            self.due(); m._telegram_poll_orders(self.trading)          # new generation gets a request and crashes again
        gaps = [round(b - a) for a, b in zip(restart_times, restart_times[1:])]
        self.assertEqual(w.restarts, 5); self.assertTrue(w.disabled)
        self.assertEqual(len(set(id(g) for g in gens)), 6)               # 1 original + 5 restarts = 6 generations
        self.assertEqual(gaps, [5, 10, 20, 40], gaps)
        print(f'\n[K {self.name}] restarts={w.restarts}, generations={len(set(id(g) for g in gens))}, min gaps between restarts (fake s, 1 s steps) = {gaps}, first restart at +{restart_times[0]-t_ref:.0f}s (immediate), disabled={w.disabled}')
    # J. rate-slot and 429 backoff state live in _run locals -> a restart resets them (new generation queries immediately)
    def test_J_restart_resets_rate_and_backoff_state(self):
        m = self.module; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0; m.TG_POLL_RATE_PER_SECOND = 1.0
        rows = self.register(2); stamps = []
        def behave(method, url):
            stamps.append((time.monotonic(), url))
            if 'ordId=o1' in url: return 429, {'code': '50011', 'msg': 'Too Many Requests', 'data': []}
            return 200, {'code': '0', 'data': [dict(rows[1], state='live')]}
        self.t.behave = behave
        with self.r.db: self.r.db.execute("update order_notices set next_check=0 where ord_id='o1'"); self.r.db.execute("update order_notices set next_check=?  where ord_id='o2'", (time.time()+3600,))
        m._telegram_poll_orders(self.trading); w = self.worker(); gen1 = w.thread
        self.assertTrue(T.wait_until(lambda: len(stamps) == 1 and w.results.qsize() == 1, 3.0))
        t429 = stamps[0][0]
        w.requests.put_nowait(None); self.assertTrue(T.wait_until(lambda: not gen1.is_alive(), 3.0))   # clean death -> watchdog 'dead' path
        with self.r.db: self.r.db.execute("update order_notices set next_check=0 where ord_id='o2'")
        m._telegram_poll_orders(self.trading)                                                          # supervise restarts, snapshot hands o2
        self.assertTrue(T.wait_until(lambda: len(stamps) == 2, 3.0)); gap = stamps[1][0] - t429
        self.assertEqual(w.counts['restarts'], 1); self.assertLess(gap, 1.0)
        print(f'\n[J {self.name}] after a 429 (gen1 would back off >=2 s and rate-slot 1 s), new generation sent next query {gap*1000:.0f} ms later: rate slot and backoff are per generation')
    # L. dropped_results only in the generation's own beat dict; not in counts; lost on restart
    def test_L_dropped_results_is_per_generation_only(self):
        m = self.module; m.TG_POLL_QUEUE_MAX = 1; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0
        rows = self.register(2); self.answer({r['ordId']: r for r in rows})
        w = m._TelegramPollWorker(m._tg_poll_make_client(self.trading), m._tg_poll_query, self.name); self.addCleanup(w.shutdown)
        w.submit('o1', dict(rows[0])); self.assertTrue(T.wait_until(lambda: w.results.qsize() == 1, 3.0))
        w.submit('o2', dict(rows[1])); self.assertTrue(T.wait_until(lambda: w.beat['dropped_results'] >= 1, 3.0))     # results queue full -> silent drop
        self.assertNotIn('dropped_results', w.counts)
        d1 = w.beat['dropped_results']; first = w.thread
        w.requests.put_nowait(None); self.assertTrue(T.wait_until(lambda: not first.is_alive(), 3.0))
        w.supervise()                                                                                             # dead -> restart -> new beat
        self.assertEqual(w.counts['restarts'], 1); self.assertEqual(w.beat['dropped_results'], 0)
        print(f'\n[L {self.name}] dropped_results={d1} in gen1 beat; not in worker.counts; after restart new beat shows 0 (history lost); nothing reads it')

class CX2Short(CX2, T.ShortBase, unittest.TestCase): pass
class CX2Long(CX2, T.LongBase, unittest.TestCase): pass
if __name__ == '__main__':
    unittest.main()
