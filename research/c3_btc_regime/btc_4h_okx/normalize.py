import json, hashlib, math, datetime as dt
from pathlib import Path
H4=14400000
START=int(dt.datetime(2022,11,1,tzinfo=dt.timezone.utc).timestamp()*1000)
END=int(dt.datetime(2026,11,26,12,tzinfo=dt.timezone.utc).timestamp()*1000)
MAIN0=int(dt.datetime(2023,1,1,tzinfo=dt.timezone.utc).timestamp()*1000)
log=json.loads(Path('request_log.json').read_text())
rows={}; dup_same=0; dup_conflict=[]; unconfirmed=[]; unaligned=[]; bad=[]; outside=0
for e in log:
    j=json.loads(Path(f"raw/page_{e['page']:04d}.json").read_bytes())
    for x in j['data']:
        ts=int(x[0]); c=float(x[4])
        if ts<START or ts>END: outside+=1; continue
        if ts%H4: unaligned.append(ts); continue
        if not (math.isfinite(c) and c>0): bad.append(ts); continue
        if x[8]!='1': unconfirmed.append(ts); continue
        rec=[ts]+[float(v) for v in x[1:8]]
        if ts in rows:
            if rows[ts]!=rec: dup_conflict.append(ts)
            else: dup_same+=1
            continue
        rows[ts]=rec
for ts in dup_conflict: rows.pop(ts,None)
opens=sorted(rows)
runs=[]; s=p=opens[0]
for o in opens[1:]:
    if o==p+H4: p=o
    else: runs.append((s,p)); s=p=o
runs.append((s,p))
iso=lambda ms: dt.datetime.fromtimestamp(ms/1000,dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
gaps=[]
for (a,b),(c,d) in zip(runs,runs[1:]):
    gaps.append({'missing_from':iso(b+H4),'missing_to':iso(c-H4),'n_missing':(c-b)//H4-1})
norm={'schema':['open_ms_utc','open','high','low','close','vol','volCcy','volCcyQuote'],'instId':'BTC-USDT-SWAP','bar':'4'+'H','tz':'UTC open time ms','sort':'ascending open_ms','rows':[rows[o] for o in opens]}
nb=json.dumps(norm,separators=(',',':')).encode()
Path('btc_usdt_swap_4h_okx_normalized.json').write_bytes(nb)
raw_concat=hashlib.sha256()
for e in log: raw_concat.update(Path(f"raw/page_{e['page']:04d}.json").read_bytes())
man={'runs':[[a,b] for a,b in runs],'runs_iso':[[iso(a),iso(b),(b-a)//H4+1] for a,b in runs],'gaps':gaps}
mb=json.dumps(man,separators=(',',':')).encode()
Path('btc_4h_manifest.json').write_bytes(mb)
expected=(END-START)//H4+1
# EMA warm: first run containing MAIN0 ; bars from its start to MAIN0
seg=[r for r in runs if r[0]<=MAIN0<=r[1]]
summary={'pages':len(log),'statuses':sorted({e['http_status'] for e in log}),'codes':sorted({str(e['code']) for e in log}),
 'fetched_first':log[0]['fetched_at_utc'],'fetched_last':log[-1]['fetched_at_utc'],
 'raw_concat_sha256':raw_concat.hexdigest(),'raw_total_bytes':sum(e['bytes'] for e in log),
 'normalized_bytes':len(nb),'normalized_sha256':hashlib.sha256(nb).hexdigest(),
 'manifest_bytes':len(mb),'manifest_sha256':hashlib.sha256(mb).hexdigest(),
 'n_rows':len(opens),'expected_rows':expected,'first':iso(opens[0]),'last':iso(opens[-1]),
 'n_runs':len(runs),'gaps':gaps,'dup_same':dup_same,'dup_conflict':len(dup_conflict),'unconfirmed':len(unconfirmed),'unaligned':len(unaligned),'bad_close':len(bad),'outside_dropped':outside,
 'main_start_seg':[iso(seg[0][0]),iso(seg[0][1])] if seg else None,
 'bars_before_main_start_in_seg':((MAIN0-seg[0][0])//H4) if seg else None}
Path('summary.json').write_text(json.dumps(summary,indent=1))
print(json.dumps(summary,indent=1))
