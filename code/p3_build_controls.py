#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P3 / §5.2 控制变量月度表（2017-08 ~ 2026-09，110 个月末 × 全部沪深 A 股）
  月末 m：ln(总市值) = ln(Dsmvtll×1000元)、换手率20日均、波动率(60日 Dretwd 标准差)、
          动量(12−1) = ∏_{months m-11..m-1}(1+Mret) − 1（至少 10 个月有值）、市场 β(250日，≥200 有效观测)
  另存：20日日均成交额、月末 Trdsta、月末收盘、当月交易日数、当月收益、下月收益（仅测试用）
输入：data/processed/daily_panel_ashare.csv, rm_daily_2016_2026.csv
输出：data/processed/p3_controls_monthly.csv
"""
import os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CUT = "2026-09-30"


def main():
    cols = ["Stkcd", "Trddt", "Dretwd", "Dnshrtrd", "Dnvaltrd", "Dsmvosd", "Dsmvtll",
            "PreClosePrice", "ChangeRatio", "Trdsta"]
    p = pd.read_csv(os.path.join(ROOT, "data", "processed", "daily_panel_ashare.csv"),
                    usecols=cols, dtype={"Stkcd": str, "Trddt": str})
    for c in cols[2:]:
        p[c] = pd.to_numeric(p[c], errors="coerce").astype("float32")
    p = p[p["Trddt"] <= CUT]
    print("panel", p.shape)

    p["close"] = p["PreClosePrice"] * (1 + p["ChangeRatio"])
    # 换手率 = 成交量(股) / 流通股本(股)，流通股本 = 流通市值(千元)×1000 / 收盘价
    p["turn"] = p["Dnshrtrd"] * p["close"] / (p["Dsmvosd"].astype("float64") * 1000.0)
    p["turn"] = p["turn"].replace([np.inf, -np.inf], np.nan).astype("float32")
    print("turn stats", p["turn"].describe().round(4).to_dict())

    dates = np.sort(p["Trddt"].unique())
    stocks = np.sort(p["Stkcd"].unique())
    di = pd.Index(dates)

    def pv(col):
        return p.pivot(index="Trddt", columns="Stkcd", values=col).reindex(index=dates, columns=stocks).astype("float32")

    R = pv("Dretwd")
    TURN = pv("turn")
    AMT = pv("Dnvaltrd")
    MVTLL = pv("Dsmvtll")
    MVI = pv("Dsmvosd")
    TRD = pv("Trdsta")
    CLOSE = pv("close")
    del p

    # 月末交易日
    dt = pd.to_datetime(dates)
    me = pd.Series(dates, index=dt).groupby(dt.to_period("M")).max()
    me = me[(me >= "2017-08-01") & (me <= CUT)]
    me_dt = [pd.Timestamp(x) for x in me.values]
    print("months", len(me))

    # --- 日频滚动 ---
    turn20 = TURN.rolling(20, min_periods=20).mean()
    amt20 = AMT.rolling(20, min_periods=20).mean()
    vol60 = R.rolling(60, min_periods=60).std()
    Rm = pd.read_csv(os.path.join(ROOT, "data", "processed", "rm_daily_2016_2026.csv"),
                     dtype={"Trddt": str}).set_index("Trddt")["rm"].reindex(dates).astype("float64")
    assert Rm.isna().sum() == 0

    # 250 日市场 β（≥200 有效观测），用滚动和公式
    X = np.where(R.isna().values, np.nan, Rm.values[:, None]).astype("float32")
    X = pd.DataFrame(X, index=dates, columns=stocks)
    w, mp = 250, 200
    Sx = X.rolling(w, min_periods=mp).sum()
    Sy = R.rolling(w, min_periods=mp).sum()
    Sxx = (X * X).rolling(w, min_periods=mp).sum()
    Sxy = (X * R).rolling(w, min_periods=mp).sum()
    n = X.notna().astype("float32").rolling(w, min_periods=mp).sum()
    den = n * Sxx - Sx * Sx
    beta250 = ((n * Sxy - Sx * Sy) / den.where(den > 1e-12)).astype("float32")

    # --- 月度收益与动量 ---
    mo = dt.to_period("M")
    mret = pd.DataFrame(np.exp(np.log1p(R).groupby(mo).sum()) - 1.0, index=sorted(set(mo)))  # 月收益
    mret.index = mret.index.astype(str)
    lg = np.log1p(mret)
    mom = np.exp(lg.rolling(11, min_periods=10).sum()) - 1.0     # 过去 11 个月（m-11..m-1）
    print("mret", mret.shape, mret.index[0], mret.index[-1])

    # 下月收益（测试用）：月末 m 的 fwd = 下一个月收益
    m_keys = [pd.Timestamp(x).to_period("M").strftime("%Y-%m") for x in me.values]
    fwd = mret.shift(-1)     # 不能简单 shift：mret 行索引为所有月；需按自然月取
    # 用自然月序列显式对齐：formation 月的下一月收益
    all_m = sorted(mret.index)
    all_m_pos = {m: i for i, m in enumerate(all_m)}
    nxt = mret.copy()
    nxt["__k"] = [all_m[min(i + 1, len(all_m) - 1)] if i + 1 < len(all_m) else None for i in range(len(all_m))]
    nxt_map = {m: nxt.iloc[i, :-1] for i, m in enumerate(all_m)}

    me_str = [pd.Timestamp(x) for x in me.values]
    rows = []
    for k, ts in enumerate(me_str):
        ds = ts.strftime("%Y-%m-%d")
        mk = ts.strftime("%Y-%m")
        prev_m = [m for m in all_m if m < mk]
        mm = prev_m[-1] if prev_m else None
        nx = [m for m in all_m if m > mk]
        nm = nx[0] if nx else None
        df = pd.DataFrame({
            "formation": ds,
            "Stkcd": stocks,
            "close": CLOSE.loc[ds].values,
            "mv_ln": np.log(MVTLL.loc[ds].values.astype("float64") * 1000.0),
            "turn20": turn20.loc[ds].values,
            "vol60": vol60.loc[ds].values,
            "beta250": beta250.loc[ds].values,
            "mom12_1": (mom.loc[mm].values if mm is not None else np.nan),
            "amt20": amt20.loc[ds].values,
            "trdsta": TRD.loc[ds].values,
            "mv_circ": MVI.loc[ds].values.astype("float64") * 1000.0,
            "mret_cur": mret.loc[mk].values if mk in mret.index else np.nan,
            "mret_next": mret.loc[nm].values if nm is not None else np.nan,
        })
        rows.append(df)
    out = pd.concat(rows, ignore_index=True)
    out.to_csv(os.path.join(ROOT, "data", "processed", "p3_controls_monthly.csv"), index=False, encoding="utf-8-sig")
    print("out", out.shape, out["formation"].nunique())
    print(out.describe().round(3).to_string())
    print("missing share:\n", out[["mv_ln", "turn20", "vol60", "beta250", "mom12_1", "amt20", "mret_next"]].isna().mean().round(3).to_string())
    print("monthly coverage of beta250/mom12_1 (non-null count) by first 6 months:")
    print(out.groupby("formation")[["mv_ln", "turn20", "vol60", "beta250", "mom12_1"]].count().head(8).to_string())


if __name__ == "__main__":
    main()
