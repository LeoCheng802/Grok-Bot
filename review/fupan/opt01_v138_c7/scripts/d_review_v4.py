"""v4 (runG, C7 131845af review): v3 unchanged (every v3 method byte-identical) + V4_* tests only. Harness classes
from the C7 test_notice_worker.py. V4_F1..F4 = counterexamples for GPT v1.22 A/B/C (expected FAIL on c1b530bd, PASS on C7);
V4_A..V4_C = extra checks (thread count, stuck consumer, 24h lock); V4_*_OBS = measured facts (printed).
No Mock in any blocking path: real OS pipe, real FIFO, real _log_lock/_console_lock.
v3 docstring: v3 (runF, C6 c1b530bd review): v2 unchanged + N2_* tests (N2 fix, boundaries, GPT v1.22 A/B/C, never-released lock,
real console/log blocking). Harness classes from the C6 test_notice_worker.py.
v2 docstring: Reviewer (復盤) offline checks for D = b161befa (fixes of the 6 C defects) plus reverse checks.
Reuses only the harness classes (fake transport, DB proxy) of test_notice_worker.py from b161befa; every test below is
written by the reviewer. Same script runs against fcb36e71 / 75b42b94 / b161befa code.
Usage: python3 d_review.py OPT01_Short.py Long02.py [-v]   (cwd = tree containing proposals/telegram-notifications)
No network, no main(), no real Telegram, no exchange writes.
Tests named test_FIXn_* : expected FAIL on fcb36e71/75b42b94 if the defect exists there, PASS on b161befa if fixed.
Tests named test_REV_*  : reverse checks of the fix; an assertion failure here = a defect in b161befa.
Tests named test_OBS_*  : record a measured fact (PASS = fact confirmed); numbers are printed."""
import sys, importlib.util, threading, time, statistics, sqlite3, types, unittest, tempfile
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


    # ======================= v3: N2 on C6 (c1b530bd) =======================
    def lockwarns(self): return [str(c.args[0]) for c in self.warn.call_args_list if '通知鎖' in str(c.args[0])]
    def bodies(self, kind='degraded'):
        return [(k, b) for k, b in self.r.db.execute('select id, body from outbox order by rowid') if k.startswith('poll-alert:' + kind)]
    def held(self):
        held, done = threading.Event(), threading.Event()
        def holder():
            with self.r.lock: held.set(); done.wait(600)
        th = threading.Thread(target=holder, daemon=True); th.start(); self.assertTrue(held.wait(2))
        self.addCleanup(done.set); return done, th
    def release_lock(self, done, th):
        done.set(); th.join(3); self.assertFalse(th.is_alive())
    def test_N2_1_20_rounds_degrade_warn_once_alert_once_recover(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); self.warn.reset_mock()
        done, th = self.held(); hs, took = [], []
        for i in range(20):
            clock[0] += 2; t0 = time.monotonic(); m._telegram_poll_orders(self.trading); took.append(time.monotonic() - t0); hs.append(w.health())
        n_warn = len(self.lockwarns()); al_during = self.alerts()
        self.release_lock(done, th)
        clock[0] += 2; m._telegram_poll_orders(self.trading); b1 = self.bodies(); h1 = w.health()
        for _ in range(5): clock[0] += 2; m._telegram_poll_orders(self.trading)
        b2 = self.bodies(); h2 = w.health()
        print(f'\n[N2_1 {self.name}] health r1..r4={hs[:4]}; r20={hs[-1]}; max entry {max(took)*1000:.1f} ms; lock warnings={n_warn}; '
              f'alerts while held={al_during}; after release: degraded rows={len(b1)} lock-busy-in-body={[("notice-lock-busy" in b) for _, b in b1]} '
              f'health={h1}; +5 rounds rows={len(b2)} health={h2} streak={getattr(w, "lock_skip_streak", None)}')
        self.assertEqual(hs[0], None); self.assertEqual(hs[1], None)
        for h in hs[2:]: self.assertEqual(h, ('degraded', 'notice-lock-busy'))
        self.assertLess(max(took), 0.5); self.assertEqual(n_warn, 1); self.assertEqual(al_during, [])
        self.assertEqual(len(b1), 1); self.assertIn('notice-lock-busy', b1[0][1]); self.assertIsNone(h1)
        self.assertEqual(len(b2), 1); self.assertIsNone(h2)
    def test_N2_2_two_skips_no_warning_no_alert(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); self.warn.reset_mock()
        done, th = self.held()
        for _ in range(2): m._telegram_poll_orders(self.trading)
        h = w.health(); n = len(self.lockwarns()); self.release_lock(done, th)
        m._telegram_poll_orders(self.trading)
        print(f'\n[N2_2 {self.name}] 2 skips: health={h}, lock warnings={n}; after release alerts={self.alerts()} streak={getattr(w, "lock_skip_streak", None)}')
        self.assertIsNone(h); self.assertEqual(n, 0); self.assertEqual(self.alerts(), [])
        self.assertEqual(getattr(w, 'lock_skip_streak', 0), 0)
    def test_N2_3_skip_recover_skip_again_same_bucket(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); self.warn.reset_mock(); seq = []
        for ep in range(2):
            done, th = self.held()
            for _ in range(3): m._telegram_poll_orders(self.trading)
            seq.append(('held', w.health(), len(self.lockwarns())))
            self.release_lock(done, th); m._telegram_poll_orders(self.trading)
            seq.append(('free', w.health(), len(self.bodies())))
        print(f'\n[N2_3 {self.name}] 3 skips -> 1 ok -> 3 skips -> 1 ok (same bucket): {seq}')
        self.assertEqual(seq[0][1], ('degraded', 'notice-lock-busy')); self.assertIsNone(seq[1][1])
        self.assertEqual(seq[2][1], ('degraded', 'notice-lock-busy')); self.assertIsNone(seq[3][1])
        self.assertEqual(seq[3][2], 1)   # outbox: one row per bucket (insert or ignore)
    def test_N2_4_GPT_B_flap_10x_same_bucket_warning_count(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); self.warn.reset_mock()
        for _ in range(10):
            done, th = self.held()
            for _ in range(3): m._telegram_poll_orders(self.trading)
            self.release_lock(done, th); m._telegram_poll_orders(self.trading)
        n = len(self.lockwarns()); rows = len(self.bodies())
        print(f'\n[N2_4 {self.name}] 10 x (3 lock skips + 1 ok) in ONE 30-min bucket: console lock warnings={n}, outbox degraded rows={rows}')
        self.assertTrue(n >= 1)
    def test_N2_5_GPT_B_warn_raises_swallowed_bucket_marked(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker()
        calls = []
        def boom(msg): calls.append(msg); raise RuntimeError('synthetic console failure')
        self.r.warn = boom; done, th = self.held(); raised = None
        try:
            for _ in range(6): m._telegram_poll_orders(self.trading)
        except Exception as e: raised = e
        bucket = int(wall.now // m.TG_POLL_ALERT_INTERVAL_SECONDS)
        marked = getattr(w, 'lock_warn_bucket', None); attempts = len([c for c in calls if '通知鎖' in c])
        ok = []; self.r.warn = lambda msg: ok.append(msg)
        for _ in range(5): m._telegram_poll_orders(self.trading)
        later = len([c for c in ok if '通知鎖' in c]); other = [c for c in calls if '通知鎖' not in c]
        self.release_lock(done, th)
        print(f'\n[N2_5 {self.name}] warn raises: exception escaped={raised!r}; attempts={attempts}; lock_warn_bucket={marked} (current bucket {bucket}); '
              f'warnings after warn works again (same bucket, still held)={later}; other warn calls={other}')
        self.assertIsNone(raised); self.assertEqual(attempts, 1)
    def test_N2_6_restart_generation_while_lock_busy(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); self.warn.reset_mock()
        done, th = self.held()
        for _ in range(2): clock[0] += 1; m._telegram_poll_orders(self.trading)
        self.kill(w); clock[0] += 1; m._telegram_poll_orders(self.trading)   # supervise restarts before the lock; 3rd skip
        T.wait_until(lambda: w.thread.is_alive(), 1.0)
        h_held = w.health(); st = getattr(w, 'lock_skip_streak', None); nw = len(self.lockwarns())
        self.release_lock(done, th); clock[0] += 1; m._telegram_poll_orders(self.trading)
        rows = self.bodies(); h_after = w.health()
        print(f'\n[N2_6a {self.name}] 2 skips, worker killed+restarted, 3rd skip: restarts={w.restarts} streak={st} health={h_held} warnings={nw}; '
              f'after release: rows={[(k, "notice-lock-busy" in b, ("worker-dead" in b)) for k, b in rows]} health={h_after}')
        # process-restart generation: new supervisor object -> streak starts at 0
        w.shutdown(); m._TG_POLL_WORKER = None; self.warn.reset_mock(); done, th = self.held()
        for _ in range(2): m._telegram_poll_orders(self.trading)
        w2 = self.worker(); h2 = w2.health(); n2 = len(self.lockwarns()); self.release_lock(done, th)
        print(f'[N2_6b {self.name}] new supervisor (process-restart analogue), 2 skips: streak={getattr(w2, "lock_skip_streak", None)} health={h2} warnings={n2}')
        self.assertEqual(h_held, ('degraded', 'notice-lock-busy')); self.assertEqual(nw, 1)
        self.assertIsNone(h2); self.assertEqual(n2, 0)
    def test_N2_7_GPT_C_release_round_with_disabled_health(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); self.warn.reset_mock()
        done, th = self.held()
        for at in (0, 5, 15, 35, 75, 155):
            clock[0] = 1000.0 + at; self.kill(w); m._telegram_poll_orders(self.trading)
        h_held = w.health(); self.release_lock(done, th); clock[0] += 1; m._telegram_poll_orders(self.trading)
        rows = self.alerts(); bodies = [b for k, b in self.r.db.execute('select id, body from outbox') if k.startswith('poll-alert:')]
        print(f'\n[N2_7 {self.name}] lock held 6 rounds while worker hits restart-limit: health while held={h_held}; after release keys={rows}; '
              f'any body mentions notice-lock-busy={any("notice-lock-busy" in b for b in bodies)}')
    def test_N2_8_GPT_C_existing_degraded_row_same_bucket(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker()
        self.kill(w); m._telegram_poll_orders(self.trading); T.wait_until(lambda: w.thread.is_alive(), 1.0)
        first = self.bodies()
        clock[0] += m.TG_POLL_RESTART_WINDOW_SECONDS + 1   # restart left the window; wall clock still in the same 30-min bucket
        m._telegram_poll_orders(self.trading); h0 = w.health()
        done, th = self.held()
        for _ in range(4): m._telegram_poll_orders(self.trading)
        h_held = w.health(); self.release_lock(done, th); m._telegram_poll_orders(self.trading)
        rows = self.bodies()
        print(f'\n[N2_8 {self.name}] restart alert already in bucket ({[k for k, _ in first]}), health later={h0}; lock-busy episode health={h_held}; '
              f'after release rows={[(k, "notice-lock-busy" in b) for k, b in rows]}')
    def test_N2_9_lock_never_released_24h(self):
        m = self.module; clock, wall = self.fake_clocks(); row = self.register(1)[0]; self.answer({'o1': dict(row, state='canceled')})
        m._telegram_poll_orders(self.trading); w = self.worker(); T.wait_until(lambda: w.results.qsize() >= 1, 3.0)
        self.warn.reset_mock(); done, th = self.held(); hs = set()
        for b in range(48):
            for r in range(20):
                clock[0] += 90; wall.now += 90; m._telegram_poll_orders(self.trading); hs.add(w.health())
        n = len(self.lockwarns()); al = self.alerts(); keys_held = self.keys()
        self.release_lock(done, th); m._telegram_poll_orders(self.trading)
        after1 = self.keys(); unk = [str(c.args[0]) for c in self.warn.call_args_list if '未知' in str(c.args[0]) or 'stale' in str(c.args[0])]
        self.settle(); after2 = self.keys()
        print(f'\n[N2_9 {self.name}] lock held 24h (48 buckets x 20 rounds): health set={hs}; console lock warnings={n}; poll-alert rows while held={al}; '
              f'lock_skipped={w.counts["lock_skipped"]}; outbox while held={keys_held}; first round after release keys={after1}; '
              f'stale={w.counts["stale"]} unknown={w.counts["unknown"]}; canceled:o1 only after fresh query: {("canceled:o1" not in after1) and ("canceled:o1" in after2)}')
        self.assertEqual(al, []); self.assertNotIn('canceled:o1', after1)
    # ---- GPT v1.22 A / steering 2: real console/log blocking (no Mock in the warn path) ----
    def real_warn(self):
        m = self.module
        if self.name == '多單': return lambda message: m.log(message, console=message)
        return lambda message: m.log(message, force_console=True)
    def run_three_skips(self):
        m = self.module; done, th = self.held(); took = []
        for _ in range(3):
            t0 = time.monotonic(); m._telegram_poll_orders(self.trading); took.append(time.monotonic() - t0)
        self.release_lock(done, th); return took
    def test_N2_10_GPT_A_full_stdout_pipe(self):
        import os, fcntl, sys as _s
        m = self.module; self.register(1); m._telegram_poll_orders(self.trading)
        if self.name == '多單':
            d = tempfile.mkdtemp(dir=self.tmp.name); old = m.LOG_DIR; m.LOG_DIR = __import__('pathlib').Path(d); self.addCleanup(setattr, m, 'LOG_DIR', old)
        else:
            old = m.LOG_FILE; m.LOG_FILE = __import__('pathlib').Path(self.tmp.name) / 'opt01.log'; self.addCleanup(setattr, m, 'LOG_FILE', old)
        self.r.warn = self.real_warn()
        rfd, wfd = os.pipe(); fl = fcntl.fcntl(wfd, fcntl.F_GETFL); fcntl.fcntl(wfd, fcntl.F_SETFL, fl | os.O_NONBLOCK)
        filled = 0
        try:
            while True: filled += os.write(wfd, b'x' * 4096)
        except BlockingIOError: pass
        fcntl.fcntl(wfd, fcntl.F_SETFL, fl)
        pipe_out = open(wfd, 'w', encoding='utf-8', closefd=True); saved = _s.stdout; _s.stdout = pipe_out
        N = 2.0
        def drain():
            time.sleep(N)
            while True:
                b = os.read(rfd, 65536)
                if not b: break
        dr = threading.Thread(target=drain, daemon=True); dr.start()
        try: took = self.run_three_skips()
        finally:
            _s.stdout = saved
            try: pipe_out.close()
            except Exception: pass
            dr.join(5); os.close(rfd)
        print(f'\n[N2_10 {self.name}] stdout = real OS pipe pre-filled ({filled} B) and not read for {N}s; real warn callback; per-round main-thread time: '
              + ', '.join(f'{t:.3f}s' for t in took))
        self.assertLess(took[0], 0.5); self.assertLess(took[1], 0.5)
    def test_N2_11_GPT_A_log_file_fifo_without_reader(self):
        import os
        m = self.module; self.register(1); m._telegram_poll_orders(self.trading)
        d = tempfile.mkdtemp(dir=self.tmp.name); P = __import__('pathlib').Path
        if self.name == '多單':
            old = m.LOG_DIR; m.LOG_DIR = P(d); self.addCleanup(setattr, m, 'LOG_DIR', old)
            fifo = P(d) / f'{m.PREFIX}_{m.SR.taipei_day()}.log'
        else:
            old = m.LOG_FILE; fifo = P(d) / 'opt01.log'; m.LOG_FILE = fifo; self.addCleanup(setattr, m, 'LOG_FILE', old)
        os.mkfifo(fifo); self.r.warn = self.real_warn(); N = 2.0
        import io as _io, sys as _s
        saved = _s.stdout; _s.stdout = _io.StringIO()
        def reader():
            time.sleep(N)
            with open(fifo, 'rb') as f: f.read()
        rd = threading.Thread(target=reader, daemon=True); rd.start()
        try: took = self.run_three_skips()
        finally: _s.stdout = saved
        rd.join(5)
        print(f'\n[N2_11 {self.name}] log file = FIFO with no reader for {N}s (real open/append path); per-round main-thread time: ' + ', '.join(f'{t:.3f}s' for t in took))
    def test_N2_12_GPT_A_long02_log_and_console_lock_held(self):
        m = self.module
        if self.name != '多單':
            print(f'\n[N2_12 {self.name}] OPT01 log() takes no lock (print + open/append only); see N2_10/N2_11'); return
        self.register(1); m._telegram_poll_orders(self.trading)
        d = tempfile.mkdtemp(dir=self.tmp.name); old = m.LOG_DIR; m.LOG_DIR = __import__('pathlib').Path(d); self.addCleanup(setattr, m, 'LOG_DIR', old)
        import io as _io, sys as _s
        self.r.warn = self.real_warn(); out = {}
        for lname in ('_log_lock', '_console_lock'):
            lk = getattr(m, lname); N = 2.0; got = threading.Event()
            def holder():
                with lk: got.set(); time.sleep(N)
            h = threading.Thread(target=holder, daemon=True); h.start(); got.wait(2)
            saved = _s.stdout; _s.stdout = _io.StringIO()
            try:
                w = self.worker(); w.lock_skip_streak, w.lock_warn_bucket = 0, None
                out[lname] = self.run_three_skips()
            finally: _s.stdout = saved
            h.join(5)
        print(f'\n[N2_12 {self.name}] another thread holds Long02 lock 2.0s; per-round main-thread time: ' +
              '; '.join(f'{k}: ' + ', '.join(f'{t:.3f}s' for t in v) for k, v in out.items()))


    # ======================= v4: C7 (131845af) =======================
    def con(self):
        w = self.worker(); return getattr(w, 'console', None) if w is not None else None
    def settle_console(self, timeout=5.0):
        c = self.con()
        if c is not None: T.wait_until(lambda: c.done_seq >= c.seq, timeout)
    def con_threads(self):
        return [t for t in threading.enumerate() if t.name.startswith('telegram-console-') and t.is_alive()]
    def busy_bodies(self):
        return [(k, b) for k, b in self.r.db.execute('select id, body from outbox order by rowid') if 'notice-lock-busy' in b]
    def stuck_pipe_stdout(self):
        """stdout = a real OS pipe pre-filled to capacity; returns (rfd, pipe_out, saved_stdout)."""
        import os, fcntl, sys as _s
        rfd, wfd = os.pipe(); fl = fcntl.fcntl(wfd, fcntl.F_GETFL); fcntl.fcntl(wfd, fcntl.F_SETFL, fl | os.O_NONBLOCK)
        try:
            while True: os.write(wfd, b'x' * 4096)
        except BlockingIOError: pass
        fcntl.fcntl(wfd, fcntl.F_SETFL, fl)
        pipe_out = open(wfd, 'w', encoding='utf-8', closefd=True); saved = _s.stdout; _s.stdout = pipe_out
        return rfd, pipe_out, saved
    def use_tmp_log(self):
        m = self.module; P = __import__('pathlib').Path
        if self.name == '多單':
            d = tempfile.mkdtemp(dir=self.tmp.name); old = m.LOG_DIR; m.LOG_DIR = P(d); self.addCleanup(setattr, m, 'LOG_DIR', old)
        else:
            old = m.LOG_FILE; m.LOG_FILE = P(self.tmp.name) / 'opt01_v4.log'; self.addCleanup(setattr, m, 'LOG_FILE', old)
    # ---- F1 (GPT A): lock-miss console warning must not block the main round; real slow paths, no Mock ----
    def test_V4_F1a_real_full_stdout_pipe_main_round_bounded(self):
        import os, sys as _s
        m = self.module; self.register(1); m._telegram_poll_orders(self.trading); self.use_tmp_log()
        self.r.warn = self.real_warn(); N = 2.0
        rfd, pipe_out, saved = self.stuck_pipe_stdout(); got = bytearray()
        def drain():
            time.sleep(N)
            while True:
                b = os.read(rfd, 65536)
                if not b: break
                got.extend(b)
        dr = threading.Thread(target=drain, daemon=True); dr.start(); took = []
        done, th = self.held()
        try:
            for _ in range(6):
                t0 = time.monotonic(); m._telegram_poll_orders(self.trading); took.append(time.monotonic() - t0)
            self.release_lock(done, th)
            c = self.con(); shown = None
            if c is not None: shown = T.wait_until(lambda: c.output_ok >= 1, N + 5)
        finally:
            _s.stdout = saved
            try: pipe_out.close()
            except Exception: pass
            dr.join(N + 5); os.close(rfd)
        st = self.worker().stats() if hasattr(self.worker(), 'stats') else None
        print(f'\n[V4_F1a {self.name}] stdout = real pipe full, unread {N}s; per-round main time: ' + ', '.join(f'{t:.3f}s' for t in took)
              + f'; warning reached pipe={"notice-lock-busy".encode() in bytes(got)}; console stats={ {k: v for k, v in (st or {}).items() if k.startswith("console_")} }')
        self.assertLess(max(took), 0.5); self.assertTrue(shown); self.assertIn('notice-lock-busy'.encode(), bytes(got))
    def test_V4_F1b_log_file_fifo_without_reader_main_round_bounded(self):
        import os, io as _io, sys as _s
        m = self.module; self.register(1); m._telegram_poll_orders(self.trading)
        d = tempfile.mkdtemp(dir=self.tmp.name); P = __import__('pathlib').Path
        if self.name == '多單':
            old = m.LOG_DIR; m.LOG_DIR = P(d); self.addCleanup(setattr, m, 'LOG_DIR', old); fifo = P(d) / f'{m.PREFIX}_{m.SR.taipei_day()}.log'
        else:
            old = m.LOG_FILE; fifo = P(d) / 'opt01.log'; m.LOG_FILE = fifo; self.addCleanup(setattr, m, 'LOG_FILE', old)
        os.mkfifo(fifo); self.r.warn = self.real_warn(); N = 2.0; got = bytearray()
        saved = _s.stdout; _s.stdout = _io.StringIO()
        def reader():
            time.sleep(N)
            with open(fifo, 'rb') as f: got.extend(f.read())
        rd = threading.Thread(target=reader, daemon=True); rd.start(); took = []
        try:
            done, th = self.held()
            for _ in range(6):
                t0 = time.monotonic(); m._telegram_poll_orders(self.trading); took.append(time.monotonic() - t0)
            self.release_lock(done, th); self.settle_console(N + 5)
        finally:
            _s.stdout = saved
        rd.join(N + 5)
        print(f'\n[V4_F1b {self.name}] log file = FIFO, no reader for {N}s; per-round main time: ' + ', '.join(f'{t:.3f}s' for t in took)
              + f'; warning reached FIFO={"notice-lock-busy".encode() in bytes(got)}')
        self.assertLess(max(took), 0.5); self.assertIn('notice-lock-busy'.encode(), bytes(got))
    def test_V4_F1c_long02_log_and_console_lock_held_main_round_bounded(self):
        import io as _io, sys as _s
        m = self.module
        if self.name != '多單': self.skipTest('OPT01 log() takes no lock; covered by V4_F1a/V4_F1b')
        self.register(1); m._telegram_poll_orders(self.trading); self.use_tmp_log(); self.r.warn = self.real_warn(); out = {}
        for lname in ('_log_lock', '_console_lock'):
            if self.worker() is not None and hasattr(self.worker(), 'shutdown'):
                self.worker().shutdown(); m._TG_POLL_WORKER = None; m._telegram_poll_orders(self.trading)   # fresh dedup state per lock
            lk = getattr(m, lname); N = 2.0; got, free = threading.Event(), threading.Event()
            def holder():
                with lk: got.set(); free.wait(N)
            h = threading.Thread(target=holder, daemon=True); h.start(); self.assertTrue(got.wait(2))
            m._console_last.clear()   # Long02 console_update() de-duplicates identical text per key across tests (see V4_OBS_long02)
            saved = _s.stdout; _s.stdout = _io.StringIO()
            try:
                done, th = self.held(); took = []
                for _ in range(6):
                    t0 = time.monotonic(); m._telegram_poll_orders(self.trading); took.append(time.monotonic() - t0)
                self.release_lock(done, th); h.join(N + 3); self.settle_console(5)
                shown = 'notice-lock-busy' in _s.stdout.getvalue()
            finally: _s.stdout = saved
            out[lname] = (took, shown)
        print(f'\n[V4_F1c {self.name}] another thread holds Long02 lock {N}s; per-round main time: ' +
              '; '.join(f'{k}: ' + ', '.join(f'{t:.3f}s' for t in v[0]) + f' shown_after={v[1]}' for k, v in out.items()))
        for k, (took, shown) in out.items(): self.assertLess(max(took), 0.5, k); self.assertTrue(shown, k)
    # ---- F2 (GPT B1): one console warning per fixed bucket, across lock wins ----
    def test_V4_F2_flap_10x_same_bucket_one_warning_then_one_per_new_bucket(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); self.warn.reset_mock()
        for _ in range(10):
            done, th = self.held()
            for _ in range(3): m._telegram_poll_orders(self.trading)
            self.settle_console(); self.release_lock(done, th); m._telegram_poll_orders(self.trading)
        n1 = len(self.lockwarns())
        wall.now += 1800
        for _ in range(3):
            done, th = self.held()
            for _ in range(3): m._telegram_poll_orders(self.trading)
            self.settle_console(); self.release_lock(done, th); m._telegram_poll_orders(self.trading)
        n2 = len(self.lockwarns())
        print(f'\n[V4_F2 {self.name}] 10 x (3 skips + 1 win) in one bucket: console warnings={n1}; +3 episodes in next bucket: total={n2}')
        self.assertEqual(n1, 1); self.assertEqual(n2, 2)
    # ---- F3 (GPT B2): failed output not counted as shown; bounded retry; failures counted ----
    def test_V4_F3a_always_failing_output_bounded_retries_counted(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); calls = []
        def boom(msg): calls.append(msg); raise OSError('synthetic console failure')
        self.r.warn = boom; done, th = self.held(); raised = None
        try:
            for _ in range(20): m._telegram_poll_orders(self.trading); self.settle_console()
        except Exception as e: raised = e
        n_same = len([c for c in calls if '通知鎖' in c])
        wall.now += 1800
        for _ in range(5): m._telegram_poll_orders(self.trading); self.settle_console()
        n_next = len([c for c in calls if '通知鎖' in c]) - n_same
        self.release_lock(done, th)
        st = w.stats() if hasattr(w, 'stats') else {}
        print(f'\n[V4_F3a {self.name}] output always raises: escaped={raised!r}; attempts in bucket={n_same}; next bucket attempts={n_next}; '
              f'output_failed={st.get("console_output_failed")} output_ok={st.get("console_output_ok")} sent_bucket={st.get("console_sent_bucket")}')
        self.assertIsNone(raised); self.assertEqual(n_same, getattr(m, 'TG_POLL_CONSOLE_ATTEMPTS', -1)); self.assertEqual(n_next, n_same)
        self.assertEqual(st.get('console_output_failed'), 2 * n_same); self.assertEqual(st.get('console_output_ok'), 0)
    def test_V4_F3b_fail_once_then_shown_once(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); calls = []
        def flaky(msg):
            calls.append(msg)
            if len(calls) == 1: raise OSError('synthetic console failure')
        self.r.warn = flaky; done, th = self.held()
        for _ in range(10): m._telegram_poll_orders(self.trading); self.settle_console()
        self.release_lock(done, th)
        st = w.stats() if hasattr(w, 'stats') else {}
        print(f'\n[V4_F3b {self.name}] fail once then ok: calls={len(calls)} failed={st.get("console_output_failed")} ok={st.get("console_output_ok")}')
        self.assertEqual(len(calls), 2); self.assertEqual((st.get('console_output_failed'), st.get('console_output_ok')), (1, 1))
    # ---- F4 / extra check d (GPT C): busy summary survives restart, disabled, same-bucket degraded key ----
    def test_V4_F4a_restart_precedence_busy_summary_written(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker()
        done, th = self.held()
        for _ in range(2): clock[0] += 1; m._telegram_poll_orders(self.trading)
        self.kill(w); clock[0] += 1; m._telegram_poll_orders(self.trading); T.wait_until(lambda: w.thread.is_alive(), 1.0)
        for _ in range(2): clock[0] += 1; m._telegram_poll_orders(self.trading)
        self.release_lock(done, th); clock[0] += 1; m._telegram_poll_orders(self.trading)
        rows = [(k, 'notice-lock-busy' in b, 'worker-dead' in b) for k, b in self.r.db.execute('select id, body from outbox') if k.startswith('poll-alert:')]
        bb = self.busy_bodies()
        print(f'\n[V4_F4a {self.name}] lock busy 5 rounds + worker restart: rows={rows}; busy body={bb[0][1][:160] if bb else None!r}')
        self.assertTrue(bb); self.assertTrue(any(r[2] for r in rows)); self.assertIn('共 5 輪', bb[0][1]); self.assertIn('1 段', bb[0][1])
    def test_V4_F4b_disabled_precedence_busy_summary_written(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker()
        done, th = self.held()
        for at in (0, 5, 15, 35, 75, 155):
            clock[0] = 1000.0 + at; self.kill(w); m._telegram_poll_orders(self.trading)
        h_held = w.health(); self.release_lock(done, th); clock[0] += 1; m._telegram_poll_orders(self.trading)
        keys = self.alerts(); bb = self.busy_bodies()
        print(f'\n[V4_F4b {self.name}] lock held 6 rounds while hitting restart-limit: health while held={h_held}; keys after release={keys}; busy rows={[k for k, _ in bb]}')
        self.assertEqual(h_held[0], 'disabled'); self.assertTrue(any(k.startswith('poll-alert:disabled:') for k in keys)); self.assertTrue(bb)
    def test_V4_F4c_same_bucket_degraded_row_busy_summary_written(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker()
        self.kill(w); m._telegram_poll_orders(self.trading); T.wait_until(lambda: w.thread.is_alive(), 1.0)
        first = self.alerts('degraded:')
        clock[0] += m.TG_POLL_RESTART_WINDOW_SECONDS + 1; m._telegram_poll_orders(self.trading); h0 = w.health()
        done, th = self.held()
        for _ in range(4): m._telegram_poll_orders(self.trading)
        self.release_lock(done, th); m._telegram_poll_orders(self.trading)
        bb = self.busy_bodies()
        print(f'\n[V4_F4c {self.name}] existing same-bucket keys={first}; health before episode={h0}; busy rows after release={[k for k, _ in bb]}')
        self.assertEqual(len(first), 1); self.assertIsNone(h0); self.assertEqual(len(bb), 1)
    def test_V4_F4d_summary_bounded_over_1000_episodes(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker()
        done, th = self.held()
        for _ in range(3): m._telegram_poll_orders(self.trading)
        self.release_lock(done, th); m._telegram_poll_orders(self.trading)       # 1st summary row written in this bucket
        sizes = []
        for ep in range(1000):                                                   # same bucket: summary stays pending
            w.lock_skip_streak = 0
            for _ in range(3): w.note_lock_skip(wall.now) if hasattr(w, 'note_lock_skip') else None
            w.lock_skip_streak = 0
            sizes.append(len(getattr(w, 'lock_busy', None) or {}))
        pend = dict(w.lock_busy) if getattr(w, 'lock_busy', None) else None
        m._telegram_poll_orders(self.trading); rows_same = len(self.busy_bodies())
        wall.now += 1800; m._telegram_poll_orders(self.trading); bb = self.busy_bodies()
        print(f'\n[V4_F4d {self.name}] 1000 more episodes in the same bucket: summary dict sizes={set(sizes)} pending={pend}; '
              f'rows same bucket={rows_same}; next bucket rows={len(bb)} body len={len(bb[-1][1]) if bb else None}; deferred={w.counts.get("lock_summary_deferred")}')
        self.assertEqual(set(sizes), {5}); self.assertEqual(pend['episodes'], 1000); self.assertEqual(pend['skips'], 3000)
        self.assertEqual(rows_same, 1); self.assertEqual(len(bb), 2); self.assertIn('1000 段', bb[-1][1]); self.assertIsNone(w.lock_busy)
    # ---- extra check a: console thread count across generations and supervisors ----
    def test_V4_A_console_thread_count_generations_and_supervisors(self):
        m = self.module; clock, wall = self.fake_clocks(); m.TG_POLL_MAX_RESTARTS = 50; self.register(1)
        base = len(self.con_threads()); m._telegram_poll_orders(self.trading); w = self.worker()
        n0 = len(self.con_threads())
        for i in range(6):
            clock[0] += 400; self.kill(w); m._telegram_poll_orders(self.trading); T.wait_until(lambda: w.thread.is_alive(), 1.0)
        n_gen = len(self.con_threads()); restarts = w.restarts
        swaps = []
        for i in range(3):
            w.shutdown(); m._TG_POLL_WORKER = None; m._telegram_poll_orders(self.trading); w = self.worker()
            T.wait_until(lambda: len(self.con_threads()) == base + 1, 2.0); swaps.append(len(self.con_threads()))
        # supervisor dropped WITHOUT shutdown (the scripts never do this; atexit shutdown only) -> measured, not asserted
        orphan = w; m._TG_POLL_WORKER = None; m._telegram_poll_orders(self.trading); no_shutdown = len(self.con_threads())
        print(f'\n[V4_A {self.name}] console threads: before={base}; first supervisor={n0}; after {restarts} worker generations={n_gen}; '
              f'after each shutdown+new supervisor={swaps}; supervisor replaced without shutdown={no_shutdown} (orphan consumers={no_shutdown - base - 1})')
        try: orphan.shutdown()
        except RuntimeError: pass
        self.assertEqual(n0, base + 1); self.assertEqual(n_gen, base + 1); self.assertEqual(restarts, 6); self.assertEqual(swaps, [base + 1] * 3)
    # ---- GPT v1.23 #2: close() while the queue is full (consumer stuck on a real full stdout pipe) ----
    def test_V4_G2_REPRO_close_with_full_queue_drops_sentinel_consumer_never_exits(self):
        """PASS = the defect is REPRODUCED (sentinel dropped, consumer still alive after a bounded join, no counter)."""
        import os, sys as _s
        m = self.module; clock, wall = self.fake_clocks(); self.register(1); self.use_tmp_log()
        base = len(self.con_threads()); m._telegram_poll_orders(self.trading); w = self.worker(); c = self.con()
        if c is None: self.fail('feature absent in this commit: console consumer')
        self.r.warn = self.real_warn(); rfd, pipe_out, saved = self.stuck_pipe_stdout(); done, th = self.held()
        unstuck = threading.Event()
        def drain():
            unstuck.wait(10)
            while True:
                bts = os.read(rfd, 65536)
                if not bts: break
        dr = threading.Thread(target=drain, daemon=True); dr.start()
        try:
            for b in range(8):
                for _ in range(3): m._telegram_poll_orders(self.trading)
                wall.now += 1800
            q_before = c.queue.qsize(); st0 = w.stats()
            w.shutdown(); sentinel_queued = any(x is None for x in list(c.queue.queue))
            st1 = w.stats()
        finally:
            self.release_lock(done, th); unstuck.set()
            T.wait_until(lambda: c.done_seq >= c.seq and c.queue.qsize() == 0, 5.0)
            c.thread.join(2.0); alive = c.thread.is_alive()
            _s.stdout = saved
            try: pipe_out.close()
            except Exception: pass
            dr.join(3); os.close(rfd)
        new_keys = sorted(set(st1) - set(st0)) + [k for k in st1 if 'close' in k or 'sentinel' in k]
        print(f'\n[V4_G2 {self.name}] consumer stuck, queue {q_before}/{m.TG_POLL_CONSOLE_QUEUE_MAX} at shutdown; sentinel queued={sentinel_queued}; '
              f'after unstick: queue drained={c.queue.qsize() == 0} output_ok={c.output_ok}; join(2.0) -> alive={alive} (daemon={c.thread.daemon}); '
              f'close-failure counter in stats={new_keys or "none"}; console threads alive now={len(self.con_threads()) - base}')
        if alive:   # free the orphan so later tests are unaffected
            c.queue.put(None, timeout=1); c.thread.join(2)
        self.assertEqual(q_before, m.TG_POLL_CONSOLE_QUEUE_MAX); self.assertFalse(sentinel_queued); self.assertTrue(alive); self.assertEqual(new_keys, [])
    # ---- extra check b: consumer itself stuck; main bounded; drops visible where? ----
    def test_V4_B_consumer_stuck_main_bounded_drops_counted(self):
        import os, sys as _s
        m = self.module; clock, wall = self.fake_clocks(); self.register(1); self.use_tmp_log()
        m._telegram_poll_orders(self.trading); w = self.worker()
        self.r.warn = self.real_warn(); N = 3.0; rfd, pipe_out, saved = self.stuck_pipe_stdout(); took = []; hs = set()
        unstuck = threading.Event()
        def drain():
            unstuck.wait(N)                            # stdout stays stuck for N s (or until the loop is done on C7)
            while True:
                bts = os.read(rfd, 65536)
                if not bts: break
        dr = threading.Thread(target=drain, daemon=True); dr.start()
        done, th = self.held()
        try:
            for b in range(10):                       # 10 buckets x 4 rounds while the consumer is stuck on stdout
                for _ in range(4):
                    t0 = time.monotonic(); m._telegram_poll_orders(self.trading); took.append(time.monotonic() - t0); hs.add(w.health())
                wall.now += 1800
            st_stuck = w.stats() if hasattr(w, 'stats') else {}
            unstuck.set(); self.settle_console(N + 5)
            st_after = w.stats() if hasattr(w, 'stats') else {}
        finally:
            unstuck.set(); _s.stdout = saved
            try: pipe_out.close()
            except Exception: pass
            dr.join(5); self.release_lock(done, th); os.close(rfd)
        cs = lambda st: {k[8:]: v for k, v in st.items() if k.startswith('console_')}
        print(f'\n[V4_B {self.name}] consumer stuck on full stdout pipe for 40 rounds/10 buckets: max main round={max(took):.3f}s; health set={hs}; '
              f'stats while stuck={cs(st_stuck)}; after unstick={cs(st_after)}')
        self.assertLess(max(took), 0.5)
        self.assertGreaterEqual(st_stuck.get('console_dropped_full', -1), 1)
        self.assertEqual(hs - {None}, {('degraded', 'notice-lock-busy')})
    # ---- extra check c: lock never released for 24 h (fake clock) ----
    def test_V4_C_lock_held_24h_health_console_per_bucket_summary_after(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); self.warn.reset_mock(); hs = []; per_bucket = []
        t_start = wall.now; done, th = self.held()
        for b in range(48):
            before = len(self.lockwarns())
            for r in range(20):
                clock[0] += 90; wall.now += 90; m._telegram_poll_orders(self.trading); hs.append(w.health())
            self.settle_console(); per_bucket.append(len(self.lockwarns()) - before)
        rows_held = self.alerts(); n_warn = len(self.lockwarns())
        self.release_lock(done, th); clock[0] += 90; wall.now += 90; m._telegram_poll_orders(self.trading)
        bb = self.busy_bodies(); h_after = w.health()
        print(f'\n[V4_C {self.name}] 24h held (960 rounds): health r1,r2={hs[:2]} r3..r960 set={set(hs[2:])}; console warnings total={n_warn}, max per 20-round '
              f'batch={max(per_bucket)}; poll-alert rows while held={len(rows_held)} (known limit); after release busy rows={len(bb)}; health={h_after}; '
              f'body={bb[0][1] if bb else None!r}')
        self.assertEqual(hs[:2], [None, None]); self.assertEqual(set(hs[2:]), {('degraded', 'notice-lock-busy')})
        self.assertLessEqual(max(per_bucket), 2)            # 20 rounds x 90 s = 1800 s can straddle two fixed buckets
        self.assertLessEqual(n_warn, 49); self.assertEqual(rows_held, [])
        self.assertEqual(len(bb), 1); self.assertIn('1 段', bb[0][1]); self.assertIn('共 960 輪', bb[0][1]); self.assertIn('最長連續 960 輪', bb[0][1])
        self.assertIsNone(h_after)
    # ---- v3 N2_1/N2_6 re-expressed for the asynchronous console (v3 methods kept unchanged above) ----
    def test_V4_N2_1s_20_rounds_with_console_settle(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); self.warn.reset_mock()
        done, th = self.held(); hs = []
        for i in range(20): clock[0] += 2; m._telegram_poll_orders(self.trading); hs.append(w.health())
        self.settle_console(); n_warn = len(self.lockwarns()); al_during = self.alerts()
        self.release_lock(done, th); clock[0] += 2; m._telegram_poll_orders(self.trading); bb = self.busy_bodies(); h1 = w.health()
        print(f'\n[V4_N2_1s {self.name}] 20 held rounds: r1,r2={hs[:2]} r3..={set(hs[2:])}; warnings={n_warn}; rows while held={al_during}; after release busy rows={len(bb)} health={h1}')
        self.assertEqual(hs[:2], [None, None]); self.assertEqual(set(hs[2:]), {('degraded', 'notice-lock-busy')})
        self.assertEqual(n_warn, 1); self.assertEqual(al_during, []); self.assertEqual(len(bb), 1); self.assertIsNone(h1)

    # ---- GPT v1.23 #1: scope of attempts / first_ts / sub-threshold episodes ----
    def test_V4_G1a_attempts_are_a_per_bucket_total_across_episodes(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); calls = []
        def boom(msg): calls.append(msg); raise OSError('synthetic console failure')
        self.r.warn = boom
        for ep in range(5):                                   # 5 separate busy episodes in ONE bucket, output always fails
            done, th = self.held()
            for _ in range(4): m._telegram_poll_orders(self.trading); self.settle_console()
            self.release_lock(done, th); m._telegram_poll_orders(self.trading)
        n = len([c for c in calls if '通知鎖' in c]); st = w.stats() if hasattr(w, 'stats') else {}
        print(f'\n[V4_G1a {self.name}] 5 episodes x 4 skips in one bucket, output always raises: attempts={n} '
              f'(TG_POLL_CONSOLE_ATTEMPTS={getattr(m, "TG_POLL_CONSOLE_ATTEMPTS", None)}); output_failed={st.get("console_output_failed")}')
        self.assertEqual(n, getattr(m, 'TG_POLL_CONSOLE_ATTEMPTS', -1)); self.assertEqual(st.get('console_output_failed'), n)
    def test_V4_G1b_first_ts_starts_at_threshold_round(self):
        """Measured fact: the summary's first time is the 3rd skipped round, while skips counts all 3."""
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); t = []
        done, th = self.held()
        for i in range(5): wall.now += 60; t.append(wall.now); m._telegram_poll_orders(self.trading)
        pend = dict(w.lock_busy) if getattr(w, 'lock_busy', None) else None
        self.release_lock(done, th); m._telegram_poll_orders(self.trading)
        print(f'\n[V4_G1b {self.name}] skips at wall +60..+300 s: first_ts offset={None if not pend else pend["first_ts"] - t[0]} s '
              f'(1st skip=0, 3rd skip=120); last_ts offset={None if not pend else pend["last_ts"] - t[0]}; skips={None if not pend else pend["skips"]}')
        self.assertEqual(pend['first_ts'], t[2]); self.assertEqual(pend['last_ts'], t[4]); self.assertEqual(pend['skips'], 5)
    def test_V4_G1c_sub_threshold_episodes_not_in_summary(self):
        """Measured fact: episodes of 1-2 skips are counted in counts['lock_skipped'] only; no summary, no health, no console."""
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); self.warn.reset_mock(); hs = set()
        for ep in range(10):
            done, th = self.held()
            for _ in range(2): m._telegram_poll_orders(self.trading); hs.add(w.health())
            self.release_lock(done, th); m._telegram_poll_orders(self.trading)
        self.settle_console()
        print(f'\n[V4_G1c {self.name}] 10 x (2 skips + 1 win): lock_skipped={w.counts["lock_skipped"]}; lock_busy={getattr(w, "lock_busy", "n/a")}; '
              f'health set={hs}; console warnings={len(self.lockwarns())}; busy rows={len(self.busy_bodies())}')
        self.assertEqual(w.counts['lock_skipped'], 20); self.assertIsNone(getattr(w, 'lock_busy', None)); self.assertEqual(hs, {None})
        self.assertEqual(len(self.lockwarns()), 0); self.assertEqual(self.busy_bodies(), [])
    # ---- v3 N2_5 / N2_6 re-expressed with a bounded wait on the console completion signal ----
    def test_V4_N2_5s_warn_raises_settled(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); calls = []
        def boom(msg): calls.append(msg); raise RuntimeError('synthetic console failure')
        self.r.warn = boom; done, th = self.held(); raised = None
        try:
            for _ in range(6): m._telegram_poll_orders(self.trading); self.settle_console()
        except Exception as e: raised = e
        attempts = len([c for c in calls if '通知鎖' in c]); ok = []; self.r.warn = lambda msg: ok.append(msg)
        for _ in range(5): m._telegram_poll_orders(self.trading); self.settle_console()
        self.release_lock(done, th)
        print(f'\n[V4_N2_5s {self.name}] warn raises (settled): escaped={raised!r}; attempts={attempts}; later shown in same bucket={len(ok)}')
        self.assertIsNone(raised); self.assertEqual(attempts, getattr(m, 'TG_POLL_CONSOLE_ATTEMPTS', -1)); self.assertEqual(len(ok), 0)
    def test_V4_N2_6s_restart_generation_while_lock_busy_settled(self):
        m = self.module; clock, wall = self.fake_clocks(); self.register(1)
        m._telegram_poll_orders(self.trading); w = self.worker(); self.warn.reset_mock()
        done, th = self.held()
        for _ in range(2): clock[0] += 1; m._telegram_poll_orders(self.trading)
        self.kill(w); clock[0] += 1; m._telegram_poll_orders(self.trading); T.wait_until(lambda: w.thread.is_alive(), 1.0)
        self.settle_console(); h_held = w.health(); nw = len(self.lockwarns()); self.release_lock(done, th)
        w.shutdown(); m._TG_POLL_WORKER = None; self.warn.reset_mock(); done, th = self.held()
        for _ in range(2): m._telegram_poll_orders(self.trading)
        w2 = self.worker(); self.settle_console(); h2 = w2.health(); n2 = len(self.lockwarns()); self.release_lock(done, th)
        print(f'\n[V4_N2_6s {self.name}] 2 skips + restart + 3rd skip: health={h_held} warnings={nw}; new supervisor 2 skips: health={h2} warnings={n2}')
        self.assertEqual(h_held, ('degraded', 'notice-lock-busy')); self.assertEqual(nw, 1); self.assertIsNone(h2); self.assertEqual(n2, 0)

    def test_V4_OBS_long02_console_dedup_counts_as_shown(self):
        """Measured fact (Long02 only): console_update() suppresses a text identical to the last one under key 'cycle';
        the C7 consumer still counts it as output_ok / sent_bucket (shown)."""
        import io as _io, sys as _s
        m = self.module
        if self.name != '多單': self.skipTest('Long02-only console_update() de-dup')
        clock, wall = self.fake_clocks(); self.register(1); m._telegram_poll_orders(self.trading); self.use_tmp_log()
        self.r.warn = self.real_warn(); m._console_last.clear(); saved = _s.stdout; buf = _s.stdout = _io.StringIO(); printed = []
        try:
            for b in range(3):                        # one 3-skip episode per bucket -> identical warning text each time
                done, th = self.held()
                for _ in range(3): m._telegram_poll_orders(self.trading)
                self.settle_console(); printed.append(buf.getvalue().count('notice-lock-busy'))
                self.release_lock(done, th); m._telegram_poll_orders(self.trading); wall.now += 1800
        finally: _s.stdout = saved
        st = self.worker().stats() if hasattr(self.worker(), 'stats') else {}
        print(f'\n[V4_OBS_long02 {self.name}] 3 episodes of 3 skips, one per bucket (nothing else printed): lines on stdout after each bucket={printed}; '
              f'console_output_ok={st.get("console_output_ok")}')

class DShort(D, T.ShortBase, unittest.TestCase): pass
class DLong(D, T.LongBase, unittest.TestCase): pass
if __name__ == '__main__':
    unittest.main()
