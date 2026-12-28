#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P3 / §5.2 GPRβ 残差化（2017-08 ~ 2026-09，月度横截面）
  GPRβ_raw 对 ln(市值)、换手率(20日均)、波动率(60日)、动量(12−1)、市场β(250日) 回归取残差
  先 1%/99% 缩尾（月度横截面，y 与 5 个解释变量各自缩尾）
  当月有效样本 < 100 → 该月 GPRβ 全部记缺失（不输出残差）
  横截面样本 = 全 A 中 GPRβ_raw 与五个控制变量均有效的股票
输出：data/processed/p3_gprbeta_monthly.csv（formation, Stkcd, gprbeta_raw, gprbeta, n_valid）
"""
import os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XCOLS = ["mv_ln", "turn20", "vol60", "mom12_1", "beta250"]
MIN_OBS = 100


def winsor(s, lo=0.01, hi=0.99):
    s = pd.to_numeric(s, errors="coerce")
    a, b = s.quantile(lo), s.quantile(hi)
    return s.clip(a, b)


def main():
    g = pd.read_csv(os.path.join(ROOT, "data", "processed", "skeleton_gprbeta_monthly.csv"),
                    dtype={"Stkcd": str, "formation": str})
    c = pd.read_csv(os.path.join(ROOT, "data", "processed", "p3_controls_monthly.csv"),
                    dtype={"Stkcd": str, "formation": str}, usecols=["formation", "Stkcd"] + XCOLS)
    d = g.merge(c, on=["formation", "Stkcd"], how="left")
    rows = []
    coefs = []
    for f, s in d.groupby("formation", sort=True):
        s = s.copy()
        s["y"] = winsor(s["gprbeta_raw"])
        for x in XCOLS:
            s[x] = winsor(s[x])
        m = s["y"].notna() & s[XCOLS].notna().all(1)
        n = int(m.sum())
        s["gprbeta"] = np.nan
        if n >= MIN_OBS:
            X = np.column_stack([np.ones(n), s.loc[m, XCOLS].values.astype("float64")])
            y = s.loc[m, "y"].values.astype("float64")
            b, *_ = np.linalg.lstsq(X, y, rcond=None)
            res = y - X @ b
            s.loc[m, "gprbeta"] = res
            ss = 1 - (res ** 2).sum() / ((y - y.mean()) ** 2).sum()
            coefs.append(dict(formation=f, n=n, r2=ss, **{f"b_{k}": v for k, v in zip(XCOLS, b[1:])}, b0=b[0]))
        else:
            coefs.append(dict(formation=f, n=n, r2=np.nan))
        rows.append(s[["formation", "Stkcd", "gprbeta_raw", "gprbeta"]])
    out = pd.concat(rows, ignore_index=True)
    out["n_valid"] = out["formation"].map({c0["formation"]: c0["n"] for c0 in coefs})
    out.to_csv(os.path.join(ROOT, "data", "processed", "p3_gprbeta_monthly.csv"), index=False, encoding="utf-8-sig")
    cf = pd.DataFrame(coefs)
    cf.to_csv(os.path.join(ROOT, "output", "p3_gprbeta_resid_by_month.csv"), index=False, encoding="utf-8-sig")

    okm = cf.dropna(subset=["r2"])
    print("months total", len(cf), "| months with n>=100:", len(okm), "| n_valid min/median/max:",
          int(cf.n.min()), int(cf.n.median()), int(cf.n.max()))
    print("monthly R2 mean %.4f median %.4f min %.4f" % (okm.r2.mean(), okm.r2.median(), okm.r2.min()))
    print("mean standardized-ish coefs (on raw units):\n", okm[[f"b_{k}" for k in XCOLS]].mean().round(4).to_string())
    print("share of months dropped:", sorted(cf.loc[cf.n < MIN_OBS, "formation"].tolist())[:10])
    print("gprbeta pct:", out["gprbeta"].quantile([.01, .05, .25, .5, .75, .95, .99]).round(4).to_dict())
    print("mean residual (should ~0): %.6f | sd %.4f" % (out["gprbeta"].mean(), out["gprbeta"].std()))
    # 残差与五变量的月中相关：均值应≈0（验证正交性）
    chk = d.copy()
    chk["y"] = chk.groupby("formation")["gprbeta_raw"].transform(winsor)
    for x in XCOLS:
        chk[x] = chk.groupby("formation")[x].transform(winsor)
    chk["gprbeta"] = out["gprbeta"].values
    m = chk["gprbeta"].notna()
    cors = {}
    for x in XCOLS:
        r = chk[m].groupby("formation").apply(lambda s, x=x: s["gprbeta"].corr(s[x]))
        cors[x] = round(float(r.mean()), 4)
    print("mean monthly corr(resid, X):", cors)


if __name__ == "__main__":
    main()
