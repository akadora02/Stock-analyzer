# 수급 매물대 분석기

종목명(또는 코드)을 넣으면 외국인·기관 수급, 매물대, CMF·OBV·QQE·RVOL·ADX/DI·SuperTrend·55일 고가·20일 저가를
계산해 보여주는 Streamlit 앱입니다. 데이터는 네이버 금융에서 가져오고, 실패하면 pykrx로 시도합니다.

## 내 PC에서 실행
    pip install -r requirements.txt
    streamlit run app.py

## 폰에서 쓰기 (Streamlit Community Cloud, 무료)
1. github.com 에 가입하고 새 저장소를 만듭니다 (Private 권장).
2. 이 폴더의 app.py, analysis.py, data.py, requirements.txt 를 저장소에 올립니다.
3. share.streamlit.io 에 GitHub 계정으로 로그인하고 "Create app"에서 저장소와 app.py 를 고릅니다.
4. 배포가 끝나면 나오는 주소를 폰 브라우저에서 엽니다.
5. 접근 제한: 앱 설정의 Sharing 에서 내 이메일만 허용합니다.
6. 홈 화면에 추가하면 앱처럼 실행됩니다 (iPhone: 공유 > 홈 화면에 추가, Android: 메뉴 > 홈 화면에 추가).

## 문제가 생기면
- "데이터를 가져오지 못했습니다" 아래에 나온 오류 문구를 그대로 알려 주세요. 수집 코드를 고칠 수 있습니다.
- 급할 때는 CSV 업로드 탭을 쓰면 됩니다.

## V2 변경사항
기존 기능 유지, 전환 체크 6개와 임시 A+/A/B/C/D/과열 분류, 완료 주봉 분석(60주 필요), 최대 20종목 일괄 분석. 점수는 검증된 확률이 아닙니다. 주봉 분석에는 300거래일로도 부족할 수 있습니다. CVD/ERD/RS 및 백테스트는 미구현. 매물대는 일봉 고저 범위 균등 배분 추정치입니다. 실시간 데이터 연결 및 Streamlit 배포는 별도 확인이 필요합니다.

## V3.0
미국 티커 검색, Yahoo Finance 대체 수집, 분/일/주/월봉 차트, 현재 종목 A~E 조건 확인, 매수가·수량 기반 손익 및 지지/저항 평가. 미국 기업명 검색, 전체 시장 스캔, 영구 저장, 백테스트, 매수가 점수화는 미구현. KB 조건 정의는 잠정이며 실제 거래대금/수급 누락은 확인 불가. 분봉 및 미완료 봉은 잠정 데이터. Yahoo 시세는 지연 또는 제한 가능. 실서버 연결 테스트 필요.

## V3.1 인증 진단
기존 5개 파일과 신규 kb_api.py를 GitHub에 업로드합니다. 기존 Secrets의 KB_APP_KEY, KB_APP_SECRET을 유지하세요. 앱 상단 연결 테스트 버튼을 누릅니다. 공식 API 명세의 dataHeader/dataBody 형식으로 토큰만 요청합니다. 실제 거래대금 및 수급 연동은 아직 구현하지 않았습니다. 해외 IP 제한으로 Streamlit Cloud에서 실패할 수 있습니다. 키와 토큰은 화면에 출력하지 않습니다.

## V3.2
기존 파일 유지, app.py 교체 및 meritz_api.py 추가. Secrets MERITZ_APP_KEY / MERITZ_APP_SECRET 유지. 국내 일봉은 메리츠 TJ(통합 거래량·거래대금, 정규장 종가) 우선, 실패 시 기존 수집원. KB 조건검색과 시장 범위 차이가 있을 수 있음. 미국/분봉은 기존 Yahoo. 전체 시장 자동검색 및 성과검증은 미구현. 실서버 데이터 검증 필요. 주문 없음.
