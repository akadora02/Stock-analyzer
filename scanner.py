import pandas as pd
import analysis as A
import meritz_api
import history_cache

def universe(market):
    import FinanceDataReader as fdr
    d=fdr.StockListing('KRX')
    required={'Code','Name','Market'}
    if not required.issubset(d.columns): raise RuntimeError('종목 목록 필드 불일치')
    d=d[d.Market.isin(['KOSPI','KOSDAQ']) & d.Code.astype(str).str.fullmatch(r'\d{6}')].copy()
    d=d[~d.Name.str.contains(r'스팩|기업인수목적|SPAC|ETN|ETF',case=False,regex=True,na=False)]
    if market!='전체': d=d[d.Market==market]
    if d.empty: raise RuntimeError('종목 목록 없음')
    return d[['Code','Name','Market']].drop_duplicates('Code').sort_values('Code').to_dict('records')

def scan_one(item, target, selected, key, secret, store=None):
    d=history_cache.fetch(store,item['Code'],target,key,secret) if store is not None else meritz_api.fetch(item['Code'],320,key,secret,min_bars=1,end_date=target)[0]
    d=d.loc[d.index<=target]
    if d.empty or d.index[-1].normalize()!=target: raise RuntimeError('기준일 데이터 없음')
    n=len(d)
    if n>=60: s=A.screens(d)
    else:
        s={k:None for k in 'ABCDE'}
        if n>=21:
            details=A.screen_details(d)
            for k in ('A','B','D','E'):
                if k=='E' and A.adx(d).iloc[-1][['pdi','mdi']].isna().any(): details[k]['+DI > -DI']=None
                s[k]=False if False in details[k].values() else None if None in details[k].values() else True
        elif n>=5:
            c=d.close; o=A.obv(d); de=2*A.ema(c,5)-A.ema(A.ema(c,5),5)
            amt=d.amount.iloc[-1]
            checks=[bool((o.diff().tail(2)>0).all()),bool((de.diff().tail(2)>0).all()),None if pd.isna(amt) else bool(amt>=3e10)]
            s['D']=False if False in checks else None if None in checks else True
        # Short histories remain explicitly provisional; no reversal grade.
    hits=[k for k in selected if s[k] is True]
    unknown=[k for k in selected if s[k] is None]
    row={'코드':item['Code'],'종목':item['Name'],'시장':item['Market'],'검색식':' · '.join(hits),'중복':len(hits),'확인불가':' · '.join(unknown),'기준일':str(target.date()),'종가':float(d.close.iloc[-1])}
    row['상태']='일봉 부족' if n<60 else '완료'
    row['일봉수']=n
    row.update(등급='판단보류',전환점수=None)
    if hits and n>=60:
        r=A.reversal(d); row.update(등급=r['grade'],전환점수=r['score'])
    return row
