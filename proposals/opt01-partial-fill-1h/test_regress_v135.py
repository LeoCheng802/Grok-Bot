# 策略組自測（合成、離線）：v1.3.5 候選——日虧／歸屬「未知即停」與成交區間保守判定。
# 全部為虛構資料；不啟動 main、不連網（外層 sitecustomize 於直譯器啟動時封網）、無憑證、無帳戶。
# 150U／600U 是進場風險參數，不是實際虧損上限；本檔只驗「無法確認時是否停止新增」。
import sys, copy, datetime, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_time_diagnostics as T
m, START, BEGIN, STOP, OPEN, CLOSE, Client, ROW, REC, STATE = (
    T.m, T.START, T.BEGIN, T.STOP, T.OPEN, T.CLOSE, T.Client, T.ROW, T.REC, T.STATE)
INST, CL = T.INST, T.CL
NOWMS = BEGIN + 3 * 3600_000
TZ = datetime.timezone(datetime.timedelta(hours=8))
m.now_ms = lambda: NOWMS
m.now_taipei = lambda: datetime.datetime.fromtimestamp(NOWMS / 1000, TZ)
m.time.sleep = lambda *_a, **_k: None

# ---------- A. 恢復函式的成交區間（反例 1） ----------
def rec(client, row=ROW):
    return m.recover_closed_position_baseline(client, copy.deepcopy(STATE), row, BEGIN, [row], REC, {})

def foreign(**kw):
    base = dict(instId=INST, ordId='foreign', clOrdId='', side='sell', posSide='short', tdMode='cross',
                accFillSz='1')
    base.update(kw)
    return {k: v for k, v in base.items() if v is not None}

class FillWindow(unittest.TestCase):
    FT = START - 3                       # 較早的開倉成交；區間 = [FT, START]
    def run_with(self, o):
        c = Client(self.FT, START); c.orders.append(o)
        return rec(c)
    def test_control_owned_only_accepts(self):
        v, d = rec(Client(self.FT, START)); self.assertEqual(v, 0); self.assertTrue(d['ok'])
    def test_first_fill_in_window_last_fill_after_rejects(self):          # 反例 1：首筆在區間內、末筆在生命週期後
        v, d = self.run_with(foreign(cTime=str(START - 2), fillTime=str(STOP + 5000), uTime=str(STOP + 5000)))
        self.assertIsNone(v); self.assertEqual(d['reason'], 'opening_window_foreign_fill')
    def test_order_created_before_window_last_fill_after_window_rejects(self):   # 多筆成交跨整個區間
        v, d = self.run_with(foreign(cTime=str(START - 9000), fillTime=str(START + 500), uTime=str(START + 500)))
        self.assertIsNone(v); self.assertEqual(d['reason'], 'opening_window_foreign_fill')
    def test_all_fills_inside_window_rejects_control(self):               # 對照：全部在區間內
        v, d = self.run_with(foreign(cTime=str(START - 2), fillTime=str(START - 1), uTime=str(START - 1)))
        self.assertIsNone(v); self.assertEqual(d['reason'], 'opening_window_foreign_fill')
    def test_span_entirely_before_window_does_not_block(self):            # 整段都在區間之前 → 不影響
        v, d = self.run_with(foreign(cTime=str(START - 9000), fillTime=str(START - 8000), uTime=str(START - 8000)))
        self.assertEqual(v, 0)
    def test_span_entirely_after_window_does_not_block(self):             # 整段都在 START 之後 → 不影響
        v, d = self.run_with(foreign(cTime=str(START + 10), fillTime=str(START + 20), uTime=str(START + 20)))
        self.assertEqual(v, 0)
    def test_missing_filltime_and_utime_early_ctime_rejects(self):        # 缺資料：先前被當成視窗外而放行
        v, d = self.run_with(foreign(cTime=str(START - 9000)))
        self.assertIsNone(v); self.assertEqual(d['reason'], 'opening_window_foreign_fill')
    def test_missing_ctime_rejects(self):
        v, d = self.run_with(foreign(fillTime=str(START - 9000), uTime=str(START - 9000)))
        self.assertIsNone(v); self.assertEqual(d['reason'], 'opening_window_foreign_fill')
    def test_all_timestamps_missing_rejects(self):
        v, d = self.run_with(foreign())
        self.assertIsNone(v); self.assertEqual(d['reason'], 'opening_window_foreign_fill')
    def test_unfilled_foreign_order_with_missing_times_does_not_block(self):
        v, d = self.run_with(foreign(accFillSz='0'))
        self.assertEqual(v, 0)

