from grok_common import *
symbols, btc = eng.load_dataset()
sigs = sel.gen_selective_signals(symbols, btc, L6CFG)
t=time.time(); summ, trades = eng.run_strict_30m_replay(symbols, sigs, L6CFG); print("replay_s", round(time.time()-t,1))
print(json.dumps(summ["splits"]["ALL"]), summ["mdd_2x_30m"])
with open(os.path.join(HERE,"grok_L6_trades.csv"),"w",newline="") as f:
    w=csv.DictWriter(f, fieldnames=list(trades[0].keys())); w.writeheader(); w.writerows(trades)
json.dump(sigs, open(os.path.join(HERE,"grok_L6_signals.json"),"w"))
# Gemini 描述的池：T4_FIB、ADV7>=5M，其餘用 generate_fib_signals 預設
for adv in (5e6, 1e6):
    pool = eng.generate_fib_signals(symbols, btc, {"side":"LONG","setup":"T4_FIB","min_adv7":adv})
    print("T4 pool adv7>=%g:"%adv, len(pool))
    if adv == 5e6:
        json.dump(pool, open(os.path.join(HERE,"grok_poolA.json"),"w"))
