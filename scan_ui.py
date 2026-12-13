import pandas as pd
import streamlit as st
import scanner

def render():
    st.header('전체 시장 조건검색')
    now=pd.Timestamp.now(tz='Asia/Seoul')
    default=now.date() if now.weekday()<5 and now.hour>=20 else (now-pd.offsets.BDay(1)).date()
    st.caption('한국시간 기준 · 휴장일은 최근 거래일을 직접 확인해 선택하세요. 20시 이후에도 수급 확정 여부는 별도 확인 필요.')
    target=pd.Timestamp(st.date_input('분석 기준 거래일',value=default,max_value=now.date()))
    market=st.radio('검색 시장',['전체','KOSPI','KOSDAQ'],horizontal=True)
    selected=st.multiselect('조건검색식',list('ABCDE'),default=list('ABCDE'))
    batch=st.number_input('한 번에 처리할 종목 수',min_value=10,max_value=300,value=50,step=10)
    st.caption('API 호출 제한 및 전체 시장 소요시간 미검증. 초기 버전은 분할 실행하며 같은 세션에서 이어서 검색합니다. 브라우저 세션 종료 시 진행 상태가 사라질 수 있습니다.')
    config=(str(target.date()),market,tuple(selected))
    if st.button('종목찾기',type='primary',disabled=not selected):
        if target.weekday()>=5 or (target.date()==now.date() and now.hour<20): st.error('최근 마감 거래일을 선택하세요.'); return
        try:
            with st.spinner('종목 목록 수집 중'):
                items=scanner.universe(market)
            st.session_state.scan_job={'config':config,'items':items,'rows':[],'errors':[],'pos':0}
        except Exception as e: st.error(f'종목 목록 수집 실패: {e}'); return
        run=True
    else: run=False
    job=st.session_state.get('scan_job')
    if not job or job['config']!=config: return
    total=len(job['items'])
    if job['pos']<total and st.button('이어서 검색'): run=True
    progress=st.progress(job['pos']/total,text=f"{job['pos']}/{total} 처리")
    if run:
        key=str(st.secrets.get('MERITZ_APP_KEY','')).strip(); secret=str(st.secrets.get('MERITZ_APP_SECRET','')).strip()
        if not key or not secret: st.error('메리츠 Secrets 필요'); return
        for item in job['items'][job['pos']:job['pos']+int(batch)]:
            try: job['rows'].append(scanner.scan_one(item,target,selected,key,secret))
            except Exception as e: job['errors'].append({'코드':item['Code'],'종목':item['Name'],'오류':str(e)})
            job['pos']+=1
            progress.progress(job['pos']/total,text=f"{job['pos']}/{total} 처리 · {item['Name']}")
            if len(job['errors'])>=5 and job['pos']>=5 and len(job['rows'])==0: st.warning('연속 조회 실패: 연결 및 기준일 확인 후 이어서 검색하세요.'); break
    st.write(f"처리 {job['pos']}/{total} · 성공 {len(job['rows'])} · 실패 {len(job['errors'])}")
    if job['pos']<total: st.warning('부분 결과: 전체 시장 검색 미완료')
    if job['rows']:
        d=pd.DataFrame(job['rows']); hits=d[d['중복']>0].copy()
        st.write({k:int(d['검색식'].str.contains(k,regex=False).sum()) for k in selected})
        st.caption(f"조건 확인 불가 포함 종목: {int(d['확인불가'].ne('').sum())} · KB 거래량/신고가 정의 잠정 · ETF/ETN/스팩 목록 분류 및 이름 기반 제외")
        if not hits.empty:
            hits['순서']=hits['등급'].map({'A+':0,'A':1,'B':2,'C':3,'D':4,'과열':5})
            hits=hits.sort_values(['순서','중복','전환점수'],ascending=[True,False,False]).drop(columns='순서')
            st.dataframe(hits,hide_index=True)
            code=st.selectbox('정밀 분석 종목',hits['코드'].tolist(),format_func=lambda c: hits.loc[hits['코드']==c,'종목'].iloc[0]+' ('+c+')')
            if st.button('개별 종목 분석 열기'):
                st.session_state['pending_code']=code; st.session_state['pending_mode']='개별 종목 분석'; st.rerun()
        else: st.info('현재까지 충족 종목 없음')
        st.download_button('검색 결과 CSV',d.to_csv(index=False).encode('utf-8-sig'),'scan_results.csv')
    if job['errors']:
        with st.expander('조회 실패 종목'): st.dataframe(job['errors']); st.download_button('실패 목록 CSV',pd.DataFrame(job['errors']).to_csv(index=False).encode('utf-8-sig'),'scan_errors.csv')
