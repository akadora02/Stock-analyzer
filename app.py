import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import analysis as A
import data as D
import meritz_api

st.set_page_config(page_title="Stock Analyzer V3.3.4", page_icon="📈", layout="centered")

UP, DOWN, NEU = "#d3302c", "#1d5bcc", "#8a94a3"
tone = lambda s: "red" if s > 0 else "blue" if s < 0 else "gray"
arrow = lambda s: "▲" if s > 0 else "▼" if s < 0 else "■"
f0 = lambda x: f"{x:,.2f}" if market=="US" else f"{x:,.0f}"


def qty(n: float) -> str:
    a, s = abs(n), "-" if n < 0 else "+"
    if a >= 1e8:
        return f"{s}{a / 1e8:.2f}억주"
    if a >= 1e4:
        return f"{s}{a / 1e4:,.0f}만주"
    return f"{s}{a:,.0f}주"


def show(fig):
    fig.update_layout(autosize=True, legend=dict(orientation="h", font=dict(size=10)))
    try:
        st.plotly_chart(fig, width="stretch", config={"displayModeBar":True,"scrollZoom":True,"displaylogo":False,"doubleClick":"reset"})
    except TypeError:
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar":True,"scrollZoom":True,"displaylogo":False})


def lightweight(chart, frame, nview, market, buy):
    import json
    import streamlit.components.v1 as components
    # Epoch seconds for intraday; business-day strings for daily/weekly/monthly.
    idx=chart.index
    if "분" in frame:
        if idx.tz is None: idx=idx.tz_localize("Asia/Seoul" if market=="KR" else "America/New_York", ambiguous="infer", nonexistent="shift_forward")
        times=[int(t.timestamp()) for t in idx]
    else:
        times=idx.strftime("%Y-%m-%d").tolist()
    candles=[]; volumes=[]; lines=[]
    for t,(_,r) in zip(times,chart.iterrows()):
        candles.append(dict(time=t,**{k:float(r[k]) for k in ("open","high","low","close")}))
        volumes.append(dict(time=t,value=float(r.volume),color="#d3302c88" if r.close>=r.open else "#1d5bcc88"))
    selected=st.multiselect("차트 지표", ["ST14","ST34","DEMA5","DEMA20"],default=["ST14","ST34"],key="lw_indicators")
    for n in (14,34):
        if f"ST{n}" not in selected: continue
        s=A.supertrend(chart,n,2)
        for direction,color in [(1,UP),(-1,DOWN)]:
            segment=[]
            for t,v,direction_now in zip(times,s.line,s.dir):
                if np.isfinite(v) and direction_now==direction:
                    segment.append(dict(time=t,value=float(v)))
                elif segment:
                    lines.append(dict(color=color,dash=0 if n==14 else 2,data=segment)); segment=[]
            if segment: lines.append(dict(color=color,dash=0 if n==14 else 2,data=segment))
    for n,color in [(5,"#b7791f"),(20,"#805ad5")]:
        if f"DEMA{n}" in selected:
            e=A.ema(chart.close,n); de=2*e-A.ema(e,n)
            lines.append(dict(color=color,dash=0,data=[dict(time=t,value=float(v)) for t,v in zip(times,de) if np.isfinite(v)]))
    if buy and buy>0: st.caption(f"매수가 대비 현재 등락률: {(chart.close.iloc[-1]/buy-1)*100:+.2f}% (비용 제외)")
    payload=json.dumps(dict(candles=candles,volumes=volumes,lines=lines,nview=nview,precision=2 if market=="US" else 0,intraday="분" in frame,buy=float(buy or 0)),allow_nan=False)
    html="""<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><script src="https://cdn.jsdelivr.net/npm/lightweight-charts@4.2.3/dist/lightweight-charts.standalone.production.js"></script><style>body{margin:0;font:13px sans-serif;color:#333}button{padding:8px 10px;background:#fff;border:1px solid #ccc;border-radius:5px;margin:2px}#chart{height:460px;width:100%}#wrap{background:white}#wrap:fullscreen #chart{height:calc(100vh - 85px)}#info{min-height:32px;font-size:12px}</style></head><body><div id="wrap"><div><button id="plus">＋</button><button id="minus">－</button><button id="left">←</button><button id="right">→</button><button id="reset">초기화</button><button id="full">전체화면</button></div><div id="info">캔들을 터치하면 가격과 거래량 표시</div><div id="chart"></div><small>TradingView Lightweight Charts™ · <a href="https://www.tradingview.com/" target="_blank">TradingView</a> · ST14 실선 / ST34 점선</small></div><script>
const p=__PAYLOAD__; const el=document.getElementById('chart');
if(!window.LightweightCharts){el.textContent='차트 라이브러리 로딩 실패. 기존 Plotly 방식을 선택하세요.';}else{
const c=LightweightCharts.createChart(el,{width:el.clientWidth,height:el.clientHeight,layout:{background:{color:'#ffffff'},textColor:'#444'},grid:{vertLines:{color:'#eee'},horzLines:{color:'#eee'}},rightPriceScale:{scaleMargins:{top:.08,bottom:.22}},timeScale:{timeVisible:p.intraday,secondsVisible:false,rightOffset:3},handleScroll:true,handleScale:true,crosshair:{mode:0}});
const cs=c.addCandlestickSeries({upColor:'#d3302c',downColor:'#1d5bcc',borderVisible:false,wickUpColor:'#d3302c',wickDownColor:'#1d5bcc',priceFormat:{type:'price',precision:p.precision,minMove:p.precision?0.01:1}});cs.setData(p.candles);
const vs=c.addHistogramSeries({priceScaleId:'',priceFormat:{type:'volume'},lastValueVisible:false,priceLineVisible:false});vs.priceScale().applyOptions({scaleMargins:{top:.78,bottom:0}});vs.setData(p.volumes);
for(const l of p.lines){const s=c.addLineSeries({color:l.color,lineWidth:1,lineStyle:l.dash,lastValueVisible:false,priceLineVisible:false,crosshairMarkerVisible:false,autoscaleInfoProvider:()=>null});s.setData(l.data)}
if(p.buy>0)cs.createPriceLine({price:p.buy,color:'#777',lineWidth:1,lineStyle:2,axisLabelVisible:true,title:'매수가'});
const ts=c.timeScale();function reset(){ts.setVisibleLogicalRange({from:Math.max(-1,p.candles.length-p.nview),to:p.candles.length+2})}reset();function move(f,shift){const r=ts.getVisibleLogicalRange();if(!r)return;const w=r.to-r.from,m=(r.from+r.to)/2+shift*w;ts.setVisibleLogicalRange({from:m-w*f/2,to:m+w*f/2})}document.getElementById('plus').onclick=()=>move(.75,0);document.getElementById('minus').onclick=()=>move(1.33,0);document.getElementById('left').onclick=()=>move(1,-.25);document.getElementById('right').onclick=()=>move(1,.25);document.getElementById('reset').onclick=reset;document.getElementById('full').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.getElementById('wrap').requestFullscreen()}catch(e){document.getElementById('info').textContent='전체화면 미지원 브라우저입니다. 가로 화면을 이용하세요.'}};
new ResizeObserver(()=>c.resize(el.clientWidth,el.clientHeight)).observe(el);c.subscribeCrosshairMove(e=>{const d=e.seriesData.get(cs),v=e.seriesData.get(vs);if(d){const fmt=x=>x.toLocaleString('ko-KR',{maximumFractionDigits:p.precision});document.getElementById('info').textContent='시 '+fmt(d.open)+' / 고 '+fmt(d.high)+' / 저 '+fmt(d.low)+' / 종 '+fmt(d.close)+' / 거래량 '+(v?fmt(v.value):'-')}});
}</script></body></html>""".replace("__PAYLOAD__",payload)
    components.html(html,height=560,scrolling=False)


