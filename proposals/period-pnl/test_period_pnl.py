"""Offline fixtures; imports and all tests run with socket connections denied."""
import ast
import copy
import datetime as dt
import importlib.util
import json
import os
import socket
import sqlite3
import tempfile
import time
import unittest
from decimal import Decimal as D
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT=Path(__file__).resolve().parent
socket.socket.connect=lambda *a,**k: (_ for _ in ()).throw(AssertionError('network prohibited'))
def module(name):
    path = Path(os.environ.get('PERIOD_PNL_'+name.upper()+'_PATH', str(ROOT/(name+'.py'))))
    spec=importlib.util.spec_from_file_location(name, path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
S=module('OPT01_Short');L=module('Long02')
TZ=dt.timezone(dt.timedelta(hours=8))
def ms(text):return int(dt.datetime.fromisoformat(text).replace(tzinfo=TZ).timestamp()*1000)
NOW=ms('2026-11-30T03:00:00'); BEGIN=ms('2026-11-01T00:00:00'); WEEK=ms('2026-11-30T00:00:00')
CL='OP01R12026112808020800000001';INST='TEST-USDT-SWAP'
def fixture(opened=ms('2026-11-28T16:02:09'),closed=ms('2026-11-29T12:00:00')):
    order=dict(instId=INST,ordId='1001',clOrdId=CL,side='sell',posSide='short',tdMode='cross',
               cTime=str(opened-1000),uTime=str(closed),fillTime=str(opened),accFillSz='10')
    row=dict(instId=INST,posId='pos1',posSide='short',mgnMode='cross',type='2',cTime=str(opened),
             uTime=str(closed),realizedPnl='8.5',pnl='10',fee='-1',fundingFee='-0.5',openMaxPos='10',closeTotalPos='10')
    state=S._empty_state();state['ledger'][CL]={**order,'strategy_family':'OPT01','created_ms':opened-1000}
    return state,order,row
class Client:
    def __init__(self, orders=(),rows=(), bills=(),positions=(),pending=()):
        self.orders=list(orders);self.rows=list(rows);self.bills=list(bills);self.positions=list(positions);self.pending=list(pending);self.calls=[]
    def private_req(self, method,path,params=None,body_dict=None):
        self.calls.append((method,path,params));assert method=='GET'
        if path.endswith('/positions'):data=self.positions
        elif path.endswith('/positions-history'):data=self.rows
        elif path.endswith('/orders-history-archive'):data=self.orders
        elif path.endswith('/orders-pending'):data=self.pending
        elif path.endswith('/bills-archive'):data=self.bills
        else:raise AssertionError(path)
        return {'code':'0','data':copy.deepcopy(data)}
class PeriodTests(unittest.TestCase):
    def setUp(self):
        self.stack=[]
        for target,val in [('now_ms',lambda:NOW),('now_taipei',lambda:dt.datetime.fromtimestamp(NOW/1000,TZ)),('log',lambda *a,**k:None)]:
            q=patch.object(S,target,val);q.start();self.stack.append(q)
        q=patch.object(S.time,'sleep',lambda _:None);q.start();self.stack.append(q)
    def tearDown(self):
        for p in reversed(self.stack):p.stop()
    def test_monday_and_month(self):self.assertEqual(S._period_starts(NOW),{'week':WEEK,'month':BEGIN})
    def test_sunday_before_midnight(self):self.assertEqual(S._period_starts(WEEK-1)['week'],ms('2026-11-23T00:00:00'))
    def test_year_and_month_boundary(self):
        starts=S._period_starts(ms('2027-01-01T00:00:00'))
        self.assertEqual(starts,{'week':ms('2026-12-28T00:00:00'),'month':ms('2027-01-01T00:00:00')})
    def test_closed_month_not_week(self):
        state,order,row=fixture();client=Client([order],[row]);before=copy.deepcopy(state)
        got=S._compute_periods(S._PeriodReadClient(client),state,NOW)
        self.assertFalse(got['month']['ok']);self.assertFalse(got['week']['ok'])
        self.assertIsNone(got['month']['pnl']);self.assertIsNone(got['week']['pnl'])
        self.assertEqual(got['month']['booked_pnl'],8.5);self.assertEqual(got['week']['booked_pnl'],0)
        self.assertTrue(all(c[0]=='GET' for c in client.calls));self.assertEqual(before['ledger'],state['ledger'])
    def test_duplicate_position_rows_no_double_count(self):
        state,order,row=fixture();got=S._compute_periods(S._PeriodReadClient(Client([order],[row,row])),state,NOW)
        self.assertFalse(got['month']['ok']);self.assertIsNone(got['month']['pnl']);self.assertEqual(got['month']['booked_pnl'],8.5)
    def test_archive_support_older_than_seven_days(self):
        state,order,row=fixture(ms('2026-11-10T16:02:09'),ms('2026-11-11T12:00:00'))
        got=S._compute_periods(S._PeriodReadClient(Client([order],[row])),state,NOW)
        self.assertFalse(got['month']['ok']);self.assertIsNone(got['month']['pnl']);self.assertEqual(got['month']['booked_pnl'],8.5)
    def test_missing_owner_not_zero_with_other_entries(self):
        state,order,row=fixture();state['ledger'][CL]['instId']='OTHER-USDT-SWAP'
        got=S._compute_periods(S._PeriodReadClient(Client([order],[row])),state,NOW)
        self.assertFalse(got['month']['ok']);self.assertIsNone(got['month']['pnl'])
    def test_wrong_order_id_not_counted(self):
        state,order,row=fixture();state['ledger'][CL]['ordId']='wrong'
        got=S._compute_periods(S._PeriodReadClient(Client([order],[row])),state,NOW)
        self.assertFalse(got['month']['ok'])
    def test_nonfinite_is_unknown(self):
        state,order,row=fixture();row['realizedPnl']='NaN'
        got=S._compute_periods(S._PeriodReadClient(Client([order],[row])),state,NOW)
        self.assertFalse(got['month']['ok']);self.assertIsNone(got['month']['pnl'])
    def test_no_telegram_from_period_checks(self):
        state,order,row=fixture()
        reporter=SimpleNamespace()
        with patch.object(S,'TG_REPORTER',reporter):
            got=S._compute_periods(S._PeriodReadClient(Client([order],[row])),state,NOW)
        self.assertFalse(got['month']['ok']);self.assertEqual(got['month']['error'],'period_history_coverage_unverified')
        self.assertEqual(vars(reporter),{})
    def test_cross_month_missing_baseline(self):
        state,order,row=fixture(ms('2026-10-31T16:02:09'),ms('2026-11-01T12:00:00'))
        got=S._compute_periods(S._PeriodReadClient(Client([order],[row])),state,NOW)
        self.assertFalse(got['month']['ok']);self.assertEqual(got['month']['error'],'cross_day_baseline_missing')
    def test_report_adapter_read_only_budget_and_cache(self):
        raw=Client();c=S._PeriodReadClient(raw,max_calls=1)
        with self.assertRaises(RuntimeError):c.private_req('POST','/api/v5/trade/order')
        c.private_req('GET','/api/v5/account/positions');c.private_req('GET','/api/v5/account/positions')
        self.assertEqual(len(raw.calls),1)
        with self.assertRaisesRegex(RuntimeError,'report_query_budget'):c.private_req('GET','/api/v5/account/positions-history')
    def test_archive_survives_restart_without_mutating_input(self):
        state,order,row=fixture();before=copy.deepcopy(state)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'period.json';r=S._PeriodPnlReporter(Client([order],[row]),path)
            r._run(copy.deepcopy(state),'token',NOW)
            r2=S._PeriodPnlReporter(Client([order],[row]),path);r2._run(S._empty_state(),'token',NOW)
            self.assertIsNone(r2.result[2]['month']['pnl']);self.assertEqual(r2.result[2]['month']['booked_pnl'],8.5)
            self.assertEqual(state,before)
    def test_corrupt_archive_is_not_replaced_or_zero(self):
        state,order,row=fixture()
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'period.json';path.write_text('broken')
            r=S._PeriodPnlReporter(Client([order],[row]),path);r._run(state,'token',NOW)
            self.assertEqual(r.result[2]['month']['error'],'report_storage_error');self.assertEqual(path.read_text(),'broken')
    def test_check_does_not_write_archive(self):
        state,order,row=fixture()
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'period.json';r=S._PeriodPnlReporter(Client([order],[row]),path)
            got=r.refresh(state,{'ok':True,'pnl':0},synchronous=True, read_only=True)
            self.assertIsNone(got['month']['pnl']);self.assertEqual(got['month']['booked_pnl'],8.5);self.assertFalse(path.exists())
    def test_daily_unknown_hides_cached_results(self):
        with tempfile.TemporaryDirectory() as d:
            r=S._PeriodPnlReporter(Client(),Path(d)/'period.json')
            got=r.refresh({}, {'ok':False});self.assertEqual(got['month']['error'],'current_reconcile_unknown')
            self.assertIsNone(r.job)
    def test_format_does_not_include_changing_timestamps(self):
        a={'month':{'ok':True,'pnl':5,'asof_ms':1}}
        b=copy.deepcopy(a);b['month']['asof_ms']=2
        self.assertEqual(S._period_text(a),S._period_text(b))
    def long_manager(self):
        db=sqlite3.connect(':memory:');db.execute('create table stats(k text,v text)')
        ledger=sqlite3.connect(':memory:');ledger.execute('create table pnl_events(event_id text primary key,strategy text,ts_ms integer,net text)')
        self.addCleanup(db.close);self.addCleanup(ledger.close)
        return SimpleNamespace(db=db,ledger=SimpleNamespace(db=ledger),unresolved=False)
    def test_long_boundaries_costs_other_strategy_future_and_idempotence(self):
        m=self.long_manager()
        rows=[('old',L.STRATEGY,BEGIN-1,'1000'),('month',L.STRATEGY,BEGIN,'-1.25'),
              ('week',L.STRATEGY,WEEK,'10.10'),('fee',L.STRATEGY,WEEK+1,'-0.10'),
              ('fund',L.STRATEGY,WEEK+2,'-0.50'),('other','EXTERNAL',WEEK,'999'),
              ('future',L.STRATEGY,NOW+1,'1000')]
        m.ledger.db.executemany('insert into pnl_events values(?,?,?,?)',rows)
        a=L.ledger_period_pnl(m,NOW);b=L.ledger_period_pnl(m,NOW)
        self.assertEqual(a,b)
        self.assertFalse(a['week']['ok']);self.assertFalse(a['month']['ok'])
        self.assertIsNone(a['week']['pnl']);self.assertIsNone(a['month']['pnl'])
        self.assertEqual(a['week']['error'],'歷史覆蓋未確認');self.assertEqual(a['month']['error'],'歷史覆蓋未確認')
        self.assertEqual(a['week']['booked_pnl'],D('9.50'));self.assertEqual(a['month']['booked_pnl'],D('8.25'))
        text=L.format_ledger_periods(a)
        self.assertIn('本週帳本淨損益 待核對（歷史覆蓋未確認）',text)
        self.assertIn('本月已入帳合計（完整性未確認） +8.25 USDT',text)
        self.assertNotIn('本週帳本淨損益 +9.50',text);self.assertNotIn('本月帳本淨損益 +8.25',text)
        self.assertEqual(m.ledger.db.execute('select count(*) from pnl_events').fetchone()[0],7)
    def test_long_pending_is_unknown(self):
        m=self.long_manager();m.db.execute("insert into stats values('settlement_pending:TEST','1')")
        self.assertFalse(L.ledger_period_pnl(m,NOW)['month']['ok'])
    def test_long_nan_is_unknown(self):
        m=self.long_manager();m.ledger.db.execute('insert into pnl_events values(?,?,?,?)',('bad',L.STRATEGY,NOW,'NaN'))
        self.assertFalse(L.ledger_period_pnl(m,NOW)['month']['ok'])
    def test_long_missing_ledger_is_unknown(self):
        self.assertFalse(L.ledger_period_pnl(SimpleNamespace(ledger=None),NOW)['week']['ok'])
    def test_long_empty_book_is_zero_booked_only(self):
        got=L.ledger_period_pnl(self.long_manager(),NOW)
        self.assertFalse(got['month']['ok']);self.assertIsNone(got['month']['pnl'])
        self.assertEqual(got['month']['booked_pnl'],D(0));self.assertEqual(got['week']['booked_pnl'],D(0))
    def test_long_initialized_ledger_without_coverage_is_unknown(self):
        m=self.long_manager()
        m.ledger.db.execute('create table meta(k text primary key, v text)')
        m.ledger.db.execute("insert into meta values('schema','present')")
        got=L.ledger_period_pnl(m,NOW)
        self.assertFalse(got['week']['ok']);self.assertIsNone(got['week']['pnl']);self.assertIsNone(got['month']['pnl'])
        self.assertEqual(got['week']['error'],'歷史覆蓋未確認');self.assertEqual(got['week']['booked_pnl'],D(0))
        text=L.format_ledger_periods(got)
        self.assertIn('本週帳本淨損益 待核對（歷史覆蓋未確認）',text)
        self.assertIn('本週已入帳合計（完整性未確認） +0.00 USDT',text)
        self.assertIn('本月已入帳合計（完整性未確認） +0.00 USDT',text)
    def test_long_full_delete_is_not_verified_zero(self):
        m=self.long_manager()
        m.ledger.db.execute('insert into pnl_events values(?,?,?,?)',('gone',L.STRATEGY,WEEK,'5'))
        m.ledger.db.execute('delete from pnl_events')
        got=L.ledger_period_pnl(m,NOW)
        self.assertFalse(got['month']['ok']);self.assertIsNone(got['month']['pnl'])
        self.assertEqual(got['month']['booked_pnl'],D(0));self.assertNotEqual(got['month'].get('pnl'),D(0))
    def test_long_partial_delete_remaining_sum_is_not_complete(self):
        m=self.long_manager()
        m.ledger.db.executemany('insert into pnl_events values(?,?,?,?)',[
            ('keep',L.STRATEGY,WEEK,'10'),('drop',L.STRATEGY,WEEK+1,'-4')])
        m.ledger.db.execute("delete from pnl_events where event_id='drop'")
        changes=m.ledger.db.total_changes
        got=L.ledger_period_pnl(m,NOW)
        self.assertEqual(m.ledger.db.total_changes,changes)
        self.assertFalse(got['week']['ok']);self.assertIsNone(got['week']['pnl']);self.assertIsNone(got['month']['pnl'])
        self.assertEqual(got['week']['booked_pnl'],D('10'));self.assertEqual(got['month']['booked_pnl'],D('10'))
        text=L.format_ledger_periods(got)
        self.assertIn('本週已入帳合計（完整性未確認） +10.00 USDT',text)
        self.assertNotIn('本週帳本淨損益 +10.00',text)
    def test_long_pending_display_stays_attribution_unknown(self):
        m=self.long_manager();m.db.execute("insert into stats values('ownership_tainted:TEST','1')")
        got=L.ledger_period_pnl(m,NOW)
        self.assertFalse(got['month']['ok']);self.assertIsNone(got['month']['pnl']);self.assertNotIn('booked_pnl',got['month'])
        self.assertEqual(got['month']['error'],'歸屬或平倉損益待核對')
        self.assertEqual(L.format_ledger_periods(got),
            '• 本週帳本淨損益 待核對（歸屬或平倉損益待核對）｜本月帳本淨損益 待核對（歸屬或平倉損益待核對）。')
    def test_background_query_does_not_wait_on_main(self):
        import threading
        gate=threading.Event();entered=threading.Event()
        def compute(*args):
            entered.set();gate.wait(2)
            return {'week':{'ok':True,'pnl':1},'month':{'ok':True,'pnl':2}}
        state,_,_=fixture()
        with tempfile.TemporaryDirectory() as d, patch.object(S,'_compute_periods',compute):
            r=S._PeriodPnlReporter(Client(),Path(d)/'period.json')
            start=time.monotonic();got=r.refresh(state,{'ok':True,'pnl':0})
            self.assertLess(time.monotonic()-start,0.5);self.assertIsNone(got['week']['pnl'])
            self.assertTrue(entered.wait(1));job=r.job
            r.refresh(state,{'ok':True,'pnl':0});self.assertIs(r.job,job)
            gate.set();job.join(2);self.assertFalse(job.is_alive())
            self.assertEqual(r.refresh(state,{'ok':True,'pnl':0})['week']['pnl'],1)
            self.assertIsNone(r.refresh(state,{'ok':True,'pnl':99})['week']['pnl'])
    def test_network_failure_is_unknown(self):
        state,_,_=fixture()
        bad=SimpleNamespace(private_req=lambda *a,**k: {'code':'500','data':[]})
        with tempfile.TemporaryDirectory() as d:
            r=S._PeriodPnlReporter(bad,Path(d)/'period.json');r._run(state,'token',NOW)
            self.assertFalse(r.result[2]['month']['ok']);self.assertIsNone(r.result[2]['month']['pnl'])
    def test_cross_month_verified_bills_split_fees_by_booking_time(self):
        opened=ms('2026-10-31T16:02:09');closed=ms('2026-11-01T12:00:00')
        state,order,row=fixture(opened,closed)
        exit_order={**order,'ordId':'1002','clOrdId':'','side':'buy','cTime':str(closed-1000)}
        def bill(bid,stamp,sub,oid,pnl,fee,sz):
            return dict(billId=str(bid),instId=INST,instType='SWAP',ccy='USDT',ts=str(stamp),
                        fillTime=str(stamp),subType=sub,ordId=oid,pnl=pnl,fee=fee,
                        balChg=str(D(pnl)+D(fee)),sz=sz)
        bills=[bill(1,opened,'4','1001','0','-0.5','10'),
               bill(2,closed-1000,'173','','-0.5','0','0'),
               bill(3,closed,'6','1002','10','-0.5','10')]
        got=S._compute_periods(S._PeriodReadClient(Client([order,exit_order],[row],bills)),state,NOW)
        self.assertFalse(got['month']['ok']);self.assertIsNone(got['month']['pnl'])
        self.assertEqual(got['month']['booked_pnl'],9.0) # October entry fee is excluded.
    def test_report_page_limit_does_not_show_partial_sum(self):
        state,order,row=fixture()
        rows=[{**row,'posId':str(i)} for i in range(100)]
        with patch.object(S,'PNL_MAX_PAGES',1):
            got=S._compute_periods(S._PeriodReadClient(Client([order],rows)),state,NOW)
        self.assertFalse(got['month']['ok']);self.assertIsNone(got['month']['pnl'])
    def test_period_unknown_does_not_change_daily_status(self):
        result={'status':'MANAGING','daily_pnl':{'ok':True,'pnl':12},'placed':0,'period_pnl':{}}
        before=copy.deepcopy(result);summary=S.format_cycle_summary(result)
        self.assertEqual(result,before);self.assertIn('本月帳本淨損益 待核對',summary)
        self.assertNotIn('暫停開新單',summary)
    def live_fixture(self, opened=NOW-3600000):
        state,order,row=fixture(opened,NOW)
        pos=dict(instId=INST,posId='pos1',posSide='short',pos='10',mgnMode='cross',cTime=str(opened),
                 uTime=str(NOW),pnl='0',fee='-0.5',fundingFee='0',realizedPnl='-0.5',upl='99999')
        return state,order,pos
    def test_live_open_fee_excludes_unrealised_gain(self):
        state,order,pos=self.live_fixture()
        got=S._compute_periods(S._PeriodReadClient(Client([order],positions=[pos])),state,NOW)
        self.assertFalse(got['week']['ok']);self.assertFalse(got['month']['ok'])
        self.assertIsNone(got['week']['pnl']);self.assertIsNone(got['month']['pnl'])
        self.assertEqual(got['week']['booked_pnl'],-0.5);self.assertEqual(got['month']['booked_pnl'],-0.5)
    def test_live_partial_parent_pending_is_included(self):
        state,order,pos=self.live_fixture();order['state']='partially_filled';order['sz']='100'
        got=S._compute_periods(S._PeriodReadClient(Client(positions=[pos],pending=[order])),state,NOW)
        self.assertFalse(got['month']['ok']);self.assertIsNone(got['month']['pnl']);self.assertEqual(got['month']['booked_pnl'],-0.5)
    def test_live_missing_cash_fields_is_unknown(self):
        state,order,pos=self.live_fixture();del pos['fee']
        got=S._compute_periods(S._PeriodReadClient(Client([order],positions=[pos])),state,NOW)
        self.assertEqual(got['month']['error'],'period_live_cash_unverified')
    def test_live_mixed_position_is_unknown(self):
        state,order,pos=self.live_fixture();other={**order,'ordId':'external','clOrdId':'','accFillSz':'1'};pos['pos']='11'
        got=S._compute_periods(S._PeriodReadClient(Client([order,other],positions=[pos])),state,NOW)
        self.assertFalse(got['month']['ok'])
    def test_live_partial_close_cumulative_is_not_double_counted(self):
        state,order,pos=self.live_fixture();pos.update(pos='8',pnl='2',fee='-0.6',realizedPnl='1.4')
        exit_order={**order,'ordId':'exit','clOrdId':'','side':'buy','accFillSz':'2','fillTime':str(NOW)}
        got=S._compute_periods(S._PeriodReadClient(Client([order,exit_order],positions=[pos])),state,NOW)
        self.assertFalse(got['month']['ok']);self.assertIsNone(got['month']['pnl']);self.assertEqual(got['month']['booked_pnl'],1.4)
    def test_live_cross_week_cash_baseline_from_bills(self):
        opened=ms('2026-11-29T20:00:00');state,order,pos=self.live_fixture(opened)
        pos.update(fundingFee='-0.25',realizedPnl='-0.75')
        bills=[dict(billId='1',instId=INST,instType='SWAP',ccy='USDT',ts=str(opened),fillTime=str(opened),
                    subType='4',ordId='1001',pnl='0',fee='-0.5',balChg='-0.5',sz='10'),
               dict(billId='2',instId=INST,instType='SWAP',ccy='USDT',ts=str(WEEK),fillTime=str(WEEK),
                    subType='173',ordId='',pnl='-0.25',fee='0',balChg='-0.25',sz='0')]
        got=S._compute_periods(S._PeriodReadClient(Client([order],bills=bills,positions=[pos])),state,NOW)
        self.assertFalse(got['week']['ok']);self.assertFalse(got['month']['ok'])
        self.assertIsNone(got['week']['pnl']);self.assertIsNone(got['month']['pnl'])
        self.assertEqual(got['week']['booked_pnl'],-0.25,got);self.assertEqual(got['month']['booked_pnl'],-0.75)
    def test_opt_known_fill_absent_from_history_is_not_complete_zero(self):
        state,order,_row=fixture()
        got=S._compute_periods(S._PeriodReadClient(Client([order],[])),state,NOW)
        self.assertFalse(got['week']['ok']);self.assertFalse(got['month']['ok'])
        self.assertIsNone(got['week']['pnl']);self.assertIsNone(got['month']['pnl'])
        self.assertEqual(got['month']['error'],'period_history_coverage_unverified')
        self.assertEqual(got['week']['booked_pnl'],0.0);self.assertEqual(got['month']['booked_pnl'],0.0)
        self.assertNotIn('halt_reason',got['week']);self.assertNotIn('halt_reason',got['month'])
        text=S._period_text(got)
        self.assertIn('本週帳本淨損益 待核對（歷史覆蓋未確認）',text)
        self.assertIn('本月已入帳合計（完整性未確認） +0.00 USDT',text)
        self.assertNotIn('本月帳本淨損益 +0.00',text)
    def test_opt_partial_history_delete_remaining_sum_is_not_complete(self):
        state,order,row=fixture()
        opened=ms('2026-11-20T16:02:09');closed=ms('2026-11-21T12:00:00')
        cl2='OP01R12026112008020800000002';inst2='OTHER-USDT-SWAP'
        order2=dict(order,ordId='1002',clOrdId=cl2,instId=inst2,cTime=str(opened-1000),uTime=str(closed),fillTime=str(opened))
        state['ledger'][cl2]={**order2,'strategy_family':'OPT01','created_ms':opened-1000}
        got=S._compute_periods(S._PeriodReadClient(Client([order,order2],[row])),state,NOW)
        self.assertFalse(got['month']['ok']);self.assertIsNone(got['month']['pnl'])
        self.assertEqual(got['month']['error'],'period_history_coverage_unverified')
        self.assertEqual(got['month']['booked_pnl'],8.5)
        self.assertFalse(got['week']['ok']);self.assertIsNone(got['week']['pnl'])
        self.assertNotIn('halt_reason',got['month'])
        text=S._period_text(got)
        self.assertIn('本月已入帳合計（完整性未確認） +8.50 USDT',text)
        self.assertNotIn('本月帳本淨損益 +8.50',text)
    def test_opt_unfilled_entry_empty_history_stays_zero(self):
        state,order,_row=fixture()
        order={**order,'accFillSz':'0','state':'canceled'}
        state['ledger'][CL]={**order,'strategy_family':'OPT01','created_ms':int(order['cTime'])}
        got=S._compute_periods(S._PeriodReadClient(Client([order],[])),state,NOW)
        self.assertFalse(got['month']['ok']);self.assertFalse(got['week']['ok'])
        self.assertIsNone(got['month']['pnl']);self.assertIsNone(got['week']['pnl'])
        self.assertEqual(got['month']['error'],'period_history_coverage_unverified')
        self.assertEqual(got['month']['booked_pnl'],0.0);self.assertEqual(got['week']['booked_pnl'],0.0)
        text=S._period_text(got)
        self.assertIn('本月帳本淨損益 待核對（歷史覆蓋未確認）',text)
        self.assertIn('本月已入帳合計（完整性未確認） +0.00 USDT',text)
        self.assertNotIn('本月帳本淨損益 +0.00',text)
    def test_opt_empty_local_and_remote_history_is_not_complete_zero(self):
        got=S._compute_periods(S._PeriodReadClient(Client()),S._empty_state(),NOW)
        self.assertFalse(got['week']['ok']);self.assertFalse(got['month']['ok'])
        self.assertIsNone(got['week']['pnl']);self.assertIsNone(got['month']['pnl'])
        self.assertEqual(got['month']['error'],'period_history_coverage_unverified')
        self.assertEqual(got['week']['booked_pnl'],0.0);self.assertEqual(got['month']['booked_pnl'],0.0)
        text=S._period_text(got)
        self.assertIn('本週帳本淨損益 待核對（歷史覆蓋未確認）',text)
        self.assertIn('本週已入帳合計（完整性未確認） +0.00 USDT',text)
        self.assertNotIn('本週帳本淨損益 +0.00',text)
    def test_opt_short_page_end_is_not_complete(self):
        state,order,row=fixture()
        got=S._compute_periods(S._PeriodReadClient(Client([order],[row])),state,NOW)
        self.assertNotEqual(got['month'].get('error'),'page_limit')
        self.assertFalse(got['month']['ok']);self.assertIsNone(got['month']['pnl'])
        self.assertEqual(got['month']['error'],'period_history_coverage_unverified')
        self.assertEqual(got['month']['booked_pnl'],8.5);self.assertEqual(got['week']['booked_pnl'],0.0)
        self.assertIsNone(got['week']['pnl'])
    def test_opt_known_fills_matching_scan_are_still_not_complete(self):
        state,order,row=fixture()
        got=S._compute_periods(S._PeriodReadClient(Client([order],[row])),state,NOW)
        self.assertFalse(got['month']['ok']);self.assertFalse(got['week']['ok'])
        self.assertIsNone(got['month']['pnl']);self.assertIsNone(got['week']['pnl'])
        self.assertEqual(got['month']['booked_pnl'],8.5);self.assertEqual(got['week']['booked_pnl'],0.0)
        text=S._period_text(got)
        self.assertIn('本月已入帳合計（完整性未確認） +8.50 USDT',text)
        self.assertNotIn('本月帳本淨損益 +8.50',text)
    def test_preexisting_baseline_error_is_not_replaced(self):
        state,order,row=fixture(ms('2026-10-31T16:02:09'),ms('2026-11-01T12:00:00'))
        got=S._compute_periods(S._PeriodReadClient(Client([order],[row])),state,NOW)
        self.assertEqual(got['month']['error'],'cross_day_baseline_missing')
        self.assertIsNone(got['month']['pnl']);self.assertNotIn('booked_pnl',got['month'])
        text=S._period_text(got)
        self.assertIn('本月帳本淨損益 待核對（跨期基準不足）',text)
        self.assertNotIn('歷史覆蓋未確認',text.split('本月帳本淨損益')[1].split('｜')[0])
    def test_preexisting_page_limit_reason_is_kept(self):
        state,order,row=fixture()
        rows=[{**row,'posId':str(i)} for i in range(100)]
        with patch.object(S,'PNL_MAX_PAGES',1):
            got=S._compute_periods(S._PeriodReadClient(Client([order],rows)),state,NOW)
        self.assertEqual(got['month']['error'],'page_limit');self.assertIsNone(got['month']['pnl'])
        self.assertNotIn('booked_pnl',got['month'])
        self.assertIn('本月帳本淨損益 待核對（歷史查詢達頁數上限）',S._period_text(got))
    def test_daily_success_path_stays_complete_while_period_is_unknown(self):
        state,order,row=fixture()
        ok,pnl,detail=S.check_daily_realized_pnl(S._PeriodReadClient(Client([order],[row])),copy.deepcopy(state),
                                                 {'ok':True,'positions':[],'ownership_unknown':[]})
        self.assertTrue(ok);self.assertEqual(pnl,0.0);self.assertNotIn('halt_reason',detail)
        got=S._compute_periods(S._PeriodReadClient(Client([order],[row])),copy.deepcopy(state),NOW)
        self.assertFalse(got['month']['ok']);self.assertIsNone(got['month']['pnl'])
        self.assertEqual(got['month']['booked_pnl'],8.5)
    def test_match_uses_order_identity_not_time_window(self):
        _state,order,_row=fixture()
        entry={**order,'strategy_family':'OPT01'}
        other={**entry,'ordId':'9999','clOrdId':'OTHER'}
        got=S._match_strategy_orders([entry,other],[order])
        self.assertEqual(len(got['matched']),1)
        self.assertEqual(got['matched'][0]['strategy']['ordId'],'1001')
        self.assertFalse(got['matched'][0]['aggregation'])
        self.assertEqual(got['unmatched'][0]['item']['ordId'],'9999')
        self.assertEqual(got['unmatched'][0]['item']['instId'],order['instId'])
    def test_one_exchange_row_cannot_satisfy_two_entries(self):
        _state,order,_row=fixture()
        entry={**order,'strategy_family':'OPT01'}
        second={**entry,'clOrdId':'SECOND'}
        got=S._match_strategy_orders([entry,second],[order])
        self.assertEqual(got['matched'],[])
        self.assertEqual(len(got['duplicate']),1)
        self.assertEqual(len(got['duplicate'][0]['strategy']),2)
        self.assertEqual(got['duplicate'][0]['exchange'][0]['ordId'],'1001')
    def test_qty_and_side_discrepancy_are_listed(self):
        _state,order,_row=fixture()
        entry={**order,'strategy_family':'OPT01'}
        short={**order,'accFillSz':'9'}
        got=S._match_strategy_orders([entry],[short])
        self.assertEqual(got['matched'],[])
        self.assertEqual(got['discrepant'][0]['fields'],['qty'])
        self.assertEqual(got['discrepant'][0]['exchange_qty'],'9')
        got=S._match_strategy_orders([entry],[{**order,'side':'buy'}])
        self.assertIn('side',got['discrepant'][0]['fields'])
        self.assertEqual(got['matched'],[])
    def test_distinct_fills_aggregate_to_one_entry(self):
        _state,order,_row=fixture()
        entry={**order,'strategy_family':'OPT01','accFillSz':'10'}
        first={**order,'accFillSz':'4','tradeId':'t1'}
        second={**order,'accFillSz':'6','tradeId':'t2'}
        got=S._match_strategy_orders([entry],[first,second])
        self.assertEqual(len(got['matched']),1)
        self.assertTrue(got['matched'][0]['aggregation'])
        self.assertEqual(got['matched'][0]['qty'],'10')
        self.assertEqual(got['duplicate'],[])
    def test_same_order_cumulative_snapshots_without_event_id_are_unverifiable(self):
        _state,order,_row=fixture()
        entry={**order,'strategy_family':'OPT01','accFillSz':'10'}
        first={**order,'accFillSz':'4','tradeId':'','billId':''}
        second={**order,'accFillSz':'6','tradeId':'','billId':''}
        got=S._match_strategy_orders([entry],[first,second])
        self.assertEqual(got['matched'],[])
        self.assertEqual(got['duplicate'],[])
        self.assertEqual(len(got['unverifiable']),1)
        item=got['unverifiable'][0]
        self.assertEqual(item['identity'],['ordId','1001'])
        self.assertEqual([row['qty'] for row in item['exchange']],['4','6'])
        self.assertEqual(item['strategy'][0]['qty'],'10')
        self.assertIn('不能把 accFillSz 相加成 matched',item['effect'])
        self.assertTrue(S._match_blocks_period(got))
    def test_same_order_cumulative_snapshots_with_distinct_event_ids_are_unverifiable(self):
        _state,order,_row=fixture()
        entry={**order,'strategy_family':'OPT01','accFillSz':'10'}
        first={**order,'accFillSz':'4','tradeId':'t1'}
        second={**order,'accFillSz':'6','tradeId':'t2'}
        got=S._match_strategy_orders([entry],[first,second])
        self.assertEqual(got['matched'],[])
        self.assertEqual(got['duplicate'],[])
        self.assertEqual(len(got['unverifiable']),1)
        item=got['unverifiable'][0]
        self.assertEqual(item['identity'],['ordId','1001'])
        self.assertEqual({row['tradeId'] for row in item['exchange']},{'t1','t2'})
        self.assertEqual({row['qty'] for row in item['exchange']},{'4','6'})
        self.assertIn('不能把 accFillSz 相加成 matched',item['effect'])
        self.assertTrue(S._match_blocks_period(got))
    def test_missing_match_fields_are_unverifiable(self):
        _state,order,_row=fixture()
        entry={**order,'strategy_family':'OPT01','ordId':'','clOrdId':'','side':''}
        got=S._match_strategy_orders([entry],[order])
        self.assertEqual(got['matched'],[])
        missing=got['unverifiable'][0]['missing']
        self.assertIn('ordId',missing);self.assertIn('clOrdId',missing);self.assertIn('side',missing)
        self.assertIn('不能逐筆核對',got['unverifiable'][0]['effect'])
    def test_short_page_gap_stays_unknown_even_when_fill_matches(self):
        state,order,row=fixture()
        got=S._compute_periods(S._PeriodReadClient(Client([order],[row])),state,NOW)
        gap=got['month']['coverage_gaps'][0]
        self.assertEqual(gap['code'],'short_page')
        self.assertEqual(gap['start_ms'],BEGIN);self.assertEqual(gap['end_ms'],NOW)
        self.assertFalse(got['month']['ok']);self.assertIsNone(got['month']['pnl'])
        self.assertEqual(got['month']['booked_pnl'],8.5)
        self.assertEqual(len(got['month']['fill_match']['matched']),1)
        self.assertNotIn('本月帳本淨損益 +8.50',S._period_text(got))
    def test_empty_history_gap_is_not_reported_as_zero(self):
        got=S._compute_periods(S._PeriodReadClient(Client()),S._empty_state(),NOW)
        gap=got['week']['coverage_gaps'][0]
        self.assertEqual(gap['code'],'empty_history')
        self.assertEqual((gap['start_ms'],gap['end_ms']),(WEEK,NOW))
        self.assertFalse(got['week']['ok']);self.assertIsNone(got['week']['pnl'])
        self.assertEqual(got['week']['booked_pnl'],0.0)
        self.assertNotIn('本週帳本淨損益 +0.00',S._period_text(got))
    def test_history_that_starts_late_lists_the_missing_interval(self):
        late=BEGIN+86_400_000
        pages=[[{'uTime':str(late),'instId':INST} for _ in range(100)]]
        gaps=S._coverage_gaps({'pages':pages,'end':'crossed_start_on_full_page'},BEGIN,NOW)
        self.assertEqual(gaps[0]['code'],'before_start')
        self.assertEqual(gaps[0]['start_ms'],BEGIN);self.assertEqual(gaps[0]['end_ms'],late)
        self.assertNotEqual(gaps[0]['end_ms'],gaps[0]['start_ms'])
    def spanned_history(self, row):
        pads=[]
        for i in range(99):
            pads.append({**row,'posId':'pad%d'%i,'posSide':'long','instId':'PAD-USDT-SWAP',
                         'uTime':str(BEGIN-1000-i),'cTime':str(BEGIN-2000-i),'realizedPnl':'0'})
        return pads+[row]
    def test_full_page_span_and_exact_match_can_be_complete(self):
        state,order,row=fixture()
        got=S._compute_periods(S._PeriodReadClient(Client([order],self.spanned_history(row))),state,NOW)
        gap=got['month']['coverage_gaps'][0]
        self.assertEqual(gap['code'],'full_page_not_interval_proof')
        self.assertEqual((gap['start_ms'],gap['end_ms']),(BEGIN,NOW))
        self.assertFalse(got['month']['ok']);self.assertIsNone(got['month']['pnl'])
        self.assertEqual(got['month']['error'],'period_history_coverage_unverified')
        self.assertEqual(got['month']['booked_pnl'],8.5)
        self.assertEqual(len(got['month']['fill_match']['matched']),1)
        self.assertNotIn('本月帳本淨損益 +8.50',S._period_text(got))
        self.assertIn('本月已入帳合計（完整性未確認） +8.50 USDT',S._period_text(got))
    def test_full_page_qty_discrepancy_keeps_prior_error(self):
        state,order,row=fixture()
        wrong={**order,'accFillSz':'9'}
        got=S._compute_periods(S._PeriodReadClient(Client([wrong],self.spanned_history(row))),state,NOW)
        self.assertEqual(got['month']['coverage_gaps'][0]['code'],'full_page_not_interval_proof')
        self.assertEqual(got['month']['error'],'position_size_exceeds_strategy_fills')
        self.assertFalse(got['month']['ok']);self.assertIsNone(got['month']['pnl'])
        self.assertNotIn('booked_pnl',got['month'])
        self.assertEqual(got['month']['fill_match']['discrepant'][0]['fields'],['qty'])
        self.assertIn('本月帳本淨損益 待核對（歷史資料或歸屬未確認）',S._period_text(got))
        self.assertNotIn('歷史覆蓋未確認',S._period_text(got).split('本月帳本淨損益')[1].split('｜')[0])
    def test_long_window_gap_and_unverifiable_ledger_row(self):
        m=self.long_manager()
        m.ledger.db.execute('insert into pnl_events values(?,?,?,?)',('row-1',L.STRATEGY,WEEK,'3.25'))
        got=L.ledger_period_pnl(m,NOW)
        gap=got['week']['coverage_gaps'][0]
        self.assertEqual(gap['code'],'no_coverage_evidence')
        self.assertEqual((gap['start_ms'],gap['end_ms']),(WEEK,NOW))
        self.assertFalse(got['week']['ok']);self.assertIsNone(got['week']['pnl'])
        self.assertEqual(got['week']['booked_pnl'],D('3.25'))
        item=got['week']['fill_match']['unverifiable'][0]
        self.assertEqual(item['event_id'],'row-1')
        self.assertIn('exchange ordId',item['missing']);self.assertIn('side',item['missing']);self.assertIn('qty',item['missing'])
        self.assertEqual(got['week']['fill_match']['matched'],[])
        self.assertIn('覆蓋缺口',L.format_ledger_periods(got))
    def test_daily_ownership_halt_reason_unchanged(self):
        state,order,row=fixture()
        ok,pnl,detail=S.check_daily_realized_pnl(Client([order],[row]),state,{'ownership_unknown':['x']})
        self.assertFalse(ok);self.assertIsNone(pnl)
        self.assertEqual(detail.get('halt_reason'),'HALT_PNL_OWNERSHIP_UNKNOWN')
    def test_live_strategy_code_unchanged(self):
        for name,allowed in [('Long02',{'report_manager_summary','DISPLAY_VERSION'}),
                             ('OPT01_Short',{'main','format_cycle_summary','check_daily_realized_pnl','_orders_history','_verify_position_ownership','_explained_as_external','recover_closed_position_baseline','SCRIPT_VERSION'})]:
            a=ast.parse((Path(os.environ.get('PERIOD_PNL_BASELINE_DIR', str(ROOT/'baseline')))/(name+'.py')).read_text());b=ast.parse(Path(os.environ.get('PERIOD_PNL_'+name.upper()+'_PATH', str(ROOT/(name+'.py')))).read_text())
            def methods(tree):return {n.name:ast.dump(n,include_attributes=False) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
            old,new=methods(a),methods(b)
            self.assertEqual({k:v for k,v in old.items() if k not in allowed},{k:new[k] for k in old if k not in allowed})

if __name__=='__main__':unittest.main()
