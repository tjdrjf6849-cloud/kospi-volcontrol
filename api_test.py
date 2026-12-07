import datetime as dt
import os
import requests

KEY = os.environ.get("DATA_GO_KR_KEY", "")
out = [f"run at {dt.datetime.utcnow()} UTC", f"key_len={len(KEY)}", ""]


def mask(s):
    return s.replace(KEY, "***") if KEY else s


def call(label, url, extra):
    params = {"serviceKey": KEY, "numOfRows": "3", "pageNo": "1", "resultType": "json"}
    params.update(extra)
    try:
        r = requests.get(url, params=params, timeout=40)
        body = mask(r.text.strip().replace("\n", " "))
        out.append(f"[{label}] status={r.status_code} len={len(r.text)}")
        out.append(f"   url: {mask(url)}")
        out.append(f"   head: {body[:500]}")
    except Exception as e:
        out.append(f"[{label}] ERROR {type(e).__name__}: {mask(str(e))[:300]}")


today = dt.date.today()
days = [(today - dt.timedelta(days=i)).strftime("%Y%m%d") for i in range(1, 6)]

cands = []
for base in [
    "https://apis.data.go.kr/1160100/GetStockSecuritiesInfoService_V2",
    "https://apis.data.go.kr/1160100/service/GetStockSecuritiesInfoService_V2",
]:
    for op in ["getStockPriceInfo", "getStockPriceInfoV2", "getStockPrice",
               "getStockSecuritiesPriceInfo", "getStockPriceInfo_V2"]:
        cands.append(f"{base}/{op}")
for u in cands:
    call("stock price", u, {"basDt": days[0]})

credit_urls = [
    "https://apis.data.go.kr/1160100/service/GetKofiaStatisticsInfoService/getGrantingOfCreditBalanceInfo",
    "https://apis.data.go.kr/1160100/GetKofiaStatisticsInfoService/getGrantingOfCreditBalanceInfo",
]
for u in credit_urls:
    call("credit balance", u, {"beginBasDt": days[4], "endBasDt": days[0]})

open("api_test_result.txt", "w", encoding="utf-8").write("\n".join(out))
print("\n".join(out))
