#!/usr/bin/env python3
"""Grok Bot：逐欄比對兩個 JSON（忽略 runtime_s／generated_utc），列出所有不同欄位。用法：python3 grok_json_fielddiff.py mine.json gemini.json"""
import json, sys
IGN={"runtime_s","generated_utc"}
a=json.load(open(sys.argv[1])); b=json.load(open(sys.argv[2])); d=[]
def w(x,y,p):
    if isinstance(x,dict) and isinstance(y,dict):
        for k in sorted(set(x)|set(y)):
            if k in IGN: continue
            if k not in x or k not in y: d.append([p+"/"+k,"missing_in_"+("mine" if k not in x else "gemini")]); continue
            w(x[k],y[k],p+"/"+k)
    elif isinstance(x,list) and isinstance(y,list) and len(x)==len(y):
        for i,(u,v) in enumerate(zip(x,y)): w(u,v,f"{p}[{i}]")
    elif x!=y: d.append([p,x,y])
w(a,b,"")
print(json.dumps({"n_diff":len(d),"diffs":d},ensure_ascii=False,default=str)[:4000])
