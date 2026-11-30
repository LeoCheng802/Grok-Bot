import json, time, urllib.request, urllib.parse, hashlib, datetime as dt
from pathlib import Path
H4=14400000
START=int(dt.datetime(2022,11,1,tzinfo=dt.timezone.utc).timestamp()*1000)
END=int(dt.datetime(2026,11,26,12,tzinfo=dt.timezone.utc).timestamp()*1000)
base='https://www.okx.com/api/v5/market/history-candles'
after=END+H4  # returns ts < after
log=[]
page=0
while True:
    q={'instId':'BTC-USDT-SWAP','bar':'4'+'H','after':str(after),'limit':'100'}
    url=base+'?'+urllib.parse.urlencode(q)
    t0=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')
    req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=20) as r:
            status=r.status; body=r.read()
    except urllib.error.HTTPError as e:
        status=e.code; body=e.read()
    except Exception as e:
        status=None; body=repr(e).encode()
    page+=1
    fn=f'raw/page_{page:04d}.json'
    Path(fn).write_bytes(body)
    entry={'page':page,'url':url,'fetched_at_utc':t0,'http_status':status,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
    try:
        j=json.loads(body); entry['code']=j.get('code'); data=j.get('data') or []
    except Exception:
        data=[]; entry['code']='non_json'
    entry['n']=len(data)
    if data:
        ts=[int(x[0]) for x in data]; entry['min_ts']=min(ts); entry['max_ts']=max(ts)
    log.append(entry); print(entry['page'],status,entry.get('code'),entry['n'],entry.get('min_ts'))
    if status!=200 or not data: break
    mn=min(int(x[0]) for x in data)
    if mn<=START: break
    after=mn
    time.sleep(0.25)
Path('request_log.json').write_text(json.dumps(log,indent=1))
