"""DART + 공공데이터포털로 저평가 후보의 대주주, 재무(유동자산 등), 시가총액, PBR을 수집."""
import datetime as dt
import io
import json
import os
import time
import zipfile
import xml.etree.ElementTree as ET

import pandas as pd
import requests

DART = os.environ["DART_API_KEY"]
GOKR = os.environ.get("DATA_GO_KR_KEY", "")
CODES = open("codes.txt").read().strip().split(",")
os.makedirs("data", exist_ok=True)
log = []


def say(*a):
    s = " ".join(str(x) for x in a).replace(DART, "***")
    if GOKR:
        s = s.replace(GOKR, "***")
    print(s)
    log.append(s)


def get(url, params, tries=3):
    for i in range(tries):
        try:
            r = requests.get(url, params=params, timeout=60)
            if r.status_code == 200:
                return r
            say("HTTP", r.status_code, url, r.text[:150])
        except Exception as e:
            say("ERR", type(e).__name__, str(e)[:150])
        time.sleep(2 * (i + 1))
    return None


# 1) 종목코드 -> DART 고유번호
r = get("https://opendart.fss.or.kr/api/corpCode.xml", {"crtfc_key": DART})
z = zipfile.ZipFile(io.BytesIO(r.content))
root = ET.fromstring(z.read(z.namelist()[0]))
cmap = {}
for el in root.iter("list"):
    sc = (el.findtext("stock_code") or "").strip()
    if sc:
        cmap[sc] = el.findtext("corp_code")
say("corp codes", len(cmap))

# 2) 가장 최근 정기보고서 순서: 올해 3분기 -> 반기 -> 1분기 -> 작년 사업
y = dt.date.today().year
REPORTS = [(y, "11014"), (y, "11012"), (y, "11013"), (y - 1, "11011")]
ACC = ["유동자산", "비유동자산", "자산총계", "유동부채", "부채총계", "자본총계", "매출액", "영업이익", "당기순이익"]


def num(s):
    try:
        return float(str(s).replace(",", ""))
    except Exception:
        return None


rows = []
for i, code in enumerate(CODES):
    cc = cmap.get(code)
    row = {"code": code, "corp_code": cc}
    if not cc:
        rows.append(row)
        continue
    # 최대주주 현황
    for yr, rc in REPORTS:
        rr = get("https://opendart.fss.or.kr/api/hyslrSttus.json",
                 {"crtfc_key": DART, "corp_code": cc, "bsns_year": yr, "reprt_code": rc})
        js = rr.json() if rr else {}
        if js.get("status") == "000" and js.get("list"):
            L = js["list"]
            tot = [x for x in L if (x.get("nm") or "").strip() in ("계", "합계")]
            people = [x for x in L if (x.get("nm") or "").strip() not in ("계", "합계")]
            main = next((x for x in people if "본인" in (x.get("relate") or "")), people[0] if people else {})
            row.update(holder=main.get("nm"), holder_pct=num(main.get("trmend_posesn_stock_qota_rt")),
                       group_pct=num(tot[0].get("trmend_posesn_stock_qota_rt")) if tot else None,
                       holder_report=f"{yr}-{rc}")
            break
    # 주요 재무
    for yr, rc in REPORTS:
        rr = get("https://opendart.fss.or.kr/api/fnlttSinglAcnt.json",
                 {"crtfc_key": DART, "corp_code": cc, "bsns_year": yr, "reprt_code": rc})
        js = rr.json() if rr else {}
        if js.get("status") == "000" and js.get("list"):
            L = js["list"]
            fs = "CFS" if any(x.get("fs_div") == "CFS" for x in L) else "OFS"
            for x in L:
                if x.get("fs_div") == fs and x.get("account_nm") in ACC and x.get("account_nm") not in row:
                    row[x["account_nm"]] = num(x.get("thstrm_amount"))
            row.update(fs_div=fs, fin_report=f"{yr}-{rc}")
            break
    rows.append(row)
    if i % 25 == 0:
        say(i, code, row.get("holder"), row.get("group_pct"), row.get("유동자산"))
    time.sleep(0.15)

df = pd.DataFrame(rows)

# 3) 최근 거래일 시가총액 (공공데이터포털)
mcap = {}
if GOKR:
    url = "https://apis.data.go.kr/1160100/GetStockSecuritiesInfoService_V2/getStockPriceInfo_V2"
    for k in range(1, 8):
        d = (dt.date.today() - dt.timedelta(days=k)).strftime("%Y%m%d")
        page, got = 1, []
        while True:
            rr = get(url, {"serviceKey": GOKR, "resultType": "json", "basDt": d, "numOfRows": 1000, "pageNo": page})
            if not rr:
                break
            b = rr.json()["response"]["body"]
            it = (b.get("items") or {}).get("item", [])
            it = [it] if isinstance(it, dict) else it
            got += it
            if len(got) >= int(b.get("totalCount", 0)) or not it:
                break
            page += 1
        if got:
            for x in got:
                mcap[x["srtnCd"]] = num(x.get("mrktTotAmt"))
            say("mcap date", d, len(mcap))
            df["mcap_date"] = d
            break
df["mcap"] = df.code.map(mcap)
df["PBR_calc"] = df.mcap / df["자본총계"]
df["유동자산/시총"] = df["유동자산"] / df.mcap
df["유동비율"] = df["유동자산"] / df["유동부채"]
df["순현금성(유동자산-부채총계)/시총"] = (df["유동자산"] - df["부채총계"]) / df.mcap
df.to_csv("data/dart.csv", index=False, encoding="utf-8-sig")
open("data/dart_log.txt", "w", encoding="utf-8").write("\n".join(log))
say("done", len(df), "with holder", df.holder.notna().sum(), "with fin", df["유동자산"].notna().sum())
