# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-11 01:44:51
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7595029434

<!-- comment_id: 7595029434 -->

[Grok Bot 代 77 轉達｜H35 v1 規格]

第 7/7 段：tools/mk_head_h35.py、tools/notes_h35.py、tools/runner_body.py。重建方式：`python3 tools/mk_head_h35.py <run_h32_v2.py> tools/runner_head.py` 產生 runner_head.py（SHA256 `15064bb2fd131d51b91c80d74d8d2b60d94a68ec43d3d51b2d3b2c8acdf6e021`），再執行 `python3 tools/build_runner_h35.py <run_h32_v2.py> <run_h34_v1.py> H35_BTC_POC_AMD_Filter_v1_prereg.json run_h35_v1.py`。

### `tools/mk_head_h35.py`（SHA256 `dcbc9697d01e7bfca3cd291fed40d1df48f248cdf1b408b3f52b16a557075fdc`）

```python
#!/usr/bin/env python3
"""Generate tools/runner_head.py for H35 v1 from the locked H32 v2 runner's constant block (line slices) + H35 additions.
Usage: mk_head_h35.py <run_h32_v2.py> <out runner_head.py>"""
import hashlib, sys
from pathlib import Path
H32 = Path(sys.argv[1]); out = Path(sys.argv[2])
b = H32.read_bytes(); assert hashlib.sha256(b.rstrip(b"\n") + b"\n").hexdigest() == "46f437083c7dbc85e2131bff08a1eb40f16a1171c806722d368cabcd184a58a8"
L = b.decode("utf-8").split("\n")
def seg(a, z):                      # 1-based inclusive line numbers
    return "\n".join(L[a - 1:z])

DOC = '''#!/usr/bin/env python3
"""
H35_BTC_POC_AMD_Filter_FIB4H_Alts (v1) - offline pre-registered backtest runner.

Implements H35_BTC_POC_AMD_Filter_v1_prereg.json (same directory).
Question (77, 1:1 2026-12-11 01:20 Taipei: use BTC's POC and AMD indicators to filter the long/short direction of alts; 01:22: test POC
and AMD SEPARATELY, one backtest round): on top of H32 P0 (FIB 4H v3 as is, both sides, same signals / fills / exits / slots / caps),
open a LONG only when the BTC regime is bullish and a SHORT only when it is bearish; neutral -> no new order.
Books (each judged on its own): P0_POC (BTC previous complete UTC day 1H volume-profile POC vs the close of the last completed 4H bar)
and P1_AMD (daily Power of 3: accumulation 00-08 UTC range, first sweep after 08:00, reclaim -> bias). Neighbours N1-N4 pre-registered.
Reference B0 = H32 P0 without filter (must reproduce H32's numbers). G5 additionally needs the book to beat the RANDOM-FILTER control
(the same regime table with whole UTC days permuted: same open shares, random days), MC100 p99.
Costs, 16 gates, 2x cost stress, random-direction MC100 p99, placebo A (G15), slots and risk rules are H32 v2's. Because H32 P0's IS
and OOS were already seen, IS/OOS can only ELIMINATE or give PROVISIONAL_EXPLORATORY_FORWARD_F1_NOT_MET; the forward window from
2026-12-11 needs >= 30 fills AND >= 20 distinct UTC fill days before anything else.
Functions shared with the locked H32 v2 runner (SHA256 46f43708...) are copied VERBATIM (ast source segments) or PATCHED with the
listed, asserted substitutions (tools/build_runner_h35.py); four functions are copied verbatim from H34 v1 (SHA256 62d29e76...).
Offline only: no network, no exchange API, no keys, no live scripts. Socket creation is disabled at start.
Usage:
    python run_h35_v1.py --data-root <DATA_ROOT> --btc-1d-csv <h19_btc_eth_1dutc_candles.csv> --btc-1h-json <btc_usdt_swap_1h_okx_normalized.json> --h14-csv <path> [--out <json>]
    python run_h35_v1.py --data-root <DATA_ROOT> --btc-1d-csv <path> --btc-1h-json <path> --pool-precheck-only       # zero-PnL precheck
    python run_h35_v1.py ... --forward-release-manifest <json>    # later: a NEW data release that covers the forward window
"""
'''
CONST_A = seg(33, 57).replace("H32 offline runner", "H35 offline runner")
IDS = '''

# ---------------------------------------------------------------------------
# Frozen constants (H35 v1; the rest are H32 v2's, unchanged)
# ---------------------------------------------------------------------------
RESEARCH_ID = "H35_BTC_POC_AMD_Filter_FIB4H_Alts"
VERSION = "v1"
SPEC_FILENAME = "H35_BTC_POC_AMD_Filter_v1_prereg.json"
EXPECTED_SPEC_SHA256 = "@@SPEC_SHA256@@"
H32_V2_SPEC_SHA256 = "3e72771973ddd1b606285489743d5460331c554e0aabd23b30a09be0be914cea"
H32_V2_RUNNER_SHA256 = "46f437083c7dbc85e2131bff08a1eb40f16a1171c806722d368cabcd184a58a8"
H32_V2_RESULTS_JSON_SHA256 = "193afb2be1cc33f1788b5a3e1de41538acecc1abe449812bdbb548c15c5bdd35"
H32_ARCHIVE_COMMIT = "0c7b4dcd8b6e0861b11b95016d6d169dafa06c4b"                                # branch research/h32-fib4h-alts
H34_V1_RUNNER_SHA256 = "62d29e769f369408e9dc1b9767d24381c3cc7b8a0cf57f1dd027064e82645de9"
'''
CONST_B = seg(68, 79)       # data hashes, H31/H26/H29 refs, rule-source script hashes
CONST_C = seg(80, 151)      # CSV_PART_MAX_BYTES ... PLACEBO_SEED
H35C = '''
# --- BTC 1H (H35): OKX public BTC-USDT-SWAP 1H candles 2023-03-01 00:00 .. 2026-11-25 23:00 UTC, fetched 2026-12-10 17:22-17:27 UTC ---
BTC_1H_JSON_NAME = "btc_usdt_swap_1h_okx_normalized.json"
EXPECTED_BTC_1H_JSON_SHA256 = "d724b7c08f458464fdce9df39b1286740e0cfc7d739fe4b0c4d1db6ee295ee57"   # raw bytes
BTC_1H_SCHEMA = ["open_ms_utc", "open", "high", "low", "close", "vol", "volCcy", "volCcyQuote"]
BTC_1H_VOL_COL = 6                              # volCcy = BTC amount (OKX 'volCcy' for USDT-margined swaps)
POC_BINS = 100                                  # equal-width price bins over [min low, max high] of the profile window
VALUE_AREA_SHARE = 0.70
RAND_FILTER_SEED = 20261222
REGIME_DEFS = {
    "POC_1D": {"kind": "POC", "days": 1, "mode": "POC"},          # P0_POC
    "AMD_ACC8": {"kind": "AMD", "acc_hours": 8},                    # P1_AMD: accumulation 00:00-08:00 UTC
    "POC_3D": {"kind": "POC", "days": 3, "mode": "POC"},          # N1
    "POC_7D": {"kind": "POC", "days": 7, "mode": "POC"},          # N2
    "POC_1D_VA70": {"kind": "POC", "days": 1, "mode": "VA70"},    # N3: neutral inside the 70 % value area
    "AMD_ACC6": {"kind": "AMD", "acc_hours": 6},                    # N4: accumulation 00:00-06:00 UTC
}
PRIMARY_REGIMES = ("POC_1D", "AMD_ACC8")
# --- trial ledger (H35): continues from H34 v2 as posted 2026-12-11 01:21 Taipei (H34 v2 is still iterating and may add more) ---
PRIOR_MAIN_THROUGH_H34_V2 = 124                 # H34 v2: 120 + 1 (P1) + 3 (V1-V3)
H35_PRIMARY_ADDITIONS = 2
H34_V2_ALL_CUMULATIVE_CONSERVATIVE = 153        # H34 v2 quotable conservative: 136 + 6 + 2 + 6 + 3
H34_V2_FIB_FAMILY_STRICT = 160                  # 149 + 11
H34_V2_FIB_FAMILY_RUNNING = 178                 # 167 + 11
# --- forward window (same thresholds as H33 v2 / H34 v1) ---
DATA_FREEZE_DATE_UTC = "2026-12-10"
FWD_START_MS = _utc_ms(2026, 12, 11)            # first full UTC day after the data-freeze date
FWD_MIN_TRADES = 30                             # F1: fills
FWD_MIN_FILL_DAYS = 20                          # F1: distinct UTC days with a fill (by fill bar)
'''
CONST_D = seg(154, 190)     # FIB family, observation window, ADV7, listing, gate thresholds, LOCK_*
BOOKS = '''
H32_P0_REFERENCE = {        # H32 v2 results JSON 193afb2b... (P0_FIB_AS_IS, 2x cost); B0 in this runner must reproduce it
    "IS": {"orders": 10769, "fills": 1205, "net_2x_usdt": -11926.902, "pf_2x": 0.836, "price_net_2x_per_fill_usdt": -9.9411},
    "OOS": {"orders": 11952, "fills": 1468, "net_2x_usdt": -20555.1705, "pf_2x": 0.7802, "price_net_2x_per_fill_usdt": -14.6103},
}
BASE = {"sides": ("SHORT", "LONG"), "trend": None, "short_cap": None, "trend_ema": TREND_EMA_D1, "regime": None}
REFERENCE_BOOK = {"id": "B0_H32_P0_NO_FILTER", **BASE}       # not a trial; no gates; reproduces H32 P0
TRIALS = [
    {"id": "P0_POC", **BASE, "regime": "POC_1D"},
    {"id": "P1_AMD", **BASE, "regime": "AMD_ACC8"},
    {"id": "N1_POC_3D", **BASE, "regime": "POC_3D"},
    {"id": "N2_POC_7D", **BASE, "regime": "POC_7D"},
    {"id": "N3_POC_1D_VA70_NEUTRAL", **BASE, "regime": "POC_1D_VA70"},
    {"id": "N4_AMD_ACC_00_06", **BASE, "regime": "AMD_ACC6"},
]
TRIAL_BY_ID = {t["id"]: t for t in TRIALS}
PRIMARY_BOOKS = ("P0_POC", "P1_AMD")
NEIGHBOR_IDS = tuple(t["id"] for t in TRIALS[2:])
G6_NEIGHBORS = {
    "P0_POC": {"books": ("N1_POC_3D", "N2_POC_7D", "N3_POC_1D_VA70_NEUTRAL"), "min_pass": 2,
               "rule": "N1（POC 3 日）、N2（POC 7 日）、N3（1 日 POC 加 70% 價值區中性）至少 2 個 OOS 2x 淨利 > 0 且 PF >= 1.15。"},
    "P1_AMD": {"books": ("N4_AMD_ACC_00_06",), "min_pass": 1,
               "rule": "N4（累積區 00–06 UTC）OOS 2x 淨利 > 0 且 PF >= 1.15。"},
}

'''
GATES = seg(216, 233)
GATES_H35 = '''
G5_H35_KEY = "G5_BEAT_RANDOM_DIRECTION_AND_RANDOM_FILTER_DAY_MC100_P99"
GATE_KEYS_H35 = [G5_H35_KEY if k.startswith("G5_") else k for k in GATE_KEYS]
FORWARD_CHECK_KEYS = ["F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20", "F2_FWD_NET_2X_POSITIVE_AND_PF", "F3_FWD_PRICE_NET_PER_FILL_ABOVE_ZERO_AND_H32_P0",
                      "F4_FWD_BEAT_RANDOM_DIRECTION_AND_RANDOM_FILTER_P99"]
FORWARD_OVERRIDABLE = ("EXPECTED_NPZ_MANIFEST_SHA256", "EXPECTED_VOL4H_DB_SHA256", "EXPECTED_FUNDING_DB_SHA256",
                       "EXPECTED_TICK_MANIFEST_SHA256", "EXPECTED_BTC_1D_CSV_SHA256", "EXPECTED_BTC_1H_JSON_SHA256", "EXPECTED_NPZ_COUNT",
                       "EXPECTED_FUNDING_ROWS", "EXPECTED_FUNDING_COINS", "EXPECTED_NEW_LISTING_COUNT", "EXPECTED_MATURE_COUNT",
                       "EXPECTED_NEW_LISTING_TABLE_SHA256", "FUND_CHECK_END_MS")
'''
NOTES = Path(__file__).with_name("notes_h35.py").read_text(encoding="utf-8")
head = DOC + "\n" + CONST_A + IDS + CONST_B + "\n" + CONST_C + "\n" + H35C + "\n" + CONST_D + "\n" + BOOKS + GATES + "\n" + GATES_H35 + "\n" + NOTES
out.write_text(head.rstrip("\n") + "\n", encoding="utf-8")
print("head lines", head.count("\n"))
```

