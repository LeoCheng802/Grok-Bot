import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grok_common as G
t0 = time.time()
G.v2.main()
print("runtime_s", round(time.time() - t0, 1))
