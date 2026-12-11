#!/usr/bin/env python3
# Grok Bot 驗算驅動：僅在記憶體內重導資料路徑，不改動 Gemini 原始碼位元組
import sys, os
which = sys.argv[1]
RUN = os.path.abspath(sys.argv[2])
DATA = os.path.abspath(sys.argv[3])
sys.path.insert(0, RUN)
import h37_btc_prob_phase1 as p1
p1.BTC_DB = os.path.join(DATA, "btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite")
p1.OUT_DIR = RUN
if which == "p1":
    p1.main()
else:
    import h37b_btc_prob_phase1b as p1b
    p1b.NPZ_DIR = os.path.join(DATA, "ex_usdc_286/extracted/cache_v3")
    p1b.VOL4H_DB = os.path.join(DATA, "ex_usdc_286_4h_volccyquote.sqlite")
    p1b.FUND_DB = os.path.join(DATA, "funding_db/funding_archive_full_1049539_v1_11_r5.sqlite")
    p1b.OUT_DIR = RUN
    p1b.main()
