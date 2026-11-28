# 策略組自測（合成、離線）：同幣被排除的「負損益」持倉，以及多頁（重疊列在第 2 頁）。
# 目的：驗證被排除的虧損不會讓「今日損益」少算而放行新倉。150U／600U 是進場風險參數，不是實際虧損上限。
# 全部虛構資料；不啟動 main、不連網、無憑證。測試描述期望的新行為；舊 head 上預期失敗並印出實得值。
import sys, copy, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_regress_v135 as B
m = B.m
LIMIT = 600.0                                             # 進場風險參數（日虧停開新倉門檻），非損失上限

def entry_blocked(ok, pnl, limit=LIMIT):
    """鏡像 run_cycle 的兩條停單條件：pnl_ok 為 False → 停（HALT_PNL_*）；pnl_ok 且 pnl <= -limit → 停（HALT_DAILY_LOSS）。"""
    return (not ok) or (pnl is not None and pnl <= -limit)

OURS_NEG = lambda: B.pos_row('P-OURS', B.C_OURS, B.U_OURS, -200)        # 本策略已歸屬 -200
EXCL_NEG = lambda: B.pos_row('P-EXCL', B.OTHER_LOSS_C, B.OTHER_LOSS_U, -450)  # 同幣更早已平、未配對、-450；合計 -650

class PagedClient(B.FakeClient):
    """positions-history 分頁：第 1 頁 100 列（含本策略主列＋99 列他幣多單，皆為今日、故會續讀），第 2 頁放重疊列。"""
    def __init__(self, main_rows, page2_rows, orders=()):
        super().__init__([], orders); self.main_rows, self.page2_rows, self.pos_pages = main_rows, page2_rows, 0
    def private_req(self, method, path, params=None, body=None):
        if path.endswith('/positions-history'):
            self.calls.append(path); self.pos_pages += 1
            if not (params or {}).get('after'):
                filler = dict(B.pos_row('FILL', B.BEGIN + 1000, B.BEGIN + 2000, 0, inst='ELSE-USDT-SWAP'), posSide='long', direction='long')
                data = list(self.main_rows) + [dict(filler, posId='F%d' % i, uTime=str(B.BEGIN + 2000 + i)) for i in range(100 - len(self.main_rows))]
            else:
                data = list(self.page2_rows)
            return dict(code='0', data=copy.deepcopy(data))
        return super().private_req(method, path, params, body)

