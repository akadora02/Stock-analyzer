# Stock Analyzer V3.4 pilot
V3.3.4 기반. 저장소 루트 파일 교체, 기존 Secrets 유지. 기존 pages/api_test.py는 그대로 두어도 됩니다.
조건검색은 FDR KRX 종목 목록과 메리츠 TJ 일봉을 사용합니다. 실제 서버에서 종목 목록 접근, API 한도, 휴장일 및 수급 확정 여부는 검증 필요. 날짜 직접 선택. 기본 50종목 단위로 이어서 검색. 세션 내 진행 저장 및 CSV 다운로드만 지원; 영구 저장/자동 갱신/성과 추적 미구현. 기존 KB 잠정 조건 및 거래대금 검증 유지. 실시간 전체 검색 미지원. 조회 전용.

## V3.4.1
Supabase SQL Editor에서 supabase_setup.sql 실행 후 Streamlit Secrets에 SUPABASE_URL 및 SUPABASE_SERVICE_ROLE_KEY 추가. 서비스 역할 키는 절대 GitHub에 올리지 마세요. 미설정 시 SQLite 임시 저장(서버 재시작 보장 없음). 같은 기준일에는 A~E 전체 결과를 종목별 저장하고 선택 조건은 표시 시 필터링. 신규 상장 목록은 새로고침 또는 10분 캐시 만료 후 반영. 실패 종목은 완료 처리하지 않음. 날짜 변경 시 과거 일봉 전체 재조회는 아직 유지. 신규 상장 60봉 미만은 조회 실패로 남음. 기존 V3.4 세션 결과 이전 불가. Supabase 실서버 연결 미검증.
