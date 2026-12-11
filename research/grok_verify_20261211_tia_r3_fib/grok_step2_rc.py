from grok_common import *
symbols, btc = eng.load_dataset()
poolA = json.load(open(os.path.join(HERE,"grok_poolA.json")))
def reprice(p):
    q = dict(p); q["sl_px"]=p["limit_px"]*0.96; q["tp_px"]=p["limit_px"]*1.06; q["sl_pct"]=0.04; return q
L1CFG = {"ttl_h":12,"time_stop_h":48}
out = {}
t=time.time()
out["gemini_repro_30_L6cfg"] = eng.random_control(symbols, poolA, 3144, L6CFG, n_iter=30); print("A", time.time()-t, out["gemini_repro_30_L6cfg"][:3], flush=True)
out["gemini_repro_30_L1cfg"] = eng.random_control(symbols, poolA, 3144, L1CFG, n_iter=30); print("B", flush=True)
json.dump(out, open(os.path.join(HERE,"grok_rc.json"),"w"), indent=1)
out["R0_poolA_raw_L6cfg_100"] = eng.random_control(symbols, poolA, 3144, L6CFG, n_iter=100); print("R0", flush=True)
json.dump(out, open(os.path.join(HERE,"grok_rc.json"),"w"), indent=1)
pA = [reprice(x) for x in poolA]
out["R1_poolA_repriced_L6exits_100"] = eng.random_control(symbols, pA, 3144, L6CFG, n_iter=100); print("R1", flush=True)
json.dump(out, open(os.path.join(HERE,"grok_rc.json"),"w"), indent=1)
pB = [x for x in pA if x["btc_reg"]=="TREND_UP"]
out["R2_pool_size"] = len(pB)
out["R2_trendup_repriced_L6exits_100"] = eng.random_control(symbols, pB, 3144, L6CFG, n_iter=100); print("R2", flush=True)
json.dump(out, open(os.path.join(HERE,"grok_rc.json"),"w"), indent=1)
print("done", flush=True)
