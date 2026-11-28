"""Reviewer synthetic cases (d) and (e) against 3a6d7cb0 OPT01_Short.py.

All fixtures are synthetic. No account files, credentials, or live network.
Do not copy fixture identifiers into public reports.
"""
import copy
import importlib.util
import socket
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "opt01_reviewer_v133_de", Path(__file__).with_name("OPT01_Short.py")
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
_BILL_OPEN = "2001"
_BILL_CLOSE = "2002"
_FOREIGN_ORD = "9000000000000000091"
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


def same_taipei_day(a, b):
    return (a + m.H8_MS) // m.DAY_MS == (b + m.H8_MS) // m.DAY_MS


class ReviewerCasesDE(unittest.TestCase):
    def test_d_same_day_opening_offsets_2ms_1s_3h_record_allow_or_reject(self):
        cases = (
            ("2ms", 2),
            ("1s", 1000),
            ("3h", 3 * 3600 * 1000),
        )
        for label, offset in cases:
            with self.subTest(offset=label):
                fill = START - offset
                self.assertTrue(same_taipei_day(fill, START), label)
                self.assertLess(fill, START)
                value, detail = recover(fill, START, open_ctime=fill - 5000)
                allowed = bool(detail.get("ok")) and value is not None
                reason = detail.get("reason")
                print(
                    f"REVIEWER_OBS_D offset={label} ({offset}ms) "
                    f"same_taipei_day=True allowed={allowed} "
                    f"reason={reason!r} value={value!r}",
                    flush=True,
                )
                if allowed:
                    self.assertEqual(
                        detail["verified_time_offsets"][0]["fill_minus_position_created_ms"],
                        -offset,
                    )
                # Record actual allow/reject; do not invent a cutoff.

    def test_e_control_foreign_filltime_inside_window_is_rejected(self):
        fill = START - 3
        foreign = dict(
            instId=_SYN_INST, ordId=_FOREIGN_ORD, clOrdId="",
            side="sell", posSide="short", tdMode="cross", accFillSz="1",
            cTime=str(fill - 10_000),
            fillTime=str(START - 1),  # actual fill inside [ft, start]
        )
        value, detail = recover(fill, START, open_ctime=fill - 5000, extra_orders=[foreign])
        print(
            f"REVIEWER_OBS_E_CONTROL allowed={bool(detail.get('ok'))} "
            f"reason={detail.get('reason')!r} value={value!r}",
            flush=True,
        )
        self.assertIsNone(value)
        self.assertEqual(detail["reason"], "opening_window_foreign_fill")

    def test_e_foreign_open_only_earlier_ctime_no_filltime_no_utime(self):
        """External short-open has no fillTime/uTime, only an earlier cTime.

        The intended actual fill would be inside [ft, start], but those fields
        are absent so the code can only see the earlier cTime via _fill_ts.
        Record whether that is treated as outside the window (not rejected).
        """
        fill = START - 3
        foreign = dict(
            instId=_SYN_INST, ordId=_FOREIGN_ORD, clOrdId="",
            side="sell", posSide="short", tdMode="cross", accFillSz="1",
            cTime=str(fill - 10_000),  # earlier than the window start (ft)
        )
        self.assertNotIn("fillTime", foreign)
        self.assertNotIn("uTime", foreign)
        # Sanity: if fillTime were present and in-window, _fill_ts would see it.
        self.assertTrue(fill <= (START - 1) <= START)
        self.assertLess(int(foreign["cTime"]), fill)

        value, detail = recover(fill, START, open_ctime=fill - 5000, extra_orders=[foreign])
        allowed = bool(detail.get("ok")) and value is not None
        print(
            f"REVIEWER_OBS_E_SUBJECT no_fillTime_no_uTime only_earlier_cTime "
            f"allowed={allowed} reason={detail.get('reason')!r} value={value!r}",
            flush=True,
        )
        # Observed behaviour is the finding; do not force a pass/fail policy here.
        self.assertIn("ok", detail)


if __name__ == "__main__":
    unittest.main(verbosity=2)
