#!/usr/bin/env python3
"""C3 entry v3 checks: validate/main input gate, refusals, and the real patched engine
new-order contact on a tiny synthetic symbol set. No main(), no history, no download.
Env: C3_IMPL_DIR (fixed-start module dir), C3_HEAD_RUNNER, C3_ENGINE_DIR, C3_ADAPTER_DIR,
C3_BTC_4H, C3_MANIFEST.
"""
import hashlib, importlib.util, json, os, sys, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
HERE = Path(__file__).resolve().parent
def _load(p, n):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
HEAD = _load(os.environ["C3_HEAD_RUNNER"], "head_runner")
NEW = _load(HERE / "run_combo_l02_opt01_shared_backtest.c3_entry_local.py", "entry_runner")
H4 = NEW.H4
BTC = Path(os.environ["C3_BTC_4H"]); MAN = Path(os.environ["C3_MANIFEST"])
def sz(p): return len(Path(p).read_bytes())
def sh(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
S0 = HEAD.parse_utc_ms if hasattr(HEAD, "parse_utc_ms") else None
START = NEW._c3_parse_utc_ms("2023-01-01T00:00:00Z"); END = NEW._c3_parse_utc_ms("2026-11-26T12:00:00Z")
def args(**kw):
    d = dict(candidate_id=NEW.C3_ID, c3_btc_4h=str(BTC), c3_btc_4h_size=sz(BTC), c3_btc_4h_sha256=sh(BTC),
             c3_manifest=str(MAN), c3_manifest_size=sz(MAN), c3_manifest_sha256=sh(MAN), signal_snapshot=None)
    d.update(kw); return SimpleNamespace(**d)
def write_tmp(b):
    f = tempfile.NamedTemporaryFile(delete=False, suffix=".json"); f.write(b); f.close(); return f.name

class Validate(unittest.TestCase):
    def test_c3_without_inputs_same_refusal_as_head(self):
        with self.assertRaises(RuntimeError) as e:
            NEW.validate_candidate_args(SimpleNamespace(candidate_id=NEW.C3_ID))
        self.assertEqual(str(e.exception), HEAD.C3_REFUSAL)
        with self.assertRaises(RuntimeError):
            NEW.validate_candidate_args(args(c3_manifest_sha256=None))
    def test_c3_inputs_without_c3_refused(self):
        with self.assertRaises(RuntimeError):
            NEW.validate_candidate_args(args(candidate_id=None))
    def test_none_unchanged(self):
        a = SimpleNamespace(candidate_id=None)
        NEW.validate_candidate_args(a); HEAD.validate_candidate_args(a)
    def test_c3_needs_impl_dir(self):
        old = os.environ.pop("C3_IMPL_DIR")
        try:
            with self.assertRaises(RuntimeError):
                NEW.validate_candidate_args(args())
        finally:
            os.environ["C3_IMPL_DIR"] = old
    def test_c3_full_inputs_pass(self):
        NEW.validate_candidate_args(args())

class Inputs(unittest.TestCase):
    def test_real_inputs_load(self):
        c = NEW.load_c3_inputs(args(), START, END)
        self.assertEqual(c["n_bars"], 8920)
        self.assertEqual(len(c["manifest_runs"]), 1)
    def test_sha_size_missing_refused(self):
        for a in (args(c3_btc_4h_sha256="0" * 64), args(c3_btc_4h_size=1), args(c3_btc_4h=str(BTC) + ".nope"),
                  args(c3_manifest_sha256="0" * 64)):
            with self.assertRaises(RuntimeError):
                NEW.load_c3_inputs(a, START, END)
    def test_time_not_covered_refused(self):
        with self.assertRaises(RuntimeError) as e:
            NEW.load_c3_inputs(args(), START, NEW._c3_parse_utc_ms("2026-12-31T00:00:00Z"))
        self.assertIn("cover", str(e.exception))
        with self.assertRaises(RuntimeError):
            NEW.load_c3_inputs(args(), NEW._c3_parse_utc_ms("2022-10-01T00:00:00Z"), END)
    def test_manifest_mismatch_refused(self):
        runs = json.loads(MAN.read_text())["runs"]
        s, e = runs[0]
        fake = {"runs": [[s, s + 10 * H4], [s + 12 * H4, e]]}
        p = write_tmp(json.dumps(fake).encode())
        with self.assertRaises(RuntimeError) as ex:
            NEW.load_c3_inputs(args(c3_manifest=p, c3_manifest_size=sz(p), c3_manifest_sha256=sh(p)), START, END)
        self.assertIn("manifest", str(ex.exception))
    def test_cropped_file_refused_by_manifest(self):
        doc = json.loads(BTC.read_text()); doc["rows"] = doc["rows"][30:]
        p = write_tmp(json.dumps(doc, separators=(",", ":")).encode())
        with self.assertRaises(RuntimeError):
            NEW.load_c3_inputs(args(c3_btc_4h=p, c3_btc_4h_size=sz(p), c3_btc_4h_sha256=sh(p)), START, END)

class EngineContact(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.environ["C3_ENGINE_DIR"])
        import b6_sim_portable as b6
        sim, cls.src_sha, cls.src = NEW._build_combo_sim(b6); cls.sim = staticmethod(sim)
        AD = Path(os.environ["C3_ADAPTER_DIR"])
        lm = _load(AD / "run_long_struct_bounded_backtest.py", "lad"); sm = _load(AD / "run_retest24_bounded_backtest.py", "sad")
        ld = lm.DEFAULT_EXIT_BY_CANDIDATE[NEW.LONG_CANDIDATE]
        ls = lm.make_sim_spec(NEW.LONG_CANDIDATE, ld["tp_pct"], ld["sl_pct"], ld["ttl_hours"], 12, ld["risk_per_trade"])
        ss = sm.make_retest24_spec("R1", 150.0, 600.0)
        spec = {k: ls[k] for k in NEW.COST_KEYS}
        spec["legs"] = [dict(ls["legs"][0]), dict(ss["legs"][0])]
        cls.spec = spec
        cls.c3 = NEW.load_c3_inputs(args(), START, END)
        c3f = cls.c3["wiring"].c3f
        cls.T_long = cls.T_short = None
        for o, _ in cls.c3["bars"][400:]:
            r = c3f.regime_at(o + H4, cls.c3["bars"], cls.c3["manifest_runs"])
            if r["reason"] == c3f.ALLOW_LONG and cls.T_long is None: cls.T_long = o + H4
            if r["reason"] == c3f.ALLOW_SHORT and cls.T_short is None: cls.T_short = o + H4
            if cls.T_long and cls.T_short: break
    def run_at(self, T, with_c3):
        insts = ["AAA-USDT-SWAP", "BBB-USDT-SWAP"]
        bars = [T + i * 1800000 for i in range(16)]
        raw = {}
        for inst in insts:
            rows = [(100.0, 100.5, 99.5, 100.0) for _ in bars]
            raw[inst] = {"d30": ({t: j for j, t in enumerate(bars)}, rows), "fmap": {}, "tickSz": 0.01}
        cands = {T: [(0, 0, "AAA-USDT-SWAP", 100.0, False), (1, 1, "BBB-USDT-SWAP", 100.0, False)]}
        ctrl = {"global_max_slots": 0, "global_daily_loss_u": 0.0, "same_inst_policy": "off",
                "leg_sides": ["long", "short"], "uncomputable": {}, "leg_day_offset_ms": 0}
        if with_c3:
            ctrl["c3"] = {"bars": self.c3["bars"], "manifest_runs": self.c3["manifest_runs"], "wiring": self.c3["wiring"], "counts": {}, "events": []}
        r = self.sim(raw, bars, self.spec, ov_raw_ts={}, cands_pre=cands, max_lev_pre={i: 10.0 for i in insts},
                     record_events=True, record_trades_detail=True, fill_mode="cross_1tick", delay_first_bar=False, combo=ctrl)
        leg_of = {"AAA-USDT-SWAP": 0, "BBB-USDT-SWAP": 1}
        legs = sorted({leg_of[o["inst"]] for o in r.get("_ord_log", [])})
        self.last = {k: v for k, v in r.items() if k != "_combo"}
        return legs, ctrl
    def test_c3_off_matches_head_runner(self):
        hsim, hsha, hsrc = HEAD._build_combo_sim(sys.modules["b6_sim_portable"])
        self.assertEqual(hsha, self.src_sha)
        mine = self.run_at(self.T_long, False)
        keep = type(self).__dict__["sim"]
        try:
            type(self).sim = staticmethod(hsim)
            theirs = self.run_at(self.T_long, False)
        finally:
            type(self).sim = keep
        self.assertEqual(mine[0], theirs[0])
    def test_gate_line_before_new_pend(self):
        g = self.src.find("_combo_gate(_cb, li, inst, t30, pos, pend, legs): continue")
        p = self.src.find('pend[(li, inst)] = {"px": px')
        c = self.src.find("if (li, inst) in pos or (li, inst) in pend")
        self.assertTrue(0 < c < g < p)
    def test_no_c3_both_legs_order(self):
        self.assertEqual(self.run_at(self.T_long, False)[0], [0, 1])
    def test_c3_long_regime_blocks_short_new_order(self):
        legs, ctrl = self.run_at(self.T_long, True)
        self.assertEqual(legs, [0])
        self.assertEqual(sum(ctrl["c3"]["counts"].values()), 1)
    def test_c3_short_regime_blocks_long_new_order(self):
        legs, ctrl = self.run_at(self.T_short, True)
        self.assertEqual(legs, [1])

if __name__ == "__main__":
    unittest.main()
