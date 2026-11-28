# 策略組自測：v1.3.4 相同例外／相同摘要的主控台去重（合成、離線、資訊性）。
# 不停改 halt 行為：失敗仍寫入 log、--check 仍回傳 2、迴圈模式仍會再呼叫下一輪。
import datetime, io, sys, tempfile, unittest
from pathlib import Path
from contextlib import redirect_stdout
from unittest.mock import patch

import importlib.util
spec = importlib.util.spec_from_file_location('opt01_notify', Path(__file__).with_name('OPT01_Short.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

HALT = "本輪執行異常，已停止後續開單；請查看 opt01_live.log。"
STOP = "已停止程式；交易所既有委託及保護單保留。"

class Notify(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup)
        m.STATE_FILE = Path(self.t.name)/'state.json'
        m.LOG_FILE = Path(self.t.name)/'test.log'
        m.LOCK_FILE = Path(self.t.name)/'lock'
        m.CONSOLE_VERBOSE = False
        m._STATE_READ_ONLY = False
        self.sleep = patch.object(m.time, 'sleep', lambda *_: None)
        self.sleep.start(); self.addCleanup(self.sleep.stop)
        self.creds = patch.object(m, 'load_config_credentials', return_value=('TESTKEY','TESTSEC','TESTPHRASE'))
        self.creds.start(); self.addCleanup(self.creds.stop)

    def run_main(self, side_effect):
        buf = io.StringIO()
        with patch.object(m, 'run_cycle', side_effect=side_effect), redirect_stdout(buf):
            code = m.main(['--live'])
        console = buf.getvalue()
        log = m.LOG_FILE.read_text(encoding='utf-8') if m.LOG_FILE.exists() else ''
        return code, console, log

    def test_info_repeated_identical_exception_console_once(self):
        # 相同例外連續兩輪：主控台只顯示一次停開提示；log 仍每輪都寫
        seq = [RuntimeError('same-err'), RuntimeError('same-err'), KeyboardInterrupt()]
        code, console, log = self.run_main(seq)
        self.assertEqual(code, 0)
        self.assertEqual(console.count(HALT), 1, console)
        self.assertEqual(log.count(HALT), 2, log)
        self.assertEqual(log.count('本輪失敗，未開後續新單：RuntimeError: same-err'), 2)
        self.assertIn(STOP, console)

    def test_info_different_exception_shows_again(self):
        seq = [RuntimeError('err-a'), RuntimeError('err-b'), KeyboardInterrupt()]
        code, console, log = self.run_main(seq)
        self.assertEqual(code, 0)
        self.assertEqual(console.count(HALT), 2, console)
        self.assertEqual(log.count(HALT), 2)

    def test_check_mode_exception_still_returns_2_and_runs_once(self):
        calls = []
        def boom(*a, **k):
            calls.append(1)
            raise RuntimeError('boom')
        buf = io.StringIO()
        with patch.object(m, 'run_cycle', side_effect=boom), redirect_stdout(buf):
            code = m.main(['--check'])
        self.assertEqual(code, 2)
        self.assertEqual(len(calls), 1)
        self.assertEqual(buf.getvalue().count(HALT), 1)
        self.assertIn(HALT, m.LOG_FILE.read_text(encoding='utf-8'))

    def test_loop_still_invokes_next_cycle_after_exception(self):
        # 去重只影響主控台；例外後下一輪仍會再跑 run_cycle（與 1.3.3 相同）
        calls = []
        def seq(*a, **k):
            calls.append(1)
            if len(calls) <= 2:
                raise RuntimeError('same-err')
            raise KeyboardInterrupt()
        buf = io.StringIO()
        with patch.object(m, 'run_cycle', side_effect=seq), redirect_stdout(buf):
            self.assertEqual(m.main(['--live']), 0)
        self.assertEqual(len(calls), 3)

    def test_info_identical_cycle_summary_console_once(self):
        same = {'status': 'WAIT_NEXT_BAR', 'placed': 0, 'placed_clords': [],
                'protection': {'verified': [], 'unverified': [], 'halt': False}}
        seq = [same, same, KeyboardInterrupt()]
        code, console, log = self.run_main(seq)
        self.assertEqual(code, 0)
        # 啟動列 1 次；相同摘要只顯示 1 次；停止列 1 次
        summaries = [ln for ln in console.splitlines() if 'OPT01 空單啟動' not in ln and STOP not in ln]
        # format_cycle_summary 至少會有一行狀態
        body = '\n'.join(summaries)
        first = m.format_cycle_summary(same, dry_run=False)
        self.assertEqual(console.count(first.splitlines()[0]), 1, console)
        self.assertGreaterEqual(log.count(first.splitlines()[0]), 2)

    def test_info_changed_status_shows_again(self):
        a = {'status': 'WAIT_NEXT_BAR', 'placed': 0, 'placed_clords': [],
             'protection': {'verified': [], 'unverified': [], 'halt': False}}
        b = {'status': 'HALT_PNL_UNKNOWN', 'placed': 0, 'placed_clords': [],
             'protection': {'verified': [], 'unverified': [], 'halt': False},
             'daily_pnl': {'ok': False, 'error': 'cross_day_baseline_missing'}}
        code, console, log = self.run_main([a, b, KeyboardInterrupt()])
        self.assertEqual(code, 0)
        sa = m.format_cycle_summary(a, dry_run=False)
        sb = m.format_cycle_summary(b, dry_run=False)
        self.assertNotEqual(sa, sb)
        self.assertIn(sa.splitlines()[0], console)
        self.assertIn(sb.splitlines()[0], console)

    def _persistent(self, status, extra=None):
        r = {'status': status, 'placed': 0, 'placed_clords': [],
             'protection': {'verified': [], 'unverified': [], 'halt': False}}
        if extra:
            r.update(extra)
        return r

    def test_info_persistent_daily_loss_halt_console_once_until_change(self):
        r = self._persistent('HALT_DAILY_LOSS', {'daily_pnl': {'ok': True, 'pnl': -600.0}})
        phrase = '今日虧損已達上限'
        code, console, log = self.run_main([r, r, KeyboardInterrupt()])
        self.assertEqual(code, 0)
        self.assertIn(phrase, m.format_cycle_summary(r, dry_run=False))
        self.assertEqual(console.count(phrase), 1, console)
        self.assertGreaterEqual(log.count(phrase), 2)

    def test_info_persistent_bill_reconcile_pause_console_once(self):
        r = self._persistent('HALT_PNL_UNKNOWN', {
            'daily_pnl': {'ok': False, 'error': 'cross_day_baseline_missing',
                          'recovery': {'ok': False, 'reason': 'bill_time_unverified'}}})
        phrase = '缺少跨日損益基準，今日損益無法計算'
        hold = '維持暫停'
        code, console, log = self.run_main([r, r, KeyboardInterrupt()])
        self.assertEqual(code, 0)
        self.assertEqual(console.count(phrase), 1, console)
        self.assertEqual(console.count(hold), 1, console)
        self.assertGreaterEqual(log.count(phrase), 2)

    def test_info_persistent_unconfirmed_protection_console_once(self):
        r = self._persistent('HALT_PROTECTION_UNVERIFIED', {
            'protection': {'halt': True, 'verified': [], 'unverified': [
                {'instId': 'TEST-USDT-SWAP', 'pos_sz': 10, 'complete': False,
                 'has_tp': False, 'has_sl': False, 'tp_covers_pos': False, 'sl_covers_pos': False}]}})
        phrase = '止盈未確認、止損未確認'
        code, console, log = self.run_main([r, r, KeyboardInterrupt()])
        self.assertEqual(code, 0)
        self.assertEqual(console.count(phrase), 1, console)
        self.assertGreaterEqual(log.count(phrase), 2)

    def test_info_content_change_retriggers_daily_loss(self):
        a = self._persistent('HALT_DAILY_LOSS', {'daily_pnl': {'ok': True, 'pnl': -600.0}})
        b = self._persistent('HALT_DAILY_LOSS', {'daily_pnl': {'ok': True, 'pnl': -650.0}})
        code, console, log = self.run_main([a, b, KeyboardInterrupt()])
        self.assertEqual(code, 0)
        self.assertIn('-600.00 USDT', console)
        self.assertIn('-650.00 USDT', console)

    def test_info_taipei_day_change_retriggers_same_content(self):
        r = self._persistent('HALT_DAILY_LOSS', {'daily_pnl': {'ok': True, 'pnl': -600.0}})
        phrase = '今日虧損已達上限'
        clock = {'t': datetime.datetime(2026, 11, 29, 3, 0, tzinfo=m.TZ_TAIPEI)}
        n = {'i': 0}
        def cycle(*a, **k):
            n['i'] += 1
            if n['i'] == 3:
                clock['t'] = datetime.datetime(2026, 11, 30, 0, 1, tzinfo=m.TZ_TAIPEI)
            if n['i'] <= 4:
                return r
            raise KeyboardInterrupt()
        buf = io.StringIO()
        with patch.object(m, 'now_taipei', side_effect=lambda: clock['t']), \
             patch.object(m, 'run_cycle', side_effect=cycle), redirect_stdout(buf):
            code = m.main(['--live'])
        console, log = buf.getvalue(), m.LOG_FILE.read_text(encoding='utf-8')
        self.assertEqual(code, 0)
        self.assertEqual(console.count(phrase), 2, console)   # 11/29 一次、11/30 再一次
        self.assertGreaterEqual(log.count(phrase), 4)

    def test_info_restart_resets_dedupe_memory(self):
        # last_notification 只活在 main() 區域變數，不寫入 state；重啟後相同內容會再顯示一次
        r = self._persistent('HALT_PROTECTION_UNVERIFIED', {
            'protection': {'halt': True, 'verified': [], 'unverified': [
                {'instId': 'TEST-USDT-SWAP', 'pos_sz': 10, 'complete': False,
                 'has_tp': False, 'has_sl': False, 'tp_covers_pos': False, 'sl_covers_pos': False}]}})
        phrase = '止盈未確認、止損未確認'
        _, c1, _ = self.run_main([r, KeyboardInterrupt()])
        _, c2, _ = self.run_main([r, KeyboardInterrupt()])
        self.assertEqual(c1.count(phrase), 1, c1)
        self.assertEqual(c2.count(phrase), 1, c2)

if __name__ == '__main__':
    unittest.main(verbosity=2)
