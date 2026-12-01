"""Offline unit tests for lb1_forward_paper_logger.py (no network, no private keys)."""
import ast
import unittest
from pathlib import Path
import importlib.util

BASE = Path(__file__).resolve().parent
H4 = 14_400_000


def _load_logger():
    spec = importlib.util.spec_from_file_location("lb1_fwd", str(BASE / "lb1_forward_paper_logger.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_rows(start_ms, closes):
    return [[str(start_ms + i * H4), str(c), str(c), str(c), str(c), "1", "1", "1", "1"] for i, c in enumerate(closes)]


class TestLB1ForwardLogger(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load_logger()
        cls.src = (BASE / "lb1_forward_paper_logger.py").read_text(encoding="utf-8")

    def test_01_ast_and_strict_public_only_guard(self):
        ast.parse(self.src)
        self.assertNotIn("trade/order", self.src)
        self.assertNotIn("OK-ACCESS-SIGN", self.src)
        with self.assertRaises(ValueError):
            self.mod.public_get("trade/order", {})

    def test_02_c3_1600_warmup_and_short_history_guard(self):
        t0 = 1700006400000
        rows_300 = _make_rows(t0, [100.0] * 300)
        ok, reason, info = self.mod.evaluate_c3_btc_regime_from_rows(rows_300, t0 + 300 * H4)
        self.assertFalse(ok)
        self.assertEqual(reason, "c3_history_short")
        self.assertEqual(info["run_len"], 300)

        rows_1600 = _make_rows(t0, [100.0] * 1600)
        ok2, reason2, _ = self.mod.evaluate_c3_btc_regime_from_rows(rows_1600, t0 + 1600 * H4)
        self.assertTrue(ok2)
        self.assertEqual(reason2, "c3_allow_short")

    def test_03_pool_diff_and_ex286_exclusions(self):
        d = self.mod.compute_pool_diff({"SOL-USDT-SWAP", "RVN-USDT-SWAP"}, {"SOL-USDT-SWAP", "NEW-USDT-SWAP"})
        self.assertEqual(d["added"], ["NEW-USDT-SWAP"])
        self.assertEqual(d["removed"], ["RVN-USDT-SWAP"])
        for sym in ("BTC", "ETH", "XAU", "USDC", "USDT", "FDUSD", "USDE"):
            self.assertIn(sym, self.mod.DEFAULT_EXCLUDED_BASES)


if __name__ == "__main__":
    unittest.main()
