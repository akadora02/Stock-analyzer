import base64,zlib,io
import pandas as pd
import meritz_api

BUCKET='history-v1'
def load(store,code):
    p=store.load_code(BUCKET,code)
    if not p: return None
    d=pd.read_csv(io.BytesIO(zlib.decompress(base64.b64decode(p['data']))),index_col=0,parse_dates=True)
    return d.sort_index()
def save(store,code,d):
    payload=base64.b64encode(zlib.compress(d.tail(320).to_csv().encode(),9)).decode()
    store.save(BUCKET,code,{'data':payload})
def fetch(store,code,target,key,secret):
    old=load(store,code)
    if old is not None and len(old) and old.index[-1]==target:
        return old
    # Fetch overlapping window to detect revised prices and cumulative flow differences.
    if old is not None and len(old)>=60 and old.index[-1]<target and (target-old.index[-1]).days<=20:
        fresh,_=meritz_api.fetch(code,45,key,secret,min_bars=1,end_date=target)
        common=old.index.intersection(fresh.index)
        cols=['open','high','low','close','volume']
        if len(common)>=10 and old.loc[common,cols].equals(fresh.loc[common,cols].astype(old[cols].dtypes.to_dict())):
            d=pd.concat([old.loc[old.index<fresh.index.min()],fresh]).sort_index().tail(320)
        else:
            d,_=meritz_api.fetch(code,320,key,secret,min_bars=1,end_date=target)
    else:
        d,_=meritz_api.fetch(code,320,key,secret,min_bars=1,end_date=target)
    if len(d) and d.index[-1]==target and (old is None or old.index[-1]<=target): save(store,code,d)
    return d