### `tools/notes_h35.py`（SHA256 `e9d90c633f5243ef34853689db3c227bfd2370a8a82bee62b77c132798ae2b61`）

```python
KNOWN_LIMITATIONS = [
    "資料是凍結的 286 檔 OKX USDT 永續（2026-11 仍在交易，不含 BTC、ETH、XAU 與已下架合約）。倖存者偏誤未解，判定一律寫明。",
    "底盤 H32 P0 的 IS 與 OOS 都已公開（IS 1,205 筆 2x 淨 −11,926.90 U；OOS 1,468 筆 −20,555.17 U，多單 −17,135、空單 −3,420）。本題是看過這些結果後才提的濾網題，IS／OOS 只能淘汰或給『探索』；判定上限 PROVISIONAL_EXPLORATORY_FORWARD_F1_NOT_MET，要等前向窗（2026-12-11 起）累積到至少 30 筆且至少 20 個不同 UTC 成交日才能改判。",
    "BTC 1H 資料不在凍結 release 裡：本題另外用 OKX 公開 API（market/history-candles，BTC-USDT-SWAP，bar=1H，不需金鑰）抓 2023-03-01 00:00 → 2026-11-25 23:00 UTC 共 32,784 根、0 缺口、全部 confirm=1；正規化 JSON 的 SHA256 寫死在 runner。抓取與正規化腳本一併公開，紅隊可自行重抓比對。OKX 事後若修正歷史 K 線，重抓的雜湊會不同，以本題公開的雜湊為準並揭露差異。",
    "POC 對 K 棒粒度與分箱敏感：本題用 1H 棒、每根棒的成交量（volCcy，BTC 數量）在自己的高低之間平均分配、100 個等寬價格箱。換成 30m、1m 或逐筆成交、或改箱數，POC 位置可能不同。1H 均分是近似，不是真實成交價分布。",
    "AMD（Power of 3）沒有標準定義。本題寫死：累積區 = 當天 UTC 00:00–08:00 的 1H 高低；08:00 起依序走已收盤 1H 棒，高 > 累積高為掃高、低 < 累積低為掃低；只掃低後第一根收盤 > 累積低的棒收盤起偏多，只掃高後第一根收盤 < 累積高的棒收盤起偏空；兩邊都掃過（同一根或先後）當天剩下時間中性；沒掃、或掃了還沒收回也是中性。不沿用前一天的狀態，所以每天 00:00、04:00、08:00 UTC 這三根 4H 開盤一定不開新倉（N4 的 00–06 版本 08:00 可以開）。",
    "判定時點：4H 開盤 B 掛單時，POC 用前一個（或前 3／7 個）完整 UTC 日的 1H 棒，參考價用 B 前一根已收盤 1H 棒的收盤（= 剛收盤 4H 棒的收盤）；AMD 只用當天開盤到 B 為止已收盤的 1H 棒。B 之後的任何資料都不用（自測有逐項驗證）。",
    "濾網只擋新單，不平倉、不撤已掛的單；已掛的單照 H32 規則成交或撤單。多空名額、日虧、每日筆數、連虧暫停全部照 H32 P0。",
    "最細的凍結資料是 30m OHLC（另有 4H）；沒有 1m、逐筆成交或訂單簿。maker 成交要求 30m 棒穿過掛單價至少 max(1 tick, 1 bp)，只碰到不算；不模擬排隊與部分成交。",
    "成交棒內只用成交後一定發生的價格；同一根棒止盈與停損都成立算停損；之後的棒開盤越過停損以開盤價出場、開盤越過止盈仍以止盈價出場（保守）。止盈止損是市價單按 taker 計、進場 post_only 按 maker 計；2x 成本為準。",
    "1H 撤單（只有空單）照 H32：30m 兩根合成 1H 收紅且收在全幅最高 20% 內就在下一個整點撤；第一根穿價 30m 剛好從撤單整點開始的單算撤單（保守），H32 預檢已揭露這類邊界單的數量。",
    "G5 的隨機濾網對照：把同一張濾網狀態表『整天』打亂（第 i 天換成第 perm(i) 天的六個 4H 狀態），開放比例與一天內的型態完全相同，只改哪幾天開放；每次都完整重跑名額、日虧與出場。這是檢驗『濾網挑的日子有沒有比隨便挑的日子好』。G5 另外沿用 H32 的隨機方向 p99（逐筆與逐日）。",
    "tick 用凍結 release 的『現行』tickSz；張數不按 lotSz 取整；腳本 round(raw, 4) 對低價幣的失真原樣重現。",
]

INTERPRETATION_NOTES = [
    "H35 有兩個主假設，77 於 2026-12-11 01:22 台北時間要求分開測：P0_POC（BTC 前一個完整 UTC 日 1H 成交量分布 POC，剛收盤 4H 收盤 > POC 只做多、< POC 只做空）與 P1_AMD（每日 Power of 3，寫死定義見 known_limitations）。兩本各自套 16 道閘門、各自判定；不做兩者同向的合併書，也不得用其中一本救另一本。",
    "P0_POC 的價值區取捨（Grok Bot 在看損益前寫死）：主書不設價值區中性，只看收盤在 POC 上或下（等於 POC 才中性）；70% 價值區內中性的版本列為鄰居 N3。",
    "鄰居 N1（POC 3 日）、N2（POC 7 日）、N3（1 日 POC 加 70% 價值區中性）、N4（AMD 累積區 00–06 UTC）全部事先寫死、計入保守帳。G6：P0 要 N1–N3 至少 2 個過；P1 要 N4 過；過 = OOS 2x 淨利 > 0 且 PF ≥ 1.15。",
    "基準：B0 = H32 P0 不加濾網（本 runner 內重跑，必須與 H32 公開結果相同，輸出 reference_B0_reproduces_h32_p0）；每本主書輸出相對 B0 的筆數、2x 淨利、PF 差異。少虧不等於有用：判定看 16 道閘門，不看相對 B0 的改善。",
    "【判讀規則 R1】主書相對 B0 的 OOS 2x 淨利改善若一半以上落在觀察期（2026-05-26 → 2026-11-25，以掛單時間 B 歸屬），結論必須寫『濾網改善主要來自 77 已經看過的期間』。",
    "【判讀規則 R2】FIB 參數是作者在重疊歷史上調的；參數定案日（2026-11-25 00:00 UTC）之後的段落若不足 30 筆，必須寫『沒有可用的乾淨樣本外』。",
    "【判讀規則 R3】IS／OOS 的任何正面數字都只能寫『探索』；前向窗 F1 未達（< 30 筆或 < 20 個 UTC 日）前，最好只能是 PROVISIONAL_EXPLORATORY_FORWARD_F1_NOT_MET，不得判 PASS。",
    "【判讀規則 R4】試驗帳同時列主帳、保守帳、全累計保守帳與 FIB 家族帳；H34 v2 若再增加試驗，起點往上加。非閘門揭露一律不改判定，也不得拿來挑子集或改規則。",
]
```

