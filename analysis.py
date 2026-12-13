"""지표 계산과 수급·매물대 판정 (pandas/numpy만 사용)."""
from __future__ import annotations
import numpy as np
import pandas as pd


# ---------- 기본 도구 ----------
def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False, min_periods=1).mean()


def rma(s: pd.Series, n: int) -> pd.Series:
    """Wilder 평활."""
    v = s.dropna()
    out = pd.Series(np.nan, index=s.index)
    if len(v) >= n:
        seed = v.iloc[n-1:].copy()
        seed.iloc[0] = v.iloc[:n].mean()
        out.loc[seed.index] = seed.ewm(alpha=1/n, adjust=False).mean()
    return out


def rsi(c: pd.Series, n: int = 14) -> pd.Series:
    d = c.diff()
    g, l = d.clip(lower=0), (-d).clip(lower=0)
    ag, al = rma(g, n), rma(l, n)
    out = 100 - 100 / (1 + ag / al.replace(0, np.nan))
    return out.where(al != 0, 100.0).where(~((ag == 0) & (al == 0)), 50.0)


def true_range(df: pd.DataFrame) -> pd.Series:
    pc = df["close"].shift(1)
    return pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)


# ---------- 지표 ----------
def cmf(df: pd.DataFrame, n: int = 20) -> pd.Series:
    rng = (df["high"] - df["low"]).replace(0, np.nan)
    mfv = ((df["close"] - df["low"]) - (df["high"] - df["close"])) / rng * df["volume"]
    return mfv.fillna(0).rolling(n).sum() / df["volume"].rolling(n).sum()


def obv(df: pd.DataFrame) -> pd.Series:
    return (np.sign(df["close"].diff()).fillna(0) * df["volume"]).cumsum()


def rvol(df: pd.DataFrame, n: int = 20) -> pd.Series:
    return df["volume"] / df["volume"].shift(1).rolling(n).mean()


def qqe(c: pd.Series, rsi_n: int = 14, sf: int = 5, factor: float = 4.236):
    rm = ema(rsi(c, rsi_n), sf)
    wl = 2 * rsi_n - 1
    dar = ema(ema(rm.diff().abs(), wl), wl) * factor
    n = len(c)
    line = np.full(n, np.nan)
    trend = np.zeros(n, dtype=int)
    lb = sb = np.nan
    t = 1
    r, d = rm.to_numpy(), dar.to_numpy()
    for i in range(1, n):
        if np.isnan(d[i]) or np.isnan(r[i]) or np.isnan(r[i - 1]):
            continue
        pl, ps, pr = lb, sb, r[i - 1]
        nl, ns = r[i] - d[i], r[i] + d[i]
        lb = max(pl, nl) if (pr > pl and r[i] > pl) else nl  # NaN 비교는 False
        sb = min(ps, ns) if (pr < ps and r[i] < ps) else ns
        if r[i] > ps:
            t = 1
        elif r[i] < pl:
            t = -1
        trend[i] = t
        line[i] = lb if t == 1 else sb
    return pd.DataFrame({"rsi_ma": rm, "line": line, "trend": trend}, index=c.index)


def adx(df: pd.DataFrame, n: int = 14) -> pd.DataFrame:
    up = df["high"].diff()
    dn = -df["low"].diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=df.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=df.index)
    tr = true_range(df)
    tr.iloc[0] = np.nan
    atr = rma(tr, n)
    pdi = 100 * rma(pdm, n) / atr
    mdi = 100 * rma(mdm, n) / atr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return pd.DataFrame({"pdi": pdi, "mdi": mdi, "adx": rma(dx.dropna(), n).reindex(df.index)})


def supertrend(df: pd.DataFrame, n: int = 10, mult: float = 3.0) -> pd.DataFrame:
    atr = rma(true_range(df), n).to_numpy()
    h, l, c = df["high"].to_numpy(), df["low"].to_numpy(), df["close"].to_numpy()
    size = len(df)
    line = np.full(size, np.nan)
    direction = np.zeros(size, dtype=int)
    fu = fl = np.nan
    t = 1
    started = False
    for i in range(size):
        if np.isnan(atr[i]):
            continue
        hl = (h[i] + l[i]) / 2
        ub, lb = hl + mult * atr[i], hl - mult * atr[i]
        if not started:
            fu, fl, t, started = ub, lb, (1 if c[i] > hl else -1), True
        else:
            fu = ub if (ub < fu or c[i - 1] > fu) else fu
            fl = lb if (lb > fl or c[i - 1] < fl) else fl
            if t == 1 and c[i] < fl:
                t = -1
            elif t == -1 and c[i] > fu:
                t = 1
        direction[i] = t
        line[i] = fl if t == 1 else fu
    return pd.DataFrame({"line": line, "dir": direction}, index=df.index)


