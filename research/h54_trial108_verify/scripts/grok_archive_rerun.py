#!/usr/bin/env python3
# Grok Bot 紅隊：原樣重跑 H52/H53 鎖版腳本（不改腳本位元組，僅在記憶體內覆寫模組層級路徑常數）
import sys, importlib.util, os
sys.dont_write_bytecode = True
which, out = sys.argv[1], sys.argv[2]
ARCH = os.environ["H54_ARCH_DIR"]; DR = os.environ["GROK_DATA_ROOT"]
fn = {"h52": "h52_limit_oco_highwr_v1.py", "h53": "h53_post_pullback_limit_oco_v1.py"}[which]
spec = importlib.util.spec_from_file_location(which, os.path.join(ARCH, fn))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
from pathlib import Path
m.CACHE_V3 = Path(DR) / "ex_usdc_286/extracted/cache_v3"
m.DB_VOL4H = Path(DR) / "ex_usdc_286_4h_volccyquote.sqlite"
m.DB_FUND = Path(DR) / "funding_db/funding_archive_full_1049539_v1_11_r5.sqlite"
m.DB_BTC = Path(DR) / "btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite"
m.OUT_JSON = Path(out)
m.main()
