"""Read-only Meritz REST integration; official OpenAPI specification 2026-12-07."""
import time, uuid, re, threading
import pandas as pd
import requests
BASE='https://openapi.imeritz.com:9443'
_lock=threading.RLock()
_tokens={}
_last=0.0

def request(method,path,**kwargs):
    global _last
    with _lock:
        time.sleep(max(0,0.22-(time.monotonic()-_last)))
        try:
            r=requests.request(method,BASE+path,timeout=(7,20),allow_redirects=False,**kwargs)
        except requests.RequestException as e:
            raise RuntimeError('메리츠 네트워크 오류: '+type(e).__name__) from None
        finally: _last=time.monotonic()
    try: body=r.json()
    except ValueError: raise RuntimeError(f'메리츠 HTTP {r.status_code}: JSON 응답 없음') from None
    if not r.ok or not isinstance(body,dict):
        raise RuntimeError(f'메리츠 HTTP {r.status_code}: 요청 실패')
    return body

def token(key,secret):
    with _lock:
        cached=_tokens.get((key,secret))
        if cached and cached[1]>time.monotonic(): return cached[0]
        b=request('POST','/oauth2/token',data=dict(grant_type='client_credentials',client_id=key,client_secret=secret,scope='login'))
        if not b.get('access_token'): raise RuntimeError('메리츠 토큰 발급 실패')
        t=b['access_token']; _tokens[(key,secret)]=(t,time.monotonic()+max(1,int(b.get('expires_in',3600))-60)); return t

def get(path,params,key,secret):
    if path not in ['/market/v1/candles/days','/market/v1/investors']: raise ValueError('조회 허용 경로 아님')
    return request('GET',path,params=params,headers={'authorization':'Bearer '+token(key,secret),'mac_address':f'{uuid.getnode():012X}'})

def rows(body):
    data=body.get('data')
    if not isinstance(data,list): raise RuntimeError('메리츠 자료 배열 없음; 응답 코드 '+str(body.get('rsp_cd',''))[:20])
    return data

def normalize(items,mapping):
    d=pd.DataFrame(items).rename(columns=mapping)
    if 'date' not in d: raise ValueError('일자 데이터 없음')
    d.index=pd.to_datetime(d.pop('date').astype(str),format='%Y%m%d',errors='coerce')
    d=d.reindex(columns=list(mapping.values())[1:])
    for c in d: d[c]=pd.to_numeric(d[c].astype(str).str.replace(',','',regex=False),errors='coerce')
    return d.loc[~d.index.isna() & ~d.index.duplicated()].sort_index()

PRICE={'date':'date','oprc':'open','hprc':'high','lprc':'low','stck_clpr':'close','acml_vol':'volume','acml_tr_pbmn':'amount','frgn_ntby_qty':'foreign','orgn_ntby_vol':'inst'}
FLOW={'date':'date','frgn_ntby_vol':'foreign','orgn_ntby_vol':'inst'}
def fetch(code,days,key,secret,min_bars=60,end_date=None):
    if not re.fullmatch(r'\d{6}',code): raise ValueError('6자리 종목코드 필요')
    end=pd.Timestamp.now(tz='Asia/Seoul').tz_localize(None).normalize() if end_date is None else pd.Timestamp(end_date).normalize(); start=end-pd.Timedelta(days=days*2+30)
    allrows=[]; errors=[]; cursor=end
    while cursor>=start and len({r.get('date') for r in allrows})<days+1:
        lo=max(start,cursor-pd.Timedelta(days=350)); p={'mrkt_div_code':'TJ','exch_use_yn':'Y','iscd':code,'mod_stpr_cls_code':'0','from':lo.strftime('%Y%m%d'),'to':cursor.strftime('%Y%m%d')}; seen=set(); window=[]
        for _ in range(8):
            b=get('/market/v1/candles/days',p,key,secret); page=rows(b); allrows.extend(page); window.extend(page)
            if len({r.get("date") for r in allrows})>=days+1 or not page: break
            if str(b.get('tr_cont','0'))!='1': break
            k=b.get('tr_cont_key')
            if not k or k in seen: errors.append('연속조회 키 누락/반복: 날짜 구간 재조회'); break
            seen.add(k); p.update(tr_cont='1',tr_cont_key=k)
        dates=pd.to_datetime([r.get("date") for r in window],format="%Y%m%d",errors="coerce")
        oldest=dates.min() if len(dates) else pd.NaT
        cursor=(oldest if pd.notna(oldest) and lo<=oldest<=cursor else lo)-pd.Timedelta(days=1)
    if not allrows: raise RuntimeError("메리츠 일봉 응답 0건")
    d=normalize(allrows,PRICE).dropna(subset=['open','high','low','close','volume']); d=d[(d.close>0)&(d.open>0)&(d.low>0)&(d.high>=d.low)&(d.volume>=0)].tail(days+1)
    if len(d)<min_bars: raise RuntimeError(f'메리츠 유효 일봉 {len(d)}일 ({min_bars}일 미만)')
    d['amount']=d.amount.where(d.amount>=0)
    sources={'price':'메리츠 TJ 정규장 종가 / 수정주가','amount':'메리츠 실제 거래대금 (원)','foreign':'메리츠 일봉','inst':'메리츠 일봉'}
    # Keep the two endpoints separate. Never splice cumulative and daily fields.
    for c in ('foreign','inst'):
        d[c+'_candle_raw']=d[c]
        d[c]=float('nan')
    try:
        p={'mrkt_div_code':'TJ','iscd':code,'from':d.index.min().strftime('%Y%m%d'),'to':d.index.max().strftime('%Y%m%d')}
        f=normalize(rows(get('/market/v1/investors',p,key,secret)),FLOW)
        for c in ('foreign','inst'):
            raw=f[c].reindex(d.index)
            d[c+'_investor_raw']=raw
            delta=raw.diff().where(raw.diff().abs()<=d.volume)
            d[c+'_candidate']=delta
            d[c]=delta
            sources[c]='투자자 동향 누적값 전일 차분 (삼성전자 12/11 대조 일치)'
        errors.append('수급 차분은 삼성전자 12/11 대조 확인; 다른 날짜·종목 추가 검증 필요')
    except Exception as e: errors.append('별도 수급 조회 실패: '+str(e))
    d=d.tail(days).copy()
    avg=d.amount/d.volume.where(d.volume>0)
    bad=avg.notna() & ((avg<d.low)|(avg>d.high))
    d['amount_raw']=d.amount
    d['amount']=d.amount.mask(bad)
    if bad.any(): errors.append(f'거래대금/거래량 평균가격 범위 불일치 {int(bad.sum())}일: 조건검색 제외')
    if len(d)<days: errors.append(f'요청 {days}일 중 {len(d)}일 확보')
    if (end-d.index.max()).days>4: errors.append('최근 시세 누락 가능성')
    d.attrs['diagnostics']={'sources':sources,'errors':errors,'requested':days}
    return d,'메리츠 Open API (TJ)'
