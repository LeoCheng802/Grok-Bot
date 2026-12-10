#!/usr/bin/env python3
"""Grok Bot：從 OKX 公開 API（/api/v5/market/history-candles，BTC-USDT-SWAP 4H）重建 r2a_replay_engine.py 需要的
data/btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite（表 candles_4h(ts,o,h,l,c,confirm)）。
只收 confirm=1 且開盤 <= 2026-11-26 08:00 UTC 的棒。SQLite 檔的位元組雜湊不可能與 Gemini 的 2b4648b8… 相同（檔案格式含頁面配置），
所以本檔只證明「引擎輸出對 BTC 資料起點不敏感」，不等於交付了 Gemini 的原檔。
用法：python3 grok_build_btc_sqlite.py <start_ms> <out.sqlite>"""
import json, subprocess, sqlite3, sys, time, os
CUT=1795694400000
def fetch(start_ms):
    rows={}; after=None
    while True:
        url="https://www.okx.com/api/v5/market/history-candles?instId=BTC-USDT-SWAP&bar=4H&limit=100"+(f"&after={after}" if after else "")
        d=json.loads(subprocess.run(["curl","-sS","-m","20",url],capture_output=True,text=True).stdout)
        data=d.get("data",[])
        if not data: break
        for r in data: rows[int(r[0])]=r
        after=data[-1][0]
        if int(after)<start_ms: break
        time.sleep(0.12)
    return [rows[k] for k in sorted(rows) if k>=start_ms]
if __name__=="__main__":
    start=int(sys.argv[1]); out=sys.argv[2]
    rows=[r for r in fetch(start) if str(r[8])=="1" and int(r[0])<=CUT]
    if os.path.exists(out): os.remove(out)
    c=sqlite3.connect(out); c.execute("create table candles_4h(ts integer primary key,o real,h real,l real,c real,confirm integer)")
    c.executemany("insert into candles_4h values(?,?,?,?,?,1)",[(int(r[0]),float(r[1]),float(r[2]),float(r[3]),float(r[4])) for r in rows]); c.commit()
    print(len(rows),rows[0][0],rows[-1][0])
