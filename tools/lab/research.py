# 자동매매 연구소(12/22 회장님 지시): 지수 장기 일봉(가능한 최대 기간)을 모아 매매 규칙을 검증한다. 시세 조회·계산만, 주문 없음.
# 규칙 = 신호가 켜진 날만 지수를 보유하고 아니면 현금. 신호는 전일 종가 기준(미래 정보 금지), 전환마다 비용 0.2% 차감.
# 학습 구간(앞 60%)과 검증 구간(뒤 40%)을 나눠 둘 다 '그냥 들고 있기'보다 위험 대비 수익이 좋을 때만 통과로 본다.
# 결과는 참고용이며 수익을 보장하지 않는다. 과거 성적은 미래를 보장하지 않는다.
import json, math, time, sys, datetime as dt, urllib.request, urllib.parse, os
SYMS = [("^KS11", "코스피", "KR"), ("^KQ11", "코스닥", "KR"), ("^GSPC", "S&P500", "US"), ("^IXIC", "나스닥", "US"), ("^DJI", "다우", "US"), ("^N225", "닛케이225", "JP")]
COST = 0.002
H = {"User-Agent": "Mozilla/5.0"}
def get(sym):
    u = "https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(sym) + f"?period1=-1262304000&period2={int(time.time())+86400}&interval=1d&events=history"
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=40) as r: return json.loads(r.read().decode())
        except Exception as e: time.sleep(2 * (k + 1)); err = e
    print("실패", sym, err); return None
def load(sym):
    j = get(sym)
    try:
        r = j["chart"]["result"][0]; q = r["indicators"]["quote"][0]["close"]
        out = [(dt.datetime.utcfromtimestamp(t + 9 * 3600 if sym in ("^KS11", "^KQ11", "^N225") else t).strftime("%Y-%m-%d"), c) for t, c in zip(r["timestamp"], q) if c and c > 0]
        d = {}
        for a, b in out: d[a] = b
        return sorted(d.items())
    except Exception as e: print("파싱 실패", sym, e); return None
def sma(c, n):
    o = [None] * len(c); s = 0
    for i, x in enumerate(c):
        s += x
        if i >= n: s -= c[i - n]
        if i >= n - 1: o[i] = s / n
    return o
def ret(c, n): return [None if i < n else c[i] / c[i - n] - 1 for i in range(len(c))]
def vol(c, n=20):
    r = [0] + [c[i] / c[i - 1] - 1 for i in range(1, len(c))]; o = [None] * len(c)
    for i in range(n, len(c)):
        w = r[i - n + 1:i + 1]; m = sum(w) / n; o[i] = math.sqrt(sum((x - m) ** 2 for x in w) / n)
    return o
