import pandas as pd
import analysis as A
import meritz_api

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

def scan_one(item, target, selected, key, secret):
    d,_=meritz_api.fetch(item['Code'], 320,key,secret)
    d=d.loc[d.index<=target]
    if len(d)<60 or d.index[-1].normalize()!=target: raise RuntimeError('기준일 데이터 없음 또는 60봉 미만')
    s=A.screens(d)
    hits=[k for k in selected if s[k] is True]
    unknown=[k for k in selected if s[k] is None]
    row={'코드':item['Code'],'종목':item['Name'],'시장':item['Market'],'검색식':' · '.join(hits),'중복':len(hits),'확인불가':' · '.join(unknown),'기준일':str(target.date()),'종가':float(d.close.iloc[-1])}
    if hits:
        r=A.reversal(d); row.update(등급=r['grade'],전환점수=r['score'])
    return row
