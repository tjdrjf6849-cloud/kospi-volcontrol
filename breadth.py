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

close = df.pivot_table(index="date", columns="srtnCd", values="clpr", aggfunc="last").sort_index()
mk = df.sort_values("date").groupby("srtnCd").mrktCtg.last()

res = []
for mkt in ["KOSPI", "KOSDAQ"]:
    codes = [c for c in mk[mk == mkt].index if c in close.columns]
    c = close[codes]
    sub = df[df.mrktCtg == mkt]
    g = sub.groupby("date").fltRt
    out = pd.DataFrame({
        "adv": g.apply(lambda x: int((x > 0).sum())),
        "dec": g.apply(lambda x: int((x < 0).sum())),
        "unch": g.apply(lambda x: int((x == 0).sum())),
    })
    for w, name in [(250, "52w"), (60, "3m")]:
        hi = c.rolling(w, min_periods=w).max()
        lo = c.rolling(w, min_periods=w).min()
        out[f"new_high_{name}"] = ((c >= hi) & hi.notna()).sum(axis=1)
        out[f"new_low_{name}"] = ((c <= lo) & lo.notna()).sum(axis=1)
        ok = hi.notna().any(axis=1)
        for col in (f"new_high_{name}", f"new_low_{name}"):
            out.loc[~ok.reindex(out.index).fillna(False), col] = np.nan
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
