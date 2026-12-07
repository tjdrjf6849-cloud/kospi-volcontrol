import numpy as np
import pandas as pd
import yfinance as yf

df = yf.download("^KS11", start="2018-01-01", auto_adjust=False, progress=False)
if isinstance(df.columns, pd.MultiIndex):
    df.columns = df.columns.get_level_values(0)
px = df["Close"].dropna()
px.index = pd.to_datetime(px.index).tz_localize(None)
px.rename("Close").to_csv("KS11.csv", index_label="Date")

r = np.log(px / px.shift(1))
s20 = r.rolling(20).std() * np.sqrt(252)
s120 = r.rolling(120).std() * np.sqrt(252)
sig = float(np.sqrt(0.5 * s20.iloc[-1] ** 2 + 0.5 * s120.iloc[-1] ** 2))
stock = min(1.0, 0.18 / sig)

with open("signal.txt", "w") as f:
    f.write(f"date={px.index[-1].date()}\n")
    f.write(f"sigma_hat={sig:.4f}\n")
    f.write(f"stock_weight={stock:.4f}\n")
    f.write(f"cash_weight={1 - stock:.4f}\n")