@st.cache_data(ttl=1800, show_spinner=False)
def load(code: str, days: int, market="KR"):
    if market=="US": return D.yahoo(code, market, days=days)
    try:
        key=str(st.secrets.get("MERITZ_APP_KEY", "")).strip()
        secret=str(st.secrets.get("MERITZ_APP_SECRET", "")).strip()
        if not key or not secret: raise RuntimeError("메리츠 Secrets 미등록")
        return meritz_api.fetch(code,days,key,secret)
    except Exception as e:
        reason=str(e)
    try: df,source=D.fetch(code,days)
    except Exception: df,source=D.yahoo(code,market,days=days)
    diag=df.attrs.setdefault('diagnostics',{})
    diag.setdefault('errors',[]).insert(0,'메리츠 실패 → 예비 데이터: '+reason)
    return df,source



@st.cache_data(ttl=3600, show_spinner=False)
def lookup(q: str):
    return D.search_code(q)


# ---------------- 입력 ----------------
st.title("Stock Analyzer V3.3.4")
st.caption("빨강 = 상승·매수 우위 / 파랑 = 하락·매도 우위")
with st.expander("메리츠 데이터 연결 확인", expanded=False):
    st.caption("조회 전용 · 국내 일봉/수급 메리츠 우선 · 미국 및 분봉 기존 Yahoo 유지")
    if st.button("삼성전자 500일 데이터 테스트"):
        load.clear()
        try:
            test,src=load("005930",500,"KR")
            st.write("출처:",src,"일봉:",len(test))
            st.write({c:int(test[c].notna().sum()) if c in test else 0 for c in ['amount','foreign','inst']})
            st.write(test.attrs.get('diagnostics',{}))
            st.dataframe(test.tail(5))
        except Exception as e: st.error(str(e))


