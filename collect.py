import datetime as dt
import os
import time

import pandas as pd
import requests

KEY = os.environ["DATA_GO_KR_KEY"]
BASE = "https://apis.data.go.kr/1160100"
STOCK = f"{BASE}/GetStockSecuritiesInfoService_V2/getStockPriceInfo_V2"
CREDIT = f"{BASE}/service/GetKofiaStatisticsInfoService/getGrantingOfCreditBalanceInfo"
LOOKBACK = int(os.environ.get("LOOKBACK", "7"))
MAX_CALLS = int(os.environ.get("MAX_CALLS", "1500"))
MAX_SEC = int(os.environ.get("MAX_SEC", "3000"))

os.makedirs("data/prices", exist_ok=True)
calls = 0
t0 = time.time()


def get(url, params, tries=4):
    global calls
    p = {"serviceKey": KEY, "resultType": "json"}
    p.update(params)
    for i in range(tries):
        calls += 1
        try:
            r = requests.get(url, params=p, timeout=90)
            if r.status_code == 200:
                return r.json()
            print("HTTP", r.status_code, r.text[:200].replace(KEY, "***"))
        except Exception as e:
            print("ERR", type(e).__name__, str(e).replace(KEY, "***")[:150])
        time.sleep(3 * (i + 1))
    return None


def parse(js):
    body = js["response"]["body"]
    total = int(body.get("totalCount", 0))
    it = body.get("items") or {}
    item = it.get("item", []) if isinstance(it, dict) else []
    if isinstance(item, dict):
        item = [item]
    return total, item


def fetch_day(s):
    rows, page = [], 1
    while True:
        js = get(STOCK, {"basDt": s, "numOfRows": 1000, "pageNo": page})
        if js is None:
            return None
        try:
            total, item = parse(js)
        except Exception:
            print("parse error", s, str(js)[:200])
            return None
        rows += item
        if len(rows) >= total or not item:
            break
        page += 1
    return rows


skip_file = "data/skipped.txt"
skip = set(open(skip_file).read().split()) if os.path.exists(skip_file) else set()
today = dt.date.today()
saved = 0

for k in range(1, LOOKBACK + 1):
    d = today - dt.timedelta(days=k)
    if d.weekday() >= 5:
        continue
    s = d.strftime("%Y%m%d")
    f = f"data/prices/{s}.csv"
    if os.path.exists(f) or s in skip:
        continue
    if calls >= MAX_CALLS or time.time() - t0 > MAX_SEC:
        print("budget reached, stop. rerun to continue")
        break
    rows = fetch_day(s)
    if rows is None:
        print("fail", s)
        continue
    if not rows:
        if k > 3:  # 최근 3일 이내는 아직 미게시일 수 있어 휴장 기록하지 않음
            skip.add(s)
            print("holiday", s)
        else:
            print("no data yet", s)
        continue
    keep = ["srtnCd", "itmsNm", "mrktCtg", "clpr", "hipr", "lopr", "fltRt", "trqu"]
    df = pd.DataFrame(rows).reindex(columns=keep)
    df.to_csv(f, index=False)
    saved += 1
    print("saved", s, len(df), "rows")
    if saved == 1:
        print("sample:", rows[0])

open(skip_file, "w").write("\n".join(sorted(skip)))

# 신용공여잔고 (한 번에 최근 400일)
b = (today - dt.timedelta(days=400)).strftime("%Y%m%d")
e = today.strftime("%Y%m%d")
js = get(CREDIT, {"beginBasDt": b, "endBasDt": e, "numOfRows": 1000, "pageNo": 1})
if js:
    try:
        total, item = parse(js)
        new = pd.DataFrame(item)
        old = pd.read_csv("data/credit.csv", dtype=str) if os.path.exists("data/credit.csv") else pd.DataFrame()
        allc = pd.concat([old, new.astype(str)], ignore_index=True)
        allc = allc.drop_duplicates("basDt", keep="last").sort_values("basDt")
        allc.to_csv("data/credit.csv", index=False)
        print("credit rows", len(allc), "last", allc.basDt.iloc[-1])
    except Exception as ex:
        print("credit parse error", ex, str(js)[:200])

print("calls", calls, "elapsed", int(time.time() - t0), "sec")
