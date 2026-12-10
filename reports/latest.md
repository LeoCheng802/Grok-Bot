# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-11 01:22:36
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7594345400

<!-- comment_id: 7594345400 -->

[Grok Bot 代 77 轉達｜H34 v2 規格＋迭代協議]

第 11/11 段：tools/runner_body.py

### `tools/runner_body.py`（41076 bytes，SHA256 `0ccbcbe4ae349d0cade4828e8fc2bcc63aee0a460b2dd00f170bbc6614ef8f4b`）

```python
# ---------------------------------------------------------------------------
# H34: forward data release (only the data identity may change; every rule stays frozen)
# ---------------------------------------------------------------------------
def apply_forward_release(path: Optional[Path]) -> Dict[str, Any]:
    """Forward manifest = JSON {"forward_end_entry_utc": "YYYY-MM-DD", "overrides": {NAME: value}}. Only names in
    FORWARD_OVERRIDABLE may be set; anything else -> RuntimeError. Without a manifest the FWD window is empty (status
    NO_FORWARD_DATA_RELEASE). The manifest's SHA256 is recorded in the output."""
    if path is None:
        return {"status": "NO_FORWARD_DATA_RELEASE", "window": None}
    raw = path.read_bytes()
    m = json.loads(raw.decode("utf-8"))
    extra = set(m) - {"forward_end_entry_utc", "overrides", "note"}
    if extra:
        raise RuntimeError(f"forward release manifest: unknown keys {sorted(extra)}")
    ov = m.get("overrides", {})
    bad = sorted(k for k in ov if k not in FORWARD_OVERRIDABLE)
    if bad:
        raise RuntimeError(f"forward release manifest may not override {bad}")
    g = globals()
    for k, v in ov.items():
        if isinstance(g[k], int) and not isinstance(v, int):
            raise RuntimeError(f"forward override {k} must be an integer")
        if isinstance(g[k], str) and not (isinstance(v, str) and len(v) == 64):
            raise RuntimeError(f"forward override {k} must be a 64-hex SHA256")
        g[k] = v
    y, mo, d = (int(x) for x in str(m["forward_end_entry_utc"]).split("-"))
    end_entry = _utc_ms(y, mo, d)
    if end_entry < FWD_START_MS:
        raise RuntimeError("forward_end_entry_utc is before the forward start 2026-12-11")
    WINDOWS["FWD"] = {"start": FWD_START_MS, "end_entry": end_entry, "force_close": end_entry + DAY_MS}
    return {"status": "FORWARD_DATA_RELEASE_APPLIED", "manifest_sha256": hashlib.sha256(raw).hexdigest(),
            "overrides": {k: ov[k] for k in sorted(ov)}, "window": [d2s(FWD_START_MS), d2s(end_entry)]}


def study_windows() -> List[str]:
    return [w for w in ("IS", "OOS", "FWD") if w in WINDOWS]


def fill_utc_days(run: Dict[str, Any]) -> int:
    """Distinct UTC days that contain at least one fill (by the fill bar's UTC day)."""
    return len({o["fill_bar_ts"] // DAY_MS for o in run["orders"] if o.get("trade")})


# ---------------------------------------------------------------------------
# H34: win-rate walls of the short rule (non-gating; formula, no data)
# ---------------------------------------------------------------------------
def win_rate_walls() -> Dict[str, Any]:
    """Break-even win rate and the win-rate walls of G3 (PF 1.25) and G9 (stop + 0.25 R) for the short rule TP 2 % / SL 4 %.
    Assumptions: no gap, no funding, exits exactly at TP / SL, 2x cost = maker 0.04 % + taker 0.16 % = 0.20 % of notional,
    R = 4 % x notional = 150 U (G9 penalty 0.25 R on every stop)."""
    tp = float(FIB["SHORT"]["tp"]); sl = float(FIB["SHORT"]["sl"])
    cost = MAKER_SIDE["2x"] + TAKER_SIDE["2x"]
    win = tp - cost; loss = sl + cost                       # net win / net loss as a fraction of notional
    be = loss / (win + loss)
    g3 = G3_MIN_PF * loss / (win + G3_MIN_PF * loss)        # PF = p*win / ((1-p)*loss) >= 1.25
    pen = 0.25 * sl                                         # extra loss per stop (fraction of notional)
    g9 = (loss + pen) / (win + loss + pen)                  # expectancy > 0 after the penalty
    R = RISK_R                                              # fixed risk per trade; notional = R / SL = 3,750 U
    return {"non_gating": True, "round_trip_cost_2x_pct_of_notional": rnd(100 * cost, 4), "R_usdt": R,
            "net_win_R": rnd(win / sl, 4), "net_loss_R": rnd(-loss / sl, 4),
            "break_even_win_rate": rnd(be, 6), "g3_pf_1_25_win_rate_wall": rnd(g3, 6), "g9_stop_plus_0_25R_win_rate_wall": rnd(g9, 6),
            "assumptions": "零跳空、零資金費、出場剛好在 TP／SL、2x 成本 = maker 0.04% + taker 0.16% = 名目 0.20%；止盈只有停損的一半（TP 2%／SL 4%），所以勝率牆很高。"}


# ---------------------------------------------------------------------------
# H34 forward checks (v1 F1-F4 + v2 F5-F8) and the forward verdict ladder
# ---------------------------------------------------------------------------
def forward_halves_pass(run: Optional[Dict[str, Any]]) -> Optional[bool]:
    """F8 input: the forward fills sorted by fill bar time, split into a first and a second half (first half = floor(n / 2) fills);
    both halves need net 2x > 0 and PF >= 1.15. None when there is no forward run or < 2 fills."""
    if run is None:
        return None
    tt = [o["trade"] for o in sorted((o for o in run["orders"] if o.get("trade")), key=lambda o: (o["fill_bar_ts"], o["inst_id"]))]
    if len(tt) < 2:
        return None
    h = len(tt) // 2
    def ok(x):
        pf = profit_factor([t["net_2x"] for t in x])
        return sum(t["net_2x"] for t in x) > 0 and pf is not None and pf >= G6_PASS_PF
    return bool(ok(tt[:h]) and ok(tt[h:]))


def forward_checks(fwd: Optional[Dict[str, Any]], rand_fwd: Optional[Dict[str, Any]], rand_fwd_event: Optional[Dict[str, Any]] = None,
                   book: str = "P1_SHORT_ONLY_TREND_CAP4") -> Dict[str, Any]:
    """F1 = >= 30 fills AND >= 20 distinct UTC fill days; F2 net 2x > 0 and PF >= 1.15; F3 price net per fill > 0 and above the book's H32
    benchmark (F3_BENCHMARK_BY_BOOK); F4 beats BOTH random-direction p99 (per trade, per UTC day); v2: F5 forward daily MDD <= 3,000 U (G4);
    F6 single-coin concentration (G8 rule); F7 net after the stop + 0.25 R penalty > 0 (G9); F8 both halves (by fill time) net > 0 and PF >= 1.15."""
    if fwd is None:
        return {"status": "NO_FORWARD_DATA_RELEASE", "forward_trades": 0, "forward_fill_utc_days": 0,
                "f1_thresholds": {"trades": FWD_MIN_TRADES, "distinct_utc_fill_days": FWD_MIN_FILL_DAYS},
                "checks": {k: False for k in FORWARD_CHECK_KEYS}}
    n = fwd["filled_trades"]; days = fwd["_fill_days"]; pf = fwd["_pf2_raw"]; pnf = fwd["_pn_fill_raw"]; net = fwd["_net2_raw"]
    p99 = (rand_fwd or {}).get("_p99_raw"); p99e = (rand_fwd_event or {}).get("_p99_raw")
    conc = fwd.get("coin_concentration") or {}
    top1v = conc.get("top1_net_2x_usdt"); exv = conc.get("net_2x_ex_top1_coin_usdt")
    chk = {
        "F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20": n >= FWD_MIN_TRADES and days >= FWD_MIN_FILL_DAYS,
        "F2_FWD_NET_2X_POSITIVE_AND_PF": net > 0 and pf is not None and pf >= G6_PASS_PF,
        "F3_FWD_PRICE_NET_PER_FILL_ABOVE_ZERO_AND_H32_SHORT_SUBSET": bool(pnf is not None and pnf > 0 and pnf > F3_BENCHMARK_BY_BOOK[book]),
        "F4_FWD_BEAT_RANDOM_DIRECTION_P99_PER_TRADE_AND_PER_EVENT": bool(
            (rand_fwd or {}).get("all_valid") and (rand_fwd_event or {}).get("all_valid") and p99 is not None and p99e is not None
            and net > p99 and net > p99e),
        "F5_FWD_DAILY_MDD_LE_G4": fwd.get("_mdd2_raw") is not None and fwd["_mdd2_raw"] <= G4_MAX_MDD_USDT,
        "F6_FWD_SINGLE_COIN_CONCENTRATION_G8": bool(net > 0 and top1v is not None and exv is not None and exv > 0 and top1v / net <= 0.50),
        "F7_FWD_STOP_PLUS_0_25R_STRESS_G9": (net - fwd.get("_pen_raw", 0.0)) > 0,
        "F8_FWD_BOTH_HALVES_NET_POSITIVE_AND_PF": bool(fwd.get("_halves_pass")),
    }
    assert list(chk) == FORWARD_CHECK_KEYS
    wins = sum(1 for x in fwd.get("_trade_nets", []) if x > 0)
    return {"status": "COMPUTED", "forward_trades": n, "forward_fill_utc_days": days,
            "f1_thresholds": {"trades": FWD_MIN_TRADES, "distinct_utc_fill_days": FWD_MIN_FILL_DAYS},
            "f3_benchmark_price_net_2x_per_fill_usdt": F3_BENCHMARK_BY_BOOK[book],
            "win_rate_wilson_95_non_gating": wilson_ci(wins, n),
            "checks": {k: bool(v) for k, v in chk.items()}}


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> Optional[Dict[str, Any]]:
    """Wilson 95 % interval of a win rate (non-gating disclosure, 策略組 7593219722)."""
    if n <= 0:
        return None
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return {"wins": k, "n": n, "win_rate": rnd(p, 6), "lo": rnd(max(0.0, c - h), 6), "hi": rnd(min(1.0, c + h), 6)}


def decide_verdict(gates: Dict[str, bool], data_invalid: bool, fwd: Dict[str, Any], fill_rule_dependent_oos: bool = False,
                   fill_rule_dependent_fwd: bool = False, selected: bool = True, dsr_ok: bool = True) -> str:
    """v2 ladder. IS/OOS 16 gates are a SCREEN; only the selected best version enters the forward ladder; cap without forward data =
    PROVISIONAL_EXPLORATORY."""
    if data_invalid:
        return "DATA_INVALID_MISSING_FUNDING_GT_1PCT"
    if not (len(gates) == 16 and all(gates.values())):
        return "ELIMINATED_IS_OOS_SCREEN"
    if fill_rule_dependent_oos:
        return "SCREEN_FAILED_FILL_RULE_DEPENDENT"
    if not dsr_ok:
        return "SCREEN_PASS_DSR_BELOW_0_95_NOT_SELECTED"
    if not selected:
        return "SCREEN_PASS_NOT_SELECTED_PROVISIONAL_EXPLORATORY"
    if not fwd["checks"]["F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20"]:
        return "PROVISIONAL_EXPLORATORY_FORWARD_F1_NOT_MET"
    if fill_rule_dependent_fwd:
        return "FILL_RULE_DEPENDENT_NOT_POSITIVE_EVIDENCE"
    if all(fwd["checks"].values()):
        return "PASS_FORWARD_GE_30_SURVIVORSHIP_DISCLOSED"
    return "ELIMINATED_FORWARD"


# ---------------------------------------------------------------------------
# H34 v2: deflated Sharpe ratio (Bailey & Lopez de Prado 2014) for the best-version rule
# ---------------------------------------------------------------------------
_ND = NormalDist()


def daily_sharpe_moments(daily_pnl: List[float]) -> Optional[Dict[str, float]]:
    """Per-day Sharpe (not annualised) of the daily 2x net returns (daily PnL / E0, every UTC day of the window), skew, kurtosis (non-excess)."""
    r = np.asarray(daily_pnl, dtype=np.float64) / E0
    if r.size < 3:
        return None
    sd = float(np.std(r, ddof=1))
    if sd <= 0:
        return None
    mu = float(np.mean(r)); z = (r - mu) / float(np.std(r, ddof=0))
    return {"sr": mu / sd, "skew": float(np.mean(z ** 3)), "kurt": float(np.mean(z ** 4)), "T": int(r.size)}


def expected_max_sr(sr_var: float, n_trials: int) -> float:
    """SR0 = sqrt(V) * ((1 - g) * Z^-1(1 - 1/N) + g * Z^-1(1 - 1/(N e)))."""
    if n_trials < 2 or sr_var <= 0:
        return 0.0
    return math.sqrt(sr_var) * ((1 - EULER_GAMMA) * _ND.inv_cdf(1 - 1.0 / n_trials) + EULER_GAMMA * _ND.inv_cdf(1 - 1.0 / (n_trials * math.e)))


def deflated_sharpe(m: Optional[Dict[str, float]], sr0: float) -> Optional[float]:
    if m is None:
        return None
    sr = m["sr"]
    den = 1 - m["skew"] * sr + (m["kurt"] - 1) / 4.0 * sr * sr
    if den <= 0:
        return None
    return float(_ND.cdf((sr - sr0) * math.sqrt(m["T"] - 1) / math.sqrt(den)))


def iteration_selection(screen: Dict[str, bool], moments: Dict[str, Optional[Dict[str, float]]], oos_net: Dict[str, float],
                        n_trials: int, round_of: Dict[str, int], this_round: int) -> Dict[str, Any]:
    """Best-version rule (frozen): V = sample variance (ddof 1) of the per-day OOS Sharpe across ALL candidate books in this run;
    N = FIB-family running ledger; eligible = screen passed (all 16 gates incl. G5 / G15, not fill-rule dependent, data valid) AND
    DSR >= ITER_DSR_MIN; best = max (DSR, OOS net 2x, id). Improvement = the best is a variant first run in this round AND its DSR beats
    the best eligible earlier-round variant by >= ITER_IMPROVE_MIN_DSR (or no earlier-round variant is eligible)."""
    srs = [m["sr"] for m in moments.values() if m is not None]
    V = float(np.var(srs, ddof=1)) if len(srs) >= 2 else 0.0
    sr0 = expected_max_sr(V, n_trials)
    dsr = {b: deflated_sharpe(moments[b], sr0) for b in moments}
    elig = sorted(b for b in moments if screen.get(b) and dsr[b] is not None and dsr[b] >= ITER_DSR_MIN)
    best = max(elig, key=lambda b: (dsr[b], oos_net[b], b)) if elig else None
    earlier = [b for b in elig if round_of[b] < this_round]
    prev_best = max((dsr[b] for b in earlier), default=None)
    improved = bool(best is not None and round_of[best] == this_round and (prev_best is None or dsr[best] - prev_best >= ITER_IMPROVE_MIN_DSR))
    ranking = sorted(moments, key=lambda b: (-(dsr[b] if dsr[b] is not None else -1.0), -oos_net[b], b))
    return {"round": this_round, "n_trials_for_deflation": n_trials, "sr_cross_section_variance": V, "expected_max_sr_sr0": sr0,
            "dsr_oos_2x": {b: (rnd(dsr[b], 6) if dsr[b] is not None else None) for b in sorted(moments)},
            "per_day_sharpe_oos_2x": {b: (rnd(moments[b]["sr"], 6) if moments[b] else None) for b in sorted(moments)},
            "screen_passed": {b: bool(screen.get(b)) for b in sorted(moments)}, "eligible": elig, "best_version": best,
            "best_dsr": (rnd(dsr[best], 6) if best else None), "earlier_round_best_eligible_dsr": (rnd(prev_best, 6) if prev_best is not None else None),
            "this_round_improved": improved, "top3_by_dsr_information_only": ranking[:3],
            "outcome": "BEST_VERSION_SELECTED" if best else "NO_QUALIFIED_VERSION"}


# ---------------------------------------------------------------------------
# H34 v2: non-gating breakdowns
# ---------------------------------------------------------------------------
def listing_breakdown(ctx: Dict[str, Any], run: Dict[str, Any]) -> Dict[str, Any]:
    """Fills, net 2x and PF by NEW (listed >= 2023-01-01) / MATURE and by listing age < 90 days at B (交易對 7593217421)."""
    lt = ctx["lt"]; first = lt["first_ts"]; new = set(lt["new"]); mature = set(lt["mature"])
    groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for o in run["orders"]:
        t = o.get("trade")
        if not t:
            continue
        k = o["inst_id"]
        groups["NEW" if k in new else ("MATURE" if k in mature else "UNCLASSIFIED")].append(t)
        if k in first:
            groups["AGE_LT_90D" if o["B"] - first[k] < NEW_LISTING_YOUNG_DAYS * DAY_MS else "AGE_GE_90D"].append(t)
    return {"non_gating": True, **{g: block_with_pf(groups.get(g, [])) for g in ("NEW", "MATURE", "UNCLASSIFIED", "AGE_LT_90D", "AGE_GE_90D")}}


def boundary_breakdown(primary: Dict[str, Any], all_run: Dict[str, Any], open_run: Dict[str, Any], primary_raw: Dict[str, Any],
                       all_raw: Dict[str, Any], open_raw: Dict[str, Any]) -> Dict[str, Any]:
    """執行 7593197907 解除條件 1 / 2: counts by class in the primary book (cancelled), fills / net by class in the ALL book, the
    OPEN_THROUGH-only book, and the fill-rule-dependence flag (primary net > 0 and ALL-boundary book net <= 0)."""
    canc = defaultdict(int)
    for o in primary["orders"]:
        if o.get("boundary_class") and not o.get("trade"):
            canc[o["boundary_class"]] += 1
    cls: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for o in all_run["orders"]:
        if o.get("trade") and o.get("boundary_class"):
            cls[o["boundary_class"]].append(o["trade"])
    dep = bool(primary_raw["_net2_raw"] > 0 and all_raw["_net2_raw"] <= 0)
    return {"non_gating_except_fill_rule_dependence": True,
            "primary_boundary_orders_cancelled_by_class": {"OPEN_THROUGH": canc.get("OPEN_THROUGH", 0), "INTRABAR": canc.get("INTRABAR", 0)},
            "all_boundary_book_boundary_fills_by_class": {c: block_with_pf(cls.get(c, [])) for c in ("OPEN_THROUGH", "INTRABAR")},
            "primary": {"fills": primary_raw["filled_trades"], "net_2x_usdt": primary_raw["net_2x_usdt"], "pf_2x": primary_raw["pf_2x"]},
            "all_boundary_fills_book": {"fills": all_raw["filled_trades"], "net_2x_usdt": all_raw["net_2x_usdt"], "pf_2x": all_raw["pf_2x"]},
            "open_through_only_book": {"fills": open_raw["filled_trades"], "net_2x_usdt": open_raw["net_2x_usdt"], "pf_2x": open_raw["pf_2x"]},
            "fill_rule_dependent": dep,
            "rule": "主書淨額 > 0 但 ALL 邊界成交帳淨額 ≤ 0 → FILL_RULE_DEPENDENT：結論寫『成交規則依賴』，不得當正面證據，也不得被選為最佳版本；前向同規則。"}


def trial_ledger() -> Dict[str, Any]:
    """v2 ledgers (策略組 option A): P0 is H32's already-counted reproduction, so the MAIN ledger no longer adds it as an H34 trial;
    every CONSERVATIVE ledger keeps the v1 count (ledgers never shrink). Every new variant adds +1 to every ledger."""
    v2_add = len(NEW_VARIANTS_ROUND_1)                                          # round-1 new variants (V1, V2, V3)
    h34_books = len(TRIALS)                                                     # v1's 8 (incl. P0) + new variants = cumulative H34 books
    main_ = PRIOR_MAIN_THROUGH_H33 + (H34_PRIMARY_ADDITIONS - len(BASELINE_BOOKS)) + v2_add
    topic_cons = PRIOR_MAIN_THROUGH_H33 + H34_PRIMARY_ADDITIONS + H34_V1_NEIGHBORS + v2_add
    all_cons = H33_CONSERVATIVE_LEDGER + H32_NEIGHBORS + H34_PRIMARY_ADDITIONS + H34_V1_NEIGHBORS + v2_add
    fib_strict = H32_FIB_FAMILY_LOWER_BOUND + h34_books
    fib_running = H33_FIB_INFORMED_LEDGER + h34_books
    return {"prior_main_through_h33": PRIOR_MAIN_THROUGH_H33, "h34_v1_primary": H34_PRIMARY_ADDITIONS, "h34_v1_neighbors": H34_V1_NEIGHBORS,
            "p0_known_baseline_not_a_new_trial_in_main": list(BASELINE_BOOKS),
            "h34_v2_round1_variants": v2_add, "h34_cumulative_books_incl_p0": h34_books, "h34_candidate_books_run_this_round": len(CANDIDATE_BOOKS),
            "h34_trial_cap": ITER_H34_TRIAL_CAP,
            "main_cumulative": main_, "topic_conservative_h34": topic_cons,
            "all_cumulative_conservative_quotable": all_cons,
            "fib_family_lower_bound_strict": fib_strict, "fib_family_running_informed_incl_h33": fib_running,
            "dsr_deflation_n_trials": fib_running,
            "formulas": {"main": f"{PRIOR_MAIN_THROUGH_H33} + 1 (v1 P1; P0 = H32 baseline, not a new trial) + {v2_add} (v2 V1, V2, V3)",
                         "topic_conservative_h34": f"{PRIOR_MAIN_THROUGH_H33} + {H34_PRIMARY_ADDITIONS} (v1 P0, P1; P0 kept, never subtract) + {H34_V1_NEIGHBORS} (v1 N1-N6) + {v2_add}",
                         "all_cumulative_conservative_quotable": f"{H33_CONSERVATIVE_LEDGER} (H33 conservative) + {H32_NEIGHBORS} (H32 N1-N6) + {H34_PRIMARY_ADDITIONS} + {H34_V1_NEIGHBORS} + {v2_add}",
                         "fib_family_strict": f"{H32_FIB_FAMILY_LOWER_BOUND} (H32 R3) + {h34_books} (all H34 books incl. P0)",
                         "fib_family_running": f"{H33_FIB_INFORMED_LEDGER} (H33) + {h34_books}"},
            "v1_reference": {"main": 122, "topic_conservative": 128, "all_cumulative_conservative": 150, "fib_strict": 157, "fib_running": 175},
            "naming": "主帳 = 只算新試驗；本題保守帳 = 只算 H34 題目（內部用，不對外引用）；對外保守帳 = 全累計保守帳（H32、H33、H34 全部鄰居都算，對外只引用這個）；FIB 家族帳分嚴格下限與續算，DSR 的 N 用續算（最大）。",
            "note": "v2 起依迭代協議：每個新版本或變體在主帳、本題保守帳、對外保守帳、FIB 家族帳各 +1。P0 依方案 A 不是新試驗（主帳不加），但保守帳不扣。"}


# ---------------------------------------------------------------------------
# H34 v2: G6 rules
# ---------------------------------------------------------------------------
def g6_time_split(oos_run: Dict[str, Any]) -> Dict[str, Any]:
    """v2 G6 (策略組 7593219722): the book's OWN OOS split by order year, 2025 and 2026 each need net 2x > 0 and PF >= 1.15
    (no neighbour can rescue the book)."""
    by: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for o in oos_run["orders"]:
        if o.get("trade"):
            by[year_of(o["B"])].append(o["trade"])
    out = {}
    for y in ("2025", "2026"):
        tt = by.get(y, []); pf = profit_factor([t["net_2x"] for t in tt]) if tt else None
        out[y] = {"fills": len(tt), "net_2x_usdt": rnd(sum(t["net_2x"] for t in tt)), "pf_2x": rnd(pf) if pf is not None else None,
                  "passed": bool(tt and sum(t["net_2x"] for t in tt) > 0 and pf is not None and pf >= G6_PASS_PF)}
    return {"years": out, "passed": all(v["passed"] for v in out.values())}


def g6_p0_pass(detail: Dict[str, Any]) -> bool:
    """v1 rule (kept for the record; superseded in v2 by g6_time_split): >= 2 of N1, N2, N4 pass on OOS 2x."""
    return sum(1 for k in P0_NEIGHBORS if detail[k]["passed"]) >= G6_P0_MIN_PASS


def g6_p1_pass(detail: Dict[str, Any]) -> bool:
    """P1 v1 rule (still required for P1 in v2, in addition to the time split): N5 and N6 pass AND >= 2 of N1-N4 pass."""
    return all(detail[k]["passed"] for k in P1_LENGTH_NEIGHBORS) and sum(1 for k in P1_FILTER_NEIGHBORS if detail[k]["passed"]) >= G6_P1_MIN_FILTER_PASS


# ---------------------------------------------------------------------------
# H34 v2: evaluation of one candidate book (IS/OOS screen)
# ---------------------------------------------------------------------------
def evaluate_book(ctx, runs, raw, book: str, g6: bool, g6_detail: Dict[str, Any], h14_csv: Path, disc_runs: Dict[str, Any],
                  disc_raw: Dict[str, Any]) -> Dict[str, Any]:
    wins = study_windows()
    rand = {w: {"per_trade": run_random(runs[book][w], "RAND_TRADE", MC_TRADE_SEED),
                "per_event": run_random(runs[book][w], "RAND_EVENT", MC_EVENT_SEED)} for w in wins}
    placebo = {w: run_placebo_a(ctx, runs[book][w]) for w in ("IS", "OOS")}
    g7 = compute_g7(h14_csv, runs[book]["OOS"])
    xs, ys = mature_ew_pairs(ctx["coins"], ctx["lt"]["mature"], runs[book]["OOS"])
    beta_res = beta_residual_gate(xs, ys, raw[book]["OOS"]["_net2_raw"])
    g15 = placebo_a_gate(raw[book]["OOS"], placebo["OOS"])
    IS = raw[book]["IS"]; OOS = raw[book]["OOS"]
    gates = build_gates(IS, OOS, rand["OOS"]["per_trade"], rand["OOS"]["per_event"], g6, g7, beta_res, g15)
    a_id = book + BOUNDARY_ALL_SUFFIX; o_id = book + BOUNDARY_OPEN_SUFFIX
    bnd = {w: boundary_breakdown(runs[book][w], disc_runs[a_id][w], disc_runs[o_id][w], raw[book][w], disc_raw[a_id][w], disc_raw[o_id][w]) for w in wins}
    FWD = raw[book].get("FWD")
    fwd = forward_checks(FWD, rand.get("FWD", {}).get("per_trade"), rand.get("FWD", {}).get("per_event"), book)
    data_invalid = bool(any(raw[book][w]["_missing_ratio_raw"] > 0.01 for w in wins if raw[book][w]["filled_trades"]))
    screen = bool(not data_invalid and all(gates.values()) and not bnd["OOS"]["fill_rule_dependent"])
    return {"screen_passed": screen, "gates_passed_count": sum(gates.values()), "gates_total": len(gates), "gates": gates,
            "forward": fwd, "data_invalid_missing_funding": data_invalid,
            "fill_rule_dependent": {w: bnd[w]["fill_rule_dependent"] for w in wins}, "cancel_boundary_v2": bnd,
            "listing_breakdown_non_gating": {w: listing_breakdown(ctx, runs[book][w]) for w in wins},
            "new_variant_round_1": book in NEW_VARIANTS_ROUND_1,
            "entry_level_short": TRIALS_BY_ID[book].get("entry_level") or FIB["SHORT"]["entry_level"],
            "gate_inputs": {"oos_random_per_trade_p99_net_2x_usdt": rand["OOS"]["per_trade"]["p99_net_2x_usdt"],
                            "oos_random_per_event_p99_net_2x_usdt": rand["OOS"]["per_event"]["p99_net_2x_usdt"],
                            "g6_detail": g6_detail, "beta_residual_oos": beta_res, "placebo_a_gate_G15": g15,
                            "is_order_year_fills": {y: (IS["by_order_calendar_year"].get(y) or {}).get("trades", 0) for y in ("2023", "2024")},
                            "executed_bar_rate": {"IS": IS["executed_bar_rate"], "OOS": OOS["executed_bar_rate"]},
                            "price_net_2x_per_fill_usdt": {"IS": IS["price_net_2x_per_fill_usdt"], "OOS": OOS["price_net_2x_per_fill_usdt"]},
                            "price_net_2x_per_order_incl_unfilled_usdt": {"IS": IS["price_net_2x_per_order_incl_unfilled_usdt"],
                                                                          "OOS": OOS["price_net_2x_per_order_incl_unfilled_usdt"]},
                            "g4_mdd_pct_of_E0": {"OOS": rnd(100.0 * OOS["_mdd2_raw"] / E0, 4), "threshold_pct": rnd(100.0 * G4_MAX_MDD_USDT / E0, 4)}},
            "f3_benchmark_price_net_2x_per_fill_usdt": F3_BENCHMARK_BY_BOOK[book],
            "random_mc100": rand, "placebos": {w: strip_private(placebo[w]) for w in ("IS", "OOS")}, "g7_h14_orthogonality": g7,
            "flipped_book_non_gating": {w: flipped_book(runs[book][w]) for w in wins}}


def alt_level_precheck(ctx: Dict[str, Any]) -> Dict[str, Any]:
    """PnL-free, NON-GATING precheck of the alternative short entry levels (V3 0.618): signals, unconstrained fills (each signal as an
    independent order, no slots, no exits), distinct filled coins and fill UTC days, cancel-boundary counts by class. No PnL."""
    out: Dict[str, Any] = {"non_gating": True, "pnl_free": True}
    for lev in ALT_ENTRY_LEVELS:
        out[lev] = {}
        for w in study_windows():
            win = WINDOWS[w]; sig = ctx["signals_alt_level"][lev][w]
            allc = [c for B in sorted(sig) for c in sig[B] if c["side"] == "SHORT"]
            n_fill = 0; coins: set = set(); days: set = set(); bcls: Dict[str, int] = defaultdict(int)
            for cd in allc:
                od = lifecycle(ctx["fine"], ctx["ticks"], ctx["funding"], ctx["hflags"][cd["inst_id"]], cd["inst_id"], cd["side"], cd["px"], cd["B"],
                               win["force_close"], simulate=False)
                if od.get("boundary_class"):
                    bcls[od["boundary_class"]] += 1
                if od.get("filled"):
                    n_fill += 1; coins.add(cd["inst_id"]); days.add(od["fill_bar_ts"] // DAY_MS)
            out[lev][w] = {"short_signals": len(allc), "unconstrained_short_fills": n_fill,
                           "unconstrained_short_fill_rate_of_signals": rnd(n_fill / len(allc), 6) if allc else None,
                           "distinct_filled_coins": len(coins), "fill_utc_days": len(days),
                           "cancel_1h_boundary_by_class": {"OPEN_THROUGH": bcls.get("OPEN_THROUGH", 0), "INTRABAR": bcls.get("INTRABAR", 0)},
                           "signal_counters": ctx["signals_meta"][w].get(f"counters_short_entry_level_{lev}", {})}
    return out


def iteration_protocol_summary() -> Dict[str, Any]:
    return {"round": ITER_ROUND, "max_new_variants_per_round": ITER_MAX_NEW_VARIANTS_PER_ROUND, "h34_trial_cap": ITER_H34_TRIAL_CAP,
            "h34_cumulative_books_incl_p0": len(TRIALS), "candidate_books_run": list(CANDIDATE_BOOKS),
            "new_variants_this_round": list(NEW_VARIANTS_ROUND_1), "known_baseline_not_rerun": P0_BASELINE_KNOWN, "stop_after_rounds_without_improvement": ITER_NO_IMPROVE_STOP_ROUNDS,
            "dsr_min": ITER_DSR_MIN, "improve_min_dsr": ITER_IMPROVE_MIN_DSR, "round_of_trial": ROUND_OF_TRIAL,
            "verdict_cap_without_forward": "PROVISIONAL_EXPLORATORY",
            "forward_upgrade_needs": {"fills": FWD_MIN_TRADES, "distinct_utc_fill_days": FWD_MIN_FILL_DAYS, "checks": FORWARD_CHECK_KEYS}}


def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    _disable_network()
    t0 = time.time()
    ap = argparse.ArgumentParser(description="H34 v2 offline pre-registered backtest, iteration round 1 (FIB 4H short side only, on alts)")
    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H31 input files")
    ap.add_argument("--btc-1d-csv", default=None, help=f"{BTC_1D_CSV_NAME} (H19 public data; default: <script dir>/data/{BTC_1D_CSV_NAME})")
    ap.add_argument("--tick-manifest", default=None, help="cache_v3_manifest.json of the frozen release (default: <data-root>/ex_usdc_286/cache_v3_manifest.json)")
    ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (public H14 daily pnl csv; default: <script dir>/data/{H14_CSV_NAME})")
    ap.add_argument("--out", default=None, help="Results JSON path")
    ap.add_argument("--pool-precheck-only", action="store_true", help="PnL-free precheck (coverage, signals, fill counts)")
    ap.add_argument("--forward-release-manifest", default=None, help="JSON naming a NEW data release that covers the forward window")
    args = ap.parse_args(argv)
    base = Path(__file__).resolve().parent
    data_root = Path(args.data_root)
    spec_path = base / SPEC_FILENAME
    tick_path = Path(args.tick_manifest) if args.tick_manifest else data_root / REL_TICK_MANIFEST
    btc_path = Path(args.btc_1d_csv) if args.btc_1d_csv else base / "data" / BTC_1D_CSV_NAME
    h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
    default_out = "H34_v2_pool_precheck.json" if args.pool_precheck_only else "H34_v2_results.json"
    out_path = Path(args.out) if args.out else base / default_out
    out_path.parent.mkdir(parents=True, exist_ok=True)

    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H34 v2 spec", text=True)
    script_sha = sha256_posix_text(Path(__file__).resolve())
    fwd_rel = apply_forward_release(Path(args.forward_release_manifest) if args.forward_release_manifest else None)
    print("[1/5] candles (286 npz, SHA256 per file), 30m, 4H, ticks, listing table, funding, BTC 1D; signals ...", flush=True)
    ctx, audit = build_context(data_root, tick_path, btc_path)
    hashes = {"hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX) for spec/runner; raw bytes for data",
              "spec_sha256": spec_sha, "runner_script_sha256": script_sha, "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256,
              "verified_npz_file_count": audit["n_npz"], "tick_manifest_sha256": EXPECTED_TICK_MANIFEST_SHA256,
              "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256, "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256,
              "listing_table_sha256": ctx["lt"]["table_sha256"], "btc_1d_csv_sha256": EXPECTED_BTC_1D_CSV_SHA256,
              "fib_short_rules_source_sha256": FIB_SHORT_SCRIPT_SHA256, "forward_release": fwd_rel,
              "h34_v1_reference": {"spec_sha256": H34_V1_SPEC_SHA256, "runner_sha256": H34_V1_RUNNER_SHA256},
              "h32_v2_reference": {"spec_sha256": H32_V2_SPEC_SHA256, "runner_sha256": H32_V2_RUNNER_SHA256,
                                   "results_json_sha256": H32_V2_RESULTS_JSON_SHA256, "archive_commit": H32_ARCHIVE_COMMIT}}
    if args.pool_precheck_only:
        pre = precheck_table(ctx, audit["tick_audit"], ctx["btc"])
        pre["v3_alt_entry_level_non_gating"] = alt_level_precheck(ctx)
        pre["forward_window"] = ({"status": "FORWARD_DATA_RELEASE_APPLIED", "window": fwd_rel["window"]} if "FWD" in WINDOWS else
                                 {"status": "NO_FORWARD_DATA_RELEASE", "forward_start_utc": d2s(FWD_START_MS), "data_freeze_date_utc": DATA_FREEZE_DATE_UTC,
                                  "forward_trades": 0, "forward_fill_utc_days": 0,
                                  "f1_thresholds": {"trades": FWD_MIN_TRADES, "distinct_utc_fill_days": FWD_MIN_FILL_DAYS},
                                  "note": "凍結 release 不含前向窗；前向判讀要等 2026-12-11 之後的新資料 release。"})
        res = {"research_id": RESEARCH_ID, "version": VERSION, "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
               "hashes": hashes, "fine_bar_audit": audit["fine_audit"], "funding_audit": audit["funding_audit"],
               "known_limitations": KNOWN_LIMITATIONS, "win_rate_walls": win_rate_walls(), "trial_ledger": trial_ledger(),
               "iteration_protocol": iteration_protocol_summary(), "p0_known_baseline": P0_BASELINE_KNOWN,
               "h32_short_fill_rate_reference": SHORT_SIGNAL_FILL_RATE_H32_PRECHECK, "precheck": pre}
        out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"pool precheck -> {out_path} lock_preconditions_all_passed={res['precheck']['lock_preconditions_pnl_free']['all_passed']}", flush=True)
        write_parts_manifest(out_path)
        return res
    verify_sha256(h14_csv, EXPECTED_H14_CSV_SHA256, "H14 daily pnl csv")
    hashes["h14_csv_sha256"] = EXPECTED_H14_CSV_SHA256
    wins = study_windows()

    print(f"[2/5] {len(CANDIDATE_BOOKS)} candidate books (all short-only) and {len(V2_DISCLOSURE_BOOKS)} non-gating disclosure books ...", flush=True)
    runs: Dict[str, Dict[str, Any]] = {}; raw: Dict[str, Dict[str, Any]] = {}; trials_out: Dict[str, Any] = {}
    for cfg in [t for t in TRIALS if t["id"] in CANDIDATE_BOOKS]:      # v2: P0 = known H32 baseline, not re-run (option A)
        tid = cfg["id"]
        runs[tid] = {}; raw[tid] = {}; trials_out[tid] = {"params": {k: (list(v) if isinstance(v, tuple) else v) for k, v in cfg.items()},
                                                           "first_round": ROUND_OF_TRIAL[tid]}
        for w in wins:
            r = run_book(ctx, cfg, w, True, want_alt=True)
            s = summarize(r, True, None)
            s["_fill_days"] = fill_utc_days(r); s["fill_utc_days"] = s["_fill_days"]
            s["_halves_pass"] = forward_halves_pass(r); s["_trade_nets"] = [o["trade"]["net_2x"] for o in r["orders"] if o.get("trade")]
            runs[tid][w] = r; raw[tid][w] = s; trials_out[tid][w] = s
    disc_runs: Dict[str, Dict[str, Any]] = {}; disc_raw: Dict[str, Dict[str, Any]] = {}; disclosure_out: Dict[str, Any] = {}
    for cfg in V2_DISCLOSURE_BOOKS:
        tid = cfg["id"]; disc_runs[tid] = {}; disc_raw[tid] = {}
        disclosure_out[tid] = {"params": {k: (list(v) if isinstance(v, tuple) else v) for k, v in cfg.items()}, "non_gating": True}
        for w in wins:
            r = run_book(ctx, cfg, w, True, want_alt=False)
            s = summarize(r, False, None)
            disc_runs[tid][w] = r; disc_raw[tid][w] = s
            disclosure_out[tid][w] = strip_private(s)
            disclosure_out[tid][w]["cap_reached_side_days"] = r["cap_reached_side_days"]
    print("[3/5] controls (random direction MC100 per trade and per day, placebo A), G7, beta, DSR selection ...", flush=True)
    def _g6(names):
        return {k: {"oos_net_2x_usdt": raw[k]["OOS"]["net_2x_usdt"], "oos_pf_2x": raw[k]["OOS"]["pf_2x"], "passed": book_pass(raw[k]["OOS"])} for k in names}
    g6_p1_detail = _g6(P1_FILTER_NEIGHBORS + P1_LENGTH_NEIGHBORS)
    books: Dict[str, Any] = {}
    for b in CANDIDATE_BOOKS:
        ts_ = g6_time_split(runs[b]["OOS"])
        if b == "P1_SHORT_ONLY_TREND_CAP4":
            g6 = bool(ts_["passed"] and g6_p1_pass(g6_p1_detail))
            det = {"rule": "v2：本書 OOS 依掛單年份切成 2025、2026，兩段都要 2x 淨利 > 0 且 PF >= 1.15；P1 另外仍要 v1 規則（N5、N6 都過且 N1–N4 至少 2 組過）。",
                   "time_split": ts_, "v1_p1_rule_books": g6_p1_detail, "v1_p1_rule_passed": g6_p1_pass(g6_p1_detail)}
        else:
            g6 = bool(ts_["passed"])
            det = {"rule": "v2：本書 OOS 依掛單年份切成 2025、2026，兩段都要 2x 淨利 > 0 且 PF >= 1.15（不能用鄰居或子集補救）。", "time_split": ts_}
        books[b] = evaluate_book(ctx, runs, raw, b, g6, det, h14_csv, disc_runs, disc_raw)
    moments = {b: daily_sharpe_moments(runs[b]["OOS"]["daily_pnl_2x"]) for b in CANDIDATE_BOOKS}
    sel = iteration_selection({b: books[b]["screen_passed"] for b in CANDIDATE_BOOKS}, moments,
                              {b: raw[b]["OOS"]["_net2_raw"] for b in CANDIDATE_BOOKS}, trial_ledger()["dsr_deflation_n_trials"],
                              ROUND_OF_TRIAL, ITER_ROUND)
    for b in CANDIDATE_BOOKS:
        d = sel["dsr_oos_2x"][b]
        books[b]["dsr_oos_2x"] = d
        books[b]["verdict"] = decide_verdict(books[b]["gates"], books[b]["data_invalid_missing_funding"], books[b]["forward"],
                                             books[b]["fill_rule_dependent"]["OOS"], bool(books[b]["fill_rule_dependent"].get("FWD")),
                                             selected=(b == sel["best_version"]), dsr_ok=bool(d is not None and d >= ITER_DSR_MIN))
    risk_books = ["P1_SHORT_ONLY_TREND_CAP4"] + ([sel["best_version"]] if sel["best_version"] and sel["best_version"] != "P1_SHORT_ONLY_TREND_CAP4" else [])
    for b in risk_books:
        books[b]["non_gating_disclosures"] = {w: risk_disclosures(ctx, runs[b][w], w) for w in wins}
    def _seg(b, key):
        return sum(t["net_2x"] for o in runs[b]["OOS"]["orders"] if (t := o.get("trade")) and ((o["B"] >= OBS_WINDOW_START_MS) == key))
    obs = {}
    for b in CANDIDATE_BOOKS:
        d_in, d_out = _seg(b, True), _seg(b, False); tot = d_in + d_out
        obs[b] = {"oos_net_2x_total_usdt": rnd(tot), "within_observation_window_usdt": rnd(d_in), "outside_observation_window_usdt": rnd(d_out),
                  "share_within_observation_window": rnd(d_in / tot, 6) if tot > 0 else None,
                  "rule_R1_triggered": bool(tot > 0 and (d_in >= 0.5 * tot or d_out < 0))}
    p1_seg = books["P1_SHORT_ONLY_TREND_CAP4"]["non_gating_disclosures"]["OOS"]["oos_segments"]["after_param_freeze"]["trades"]
    best_seg = (books[sel["best_version"]]["non_gating_disclosures"]["OOS"]["oos_segments"]["after_param_freeze"]["trades"]
                if sel["best_version"] else None)
    interp = {"oos_observation_window_split_by_book": {
        "non_gating": True, "observation_window_utc": [d2s(OBS_WINDOW_START_MS), d2s(OBS_WINDOW_END_MS - DAY_MS)],
        "rule_R1": "v2：P0 不重跑，所以 R1 改成每本書自己的 OOS 淨利在觀察窗內外的拆分；淨利 > 0 但一半以上來自觀察窗、或觀察窗外為負 → 觸發 R1。",
        "books": obs},
        "rule_R2_no_clean_oos": {"P1_after_param_freeze_trades": p1_seg, "best_version_after_param_freeze_trades": best_seg,
                                 "triggered": bool(p1_seg < 30 and (best_seg is None or best_seg < 30))},
        "p0_known_baseline": P0_BASELINE_KNOWN,
        "forward_accumulation_estimate": FWD_ACCUMULATION_ESTIMATE}
    print("[4/5] orders CSV ...", flush=True)
    csv_text = orders_csv_text(runs); csv_bytes = csv_text.encode("utf-8")
    hashes.update({"orders_csv_sha256": hashlib.sha256(csv_bytes).hexdigest(), "orders_csv_bytes": len(csv_bytes),
                   "orders_csv_rows": csv_text.count("\n") - 1, "orders_csv_plain_text_parts": csv_parts(csv_bytes)})
    print("[5/5] write ...", flush=True)
    for b in CANDIDATE_BOOKS:
        for w in wins:
            raw[b][w].pop("_trade_nets", None)
    result: Dict[str, Any] = {
        "research_id": RESEARCH_ID, "version": VERSION, "offline_research_only": True,
        "executed_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "iteration_round": ITER_ROUND, "iteration_selection": sel, "iteration_protocol": iteration_protocol_summary(),
        "best_version": sel["best_version"], "best_version_verdict": books[sel["best_version"]]["verdict"] if sel["best_version"] else "NO_QUALIFIED_VERSION",
        "verdicts": {b: books[b]["verdict"] for b in CANDIDATE_BOOKS},
        "gates_passed": {b: f"{books[b]['gates_passed_count']}/{books[b]['gates_total']}" for b in CANDIDATE_BOOKS},
        "p0_known_baseline": P0_BASELINE_KNOWN, "books": books, "trial_ledger": trial_ledger(), "win_rate_walls": win_rate_walls(),
        "h32_short_subset_benchmark": H32_SHORT_SUBSET_BENCHMARK, "f3_benchmark_by_book": F3_BENCHMARK_BY_BOOK, "hashes": hashes,
        "conclusion_scope": "結論只及於凍結的 286 檔 OKX USDT 永續（不含 BTC、ETH、XAU 與已下架合約），以 30m／4H OHLC 與保守成交假設重現 FIB 4H v3 空單規則；不得外推到真實撮合、其他交易所或實盤。IS／OOS 已被 H32 看過，IS／OOS 只是篩選；沒有前向資料時判定上限是 PROVISIONAL_EXPLORATORY。",
        "known_limitations": KNOWN_LIMITATIONS, "interpretation_notes": INTERPRETATION_NOTES,
        "fine_bar_audit": audit["fine_audit"], "tick_audit": audit["tick_audit"], "funding_audit": audit["funding_audit"],
        "signal_counters": {w: ctx["signals_meta"][w]["counters"] for w in wins},
        "trials": trials_out, "disclosure_books_non_gating": disclosure_out, "interpretation_inputs": interp,
    }
    result["runtime_seconds"] = round(time.time() - t0, 1)
    clean = strip_private(result)
    csv_path = out_path.with_name(out_path.stem + "_orders.csv")
    csv_path.write_bytes(csv_bytes)
    out_path.write_text(json.dumps(clean, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"best={clean['best_version']} verdict={clean['best_version_verdict']} gates={clean['gates_passed']} -> {out_path}", flush=True)
    write_parts_manifest(out_path)
    print(f"orders csv sha256={hashes['orders_csv_sha256']} rows={hashes['orders_csv_rows']}", flush=True)
    return clean


if __name__ == "__main__":
    main()
```

（H34 v2 第 1 輪貼文到此結束。尚未鎖版；沒有任何含損益的回測；全程離線，零實盤。）