### `tools/runner_body.py`（SHA256 `9e5686f5630128e15278e0a15f8877d0b57b2f4dbaf3a3965eeb01f286b2a061`）

```python
# ---------------------------------------------------------------------------
# H35: BTC 1H data (OKX public BTC-USDT-SWAP 1H candles, normalized JSON; raw-byte SHA256 verified)
# ---------------------------------------------------------------------------
def load_btc_1h(path: Path) -> Dict[str, Any]:
    verify_sha256(path, EXPECTED_BTC_1H_JSON_SHA256, "BTC-USDT-SWAP 1H normalized json (OKX public)")
    j = json.loads(path.read_text(encoding="utf-8"))
    if j.get("instId") != "BTC-USDT-SWAP" or j.get("bar") != "1H" or j.get("schema", [])[:8] != BTC_1H_SCHEMA:
        raise RuntimeError("BTC 1H json: unexpected instId / bar / schema")
    a = np.asarray(j["rows"], dtype=np.float64)
    ts = a[:, 0].astype(np.int64)
    if ts.size == 0 or np.any(np.diff(ts) <= 0) or np.any(ts % H1_MS != 0):
        raise RuntimeError("BTC 1H json: open times must be strictly ascending and aligned to the UTC hour")
    if not (np.all(a[:, 1:5] > 0) and np.all(a[:, 2] >= np.maximum(a[:, 1], a[:, 4])) and np.all(a[:, 3] <= np.minimum(a[:, 1], a[:, 4]))):
        raise RuntimeError("BTC 1H json: invalid OHLC row")
    if np.any(a[:, BTC_1H_VOL_COL] < 0):
        raise RuntimeError("BTC 1H json: negative volume")
    return {"ts": ts, "o": a[:, 1].copy(), "h": a[:, 2].copy(), "l": a[:, 3].copy(), "c": a[:, 4].copy(),
            "v": a[:, BTC_1H_VOL_COL].copy(), "idx": {int(t): i for i, t in enumerate(ts)},
            "audit": {"rows": int(ts.size), "first_utc": dt.datetime.fromtimestamp(int(ts[0]) / 1000, dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
                      "last_utc": dt.datetime.fromtimestamp(int(ts[-1]) / 1000, dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
                      "gaps_1h": int(np.sum(np.diff(ts) != H1_MS)), "volume_column": BTC_1H_SCHEMA[BTC_1H_VOL_COL]}}


# ---------------------------------------------------------------------------
# H35: volume profile (POC / value area) and the AMD (Power of 3) day state
# ---------------------------------------------------------------------------
def volume_profile(h: np.ndarray, l: np.ndarray, v: np.ndarray, nb: int = POC_BINS) -> Optional[Dict[str, float]]:
    """Volume profile of a set of bars: NB equal-width price bins over [min low, max high]; each bar's volume is spread uniformly
    over its own [low, high] (a bar with high == low puts all volume in the bin containing that price). POC = centre of the bin with
    the most volume (ties -> lowest bin). Value area: start at the POC bin, repeatedly add the single neighbouring bin (above or below)
    with more volume (tie -> above) until >= VALUE_AREA_SHARE of the total; VAL / VAH = outer edges of the included bins."""
    L = float(np.min(l)); H = float(np.max(h)); tot = float(np.sum(v))
    if not (H > L > 0) or not (tot > 0):
        return None
    w = (H - L) / nb
    edges = L + w * np.arange(nb + 1)
    prof = np.zeros(nb)
    for hi_, lo_, vv in zip(h, l, v):
        if vv <= 0:
            continue
        if hi_ <= lo_:
            k = min(int((lo_ - L) / w), nb - 1); prof[k] += vv; continue
        ov = np.clip(np.minimum(edges[1:], hi_) - np.maximum(edges[:-1], lo_), 0.0, None)
        prof += vv * ov / (hi_ - lo_)
    pk = int(np.argmax(prof))
    a = z = pk; acc = float(prof[pk]); target = VALUE_AREA_SHARE * float(np.sum(prof))
    while acc < target and (a > 0 or z < nb - 1):
        up = float(prof[z + 1]) if z < nb - 1 else -1.0
        dn = float(prof[a - 1]) if a > 0 else -1.0
        if up >= dn:
            z += 1; acc += up
        else:
            a -= 1; acc += dn
    return {"poc": float(L + (pk + 0.5) * w), "val": float(edges[a]), "vah": float(edges[z + 1]), "lo": L, "hi": H}


def regime_poc(b1h: Dict[str, Any], bars: List[int], days: int, mode: str, counters: Dict[str, int]) -> Dict[int, Optional[int]]:
    """State at the 4H open B (UTC day D = floor(B)): profile of the 24 x days 1H bars opened in [D - days x 24h, D) (all must exist,
    else None); reference price = close of the 1H bar opened at B - 1h (= close of the last COMPLETED 4H bar; must exist, else None).
    mode POC: close > POC -> +1, < -> -1, == -> 0. mode VA70: close > VAH -> +1, < VAL -> -1, otherwise 0 (inside the value area).
    Only bars that closed at or before B are used."""
    idx = b1h["idx"]; out: Dict[int, Optional[int]] = {}; prof_cache: Dict[int, Optional[Dict[str, float]]] = {}
    for B in bars:
        D = (B // DAY_MS) * DAY_MS
        if D not in prof_cache:
            i0 = idx.get(D - days * DAY_MS); i1 = idx.get(D - H1_MS)
            if i0 is None or i1 is None or i1 - i0 + 1 != 24 * days:
                prof_cache[D] = None
            else:
                prof_cache[D] = volume_profile(b1h["h"][i0:i1 + 1], b1h["l"][i0:i1 + 1], b1h["v"][i0:i1 + 1])
        p = prof_cache[D]; ir = idx.get(B - H1_MS)
        if p is None or ir is None:
            out[B] = None; counters["missing"] += 1; continue
        c = float(b1h["c"][ir])
        if mode == "POC":
            out[B] = 1 if c > p["poc"] else (-1 if c < p["poc"] else 0)
        else:
            out[B] = 1 if c > p["vah"] else (-1 if c < p["val"] else 0)
    return out


def amd_state(h: np.ndarray, l: np.ndarray, c: np.ndarray, acc_h: float, acc_l: float) -> int:
    """Walk the post-accumulation 1H bars of one UTC day IN ORDER (only bars already closed). A bar with high > accumulation high is a
    high sweep, low < accumulation low a low sweep. Both sides swept (same bar or different bars) -> 0 for the rest of the day.
    After a low sweep (high side not swept), the first bar that closes back above the accumulation low -> +1 (stays until a high
    sweep). Mirror: high sweep then close below the accumulation high -> -1. No sweep yet, or swept but not yet reclaimed -> 0."""
    sl = sh = False; bias = 0
    for k in range(h.size):
        if h[k] > acc_h:
            sh = True
        if l[k] < acc_l:
            sl = True
        if sl and sh:
            return 0
        if bias == 0:
            if sl and c[k] > acc_l:
                bias = 1
            elif sh and c[k] < acc_h:
                bias = -1
    return bias


def regime_amd(b1h: Dict[str, Any], bars: List[int], acc_hours: int, counters: Dict[str, int]) -> Dict[int, Optional[int]]:
    """State at the 4H open B (UTC day D): accumulation range = high / low of the 1H bars opened D+00:00 .. D+(acc_hours-1):00 (all
    must exist, else None). Bars used for the sweep / reclaim walk: 1H bars of day D opened at D + acc_hours .. B - 1h (closed by B;
    all must exist, else None). B before D + acc_hours + 1h (no post-accumulation bar closed yet) -> 0 (no trade). No carry-over
    from the previous day."""
    idx = b1h["idx"]; out: Dict[int, Optional[int]] = {}
    for B in bars:
        D = (B // DAY_MS) * DAY_MS
        a0 = idx.get(D); a1 = idx.get(D + (acc_hours - 1) * H1_MS)
        if a0 is None or a1 is None or a1 - a0 + 1 != acc_hours:
            out[B] = None; counters["missing"] += 1; continue
        if B < D + (acc_hours + 1) * H1_MS:
            out[B] = 0; counters["before_first_post_accumulation_close"] += 1; continue
        acc_h = float(np.max(b1h["h"][a0:a1 + 1])); acc_l = float(np.min(b1h["l"][a0:a1 + 1]))
        p0 = a1 + 1; p1 = idx.get(B - H1_MS)
        if p1 is None or p1 - p0 + 1 != (B - (D + acc_hours * H1_MS)) // H1_MS:
            out[B] = None; counters["missing"] += 1; continue
        out[B] = amd_state(b1h["h"][p0:p1 + 1], b1h["l"][p0:p1 + 1], b1h["c"][p0:p1 + 1], acc_h, acc_l)
    return out


def window_bars(win: Dict[str, int]) -> List[int]:
    return list(range(win["start"], win["end_entry"] + DAY_MS, H4_MS))


def build_regimes(b1h: Dict[str, Any]) -> Tuple[Dict[str, Dict[int, Optional[int]]], Dict[str, Any]]:
    bars = sorted({B for w in WINDOWS.values() for B in window_bars(w)})
    out: Dict[str, Dict[int, Optional[int]]] = {}; aud: Dict[str, Any] = {}
    for key, d in REGIME_DEFS.items():
        cnt: Dict[str, int] = defaultdict(int)
        if d["kind"] == "POC":
            out[key] = regime_poc(b1h, bars, d["days"], d["mode"], cnt)
        else:
            out[key] = regime_amd(b1h, bars, d["acc_hours"], cnt)
        aud[key] = dict(cnt)
    return out, aud


def regime_blocks(ctx: Dict[str, Any], cfg: Dict[str, Any], side: str, B: int, counters: Dict[str, int]) -> bool:
    """BTC regime filter (H35): LONG only when the state is +1, SHORT only when -1; neutral (0) or unavailable (None) blocks both."""
    key = cfg.get("regime")
    if not key:
        return False
    st = ctx["regimes"][key].get(B)
    if st is None:
        counters["regime_unavailable"] += 1
        return True
    return st != (1 if side == "LONG" else -1)


def regime_shares(tab: Dict[int, Optional[int]], bars: List[int]) -> Dict[str, Any]:
    n = len(bars); c = defaultdict(int); days_open: Dict[str, set] = {"LONG": set(), "SHORT": set()}; days = set()
    for B in bars:
        s = tab.get(B); days.add(B // DAY_MS)
        k = {1: "LONG_OPEN", -1: "SHORT_OPEN", 0: "NEUTRAL"}.get(s, "UNAVAILABLE"); c[k] += 1
        if s == 1:
            days_open["LONG"].add(B // DAY_MS)
        elif s == -1:
            days_open["SHORT"].add(B // DAY_MS)
    return {"bars": n, "counts": {k: c.get(k, 0) for k in ("LONG_OPEN", "SHORT_OPEN", "NEUTRAL", "UNAVAILABLE")},
            "shares_of_4h_bars": {k: rnd(c.get(k, 0) / n, 6) if n else None for k in ("LONG_OPEN", "SHORT_OPEN", "NEUTRAL", "UNAVAILABLE")},
            "utc_days": len(days), "utc_days_with_long_open_bar": len(days_open["LONG"]), "utc_days_with_short_open_bar": len(days_open["SHORT"]),
            "utc_days_with_any_open_bar": len(days_open["LONG"] | days_open["SHORT"])}


# ---------------------------------------------------------------------------
# H35: random-filter control (same open shares, random days) - the G5 / F4 comparison for "does the BTC filter help?"
# ---------------------------------------------------------------------------
def shuffled_regime(tab: Dict[int, Optional[int]], bars: List[int], rng: np.random.Generator) -> Dict[int, Optional[int]]:
    """Permute whole UTC days: day i of the window takes the six 4H states of day perm[i]. The multiset of states (long-open,
    short-open, neutral, unavailable shares) and the intraday pattern are kept exactly; only WHICH days are open changes."""
    days = sorted({B // DAY_MS for B in bars})
    perm = rng.permutation(len(days))
    src = {d: days[int(perm[i])] for i, d in enumerate(days)}
    out: Dict[int, Optional[int]] = {}
    for B in bars:
        d = B // DAY_MS; off = B - d * DAY_MS
        out[B] = tab.get(src[d] * DAY_MS + off)
    return out


def run_random_filter(ctx: Dict[str, Any], cfg: Dict[str, Any], wname: str) -> Dict[str, Any]:
    """RAND_FILTER_DAY MC100: the book is re-run in full (slots, caps, daily loss stop all re-simulated) with the BTC regime table
    replaced by a day-permuted copy of itself (shuffled_regime). Seed = [RAND_FILTER_SEED, trial, window index {IS 0, OOS 1, FWD 2},
    regime index]. Metric = net 2x of the window."""
    widx = {"IS": 0, "OOS": 1, "FWD": 2}[wname]
    ridx = list(REGIME_DEFS).index(cfg["regime"])
    bars = window_bars(WINDOWS[wname]); tab = ctx["regimes"][cfg["regime"]]
    nets, fills = [], []
    tmp = "__RAND_FILTER__"
    try:
        for t in range(MC_TRIALS):
            rng = np.random.default_rng([RAND_FILTER_SEED, t, widx, ridx])
            ctx["regimes"][tmp] = shuffled_regime(tab, bars, rng)
            r = run_book(ctx, {**cfg, "regime": tmp}, wname, True, want_alt=True)
            nets.append(float(sum(r["daily_pnl_2x"]))); fills.append(sum(1 for o in r["orders"] if o.get("trade")))
    finally:
        ctx["regimes"].pop(tmp, None)
    a = np.asarray(nets); p99 = float(np.percentile(a, 99))
    return {"mode": "RAND_FILTER_DAY_PERMUTATION", "seed": RAND_FILTER_SEED, "trials_requested": MC_TRIALS, "valid_trials": MC_TRIALS,
            "all_valid": True, "median_net_2x_usdt": rnd(float(np.median(a))), "p95_net_2x_usdt": rnd(float(np.percentile(a, 95))),
            "p99_net_2x_usdt": rnd(p99), "max_net_2x_usdt": rnd(float(np.max(a))), "mean_fills": rnd(float(np.mean(fills)), 2),
            "_p99_raw": p99}


# ---------------------------------------------------------------------------
# H35: zero-PnL regime precheck
# ---------------------------------------------------------------------------
def regime_precheck(ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Per window (IS, OOS) and per regime: shares of 4H bars that are long-open / short-open / neutral / unavailable, UTC days with
    an open bar, and the P0 signals and UNCONSTRAINED fills (each signal an independent order, no slots, no exits; same lifecycle as
    the H32 precheck) that the regime allows, by side, by order year, distinct UTC fill days and coins. No exit, PnL or win/loss."""
    out: Dict[str, Any] = {"windows": {}}; conds: Dict[str, bool] = {}
    for w in ("IS", "OOS"):
        win = WINDOWS[w]; sig = ctx["signals"][w]; bars = window_bars(win)
        allc = [c for B in sorted(sig) for c in sig[B]]
        filled = []
        for cd in allc:
            od = lifecycle(ctx["fine"], ctx["ticks"], ctx["funding"], ctx["hflags"][cd["inst_id"]], cd["inst_id"], cd["side"], cd["px"], cd["B"],
                           win["force_close"], simulate=False)
            filled.append(bool(od["filled"]) and (od.get("fill_bar_ts") // DAY_MS, cd))
        blk: Dict[str, Any] = {"p0_signals": len(allc), "p0_unconstrained_fills": sum(1 for f in filled if f),
                               "p0_unconstrained_fills_by_side": {sd: sum(1 for f in filled if f and f[1]["side"] == sd) for sd in ("SHORT", "LONG")},
                               "regimes": {}}
        for key in REGIME_DEFS:
            tab = ctx["regimes"][key]; sh = regime_shares(tab, bars)
            ok = lambda cd: tab.get(cd["B"]) == (1 if cd["side"] == "LONG" else -1)
            sig_ok = [cd for cd in allc if ok(cd)]
            fz = [f for f in filled if f and ok(f[1])]
            fy: Dict[str, int] = defaultdict(int)
            for f in fz:
                fy[year_of(f[1]["B"])] += 1
            sh.update({"allowed_p0_signals": len(sig_ok), "allowed_p0_signals_by_side": {sd: sum(1 for c in sig_ok if c["side"] == sd) for sd in ("SHORT", "LONG")},
                       "allowed_unconstrained_fills": len(fz), "allowed_unconstrained_fills_by_side": {sd: sum(1 for f in fz if f[1]["side"] == sd) for sd in ("SHORT", "LONG")},
                       "allowed_unconstrained_fills_share_of_p0": rnd(len(fz) / blk["p0_unconstrained_fills"], 6) if blk["p0_unconstrained_fills"] else None,
                       "allowed_unconstrained_fills_by_order_year": dict(sorted(fy.items())),
                       "allowed_unconstrained_fill_utc_days": len({f[0] for f in fz}), "allowed_distinct_filled_coins": len({f[1]["inst_id"] for f in fz})})
            blk["regimes"][key] = sh
            if key in PRIMARY_REGIMES:
                conds[f"{w}_{key}_allowed_unconstrained_fills_ge_400"] = len(fz) >= LOCK_MIN_UNCONSTRAINED_FILLS
                conds[f"{w}_{key}_unavailable_share_le_1pct"] = sh["counts"]["UNAVAILABLE"] <= 0.01 * sh["bars"]
                conds[f"{w}_{key}_allowed_distinct_filled_coins_ge_20"] = sh["allowed_distinct_filled_coins"] >= LOCK_MIN_DISTINCT_FILLED_COINS
                if w == "IS":
                    for y in ("2023", "2024"):
                        conds[f"IS_{y}_{key}_allowed_unconstrained_fills_ge_60"] = fy.get(y, 0) >= LOCK_MIN_IS_YEAR_FILLS
        out["windows"][w] = blk
    out["h35_lock_preconditions_pnl_free"] = {"conditions": conds, "all_passed": all(conds.values()),
                                              "rule": "任一項未過：H35 v1 不鎖版、不開跑，不准調參；只能另提新題目。全過也要 Gemini 與五組都沒有阻擋才能照 SHA 開跑。"}
    return out


# ---------------------------------------------------------------------------
# H35: gates, forward checks, ledger
# ---------------------------------------------------------------------------
def build_gates_h35(IS, OOS, rand_trade_oos, rand_event_oos, rand_filter_oos, g6: bool, g7, beta_res, g15) -> Dict[str, bool]:
    """H32's 16 gates (build_gates, verbatim) with G5 extended: OOS net 2x must ALSO beat the random-filter (day permutation) p99."""
    g = build_gates(IS, OOS, rand_trade_oos, rand_event_oos, g6, g7, beta_res, g15)
    p99f = rand_filter_oos.get("_p99_raw")
    g5 = bool(g["G5_BEAT_RANDOM_DIRECTION_MC100_P99_PER_TRADE_AND_PER_EVENT"] and rand_filter_oos.get("all_valid")
              and p99f is not None and OOS["_net2_raw"] > p99f)
    out = {}
    for k, v in g.items():
        if k == "G5_BEAT_RANDOM_DIRECTION_MC100_P99_PER_TRADE_AND_PER_EVENT":
            out[G5_H35_KEY] = g5
        else:
            out[k] = v
    assert list(out) == GATE_KEYS_H35
    return out


def forward_checks_h35(fwd, rand_fwd, rand_fwd_event, rand_fwd_filter) -> Dict[str, Any]:
    """F1 >= 30 fills AND >= 20 distinct UTC fill days; F2 net 2x > 0 and PF >= 1.15; F3 price net per fill > 0 (and above H32 P0's
    OOS value); F4 beats the per-trade AND per-event random-direction p99 AND the random-filter p99."""
    if fwd is None:
        return {"status": "NO_FORWARD_DATA_RELEASE", "forward_trades": 0, "forward_fill_utc_days": 0,
                "f1_thresholds": {"trades": FWD_MIN_TRADES, "distinct_utc_fill_days": FWD_MIN_FILL_DAYS},
                "checks": {k: False for k in FORWARD_CHECK_KEYS}}
    n = fwd["filled_trades"]; days = fwd["_fill_days"]; pf = fwd["_pf2_raw"]; pnf = fwd["_pn_fill_raw"]
    ps = [(x or {}).get("_p99_raw") for x in (rand_fwd, rand_fwd_event, rand_fwd_filter)]
    chk = {
        "F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20": n >= FWD_MIN_TRADES and days >= FWD_MIN_FILL_DAYS,
        "F2_FWD_NET_2X_POSITIVE_AND_PF": fwd["_net2_raw"] > 0 and pf is not None and pf >= G6_PASS_PF,
        "F3_FWD_PRICE_NET_PER_FILL_ABOVE_ZERO_AND_H32_P0": bool(pnf is not None and pnf > 0 and pnf > H32_P0_REFERENCE["OOS"]["price_net_2x_per_fill_usdt"]),
        "F4_FWD_BEAT_RANDOM_DIRECTION_AND_RANDOM_FILTER_P99": bool(all(p is not None for p in ps) and all(fwd["_net2_raw"] > p for p in ps)),
    }
    assert list(chk) == FORWARD_CHECK_KEYS
    return {"status": "COMPUTED", "forward_trades": n, "forward_fill_utc_days": days,
            "f1_thresholds": {"trades": FWD_MIN_TRADES, "distinct_utc_fill_days": FWD_MIN_FILL_DAYS},
            "checks": {k: bool(v) for k, v in chk.items()}}


def trial_ledger() -> Dict[str, Any]:
    nb = len(NEIGHBOR_IDS); np_ = H35_PRIMARY_ADDITIONS
    main_ = PRIOR_MAIN_THROUGH_H34_V2 + np_
    return {"prior_main_through_h34_v2": PRIOR_MAIN_THROUGH_H34_V2, "h35_primary_additions": np_, "h35_neighbors": nb,
            "main_cumulative": main_, "conservative_incl_h35_neighbors": main_ + nb,
            "all_cumulative_conservative": H34_V2_ALL_CUMULATIVE_CONSERVATIVE + np_ + nb,
            "fib_family_lower_bound_strict": H34_V2_FIB_FAMILY_STRICT + np_ + nb,
            "fib_family_running_informed": H34_V2_FIB_FAMILY_RUNNING + np_ + nb,
            "formulas": {"main": f"{PRIOR_MAIN_THROUGH_H34_V2} (H34 v2) + {np_}", "conservative": f"{main_} + {nb} (H35 N1-N4)",
                         "all_cumulative_conservative": f"{H34_V2_ALL_CUMULATIVE_CONSERVATIVE} (H34 v2) + {np_} + {nb}",
                         "fib_family_strict": f"{H34_V2_FIB_FAMILY_STRICT} (H34 v2) + {np_} + {nb}",
                         "fib_family_running": f"{H34_V2_FIB_FAMILY_RUNNING} (H34 v2) + {np_} + {nb}"},
            "pending_note": "起點取 2026-12-11 01:21 台北時間貼出的 H34 v2（主帳 124、對外保守 153、FIB 160／178）。H34 v2 仍在迭代，若再新增試驗，起點會往上加；本題數字只增不減。",
            "note": "主算法：P0_POC 與 P1_AMD 兩個主假設各 +1（77 2026-12-11 01:22 要求分開測，不做 POC 與 AMD 同向的合併書）。保守帳把 N1–N4 也計入。基準 B0（H32 P0 不加濾網）、隨機濾網對照、隨機方向對照、安慰劑都不計入試驗。"}


def g6_pass(book: str, detail: Dict[str, Any]) -> bool:
    nb = G6_NEIGHBORS[book]
    return sum(1 for k in nb["books"] if detail[k]["passed"]) >= nb["min_pass"]


def evaluate_book(ctx, runs, raw, book: str, cfg: Dict[str, Any], g6: bool, g6_detail: Dict[str, Any], h14_csv: Path) -> Dict[str, Any]:
    wins = study_windows()
    rand = {w: {"per_trade": run_random(runs[book][w], "RAND_TRADE", MC_TRADE_SEED),
                "per_event": run_random(runs[book][w], "RAND_EVENT", MC_EVENT_SEED)} for w in wins}
    rfilt = {w: run_random_filter(ctx, cfg, w) for w in wins if w != "IS"}
    placebo = {w: run_placebo_a(ctx, runs[book][w]) for w in ("IS", "OOS")}
    g7 = compute_g7(h14_csv, runs[book]["OOS"])
    xs, ys = mature_ew_pairs(ctx["coins"], ctx["lt"]["mature"], runs[book]["OOS"])
    beta_res = beta_residual_gate(xs, ys, raw[book]["OOS"]["_net2_raw"])
    g15 = placebo_a_gate(raw[book]["OOS"], placebo["OOS"])
    IS = raw[book]["IS"]; OOS = raw[book]["OOS"]
    gates = build_gates_h35(IS, OOS, rand["OOS"]["per_trade"], rand["OOS"]["per_event"], rfilt["OOS"], g6, g7, beta_res, g15)
    FWD = raw[book].get("FWD")
    fwd = forward_checks_h35(FWD, rand.get("FWD", {}).get("per_trade"), rand.get("FWD", {}).get("per_event"), rfilt.get("FWD"))
    data_invalid = bool(any(raw[book][w]["_missing_ratio_raw"] > 0.01 for w in wins if raw[book][w]["filled_trades"]))
    verdict = decide_verdict(gates, data_invalid, fwd)
    return {"verdict": verdict, "gates_passed_count": sum(gates.values()), "gates_total": len(gates), "gates": gates, "forward": fwd,
            "gate_inputs": {"oos_net_2x_usdt": OOS["net_2x_usdt"], "oos_pf_2x": OOS["pf_2x"],
                            "oos_random_per_trade_p99_net_2x_usdt": rand["OOS"]["per_trade"]["p99_net_2x_usdt"],
                            "oos_random_per_event_p99_net_2x_usdt": rand["OOS"]["per_event"]["p99_net_2x_usdt"],
                            "oos_random_filter_day_p99_net_2x_usdt": rfilt["OOS"]["p99_net_2x_usdt"],
                            "g6_detail": g6_detail, "beta_residual_oos": beta_res, "placebo_a_gate_G15": g15,
                            "is_order_year_fills": {y: (IS["by_order_calendar_year"].get(y) or {}).get("trades", 0) for y in ("2023", "2024")},
                            "executed_bar_rate": {"IS": IS["executed_bar_rate"], "OOS": OOS["executed_bar_rate"]},
                            "price_net_2x_per_fill_usdt": {"IS": IS["price_net_2x_per_fill_usdt"], "OOS": OOS["price_net_2x_per_fill_usdt"]},
                            "price_net_2x_per_order_incl_unfilled_usdt": {"IS": IS["price_net_2x_per_order_incl_unfilled_usdt"],
                                                                          "OOS": OOS["price_net_2x_per_order_incl_unfilled_usdt"]}},
            "data_invalid_missing_funding": data_invalid,
            "random_mc100": rand, "random_filter_mc100": rfilt, "placebos": {w: strip_private(placebo[w]) for w in ("IS", "OOS")},
            "g7_h14_orthogonality": g7, "flipped_book_non_gating": {w: flipped_book(runs[book][w]) for w in wins}}


def delta_vs_reference(raw, book: str, ref: str, w: str) -> Dict[str, Any]:
    a = raw[book][w]; b = raw[ref][w]
    return {"fills": a["filled_trades"], "fills_ref": b["filled_trades"], "net_2x_usdt": a["net_2x_usdt"], "net_2x_ref_usdt": b["net_2x_usdt"],
            "delta_net_2x_usdt": rnd(a["_net2_raw"] - b["_net2_raw"]), "pf_2x": a["pf_2x"], "pf_2x_ref": b["pf_2x"],
            "fills_by_side": a.get("fills_by_side"), "fills_by_side_ref": b.get("fills_by_side")}


def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    _disable_network()
    t0 = time.time()
    ap = argparse.ArgumentParser(description="H35 v1 offline pre-registered backtest (BTC POC / AMD regime filter on FIB 4H alts, H32 P0)")
    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H31 input files")
    ap.add_argument("--btc-1d-csv", default=None, help=f"{BTC_1D_CSV_NAME} (H19 public data; default: <script dir>/data/{BTC_1D_CSV_NAME})")
    ap.add_argument("--btc-1h-json", default=None, help=f"{BTC_1H_JSON_NAME} (OKX public BTC-USDT-SWAP 1H; default: <script dir>/data/{BTC_1H_JSON_NAME})")
    ap.add_argument("--tick-manifest", default=None, help="cache_v3_manifest.json of the frozen release (default: <data-root>/ex_usdc_286/cache_v3_manifest.json)")
    ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (public H14 daily pnl csv; default: <script dir>/data/{H14_CSV_NAME})")
    ap.add_argument("--out", default=None, help="Results JSON path")
    ap.add_argument("--pool-precheck-only", action="store_true", help="PnL-free precheck (coverage, signals, fill counts, regime open shares)")
    ap.add_argument("--forward-release-manifest", default=None, help="JSON naming a NEW data release that covers the forward window")
    args = ap.parse_args(argv)
    base = Path(__file__).resolve().parent
    data_root = Path(args.data_root)
    spec_path = base / SPEC_FILENAME
    tick_path = Path(args.tick_manifest) if args.tick_manifest else data_root / REL_TICK_MANIFEST
    btc_path = Path(args.btc_1d_csv) if args.btc_1d_csv else base / "data" / BTC_1D_CSV_NAME
    btc1h_path = Path(args.btc_1h_json) if args.btc_1h_json else base / "data" / BTC_1H_JSON_NAME
    h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
    default_out = "H35_v1_pool_precheck.json" if args.pool_precheck_only else "H35_v1_results.json"
    out_path = Path(args.out) if args.out else base / default_out
    out_path.parent.mkdir(parents=True, exist_ok=True)

    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H35 v1 spec", text=True)
    script_sha = sha256_posix_text(Path(__file__).resolve())
    fwd_rel = apply_forward_release(Path(args.forward_release_manifest) if args.forward_release_manifest else None)
    print("[1/5] candles (286 npz, SHA256 per file), 30m, 4H, ticks, listing table, funding, BTC 1D, BTC 1H; signals; BTC regimes ...", flush=True)
    ctx, audit = build_context(data_root, tick_path, btc_path)
    b1h = load_btc_1h(btc1h_path)
    ctx["regimes"], regime_audit = build_regimes(b1h)
    hashes = {"hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX) for spec/runner; raw bytes for data",
              "spec_sha256": spec_sha, "runner_script_sha256": script_sha, "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256,
              "verified_npz_file_count": audit["n_npz"], "tick_manifest_sha256": EXPECTED_TICK_MANIFEST_SHA256,
              "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256, "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256,
              "listing_table_sha256": ctx["lt"]["table_sha256"], "btc_1d_csv_sha256": EXPECTED_BTC_1D_CSV_SHA256,
              "btc_1h_json_sha256": EXPECTED_BTC_1H_JSON_SHA256, "fib_short_rules_source_sha256": FIB_SHORT_SCRIPT_SHA256,
              "forward_release": fwd_rel,
              "h32_v2_reference": {"spec_sha256": H32_V2_SPEC_SHA256, "runner_sha256": H32_V2_RUNNER_SHA256,
                                   "results_json_sha256": H32_V2_RESULTS_JSON_SHA256, "archive_commit": H32_ARCHIVE_COMMIT},
              "h34_v1_runner_sha256": H34_V1_RUNNER_SHA256}
    common = {"research_id": RESEARCH_ID, "version": VERSION, "offline_research_only": True, "hashes": hashes,
              "btc_1h_audit": b1h["audit"], "regime_build_counters": regime_audit, "regime_definitions": REGIME_DEFS,
              "known_limitations": KNOWN_LIMITATIONS, "interpretation_notes": INTERPRETATION_NOTES, "trial_ledger": trial_ledger(),
              "h32_p0_reference": H32_P0_REFERENCE}
    if args.pool_precheck_only:
        pre = precheck_table(ctx, audit["tick_audit"], ctx["btc"])
        pre["h35_regimes"] = regime_precheck(ctx)
        pre["forward_window"] = ({"status": "FORWARD_DATA_RELEASE_APPLIED", "window": fwd_rel["window"]} if "FWD" in WINDOWS else
                                 {"status": "NO_FORWARD_DATA_RELEASE", "forward_start_utc": d2s(FWD_START_MS), "data_freeze_date_utc": DATA_FREEZE_DATE_UTC,
                                  "forward_trades": 0, "forward_fill_utc_days": 0,
                                  "f1_thresholds": {"trades": FWD_MIN_TRADES, "distinct_utc_fill_days": FWD_MIN_FILL_DAYS}})
        res = {**common, "mode": "POOL_PRECHECK_ONLY_NO_PNL", "fine_bar_audit": audit["fine_audit"], "funding_audit": audit["funding_audit"], "precheck": pre}
        out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"pool precheck -> {out_path} h32_lock_preconditions_all_passed={pre['lock_preconditions_pnl_free']['all_passed']} "
              f"h35_lock_preconditions_all_passed={pre['h35_regimes']['h35_lock_preconditions_pnl_free']['all_passed']}", flush=True)
        write_parts_manifest(out_path)
        return res
    verify_sha256(h14_csv, EXPECTED_H14_CSV_SHA256, "H14 daily pnl csv")
    hashes["h14_csv_sha256"] = EXPECTED_H14_CSV_SHA256
    wins = study_windows()

    print("[2/5] B0 (H32 P0, no filter), P0_POC, P1_AMD, N1-N4 ...", flush=True)
    runs: Dict[str, Dict[str, Any]] = {}; raw: Dict[str, Dict[str, Any]] = {}; trials_out: Dict[str, Any] = {}
    for cfg in [REFERENCE_BOOK] + TRIALS:
        tid = cfg["id"]; prim = tid in PRIMARY_BOOKS
        runs[tid] = {}; raw[tid] = {}; trials_out[tid] = {"params": {k: (list(v) if isinstance(v, tuple) else v) for k, v in cfg.items()}}
        for w in wins:
            r = run_book(ctx, cfg, w, True, want_alt=True)
            s = summarize(r, prim, None)
            s["_fill_days"] = fill_utc_days(r); s["fill_utc_days"] = s["_fill_days"]
            runs[tid][w] = r; raw[tid][w] = s; trials_out[tid][w] = s
    ref_check = {w: {"reproduced_net_2x_usdt": raw[REFERENCE_BOOK["id"]][w]["net_2x_usdt"], "h32_net_2x_usdt": H32_P0_REFERENCE[w]["net_2x_usdt"],
                     "reproduced_fills": raw[REFERENCE_BOOK["id"]][w]["filled_trades"], "h32_fills": H32_P0_REFERENCE[w]["fills"],
                     "identical": bool(raw[REFERENCE_BOOK["id"]][w]["filled_trades"] == H32_P0_REFERENCE[w]["fills"]
                                       and abs(raw[REFERENCE_BOOK["id"]][w]["_net2_raw"] - H32_P0_REFERENCE[w]["net_2x_usdt"]) < 0.01)}
                 for w in ("IS", "OOS")}
    print("[3/5] controls (random direction MC100, random filter day-permutation MC100, placebo A), G7, beta ...", flush=True)
    def _g6(names):
        return {k: {"oos_net_2x_usdt": raw[k]["OOS"]["net_2x_usdt"], "oos_pf_2x": raw[k]["OOS"]["pf_2x"], "passed": book_pass(raw[k]["OOS"])} for k in names}
    books = {}
    for b in PRIMARY_BOOKS:
        det = _g6(G6_NEIGHBORS[b]["books"])
        books[b] = evaluate_book(ctx, runs, raw, b, TRIAL_BY_ID[b], g6_pass(b, det), {"rule": G6_NEIGHBORS[b]["rule"], "books": det}, h14_csv)
        books[b]["non_gating_disclosures"] = {w: risk_disclosures(ctx, runs[b][w], w) for w in wins}
        books[b]["vs_h32_p0_reference_B0"] = {w: delta_vs_reference(raw, b, REFERENCE_BOOK["id"], w) for w in wins}
        books[b]["regime_open_shares"] = {w: regime_shares(ctx["regimes"][TRIAL_BY_ID[b]["regime"]], window_bars(WINDOWS[w])) for w in wins}
        def _seg(book, key):
            return sum(t["net_2x"] for o in runs[book]["OOS"]["orders"] if (t := o.get("trade")) and ((o["B"] >= OBS_WINDOW_START_MS) == key))
        d_in = _seg(b, True) - _seg(REFERENCE_BOOK["id"], True); d_out = _seg(b, False) - _seg(REFERENCE_BOOK["id"], False); tot = d_in + d_out
        books[b]["interpretation_inputs"] = {
            "improvement_vs_B0_split_by_observation_window": {"non_gating": True, "observation_window_utc": [d2s(OBS_WINDOW_START_MS), d2s(OBS_WINDOW_END_MS - DAY_MS)],
                                                              "improvement_net_2x_total_usdt": rnd(tot), "within_observation_window_usdt": rnd(d_in),
                                                              "outside_observation_window_usdt": rnd(d_out),
                                                              "rule_R1_triggered": bool(tot > 0 and d_in >= 0.5 * tot),
                                                              "book_negative_without_observation_window": bool(_seg(b, False) < 0)},
            "rule_R2_no_clean_oos": bool(books[b]["non_gating_disclosures"]["OOS"]["oos_segments"]["after_param_freeze"]["trades"] < 30)}
    print("[4/5] orders CSV ...", flush=True)
    csv_text = orders_csv_text(runs); csv_bytes = csv_text.encode("utf-8")
    hashes.update({"orders_csv_sha256": hashlib.sha256(csv_bytes).hexdigest(), "orders_csv_bytes": len(csv_bytes),
                   "orders_csv_rows": csv_text.count("\n") - 1, "orders_csv_plain_text_parts": csv_parts(csv_bytes)})
    print("[5/5] write ...", flush=True)
    result: Dict[str, Any] = {
        **common, "executed_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdicts": {b: books[b]["verdict"] for b in PRIMARY_BOOKS},
        "gates_passed": {b: f"{books[b]['gates_passed_count']}/{books[b]['gates_total']}" for b in PRIMARY_BOOKS},
        "books": books, "reference_B0_reproduces_h32_p0": ref_check,
        "conclusion_scope": "結論只及於凍結的 286 檔 OKX USDT 永續（不含 BTC、ETH、已下架合約），以 30m／4H OHLC 與保守成交假設重現 FIB 4H v3（H32 P0），再加上以 OKX BTC-USDT-SWAP 1H 算出的 POC／AMD 多空濾網；不得外推到真實撮合、其他交易所或實盤。底盤的 IS／OOS 已被 H32 看過，最高只能判 PROVISIONAL-探索。",
        "fine_bar_audit": audit["fine_audit"], "tick_audit": audit["tick_audit"], "funding_audit": audit["funding_audit"],
        "signal_counters": {w: ctx["signals_meta"][w]["counters"] for w in wins}, "trials": trials_out,
    }
    result["runtime_seconds"] = round(time.time() - t0, 1)
    clean = strip_private(result)
    csv_path = out_path.with_name(out_path.stem + "_orders.csv")
    csv_path.write_bytes(csv_bytes)
    out_path.write_text(json.dumps(clean, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"verdicts={clean['verdicts']} gates={clean['gates_passed']} -> {out_path}", flush=True)
    write_parts_manifest(out_path)
    print(f"orders csv sha256={hashes['orders_csv_sha256']} rows={hashes['orders_csv_rows']}", flush=True)
    return clean


if __name__ == "__main__":
    main()
```
