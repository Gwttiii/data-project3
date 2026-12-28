#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P3 补充：以 CSMAR 分配文件（TRD_Cptl）重建 PIT 滚动 12 个月股息率
  原 STK_MKT_DALYR.Ret（股息率）经核验为「按最新年度分红回填历史」的前视字段，停用。
  新口径：DY(t) = Σ_{CA 记录, Exdistdt ∈ (t−12 月, t]} Amount(每股现金红利, 元) / close(t)
  仅用「已除权(息)」记录（Exdistdt ≤ t），无前视。
输入：data/raw_csv/分配文件*__TRD_Cptl.csv（Stkcd, Disttyp, Exdistdt, Annodt, Paydt, Amount, Roprc, Markettype）
      data/processed/p3_controls_monthly.csv（formation 月末收盘价 close）
输出：data/processed/p3_divyield_monthly.csv（formation, Stkcd, div_sum, close, divyield_pit）
"""
import glob
import os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    files = sorted(glob.glob(os.path.join(ROOT, "data", "raw_csv", "*__TRD_Cptl*.csv")))
    print("files", [os.path.basename(f) for f in files])
    ev = pd.concat([pd.read_csv(f, dtype={"Stkcd": str}) for f in files], ignore_index=True)
    ev["Stkcd"] = ev["Stkcd"].str.zfill(6)
    ev["Exdistdt"] = pd.to_datetime(ev["Exdistdt"], errors="coerce")
    ev["Amount"] = pd.to_numeric(ev["Amount"], errors="coerce")
    n0 = len(ev)
    ev = ev[(ev["Disttyp"] == "CA") & ev["Exdistdt"].notna() & (ev["Amount"] > 0)].copy()
    print("TRD_Cptl rows", n0, "-> CA valid", len(ev), "| ex range", ev["Exdistdt"].min().date(), ev["Exdistdt"].max().date())

    ctl = pd.read_csv(os.path.join(ROOT, "data", "processed", "p3_controls_monthly.csv"),
                      usecols=["formation", "Stkcd", "close"], dtype={"Stkcd": str})
    ctl["Stkcd"] = ctl["Stkcd"].str.zfill(6)
    forms = sorted(ctl["formation"].unique())

    # 逐股票累计和 + searchsorted
    ev = ev.sort_values(["Stkcd", "Exdistdt"])
    by_stk = {k: (g["Exdistdt"].values.astype("datetime64[ns]"), np.cumsum(g["Amount"].values))
              for k, g in ev.groupby("Stkcd", sort=False)}

    out = []
    for f in forms:
        t = np.datetime64(pd.Timestamp(f))
        lo = np.datetime64(pd.Timestamp(f) - pd.DateOffset(months=12))
        q = ctl[ctl["formation"] == f]
        sums = np.zeros(len(q), dtype=float)
        for i, (code, close) in enumerate(zip(q["Stkcd"].values, q["close"].values)):
            rec = by_stk.get(code)
            if rec is None:
                continue
            ex, cs = rec
            hi = np.searchsorted(ex, t, side="right")
            lw = np.searchsorted(ex, lo, side="right")
            if hi > lw:
                sums[i] = cs[hi - 1] - (cs[lw - 1] if lw > 0 else 0.0)
        d = q[["formation", "Stkcd", "close"]].copy()
        d["div_sum"] = sums
        d["divyield_pit"] = np.where(d["close"] > 0, d["div_sum"] / d["close"] * 100.0, np.nan)
        out.append(d)
    res = pd.concat(out, ignore_index=True)
    res.to_csv(os.path.join(ROOT, "data", "processed", "p3_divyield_monthly.csv"), index=False, encoding="utf-8-sig")
    print("rows", len(res), "months", res["formation"].nunique())
    print("coverage (close>0):", round(res["divyield_pit"].notna().mean(), 4), "| >0 share:", round((res["divyield_pit"] > 0).mean(), 4))
    print("quantiles", res["divyield_pit"].quantile([.1, .25, .5, .75, .9, .95]).round(2).to_dict())
    y = res.assign(yr=res["formation"].str[:4])
    print(y.groupby("yr")["divyield_pit"].agg(["mean", "median", lambda s: round((s > 0).mean(), 3)]).round(2).to_string())
    # 验证：300158 2022-01/2022-05/2022-06
    v = res[(res["Stkcd"] == "300158") & (res["formation"].isin(["2022-01-28", "2022-02-28", "2022-05-31", "2022-06-30", "2021-12-31"]))]
    print(v[["formation", "Stkcd", "div_sum", "close", "divyield_pit"]].round(3).to_string())


if __name__ == "__main__":
    main()
