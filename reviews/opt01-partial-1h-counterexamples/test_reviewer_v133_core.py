"""Reviewer core synthetic cases (1) and (2) against 3a6d7cb0 OPT01_Short.py.

All fixtures are synthetic. No account files, credentials, or live network.
Do not copy fixture identifiers into public reports.
Record the actual allow/reject decision and reason string; do not over-claim.
"""
import copy
import datetime
import importlib.util
import socket
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "opt01_reviewer_v133_core", Path(__file__).with_name("OPT01_Short.py")
)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def _deny(*_a, **_k):
    raise AssertionError("Network prohibited")


socket.socket.connect = _deny

_ANCHOR = 1_701_000_000_000
BEGIN = ((_ANCHOR + m.H8_MS) // m.DAY_MS) * m.DAY_MS - m.H8_MS
START = BEGIN - 3_600_000
STOP = BEGIN + 60_000
NOW = STOP + 60_000
m.now_ms = lambda: NOW

_SYN_INST = "REV2-USDT-SWAP"
_SYN_CL = "OP01R120000000000001aaaaaaaa"
_SYN_OPEN = "9000000000000000001"
_SYN_CLOSE = "9000000000000000002"
_SYN_POS = "9000000000000000099"
_FOREIGN_ORD = "9000000000000000091"
_OVERLAP_POS = "9000000000000000088"
_BILL_OPEN = "2001"
_BILL_CLOSE = "2002"
QTY = "25"
PNL = "4"

ROW = dict(
    instId=_SYN_INST, posId=_SYN_POS, posSide="short", mgnMode="cross", type="2",
    cTime=str(START), uTime=str(STOP), pnl=PNL, fee="0", fundingFee="0",
    realizedPnl=PNL, openMaxPos=QTY, closeTotalPos=QTY,
)
OPEN = dict(
    instId=_SYN_INST, ordId=_SYN_OPEN, clOrdId=_SYN_CL, side="sell",
    posSide="short", tdMode="cross", cTime=str(START - 1000),
)
CLOSE = dict(OPEN, ordId=_SYN_CLOSE, clOrdId="", side="buy", cTime=str(STOP))
STATE = dict(ledger={_SYN_CL: dict(OPEN, strategy_family="OPT01")}, intents={})
REC = dict(ok=True, positions=[], ownership_unknown=[])


class Client:
    def __init__(self, fill_time, bill_time, *, open_ctime=None):
        self.orders = [
            dict(OPEN, cTime=str(open_ctime if open_ctime is not None else START - 1000)),
            dict(CLOSE),
        ]
        self.bills = [
            dict(
                billId=_BILL_OPEN, instId=_SYN_INST, instType="SWAP", ccy="USDT",
                ts=str(bill_time), fillTime=str(fill_time), subType="4",
                ordId=_SYN_OPEN, pnl="0", fee="0", balChg="0", sz=QTY,
            ),
            dict(
                billId=_BILL_CLOSE, instId=_SYN_INST, instType="SWAP", ccy="USDT",
                ts=str(STOP), fillTime=str(STOP), subType="6",
                ordId=_SYN_CLOSE, pnl=PNL, fee="0", balChg=PNL, sz=QTY,
            ),
        ]

    def private_req(self, method, path, params):
        assert method == "GET"
        if path.endswith("/orders-history"):
            data = self.orders
        elif path.endswith("/bills"):
            data = self.bills
        else:
            raise AssertionError("unexpected path in synthetic client")
        return dict(code="0", data=copy.deepcopy(data))


def recover(fill_time, bill_time, *, open_ctime=None, extra_orders=None):
    client = Client(fill_time, bill_time, open_ctime=open_ctime)
    if extra_orders:
        client.orders.extend(copy.deepcopy(extra_orders))
    row = dict(ROW)
    return m.recover_closed_position_baseline(
        client, copy.deepcopy(STATE), row, BEGIN, [row], REC, {}
    )


def _observe(tag, value, detail, **extra):
    allowed = bool(detail.get("ok")) and value is not None
    parts = [
        f"REVIEWER_OBS_{tag}",
        f"allowed={allowed}",
        f"reason={detail.get('reason')!r}",
        f"value={value!r}",
        f"halt_reason={detail.get('halt_reason')!r}",
        f"error={detail.get('error')!r}",
        f"pages={detail.get('pages')!r}",
        f"matched={detail.get('matched')!r}",
    ]
    for k, v in extra.items():
        parts.append(f"{k}={v!r}")
    print(" ".join(parts), flush=True)
    return allowed


class ReviewerCoreCases(unittest.TestCase):
    def test_1_control_foreign_last_fill_inside_window_is_rejected(self):
        fill = START - 3
        foreign = dict(
            instId=_SYN_INST, ordId=_FOREIGN_ORD, clOrdId="",
            side="sell", posSide="short", tdMode="cross", accFillSz="2",
            cTime=str(fill - 5_000),
            fillTime=str(START - 1),
            uTime=str(START - 1),
        )
        value, detail = recover(fill, START, open_ctime=fill - 8_000, extra_orders=[foreign])
        allowed = _observe("1_CONTROL_LAST_IN_WINDOW", value, detail)
        self.assertFalse(allowed)
        self.assertEqual(detail.get("reason"), "opening_window_foreign_fill")

    def test_1_foreign_first_fill_in_window_last_fill_after_lifecycle(self):
        """External short-open: first fill inside [ft, start], last fill after stop.

        The recovery helper only reads one timestamp via _fill_ts (fillTime, then
        uTime, then cTime). This case puts the last fill on fillTime/uTime
        (outside the lifecycle) and records the first in-window fill on a field
        the helper does not consult. Actual allow/reject is the finding.
        """
        fill = START - 3
        first_in_window = START - 1
        last_after_stop = STOP + 30_000
        foreign = dict(
            instId=_SYN_INST, ordId=_FOREIGN_ORD, clOrdId="",
            side="sell", posSide="short", tdMode="cross", accFillSz="2",
            cTime=str(fill - 5_000),
            fillTime=str(last_after_stop),
            uTime=str(last_after_stop),
            # Not read by _fill_ts; documents the intended first fill only.
            firstFillTime=str(first_in_window),
        )
        self.assertTrue(fill <= first_in_window <= START)
        self.assertGreater(last_after_stop, STOP)
        value, detail = recover(fill, START, open_ctime=fill - 8_000, extra_orders=[foreign])
        allowed = _observe(
            "1_SUBJECT_FIRST_IN_LAST_AFTER",
            value,
            detail,
            first_in_window=True,
            last_after_lifecycle=True,
            fill_ts_prefers="fillTime",
        )
        # Record only; do not label a vulnerability here.
        self.assertIn("ok", detail)

    def test_2_control_early_created_ms_fetches_overlap_and_rejects(self):
        allowed, pages, saw_overlap, detail = self._run_pnl_pagination(
            created_ms=START - 60_000
        )
        _observe(
            "2_CONTROL_EARLY_CREATED_MS",
            None if not (detail.get("recovery") or {}).get("ok") and (detail.get("recovery") or {}).get("reason") else 0,
            detail.get("recovery") or detail,
            pages=pages,
            saw_overlap=saw_overlap,
            pnl_ok=detail.get("_pnl_ok"),
            halt_reason=detail.get("halt_reason"),
        )
        print(
            f"REVIEWER_OBS_2_CONTROL_EARLY_CREATED_MS pages={pages} "
            f"saw_overlap={saw_overlap} pnl_ok={detail.get('_pnl_ok')!r} "
            f"halt_reason={detail.get('halt_reason')!r} "
            f"error={detail.get('error')!r} "
            f"recovery_reason={(detail.get('recovery') or {}).get('reason')!r}",
            flush=True,
        )
        self.assertEqual(pages, 2)
        self.assertTrue(saw_overlap)
        self.assertFalse(detail.get("_pnl_ok"))
        self.assertEqual((detail.get("recovery") or {}).get("reason"), "opening_window_overlaps_position")

    def test_2_created_ms_missing_does_not_extend_floor(self):
        allowed, pages, saw_overlap, detail = self._run_pnl_pagination(created_ms=None)
        print(
            f"REVIEWER_OBS_2_CREATED_MS_MISSING pages={pages} "
            f"saw_overlap={saw_overlap} pnl_ok={detail.get('_pnl_ok')!r} "
            f"halt_reason={detail.get('halt_reason')!r} "
            f"error={detail.get('error')!r} "
            f"matched={detail.get('matched')!r} "
            f"excluded={detail.get('excluded')!r} "
            f"recovery_reason={(detail.get('recovery') or {}).get('reason')!r}",
            flush=True,
        )
        self.assertIn("_pnl_ok", detail)

    def test_2_created_ms_insufficient_may_miss_earlier_overlap(self):
        # created_ms still close enough for attributable(), but later than the
        # overlapping position, so the page floor may stop before that row.
        allowed, pages, saw_overlap, detail = self._run_pnl_pagination(
            created_ms=START - 1_000
        )
        print(
            f"REVIEWER_OBS_2_CREATED_MS_INSUFFICIENT pages={pages} "
            f"saw_overlap={saw_overlap} pnl_ok={detail.get('_pnl_ok')!r} "
            f"halt_reason={detail.get('halt_reason')!r} "
            f"error={detail.get('error')!r} "
            f"matched={detail.get('matched')!r} "
            f"recovery_reason={(detail.get('recovery') or {}).get('reason')!r} "
            f"recovery_ok={(detail.get('recovery') or {}).get('ok')!r}",
            flush=True,
        )
        self.assertIn("_pnl_ok", detail)

    def _run_pnl_pagination(self, created_ms):
        state = copy.deepcopy(STATE)
        if created_ms is None:
            state["ledger"][_SYN_CL].pop("created_ms", None)
        else:
            state["ledger"][_SYN_CL]["created_ms"] = created_ms

        overlap = dict(
            ROW,
            posId=_OVERLAP_POS,
            cTime=str(START - 50_000),
            uTime=str(START - 1),
            pnl="0",
            realizedPnl="0",
            openMaxPos="1",
            closeTotalPos="1",
        )
        fill = START - 3

        class Pages(Client):
            pages = 0
            fetched_pos_ids = []

            def private_req(self, method, path, params):
                if path.endswith("/positions-history"):
                    self.pages += 1
                    if self.pages == 1:
                        filler = dict(
                            ROW,
                            instId="OTHER-USDT-SWAP",
                            posSide="long",
                            cTime=str(START - 10_000),
                            uTime=str(START - 10_000),
                        )
                        data = [dict(ROW)] + [filler] * 99
                    else:
                        data = [overlap]
                    self.fetched_pos_ids.extend(str(r.get("posId")) for r in data)
                    return dict(code="0", data=copy.deepcopy(data))
                return super().private_req(method, path, params)

        client = Pages(fill, START, open_ctime=fill - 8_000)
        prev_clock, prev_log = m.now_taipei, m.log
        try:
            m.now_taipei = lambda: datetime.datetime.fromtimestamp(
                (BEGIN + 60_000) / 1000, m.TZ_TAIPEI
            )
            m.log = lambda *args, **kwargs: None
            pnl_ok, pnl_val, detail = m.check_daily_realized_pnl(client, state, REC)
        finally:
            m.now_taipei, m.log = prev_clock, prev_log
        detail = dict(detail or {})
        detail["_pnl_ok"] = pnl_ok
        detail["_pnl_val"] = pnl_val
        saw_overlap = _OVERLAP_POS in client.fetched_pos_ids
        # recover result is nested when baseline reconstruction ran
        if not detail.get("recovery") and detail.get("positions"):
            rec0 = (detail["positions"][0] or {}).get("recovery")
            if rec0:
                detail["recovery"] = rec0
        allowed = bool(pnl_ok)
        return allowed, client.pages, saw_overlap, detail


if __name__ == "__main__":
    unittest.main(verbosity=2)
