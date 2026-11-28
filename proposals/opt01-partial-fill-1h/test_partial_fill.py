# Synthetic exchange fixtures only; no account identifiers or credentials.
import copy, datetime, importlib.util, json, socket, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
PATH=Path(__file__).resolve().with_name('OPT01_Short.py')
spec=importlib.util.spec_from_file_location('opt01_partial',PATH)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def deny(*a,**kw): raise AssertionError('Real network prohibited')
socket.socket.connect=deny
NOW=1795892400000
CL='OP01R12026112808020800000001'
INST='TEST-USDT-SWAP'
class Exchange:
    has_auth=True
    def __init__(self,state):
        self.state=state;self.calls=[];self.algos=[];self.extra_orders=[];self.fail_query=False
        self.cancel_mode='normal';self.submit_mode='normal';self.race_fill=None;self.position_mode='short'
        self.order={'instId':INST,'clOrdId':CL,'ordId':'1000000000000000001','state':'partially_filled',
                    'side':'sell','posSide':'short','tdMode':'cross','ordType':'post_only','sz':'8175','accFillSz':'1936',
                    'px':'0.03587','cTime':str(NOW-7200000),'fillTime':str(NOW-7000000),'uTime':str(NOW-7000000)}
        self.pos={'instId':INST,'posId':'synthetic-position-1','posSide':'short','pos':'1936','mgnMode':'cross','cTime':str(NOW-7000000)}
        self.last='0.035';self.position_present=True;self.bad_algo_visibility=False
    def protective(self):
        return {'instId':INST,'algoClOrdId':CL+'TS','algoId':'algo-1','state':'live','ordType':'oco',
                'tdMode':'cross','side':'buy','posSide':self.order['posSide'],'sz':self.pos['pos'].lstrip('-'),
                'tpTriggerPx':'0.03407','slTriggerPx':'0.03766','tpOrdPx':'-1','slOrdPx':'-1',
                'tpTriggerPxType':'last','slTriggerPxType':'last','reduceOnly':'true'}
    def public_get(self,path,params=None):
        self.calls.append(('GET',path,params));assert path=='/api/v5/market/ticker'
        return {'code':'0','data':[{'instId':INST,'last':self.last,'ts':str(NOW)}]}
    def private_req(self,method,path,params=None,body_dict=None):
        self.calls.append((method,path,copy.deepcopy(body_dict if body_dict is not None else params)))
        if method=='POST':
            persisted=json.loads(m.STATE_FILE.read_text())['partial_fill_actions'][CL]
            if path.endswith('/cancel-order'):
                assert persisted['status']=='CANCEL_REQUESTED'
                if self.cancel_mode=='delayed':return {'code':'0','data':[{'sCode':'0'}]}
                if self.cancel_mode=='rejected':return {'code':'1','data':[{'sCode':'50000'}]}
                self.order['state']='canceled';self.order['uTime']=str(NOW)
                if self.race_fill is not None:
                    self.order['accFillSz']=str(self.race_fill);self.pos['pos']=str(self.race_fill)
                    if self.race_fill==8175:self.order['state']='filled'
                if self.cancel_mode=='timeout':return {'code':'error','transport_error':True,'data':[]}
                return {'code':'0','data':[{'sCode':'0','ordId':self.order['ordId']}]}
            if path.endswith('/order-algo'):
                assert persisted['status']=='PROTECTION_SUBMITTING'
                assert persisted['protection_payload']==body_dict
                if self.submit_mode=='crash':raise RuntimeError('simulated crash')
                if self.submit_mode in ('normal','timeout_accepted'):
                    self.algos.append({**copy.deepcopy(body_dict),'state':'live','algoId':'algo-1'})
                if self.submit_mode in ('timeout','timeout_accepted'):
                    return {'code':'error','transport_error':True,'data':[]}
                if self.submit_mode=='rejected':return {'code':'1','data':[{'sCode':'51000','sMsg':'rejected'}]}
                return {'code':'0','data':[{'sCode':'0','algoId':'algo-1','algoClOrdId':CL+'TS'}]}
            raise AssertionError(path)
        assert method=='GET'
        if path.endswith('/positions'):
            data=[self.pos] if self.position_present else []
        elif path.endswith('/orders-pending'):
            data=([self.order] if self.order['state'] in ('live','partially_filled') else [])+self.extra_orders
        elif path.endswith('/orders-algo-pending'):
            data=[] if self.bad_algo_visibility else [a for a in self.algos if a['ordType']==params['ordType']]
        elif path.endswith('/order'):
            if self.fail_query:return {'code':'error','data':[]}
            data=[self.order]
        elif path.endswith('/orders-history'):
            data=([self.order] if self.order['state'] not in ('live','partially_filled') else [])
        elif path.endswith('/order-algo'):
            data=self.algos
            if not data:return {'code':'51603','data':[]}
        elif path.endswith('/positions-history'):data=[]
        elif path.endswith('/config'):data=[{'posMode':'long_short_mode'}]
        else:raise AssertionError(path)
        return {'code':'0','data':copy.deepcopy(data)}
    def count(self,suffix):return sum(1 for method,path,_ in self.calls if method=='POST' and path.endswith(suffix))
