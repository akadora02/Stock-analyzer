import json, sqlite3, requests
from pathlib import Path

class Store:
    def __init__(self,url='',key=''):
        self.url=url.rstrip('/')+'/rest/v1/scan_results' if url and key else ''
        self.headers={'apikey':key,'Authorization':'Bearer '+key,'Content-Type':'application/json'}
        if not self.url:
            self.db=sqlite3.connect(str(Path(__file__).parent/'scan_cache.sqlite'),timeout=30)
            self.db.execute('create table if not exists results (day text, code text, payload text, primary key(day,code))')
    def load(self,day):
        if not self.url:
            return {c:json.loads(p) for c,p in self.db.execute('select code,payload from results where day=?',(day,))}
        out={}; offset=0
        while True:
            r=requests.get(self.url,headers=self.headers,params={'day':'eq.'+day,'select':'code,payload','order':'code','limit':500,'offset':offset},timeout=30); r.raise_for_status(); rows=r.json()
            out.update({x['code']:x['payload'] for x in rows})
            if len(rows)<500: return out
            offset+=len(rows)
    def save(self,day,code,payload):
        if not self.url:
            with self.db: self.db.execute('insert or replace into results values (?,?,?)',(day,code,json.dumps(payload,ensure_ascii=False,allow_nan=False)))
        else:
            r=requests.post(self.url,headers={**self.headers,'Prefer':'resolution=merge-duplicates,return=minimal'},params={'on_conflict':'day,code'},json={'day':day,'code':code,'payload':payload},timeout=30); r.raise_for_status()

    def load_code(self,day,code):
        if not self.url:
            row=self.db.execute('select payload from results where day=? and code=?',(day,code)).fetchone()
            return json.loads(row[0]) if row else None
        r=requests.get(self.url,headers=self.headers,params={'day':'eq.'+day,'code':'eq.'+code,'select':'payload','limit':1},timeout=30); r.raise_for_status()
        rows=r.json(); return rows[0]['payload'] if rows else None
