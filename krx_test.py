import datetime as dt
import requests

URL = "https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd"
HEAD = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
    "Referer": "https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201",
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
}

today = dt.date.today()
d_end = (today - dt.timedelta(days=1)).strftime("%Y%m%d")
d_start = (today - dt.timedelta(days=40)).strftime("%Y%m%d")

TESTS = {
    "KOSPI index": {"bld": "dbms/MDC/STAT/standard/MDCSTAT00301",
                    "indIdx": "1", "indIdx2": "001",
                    "strtDd": d_start, "endDd": d_end, "share": "1", "money": "1"},
    "all stocks price": {"bld": "dbms/MDC/STAT/standard/MDCSTAT01501",
                         "mktId": "ALL", "trdDd": d_end, "share": "1", "money": "1"},
    "PER/PBR": {"bld": "dbms/MDC/STAT/standard/MDCSTAT03501",
                "searchType": "1", "mktId": "ALL", "trdDd": d_end},
    "investor daily": {"bld": "dbms/MDC/STAT/standard/MDCSTAT02203",
                       "locale": "ko_KR", "inqTpCd": "1", "trdVolVal": "2", "askBid": "3",
                       "mktId": "STK", "strtDd": d_start, "endDd": d_end,
                       "share": "1", "money": "1"},
}

out = [f"run at {dt.datetime.utcnow()} UTC", f"range {d_start}-{d_end}", ""]

for name, data in TESTS.items():
    try:
        r = requests.post(URL, data=data, headers=HEAD, timeout=30)
        body = r.text.strip().replace("\n", " ")
        out.append(f"[{name}] status={r.status_code} len={len(r.text)}")
        out.append(f"   head: {body[:200]}")
    except Exception as e:
        out.append(f"[{name}] ERROR {type(e).__name__}: {e}")

for name, url in {
    "KRX main page": "https://data.krx.co.kr/contents/MDC/MAIN/main/index.cmd",
    "KOFIA freesis": "https://freesis.kofia.or.kr/",
}.items():
    try:
        r = requests.get(url, headers=HEAD, timeout=30)
        out.append(f"[{name}] status={r.status_code} len={len(r.text)}")
    except Exception as e:
        out.append(f"[{name}] ERROR {type(e).__name__}: {e}")

open("krx_test_result.txt", "w", encoding="utf-8").write("\n".join(out))
print("\n".join(out))