# ---------- B. 日虧：歸屬與未知（反例 2） ----------
LCL = 'OP01R12026112817000000000001'           # 合成：符合 CLORD_RE 的本策略 clOrdId
class FakeClient:
    def __init__(self, rows, orders=()):
        self.rows, self.orders, self.calls = rows, list(orders), []
    def private_req(self, method, path, params=None, body=None):
        assert method == 'GET'
        self.calls.append(path)
        if path.endswith('/positions-history'):
            return dict(code='0', data=copy.deepcopy(self.rows))
        if path.endswith('/orders-history'):
            return dict(code='0', data=copy.deepcopy(self.orders))
        raise AssertionError(path)

C_OURS = BEGIN + 3600_000                       # 本策略持倉建立（今日 01:00）
U_OURS = BEGIN + 2 * 3600_000
def pos_row(posId, c, u, pnl, inst=INST):
    return dict(instId=inst, posId=posId, posSide='short', mgnMode='cross', type='2', cTime=str(c), uTime=str(u),
                pnl=str(pnl), fee='0', fundingFee='0', realizedPnl=str(pnl), openMaxPos='10', closeTotalPos='10',
                direction='short')
def our_order(fill=C_OURS + 1000):
    return dict(instId=INST, ordId='our-ord', clOrdId=LCL, side='sell', posSide='short', tdMode='cross',
                accFillSz='10', cTime=str(C_OURS - 500), fillTime=str(fill), uTime=str(fill))
def entry(created=C_OURS - 500, **kw):
    e = dict(instId=INST, clOrdId=LCL, ordId='our-ord', strategy_family='OPT01', status='CONFIRMED',
             accFillSz='10', created_ms=created)
    e.update(kw)
    if created is None: e.pop('created_ms')
    return e
def state_with(e):
    return dict(ledger={LCL: e}, intents={}, pnl_marks={}, pnl_day_baselines={})
def ext_order(inst=INST, cl='manual-ext-1', cTime=None, fill=None, size='10', **kw):
    o = dict(instId=inst, ordId='ext-ord', clOrdId=cl, side='sell', posSide='short', tdMode='cross', accFillSz=size)
    if cTime is not None: o['cTime'] = str(cTime)
    if fill is not None: o['fillTime'] = str(fill); o['uTime'] = str(fill)
    o.update(kw); return o
def daily(state, rows, orders=()):
    c = FakeClient(rows, orders)
    ok, pnl, det = m.check_daily_realized_pnl(c, state, dict(ok=True, ownership_unknown=[], positions=[]))
    return ok, pnl, det, c