class Tests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        m.STATE_FILE=Path(self.t.name)/'state.json';m.LOG_FILE=Path(self.t.name)/'test.log';m.LOCK_FILE=Path(self.t.name)/'lock'
        m._STATE_READ_ONLY=False;m.ENABLE_PARTIAL_FILL_TIMEOUT=True
        m.now_ms=lambda:NOW;m.now_taipei=lambda:datetime.datetime.fromtimestamp(NOW/1000,m.TZ_TAIPEI)
        self.sleep=patch.object(m.time,'sleep',lambda _:None);self.sleep.start();self.addCleanup(self.sleep.stop)
        self.s=m._empty_state()
        plan={'clOrdId':CL,'ordId':'1000000000000000001','instId':INST,'strategy_family':'OPT01','status':'ACKED',
              'created_ms':NOW-7200000,'px':'0.03587','sz':'8175','tp_px':'0.03407','sl_px':'0.03766','profile':'R1','owner_prefix':'OP01R1'}
        self.s['ledger'][CL]=copy.deepcopy(plan);self.s['intents'][CL]=copy.deepcopy(plan)
        self.c=Exchange(self.s);m.save_state(self.s)
    def run_manage(self,dry=False):
        rec=m.reconcile_account(self.c,self.s)
        return m.manage_partial_fill_timeout(self.c,self.s,rec,dry)
    def test_partial_cancel_protect_original_price_actual_size(self):
        r=self.run_manage();self.assertFalse(r['halt'],r);self.assertEqual(r['protection_verified'],1)
        self.assertEqual(self.c.count('/cancel-order'),1);self.assertEqual(self.c.count('/order-algo'),1)
        payload=next(v for method,path,v in self.c.calls if method=='POST' and path.endswith('/order-algo'))
        self.assertEqual(payload['sz'],'1936');self.assertEqual(payload['tpTriggerPx'],'0.03407');self.assertEqual(payload['slTriggerPx'],'0.03766')
        self.assertEqual(payload['ordType'],'oco');self.assertTrue(payload['reduceOnly']);self.assertTrue(payload['cxlOnClosePos'])
        posts=[p for method,p,_ in self.c.calls if method=='POST'];self.assertEqual(posts,['/api/v5/trade/cancel-order','/api/v5/trade/order-algo'])
    def test_before_deadline_no_write(self):
        self.c.order['cTime']=str(NOW-3599999)
        r=self.run_manage();self.assertEqual(r['items'],[]);self.assertEqual(self.c.count('/cancel-order'),0)
    def test_deadline_counts_from_order_creation(self):
        self.c.order['cTime']=str(NOW-3600000);self.c.order['fillTime']=str(NOW-1000);self.c.pos['cTime']=str(NOW-1000)
        r=self.run_manage();self.assertFalse(r['halt'],r);self.assertEqual(self.c.count('/cancel-order'),1)
    def test_unfilled_keeps_old_expiry(self):
        self.c.order.update(state='live',accFillSz='0');self.c.position_present=False
        r=self.run_manage();self.assertEqual(r['items'],[]);self.assertEqual(self.c.count('/cancel-order'),0)
    def test_check_no_post_no_state_changes(self):
        rec=m.reconcile_account(self.c,self.s)
        before=m.STATE_FILE.read_bytes();s=copy.deepcopy(self.s)
        r=m.manage_partial_fill_timeout(self.c,self.s,rec,True);self.assertEqual(r['dry_run'],1);self.assertEqual(self.c.count('/cancel-order'),0);self.assertEqual(self.c.count('/order-algo'),0)
        self.assertEqual(before,m.STATE_FILE.read_bytes());self.assertEqual(s,self.s)
    def test_cancel_ack_not_final_does_not_protect(self):
        self.c.cancel_mode='delayed';r=self.run_manage();self.assertTrue(r['halt']);self.assertEqual(self.c.count('/order-algo'),0)
        self.assertEqual(r['items'][0]['reason'],'cancel_not_final')
    def test_cancel_failure_keeps_halt(self):
        self.c.cancel_mode='rejected';r=self.run_manage();self.assertTrue(r['halt']);self.assertEqual(self.c.count('/order-algo'),0)
    def test_cancel_timeout_but_verified_terminal_can_protect(self):
        self.c.cancel_mode='timeout';r=self.run_manage();self.assertFalse(r['halt'],r);self.assertEqual(self.c.count('/order-algo'),1)
    def test_more_fills_during_cancel_use_new_size(self):
        self.c.race_fill=2000;r=self.run_manage();self.assertFalse(r['halt'],r);self.assertEqual(self.c.algos[0]['sz'],'2000')
    def test_full_fill_race_no_duplicate(self):
        self.c.race_fill=8175;r=self.run_manage();self.assertTrue(r['halt']);self.assertEqual(self.c.count('/order-algo'),0)
        self.c.algos=[self.c.protective()];r=self.run_manage();self.assertFalse(r['halt'],r);self.assertEqual(r['protection_verified'],1)
    def test_existing_protection_no_duplicate(self):
        self.c.algos=[self.c.protective()];r=self.run_manage();self.assertFalse(r['halt'],r);self.assertEqual(self.c.count('/cancel-order'),1);self.assertEqual(self.c.count('/order-algo'),0)
    def test_existing_manual_protection_not_touched(self):
        a=self.c.protective();a['algoClOrdId']='manual';self.c.algos=[a]
        r=self.run_manage();self.assertTrue(r['halt']);self.assertEqual(self.c.count('/order-algo'),0);self.assertEqual(self.c.algos,[a])
    def test_timeout_unknown_never_resubmitted(self):
        self.c.submit_mode='timeout';r=self.run_manage();self.assertTrue(r['halt'])
        self.s=json.loads(m.STATE_FILE.read_text());r=self.run_manage();self.assertTrue(r['halt']);self.assertEqual(self.c.count('/order-algo'),1)
    def test_timeout_accepted_visible_verifies_without_retry(self):
        self.c.submit_mode='timeout_accepted';r=self.run_manage();self.assertFalse(r['halt'],r)
        r=self.run_manage();self.assertFalse(r['halt']);self.assertEqual(self.c.count('/order-algo'),1)
    def test_crash_after_durable_intent_never_resubmitted(self):
        self.c.submit_mode='crash'
        with self.assertRaises(RuntimeError):self.run_manage()
        self.s=json.loads(m.STATE_FILE.read_text());self.c.submit_mode='normal'
        r=self.run_manage();self.assertTrue(r['halt']);self.assertEqual(self.c.count('/order-algo'),1)
    def test_rejected_protection_no_retry_storm(self):
        self.c.submit_mode='rejected';r=self.run_manage();self.assertTrue(r['halt'])
        r=self.run_manage();self.assertTrue(r['halt']);self.assertEqual(self.c.count('/order-algo'),1)
    def test_restart_after_cancel_can_resume(self):
        self.c.cancel_mode='delayed';self.run_manage();self.s=json.loads(m.STATE_FILE.read_text())
        self.c.order['state']='canceled';self.c.order['uTime']=str(NOW)
        r=self.run_manage();self.assertFalse(r['halt'],r);self.assertEqual(self.c.count('/cancel-order'),1)
    def test_position_closed_no_new_protection(self):
        self.c.position_present=False;r=self.run_manage();self.assertFalse(r['halt'],r);self.assertEqual(self.c.count('/order-algo'),0)
    def test_external_order_not_managed(self):
        self.c.order['clOrdId']='external';self.c.position_present=False
        r=self.run_manage();self.assertEqual(r['items'],[]);self.assertEqual(self.c.count('/cancel-order'),0)
    def test_size_exceeds_known_fills_blocks_protection(self):
        self.c.pos['pos']='2500';r=self.run_manage();self.assertTrue(r['halt']);self.assertEqual(self.c.count('/order-algo'),0)
    def test_price_crossed_no_reprice_or_market_close(self):
        self.c.last='0.033';r=self.run_manage();self.assertTrue(r['halt']);self.assertEqual(self.c.count('/order-algo'),0)
        self.assertEqual(r['items'][0]['reason'],'original_trigger_already_crossed')
    def test_conflicting_original_plan_no_trade(self):
        self.s['intents'][CL]['tp_px']='0.03';r=self.run_manage();self.assertTrue(r['halt']);self.assertEqual(self.c.count('/cancel-order'),0)
    def test_temporary_parent_query_failure_can_recover(self):
        self.s['ledger'][CL]['protection_unverified']=True;self.c.fail_query=True
        with patch.object(m,'reconcile_account',return_value={'family_pending':[],'ok':True}):
            r=m.manage_partial_fill_timeout(self.c,self.s,{'family_pending':[],'ok':True},False)
        self.assertTrue(r['halt']);self.assertFalse(self.s.get('partial_fill_actions'))
        self.c.fail_query=False;r=self.run_manage();self.assertFalse(r['halt'],r)
    def test_net_mode_reduce_only(self):
        self.c.order['posSide']='net';self.c.pos.update(posSide='net',pos='-1936')
        r=self.run_manage();self.assertFalse(r['halt'],r);self.assertEqual(self.c.algos[0]['posSide'],'net');self.assertTrue(self.c.algos[0]['reduceOnly'])
    def test_protection_verification_duplicate_rows_not_double_counted(self):
        p=self.c.protective();p['sz']='1000'
        self.assertFalse(m._partial_matching_protection({'algos':[p,p]},self.s['ledger'][CL],self.c.pos))
    def test_main_manages_even_when_daily_pnl_unknown(self):
        m.save_state(self.s)
        with patch.object(m,'check_daily_realized_pnl',return_value=(False,None,{'halt_reason':'HALT_PNL_UNKNOWN','error':'cross_day_baseline_missing'})):
            r=m.run_cycle(self.c,'R1',False)
        self.assertEqual(r['status'],'HALT_PNL_UNKNOWN',r);self.assertTrue(r['protection']['verified']);self.assertEqual(r['placed'],0)
        self.assertEqual(self.c.count('/order-algo'),1)
    def test_main_check_does_not_cancel_or_create(self):
        m.save_state(self.s);before=m.STATE_FILE.read_bytes();r=m.run_cycle(self.c,'R1',True)
        self.assertEqual(r['status'],'HALT_PROTECTION_UNVERIFIED',r)
        self.assertEqual(self.c.count('/order-algo'),0);self.assertEqual(self.c.count('/cancel-order'),0)
        self.assertEqual(before,m.STATE_FILE.read_bytes())
    def test_repeated_success_and_restart_no_extra_requests(self):
        self.run_manage();self.s=json.loads(m.STATE_FILE.read_text());r=self.run_manage()
        self.assertFalse(r['halt']);self.assertEqual(self.c.count('/order-algo'),1);self.assertEqual(self.c.count('/cancel-order'),1)
    def test_state_save_failure_prevents_cancel(self):
        with patch.object(m,'save_state',side_effect=OSError('disk failure')):
            with self.assertRaises(OSError):self.run_manage()
        self.assertEqual(self.c.count('/cancel-order'),0);self.assertEqual(self.c.count('/order-algo'),0)
    def test_existing_single_leg_not_duplicated(self):
        a=self.c.protective();a['ordType']='conditional';a['tpTriggerPx']='';a['tpOrdPx']='';self.c.algos=[a]
        r=self.run_manage();self.assertTrue(r['halt']);self.assertEqual(self.c.count('/order-algo'),0)
    def test_changed_position_after_submission_keeps_halt(self):
        original=self.c.private_req
        def request(method,path,params=None,body_dict=None):
            res=original(method,path,params,body_dict)
            if method=='POST' and path.endswith('/order-algo'):
                self.c.pos['pos']='2500'
            return res
        self.c.private_req=request
        r=self.run_manage();self.assertTrue(r['halt']);self.assertEqual(self.c.count('/order-algo'),1)
    def test_delayed_visibility_verifies_next_round_no_resubmit(self):
        self.c.bad_algo_visibility=True;r=self.run_manage();self.assertTrue(r['halt'])
        self.c.bad_algo_visibility=False;r=self.run_manage();self.assertFalse(r['halt'],r);self.assertEqual(self.c.count('/order-algo'),1)
    def test_own_other_pending_entry_blocks_protection(self):
        other={**self.c.order,'ordId':'another','clOrdId':'external','accFillSz':'0','state':'live'}
        self.c.extra_orders=[other]
        r=self.run_manage();self.assertTrue(r['halt']);self.assertEqual(self.c.count('/order-algo'),0)
if __name__=='__main__':unittest.main(verbosity=2)
