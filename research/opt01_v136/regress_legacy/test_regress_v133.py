# 策略組自測：v1.3.3 擴展視窗的反例（合成、離線）。多數期望 REJECT；標 INFO 的是量測行為。
import sys, copy, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_time_diagnostics as T
m, START, BEGIN, STATE, ROW, REC, OPEN, CLOSE, Client, STOP = T.m, T.START, T.BEGIN, T.STATE, T.ROW, T.REC, T.OPEN, T.CLOSE, T.Client, T.STOP
def rec(client, state=STATE, row=ROW, hist=None, begin=BEGIN):
    return m.recover_closed_position_baseline(client, copy.deepcopy(state), row, begin, hist if hist is not None else [row], REC, {})
class V133(unittest.TestCase):
    def test_control_owned_offset_accepts(self):
        v, d = rec(Client(START-3, START)); self.assertEqual(v, 0); self.assertTrue(d['ok'])
    def test_ambiguous_ownership_rejects(self):                   # 原單不在本策略帳本
        for off in (1, 3, 5000):
            with self.subTest(off=off):
                v, d = rec(Client(START-off, START), state={}); self.assertIsNone(v); self.assertEqual(d['reason'], 'bill_open_order_not_owned')
    def test_foreign_fill_with_no_timestamps_at_all_rejects(self):  # fillTime/uTime/cTime 全缺 → other_fill<=0 → 拒絕
        c = Client(START-3, START); o = dict(OPEN, ordId='foreign', clOrdId='', accFillSz='1'); o.pop('cTime'); c.orders.append(o)
        v, d = rec(c); self.assertIsNone(v); self.assertEqual(d['reason'], 'opening_window_foreign_fill')
    def test_foreign_fill_missing_filltime_uses_utime(self):          # 缺 fillTime 時以 uTime 判定
        c = Client(START-3, START); c.orders.append(dict(OPEN, ordId='foreign', clOrdId='', accFillSz='1', uTime=str(START-2)))
        v, d = rec(c); self.assertIsNone(v); self.assertEqual(d['reason'], 'opening_window_foreign_fill')
    def test_info_foreign_fill_missing_filltime_and_utime_falls_back_to_early_ctime(self):
        # INFO：_fill_ts 回退順序 fillTime→uTime→cTime；僅有早期 cTime 時外部成交會被當成視窗外而不拒絕（真實 OKX 已成交單通常有 fillTime/uTime）
        c = Client(START-3, START); c.orders.append(dict(OPEN, ordId='foreign', clOrdId='', accFillSz='1'))  # cTime=START-1000
        v, d = rec(c); print('\nINFO foreign filled order with only early cTime: value=%r' % (v,))
        self.assertEqual(v, 0)
    def test_foreign_fill_exactly_at_boundaries_rejects(self):
        for t in (START-3, START):                                  # ft 與 start 邊界皆含
            with self.subTest(t=t):
                c = Client(START-3, START); c.orders.append(dict(OPEN, ordId='foreign', clOrdId='', accFillSz='1', fillTime=str(t)))
                v, d = rec(c); self.assertIsNone(v); self.assertEqual(d['reason'], 'opening_window_foreign_fill')
    def test_foreign_fill_outside_window_does_not_block(self):     # 邊界外（ft 之前）不影響（說明其範圍）
        c = Client(START-3, START); c.orders.append(dict(OPEN, ordId='foreign', clOrdId='', accFillSz='1', fillTime=str(START-4)))
        v, d = rec(c); print('\nINFO foreign fill at ft-1: value=%r reason=%r' % (v, d.get('reason')))
        self.assertEqual(v, 0)
    def test_foreign_unfilled_order_does_not_block(self):
        c = Client(START-3, START); c.orders.append(dict(OPEN, ordId='foreign', clOrdId='', accFillSz='0', fillTime=str(START-2)))
        v, d = rec(c); self.assertEqual(v, 0)
    def test_previous_position_overlap_boundary(self):               # 前一輪 uTime == ft 視為重疊（>=）；< ft 才放行
        for pu, ok in ((START-3, False), (START-2, False), (START-4, True)):
            with self.subTest(pu=pu):
                prev = dict(ROW, posId='other-pos', cTime=str(START-5000), uTime=str(pu))
                v, d = rec(Client(START-3, START), hist=[prev, ROW])
                if ok: self.assertEqual(v, 0)
                else: self.assertIsNone(v); self.assertEqual(d['reason'], 'opening_window_overlaps_position')
    def test_same_instrument_reentry_other_posside_or_inst_ignored(self):
        for patch_ in (dict(instId='OTHER-USDT-SWAP'),):
            prev = dict(ROW, posId='x', cTime=str(START-5000), uTime=str(START-1), **patch_)
            v, d = rec(Client(START-3, START), hist=[prev, ROW]); self.assertEqual(v, 0)
    def test_cross_day_large_offset_rejects(self):                   # ft 在前一台北日、start 在次日零點之後
        start = BEGIN - m.DAY_MS + 60000                             # start = 當日 00:01 台北
        row = dict(ROW, cTime=str(start))
        c = Client(start-120000, start); c.orders[0]['cTime'] = str(start-200000)
        v, d = rec(c, row=row); self.assertIsNone(v); self.assertEqual(d['reason'], 'bill_time_unverified')
    def test_ft_nonpositive_rejects(self):
        for ft in (0, -5):
            with self.subTest(ft=ft):
                v, d = rec(Client(ft, START)); self.assertIsNone(v); self.assertFalse(d['ok'])
    def test_qty_and_pnl_mismatch_with_large_offset_rejects(self):
        c = Client(START-5000, START); c.orders[0]['cTime']=str(START-9000); c.bills[1]['sz']='9'
        v, d = rec(c); self.assertIsNone(v); self.assertEqual(d['reason'], 'bill_quantity_mismatch')
        c = Client(START-5000, START); c.orders[0]['cTime']=str(START-9000); c.bills[1]['pnl']='9'; c.bills[1]['balChg']='9'
        v, d = rec(c); self.assertIsNone(v); self.assertEqual(d['reason'], 'bills_cumulative_pnl_mismatch')
    def test_close_before_creation_and_bill_before_fill_still_reject(self):
        c = Client(START-3, START); c.bills[0]['subType']='6'
        v, d = rec(c); self.assertIsNone(v)
        v, d = rec(Client(START-1, START-2)); self.assertIsNone(v)
    def test_info_hours_early_same_day_is_accepted(self):             # INFO：v1.3.3 比 v1.3.2 寬；同日數小時前的成交只要各項核對通過就放行
        off = 3*3600000
        c = Client(START-off, START); c.orders[0]['cTime']=str(START-off-1000)
        v, d = rec(c); print('\nINFO 3h-early same-day fill: value=%r ok=%r' % (v, d.get('ok')))
        self.assertIsNotNone(v)
    def test_daily_loss_gate_still_applies_in_run_cycle(self):      # 日虧閘門：達上限仍進入「日虧停機撤單」分支
        import test_partial_fill as P
        t = P.Tests('test_partial_cancel_protect_original_price_actual_size'); t.setUp()
        try:
            t.c.order['cTime']=str(P.NOW-1800000)
            m.save_state(t.s)
            with patch.object(m,'check_daily_realized_pnl',return_value=(True,-9999.0,{})):
                r = m.run_cycle(t.c,'R1',True)
            self.assertIn('daily_halt_cancel', r); self.assertEqual(r['placed'], 0)
        finally: t.doCleanups()
if __name__=='__main__': unittest.main(verbosity=2)