tab_auto, tab_csv, tab_demo, tab_batch = st.tabs(["자동 수집", "CSV 업로드", "예시", "일괄 분석"])
df, name, source = None, "", ""
code = None

with tab_auto:
    market = st.radio("시장", ["KR", "US"], horizontal=True)
    q = st.text_input("종목명 또는 코드 / 미국 티커", placeholder="005930 또는 NVDA")
    days = st.slider("분석 기간 (거래일)", 100, 500, 400, 20)
    go_btn = st.button("분석하기", type="primary")
    if go_btn or q:
        if not q.strip():
            st.info("종목명이나 코드를 입력하세요.")
        else:
            hits = lookup(q) if market=="KR" else [(q.upper(),q.upper())]
            if not hits:
                st.error("종목을 찾지 못했습니다. 6자리 종목코드로 입력해 보세요.")
            else:
                label = st.selectbox("종목 선택", [f"{n} ({c})" for n, c in hits]) if len(hits) > 1 else f"{hits[0][0]} ({hits[0][1]})"
                nm, code = next((n, c) for n, c in hits if f"{n} ({c})" == label)
                with st.spinner("데이터를 가져오는 중..."):
                    try:
                        df, source = load(code, days, market)
                        name = nm
                    except Exception as e:  # noqa: BLE001
                        st.error("데이터를 가져오지 못했습니다. 잠시 후 다시 시도하거나 CSV 탭을 이용하세요.")
                        st.text(str(e))

with tab_csv:
    st.write("필수 열: 날짜, 시가, 고가, 저가, 종가, 거래량 / 선택 열: 외국인, 기관 (일별 순매수 수량, 매도 우위는 음수)")
    up = st.file_uploader("CSV 파일", type=["csv", "txt", "tsv"])
    if up is not None:
        try:
            df, name, source = D.parse_csv(up), up.name.rsplit(".", 1)[0], "업로드 파일"
        except Exception as e:  # noqa: BLE001
            st.error(str(e))

with tab_demo:
    st.write("임의로 만든 예시 데이터로 화면 구성을 확인합니다.")
    if st.button("예시 데이터 보기"):
        df, name, source = A.sample_data(), "예시 종목", "예시 데이터"

with tab_batch:
    raw = st.text_area("종목코드 (한 줄에 코드 하나, 선택적으로 검색식 A~E를 공백 뒤에 입력)", key="batch")
    if st.button("일괄 분석 실행"):
        import re
        rows=[]
        codes={}
        for line in raw.splitlines():
            parts=line.split()
            if parts and re.fullmatch(r"\d{6}",parts[0]):
                codes.setdefault(parts[0],set()).update(x for x in parts[1:] if x in "ABCDE" and len(x)==1)
        for code, tags in list(codes.items())[:20]:
            try:
                dd, src=load(code,300); v=A.reversal(dd)
                rows.append({"코드":code,"검색식": ",".join(sorted(tags)),"중복":len(tags),"등급":v['grade'],"전환점수":v['score'],"기준일":str(dd.index[-1].date())})
            except Exception as e: st.warning(f"{code}: {e}")
        if rows:
            t=pd.DataFrame(rows); t['순서']=t['등급'].map({'A+':0,'A':1,'B':2,'C':3,'D':4,'과열':5})
            st.dataframe(t.sort_values(['순서','중복','전환점수'],ascending=[True,False,False]).drop(columns='순서'),hide_index=True)
        st.caption("최대 20종목. ETF 여부는 자동 확인하지 않습니다.")
