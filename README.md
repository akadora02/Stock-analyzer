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
