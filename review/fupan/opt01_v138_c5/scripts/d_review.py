"""Reviewer (復盤) offline checks for D = b161befa (fixes of the 6 C defects) plus reverse checks.
Reuses only the harness classes (fake transport, DB proxy) of test_notice_worker.py from b161befa; every test below is
written by the reviewer. Same script runs against fcb36e71 / 75b42b94 / b161befa code.
Usage: python3 d_review.py OPT01_Short.py Long02.py [-v]   (cwd = tree containing proposals/telegram-notifications)
No network, no main(), no real Telegram, no exchange writes.
Tests named test_FIXn_* : expected FAIL on fcb36e71/75b42b94 if the defect exists there, PASS on b161befa if fixed.
Tests named test_REV_*  : reverse checks of the fix; an assertion failure here = a defect in b161befa.
Tests named test_OBS_*  : record a measured fact (PASS = fact confirmed); numbers are printed."""
import sys, importlib.util, threading, time, statistics, sqlite3, types, unittest
from urllib.parse import urlparse, parse_qs
OPT, LONG = sys.argv[1], sys.argv[2]; extra = sys.argv[3:]
sys.argv = [sys.argv[0], OPT, LONG]
spec = importlib.util.spec_from_file_location('tnw', 'proposals/telegram-notifications/test_notice_worker.py')
T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)
sys.argv = [sys.argv[0]] + extra
_time = time
class Wall:
    """module-level `time` stand-in: only time() is faked (alert buckets); everything else is real."""
    def __init__(self, t): self.now = t
    def time(self): return self.now
    def __getattr__(self, n): return getattr(_time, n)

def need(self, attr):
    if not hasattr(self.worker() if attr.startswith('w.') else self.module, attr[2:] if attr.startswith('w.') else attr):
        self.fail(f'feature absent in this commit: {attr}')

