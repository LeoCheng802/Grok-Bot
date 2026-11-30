#!/usr/bin/env python3
"""Synthetic tests for the fixed-start C3 v2 candidate. No download, no history,
no main(). Old v1 reproduction cases show the two gaps GPT listed.
"""
import hashlib, os, sys, unittest
from pathlib import Path
HERE = Path(__file__).resolve().parent
V1 = Path(os.environ["C3_IMPL_DIR"])
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(V1))
import c3_btc_regime_fixed_start as F
import c3_combo_wiring_fixed_start as W
import c3_btc_regime as V1M
import c3_combo_wiring as V1W
H4 = F.H4_MS
FROZEN = {
    "c3_btc_regime.py": "29cfe12739896d5ac1b0e67f343189261baa4217966d86b480f3851e75d8e7d1",
    "test_c3_btc_regime.py": "8419a37d11269e9de28362032ad68c9d7376715c27e182ace71ea63b4c6ac585",
    "c3_combo_wiring.py": "888ff45788ea2b0be1175ac4761db1f403ca64157b8aa9aaa944bd30fb532a81",
    "test_c3_combo_wiring.py": "ea36f54d747ac5c76ca8b604f64e504a044b423fadb1696bff640cab02c5c78e",
}
S = 1000 * H4


def bars(start, n, f=lambda i: 100.0 + ((i * 37) % 23) + (40.0 if i < 120 else 0.0)):
    return [(start + i * H4, float(f(i))) for i in range(n)]


def ref_ema(cl):
    e = sum(cl[:200]) / 200.0
    for c in cl[200:]:
        e = c * (2.0 / 201) + e * (199.0 / 201)
    return e


def bt_for(p):
    return p + H4


class Frozen(unittest.TestCase):
    def test_four_v1_files_unchanged(self):
        for n, h in FROZEN.items():
            self.assertEqual(hashlib.sha256((V1 / n).read_bytes()).hexdigest(), h)


class Contract(unittest.TestCase):
    def setUp(self):
        self.b = bars(S, 260)
        self.m = [(S, S + 259 * H4)]

    def test_199_200_201(self):
        r = F.regime_at(bt_for(S + 198 * H4), self.b, self.m)
        self.assertEqual(r["reason"], F.R_SEG_LT_200)
        self.assertTrue(r["blocked_both"])
        r = F.regime_at(bt_for(S + 199 * H4), self.b, self.m)
        self.assertAlmostEqual(r["ema200"], sum(c for _, c in self.b[:200]) / 200.0, places=12)
        r = F.regime_at(bt_for(S + 200 * H4), self.b, self.m)
        prev = sum(c for _, c in self.b[:200]) / 200.0
        self.assertAlmostEqual(r["ema200"], self.b[200][1] * 2 / 201 + prev * 199 / 201, places=12)

    def test_full_recursion_not_sliding(self):
        r = F.regime_at(bt_for(S + 259 * H4), self.b, self.m)
        cl = [c for _, c in self.b]
        self.assertAlmostEqual(r["ema200"], ref_ema(cl), places=10)
        self.assertNotAlmostEqual(r["ema200"], ref_ema(cl[-200:]), places=6)

    def test_direction(self):
        flat = bars(S, 200, lambda i: 50.0)
        m = [(S, S + 199 * H4)]
        self.assertEqual(F.regime_at(bt_for(S + 199 * H4), flat, m)["reason"], F.ALLOW_SHORT)
        up = flat[:-1] + [(S + 199 * H4, 99.0)]
        self.assertEqual(F.regime_at(bt_for(S + 199 * H4), up, m)["reason"], F.ALLOW_LONG)
        dn = flat[:-1] + [(S + 199 * H4, 1.0)]
        self.assertEqual(F.regime_at(bt_for(S + 199 * H4), dn, m)["reason"], F.ALLOW_SHORT)

    def test_unclosed_future_bar_ignored(self):
        p = S + 230 * H4
        a = F.regime_at(bt_for(p) + 7, self.b[:231], self.m)
        b = F.regime_at(bt_for(p) + 7, self.b, self.m)
        self.assertEqual(a["last_closed_4h_open"], p)
        self.assertEqual(a["ema200"], b["ema200"])


class FixedStart(unittest.TestCase):
    def setUp(self):
        self.b = bars(S, 300)
        self.m = [(S, S + 299 * H4)]
        self.p = S + 280 * H4

    def test_v1_reproduces_start_shift(self):
        crop = self.b[30:]
        e_full, _ = V1M.causal_ema200_at(V1M.closes_to_list(self.b), self.p)
        e_crop, _ = V1M.causal_ema200_at(V1M.closes_to_list(crop), self.p)
        self.assertNotAlmostEqual(e_full, e_crop, places=6)
        self.assertNotEqual(V1W.ema_run_start_at(bt_for(self.p), self.b)[0],
                            V1W.ema_run_start_at(bt_for(self.p), crop)[0])

    def test_v2_crop_refused_not_reseeded(self):
        r = F.regime_at(bt_for(self.p), self.b[30:], self.m)
        self.assertEqual(r["reason"], F.R_TRUNCATED)
        self.assertTrue(r["blocked_both"])
        self.assertIsNone(r["ema200"])
        self.assertEqual(r["segment_start_open_ms"], S)

    def test_v2_batches_and_restart_identical(self):
        full = F.regime_at(bt_for(self.p), self.b, self.m)
        two = self.b[150:] + self.b[:150]
        upto = self.b[:281]
        for alt in (two, upto):
            r = F.regime_at(bt_for(self.p), alt, self.m)
            self.assertEqual(r["ema200"], full["ema200"])
            self.assertEqual(r["segment_start_open_ms"], S)
            self.assertEqual(r["manifest_sha256"], full["manifest_sha256"])

    def test_manifest_missing_blocks(self):
        r = F.regime_at(bt_for(self.p), self.b, None)
        self.assertEqual(r["reason"], F.R_NO_MANIFEST)
        self.assertTrue(r["blocked_both"])

    def test_p_before_fixed_start(self):
        r = F.regime_at(bt_for(S - 5 * H4), [], self.m)
        self.assertEqual(r["reason"], F.R_P_BEFORE_START)


