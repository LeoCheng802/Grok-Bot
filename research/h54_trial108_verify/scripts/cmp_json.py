
import json,sys
a=json.load(open(sys.argv[1])); b=json.load(open(sys.argv[2]))
diffs=[]; n=0
def walk(x,y,p):
    global n
    if isinstance(x,dict) and isinstance(y,dict):
        for k in sorted(set(x)|set(y)):
            if k not in x or k not in y: diffs.append((p+"/"+k,"missing", k in x, k in y)); continue
            walk(x[k],y[k],p+"/"+k)
    elif isinstance(x,list) and isinstance(y,list):
        if len(x)!=len(y): diffs.append((p,"len",len(x),len(y))); return
        for i,(u,v) in enumerate(zip(x,y)): walk(u,v,p+"[%d]"%i)
    else:
        n+=1
        if x!=y: diffs.append((p,x,y))
walk(a,b,"")
print("leaves",n,"diffs",len(diffs))
for d in diffs[:20]: print(d)