class NegativePnl(unittest.TestCase):
    def test_control_attributed_loss_over_limit_blocks_in_any_version(self):
        rows = [B.pos_row('P-OURS', B.C_OURS, B.U_OURS, -650)]
        ok, pnl, det, _ = B.daily(B.state_with(B.entry()), rows, [B.our_order()])
        self.assertTrue(entry_blocked(ok, pnl)); self.assertAlmostEqual(pnl, -650.0)
    def test_excluded_same_coin_negative_overlap_must_not_undercount(self):
        rows = [OURS_NEG(), EXCL_NEG()]
        ok, pnl, det, _ = B.daily(B.state_with(B.entry()), rows, [B.our_order()])
        print('\nOBS excluded_negative_single_page: pnl_ok=%r pnl=%r excluded=%r blocked=%r error=%r' %
              (ok, pnl, det.get('excluded'), entry_blocked(ok, pnl), det.get('error')))
        self.assertTrue(entry_blocked(ok, pnl), '被排除的 -450 未計入：日虧顯示 %r，仍放行新倉' % (pnl,))
        self.assertFalse(ok); self.assertIsNone(pnl)
        self.assertEqual(det.get('halt_reason'), 'HALT_PNL_OWNERSHIP_UNKNOWN')
    def test_overlap_on_page_two_negative_pnl_must_not_undercount(self):
        c = PagedClient([OURS_NEG()], [EXCL_NEG()], [B.our_order()])
        ok, pnl, det = m.check_daily_realized_pnl(c, B.state_with(B.entry()), dict(ok=True, ownership_unknown=[], positions=[]))
        print('\nOBS excluded_negative_page2: pages=%r pnl_ok=%r pnl=%r excluded=%r blocked=%r error=%r' %
              (c.pos_pages, ok, pnl, det.get('excluded'), entry_blocked(ok, pnl), det.get('error')))
        self.assertEqual(c.pos_pages, 2)                                   # 第 2 頁確實被讀到
        self.assertTrue(entry_blocked(ok, pnl))
        self.assertFalse(ok); self.assertEqual(det.get('halt_reason'), 'HALT_PNL_OWNERSHIP_UNKNOWN')
    def test_overlap_on_page_two_ledger_created_time_missing_halts(self):
        c = PagedClient([OURS_NEG()], [EXCL_NEG()], [B.our_order()])
        ok, pnl, det = m.check_daily_realized_pnl(c, B.state_with(B.entry(created=None)), dict(ok=True, ownership_unknown=[], positions=[]))
        print('\nOBS created_missing_page2: pages=%r pnl_ok=%r matched=%r excluded=%r error=%r' %
              (c.pos_pages, ok, det.get('matched'), det.get('excluded'), det.get('error')))
        self.assertFalse(ok); self.assertEqual(det.get('halt_reason'), 'HALT_PNL_OWNERSHIP_UNKNOWN')
    def test_reliable_external_evidence_negative_overlap_is_excluded_not_claimed(self):
        # 有可靠外部證據：-450 不計入本策略（不認領外部損益），日損益 = 本策略 -200；此時放行是「有證據」而非「少算」
        ext = B.ext_order(cTime=B.OTHER_LOSS_C - 100, fill=B.OTHER_LOSS_C + 200)
        ok, pnl, det, _ = B.daily(B.state_with(B.entry()), [OURS_NEG(), EXCL_NEG()], [B.our_order(), ext])
        self.assertTrue(ok, det); self.assertAlmostEqual(pnl, -200.0)
        self.assertEqual(det.get('excluded_external_proven'), 1); self.assertFalse(entry_blocked(ok, pnl))
    def test_page_two_overlap_with_reliable_external_evidence(self):
        ext = B.ext_order(cTime=B.OTHER_LOSS_C - 100, fill=B.OTHER_LOSS_C + 200)
        c = PagedClient([OURS_NEG()], [EXCL_NEG()], [B.our_order(), ext])
        ok, pnl, det = m.check_daily_realized_pnl(c, B.state_with(B.entry()), dict(ok=True, ownership_unknown=[], positions=[]))
        self.assertEqual(c.pos_pages, 2); self.assertTrue(ok, det); self.assertAlmostEqual(pnl, -200.0)
        self.assertEqual(det.get('excluded_external_proven'), 1)
    def test_no_strategy_record_for_coin_negative_row_still_excluded_scope_note(self):
        # 範圍限制（誠實記錄）：他幣、本策略完全無紀錄的負損益持倉仍沿用原排除，不要求證據
        rows = [OURS_NEG(), B.pos_row('P-ELSE', B.OTHER_LOSS_C, B.OTHER_LOSS_U, -450, inst='ELSE-USDT-SWAP')]
        ok, pnl, det, _ = B.daily(B.state_with(B.entry()), rows, [B.our_order()])
        self.assertTrue(ok, det); self.assertAlmostEqual(pnl, -200.0)

    def test_ledger_entry_without_status_and_created_time_halts(self):
        # 帳本項目沒有 status／accFillSz／created_ms：只有「已明確結案且無成交」才可略過，其餘視為可能相關 → 停止新增
        e = B.entry(created=None); e.pop('status'); e.pop('accFillSz')
        ok, pnl, det, _ = B.daily(B.state_with(e), [OURS_NEG(), EXCL_NEG()], [B.our_order()])
        self.assertFalse(ok); self.assertEqual(det.get('halt_reason'), 'HALT_PNL_OWNERSHIP_UNKNOWN')

if __name__ == '__main__':
    unittest.main(verbosity=2)
