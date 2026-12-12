"""데이터 수집: 네이버 금융(일별 시세 + 외국인·기관 순매매량), 실패 시 pykrx, CSV 업로드."""
from __future__ import annotations
import io
import re
import time
import numpy as np
import pandas as pd
import requests

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Referer": "https://finance.naver.com/",
}
BASE = "https://finance.naver.com/item"


def _num(x):
    s = re.sub(r"[,\s+]", "", str(x))
    try:
        return float(s)
    except ValueError:
        return np.nan


def _tables(url: str, params: dict) -> list[pd.DataFrame]:
    r = requests.get(url, params=params, headers=HEADERS, timeout=10)
    r.raise_for_status()
    html = r.content.decode("euc-kr", errors="ignore")
    return pd.read_html(io.StringIO(html))


def search_code(query: str) -> list[tuple[str, str]]:
    """종목명 또는 6자리 코드를 (이름, 코드) 목록으로. 이름 검색 실패 시 빈 목록."""
    q = query.strip()
    if re.fullmatch(r"\d{6}", q):
        return [(q, q)]
    try:
        r = requests.get("https://ac.stock.naver.com/ac", params={"q": q, "target": "stock"},
                         headers=HEADERS, timeout=8)
        r.raise_for_status()
        js = r.json()
        out = []
        for it in js.get("items", []):
            flat = []

            def walk(x):
                if isinstance(x, list):
                    for y in x:
                        walk(y)
                else:
                    flat.append(str(x))
            walk(it)
            code = next((s for s in flat if re.fullmatch(r"\d{6}", s)), None)
            name = next((s for s in flat if s and not re.fullmatch(r"[\dA-Z]{6}", s) and not s.isdigit()), None)
            if code and name and (name, code) not in out:
                out.append((name, code))
        return out
    except Exception:
        return []


def _naver_prices(code: str, pages: int) -> pd.DataFrame:
    frames = []
    for p in range(1, pages + 1):
        tabs = _tables(f"{BASE}/sise_day.naver", {"code": code, "page": p})
        t = next((x for x in tabs if "날짜" in [str(c) for c in x.columns]), None)
        if t is None:
            break
        t = t.dropna(how="all")
        if t.empty:
            break
        frames.append(t)
        time.sleep(0.15)
    if not frames:
        raise RuntimeError("네이버 일별 시세를 읽지 못했습니다.")
    d = pd.concat(frames)
    d = d.rename(columns={"날짜": "date", "시가": "open", "고가": "high", "저가": "low", "종가": "close", "거래량": "volume"})
    d = d[["date", "open", "high", "low", "close", "volume"]]
    d["date"] = pd.to_datetime(d["date"].astype(str).str.replace(".", "-", regex=False), errors="coerce")
    for c in ["open", "high", "low", "close", "volume"]:
        d[c] = d[c].map(_num)
    return d.dropna().drop_duplicates("date").set_index("date").sort_index()


def _naver_flows(code: str, pages: int) -> pd.DataFrame:
    frames = []
    for p in range(1, pages + 1):
        tabs = _tables(f"{BASE}/frgn.naver", {"code": code, "page": p})
        target = None
        for t in tabs:
            if isinstance(t.columns, pd.MultiIndex):
                lv0 = [str(c[0]) for c in t.columns]
                if any("기관" in s for s in lv0) and any("외국인" in s for s in lv0):
                    target = t
                    break
        if target is None:
            break
        t = target.dropna(how="all")
        cols = list(t.columns)
        di = next(i for i, c in enumerate(cols) if "날짜" in str(c[0]))
        ii = next(i for i, c in enumerate(cols) if "기관" in str(c[0]))
        fi = next(i for i, c in enumerate(cols) if "외국인" in str(c[0]) and "순매매" in str(c[1]))
        part = pd.DataFrame({"date": t.iloc[:, di], "inst": t.iloc[:, ii], "foreign": t.iloc[:, fi]})
        part["date"] = pd.to_datetime(part["date"].astype(str).str.replace(".", "-", regex=False), errors="coerce")
        part = part.dropna(subset=["date"])
        if part.empty:
            break
        frames.append(part)
        time.sleep(0.15)
    if not frames:
        raise RuntimeError("네이버 외국인·기관 매매동향을 읽지 못했습니다.")
    d = pd.concat(frames)
    for c in ["inst", "foreign"]:
        d[c] = d[c].map(_num)
    return d.drop_duplicates("date").set_index("date").sort_index()


