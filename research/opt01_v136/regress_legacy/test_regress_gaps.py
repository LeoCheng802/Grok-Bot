# 策略組自測：針對 OPT01 v1.3.1 部分成交機制的「缺口」回歸測試（合成資料、離線）。
# 這些測試描述「期望的更安全行為」；目前版本預期 FAIL，用以證明缺口存在。INFO 測試不判定對錯，只量測。
import sys, json, copy, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_partial_fill as T
from unittest.mock import patch
m, NOW, CL, INST = T.m, T.NOW, T.CL, T.INST

class Base(T.Tests):
    # reuse fixture/setUp; do not re-run inherited tests under this class
    def run(self, result=None):
        if self._testMethodName.startswith('test_gap_') or self._testMethodName.startswith('test_info_'):
            return super().run(result)
        return unittest.TestResult() if result is None else result

class Gaps(Base):
    def test_gap_R1_definitive_reject_distinguished_from_unknown(self):
        # 風險管理(3)/R1：明確拒絕（51065 algoClOrdId 已存在）與「結果不明」目前同一原因，無法分辨也無安全後續
        self.c.submit_mode='rejected'
        r=self.run_manage()
        self.assertTrue(r['halt'])
        reason=r['items'][0].get('reason','')
        self.assertIn('reject', reason, f'reason={reason!r}: 明確拒絕未與不明結果區分')

    def test_gap_R3_dup_algoClOrdId_has_recovery_path(self):
        # 若交易所因 cl+'TS' 已被占用而回 51065，腳本應有不重用原 ID 的受控補救（或至少明確告警），而非永久停在無保護
        orig=self.c.private_req
        def req(method,path,params=None,body_dict=None):
            if method=='POST' and path.endswith('/order-algo') and body_dict.get('algoClOrdId')==CL+'TS':
                self.c.calls.append((method,path,copy.deepcopy(body_dict)))
                return {'code':'1','data':[{'sCode':'51065','sMsg':'algoClOrdId already exists'}]}
            return orig(method,path,params,body_dict)
        self.c.private_req=req
        for _ in range(3):
            self.s=json.loads(m.STATE_FILE.read_text()) if m.STATE_FILE.exists() else self.s
            self.run_manage()
        self.assertTrue(self.c.algos, '3 輪後仍無任何保護單：51065 後無補救路徑，部位永久無保護')

    def test_gap_R2_daily_halt_young_partial_fill_left_unprotected(self):
        # 風險管理(2)：日虧停機撤掉未滿 1 小時的部分成交餘單後，已成交部位沒有 OCO，需等滿 1 小時
        self.c.order['cTime']=str(NOW-1800000); self.c.order['fillTime']=str(NOW-1700000); self.c.pos['cTime']=str(NOW-1700000)
        orig=self.c.private_req
        def req(method,path,params=None,body_dict=None):
            if method=='POST' and path.endswith('/cancel-order') and CL not in (json.loads(m.STATE_FILE.read_text()).get('partial_fill_actions') or {}):
                self.c.calls.append((method,path,copy.deepcopy(body_dict)))
                self.c.order['state']='canceled'; self.c.order['uTime']=str(NOW)
                return {'code':'0','data':[{'sCode':'0','ordId':self.c.order['ordId']}]}
            return orig(method,path,params,body_dict)
        self.c.private_req=req
        m.save_state(self.s)
        with patch.object(m,'check_daily_realized_pnl',return_value=(True,-9999.0,{})):
            m.run_cycle(self.c,'R1',False)          # 第 1 輪：日虧撤餘單
            self.s=json.loads(m.STATE_FILE.read_text())
            m.run_cycle(self.c,'R1',False)          # 第 2 輪
        self.assertGreaterEqual(self.c.count('/cancel-order'),1)
        self.assertTrue(self.c.algos,'部位已成交且餘單已被日虧撤掉，但兩輪後仍無 OCO（需等滿 1 小時）')

    def test_info_window_between_cancel_and_oco(self):
        # 風險管理(4)：量測撤單 POST 與 OCO POST 之間的 API 往返次數（離線 mock，非真實延遲）
        self.run_manage()
        seq=[(mt,p.rsplit('/',1)[-1]) for mt,p,_ in self.c.calls]
        i=next(k for k,(mt,p) in enumerate(seq) if mt=='POST' and p=='cancel-order')
        j=next(k for k,(mt,p) in enumerate(seq) if mt=='POST' and p=='order-algo')
        print('\nINFO calls between cancel and OCO POST:', j-i-1, seq[i:j+1])
        self.assertGreater(j-i-1, 0)

    def test_info_full_fill_race_waits_indefinitely_without_attached_algo(self):
        # R4(資訊)：撤單競態成全成且附掛保護不存在時，連續 10 輪都只等待、不保護
        self.c.race_fill=8175; self.run_manage()
        for _ in range(10): r=self.run_manage()
        print('\nINFO after 10 cycles: halt=%s order-algo POST=%d reason=%s' % (r['halt'],self.c.count('/order-algo'),r['items'][0].get('reason')))
        self.assertEqual(self.c.count('/order-algo'),0)   # 描述現況（PASS 表示現況如此）

if __name__=='__main__': unittest.main(verbosity=2)