OURS_LOSS = lambda: pos_row('P-OURS', C_OURS, U_OURS, -700)     # 合成：本策略單日 -700（高於 600 進場風險參數）
OTHER_LOSS_C, OTHER_LOSS_U = BEGIN + 600_000, BEGIN + 1200_000   # 更早已平、同幣、無法配對本策略的持倉
class DailyLoss(unittest.TestCase):
    def assertUnknownHalt(self, ok, pnl, det, error=None):
        self.assertFalse(ok, det); self.assertIsNone(pnl)
        self.assertIn(det.get('halt_reason'), ('HALT_PNL_OWNERSHIP_UNKNOWN', 'HALT_PNL_UNKNOWN'))
        if error: self.assertEqual(det.get('error'), error, det)
    def test_control_attributed_loss_counts_toward_limit(self):
        ok, pnl, det, _ = daily(state_with(entry()), [OURS_LOSS()], [our_order()])
        self.assertTrue(ok, det); self.assertEqual(det['matched'], 1); self.assertAlmostEqual(pnl, -700.0)
        self.assertLessEqual(pnl, -600)                                  # 達進場風險參數 → 閘門會停單
    def test_ledger_created_time_missing_halts(self):
        ok, pnl, det, _ = daily(state_with(entry(created=None)), [OURS_LOSS()], [our_order()])
        self.assertUnknownHalt(ok, pnl, det, 'ledger_created_time_missing')
    def test_ledger_created_time_zero_or_garbage_halts(self):
        for bad in (0, '0', 'x', ''):
            with self.subTest(bad=bad):
                ok, pnl, det, _ = daily(state_with(entry(created=bad)), [OURS_LOSS()], [our_order()])
                self.assertUnknownHalt(ok, pnl, det, 'ledger_created_time_missing')
    def test_ledger_created_time_insufficient_too_early_halts(self):      # 建立時間太早，持倉無法被配對
        ok, pnl, det, _ = daily(state_with(entry(created=C_OURS - 3 * 24 * 3600_000)), [OURS_LOSS()], [our_order()])
        self.assertUnknownHalt(ok, pnl, det, 'excluded_position_not_proven_external')
    def test_ledger_created_time_insufficient_too_late_halts(self):       # 建立時間晚於持倉（既有 G-4 路徑，應保持拒絕）
        ok, pnl, det, _ = daily(state_with(entry(created=C_OURS + 600_000)), [OURS_LOSS()], [our_order()])
        self.assertUnknownHalt(ok, pnl, det, 'strategy_fill_into_foreign_position')
    def test_earlier_same_coin_closed_loss_not_matched_is_unknown_not_undercounted(self):
        # 本策略持倉 + 同幣、更早已平、無法配對本策略、帶損失的持倉；舊版直接排除且 pnl_ok=True（少算）
        rows = [OURS_LOSS(), pos_row('P-OTHER', OTHER_LOSS_C, OTHER_LOSS_U, -500)]
        ok, pnl, det, _ = daily(state_with(entry()), rows, [our_order()])
        self.assertUnknownHalt(ok, pnl, det, 'excluded_position_not_proven_external')
    def test_reliable_external_evidence_excludes_cleanly(self):
        rows = [OURS_LOSS(), pos_row('P-EXT', OTHER_LOSS_C, OTHER_LOSS_U, -500)]
        ext = ext_order(cTime=OTHER_LOSS_C - 100, fill=OTHER_LOSS_C + 200)
        ok, pnl, det, _ = daily(state_with(entry()), rows, [our_order(), ext])
        self.assertTrue(ok, det); self.assertAlmostEqual(pnl, -700.0)           # 不認領外部損益
        self.assertEqual(det['matched'], 1); self.assertEqual(det['excluded'], 1)
        self.assertEqual(det.get('excluded_external_proven'), 1)
    def test_external_evidence_with_similar_prefix_clordid_is_unknown(self):
        rows = [OURS_LOSS(), pos_row('P-EXT', OTHER_LOSS_C, OTHER_LOSS_U, -500)]
        ext = ext_order(cl='OP01-looks-ours', cTime=OTHER_LOSS_C - 100, fill=OTHER_LOSS_C + 200)
        ok, pnl, det, _ = daily(state_with(entry()), rows, [our_order(), ext])
        self.assertUnknownHalt(ok, pnl, det, 'excluded_position_not_proven_external')
    def test_external_evidence_that_straddles_window_is_unknown(self):
        rows = [OURS_LOSS(), pos_row('P-EXT', OTHER_LOSS_C, OTHER_LOSS_U, -500)]
        ext = ext_order(cTime=OTHER_LOSS_C - 100, fill=OTHER_LOSS_U + 5000)       # 末筆在生命週期之後
        ok, pnl, det, _ = daily(state_with(entry()), rows, [our_order(), ext])
        self.assertUnknownHalt(ok, pnl, det, 'excluded_position_not_proven_external')
    def test_external_evidence_missing_timestamps_is_unknown(self):
        rows = [OURS_LOSS(), pos_row('P-EXT', OTHER_LOSS_C, OTHER_LOSS_U, -500)]
        ok, pnl, det, _ = daily(state_with(entry()), rows, [our_order(), ext_order()])
        self.assertUnknownHalt(ok, pnl, det, 'excluded_position_not_proven_external')
    def test_external_evidence_insufficient_size_is_unknown(self):
        rows = [OURS_LOSS(), pos_row('P-EXT', OTHER_LOSS_C, OTHER_LOSS_U, -500)]
        ext = ext_order(cTime=OTHER_LOSS_C - 100, fill=OTHER_LOSS_C + 200, size='3')
        ok, pnl, det, _ = daily(state_with(entry()), rows, [our_order(), ext])
        self.assertUnknownHalt(ok, pnl, det, 'excluded_position_not_proven_external')
    def test_external_order_that_is_in_state_is_not_external(self):
        rows = [OURS_LOSS(), pos_row('P-EXT', OTHER_LOSS_C, OTHER_LOSS_U, -500)]
        e2 = entry(created=C_OURS - 1_000_000, clOrdId='manual-ext-1', ordId='ext-ord')
        st = state_with(entry()); st['ledger']['manual-ext-1'] = e2
        ext = ext_order(cTime=OTHER_LOSS_C - 100, fill=OTHER_LOSS_C + 200)
        ok, pnl, det, _ = daily(st, rows, [our_order(), ext])
        self.assertUnknownHalt(ok, pnl, det, 'excluded_position_not_proven_external')
    def test_other_coin_row_without_any_strategy_record_still_excluded(self):  # 範圍說明：該幣完全無本策略紀錄
        rows = [OURS_LOSS(), pos_row('P-OTHERCOIN', OTHER_LOSS_C, OTHER_LOSS_U, -500, inst='ELSE-USDT-SWAP')]
        ok, pnl, det, c = daily(state_with(entry()), rows, [our_order()])
        self.assertTrue(ok, det); self.assertAlmostEqual(pnl, -700.0); self.assertEqual(det['excluded'], 1)
        self.assertEqual(det.get('excluded_external_proven', 0), 0)
    def test_ownership_check_foreign_order_straddling_position_window_is_mixed(self):
        # 反例 1 的歸屬版本：外部單首筆在持倉期間內、末筆在持倉結束之後；舊版只看末筆而放行
        ext = ext_order(cTime=C_OURS + 100, fill=U_OURS + 9000)
        ok, pnl, det, _ = daily(state_with(entry()), [OURS_LOSS()], [our_order(), ext])
        self.assertUnknownHalt(ok, pnl, det, 'mixed_source_same_position')
    def test_ownership_check_foreign_order_with_missing_times_is_mixed(self):
        ok, pnl, det, _ = daily(state_with(entry()), [OURS_LOSS()], [our_order(), ext_order()])
        self.assertUnknownHalt(ok, pnl, det, 'mixed_source_same_position')
        self.assertEqual(det['verify']['foreign_time_unknown'], 1)
    def test_ownership_check_foreign_order_entirely_outside_does_not_block(self):
        ext = ext_order(cTime=C_OURS - 900_000, fill=C_OURS - 800_000)
        ok, pnl, det, _ = daily(state_with(entry()), [OURS_LOSS()], [our_order(), ext])
        self.assertTrue(ok, det); self.assertAlmostEqual(pnl, -700.0)

if __name__ == '__main__':
    unittest.main(verbosity=2)
