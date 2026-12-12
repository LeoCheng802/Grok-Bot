"""Offline notification regression. Usage: python test_telegram.py SHORT LONG
LONG requires its existing long02_risk.py next to it. No live credentials/network.
"""
import contextlib, copy, importlib.util, io, json, os, socket, sqlite3, sys, tempfile, time, unittest
from pathlib import Path
from unittest.mock import Mock, patch
from decimal import Decimal
SHORT, LONG = map(Path, sys.argv[1:3]); del sys.argv[1:3]
def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
S=load(SHORT,'telegram_short');L=load(LONG,'telegram_long')
MODULES=(S,L)
SETTINGS={'TG_TOKEN':'synthetic-token','TG_CHAT':'synthetic-chat'}
ROW={'ordId':'synthetic-order','instId':'TEST-USDT-SWAP','accFillSz':'2','sz':'10','avgPx':'0.123','fillTime':'1','side':'sell','posSide':'short'}
class Notifications(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.env=patch.dict(os.environ,{},clear=True);self.env.start();self.addCleanup(self.env.stop)
        self.net=patch.object(socket.socket,'connect',side_effect=AssertionError('Real network prohibited'));self.net.start();self.addCleanup(self.net.stop)
        self.reporters=[];self.addCleanup(self.close)
    def close(self):
        for reporter in self.reporters:
            if getattr(reporter,'db',None):reporter.db.close()
        S.TG_REPORTER=L.TG_REPORTER=None
    def reporter(self,m,settings=None,root=None):
        directory=Path(root or self.temp.name)/('long' if m is L else 'short');directory.mkdir(exist_ok=True)
        r=m._TelegramReporter(directory,SETTINGS if settings is None else settings,'多單' if m is L else '空單',Mock(),worker=False)
        self.reporters.append(r);return r
    def row(self,r,**kwargs):return dict(ROW,fillTime=str(r.started_ms+1000),**kwargs)
    def events(self,r):return r.db.execute('select id,body,status,attempts,next_try from outbox order by rowid').fetchall()
    def test_incremental_fill_persists_across_restart(self):
        for m in MODULES:
            r=self.reporter(m);row=self.row(r);r.order(row);r.order(row)
            self.assertEqual(len(self.events(r)),1)
            newer=self.reporter(m);newer.order(dict(row,accFillSz='2.0'));self.assertEqual(len(self.events(r)),1)
            newer.order(dict(row,accFillSz='10'));self.assertEqual(len(self.events(r)),2)
            self.assertIn('全部成交',self.events(r)[1][1]);self.assertIn('累計成交 10 張',self.events(r)[1][1])
            newer.order(dict(row,accFillSz='1'));self.assertEqual(len(self.events(r)),2)
    def test_initial_history_is_baseline_not_spam(self):
        for m in MODULES:
            r=self.reporter(m);r.order(dict(ROW,fillTime=str(r.started_ms-1)))
            r.closed('old','TEST',1,r.started_ms-1);self.assertEqual(self.events(r),[])
            r.order(self.row(r,accFillSz='3'));self.assertEqual(len(self.events(r)),1)
    def test_restart_keeps_unobserved_post_start_fill(self):
        for m in MODULES:
            r=self.reporter(m);cutoff=r.started_ms
            with patch.object(m.time,'time',return_value=(cutoff+10000)/1000):newer=self.reporter(m)
            newer.order(dict(ROW,fillTime=str(cutoff+1000)))
            self.assertEqual(len(self.events(newer)),1)
    def test_close_is_distinct_from_fill_and_deduplicated(self):
        for m in MODULES:
            r=self.reporter(m);r.order(self.row(r));r.closed('position1','TEST',Decimal('12.345'),r.started_ms+1)
            r.closed('position1','TEST',Decimal('12.345'),r.started_ms+1)
            self.assertEqual(len(self.events(r)),2);self.assertIn('+12.34 USDT',self.events(r)[1][1])
            self.assertIn('本次持倉淨損益',self.events(r)[1][1])
    def test_malformed_amounts_and_unfilled_orders_do_not_notify(self):
        for m in MODULES:
            r=self.reporter(m)
            for value in ('0','-1','NaN','Infinity','11','bad'):
                r.order(self.row(r,accFillSz=value))
            r.closed('bad','TEST','NaN',r.started_ms+1)
            self.assertEqual(self.events(r),[])
    def test_429_retry_after_and_success_receipt(self):
        for m in MODULES:
            r=self.reporter(m);r.order(self.row(r));r._send=Mock(return_value={'ok':False,'description':'rate limit','parameters':{'retry_after':90}})
            before=time.time();self.assertTrue(r._drain_one());row=self.events(r)[0]
            self.assertEqual(row[2:4],('pending',1));self.assertGreaterEqual(row[4],before+90)
            self.assertFalse(r._drain_one());self.assertEqual(r._send.call_count,1)
            with r.db:r.db.execute('update outbox set next_try=0')
            r._send=Mock(return_value={'ok':True,'result':{'message_id':77}});r._drain_one()
            self.assertEqual(self.events(r)[0][2],'sent');self.assertFalse(r._drain_one())
    def test_missing_receipt_stays_pending(self):
        for m in MODULES:
            r=self.reporter(m);r.order(self.row(r));r._send=Mock(return_value={'ok':True,'result':{}})
            r._drain_one();self.assertEqual(self.events(r)[0][2],'pending')
    def test_expired_inflight_lease_recovers(self):
        for m in MODULES:
            r=self.reporter(m);r.order(self.row(r))
            with r.db:r.db.execute("update outbox set status='sending',next_try=0")
            new=self.reporter(m);new._send=Mock(return_value={'ok':True,'result':{'message_id':77}})
            new._drain_one();self.assertEqual(self.events(r)[0][2],'sent')
    def test_config_aliases_disabled_and_topic(self):
        for m in MODULES:
            r=self.reporter(m,{});self.assertFalse(r.test());r.order(ROW)
            self.assertNotIn('[隱藏]',r.warn.call_args.args[0])
            r=self.reporter(m,{'TELEGRAM_BOT_TOKEN':'alias-token','TELEGRAM_CHAT_ID':'alias-chat','TELEGRAM_MESSAGE_THREAD_ID':'42'})
            r._request=Mock(return_value={'ok':True});r._send('test')
            self.assertEqual(r._request.call_args.args[1],{'chat_id':'alias-chat','text':'test','message_thread_id':42})
    def test_routing_changes_do_not_receive_old_outbox(self):
        for m in MODULES:
            r=self.reporter(m);r.order(self.row(r))
            other=self.reporter(m,dict(SETTINGS,TG_CHAT='other-chat'));self.assertEqual(self.events(other),[])
    def test_test_command_checks_bot_then_sends_without_exchange(self):
        for m in MODULES:
            r=self.reporter(m);r._request=Mock(side_effect=[{'ok':True,'result':{'username':'77_BOT'}},{'ok':True,'result':{'message_id':77}}])
            with patch.object(m,'_init_telegram',return_value=r),patch.object(m,'Exchange' if m is L else 'OkxClient',side_effect=AssertionError('No exchange in Telegram test')):
                if m is S:self.assertEqual(m.main(['--telegram-test']),0)
                else:
                    with patch.object(sys,'argv',['Long02.py','--telegram-test']),self.assertRaises(SystemExit) as ex:m.main()
                    self.assertEqual(ex.exception.code,0)
            self.assertEqual([c.args[0] for c in r._request.call_args_list],['getMe','sendMessage'])
    def test_network_errors_do_not_expose_token(self):
        for m in MODULES:
            r=self.reporter(m)
            with patch.object(m._tg_http,'urlopen',side_effect=OSError('URL '+r.token)):
                self.assertFalse(r.test())
            self.assertNotIn(r.token,str(r.warn.call_args_list))
            r._warn('rejected '+r.token+' '+r.chat)
            self.assertNotIn(r.token,str(r.warn.call_args_list));self.assertNotIn(r.chat,str(r.warn.call_args_list))
    def test_enqueue_has_no_network_and_disk_error_is_nonfatal(self):
        for m in MODULES:
            r=self.reporter(m);r._request=Mock(side_effect=AssertionError('No network on caller thread'))
            r.order(self.row(r));r.closed('p','TEST',1,r.started_ms+1);r.notice('notice')
            r._request.assert_not_called();r.db.close()
            r.order(self.row(r,accFillSz='3'));r.closed('p2','TEST',1,r.started_ms+1)
    def test_hooks_cannot_propagate_reporter_failures(self):
        for m in MODULES:
            m.TG_REPORTER=Mock();m.TG_REPORTER.order.side_effect=RuntimeError('disk error');m.TG_REPORTER.closed.side_effect=RuntimeError('disk error')
            m._telegram_order(ROW);m._telegram_close('p','TEST',1,1)
    def test_long_ownership_excludes_foreign_order(self):
        r=self.reporter(L);L.TG_REPORTER=r
        db=sqlite3.connect(':memory:');self.addCleanup(db.close)
        db.execute('create table accepted_orders(cid text,ord_id text)');db.execute("insert into accepted_orders values('cid','synthetic-order')")
        manager=object.__new__(L.Manager);manager.db=db;manager.pos_side='long';manager.final_fills={}
        order=dict(self.row(r),clOrdId='cid',side='buy',posSide='long',tdMode='cross',state='partially_filled')
        manager.api=Mock();manager.api.call.return_value=[dict(order,ordId='foreign')]
        orders={'cid':('cid','TEST-USDT-SWAP',0,0,'active',0)};position={'pos':'2','avgPx':'0.123'}
        self.assertFalse(manager.owns_position('TEST-USDT-SWAP',orders,position));self.assertEqual(self.events(r),[])
        manager.api.call.return_value=[order];self.assertTrue(manager.owns_position('TEST-USDT-SWAP',orders,position))
        self.assertEqual(len(self.events(r)),1)
    def test_long_close_repeats_do_not_duplicate_or_hide_after_booked(self):
        r=self.reporter(L);L.TG_REPORTER=r;manager=object.__new__(L.Manager)
        manager._cycle_since=Mock(return_value=42);manager._exchange_cycle_pnl=Mock(return_value={'net':Decimal('5'),'ts':r.started_ms+1})
        manager.pos_side='long';manager._book_events=Mock();manager.ledger=Mock();manager.ledger.close_cycle.return_value=False;manager.record=Mock()
        self.assertTrue(manager._record_close('TEST',{}));self.assertTrue(manager._record_close('TEST',{}))
        self.assertEqual(len(self.events(r)),1)
    def test_long_unverified_close_does_not_notify(self):
        r=self.reporter(L);L.TG_REPORTER=r;manager=object.__new__(L.Manager)
        manager._cycle_since=Mock(return_value=42);manager._exchange_cycle_pnl=Mock(return_value=None);manager.record=Mock()
        with patch.object(L,'log'):
            self.assertFalse(manager._record_close('TEST',{}))
        self.assertEqual(self.events(r),[])
    def test_init_failure_does_not_stop_live_caller(self):
        for m in MODULES:
            with patch.object(m,'_TelegramReporter',side_effect=OSError('disk error')),patch.object(m,'log'):
                self.assertIsNone(m._init_telegram(worker=False))
                self.assertIsNone(m.TG_REPORTER)

    def test_short_ownership_excludes_foreign_order(self):
        r=self.reporter(S);S.TG_REPORTER=r
        cl='OP01R12026112808020800000001';inst=ROW['instId'];stamp=r.started_ms+1
        state=S._empty_state()
        state['ledger'][cl]={'clOrdId':cl,'ordId':ROW['ordId'],'instId':inst,'created_ms':stamp-1000,'strategy_family':'OPT01','status':'ACKED'}
        row=dict(self.row(r),clOrdId=cl,tdMode='cross',cTime=str(stamp-1000))
        api=Mock();api.private_req.return_value={'code':'0','data':[dict(row,ordId='foreign')]}
        pos={'instId':inst,'cTime':str(stamp),'pos':'2'}
        self.assertFalse(S.confirm_live_position_ownership(api,state,pos)[0]);self.assertEqual(self.events(r),[])
        api.private_req.return_value={'code':'0','data':[row]}
        self.assertTrue(S.confirm_live_position_ownership(api,state,pos)[0]);self.assertEqual(len(self.events(r)),1)

    def test_short_close_uses_position_net_without_day_baseline_guess(self):
        r=self.reporter(S);S.TG_REPORTER=r
        cl='OP01R12026112808020800000001';inst=ROW['instId'];end=r.started_ms+1
        begin=int(S.now_taipei().replace(hour=0,minute=0,second=0,microsecond=0).timestamp()*1000)
        start=begin-60_000
        state=S._empty_state()
        state['ledger'][cl]={'clOrdId':cl,'ordId':ROW['ordId'],'instId':inst,'created_ms':start-1000,'strategy_family':'OPT01','status':'ACKED'}
        opening=dict(ROW,clOrdId=cl,accFillSz='2',sz='2',fillTime=str(start),uTime=str(start),cTime=str(start-1000))
        closing=dict(opening,ordId='close-order',clOrdId='',side='buy',fillTime=str(end),uTime=str(end))
        position={'instId':inst,'posId':'synthetic-pos','posSide':'short','type':'2','cTime':str(start),'uTime':str(end),'realizedPnl':'12.5','openMaxPos':'2','closeTotalPos':'2'}
        api=Mock()
        def response(method,path,*args,**kwargs):
            self.assertEqual(method,'GET')
            return {'code':'0','data':[position] if path.endswith('positions-history') else [opening,closing]}
        api.private_req.side_effect=response
        with patch.object(S,'recover_closed_position_baseline',return_value=(None,{'reason':'missing'})):
            ok,pnl,detail=S.check_daily_realized_pnl(api,state,{'ownership_unknown':[]})
        self.assertFalse(ok);self.assertIsNone(pnl);self.assertEqual(detail['error'],'cross_day_baseline_missing')
        events=self.events(r);self.assertEqual(len(events),1);self.assertIn('本次持倉淨損益 +12.50',events[0][1])
        self.assertNotIn('今日',events[0][1])

if __name__=='__main__':unittest.main(verbosity=2)