def donchian(df: pd.DataFrame, hi_n: int = 55, lo_n: int = 20) -> pd.DataFrame:
    return pd.DataFrame({
        "hi": df["high"].shift(1).rolling(hi_n).max(),
        "lo": df["low"].shift(1).rolling(lo_n).min(),
    })


# ---------- 매물대 ----------
def volume_profile(df: pd.DataFrame, lookback: int = 120, bins: int = 30) -> dict:
    d = df.iloc[-lookback:]
    lo, hi = d["low"].min(), d["high"].max()
    if hi == lo:
        hi = lo + max(1, lo * .001)
    step = (hi - lo) / bins
    vol = np.zeros(bins)
    for lw, hg, v in zip(d["low"], d["high"], d["volume"]):
        b0 = min(bins - 1, max(0, int((lw - lo) // step)))
        b1 = min(bins - 1, int((hg - lo) // step))
        vol[b0:b1 + 1] += v / (b1 - b0 + 1)
    tot = vol.sum()
    if tot <= 0:
        raise ValueError("거래량이 없습니다.")
    poc = int(vol.argmax())
    a = b = poc
    acc = vol[poc]
    while acc < tot * 0.7 and (a > 0 or b < bins - 1):
        dn = vol[a - 1] if a > 0 else -1
        upv = vol[b + 1] if b < bins - 1 else -1
        if upv >= dn:
            b += 1
            acc += vol[b]
        else:
            a -= 1
            acc += vol[a]
    thr = vol.mean() * 1.3
    clusters, start = [], None
    for i in range(bins + 1):
        on = i < bins and vol[i] >= thr
        if on and start is None:
            start = i
        if not on and start is not None:
            clusters.append({"lo": lo + start * step, "hi": lo + i * step, "share": vol[start:i].sum() / tot})
            start = None
    return {"lo": lo, "hi": hi, "step": step, "vol": vol, "poc": poc, "va": (a, b), "clusters": clusters,
            "poc_range": (lo + poc * step, lo + (poc + 1) * step),
            "va_range": (lo + a * step, lo + (b + 1) * step)}


# ---------- 수급 판정 ----------
def classify_flow(s5: float, s20: float, v5: float, v20: float, thr: float = 0.005):
    a = s20 / v20 if v20 else 0
    b = s5 / v5 if v5 else 0
    p20, n20, p5, n5 = a > thr, a < -thr, b > thr, b < -thr
    if p20 and p5:
        return 1, "순매수 우위"
    if n20 and n5:
        return -1, "순매도 우위"
    if p20:
        return 0, "매수 둔화"
    if n20:
        return 0, "매도 둔화"
    if p5:
        return 0, "순매수 전환"
    if n5:
        return 0, "순매도 전환"
    return 0, "중립"


def flow_stats(df: pd.DataFrame, col: str, name: str) -> dict:
    s = df[col].fillna(0)
    s5, s20, s60 = s.iloc[-5:].sum(), s.iloc[-20:].sum(), s.iloc[-60:].sum()
    v5, v20 = df["volume"].iloc[-5:].sum(), df["volume"].iloc[-20:].sum()
    sig, label = classify_flow(s5, s20, v5, v20)
    return {"name": name, "s5": s5, "s20": s20, "s60": s60, "sig": sig, "label": label, "ratio20": s20 / v20 if v20 else 0}


def flow_summary(comb: dict, r20: float) -> str:
    a = comb["label"]
    if a == "순매수 우위":
        t = ("순매수 우위이며 주가는 아직 크게 오르지 않았습니다. 수급이 주가보다 먼저 움직이는 구간일 수 있습니다."
             if r20 < 0.05 else "순매수 우위이고 주가도 함께 오르는 동행 상승입니다.")
    elif a == "순매도 우위":
        t = ("순매도와 주가 하락이 함께 관찰됩니다."
             if r20 <= -0.05 else "순매도 우위인데 주가는 버티고 있습니다. 괴리가 길어지면 하락 압력이 될 수 있습니다.")
    elif a == "매수 둔화":
        t = "최근 20일은 순매수였지만 최근 5일은 힘이 빠졌습니다. 차익실현 여부를 확인하세요."
    elif a == "매도 둔화":
        t = "최근 20일은 순매도였지만 최근 5일은 매도세가 줄었습니다. 바닥 다지기인지 지켜볼 구간입니다."
    elif a == "순매수 전환":
        t = "20일 누적은 중립이지만 최근 5일 순매수가 붙기 시작했습니다."
    elif a == "순매도 전환":
        t = "20일 누적은 중립이지만 최근 5일 순매도가 나오고 있습니다."
    else:
        t = "뚜렷한 방향이 없습니다."
    c0, c1 = comb.get("corr0"), comb.get("corr1")
    if c0 is not None and not np.isnan(c0):
        lvl = "높음" if abs(c0) >= 0.4 else "보통" if abs(c0) >= 0.2 else "낮음"
        t += f" 최근 60일 기준 수급과 당일 등락률의 상관은 {c0:.2f}로 반영도 {lvl}"
        t += f"이고, 다음날 등락률과의 상관은 {c1:.2f}입니다." if c1 is not None and not np.isnan(c1) else "입니다."
    return t


# ---------- 종합 ----------
def analyze(df: pd.DataFrame) -> dict:
    """df: 날짜 인덱스(오름차순), 열 open/high/low/close/volume, 선택 foreign/inst."""
    if len(df) < 60:
        raise ValueError(f"데이터가 {len(df)}일뿐입니다. 최소 60거래일이 필요합니다.")
    df = validated_flows(df)
    c = df["close"]
    ind = {
        "cmf": cmf(df), "obv": obv(df), "rvol": rvol(df), "qqe": qqe(c),
        "adx": adx(df), "st": supertrend(df), "dc": donchian(df),
    }
    ind["obv_ema"] = ema(ind["obv"], 20)
    prof = volume_profile(df)
    last = df.iloc[-1]
    chg = c.iloc[-1] / c.iloc[-2] - 1
    r20 = c.iloc[-1] / c.iloc[-21] - 1
    vol20 = df["volume"].iloc[-20:].sum()
    obv_chg = (ind["obv"].iloc[-1] - ind["obv"].iloc[-21]) / vol20

    has_f = "foreign" in df and df["foreign"].tail(60).notna().all()
    has_i = "inst" in df and df["inst"].tail(60).notna().all()
    flows = {}
    if has_f:
        flows["foreign"] = flow_stats(df, "foreign", "외국인")
    if has_i:
        flows["inst"] = flow_stats(df, "inst", "기관")
    comb = None
    if len(flows) == 2:
        both = df["foreign"] + df["inst"]
        tmp = df.assign(both=both)
        comb = flow_stats(tmp, "both", "외국인+기관")
        ret = c.pct_change()
        x, y = both.iloc[-60:], ret.iloc[-60:]
        comb["corr0"] = float(x.corr(y))
        comb["corr1"] = float(both.iloc[-60:-1].corr(ret.shift(-1).iloc[-60:-1]))

    L = -1
    st_dir = int(ind["st"]["dir"].iloc[L])
    qq = int(ind["qqe"]["trend"].iloc[L])
    pdi, mdi, ax = ind["adx"]["pdi"].iloc[L], ind["adx"]["mdi"].iloc[L], ind["adx"]["adx"].iloc[L]
    dd = int(np.sign(pdi - mdi)) if np.isfinite(pdi - mdi) else 0
    hi55, lo20 = ind["dc"]["hi"].iloc[L], ind["dc"]["lo"].iloc[L]
    dc = 1 if last["close"] > hi55 else -1 if last["close"] < lo20 else 0
    cm = ind["cmf"].iloc[L]
    cm_s = 1 if cm > 0.05 else -1 if cm < -0.05 else 0
    ob_s = 1 if ind["obv"].iloc[L] > ind["obv_ema"].iloc[L] else -1
    rv = ind["rvol"].iloc[L]
    rv_s = (1 if chg > 0 else -1 if chg < 0 else 0) if rv >= 2 else 0

    sig = {
        "수급": (2.0, comb["sig"] if comb else 0, comb is not None),
        "SuperTrend": (1.5, st_dir, True),
        "ADX/DI": (1.0, dd * (1 if ax >= 20 else 0.5), True),
        "QQE": (1.0, qq, True),
        "55일·20일": (1.0, dc, True),
        "거래량(CMF·OBV·RVOL)": (1.5, (cm_s + ob_s + rv_s) / 3, True),
    }
    used = {k: v for k, v in sig.items() if v[2]}
    score = round(sum(w * s for w, s, _ in used.values()) / sum(w for w, _, _ in used.values()) * 100)
    if score >= 55:
        verdict = ("강한 상승 추세", 1)
    elif score >= 20:
        verdict = ("상승 우위", 1)
    elif score > -20:
        verdict = ("중립 · 횡보", 0)
    elif score > -55:
        verdict = ("하락 우위", -1)
    else:
        verdict = ("강한 하락 · 이탈", -1)

    return {"df": df, "ind": ind, "prof": prof, "flows": flows, "comb": comb, "sig": used, "score": score,
            "verdict": verdict, "chg": chg, "r20": r20, "obv_chg": obv_chg, "cm_s": cm_s, "ob_s": ob_s,
            "rv_s": rv_s, "st_dir": st_dir, "qq": qq, "dd": dd, "dc": dc, "last": last,
            "hi55": hi55, "lo20": lo20, "st_line": ind["st"]["line"].iloc[L], "adx": ax, "pdi": pdi, "mdi": mdi,
            "cmf": cm, "rvol": rv, "rsi_ma": ind["qqe"]["rsi_ma"].iloc[L]}


def zones(res: dict) -> dict:
    cp = res["last"]["close"]
    cl = res["prof"]["clusters"]
    up = sorted([k for k in cl if k["lo"] >= cp], key=lambda k: k["lo"])[:3]
    dn = sorted([k for k in cl if k["hi"] <= cp], key=lambda k: -k["hi"])[:3]
    inside = next((k for k in cl if k["lo"] < cp < k["hi"]), None)
    return {"up": up, "dn": dn, "inside": inside}


def scenarios(res: dict) -> list[tuple[str, str]]:
    cp = res["last"]["close"]
    z = zones(res)
    hi, lo, stl, d = res["hi55"], res["lo20"], res["st_line"], res["st_dir"]
    f = lambda x: f"{x:,.0f}"
    out = []
    t = (f"종가가 55일 고가 {f(hi)}을 넘으면 상승 추세 확장 신호입니다." if hi > cp
         else f"이미 55일 고가 {f(hi)} 위입니다. 이 가격을 지키는지가 핵심입니다.")
    if z["up"]:
        k = z["up"][0]
        t += f" 위쪽 매물대 {f(k['lo'])} ~ {f(k['hi'])}에서 매도 물량이 나올 수 있어, 거래량(RVOL 1.5배 이상)과 함께 넘는지 확인하세요."
    else:
        t += " 위쪽 매물대가 거의 없어 저항이 약한 구간입니다."
    if res["comb"] and res["comb"]["sig"] > 0:
        t += " 외국인·기관 수급이 받쳐주고 있어 신뢰도를 높여 줍니다."
    out.append(("상승 시나리오", t))

    t = (f"SuperTrend {f(stl)} 위에서는 추세 유지로 봅니다." if d > 0
         else f"SuperTrend {f(stl)} 아래에서는 반등해도 저항이 있는 구간입니다.")
    if z["dn"]:
        k = z["dn"][0]
        t += f" 아래쪽 지지 매물대 {f(k['lo'])} ~ {f(k['hi'])}에서 눌림이 멈추는지 보세요."
    pr = res["prof"]["poc_range"]
    t += f" 최다 거래 가격대 {f(pr[0])} ~ {f(pr[1])} 부근은 되돌림 때 자주 반응하는 가격입니다."
    out.append(("유지·조정 시나리오", t))

    t = (f"종가가 SuperTrend {f(stl)} 아래로 내려가면 추세 전환 경고이고, 20일 저가 {f(lo)}까지 깨면 추세가 훼손된 것으로 봅니다."
         if d > 0 else f"종가가 20일 저가 {f(lo)}를 이탈하면 하락이 가속될 수 있습니다.")
    if len(z["dn"]) > 1:
        k = z["dn"][1]
        t += f" 다음 지지 매물대는 {f(k['lo'])} ~ {f(k['hi'])}입니다."
    elif not z["dn"]:
        t += " 아래쪽에 두터운 지지 매물대가 적어 하락 시 속도가 빠를 수 있습니다."
    if res["comb"] and res["comb"]["sig"] < 0:
        t += " 외국인·기관 순매도가 이어지고 있어 주의가 필요합니다."
    out.append(("하락 시나리오", t))
    return out


def sample_data(n: int = 240) -> pd.DataFrame:
    rng = np.random.default_rng(20261212)
    dates = pd.bdate_range(end="2026-12-11", periods=n)
    p, rows = 48000.0, []
    for i in range(n):
        ph = 0 if i < 90 else 1 if i < 190 else 2
        drift = [0.0022, 0.0001, 0.0042][ph]
        noise = [0.026, 0.016, 0.024][ph]
        ret = drift + (rng.random() - 0.5) * noise
        o = p * (1 + (rng.random() - 0.5) * 0.008)
        c = p * (1 + ret)
        h = max(o, c) * (1 + rng.random() * 0.011)
        l = min(o, c) * (1 - rng.random() * 0.011)
        v = 1.1e6 * (0.6 + rng.random() * 0.9) * (1 + abs(ret) * 28) * (1.25 if ph == 2 else 1)
        fb, ib = [0.03, 0.07, 0.09][ph], [0.01, 0.05, 0.04][ph]
        rows.append((round(o / 50) * 50, round(h / 50) * 50, round(l / 50) * 50, round(c / 50) * 50, round(v),
                     round(v * (fb + (rng.random() - 0.5) * 0.16)), round(v * (ib + (rng.random() - 0.5) * 0.14))))
        p = c
    return pd.DataFrame(rows, index=dates, columns=["open", "high", "low", "close", "volume", "foreign", "inst"])


def reversal(df):
    """Provisional rules, not calibrated probabilities. Closed bars only."""
    r = analyze(df)
    i = r['ind']; c = df.close
    ob = (i['obv'] - i['obv_ema']) / df.volume.rolling(20).sum().replace(0,np.nan)
    q = i['qqe'].rsi_ma; cm = i['cmf']; di = i['adx'].pdi-i['adx'].mdi
    fast = supertrend(df,14,2); slow = supertrend(df,34,2)
    checks = {'CMF 5일 개선': cm.iloc[-1]>cm.iloc[-6], 'OBV OSC 5일 개선': ob.iloc[-1]>ob.iloc[-6], 'QQE 3일 개선': q.iloc[-1]>q.iloc[-4], 'DI 격차 개선': di.iloc[-1]>di.iloc[-6], '최근 저점 유지': df.low.tail(5).min()>=df.low.iloc[-10:-5].min(), '10일 평균 회복': c.iloc[-1]>c.rolling(10).mean().iloc[-1]}
    score = round(100*sum(checks.values())/len(checks))
    risk = c.iloc[-1]<r['lo20']; extended = c.iloc[-1]>c.rolling(20).mean().iloc[-1]*1.15
    if risk: grade='D'
    elif extended: grade='과열'
    elif fast.dir.iloc[-1]==1 and slow.dir.iloc[-1]==1 and di.iloc[-1]>0 and q.iloc[-1]>50 and score>=67: grade='A'
    elif all(checks[k] for k in ['CMF 5일 개선','OBV OSC 5일 개선','QQE 3일 개선','최근 저점 유지']) and score>=83: grade='A+'
    elif score>=50: grade='B'
    elif r['score']<=-55: grade='D'
    else: grade='C'
    return dict(grade=grade,score=score,checks=checks,fast=fast,slow=slow,ob=ob,invalid=r['lo20'],trigger=df.high.shift(1).rolling(10).max().iloc[-1])


def weekly(df):
    w=df.resample('W-FRI').agg({'open':'first','high':'max','low':'min','close':'last','volume':'sum'}).dropna()
    if df.index[-1].weekday()!=4: w=w.iloc[:-1]
    if len(w)<60: return None
    return reversal(w)


def screen_details(df):
    df=validated_flows(df)
    c,v=df.close,df.volume
    de=lambda n: 2*ema(c,n)-ema(ema(c,n),n)
    cross=lambda a,b: bool(a.iloc[-1]>b.iloc[-1] and a.iloc[-2]<=b.iloc[-2])
    rise=lambda s: bool((s.diff().tail(2)>0).all())
    amt=df.get('amount',pd.Series(np.nan,index=df.index))
    def amount(n,limit):
        x=amt.tail(n); return bool(x.mean()>=limit) if len(x)==n and x.notna().all() else None
    def flow(col,n):
        x=df.get(col,pd.Series(np.nan,index=df.index)).tail(10); return bool((x>=1).sum()>=n) if len(x)==10 and x.notna().all() else None
    def combine(*x): return False if False in x else None if None in x else True
    o=obv(df); a=adx(df); up=rise(o); du=rise(de(5)); vol=(v/v.rolling(3).mean()-1).tail(3)
    # provisional interpretation of KB period volume surge
    surge=bool(vol.between(.3,.8).any())
    high=c.rolling(252,min_periods=252).max(); annual=bool((c.tail(60)>=high.tail(60)).any()) if len(c)>=311 else None
    return {'A':{'거래량 급증 (잠정)':surge,'OBV 2일 상승':up,'DEMA5 2일 상승':du,'외국인 10일 중 3일 순매수':flow('foreign',3),'기관 10일 중 2일 순매수':flow('inst',2),'20일 평균 거래대금 100억 이상':amount(20,1e10)}, 'B':{'DEMA5/20 상향 교차':cross(de(5),de(20)),'거래량 SMA5/20 상향 교차':cross(v.rolling(5).mean(),v.rolling(20).mean()),'거래대금 300억 이상':amount(1,3e10)}, 'C':{'OBV SMA5/20 상향 교차':cross(o.rolling(5).mean(),o.rolling(20).mean()),'거래대금 300억 이상':amount(1,3e10),'60일 내 연중 신고가 (잠정)':annual}, 'D':{'거래대금 300억 이상':amount(1,3e10),'OBV 2일 상승':up,'DEMA5 2일 상승':du}, 'E':{'OBV 2일 상승':up,'DEMA5 2일 상승':du,'거래대금 100억 이상':amount(1,1e10),'+DI > -DI':bool(a.pdi.iloc[-1]>a.mdi.iloc[-1]),'20일 종가 변동폭 20% 이하':bool(c.tail(20).max()/c.tail(20).min()<=1.2),'종가 > SMA20':bool(c.iloc[-1]>c.rolling(20).mean().iloc[-1])}}

def screens(df):
    return {k: False if False in v.values() else None if None in v.values() else True for k,v in screen_details(df).items()}

def flow_quality(df):
    issues={}
    for col in ('foreign','inst'):
        if col not in df: continue
        x=df[col]; v=df.volume
        bad=x.notna() & v.notna() & (x.abs()>v)
        issues[col]=int(bad.tail(60).sum())
    return issues

def validated_flows(df):
    out=df.copy()
    for col in ('foreign','inst'):
        if col in out:
            out[col]=out[col].where(out[col].abs()<=out.volume)
    return out



def position(df,buy):
    r=analyze(df); cp=float(df.close.iloc[-1]); z=zones(r)
    support=[float(r['lo20'])]+[k['hi'] for k in z['dn']]
    if r['st_dir']>0: support.append(r['st_line'])
    support=[x for x in support if 0<x<cp]
    stop=max(support) if support else None
    targets=[r['hi55']]+[k['lo'] for k in z['up']]; targets=[x for x in targets if x>cp]
    target=min(targets) if targets else None
    rr=(target-cp)/(cp-stop) if target and stop else None
    verdict='손절·축소 검토: 이전 20봉 저가 이탈' if cp<r['lo20'] else '보유 유지 검토' if r['score']>=20 else '비중 축소 검토' if r['score']<=-55 else '관망 및 지지 확인'
    return dict(return_pct=(cp/buy-1)*100,stop=stop,target=target,rr=rr,verdict=verdict,poc=r['prof']['poc_range'],buy_vs_poc=(buy/np.mean(r['prof']['poc_range'])-1)*100)