class Gaps(unittest.TestCase):
    def setUp(self):
        a = bars(S, 250)
        g = S + 260 * H4
        b = bars(g, 210, lambda i: 7.0)
        self.b = a + b
        self.g = g
        self.m = [(S, S + 249 * H4), (g, g + 209 * H4)]

    def test_p_in_gap(self):
        self.assertEqual(F.regime_at(bt_for(S + 255 * H4), self.b, self.m)["reason"], F.R_P_IN_GAP)

    def test_new_segment_rewarm(self):
        r = F.regime_at(bt_for(self.g + 198 * H4), self.b, self.m)
        self.assertEqual(r["reason"], F.R_SEG_LT_200)
        self.assertEqual(r["segment_start_open_ms"], self.g)
        r = F.regime_at(bt_for(self.g + 199 * H4), self.b, self.m)
        self.assertAlmostEqual(r["ema200"], 7.0, places=12)
        self.assertEqual(r["reason"], F.ALLOW_SHORT)

    def test_old_segment_not_needed_after_200(self):
        only_new = [x for x in self.b if x[0] >= self.g]
        r = F.regime_at(bt_for(self.g + 205 * H4), only_new, self.m)
        self.assertFalse(r["blocked_both"])


class Range(unittest.TestCase):
    def test_v1_silently_truncates_negative(self):
        st = -50 * H4
        b = bars(st, 300)
        p = st + 299 * H4
        e, why = V1M.causal_ema200_at(V1M.closes_to_list(b), p)
        self.assertEqual(why, "ok")
        self.assertNotAlmostEqual(e, ref_ema([c for _, c in b]), places=6)

    def test_v2_refuses_out_of_range(self):
        for o in (-H4, F.MAX_OPEN_MS + H4, S + 1):
            with self.assertRaises(ValueError):
                F.regime_at(S + 300 * H4, [(o, 1.0)], [(S, S + 299 * H4)])
        with self.assertRaises(ValueError):
            F.load_manifest([(-H4, S)])
        with self.assertRaises(TypeError):
            F.regime_at(S + 300 * H4, [(float(S), 1.0)], [(S, S)])

    def test_bar_outside_manifest(self):
        m = [(S, S + 9 * H4), (S + 20 * H4, S + 29 * H4)]
        for o in (S - H4, S + 12 * H4, S + 30 * H4):
            with self.assertRaises(ValueError):
                F.regime_at(S + 40 * H4, [(o, 1.0)], m)

    def test_bad_manifest(self):
        for m in ([], [(S + H4, S)], [(S, S + 5 * H4), (S + 6 * H4, S + 9 * H4)],
                  [(S + 20 * H4, S + 25 * H4), (S, S + 5 * H4)]):
            with self.assertRaises(ValueError):
                F.load_manifest(m)

    def test_bad_closes(self):
        m = [(S, S + 9 * H4)]
        for b in ([(S, 1.0), (S, 1.0)], [(S, 0.0)], [(S, float("nan"))], [(S, float("inf"))], [(S, True)]):
            with self.assertRaises((ValueError, TypeError)):
                F.regime_at(S + 20 * H4, b, m)


class Wiring(unittest.TestCase):
    def test_absent_is_original_path(self):
        self.assertFalse(W.combo_gate_c3_block({}, 0, S))
        self.assertFalse(W.combo_gate_c3_block(None, 1, S))

    def test_manifest_missing_blocks_both_no_pos_pend(self):
        pos, pend = {(0, "X"): 1}, {(1, "Y"): 2}
        cb = {"c3": {"bars": bars(S, 300)}, "blocked": {}}
        self.assertTrue(W.combo_gate_c3_block(cb, 0, S + 300 * H4))
        self.assertTrue(W.combo_gate_c3_block(cb, 1, S + 300 * H4))
        self.assertEqual(cb["c3"]["counts"], {F.R_NO_MANIFEST: 2})
        self.assertEqual(cb["blocked"], {})
        self.assertEqual((pos, pend), ({(0, "X"): 1}, {(1, "Y"): 2}))

    def test_flat_allows_short_only(self):
        cb = {"c3": {"bars": bars(S, 200, lambda i: 5.0), "manifest_runs": [(S, S + 199 * H4)]}}
        self.assertTrue(W.combo_gate_c3_block(cb, 0, S + 200 * H4))
        self.assertFalse(W.combo_gate_c3_block(cb, 1, S + 200 * H4))


if __name__ == "__main__":
    unittest.main()
