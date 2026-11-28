"""Synthetic timestamp diagnostics; no account files, credentials or network."""
import copy
import datetime
import importlib.util
import socket
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('opt01_diag', Path(__file__).with_name('OPT01_Short.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def deny(*args, **kwargs):
    raise AssertionError('Network prohibited')

socket.socket.connect = deny
BEGIN = 1795881600000
START = BEGIN - 3600000
STOP = BEGIN + 60000
CL = 'OP01R12026112808020800000001'
INST = 'TEST-USDT-SWAP'
m.now_ms = lambda: STOP + 60000
ROW = dict(instId=INST, posId='synthetic-pos', posSide='short', mgnMode='cross', type='2',
           cTime=str(START), uTime=str(STOP), pnl='10', fee='0', fundingFee='0',
           realizedPnl='10', openMaxPos='10', closeTotalPos='10')
OPEN = dict(instId=INST, ordId='synthetic-open', clOrdId=CL, side='sell', posSide='short', tdMode='cross', cTime=str(START-1000))
CLOSE = dict(OPEN, ordId='synthetic-close', clOrdId='', side='buy')
STATE = dict(ledger={CL: dict(OPEN, strategy_family='OPT01')}, intents={})
REC = dict(ok=True, positions=[], ownership_unknown=[])

class Client:
    def __init__(self, fill_time, bill_time):
        self.orders = copy.deepcopy([OPEN, CLOSE])
        self.bills = [
            dict(billId='1', instId=INST, instType='SWAP', ccy='USDT', ts=str(bill_time),
                 fillTime=str(fill_time), subType='4', ordId='synthetic-open', pnl='0', fee='0', balChg='0', sz='10'),
            dict(billId='2', instId=INST, instType='SWAP', ccy='USDT', ts=str(STOP),
                 fillTime=str(STOP), subType='6', ordId='synthetic-close', pnl='10', fee='0', balChg='10', sz='10')]

    def private_req(self, method, path, params):
        assert method == 'GET'
        if path.endswith('/orders-history'):
            data = self.orders
        elif path.endswith('/bills'):
            data = self.bills
        else:
            raise AssertionError(path)
        return dict(code='0', data=copy.deepcopy(data))

class Tests(unittest.TestCase):
    def recover(self, fill_time, bill_time):
        return m.recover_closed_position_baseline(Client(fill_time, bill_time), copy.deepcopy(STATE),
                                                   ROW, BEGIN, [ROW], REC, {})

    def test_three_ms_owned_opening_records_offset_without_halt(self):
        value, detail = self.recover(START - 3, START)
        self.assertEqual(value, 0)
        self.assertTrue(detail['ok'])
        d = detail['verified_time_offsets'][0]
        self.assertEqual(d['fill_minus_position_created_ms'], -3)
        self.assertEqual(d['fill_time_ms'], START - 3)
        self.assertEqual(d['position_created_ms'], START)
        self.assertEqual(d['billId'], '1')

    def test_bill_precedes_fill_reports_exact_difference_and_halts(self):
        value, detail = self.recover(START + 9, START + 2)
        self.assertIsNone(value)
        d = detail['time_diagnostic']
        self.assertEqual(d['violations'], ['bill_before_fill'])
        self.assertEqual(d['bill_minus_fill_ms'], -7)
        result = dict(status='HALT_PNL_UNKNOWN', daily_pnl=dict(ok=False, instId=INST,
                      error='cross_day_baseline_missing', recovery=detail))
        summary = m.format_cycle_summary(result)
        self.assertIn('帳單時間比成交時間早 7 毫秒', summary)
        self.assertIn('維持暫停', summary)

    def test_equal_timestamps_remain_valid(self):
        value, detail = self.recover(START, START)
        self.assertEqual(value, 0)
        self.assertTrue(detail['ok'])
        self.assertNotIn('time_diagnostic', detail)

    def test_one_ms_owned_opening_recovers_only_after_full_checks(self):
        value, detail = self.recover(START - 1, START)
        self.assertEqual(value, 0)
        self.assertTrue(detail['ok'])
        self.assertEqual(detail['component_totals']['realizedPnl'], '10')
        self.assertEqual(detail['verified_time_offsets'][0]['fill_minus_position_created_ms'], -1)

    def test_two_ms_owned_opening_no_longer_halts(self):
        value, detail = self.recover(START - 2, START)
        self.assertEqual(value, 0)
        self.assertTrue(detail['ok'])

    def test_no_arbitrary_millisecond_cutoff_after_identity_and_totals_match(self):
        for offset in (1, 2, 3, 50, 1000, 5000, 60000, 1800000):
            with self.subTest(offset=offset):
                client = Client(START-offset, START)
                client.orders[0]['cTime'] = str(START-offset-1000)
                value, detail = m.recover_closed_position_baseline(client, STATE, ROW, BEGIN, [ROW], REC, {})
                self.assertEqual(value, 0)
                self.assertTrue(detail['ok'])
                self.assertEqual(detail['verified_time_offsets'][0]['fill_minus_position_created_ms'], -offset)

    def test_extended_opening_window_cannot_overlap_another_position(self):
        previous = dict(ROW, posId='other-pos', cTime=str(START-1000), uTime=str(START-1))
        value, detail = m.recover_closed_position_baseline(Client(START-3, START), STATE,
                                                          ROW, BEGIN, [previous, ROW], REC, {})
        self.assertIsNone(value)
        self.assertEqual(detail['reason'], 'opening_window_overlaps_position')

    def test_extended_opening_window_cannot_include_foreign_open_fill(self):
        client = Client(START-3, START)
        client.orders.append(dict(OPEN, ordId='foreign', clOrdId='', accFillSz='1', fillTime=str(START-2)))
        value, detail = m.recover_closed_position_baseline(client, STATE, ROW, BEGIN, [ROW], REC, {})
        self.assertIsNone(value)
        self.assertEqual(detail['reason'], 'opening_window_foreign_fill')

    def test_successful_offset_summary_is_nonblocking(self):
        _, detail = self.recover(START-3, START)
        summary = m.format_cycle_summary(dict(status='WAIT_NEXT_BAR', daily_pnl=dict(ok=True, pnl=10,
            positions=[dict(instId=INST, recovery=detail)])))
        self.assertIn('訂單及帳單已核對一致，不因此停單', summary)

    def test_history_pagination_covers_original_entry_creation(self):
        state = copy.deepcopy(STATE)
        state['ledger'][CL]['created_ms'] = START-60000
        class Pages(Client):
            pages = 0
            def private_req(self, method, path, params):
                if path.endswith('/positions-history'):
                    self.pages += 1
                    if self.pages == 1:
                        filler = dict(ROW, instId='OTHER-USDT-SWAP', posSide='long',
                                      cTime=str(START-10000), uTime=str(START-10000))
                        return dict(code='0', data=[ROW]+[filler]*99)
                    return dict(code='0', data=[])
                return super().private_req(method, path, params)
        client = Pages(START-3, START)
        previous_clock, previous_log = m.now_taipei, m.log
        try:
            m.now_taipei = lambda: datetime.datetime.fromtimestamp((BEGIN+60000)/1000, m.TZ_TAIPEI)
            m.log = lambda *args, **kwargs: None
            m.check_daily_realized_pnl(client, state, REC)
            self.assertEqual(client.pages, 2)
        finally:
            m.now_taipei, m.log = previous_clock, previous_log

    def test_one_ms_crosses_taipei_midnight_still_halts(self):
        start = BEGIN - m.DAY_MS
        row = dict(ROW, cTime=str(start))
        value, detail = m.recover_closed_position_baseline(Client(start-1, start), STATE,
                                                          row, BEGIN, [row], REC, {})
        self.assertIsNone(value)
        self.assertEqual(detail['reason'], 'bill_time_unverified')

    def test_one_ms_foreign_order_still_halts(self):
        value, detail = m.recover_closed_position_baseline(Client(START-1, START), {},
                                                          ROW, BEGIN, [ROW], REC, {})
        self.assertIsNone(value)
        self.assertEqual(detail['reason'], 'bill_open_order_not_owned')

    def test_one_ms_missing_quantity_or_pnl_still_halts(self):
        for field, bad, reason in [('sz', '9', 'bill_quantity_mismatch'),
                                   ('pnl', '9', 'bills_cumulative_pnl_mismatch')]:
            with self.subTest(field=field):
                client = Client(START-1, START)
                client.bills[1][field] = bad
                if field == 'pnl':
                    client.bills[1]['balChg'] = bad
                value, detail = m.recover_closed_position_baseline(client, STATE, ROW, BEGIN, [ROW], REC, {})
                self.assertIsNone(value)
                self.assertEqual(detail['reason'], reason)

    def test_one_ms_close_before_creation_not_tolerated(self):
        client = Client(START-1, START)
        client.bills[0]['subType'] = '6'
        value, detail = m.recover_closed_position_baseline(client, STATE, ROW, BEGIN, [ROW], REC, {})
        self.assertIsNone(value)
        self.assertEqual(detail['reason'], 'bill_time_unverified')

    def test_one_ms_cannot_precede_original_order(self):
        original = m._orders_history
        try:
            m._orders_history = lambda *a: (True, [dict(OPEN, cTime=str(START)), CLOSE])
            value, detail = self.recover(START-1, START)
            self.assertIsNone(value)
            self.assertEqual(detail['reason'], 'opening_order_time_unverified')
        finally:
            m._orders_history = original

    def test_old_log_without_diagnostic_still_renders(self):
        summary = m.format_cycle_summary(dict(status='HALT_PNL_UNKNOWN', daily_pnl=dict(
            ok=False, error='cross_day_baseline_missing', recovery=dict(ok=False, reason='bill_time_unverified'))))
        self.assertIn('帳單、成交與持倉時間核對未通過', summary)
        self.assertNotIn('毫秒', summary)

if __name__ == '__main__':
    unittest.main(verbosity=2)