def fetch_naver(code: str, days: int = 160) -> pd.DataFrame:
    price = _naver_prices(code, pages=int(np.ceil(days / 10)) + 1)
    try:
        flow = _naver_flows(code, pages=int(np.ceil(days / 20)) + 1)
        df = price.join(flow[["foreign", "inst"]], how="left")
    except Exception:
        df = price  # 수급 없이 가격 지표만
    return df.iloc[-days:]


def fetch_pykrx(code: str, days: int = 160) -> pd.DataFrame:
    from pykrx import stock  # 지연 import: 설치/로그인 문제가 있어도 앱은 뜬다
    end = pd.Timestamp.today().strftime("%Y%m%d")
    start = (pd.Timestamp.today() - pd.Timedelta(days=int(days * 1.6))).strftime("%Y%m%d")
    o = stock.get_market_ohlcv_by_date(start, end, code)
    o = o.rename(columns={"시가": "open", "고가": "high", "저가": "low", "종가": "close", "거래량": "volume"})
    df = o[["open", "high", "low", "close", "volume"]]
    try:
        t = stock.get_market_trading_volume_by_date(start, end, code)
        df = df.join(t.rename(columns={"외국인합계": "foreign", "기관합계": "inst"})[["foreign", "inst"]])
    except Exception:
        pass
    return df.iloc[-days:]


def fetch(code: str, days: int = 160) -> tuple[pd.DataFrame, str]:
    errs = []
    for name, fn in (("네이버 금융", fetch_naver), ("KRX(pykrx)", fetch_pykrx)):
        try:
            df = fn(code, days)
            if len(df) >= 60:
                return df, name
            errs.append(f"{name}: 데이터 {len(df)}일")
        except Exception as e:  # noqa: BLE001
            errs.append(f"{name}: {type(e).__name__} {e}")
    raise RuntimeError(" / ".join(errs))


def parse_csv(file) -> pd.DataFrame:
    raw = file.read() if hasattr(file, "read") else file
    if isinstance(raw, bytes):
        for enc in ("utf-8-sig", "cp949"):
            try:
                raw = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
    sep = "\t" if "\t" in raw.splitlines()[0] else ","
    d = pd.read_csv(io.StringIO(raw), sep=sep, dtype=str)
    heads = {c: str(c).strip().lower() for c in d.columns}

    def find(*keys):
        return next((c for c, h in heads.items() if any(k in h for k in keys)), None)

    m = {"date": find("date", "날짜", "일자"), "open": find("open", "시가"), "high": find("high", "고가"),
         "low": find("low", "저가"), "close": find("close", "종가"), "volume": find("volume", "거래량", "vol"),
         "foreign": find("foreign", "외국인"), "inst": find("inst", "기관")}
    need = [k for k in ("date", "open", "high", "low", "close", "volume") if not m[k]]
    if need:
        raise ValueError("필수 열을 찾지 못했습니다: " + ", ".join(need))
    out = pd.DataFrame({k: d[v] for k, v in m.items() if v})
    out["date"] = pd.to_datetime(out["date"].str.replace(r"[./]", "-", regex=True), errors="coerce")
    for c in out.columns.drop("date"):
        out[c] = out[c].map(_num)
    return out.dropna(subset=["date", "open", "high", "low", "close", "volume"]).set_index("date").sort_index()