if df is None:
    st.stop()

st.subheader("멀티 타임프레임 차트")
frame=st.selectbox("봉 단위",["일봉","주봉","월봉","1분","5분","15분","30분","60분"])
try:
    chart=df if frame=="일봉" else D.resample_bars(df,"W-FRI" if frame=="주봉" else "M") if frame in ["주봉","월봉"] else D.yahoo(code,market,frame.replace("분","m"))[0] if code and q and source not in ["업로드 파일","예시 데이터"] else (_ for _ in ()).throw(ValueError("분봉은 자동 수집 종목만 지원"))
    chart=chart.copy()
    chart.index=pd.to_datetime(chart.index,errors="coerce")
    chart=chart.loc[~chart.index.isna() & ~chart.index.duplicated()].sort_index()
    chart=chart.dropna(subset=["open","high","low","close","volume"])
    if len(chart)<2: raise ValueError("유효 봉이 2개 미만입니다. 다른 봉 단위를 선택하세요.")
    st.caption(f"{frame} · {len(chart)}개 봉 · {chart.index[-1]:%Y-%m-%d %H:%M}")
    window=st.radio("표시 범위",["30봉","60봉","120봉","전체"],index=1,horizontal=True,key="chart_window")
    nview=len(chart) if window=="전체" else min(len(chart),int(window[:-1]))
    # Category axis removes non-trading gaps and avoids date-axis autoscale issues.
    labels=chart.index.strftime("%m-%d %H:%M" if "분" in frame else "%Y-%m-%d").tolist()
    x=list(range(len(chart)))
    fig0=make_subplots(rows=2,cols=1,shared_xaxes=True,row_heights=[.76,.24],vertical_spacing=.025)
    fig0.add_trace(go.Candlestick(x=x,open=chart.open,high=chart.high,low=chart.low,close=chart.close,name="주가",increasing_line_color=UP,decreasing_line_color=DOWN),1,1)
    for n in [14,34]:
        t=A.supertrend(chart,n,2)
        for direction,color in [(1,UP),(-1,DOWN)]:
            fig0.add_trace(go.Scatter(x=x,y=t.line.where(t.dir==direction),name=f"ST {n} {'상승' if direction==1 else '하락'}",line=dict(color=color,width=1.4,dash="solid" if n==14 else "dot"),connectgaps=False),1,1)
    fig0.add_trace(go.Bar(x=x,y=chart.volume,name="거래량",marker_color=np.where(chart.close>=chart.open,UP,DOWN),opacity=.65),2,1)
    ticks=list(range(0,len(chart),max(1,nview//5)))
    if len(chart)-1 not in ticks: ticks.append(len(chart)-1)
    fig0.update_xaxes(type="linear",tickmode="array",tickvals=ticks,ticktext=[labels[i] for i in ticks],range=[len(chart)-nview-.7,len(chart)-.3],rangeslider_visible=False,showgrid=False)
    fig0.update_yaxes(side="right",tickformat=",.2f" if market=="US" else ",.0f",row=1,col=1)
    fig0.update_yaxes(side="right",tickformat="~s",rangemode="tozero",row=2,col=1)
    fig0.update_layout(height=530,margin=dict(l=8,r=12,t=35,b=12),dragmode="pan",hovermode="x unified",legend=dict(orientation="h",y=-.15),uirevision=f"{name}-{frame}-{window}")
    engine=st.radio("차트 방식",["TradingView 스타일","기존 Plotly"],horizontal=True)
    if engine=="기존 Plotly":
        show(fig0)
    else:
        lightweight(chart, frame, nview, market, st.session_state.get("position_buy",0))
    if len(chart)>=60: st.write("선택 봉 전환 등급:",A.reversal(chart)['grade'])
    st.caption("미완료 봉 포함 가능. 아래 종합 분석은 일봉 기준.")
except Exception as e: st.warning(f"선택 봉 조회 실패: {e}")
st.subheader("보유 종목 분석")
buy=st.number_input("평균 매수가 (현지 통화)",min_value=0.0,step=0.01 if market=="US" else 100.0,key="position_buy")
quantity=st.number_input("보유 수량",min_value=0.0,value=1.0)
if buy>0:
    p=A.position(df,buy); st.metric("수익률",f"{p['return_pct']:+.2f}%"); st.metric("평가손익",f0((df.close.iloc[-1]-buy)*quantity)); st.write(p['verdict']); st.write("지지 후보",p['stop'],"저항 후보",p['target'],"현재가 기준 손익비",p['rr']); st.write(f"매수가의 현재 POC 대비 거리: {p['buy_vs_poc']:+.2f}%")
    st.caption("현재 데이터 기준 평가이며 매수 당시 평가가 아닙니다. 지지·저항은 보장되지 않습니다.")
if market=="KR":
    st.subheader("A~E 조건 확인 (현재 종목)")
    status=lambda v: "충족" if v is True else "미충족" if v is False else "확인 불가"
    for k, checks in A.screen_details(df).items():
        with st.expander(f"{k} 검색식 · {status(A.screens(df)[k])} · {sum(v is True for v in checks.values())}/{len(checks)}"):
            st.dataframe(pd.DataFrame([{"조건":n,"판정":status(v)} for n,v in checks.items()]),hide_index=True,use_container_width=True)
    st.caption("KB 거래량 급증 및 연중 신고가 정의는 잠정 구현. 전체 시장 검색 아님.")
with st.expander("데이터 수집 진단", expanded=True):
    st.write(f"{name} / {source} / {len(df)}거래일 / {df.index[-1]:%Y-%m-%d}")
    diag = df.attrs.get('diagnostics', {})
    st.dataframe(pd.DataFrame([{'항목':k,'출처':v} for k,v in diag.get('sources', {}).items()]),hide_index=True,use_container_width=True)
    quality=A.flow_quality(df)
    for col,n in quality.items():
        if n: st.warning(f'{col}: 최근 60일 중 {n}일 순매수 절댓값이 거래량 초과. 해당 값은 분석에서 제외합니다.')
    st.caption('원본 수집 건수와 유효 수급 건수는 다를 수 있습니다.')
    candidate_cols=[c for c in df if c.endswith('_candidate') or c.endswith('_raw')]
    if candidate_cols:
        st.caption('수급 원본 및 일별 차분 비교 (거래량 검증 통과분만 분석 반영)')
        st.dataframe(df[['volume']+candidate_cols].tail(10),use_container_width=True)

    st.dataframe(df.tail(10).rename(columns={'volume':'거래량','amount':'거래대금','foreign':'외국인','inst':'기관'}),use_container_width=True)
    st.download_button('원본 수집 CSV 다운로드',df.to_csv().encode('utf-8-sig'),file_name='data_check.csv',mime='text/csv')
    for col, label in [('amount','실제 거래대금'),('foreign','외국인 순매수'),('inst','기관 순매수')]:
        count = int(df[col].notna().sum()) if col in df else 0
        recent = int(df[col].tail(20).notna().sum()) if col in df else 0
        st.write(f"{label}: {count}/{len(df)}일, 최근 20일 {recent}/20일")
        if recent < 20: st.warning(f"{label} 최근 20일 일부 누락: 관련 조건 확인 제한")
        elif count < len(df): st.caption(f"{label} 과거 일부 누락 (차분 첫날 포함 가능)")
    for err in diag.get('errors', []): st.warning(err)
    st.caption("삼성전자 진단은 자동 수집에 005930 입력. 누락값은 0으로 대체하지 않습니다.")

try:
    R = A.analyze(df)
except Exception as e:  # noqa: BLE001
    st.error(str(e))
    st.stop()

d = R["df"]
last = R["last"]
cp = last["close"]
Z = A.zones(R)
V = A.reversal(df)
st.subheader("상승 초기 감지")
a,b=st.columns(2)
a.metric("전환 단계",V['grade']); b.metric("전환 체크 점수",V['score'])
st.caption("임시 규칙 기반 점수이며 상승 확률이 아닙니다. 장중 데이터는 잠정 신호입니다.")
for k,v in V['checks'].items(): st.write(("✓ " if v else "— ")+k)
st.write(f"10일 돌파 관찰: {V['trigger']:,.0f} / 20일 저가 이탈 경고: {V['invalid']:,.0f}")
w=A.weekly(df)
st.write("주봉: "+(w['grade'] if w else "60개 완료 주봉 부족"))
st.caption("14/34 기간 표준 SuperTrend 사용. TradingView Dual RMA 원본과 동일하지 않습니다.")

# ---------------- 요약 ----------------
st.divider()
st.caption(f"{name} · {d.index[-1]:%Y-%m-%d} 종가 · 출처: {source}")
c1, c2 = st.columns([3, 2])
c1.metric("종가", f0(cp), f"{R['chg'] * 100:+.2f}%", delta_color="inverse")
vt, vs = R["verdict"]
c2.markdown(f"**종합 판정**\n\n### :{tone(vs)}[{vt}]")
g = go.Figure(go.Indicator(mode="gauge+number", value=R["score"],
                           number={"suffix": "점", "font": {"size": 22}},
                           gauge={"axis": {"range": [-100, 100]}, "bar": {"color": UP if R["score"] > 0 else DOWN, "thickness": 0.3},
                                  "steps": [{"range": [-100, -20], "color": "rgba(29,91,204,.18)"},
                                            {"range": [-20, 20], "color": "rgba(138,148,163,.18)"},
                                            {"range": [20, 100], "color": "rgba(211,48,44,.18)"}]}))
g.update_layout(height=170, margin=dict(l=20, r=20, t=10, b=0))
show(g)
st.caption(" · ".join(f"{k} {w * s:+.1f}/{w}" for k, (w, s, _) in R["sig"].items())
           + ". 거래량 지표(CMF·OBV·RVOL)는 신호가 겹쳐 하나로 묶어 가중치를 줄였습니다.")

# ---------------- 수급 ----------------
st.subheader("외국인·기관 수급")
if any(A.flow_quality(df).values()): st.warning("수급 단위 또는 집계 범위 불일치 의심: 비정상 수급은 점수 및 조건검색에서 제외합니다. 원본을 증권사와 대조하세요.")
if R["flows"]:
    cols = st.columns(len(R["flows"]))
    for col, f in zip(cols, R["flows"].values()):
        with col:
            st.markdown(f"**{f['name']}**  :{tone(f['sig'])}[{arrow(f['sig'])} {f['label']}]")
            st.markdown(f"5일 {qty(f['s5'])}  \n20일 {qty(f['s20'])}  \n60일 {qty(f['s60'])}  \n20일 거래량 대비 {f['ratio20'] * 100:+.1f}%")
    cb = R["comb"]
    if cb:
        st.markdown(f"**외국인+기관**  :{tone(cb['sig'])}[{arrow(cb['sig'])} {cb['label']}] · 20일 {qty(cb['s20'])}")
        st.info(A.flow_summary(cb, R["r20"]))
else:
    st.write("데이터에 외국인·기관 수급이 없어 가격·거래량 지표만 사용했습니다.")

# ---------------- 가격 차트 ----------------
st.subheader("가격 · SuperTrend · 매물대")
N = min(100, len(d))
dd_ = d.iloc[-N:]
ind = R["ind"]
st_line, st_dir = ind["st"]["line"].iloc[-N:], ind["st"]["dir"].iloc[-N:]
fig = make_subplots(rows=1, cols=2, shared_yaxes=True, column_widths=[0.8, 0.2], horizontal_spacing=0.01)
fig.add_trace(go.Candlestick(x=dd_.index, open=dd_["open"], high=dd_["high"], low=dd_["low"], close=dd_["close"],
                             increasing_line_color=UP, increasing_fillcolor=UP,
                             decreasing_line_color=DOWN, decreasing_fillcolor=DOWN, showlegend=False, name="가격"), 1, 1)
fig.add_trace(go.Scatter(x=dd_.index, y=st_line.where(st_dir == 1), mode="lines", line=dict(color=UP, width=1.6),
                         name="SuperTrend 상승", connectgaps=False), 1, 1)
fig.add_trace(go.Scatter(x=dd_.index, y=st_line.where(st_dir == -1), mode="lines", line=dict(color=DOWN, width=1.6),
                         name="SuperTrend 하락", connectgaps=False), 1, 1)
fig.add_trace(go.Scatter(x=dd_.index, y=ind["dc"]["hi"].iloc[-N:], mode="lines", line=dict(color="#888", width=1, dash="dash"), name="55일 고가"), 1, 1)
fig.add_trace(go.Scatter(x=dd_.index, y=ind["dc"]["lo"].iloc[-N:], mode="lines", line=dict(color="#888", width=1, dash="dot"), name="20일 저가"), 1, 1)
P = R["prof"]
mids = P["lo"] + (np.arange(len(P["vol"])) + 0.5) * P["step"]
colors = ["#e0a100" if i == P["poc"] else "#6f7f95" if P["va"][0] <= i <= P["va"][1] else "#9aa7b8" for i in range(len(P["vol"]))]
fig.add_trace(go.Bar(x=P["vol"], y=mids, orientation="h", marker_color=colors, opacity=0.75, showlegend=False,
                     hoverinfo="skip", width=P["step"] * 0.95), 1, 2)
fig.add_hline(y=cp, line=dict(color="#888", width=1, dash="dot"), annotation_text=f0(cp), annotation_position="right")
fig.update_xaxes(rangeslider_visible=False, row=1, col=1)
fig.update_xaxes(showticklabels=False, row=1, col=2)
lo_y = min(dd_["low"].min(), P["lo"])
hi_y = max(dd_["high"].max(), P["hi"])
fig.update_yaxes(range=[lo_y * 0.98, hi_y * 1.02], side="right", tickformat=",")
fig.update_layout(height=470, margin=dict(l=6, r=6, t=10, b=6), legend=dict(orientation="h", y=-0.08), dragmode="pan")
show(fig)

# ---------------- 누적 순매수 ----------------
if R["comb"]:
    st.subheader("누적 순매수와 주가")
    M = min(60, len(d))
    x = d.iloc[-M:]
    f2 = make_subplots(specs=[[{"secondary_y": True}]])
    if "foreign" in x:
        f2.add_trace(go.Scatter(x=x.index, y=x["foreign"].cumsum(), name="외국인 누적", line=dict(color=UP, width=1.6)))
    if "inst" in x:
        f2.add_trace(go.Scatter(x=x.index, y=x["inst"].cumsum(), name="기관 누적", line=dict(color=DOWN, width=1.6)))
    f2.add_trace(go.Scatter(x=x.index, y=x["close"], name="주가", line=dict(color=NEU, width=1, dash="dash")), secondary_y=True)
    f2.update_layout(height=300, margin=dict(l=6, r=6, t=10, b=6), legend=dict(orientation="h", y=-0.15), dragmode="pan")
    f2.update_yaxes(tickformat=",.0f", secondary_y=False)
    f2.update_yaxes(tickformat=",.0f" if market=="KR" else ",.2f", secondary_y=True, showgrid=False)
    show(f2)
    st.caption("누적 순매수와 주가의 괴리는 참고 신호이며 실제 매집을 확정하지 않습니다.")

# ---------------- 매물대 ----------------
st.subheader(f"매물대 (최근 {min(120, len(d))}일 거래량 추정 분포)")
if Z["up"]:
    for k in reversed(Z["up"]):
        st.markdown(f":blue[위 매물대] {f0(k['lo'])} ~ {f0(k['hi'])} · 거래량 비중 {k['share'] * 100:.0f}%")
else:
    st.write("분석 구간 내 현재가 위에 큰 매물대가 검출되지 않았습니다.")
st.markdown(f"**현재가 {f0(cp)}**" + (" (매물대 안)" if Z["inside"] else ""))
if Z["dn"]:
    for k in Z["dn"]:
        st.markdown(f":red[아래 매물대] {f0(k['lo'])} ~ {f0(k['hi'])} · 거래량 비중 {k['share'] * 100:.0f}%")
else:
    st.write("현재가 아래에 큰 매물대가 없습니다.")
st.caption(f"최다 거래 가격대(POC) {f0(P['poc_range'][0])} ~ {f0(P['poc_range'][1])}, 거래량 70% 집중 구간 "
           f"{f0(P['va_range'][0])} ~ {f0(P['va_range'][1])}. 위 매물대는 저항, 아래 매물대는 지지로 봅니다.")

# ---------------- 지표 ----------------
st.subheader("지표별 상태")


def card(title, value, sg, text):
    with st.container(border=True):
        a, b = st.columns([3, 2])
        a.markdown(f"**{title}**")
        b.markdown(f":{tone(sg)}[{arrow(sg)} {'강세' if sg > 0 else '약세' if sg < 0 else '중립'}]")
        st.markdown(f"#### {value}")
        st.caption(text)


ob_txt = ("주가는 제자리인데 OBV가 올라 매집 가능성이 있습니다." if R["obv_chg"] > .1 and R["r20"] < .02 else
          "주가는 버티는데 OBV가 내려 분산 가능성이 있습니다." if R["obv_chg"] < -.1 and R["r20"] > -.02 else
          "OBV가 20일 평균 위에 있어 거래량 흐름이 우호적입니다." if R["ob_s"] > 0 else "OBV가 20일 평균 아래에 있어 거래량 흐름이 약합니다.")
rv, ax = R["rvol"], R["adx"]
card("CMF (20)", f"{R['cmf']:+.2f}", R["cm_s"], "자금 유입 우위, 매집 쪽입니다." if R["cm_s"] > 0 else "자금 유출 우위, 이탈 쪽입니다." if R["cm_s"] < 0 else "0 근처로 방향이 약합니다.")
card("OBV", f"{R['obv_chg'] * 100:+.0f}% /20일", R["ob_s"], ob_txt)
card("RVOL (20)", f"{rv:.2f}배", R["rv_s"], ("평소의 2배 이상 거래량이 실린 " + ("상승입니다." if R["chg"] > 0 else "하락입니다.")) if rv >= 2 else "평소보다 거래가 늘고 있습니다." if rv >= 1.3 else "평소 수준의 거래량입니다.")
card("QQE (14,5)", f"RSI평활 {R['rsi_ma']:.1f}", R["qq"], "모멘텀이 추세선 위에 있습니다." if R["qq"] > 0 else "모멘텀이 추세선 아래에 있습니다.")
card("ADX / DI (14)", f"ADX {ax:.1f}", R["dd"] * (1 if ax >= 20 else 0.5),
     f"+DI {R['pdi']:.1f} / -DI {R['mdi']:.1f}. " + ("추세가 강합니다." if ax >= 25 else "추세가 형성 중입니다." if ax >= 20 else "추세가 약해 횡보에 가깝습니다."))
card("SuperTrend (10,3)", f0(R["st_line"]), R["st_dir"],
     f"상승 추세 유지 중이며 {f0(R['st_line'])} 아래로 마감하면 전환됩니다." if R["st_dir"] > 0 else f"하락 추세이며 {f0(R['st_line'])} 위로 마감하면 전환됩니다.")
card("55일 최고가", f0(R["hi55"]), 1 if cp > R["hi55"] else 0, "55일 고가를 돌파했습니다." if cp > R["hi55"] else f"현재가 대비 {(R['hi55'] / cp - 1) * 100:+.1f}% 위에 있습니다.")
card("20일 최저가", f0(R["lo20"]), -1 if cp < R["lo20"] else 0, "20일 저가를 이탈했습니다." if cp < R["lo20"] else f"현재가 대비 {(R['lo20'] / cp - 1) * 100:+.1f}% 아래에 있습니다.")

# ---------------- 시나리오 ----------------
st.subheader("향후 시나리오 (조건부)")
for title, text in A.scenarios(R):
    c = {"상승 시나리오": "red", "하락 시나리오": "blue"}.get(title, "gray")
    st.markdown(f":{c}[**{title}**]  \n{text}")

st.caption("이 도구의 점수와 시나리오는 과거 데이터로 계산한 참고 자료이며 미래 주가를 보장하지 않습니다. 투자 판단과 책임은 본인에게 있습니다.")