def rules(c):
    s200, s100, s50, s20 = sma(c, 200), sma(c, 100), sma(c, 50), sma(c, 20)
    m12, m6, r5, v = ret(c, 252), ret(c, 126), ret(c, 5), vol(c)
    vs = sorted(x for x in v if x is not None); vmed = vs[len(vs) // 2] if vs else 0
    R = {}
    R["200일선 위"] = [None if s200[i] is None else 1.0 if c[i] > s200[i] else 0.0 for i in range(len(c))]
    R["100일선 위"] = [None if s100[i] is None else 1.0 if c[i] > s100[i] else 0.0 for i in range(len(c))]
    R["50일선 위"] = [None if s50[i] is None else 1.0 if c[i] > s50[i] else 0.0 for i in range(len(c))]
    R["50·200 골든크로스"] = [None if s200[i] is None else 1.0 if s50[i] > s200[i] else 0.0 for i in range(len(c))]
    R["12개월 모멘텀 양수"] = [None if m12[i] is None else 1.0 if m12[i] > 0 else 0.0 for i in range(len(c))]
    R["6개월 모멘텀 양수"] = [None if m6[i] is None else 1.0 if m6[i] > 0 else 0.0 for i in range(len(c))]
    R["변동성 낮을 때만"] = [None if v[i] is None else 1.0 if v[i] < vmed else 0.0 for i in range(len(c))]
    R["200일선 위 + 변동성 낮음"] = [None if (s200[i] is None or v[i] is None) else 1.0 if (c[i] > s200[i] and v[i] < vmed * 1.3) else 0.0 for i in range(len(c))]
    R["50% 보유(고정)"] = [0.5] * len(c)
    dip = [None] * len(c); hold = 0
    for i in range(len(c)):  # 5일 -5% 이상 급락하면 20일 보유, 아니면 현금
        if r5[i] is None: continue
        if r5[i] < -0.05: hold = 20
        dip[i] = 1.0 if hold > 0 else 0.0; hold = max(0, hold - 1)
    R["급락 후 반등 매수(20일)"] = dip
    R["20일선 위(단기)"] = [None if s20[i] is None else 1.0 if c[i] > s20[i] else 0.0 for i in range(len(c))]
    return R
def run(dates, c, sig, a, b):
    eq = 1.0; pos = 0.0; curve = []; trades = 0; mdd = 0; peak = 1.0; rs = []
    for i in range(max(a, 1), b):
        if sig[i - 1] is None: continue
        p = sig[i - 1]
        cost = abs(p - pos) * COST if p != pos else 0
        if p != pos: trades += 1
        r = (c[i] / c[i - 1] - 1) * p - cost; pos = p
        eq *= 1 + r; rs.append(r); peak = max(peak, eq); mdd = min(mdd, eq / peak - 1)
        curve.append((dates[i], eq))
    if len(rs) < 250: return None
    yrs = len(rs) / 252; m = sum(rs) / len(rs); sd = math.sqrt(sum((x - m) ** 2 for x in rs) / len(rs)) or 1e-9
    return {"cagr": round((eq ** (1 / yrs) - 1) * 100, 2), "mdd": round(mdd * 100, 1), "sharpe": round(m / sd * math.sqrt(252), 2), "trades_yr": round(trades / yrs, 1), "years": round(yrs, 1), "start": curve[0][0], "end": curve[-1][0], "curve": curve}
def main():
    os.makedirs("static/longhist", exist_ok=True); out = {"made": dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"), "cost": COST, "idx": []}
    for sym, nm, mk in SYMS:
        d = load(sym)
        print(nm, "수집 행", len(d or []), (d or [("-",0)])[0][0])
        if not d or len(d) < 2000: print("건너뜀", nm); continue
        dates = [x[0] for x in d]; c = [x[1] for x in d]; n = len(c); cut = int(n * 0.6)
        json.dump([[x[0].replace("-", "")[2:], round(x[1], 2)] for x in d], open(f"static/longhist/{sym.strip('^')}.json", "w"), separators=(",", ":"))
        hold = [1.0] * n; R = rules(c); R = {"그냥 들고 있기": hold, **R}
        rows = []
        for k, sg in R.items():
            f = run(dates, c, sg, 1, n); i1 = run(dates, c, sg, 1, cut); o1 = run(dates, c, sg, cut, n)
            if not (f and i1 and o1): continue
            rows.append({"rule": k, "full": {x: f[x] for x in ("cagr", "mdd", "sharpe", "trades_yr")}, "ins": {x: i1[x] for x in ("cagr", "mdd", "sharpe")}, "oos": {x: o1[x] for x in ("cagr", "mdd", "sharpe")}, "now": sg[-1]})
            rows[-1]["_f"] = f
        h = rows[0]
        for r in rows:
            r["pass"] = bool(r["rule"] != "그냥 들고 있기" and r["ins"]["sharpe"] > h["ins"]["sharpe"] and r["oos"]["sharpe"] > h["oos"]["sharpe"])
        best = max((r for r in rows if r["pass"]), key=lambda r: r["oos"]["sharpe"], default=None)
        pick = best or h
        def mo(cv): return [[a[2:7].replace("-", ""), round(b, 3)] for a, b in cv[::21]]
        out["idx"].append({"sym": sym, "name": nm, "mk": mk, "start": dates[0], "end": dates[-1], "n": n, "last": round(c[-1], 2), "split": dates[cut], "rows": [{k: v for k, v in r.items() if k != "_f"} for r in rows],
                           "best": best["rule"] if best else None, "verdict": ("검증 통과 규칙 있음: " + best["rule"]) if best else "검증을 통과한 규칙 없음 → 지수 보유가 기준",
                           "curve_hold": mo(h["_f"]["curve"]), "curve_pick": mo(pick["_f"]["curve"]), "pick": pick["rule"],
                           "decade": [{"y": y, "ret": round((c[max(i for i in range(n) if dates[i][:4] <= str(y + 9))] / c[min(i for i in range(n) if dates[i][:4] >= str(y))] - 1) * 100, 1)} for y in range(int(dates[0][:4]) // 10 * 10, int(dates[-1][:4]) + 1, 10) if any(x[:4] >= str(y) for x in dates)]})
        print(nm, dates[0], dates[-1], n, "→", out["idx"][-1]["verdict"])
    if not out["idx"]: sys.exit("수집 실패")
    json.dump(out, open("static/research.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    for x in out["idx"]:
        print("==", x["name"], x["start"], "~", x["end"], x["verdict"])
        for r in x["rows"]: print(f'  {r["rule"]:<20} 전체 {r["full"]["cagr"]:>6}% 낙폭 {r["full"]["mdd"]:>6}% | 학습 샤프 {r["ins"]["sharpe"]:>5} 검증 샤프 {r["oos"]["sharpe"]:>5} 검증 연 {r["oos"]["cagr"]:>6}% {"통과" if r["pass"] else ""}')
main()
