"""Read-only KB OAuth diagnostic. Never displays credentials or raw responses."""
import requests

URL = 'https://developer.kbsec.com:32484/oauth2/token'

def test_connection(key, secret):
    if not key or not secret:
        return False, 'Secrets에 키와 시크릿을 등록하세요.'
    payload = {'dataHeader': {'ipAddr': '127.0.0.1', 'macAddr': '00:00:00:00:00:00'}, 'dataBody': {'appKey': key, 'appSecret': secret, 'grantType': 'client_credentials'}}
    try:
        r = requests.post(URL, json=payload, timeout=(8, 15), allow_redirects=False)
    except requests.exceptions.Timeout:
        return False, '연결 시간 초과: 해외 IP 제한 또는 네트워크 문제 가능.'
    except requests.exceptions.RequestException:
        return False, 'HTTPS 연결 실패: 서버 접근 제한 또는 네트워크 문제 가능.'
    try:
        obj = r.json()
        if not isinstance(obj, dict): obj = {}
    except ValueError:
        obj = {}
    body = obj.get('dataBody', obj)
    if r.ok and isinstance(body, dict) and body.get('access_token'):
        return True, f'HTTP {r.status_code}: 토큰 발급 성공 (토큰은 표시하지 않음).'
    header = obj.get('dataHeader', {})
    if not isinstance(header, dict): header = {}
    codes = []
    for field in ('resultCode', 'processCode'):
        val = str(header.get(field, ''))
        if val and len(val) <= 8 and val.isascii() and val.isalnum(): codes.append(f'{field}={val}')
    return False, f'HTTP {r.status_code}: 토큰 미발급. ' + ' / '.join(codes) + ' (권한·인증·IP 제한 확인 필요)'
