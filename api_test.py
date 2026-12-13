import streamlit as st
import requests
import time
from concurrent.futures import ThreadPoolExecutor

st.title('증권사 API 접속 진단')
st.caption('실제 키 없이 인증 서버 접근만 검사합니다. 주문 및 계좌 조회는 하지 않습니다.')
TARGETS = {
 '메리츠증권': ('https://openapi.imeritz.com:9443/oauth2/token', 'form', {'grant_type':'client_credentials','client_id':'diagnostic_invalid','client_secret':'diagnostic_invalid','scope':'login'}),
 '한국투자증권': ('https://openapi.koreainvestment.com:9443/oauth2/tokenP','json',{'grant_type':'client_credentials','appkey':'diagnostic_invalid','appsecret':'diagnostic_invalid'}),
 'LS증권': ('https://openapi.ls-sec.co.kr:8080/oauth2/token','form',{'grant_type':'client_credentials','appkey':'diagnostic_invalid','appsecretkey':'diagnostic_invalid','scope':'oob'}),
 '키움증권': ('https://api.kiwoom.com/oauth2/token','json',{'grant_type':'client_credentials','appkey':'diagnostic_invalid','secretkey':'diagnostic_invalid'}),
}
def probe(item):
 name,(url,kind,payload)=item
 start=time.monotonic()
 try:
  r=requests.post(url, **{('json' if kind=='json' else 'data'):payload},timeout=(7,10),allow_redirects=False)
  body=r.text[:500]
  try:
   j=r.json()
   if isinstance(j,dict): body=str({k:v for k,v in j.items() if k.lower() in ('rsp_cd','rsp_msg','error','error_description','message','msg_cd','msg1','return_code','return_msg')})
  except ValueError: pass
  return {'증권사':name,'HTTP':r.status_code,'응답':body,'시간(초)':round(time.monotonic()-start,2)}
 except requests.RequestException as e:
  return {'증권사':name,'HTTP':'없음','응답':str(e)[:500],'시간(초)':round(time.monotonic()-start,2)}
if st.button('서버 접속 테스트',type='primary'):
 with st.spinner('접속 확인 중...'):
  with ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(probe,TARGETS.items()))
 st.session_state['diagnostic_results']=results
if 'diagnostic_results' in st.session_state:
 for r in st.session_state['diagnostic_results']:
  st.subheader(r['증권사']); st.write('HTTP:',r['HTTP'],' / 시간:',r['시간(초)']); st.code(r['응답'],language=None)
 st.warning('인증 오류는 서버 도달의 증거일 뿐 실제 키 인증 또는 해외 IP 허용을 보장하지 않습니다. 403도 IP 차단 외 원인이 있을 수 있습니다.')
st.caption('NH·DB·KB·토스는 이 진단 파일에 포함하지 않았습니다. 기존 앱 및 Secrets는 변경하지 않습니다.')

st.divider()
st.subheader('메리츠 실제 API 인증 테스트')
st.caption('등록된 Secrets를 사용합니다. 키와 토큰은 화면에 표시하지 않으며 주문 및 계좌 조회를 하지 않습니다.')
try:
 key=st.secrets.get('MERITZ_APP_KEY','')
 secret=st.secrets.get('MERITZ_APP_SECRET','')
except Exception:
 key=secret=''
st.write('API Key:', '등록됨' if key else '미등록')
st.write('API Secret:', '등록됨' if secret else '미등록')
if st.button('메리츠 실제 인증 실행', disabled=not bool(key and secret)):
 try:
  with st.spinner('인증 중...'):
   response=requests.post(TARGETS['메리츠증권'][0],data={'grant_type':'client_credentials','client_id':key,'client_secret':secret,'scope':'login'},timeout=(7,15),allow_redirects=False)
  st.write('HTTP:',response.status_code)
  try:
   result=response.json()
  except ValueError:
   result={}
  if isinstance(result,dict) and response.ok and result.get('access_token'):
   st.success('메리츠 실제 인증 성공: 액세스 토큰 발급 확인')
  else:
   st.error('토큰 발급 실패')
   if isinstance(result,dict):
    for field in ('rsp_cd','rsp_msg','error','error_description'):
     if field in result:
      value=str(result[field]).replace(str(key),'[숨김]').replace(str(secret),'[숨김]')
      st.text(f'{field}: {value[:300]}')
 except requests.RequestException as exc:
  st.error('네트워크 요청 실패: '+type(exc).__name__)