class D:
    def fake_clocks(self, mono=1000.0, wall=1_800_000_000.0):
        m = self.module; clock = [mono]; m._tg_poll_clock = lambda: clock[0]
        w = Wall(wall); orig = m.time; m.time = w; self.addCleanup(setattr, m, 'time', orig)
        return clock, w
    def kill(self, w): w.thread = threading.Thread(target=lambda: None)
    def alerts(self, kind=''): return [k for k in self.keys() if k.startswith('poll-alert:' + kind)]
    # ---------------- defect 1: sliding window + persistent alert ----------------
    def test_FIX1_window_boundary_resume_and_persistent_alert(self):
        m = self.module; clock, wall = self.fake_clocks()
        self.assertEqual(m.TG_POLL_MAX_RESTARTS, 5); self.assertEqual(m.TG_POLL_RESTART_BACKOFF_SECONDS, 5.0)
        m._telegram_poll_orders(self.trading); w = self.worker()
        for at in (0, 5, 15, 35, 75):                         # 5 restarts at the default minimum gaps
            clock[0] = 1000.0 + at; self.kill(w); m._telegram_poll_orders(self.trading)
        self.assertEqual(w.restarts, 5)
        clock[0] = 1000.0 + 155; self.kill(w); m._telegram_poll_orders(self.trading)
        self.assertTrue(w.disabled)
        a0 = len(self.alerts('disabled:'))
        for i in range(5): m._telegram_poll_orders(self.trading)          # same bucket -> deduplicated
        self.assertEqual(len(self.alerts('disabled:')), a0)
        for b in range(1, 4):                                              # 3 more 30-min buckets while still disabled
            wall.now += 1800; clock[0] = 1000.0 + 155 + 400 * b; m._telegram_poll_orders(self.trading)
        n_alerts = len(self.alerts('disabled:'))
        clock[0] = 1000.0 + 1799.999; m._telegram_poll_orders(self.trading)
        still = w.disabled
        clock[0] = 1000.0 + 1800.0; m._telegram_poll_orders(self.trading)
        resumed = (not w.disabled) and w.restarts == 6 and w.thread.is_alive()
        print(f'\n[FIX1 {self.name}] disabled at +155s; alerts(disabled) first bucket={a0}, after 3 more buckets={n_alerts}; '
              f'+1799.999s disabled={still}; +1800.000s resumed={resumed} restarts={w.restarts}')
        self.assertEqual(a0, 1); self.assertEqual(n_alerts, 4); self.assertTrue(still); self.assertTrue(resumed)
    def test_FIX1_long_run_never_permanent_and_window_respected(self):
        m = self.module; clock, wall = self.fake_clocks()
        m._telegram_poll_orders(self.trading); w = self.worker(); times = []
        for step in range(0, 3 * 3600, 2):                                  # 3 h, supervise every 2 s, always dead
            clock[0] = 1000.0 + step; wall.now = 1_800_000_000.0 + step; before = w.restarts
            self.kill(w); m._telegram_poll_orders(self.trading)
            if w.restarts != before: times.append(clock[0])
        worst = max(sum(1 for t in times if s <= t < s + 1800) for s in times)
        buckets = len(set(self.alerts()))
        print(f'\n[FIX1b {self.name}] 3h always-dead: restarts={len(times)}, max restarts in any 1800s window={worst}, distinct alert keys={buckets}, last restart at +{times[-1]-1000:.0f}s')
        self.assertLessEqual(worst, 5); self.assertGreater(len(times), 5); self.assertGreater(times[-1] - 1000, 3600)
    # ---------------- defect 2: main-loop entry vs notice lock ----------------
    def hold_lock(self, seconds):
        held, done = threading.Event(), threading.Event()
        def holder():
            with self.r.lock: held.set(); done.wait(seconds)
        th = threading.Thread(target=holder, daemon=True); th.start(); self.assertTrue(held.wait(2)); return done, th
    def test_FIX2_poll_entry_not_blocked_by_notice_lock(self):
        m = self.module; row = self.register(1)[0]; self.answer({'o1': dict(row, state='canceled')})
        m._telegram_poll_orders(self.trading); w = self.worker(); T.wait_until(lambda: w.results.qsize() >= 1, 3.0)
        done, th = self.hold_lock(1.5)
        t0 = time.monotonic(); m._telegram_poll_orders(self.trading); took = time.monotonic() - t0
        done.set(); th.join(3)
        held_out = 'canceled:o1' not in self.keys()
        self.settle(); delivered = 'canceled:o1' in self.keys()
        print(f'\n[FIX2 {self.name}] poll entry while another thread holds the notice RLock 1.5s: {took*1000:.1f} ms; result applied after release: {delivered}')
        self.assertLess(took, 0.1); self.assertTrue(delivered)
    def test_OBS2_uncontended_entry_cost(self):
        m = self.module; self.register(3); self.t.behave = lambda method, url: (200, {'code': '0', 'data': []})
        m._telegram_poll_orders(self.trading); time.sleep(0.3); d = []
        for _ in range(200):
            self.due(); t0 = time.perf_counter(); m._telegram_poll_orders(self.trading); d.append(time.perf_counter() - t0)
        d.sort(); print(f'\n[OBS2a {self.name}] uncontended entry (200 rounds, 3 due): median {statistics.median(d)*1000:.2f} ms, p99 {d[197]*1000:.2f} ms, max {d[-1]*1000:.2f} ms')
    def test_OBS2_trading_hooks_still_wait_for_lock(self):
        row = self.register(1)[0]; out = {}
        for name, fn in (('observe_order', lambda: self.r.observe_order(dict(row, uTime=str(int(row['uTime']) + 5)))),
                         ('cancel_reply', lambda: self.r.cancel_reply(row, True)),
                         ('event', lambda: self.r.event('synthetic-hook', 'x'))):
            done, th = self.hold_lock(1.5); t0 = time.monotonic(); fn(); out[name] = time.monotonic() - t0; done.set(); th.join(3)
        print(f'\n[OBS2b {self.name}] trading-path notice hooks while the RLock is held 1.5s: ' + ', '.join(f'{k}={v:.2f}s' for k, v in out.items()))
        for v in out.values(): self.assertGreater(v, 1.4)
    def test_OBS2_console_io_inside_lock_blocks_hook(self):
        row = self.register(1)[0]; self.r.event('synthetic-out', 'x')
        self.r._send = lambda message: {'ok': False, 'description': 'synthetic failure'}
        slow = []
        def slow_warn(msg): slow.append(msg); time.sleep(0.3)
        self.r.warn = slow_warn
        with self.r.db: self.r.db.execute("update outbox set status='pending', next_try=0")
        entered = threading.Event(); orig_send = self.r._send
        def send(message): entered.set(); return orig_send(message)
        self.r._send = send
        th = threading.Thread(target=self.r._drain_one, daemon=True); th.start(); self.assertTrue(entered.wait(2)); time.sleep(0.02)
        t0 = time.monotonic(); self.r.observe_order(dict(row, uTime=str(int(row['uTime']) + 9))); took = time.monotonic() - t0; th.join(3)
        print(f'\n[OBS2c {self.name}] sender thread: send failed -> _warn with 0.3s console I/O inside the RLock; main-thread observe_order waited {took:.2f}s')
        self.assertGreater(took, 0.2)
    def test_OBS2_sqlite_busy_after_lock(self):
        m = self.module; self.register(1); self.t.behave = lambda method, url: (200, {'code': '0', 'data': []})
        m._telegram_poll_orders(self.trading)
        path = [r[2] for r in self.r.db.execute('pragma database_list') if r[1] == 'main'][0]
        other = sqlite3.connect(path, timeout=0); other.execute('begin exclusive')
        try:
            self.due_failed = False
            t0 = time.monotonic(); m._telegram_poll_orders(self.trading); entry = time.monotonic() - t0
            row = self.row(7, ordId='o7', clOrdId='S7')
            t0 = time.monotonic(); self.r.observe_order(row); hook = time.monotonic() - t0
        finally: other.rollback(); other.close()
        print(f'\n[OBS2d {self.name}] another connection holds an exclusive SQLite lock: poll entry {entry:.2f}s, observe_order {hook:.2f}s (busy timeout 0.2s)')
    def test_REV2_lock_skip_is_silent(self):
        m = self.module; need(self, '_TgPollLimiter'); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); self.warn.reset_mock()
        done, th = self.hold_lock(30)
        for _ in range(20): m._telegram_poll_orders(self.trading)
        skipped = w.counts['lock_skipped']; warned = self.warn.call_count; done.set(); th.join(3)
        m._telegram_poll_orders(self.trading)
        print(f'\n[REV2 {self.name}] 20 rounds with the lock busy: lock_skipped={skipped}, console warnings={warned}, alerts={self.alerts()}, health={w.health()}')
        self.assertEqual(skipped, 20)
        self.assertTrue(warned > 0 or self.alerts(), 'consecutive lock skips are counted but never surfaced')
    # ---------------- defect 3: client init failure ----------------
    def test_FIX3_client_init_failure_handled_by_watchdog(self):
        m = self.module; clock, wall = self.fake_clocks(); built = [0]; ok = [False]; orig = m._tg_poll_make_client
        def factory(trading):
            good = orig(trading)
            def mk():
                built[0] += 1
                if not ok[0]: raise RuntimeError('synthetic client build failure')
                return good()
            return mk
        m._tg_poll_make_client = factory
        self.poison_trading(); row = self.register(1)[0]; self.answer({'o1': dict(row, state='canceled')})
        m._telegram_poll_orders(self.trading); w = self.worker()
        for i in range(1, 400):
            T.wait_until(lambda: not w.thread.is_alive(), 0.5); clock[0] = 1000.0 + i; self.due(); m._telegram_poll_orders(self.trading)
        restarts, disabled = w.counts['restarts'], w.disabled
        alert = self.alerts('disabled:')
        ok[0] = True; clock[0] = 1000.0 + 1900; wall.now += 3600
        m._telegram_poll_orders(self.trading); self.due(); clock[0] += 1; self.settle()
        recovered = 'canceled:o1' in self.keys()
        print(f'\n[FIX3 {self.name}] factory always raising: built={built[0]}, restarts={restarts}, disabled={disabled}, alert={alert[:1]}; after factory recovers and window passes: canceled:o1 delivered={recovered}; trading calls={self.trading.private_req.call_count if self.module is T.S else self.trading.call.call_count}')
        self.assertGreater(built[0], 1); self.assertEqual(restarts, 5); self.assertTrue(disabled); self.assertTrue(alert); self.assertTrue(recovered)
    # ---------------- defect 4: rate / backoff across generations ----------------
    def test_FIX4_backoff_survives_restart(self):
        m = self.module; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0; m.TG_POLL_RATE_PER_SECOND = 1.0
        rows = self.register(2); stamps = []
        def behave(method, url):
            stamps.append(time.monotonic())
            if 'ordId=o1' in url: return 429, {'code': '50011', 'msg': 'Too Many Requests', 'data': []}
            return 200, {'code': '0', 'data': [dict(rows[1], state='live')]}
        self.t.behave = behave
        with self.r.db: self.r.db.execute("update order_notices set next_check=0 where ord_id='o1'"); self.r.db.execute("update order_notices set next_check=? where ord_id='o2'", (time.time() + 3600,))
        m._telegram_poll_orders(self.trading); w = self.worker(); g1 = w.thread
        self.assertTrue(T.wait_until(lambda: len(stamps) == 1 and w.results.qsize() == 1, 3.0)); t429 = stamps[0]
        w.requests.put_nowait(None); self.assertTrue(T.wait_until(lambda: not g1.is_alive(), 3.0))
        with self.r.db: self.r.db.execute("update order_notices set next_check=0 where ord_id='o2'")
        deadline = time.monotonic() + 4.0
        while time.monotonic() < deadline and len(stamps) < 2:
            m._telegram_poll_orders(self.trading); self.due(); time.sleep(0.1)
        gap = (stamps[1] - t429) if len(stamps) > 1 else float('inf')
        print(f'\n[FIX4 {self.name}] 429 then restart: restarts={w.counts["restarts"]}, next real request {gap*1000:.0f} ms after the 429 (backoff floor 2000 ms)')
        self.assertEqual(w.counts['restarts'], 1); self.assertGreaterEqual(gap, 1.9)
    def test_FIX4_rate_slot_survives_restart(self):
        m = self.module; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0; m.TG_POLL_RATE_PER_SECOND = 1.0
        rows = self.register(2); stamps = []
        inner = lambda method, url: (200, {'code': '0', 'data': [dict(rows[0] if 'ordId=o1' in url else rows[1], state='live')]})
        self.t.behave = lambda method, url: (stamps.append(time.monotonic()), inner(method, url))[1]
        with self.r.db: self.r.db.execute("update order_notices set next_check=? where ord_id='o2'", (time.time() + 3600,))
        m._telegram_poll_orders(self.trading); w = self.worker(); g1 = w.thread
        self.assertTrue(T.wait_until(lambda: len(stamps) == 1, 3.0))
        w.requests.put_nowait(None); self.assertTrue(T.wait_until(lambda: not g1.is_alive(), 3.0))
        with self.r.db: self.r.db.execute("update order_notices set next_check=0 where ord_id='o2'")
        m._telegram_poll_orders(self.trading); self.assertTrue(T.wait_until(lambda: len(stamps) == 2, 3.0))
        gap = stamps[1] - stamps[0]
        print(f'\n[FIX4b {self.name}] rate slot across restart: second request {gap*1000:.0f} ms after the first (1/s cap)')
        self.assertGreaterEqual(gap, 0.95)
    def test_OBS4_limiter_scope_per_supervisor_only(self):
        m = self.module; need(self, '_TgPollLimiter'); m.TG_POLL_RATE_PER_SECOND = 1.0
        rows = self.register(2); stamps = []
        self.t.behave = lambda method, url: (stamps.append(time.monotonic()), (200, {'code': '0', 'data': []}))[1]
        a = m._TelegramPollWorker(m._tg_poll_make_client(self.trading), m._tg_poll_query, 'A'); self.addCleanup(a.shutdown)
        b = m._TelegramPollWorker(m._tg_poll_make_client(self.trading), m._tg_poll_query, 'B'); self.addCleanup(b.shutdown)
        a.submit('o1', dict(rows[0])); b.submit('o2', dict(rows[1])); T.wait_until(lambda: len(stamps) >= 2, 3.0)
        gap = abs(stamps[1] - stamps[0]); sep = a.limiter is not b.limiter
        trading_uses = 'limiter' in (m.OkxClient.private_req.__code__.co_names if m is T.S else m.Exchange.call.__code__.co_names)
        print(f'\n[OBS4 {self.name}] two supervisors: separate limiters={sep}, requests {gap*1000:.0f} ms apart; trading client consults limiter={trading_uses}')
        self.assertTrue(sep); self.assertLess(gap, 0.5); self.assertFalse(trading_uses)
    # ---------------- defect 5: dropped_results ----------------
    def test_FIX5_dropped_results_cumulative_and_surfaced(self):
        m = self.module; m.TG_POLL_QUEUE_MAX = 1; m.TG_POLL_RESTART_BACKOFF_SECONDS = 0.0
        rows = self.register(4); self.answer({r['ordId']: r for r in rows})
        w = m._TelegramPollWorker(m._tg_poll_make_client(self.trading), m._tg_poll_query, self.name); self.addCleanup(w.shutdown)
        def burst(a, b):
            w.submit(a, dict(rows[int(a[1:]) - 1])); self.assertTrue(T.wait_until(lambda: w.results.qsize() == 1, 3.0))
            before = w.beat['dropped_results']; w.submit(b, dict(rows[int(b[1:]) - 1])); self.assertTrue(T.wait_until(lambda: w.beat['dropped_results'] > before, 3.0))
        burst('o1', 'o2'); g1 = w.thread; w.requests.put_nowait(None); T.wait_until(lambda: not g1.is_alive(), 3.0); w.supervise()
        burst('o3', 'o4'); w.supervise()
        total = w.counts.get('dropped_results'); shown = w.new_result_drops() if hasattr(w, 'new_result_drops') else None
        print(f'\n[FIX5 {self.name}] 1 drop in gen1 + 1 drop in gen2: counts.dropped_results={total}, new_result_drops()={shown}, restarts={w.counts["restarts"]}')
        self.assertEqual(total, 2); self.assertEqual(shown, 2)
    def test_FIX5_drop_warning_reaches_console(self):
        m = self.module; m.TG_POLL_QUEUE_MAX = 1
        rows = self.register(2); self.answer({r['ordId']: r for r in rows})
        m._telegram_poll_orders(self.trading); w = self.worker()
        T.wait_until(lambda: w.beat['dropped_results'] >= 1 or not w.pending, 3.0); time.sleep(0.2)
        self.warn.reset_mock(); m._telegram_poll_orders(self.trading)
        msgs = [str(c.args[0]) for c in self.warn.call_args_list]
        print(f'\n[FIX5b {self.name}] beat.dropped_results={w.beat["dropped_results"]}; warnings: {[x[:40] for x in msgs]}')
        if w.beat['dropped_results']: self.assertTrue(any('丟棄' in x for x in msgs))
    # ---------------- defect 6: Long02 fields ----------------
    def test_FIX6_worker_client_gets_minimal_fields(self):
        m = self.module; seen = []
        if m is T.L:
            cfg = dict(T.CREDS, TG_TOKEN='synthetic-tg-token', TG_CHAT='synthetic-chat', LEVERAGE='3', RISK_X='synthetic')
            trading = T.L.Exchange(cfg, read_only=False); orig = T.L.Exchange
            T.L.Exchange = lambda config, read_only=False: (seen.append((sorted(config), read_only, threading.get_ident(), config is cfg)), orig(config, read_only=read_only))[1]
        else:
            trading = T.S.OkxClient('synthetic-key', 'synthetic-secret', 'synthetic-pass', demo=False, allow_trading=True); trading.unrelated = 'synthetic-other'; orig = T.S.OkxClient
            T.S.OkxClient = lambda *a, **k: (seen.append((list(a), k, threading.get_ident(), None)), orig(*a, **k))[1]
        try:
            self.trading = trading; row = self.register(1)[0]; self.answer({'o1': dict(row, state='canceled')}); self.settle()
        finally:
            if m is T.L: T.L.Exchange = orig
            else: T.S.OkxClient = orig
        print(f'\n[FIX6 {self.name}] worker client built with: {[(s[0] if m is T.L else (len(s[0]), sorted(s[1])), s[1] if m is T.L else None) for s in seen]}; canceled:o1 delivered={"canceled:o1" in self.keys()}')
        self.assertEqual(len(seen), 1); self.assertNotEqual(seen[0][2], T.MAIN)
        if m is T.L: self.assertEqual(seen[0][0], ['API_KEY', 'PASSPHRASE', 'SECRET_KEY']); self.assertTrue(seen[0][1]); self.assertFalse(seen[0][3])
        else: self.assertEqual(len(seen[0][0]), 3); self.assertEqual(sorted(seen[0][1]), ['allow_trading', 'demo']); self.assertFalse(seen[0][1]['allow_trading'])
        self.assertIn('canceled:o1', self.keys())
    # ---------------- reverse checks requested by GPT v1.19 ----------------
    def _to_four_restarts(self, clock):
        m = self.module; m._telegram_poll_orders(self.trading); w = self.worker()
        for at in (0, 5, 15, 35):
            clock[0] = 1000.0 + at; self.kill(w); w.supervise()
        self.assertEqual(w.restarts, 4); self.assertEqual(w.next_restart, 1000.0 + 35 + 40); return w
    def test_REV1_stuck_before_next_restart_no_duplicate_abandoned(self):
        m = self.module; need(self, '_TgPollLimiter'); clock, wall = self.fake_clocks()
        w = self._to_four_restarts(clock)                          # default 5 s backoff kept: next_restart = +75
        self.register(1, ordId='s1', clOrdId='S1')
        self.t.behave = lambda method, url: (self.release.wait(20), (200, {'code': '0', 'data': []}))[1]
        w.submit('s1', dict(self.row(1, ordId='s1', clOrdId='S1')))
        self.assertTrue(T.wait_until(lambda: w.beat['busy_since'] is not None, 2.0)); stuck_thread = w.thread
        trace = []
        for at in (66, 67, 68, 69, 70, 71, 72):                  # stuck (>30 s) but before next_restart (+75), supervise every 1 s
            clock[0] = 1000.0 + at; w.supervise()
            trace.append((at, len(w.abandoned), len({id(t) for t in w.abandoned}), w.disabled, w.disabled_reason))
        print(f'\n[REV1 {self.name}] (t, len(abandoned), distinct threads, disabled, reason): {trace}')
        self.dup_trace = trace
        self.assertEqual(len(w.abandoned), len({id(t) for t in w.abandoned}), 'same stuck thread appended to abandoned more than once')
        self.assertFalse(w.disabled and w.disabled_reason == 'lingering-threads', 'lingering cap reached with only one real lingering thread')
    def test_REV1b_duplicate_lingering_recovers_after_thread_ends(self):
        m = self.module; need(self, '_TgPollLimiter'); clock, wall = self.fake_clocks()
        w = self._to_four_restarts(clock)
        self.t.behave = lambda method, url: (self.release.wait(20), (200, {'code': '0', 'data': []}))[1]
        w.submit('s1', dict(self.row(1, ordId='s1', clOrdId='S1')))
        self.assertTrue(T.wait_until(lambda: w.beat['busy_since'] is not None, 2.0)); stuck = w.thread
        for at in range(66, 90): clock[0] = 1000.0 + at; w.supervise()
        state1 = (w.disabled, w.disabled_reason, len(w.abandoned), w.restarts)
        for at in range(90, 200, 10): clock[0] = 1000.0 + at; w.supervise()
        state2 = (w.disabled, w.disabled_reason, w.restarts)
        self.release.set(); stuck.join(3); self.t.behave = lambda method, url: (200, {'code': '0', 'data': []})
        clock[0] = 1000.0 + 210; w.supervise()
        state3 = (w.disabled, w.disabled_reason, w.restarts, w.thread.is_alive())
        print(f'\n[REV1b {self.name}] stuck +66..+89 s (1 s supervise): {state1}; still stuck to +190 s: {state2}; after the stuck thread returns (+210 s): {state3}')
        self.assertFalse(state3[0]); self.assertEqual(state3[2], 5)
    def test_OBS_lingering_reason_alert_text_and_bucket_gap(self):
        m = self.module; need(self, '_TgPollLimiter'); clock, wall = self.fake_clocks(wall=1_800_000_000.0 + 1799.5)   # 0.5 s before a bucket edge
        m.TG_POLL_MAX_LINGERING = 1
        self.register(1)
        self.t.behave = lambda method, url: (self.release.wait(20), (200, {'code': '0', 'data': []}))[1]
        m._telegram_poll_orders(self.trading); w = self.worker()
        self.assertTrue(T.wait_until(lambda: w.beat['busy_since'] is not None, 2.0))
        clock[0] += 31; m._telegram_poll_orders(self.trading)      # stuck -> abandoned (1) -> lingering cap 1 reached -> disabled
        reason = w.disabled_reason
        k1 = self.alerts('disabled:')
        wall.now += 1.0; clock[0] += 1; m._telegram_poll_orders(self.trading)   # 1 s later, next bucket
        k2 = self.alerts('disabled:')
        clock[0] += 5000; wall.now += 5000; m._telegram_poll_orders(self.trading)
        after_window = (w.disabled, w.disabled_reason)
        body = self.r.db.execute('select body from outbox where id=?', (k1[0],)).fetchone()[0] if k1 else ''
        self.release.set(); time.sleep(0.3); clock[0] += 1; m._telegram_poll_orders(self.trading)
        after_release = (w.disabled, w.disabled_reason)
        print(f'\n[OBS-L {self.name}] reason={reason}; alert text: {body.splitlines()[0] if body else None!r}; alert keys 1 s apart across a bucket edge: {k2}; '
              f'+5000 s while threads still stuck: {after_window}; after stuck threads return: {after_release}')
        self.assertEqual(reason, 'lingering-threads'); self.assertEqual(len(k2), 2); self.assertTrue(after_window[0]); self.assertFalse(after_release[0])
        self.lingering_body = body
    def test_SAFE_worker_get_only_no_sqlite_no_trading(self):
        self.poison_trading(); connects = []; orig = self.module._tg_sqlite.connect
        self.module._tg_sqlite.connect = lambda *a, **k: (connects.append(threading.get_ident()), orig(*a, **k))[1]
        try:
            rows = self.register(3); self.answer({r['ordId']: dict(r, state='canceled') for r in rows}); self.db_uses.clear(); self.settle()
        finally: self.module._tg_sqlite.connect = orig
        calls = self.t.calls
        self.assertEqual(len(calls), 3)
        for c in calls:
            self.assertEqual(c['method'], 'GET'); self.assertIsNone(c['data']); self.assertNotEqual(c['thread'], T.MAIN)
            self.assertEqual(urlparse(c['url']).path, '/api/v5/trade/order')
            self.assertEqual(set(parse_qs(urlparse(c['url']).query)), {'instId', 'ordId'})
        self.assertEqual(set(self.db_uses), {T.MAIN}); self.assertEqual(connects, [])
        print(f'\n[SAFE {self.name}] 3 GET /api/v5/trade/order (instId,ordId), worker threads only; SQLite touched only by main thread; trading client untouched')

    # ---------------- state machine of the disable reason (C5) ----------------
    def _lingering_then(self, clock, wall):
        """Default 5 s backoff, lingering cap 1: one stuck thread -> disabled 'lingering-threads'."""
        m = self.module; m.TG_POLL_MAX_LINGERING = 1
        m._telegram_poll_orders(self.trading); w = self.worker()
        for at in (0, 5):                                    # 2 restarts -> next_restart = +5 + 10 = +15
            clock[0] = 1000.0 + at; self.kill(w); w.supervise()
        self.t.behave = lambda method, url: (self.release.wait(20), (200, {'code': '0', 'data': []}))[1]
        w.submit('s1', dict(self.row(1, ordId='s1', clOrdId='S1')))
        self.assertTrue(T.wait_until(lambda: w.beat['busy_since'] is not None, 2.0)); stuck = w.thread
        return w, stuck
    def test_REV5_reason_after_lingering_cleared_during_backoff(self):
        m = self.module; need(self, '_TgPollLimiter'); clock, wall = self.fake_clocks(); m.TG_POLL_MAX_LINGERING = 1
        w = self._to_four_restarts(clock)                    # default backoff: next_restart = +75
        self.t.behave = lambda method, url: (self.release.wait(20), (200, {'code': '0', 'data': []}))[1]
        w.submit('s1', dict(self.row(1, ordId='s1', clOrdId='S1'))); self.assertTrue(T.wait_until(lambda: w.beat['busy_since'] is not None, 2.0)); stuck = w.thread
        clock[0] = 1000.0 + 66; w.supervise(); r1 = (w.disabled, w.disabled_reason, w.restarts)      # stuck before next_restart, cap 1 reached
        self.release.set(); stuck.join(3); self.t.behave = lambda method, url: (200, {'code': '0', 'data': []})
        clock[0] = 1000.0 + 70; w.supervise(); r2 = (w.disabled, w.disabled_reason, w.restarts)      # thread gone, backoff (to +75) still running
        clock[0] = 1000.0 + 75; w.supervise(); r3 = (w.disabled, w.disabled_reason, w.restarts, w.thread.is_alive())
        print(f'\n[REV5 {self.name}] +66 stuck->{r1}; +70 thread ended, backoff running->{r2}; +75 backoff over->{r3}')
        self.assertEqual(r1[1], 'lingering-threads'); self.assertEqual(r2[:2], (True, 'restart-backoff')); self.assertFalse(r3[0]); self.assertTrue(r3[3]); self.assertEqual(r3[2], 5)
    def test_REV5_alert_text_matches_reason(self):
        m = self.module; need(self, '_TgPollLimiter'); clock, wall = self.fake_clocks()
        w, stuck = self._lingering_then(clock, wall)
        clock[0] = 1000.0 + 36; m._telegram_poll_orders(self.trading)
        keys = self.alerts('disabled:'); body = self.r.db.execute('select body from outbox where id=?', (keys[-1],)).fetchone()[0] if keys else ''
        print(f'\n[REV5t {self.name}] reason={w.disabled_reason}; alert body lines: {body.splitlines()[:3]}')
        self.assertEqual(w.disabled_reason, 'lingering-threads')
        self.assertNotIn('視窗過後自動恢復', body); self.assertIn('舊執行緒結束', body)
    def test_REV5_lingering_never_ends_stays_disabled_and_keeps_alerting(self):
        m = self.module; need(self, '_TgPollLimiter'); clock, wall = self.fake_clocks()
        w, stuck = self._lingering_then(clock, wall)
        clock[0] = 1000.0 + 36; m._telegram_poll_orders(self.trading)
        for b in range(1, 5): wall.now += 1800; clock[0] += 1800; m._telegram_poll_orders(self.trading)
        st = (w.disabled, w.disabled_reason, len(self.alerts('disabled:')), len(w.abandoned))
        self.release.set(); stuck.join(3); self.t.behave = lambda method, url: (200, {'code': '0', 'data': []})
        clock[0] += 1; m._telegram_poll_orders(self.trading)
        st2 = (w.disabled, w.disabled_reason, w.thread.is_alive())
        print(f'\n[REV5n {self.name}] stuck thread never returns for 2 h (fake): {st}; after it returns: {st2}')
        self.assertTrue(st[0]); self.assertEqual(st[1], 'lingering-threads'); self.assertEqual(st[2], 5); self.assertEqual(st[3], 1); self.assertFalse(st2[0])
    def test_REV5_both_caps_reason_order_and_recovery(self):
        m = self.module; need(self, '_TgPollLimiter'); clock, wall = self.fake_clocks(); m.TG_POLL_MAX_LINGERING = 1
        m._telegram_poll_orders(self.trading); w = self.worker()
        for at in (0, 5, 15, 35):
            clock[0] = 1000.0 + at; self.kill(w); w.supervise()
        self.t.behave = lambda method, url: (self.release.wait(20), (200, {'code': '0', 'data': []}))[1]
        w.submit('s1', dict(self.row(1, ordId='s1', clOrdId='S1'))); self.assertTrue(T.wait_until(lambda: w.beat['busy_since'] is not None, 2.0)); stuck = w.thread
        clock[0] = 1000.0 + 76; w.supervise()                 # stuck, next_restart +75 passed, but lingering cap 1 -> disabled
        a = (w.disabled, w.disabled_reason, w.restarts)
        self.release.set(); stuck.join(3); self.t.behave = lambda method, url: (200, {'code': '0', 'data': []})
        clock[0] = 1000.0 + 80; w.supervise(); b = (w.disabled, w.disabled_reason, w.restarts)
        self.kill(w); clock[0] = 1000.0 + 300; w.supervise(); c = (w.disabled, w.disabled_reason, w.restarts)
        clock[0] = 1000.0 + 1799; w.supervise(); d = (w.disabled, w.disabled_reason)
        clock[0] = 1000.0 + 1800; w.supervise(); e = (w.disabled, w.disabled_reason, w.restarts)
        print(f'\n[REV5b {self.name}] +76 lingering:{a}; +80 thread ended:{b}; +300 dies again (5 in window):{c}; +1799:{d}; +1800:{e}')
        self.assertEqual(a[1], 'lingering-threads'); self.assertFalse(b[0]); self.assertEqual(b[2], 5)
        self.assertEqual(c[1], 'restart-limit'); self.assertTrue(d[0]); self.assertFalse(e[0]); self.assertEqual(e[2], 6)
    def test_OBS5_degraded_alert_after_recovery(self):
        m = self.module; need(self, '_TgPollLimiter'); clock, wall = self.fake_clocks()
        m._telegram_poll_orders(self.trading); w = self.worker(); self.kill(w); m._telegram_poll_orders(self.trading)
        T.wait_until(lambda: w.thread.is_alive(), 1.0)
        k1 = self.alerts('degraded:')
        wall.now += 1800; clock[0] += 600; m._telegram_poll_orders(self.trading); k2 = self.alerts('degraded:')
        wall.now += 1800; clock[0] += 1300; m._telegram_poll_orders(self.trading); k3 = self.alerts('degraded:')
        print(f'\n[OBS5 {self.name}] one restart, worker healthy afterwards: degraded alerts immediately={len(k1)}, +600 s (new bucket)={len(k2)}, +1900 s={len(k3)}; health now={w.health()}')

class DShort(D, T.ShortBase, unittest.TestCase): pass
class DLong(D, T.LongBase, unittest.TestCase): pass
if __name__ == '__main__':
    unittest.main()
