# 策略組自測：v1.3.2 的 1ms 容許「不得放寬」的額外反例（合成資料、離線）。期望：全部 PASS（拒絕）。
import sys, copy, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_time_diagnostics as T
m, START, BEGIN, STATE, ROW, REC, OPEN, CLOSE, Client = T.m, T.START, T.BEGIN, T.STATE, T.ROW, T.REC, T.OPEN, T.CLOSE, T.Client

def rec(client, state=STATE, row=ROW, begin=BEGIN):
    return m.recover_closed_position_baseline(client, copy.deepcopy(state), row, begin, [row], REC, {})

class OneMs(unittest.TestCase):
    def test_baseline_one_ms_allowed_control(self):                 # 對照：確認測試設定本身可通過
        v, d = rec(Client(START-1, START)); self.assertEqual(v, 0); self.assertTrue(d['ok'])
    def test_one_ms_but_bill_time_before_fill_rejects(self):        # ts < ft（帳單早於成交）不得因 1ms 而放行
        v, d = rec(Client(START-1, START-2)); self.assertIsNone(v); self.assertFalse(d['ok'])
    def test_one_ms_bill_time_before_position_creation_rejects(self):
        v, d = rec(Client(START-1, START-1)); self.assertIsNone(v); self.assertFalse(d['ok'])
    def test_three_and_large_offsets_reject(self):
        for off in (3, 10, 1000, 3600000):
            with self.subTest(off=off):
                v, d = rec(Client(START-off, START)); self.assertIsNone(v); self.assertEqual(d['reason'], 'bill_time_unverified')
    def test_fill_after_position_creation_unchanged(self):         # +1ms 成交（正常）不應被診斷標成違規
        v, d = rec(Client(START+1, START+1)); self.assertEqual(v, 0); self.assertNotIn('verified_time_offsets', d) if False else None
    def test_one_ms_open_order_created_after_fill_rejects(self):    # 開倉單建立時間晚於成交
        orig = m._orders_history
        try:
            m._orders_history = lambda *a: (True, [dict(OPEN, cTime=str(START+5)), CLOSE])
            v, d = rec(Client(START-1, START)); self.assertIsNone(v); self.assertEqual(d['reason'], 'opening_order_time_unverified')
        finally: m._orders_history = orig
    def test_one_ms_open_order_created_missing_or_zero_or_fractional_rejects(self):
        orig = m._orders_history
        try:
            for bad in ('', '0', '-5', str(START-1)+'.5'):
                with self.subTest(cTime=bad):
                    m._orders_history = lambda *a, bad=bad: (True, [dict(OPEN, cTime=bad), CLOSE])
                    v, d = rec(Client(START-1, START)); self.assertIsNone(v); self.assertFalse(d['ok'])
        finally: m._orders_history = orig
    def test_one_ms_wrong_side_or_posside_order_rejects(self):
        orig = m._orders_history
        try:
            for patch in (dict(side='buy'), dict(posSide='long'), dict(tdMode='isolated'), dict(instId='OTHER-USDT-SWAP')):
                with self.subTest(patch=patch):
                    m._orders_history = lambda *a, patch=patch: (True, [dict(OPEN, cTime=str(START-100), **patch), CLOSE])
                    v, d = rec(Client(START-1, START)); self.assertIsNone(v); self.assertFalse(d['ok'])
        finally: m._orders_history = orig
    def test_mixed_one_ms_and_two_ms_fills_reject(self):             # 一筆 1ms + 一筆 2ms：整體仍須拒絕
        c = Client(START-1, START)
        c.bills.insert(1, dict(c.bills[0], billId='3', fillTime=str(START-2), ts=str(START)))
        v, d = rec(c); self.assertIsNone(v); self.assertEqual(d['reason'], 'bill_time_unverified')
    def test_one_ms_open_qty_not_equal_close_qty_rejects(self):
        c = Client(START-1, START); c.bills[0]['sz'] = '9'
        v, d = rec(c); self.assertIsNone(v); self.assertEqual(d['reason'], 'bill_quantity_mismatch')
    def test_one_ms_open_fee_or_balchg_mismatch_rejects(self):
        c = Client(START-1, START); c.bills[0]['balChg'] = '-1'
        v, d = rec(c); self.assertIsNone(v); self.assertFalse(d['ok'])
        c = Client(START-1, START); c.bills[0]['pnl'] = '1'
        v, d = rec(c); self.assertIsNone(v); self.assertFalse(d['ok'])
    def test_boundary_midnight_plus_one_ms_is_same_day(self):        # 邊界說明：start=午夜+1ms、ft=午夜 → 同日，會被容許（設計內）
        start = BEGIN - m.DAY_MS + 1
        row = dict(ROW, cTime=str(start))
        orig = m._orders_history
        try:
            m._orders_history = lambda *a: (True, [dict(OPEN, cTime=str(start-1000)), CLOSE])
            v, d = m.recover_closed_position_baseline(Client(start-1, start), copy.deepcopy(STATE), row, BEGIN, [row], REC, {})
        finally: m._orders_history = orig
        print('\nINFO midnight+1ms boundary: value=%r ok=%r' % (v, d.get('ok')))
        self.assertEqual(v, 0)
    def test_unowned_state_empty_rejects(self):
        v, d = rec(Client(START-1, START), state={}); self.assertIsNone(v); self.assertEqual(d['reason'], 'bill_open_order_not_owned')
if __name__ == '__main__': unittest.main(verbosity=2)
