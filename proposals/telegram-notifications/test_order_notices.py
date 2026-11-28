"""Synthetic, offline order lifecycle notification tests. No exchange writes/network.
Usage: python test_order_notices.py /path/OPT01_Short.py /path/Long02.py
Long02 needs the unchanged original long02_risk.py beside it.
"""
import os, socket, sys, tempfile, unittest, sqlite3, importlib.util, time
from pathlib import Path
from unittest.mock import Mock, patch
SHORT,LONG=map(Path,sys.argv[1:3]);del sys.argv[1:3]
def deny(*a,**k):raise AssertionError('Real network prohibited')
socket.socket.connect=deny
for key in list(os.environ):
    if any(word in key.upper() for word in ('TOKEN','SECRET','PASSPHRASE','API_KEY','TG_CHAT','TELEGRAM')):os.environ.pop(key)
def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
S,L=load(SHORT,'order_short'),load(LONG,'order_long')
SETTINGS={'TG_TOKEN':'synthetic-token','TG_CHAT':'synthetic-chat'}
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.rs=[];self.addCleanup(self.close)
        S.TG_REPORTER=L.TG_REPORTER=None
    def close(self):
        for r in self.rs:r.db.close()
        S.TG_REPORTER=L.TG_REPORTER=None
    def reporter(self,m):
        r=m._TelegramReporter(self.tmp.name,SETTINGS,'空單' if m is S else '多單',Mock(),worker=False);self.rs.append(r);m.TG_REPORTER=r;return r
    def row(self,r,**changes):
        return dict(dict(ordId='o1',clOrdId='OP01R12026112808020800000001' if r.name=='空單' else 'cid',
                         instId='TEST-USDT-SWAP',side='sell' if r.name=='空單' else 'buy',posSide='short' if r.name=='空單' else 'long',
                         tdMode='cross',sz='10',accFillSz='0',px='1.23',state='live',
                         cTime=str(r.order_notices_started_ms+1),uTime=str(r.order_notices_started_ms+2)),**changes)
    def records(self,r):return r.db.execute('select id,body from outbox order by rowid').fetchall()
    def due(self,r):
        with r.db:r.db.execute('update order_notices set next_check=0')
    def test_accepted_once_per_order_even_same_prices(self):
        for m in (S,L):
            r=self.reporter(m);row=self.row(r);r.observe_order(row);r.observe_order(row)
            r.observe_order(dict(row,ordId='o2',clOrdId='another'))
            self.assertEqual([x[0] for x in self.records(r)],['accepted:o1','accepted:o2'])
            self.assertIn('尚未確認成交',self.records(r)[0][1]);self.assertIn('1.23',self.records(r)[0][1])
    def test_ack_does_not_claim_cancel_complete(self):
        for m in (S,L):
            r=self.reporter(m);row=self.row(r);r.observe_order(row,reason='逾時',cancel_started=True);r.cancel_reply(row,True);r.cancel_reply(row,True)
            self.assertEqual(len(self.records(r)),2);self.assertIn('等待確認',self.records(r)[1][1]);self.assertNotIn('撤單已確認',self.records(r)[1][1])
            self.assertEqual(r.db.execute('select terminal from order_notices').fetchone()[0],0)
    def test_partial_canceled_actual_remaining_once(self):
        for m in (S,L):
            r=self.reporter(m);row=self.row(r);r.observe_order(row,reason='部分成交逾時',cancel_started=True)
            end=dict(row,state='canceled',accFillSz='3');m._telegram_order(end);m._telegram_order(end)
            canceled=[text for key,text in self.records(r) if key.startswith('canceled:')]
            self.assertEqual(len(canceled),1);self.assertIn('已成交 3 張｜已撤回 7 張',canceled[0]);self.assertIn('部分成交逾時',canceled[0])
    def test_fill_racing_cancel_is_not_reported_canceled(self):
        for m in (S,L):
            r=self.reporter(m);row=self.row(r);r.observe_order(row,reason='逾時',cancel_started=True)
            m._telegram_order(dict(row,state='filled',accFillSz='10'))
            keys=[k for k,_ in self.records(r)];self.assertIn('cancel-filled:o1',keys);self.assertNotIn('canceled:o1',keys)
    def test_restart_keeps_pending_cancel_and_deduplicates(self):
        for m in (S,L):
            r=self.reporter(m);row=self.row(r);r.observe_order(row,reason='逾時',cancel_started=True);r.cancel_reply(row,True)
            new=self.reporter(m);self.due(new);fetch=Mock(return_value=dict(row,state='canceled'))
            new.poll_orders(fetch);self.due(new);new.poll_orders(fetch)
            self.assertEqual(fetch.call_count,1);self.assertEqual([k for k,_ in self.records(new)].count('canceled:o1'),1)
    def test_missing_order_is_unknown_not_canceled(self):
        for m in (S,L):
            r=self.reporter(m);r.observe_order(self.row(r),reason='逾時',cancel_started=True);self.due(r)
            r.poll_orders(Mock(return_value=None));self.assertNotIn('canceled:o1',[k for k,_ in self.records(r)])
            self.assertEqual(r.db.execute('select terminal from order_notices').fetchone()[0],0)
    def test_foreign_identity_rejected(self):
        for m in (S,L):
            r=self.reporter(m);row=self.row(r);r.observe_order(row);self.due(r)
            r.poll_orders(Mock(return_value=dict(row,state='canceled',clOrdId='foreign')))
            self.assertEqual(len(self.records(r)),1)
    def test_first_upgrade_avoids_old_accept_cancel_spam(self):
        for m in (S,L):
            r=self.reporter(m);old=str(r.order_notices_started_ms-10000)
            r.observe_order(self.row(r,cTime=old,uTime=old,state='canceled'));self.assertEqual(self.records(r),[])
    def test_preexisting_pending_order_future_cancellation_reported(self):
        for m in (S,L):
            r=self.reporter(m);row=self.row(r,cTime=str(r.order_notices_started_ms-10000))
            r.observe_order(row);self.assertEqual(self.records(r),[]);self.due(r)
            r.poll_orders(Mock(return_value=dict(row,state='canceled')))
            self.assertEqual([k for k,_ in self.records(r)],['canceled:o1'])
            self.assertIn('原因未確認',self.records(r)[0][1])
    def test_query_budget_and_throttle(self):
        for m in (S,L):
            r=self.reporter(m)
            for i in range(8):r.observe_order(self.row(r,ordId=str(i),clOrdId=str(i)))
            self.due(r);fetch=Mock(side_effect=RuntimeError('unavailable'));r.poll_orders(fetch);self.assertEqual(fetch.call_count,3)
            r.poll_orders(fetch);self.assertEqual(fetch.call_count,6);r.poll_orders(fetch);self.assertEqual(fetch.call_count,8)
            r.poll_orders(fetch);self.assertEqual(fetch.call_count,8)
    def test_cancel_invalid_quantity_never_claims_complete(self):
        for m in (S,L):
            r=self.reporter(m)
            for qty in ('',None,'NaN','-1','11'):
                r.observe_order(self.row(r,state='canceled',accFillSz=qty))
            self.assertNotIn('canceled:o1',[k for k,_ in self.records(r)])
    def test_cancel_timeout_remains_pending_then_confirmed(self):
        for m in (S,L):
            r=self.reporter(m);row=self.row(r);r.observe_order(row,reason='逾時',cancel_started=True);r.cancel_reply(row,False)
            self.assertIn('撤單未確認',self.records(r)[1][1]);self.due(r)
            r.poll_orders(Mock(return_value=dict(row,state='canceled')));self.assertIn('canceled:o1',[k for k,_ in self.records(r)])
    def test_reporter_failure_does_not_raise(self):
        for m in (S,L):
            r=self.reporter(m);r.db.close();m._telegram_order_event('observe_order',self.row(r));m._telegram_order_event('cancel_reply',self.row(r),True)
    def test_disabled_reports_do_not_query(self):
        for m in (S,L):
            r=m._TelegramReporter(self.tmp.name,{},'空單' if m is S else '多單',Mock(),worker=False)
            fetch=Mock();r.poll_orders(fetch);fetch.assert_not_called()
    def long_manager(self,r,response=None):
        db=sqlite3.connect(':memory:');self.addCleanup(db.close)
        db.executescript("create table accepted_orders(cid text,ord_id text);create table orders(id text,inst text,phase text);insert into accepted_orders values('cid','o1');insert into orders values('cid','TEST-USDT-SWAP','active');")
        mgr=object.__new__(L.Manager);mgr.db=db;mgr.api=Mock();mgr.api.call.return_value=response or [{'ordId':'o1','sCode':'0'}];return mgr
    def test_long_cancel_ack_and_foreign_guard(self):
        r=self.reporter(L);mgr=self.long_manager(r);row=self.row(r)
        mgr.cancel(row['instId'],[row],reason='風控')
        self.assertIn('cancel-ack:o1',[k for k,_ in self.records(r)])
        with self.assertRaises(L.APIError):mgr.cancel(row['instId'],[dict(row,ordId='external')])
        self.assertEqual(mgr.api.call.call_count,1)
    def test_long_cancel_exception_propagates_original_guard(self):
        r=self.reporter(L);mgr=self.long_manager(r);mgr.api.call.side_effect=L.APIError('fake refusal');row=self.row(r)
        with self.assertRaises(L.APIError):mgr.cancel(row['instId'],[row])
        self.assertIn('cancel-unknown:o1',[k for k,_ in self.records(r)]);self.assertNotIn('canceled:o1',[k for k,_ in self.records(r)])
    def short_state(self,row):
        state=S._empty_state();state['ledger'][row['clOrdId']]={**row,'strategy_family':'OPT01','status':'ACKED'};return state
    def test_short_ttl_hook_and_dry_run(self):
        r=self.reporter(S);row=self.row(r,cTime=str(S.now_ms()-S.TTL_MS-1));state=self.short_state(row);api=Mock();api.private_req.return_value={'code':'0','data':[{'sCode':'0','ordId':'o1'}]}
        with patch.object(S,'save_state'),patch.object(S,'log'):
            S.cancel_expired_family_orders(api,[row],True,state);api.private_req.assert_not_called();self.assertEqual(self.records(r),[])
            S.cancel_expired_family_orders(api,[row],False,state)
        self.assertIn('cancel-ack:o1',[k for k,_ in self.records(r)]);self.assertIn('有效期限',self.records(r)[0][1])
    def test_short_daily_loss_hook(self):
        r=self.reporter(S);row=self.row(r);state=self.short_state(row);api=Mock();api.private_req.return_value={'code':'0','data':[{'sCode':'0','ordId':'o1'}]}
        with patch.object(S,'save_state'),patch.object(S,'log'):
            S.cancel_family_entries_on_daily_halt(api,[row],False,state)
        self.assertIn('虧損限制',self.records(r)[1][1]);self.assertIn('cancel-ack:o1',[k for k,_ in self.records(r)])
    def test_reconciliation_uses_exact_order_get_only(self):
        for m in (S,L):
            r=self.reporter(m);row=self.row(r);r.observe_order(row);self.due(r);api=Mock()
            if m is S:api.private_req.return_value={'code':'0','data':[dict(row,state='canceled')]}
            else:api.call.return_value=[dict(row,state='canceled')]
            m._telegram_poll_orders(api)
            if m is S:
                args=api.private_req.call_args.args;self.assertEqual(args,('GET','/api/v5/trade/order',{'instId':row['instId'],'ordId':'o1'}))
            else:self.assertEqual(api.call.call_args.args,('trade/order',{'instId':row['instId'],'ordId':'o1'}))
            self.assertIn('canceled:o1',[k for k,_ in self.records(r)])
    def test_upgrade_preserves_existing_outbox_and_fill_marks(self):
        for m in (S,L):
            r=self.reporter(m)
            with r.db:
                r.db.execute('drop table order_notices')
                r.db.execute("delete from meta where k='order_notices_started_ms'")
                r.db.execute("insert into fill_marks values('existing','3')")
                r.db.execute("insert into outbox values('old-message','retained','sent',0,0,'77')")
            newer=self.reporter(m)
            self.assertEqual(newer.db.execute('select qty from fill_marks').fetchone()[0],'3')
            self.assertEqual(newer.db.execute('select status,message_id from outbox').fetchone(),('sent','77'))
    def test_short_wrong_receipt_does_not_report_accepted(self):
        r=self.reporter(S);row=self.row(r,cTime=str(S.now_ms()-S.TTL_MS-1));state=self.short_state(row)
        api=Mock();api.private_req.return_value={'code':'0','data':[{'sCode':'0','ordId':'another-order'}]}
        with patch.object(S,'save_state'),patch.object(S,'log'):
            S.cancel_expired_family_orders(api,[row],False,state)
        self.assertNotIn('cancel-ack:o1',[k for k,_ in self.records(r)])
        self.assertIn('cancel-unknown:o1',[k for k,_ in self.records(r)])
    def test_long_malformed_receipt_does_not_change_trading_return(self):
        r=self.reporter(L);mgr=self.long_manager(r);mgr.api.call.return_value=None
        self.assertIsNone(mgr.cancel('TEST-USDT-SWAP',[self.row(r)]))
        self.assertIn('cancel-unknown:o1',[k for k,_ in self.records(r)])

if __name__=='__main__':unittest.main(verbosity=2)
