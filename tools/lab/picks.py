# 자동 모의매매용 '추세 강세' 후보를 서버(Actions)에서 계산 — PC 레이더가 멈춰도 동작하게(12/9 회장님 승인). 국내(네이버)·미국(Yahoo) 일봉.
# 기준(근사): 종가 > 20일선 > 60일선, 20일 수익 > 0, 20일 평균 거래대금(국내 50억원·미국 1억달러) 이상. 20일 수익 순 상위 20개.
# PC 레이더 점수(수급·뉴스 포함)와 다를 수 있음. 참고용·수익 보장 없음.
import json, time, sys, datetime as dt, urllib.request, urllib.parse, concurrent.futures as cf
H = {"User-Agent": "Mozilla/5.0", "Referer": "https://m.stock.naver.com/"}
now = dt.datetime.utcnow() + dt.timedelta(hours=9)
S, E = (now - dt.timedelta(days=200)).strftime("%Y%m%d0000"), now.strftime("%Y%m%d2359")
def get(url):
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            time.sleep(1.5 * (k + 1))
    return None
def kr(c):
    j = get(f"https://api.stock.naver.com/chart/domestic/item/{c}/day?startDateTime={S}&endDateTime={E}")
    b = [(x.get("localDate"), float(x.get("closePrice") or 0), float(x.get("accumulatedTradingVolume") or 0)) for x in (j or [])]
    return [(f"{d[:4]}-{d[4:6]}-{d[6:8]}", c_, v) for d, c_, v in b if d and len(d) == 8]
def us(c):
    j = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(c.replace('.', '-'))}?range=6mo&interval=1d")
    try:
        r = j["chart"]["result"][0]; q = r["indicators"]["quote"][0]
        return [(dt.datetime.utcfromtimestamp(t).strftime("%Y-%m-%d"), float(cl or 0), float(v or 0)) for t, cl, v in zip(r["timestamp"], q["close"], q["volume"])]
    except Exception:
        return []
def run(m, fetch, liq, minn, out):
    rows = json.load(open(f"data/{m}/index.json", encoding="utf-8"))["rows"]
    def one(r):
        b = [x for x in fetch(r[0]) if x[1] > 0]; time.sleep(0.15)
        if len(b) < 61: return None
        cl = [x[1] for x in b]
        return (b[-1][0], r, cl, sum(cl[-20:]) / 20, sum(cl[-60:]) / 60, cl[-1] / cl[-21] - 1, sum(x[1] * x[2] for x in b[-20:]) / 20)
    got = [x for x in cf.ThreadPoolExecutor(6).map(one, rows) if x]
    print(m, "수집", len(got), "/", len(rows))
    if len(got) < minn: print(m, "수집이 너무 적어 올리지 않음"); return False
    pick = sorted([x for x in got if x[2][-1] > x[3] > x[4] and x[5] > 0 and x[6] >= liq], key=lambda x: -x[5])
    rs = [[r[0], r[1], round(r20 * 100, 1), "추세 강세", cl[-1], round((cl[-1] / cl[-2] - 1) * 100, 2),
           f"서버 계산: 정배열·20일 +{r20*100:.1f}%", None, round(tv), r[9] if len(r) > 9 else m] for _, r, cl, _, _, r20, tv in pick[:20]]
    json.dump({"asof": max(x[0] for x in got), "src": "서버 근사 계산(PC 레이더 아님)", "rows": rs}, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    print(m, "기준일", max(x[0] for x in got), "후보", len(pick), "상위", [x[1] for x in rs[:5]]); return True
ok = [run("KR", kr, 5e9, 800, "static/auto_picks_kr.json"), run("US", us, 1e8, 350, "static/auto_picks_us.json")]
if not any(ok): sys.exit("국내·미국 모두 실패")
