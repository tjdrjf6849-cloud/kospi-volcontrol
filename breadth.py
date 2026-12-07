import glob
import os

import numpy as np
import pandas as pd

fs = sorted(glob.glob("data/prices/*.csv"))
if not fs:
    raise SystemExit("no price data")

parts = []
for f in fs:
    d = pd.read_csv(f, dtype={"srtnCd": str})
    d["date"] = pd.to_datetime(os.path.basename(f)[:8])
    parts.append(d)
df = pd.concat(parts, ignore_index=True)
df = df[df.mrktCtg.isin(["KOSPI", "KOSDAQ"])].copy()
df["clpr"] = pd.to_numeric(df.clpr, errors="coerce")
df["fltRt"] = pd.to_numeric(df.fltRt, errors="coerce")
df["trqu"] = pd.to_numeric(df.trqu, errors="coerce").fillna(0)
df["spac"] = df.itmsNm.astype(str).str.contains("스팩")

# 거래정지(거래량 0)와 스팩은 시장폭 계산에서 제외
act_df = df[(df.trqu > 0) & (~df.spac)]

close = df.pivot_table(index="date", columns="srtnCd", values="clpr", aggfunc="last").sort_index()
act = act_df.pivot_table(index="date", columns="srtnCd", values="trqu", aggfunc="last").reindex(close.index).notna()
mk = df.sort_values("date").groupby("srtnCd").mrktCtg.last()
names = df.sort_values("date").groupby("srtnCd").itmsNm.last()

res = []
hl = {}
for mkt in ["KOSPI", "KOSDAQ"]:
    codes = [c for c in mk[mk == mkt].index if c in close.columns]
    c = close[codes]
    a = act.reindex(columns=codes, fill_value=False)
    sub = act_df[act_df.mrktCtg == mkt]
    g = sub.groupby("date").fltRt
    out = pd.DataFrame({
        "adv": g.apply(lambda x: int((x > 0).sum())),
        "dec": g.apply(lambda x: int((x < 0).sum())),
        "unch": g.apply(lambda x: int((x == 0).sum())),
    })
    for w, name in [(250, "52w"), (60, "3m")]:
        hi = c.rolling(w, min_periods=w).max()
        lo = c.rolling(w, min_periods=w).min()
        nh = (c >= hi) & hi.notna() & a
        nl = (c <= lo) & lo.notna() & a
        out[f"new_high_{name}"] = nh.sum(axis=1)
        out[f"new_low_{name}"] = nl.sum(axis=1)
        ok = hi.notna().any(axis=1)
        for col in (f"new_high_{name}", f"new_low_{name}"):
            out.loc[~ok.reindex(out.index).fillna(False), col] = np.nan
        if w == 250:
            hl[(mkt, "high")] = nh.iloc[-1]
            hl[(mkt, "low")] = nl.iloc[-1]
    out["market"] = mkt
    out.index.name = "date"
    res.append(out.reset_index())

br = pd.concat(res, ignore_index=True)
br.to_csv("data/breadth.csv", index=False)

lines = []
ks = pd.read_csv("KS11.csv", parse_dates=["Date"]).set_index("Date")["Close"]
last = ks.index[-1]
lines.append(f"KOSPI {last.date()} close {ks.iloc[-1]:.2f}")
for n in (3, 6, 9, 12):
    ref = ks[: last - pd.DateOffset(months=n)]
    if len(ref):
        lines.append(f"  {n}M return {ks.iloc[-1] / ref.iloc[-1] - 1:+.1%}")

lines.append("")
for mkt in ["KOSPI", "KOSDAQ"]:
    r = br[br.market == mkt].iloc[-1]
    lines.append(f"[{mkt} breadth {r['date'].date()}] adv {r['adv']} / dec {r['dec']} / unch {r['unch']}")
    lines.append(f"   52w high {r['new_high_52w']} low {r['new_low_52w']} | 3m high {r['new_high_3m']} low {r['new_low_3m']}")

lastd = close.index[-1]
fl = df[df.date == lastd].set_index("srtnCd").fltRt
lines.append("")
for kind, label in (("high", "52w new highs"), ("low", "52w new lows")):
    for mkt in ["KOSPI", "KOSDAQ"]:
        s = hl[(mkt, kind)]
        cs = list(s[s].index)
        items = sorted(cs, key=lambda x: -(fl.get(x, 0) if kind == "high" else -fl.get(x, 0)))
        lines.append(f"[{mkt} {label} {len(cs)}] " + ", ".join(f"{names[x]}({fl.get(x, 0):+.1f}%)" for x in items[:40]))

if os.path.exists("data/credit.csv"):
    cr = pd.read_csv("data/credit.csv", dtype=str)
    v = cr.crdTrFingWhl.astype(float) / 1e12
    if len(v) >= 2:
        lines.append("")
        lines.append(f"[credit loan balance {cr.basDt.iloc[-1]}] {v.iloc[-1]:.2f} trillion KRW (prev day {v.iloc[-1] - v.iloc[-2]:+.2f})")

if os.path.exists("signal.txt"):
    lines.append("")
    lines.append(open("signal.txt").read().strip())

open("summary.txt", "w", encoding="utf-8").write("\n".join(lines))
print("\n".join(lines))
