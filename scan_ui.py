import pandas as pd
import streamlit as st
import scanner
from scan_store import Store

def render():
    st.header('전체 시장 조건검색')
    now=pd.Timestamp.now(tz='Asia/Seoul')
    default=now.date() if now.weekday()<5 and now.hour>=20 else (now-pd.offsets.BDay(1)).date()
    st.caption('한국시간 기준 · 휴장일은 최근 거래일을 직접 확인해 선택하세요. 20시 이후에도 수급 확정 여부는 별도 확인 필요.')
    target=pd.Timestamp(st.date_input('분석 기준 거래일',value=default,max_value=now.date()))
    market=st.radio('검색 시장',['전체','KOSPI','KOSDAQ'],horizontal=True)
    selected=st.multiselect('조건검색식',list('ABCDE'),default=list('ABCDE'))
    batch=st.number_input('한 번에 처리할 종목 수',min_value=10,max_value=300,value=50,step=10)
    continuous=st.checkbox('남은 전체 종목 연속 검색 (화면 유지 필요)',value=False)
    st.caption('완료 종목은 즉시 저장. 신규 상장 반영은 종목 목록 새로고침으로 실행합니다.')
    url=str(st.secrets.get('SUPABASE_URL','')); token=str(st.secrets.get('SUPABASE_SERVICE_ROLE_KEY',''))
    if bool(url)!=bool(token): st.error('Supabase 설정 두 항목을 모두 입력하세요.'); return
    store=Store(url,token)
    if not store.url: st.warning('임시 서버 저장 모드: 서버 재시작 시 삭제될 수 있습니다.')
    else: st.caption('Supabase 영구 저장 모드')
    day=str(target.date())+'-v341'
    if target.weekday()>=5 or (target.date()==now.date() and now.hour<20): st.warning('최근 마감 거래일을 선택하세요.'); return
    @st.cache_data(ttl=600,show_spinner=False)
    def listing(m): return scanner.universe(m)
    if st.button('종목 목록 새로고침'): listing.clear()
    try:
        saved=store.load(day)
        try:
            items=listing('전체')
            store.save('universe-v1','all',{'items':items,'updated':str(now)})
        except Exception:
            cached=store.load('universe-v1').get('all')
            if not cached: raise
            items=cached['items']; st.warning('저장 종목 목록 사용: '+cached['updated'])
        if market!='전체': items=[i for i in items if i['Market']==market]
        prior=store.load(day+'-errors')
    except Exception as e: st.error(f'목록 또는 저장소 조회 실패: {e}'); return
    pending=[i for i in items if i['Code'] not in saved]
    pending.sort(key=lambda i: i['Code'] in prior)
    total=len(items)
    summary=st.empty(); summary.write(f'전체 {total} · 완료 {total-len(pending)} · 남은 {len(pending)}')
    progress=st.progress((total-len(pending))/total)
    errors=[]
    st.caption(f'이전 실패 중 미완료: {sum(i["Code"] in prior for i in pending)}종목 · 일반 미검색 종목 우선')
    if st.button(f'남은 {len(pending)}종목 이어서 검색',type='primary',disabled=not selected or not pending):
        key=str(st.secrets.get('MERITZ_APP_KEY','')).strip(); secret=str(st.secrets.get('MERITZ_APP_SECRET','')).strip()
        if not key or not secret: st.error('메리츠 Secrets 필요'); return
        consecutive=0
        for item in pending if continuous else pending[:int(batch)]:
            try:
                row=scanner.scan_one(item,target,list('ABCDE'),key,secret,store)
            except Exception as e:
                err={'코드':item['Code'],'종목':item['Name'],'오류':str(e)[:500]}
                errors.append(err); prior[item['Code']]=err
                try: store.save(day+'-errors',item['Code'],err)
                except Exception: st.error('실패 기록 저장 불가'); break
                systemic=any(x in str(e) for x in ('HTTP 429','HTTP 401','HTTP 403','네트워크 오류','토큰 발급 실패','EGW00200','EGW00201'))
                consecutive=consecutive+1 if systemic else 0
                if consecutive>=3: st.warning('서버/인증 연속 오류: 검색 중단'); break
                continue
            try: store.save(day,item['Code'],row)
            except Exception as e: st.error(f'저장 실패: {e}'); break
            saved[item['Code']]=row; consecutive=0
            done=sum(i['Code'] in saved for i in items)
            summary.write(f'전체 {total} · 완료 {done} · 남은 {total-done}')
            progress.progress(done/total,text=f'완료 {done}/{total} · 남은 {total-done} · {item["Name"]}')
    rows=[]
    for item in items:
        if item['Code'] not in saved: continue
        row=dict(saved[item['Code']]); row['종목']=item['Name']; row['시장']=item['Market']
        for field in ['검색식','확인불가']:
            row[field]=' · '.join(k for k in selected if k in row[field].split(' · '))
        row['중복']=len(row['검색식'].split(' · ')) if row['검색식'] else 0
        rows.append(row)
    job={'rows':rows,'errors':[v for k,v in prior.items() if k not in saved and any(i['Code']==k for i in items)]}
    if errors: st.caption(f'이번 실패 {len(errors)}종목 · 아래 실패 목록 참조')
    st.write(f'완료 {len(rows)}/{total} · 남은 {total-len(rows)} · 이번 조회 실패 {len(errors)}')
    if len(rows)<total: st.warning('부분 결과: 전체 시장 검색 미완료')
    if job['rows']:
        d=pd.DataFrame(job['rows']); hits=d[d['중복']>0].copy()
        st.write({k:int(d['검색식'].str.contains(k,regex=False).sum()) for k in selected})
        st.caption(f"조건 확인 불가 포함 종목: {int(d['확인불가'].ne('').sum())} · KB 거래량/신고가 정의 잠정 · ETF/ETN/스팩 목록 분류 및 이름 기반 제외")
        if not hits.empty:
            hits=hits.reindex(columns=list(dict.fromkeys(list(hits.columns)+['등급','전환점수'])))
            hits['순서']=hits['등급'].map({'A+':0,'A':1,'B':2,'C':3,'D':4,'과열':5})
            hits=hits.sort_values(['순서','중복','전환점수'],ascending=[True,False,False]).drop(columns='순서')
            st.dataframe(hits,hide_index=True)
            code=st.selectbox('정밀 분석 종목',hits['코드'].tolist(),format_func=lambda c: hits.loc[hits['코드']==c,'종목'].iloc[0]+' ('+c+')')
            if st.button('개별 종목 분석 열기'):
                st.session_state['pending_code']=code; st.session_state['pending_mode']='개별 종목 분석'; st.rerun()
        else: st.info('현재까지 충족 종목 없음')
        st.download_button('검색 결과 CSV',d.to_csv(index=False).encode('utf-8-sig'),'scan_results.csv')
    if job['errors']:
        with st.expander('조회 실패 종목',expanded=True): st.dataframe(job['errors']); st.download_button('실패 목록 CSV',pd.DataFrame(job['errors']).to_csv(index=False).encode('utf-8-sig'),'scan_errors.csv')
