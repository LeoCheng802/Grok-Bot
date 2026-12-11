#!/usr/bin/env python3
# 比對 Gemini 提交檔與 Grok 原樣重跑產出：CSV 逐位元組；JSON 除 generated_utc 外逐位元組
import sys, json, hashlib, re
sub, rp1, rp1b = sys.argv[1], sys.argv[2], sys.argv[3]
def sha(p): return hashlib.sha256(open(p,'rb').read()).hexdigest()
def strip(p):
    t = open(p, encoding='utf-8').read()
    return re.sub(r'"generated_utc": "[^"]*"', '"generated_utc": "X"', t)
out = {}
for tag, d, files in [("phase1", rp1, ["h37_btc_prob_phase1_predictions.csv","h37_btc_prob_phase1_results.json"]), ("phase1b", rp1b, ["h37b_btc_prob_phase1b_predictions.csv","h37b_btc_prob_phase1b_results.json"])]:
    for f in files:
        a, b = sub + "/" + f, d + "/" + f
        if f.endswith(".csv"):
            out[f] = {"byte_identical": open(a,'rb').read() == open(b,'rb').read(), "sha256_rerun": sha(b)}
        else:
            out[f] = {"identical_except_generated_utc": strip(a) == strip(b), "sha256_rerun": sha(b), "sha256_submitted": sha(a)}
print(json.dumps(out, indent=2, ensure_ascii=False))
