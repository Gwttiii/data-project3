#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P2-3 因子骨架（2018-01 ~ 2022-12 样本内；同时算到 2026-09 以便后续样本外）
  - GPRβ_raw：月末往前 60 交易日窗口，R_i = α + β·Rm + γ·ΔlnGPR（≥45 有效观测）
  - CAR_raw：事件日 t0（非交易日顺延），估计期 [-250,-11]，事件期 [-1,+10]，市场模型
  - E_CAR（骨架版）：近 12 月内事件窗口已走完的事件，按 tier 幅度加权平均
  说明：hit(i,e) 映射属 P3（实体清单名↔子公司、HTS8 码），骨架阶段对全体股票先按"全命中"机械计算，
        仅用于验证数据与管线；正式因子在 P3 用 hit 掩码把未命中企业置 0。

输入: data/processed/daily_panel_ashare.csv, data/processed/rm_daily_2016_2026.csv,
      data/public/gpr_daily.csv, docs/event_calendar.csv
输出: data/processed/skeleton_gprbeta_monthly.csv, skeleton_car_raw.csv, skeleton_ecar_monthly.csv
      output/p2_factor_skeleton_report.md
"""
import os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CUT = "2026-09-30"


def ols_k(Y, X, minobs):
    """Y: (T,n) float32 with NaN; X: (T,k) float64 (no NaN). Returns coef (n,k+1) [const, X...], valid mask."""
    m = ~np.isnan(Y)
    n = m.sum(0).astype(np.float64)
    Yz = np.where(m, Y, 0.0).astype(np.float64)
    T, N = Y.shape
    k = X.shape[1]
    A = np.empty((N, k + 1, k + 1))
    b = np.empty((N, k + 1))
    A[:, 0, 0] = n
    b[:, 0] = Yz.sum(0)
    for i in range(k):
        Xi = X[:, i][:, None]
        A[:, 0, i + 1] = (m * Xi).sum(0)
        A[:, i + 1, 0] = A[:, 0, i + 1]
        b[:, i + 1] = (Yz * Xi).sum(0)
        for j in range(k):
            A[:, i + 1, j + 1] = (m * Xi * X[:, j][:, None]).sum(0)
    ok = n >= minobs
    A[~ok] = np.eye(k + 1)
    b[~ok] = 0
    try:
        coef = np.linalg.solve(A, b[..., None])[..., 0]
    except np.linalg.LinAlgError:
        coef = np.full((N, k + 1), np.nan)
        for i in np.where(ok)[0]:
            coef[i] = np.linalg.lstsq(A[i], b[i], rcond=None)[0]
    coef[~ok] = np.nan
    return coef, ok, n


def main():
    panel = pd.read_csv(os.path.join(ROOT, "data", "processed", "daily_panel_ashare.csv"),
                        usecols=["Stkcd", "Trddt", "Dretwd", "Dsmvosd"], dtype={"Stkcd": str, "Trddt": str})
    panel["Dretwd"] = pd.to_numeric(panel["Dretwd"], errors="coerce").astype("float32")
    panel["Dsmvosd"] = pd.to_numeric(panel["Dsmvosd"], errors="coerce").astype("float32")
    dates = np.sort(panel["Trddt"].unique())
    stocks = np.sort(panel["Stkcd"].unique())
    print("panel", panel.shape, "dates", len(dates), "stocks", len(stocks))

    R = panel.pivot(index="Trddt", columns="Stkcd", values="Dretwd").reindex(index=dates, columns=stocks).astype("float32")
    MV = panel.pivot(index="Trddt", columns="Stkcd", values="Dsmvosd").reindex(index=dates, columns=stocks).astype("float32")
    del panel
    dates = pd.Index(dates)
    Rv = R.values
    Rm = pd.read_csv(os.path.join(ROOT, "data", "processed", "rm_daily_2016_2026.csv"), dtype={"Trddt": str}).set_index("Trddt")["rm"].reindex(dates).astype("float64")
    assert Rm.isna().sum() == 0, Rm.isna().sum()
    rmv = Rm.values

    # ---------- GPR：A 股交易日 t 用 t 前（美东 t-1）最新一期 ----------
    g = pd.read_csv(os.path.join(ROOT, "data", "public", "gpr_daily.csv"), dtype={"date": str})
    g["date"] = pd.to_datetime(g["date"].str[:10])
    g = g.set_index("date")["gprd"].astype(float).sort_index()
    n_zero = int((g <= 0).sum())
    g = g.where(g > 0)                      # 源文件个别行 gprd=0（2025-02-09 全 0）→ 视为缺失
    g = g.ffill()                           # 日历级前值填充（仅 1 行，0.03%）
    print("GPR gprd<=0 rows:", n_zero, g.index[n_zero and 0] if False else "")
    gl = np.log(g)
    # 每个 A 股交易日 t：取 date <= t-1 的最新值
    pos = gl.index.searchsorted(pd.to_datetime(dates) - pd.Timedelta(days=1), side="right") - 1
    gpr_avail = np.where(pos >= 0, gl.values[np.clip(pos, 0, len(gl) - 1)], np.nan)
    dlngpr = pd.Series(gpr_avail, index=dates).diff()          # 当日可用 GPR 相对上一交易日可用值的变化
    print("GPR: A股交易日可用首日", dates[np.argmax(~np.isnan(gpr_avail))], "| dlngpr NaN 数", int(dlngpr.isna().sum()))
    gv = dlngpr.values

    # ---------- 月末形成日 ----------
    dt = pd.to_datetime(dates)
    me = pd.Series(dates, index=dt).groupby(dt.to_period("M")).max()
    me = me[(me >= "2017-08-01") & (me <= CUT)]
    print("formation months", len(me), me.iloc[0], me.iloc[-1])

    # ---------- GPRβ ----------
    rows = []
    for m in me.values:
        i = dates.get_loc(m)
        if i < 59:
            continue
        Y = Rv[i - 59:i + 1, :]
        X = np.column_stack([rmv[i - 59:i + 1], gv[i - 59:i + 1]])
        good = np.isfinite(X).all(1)
        if good.sum() < 45:
            print("skip", m, "X valid", good.sum()); continue
        coef, ok, n = ols_k(Y[good, :], X[good, :], 45)
        gamma = coef[:, 2]
        beta_m = coef[:, 1]
        rows.append(pd.DataFrame({"formation": m, "Stkcd": stocks, "gprbeta_raw": gamma, "beta60_raw": beta_m, "n_obs": n}))
    gb = pd.concat(rows, ignore_index=True)
    gb["gprbeta_raw"] = pd.to_numeric(gb["gprbeta_raw"], errors="coerce")
    cov = gb.groupby("formation").agg(n=("gprbeta_raw", "size"), valid=("gprbeta_raw", lambda s: s.notna().sum()))
    cov["rate"] = (cov["valid"] / cov["n"] * 100).round(1)
    print("\nGPRβ 覆盖（前 6 / 后 3 月）:\n", cov.head(6).to_string(), "\n", cov.tail(3).to_string())
    print("GPRβ raw 分位:", gb["gprbeta_raw"].quantile([.01, .25, .5, .75, .99]).round(4).to_dict())
    gb.to_csv(os.path.join(ROOT, "data", "processed", "skeleton_gprbeta_monthly.csv"), index=False, encoding="utf-8-sig")

    # ---------- CAR ----------
    ev = pd.read_csv(os.path.join(ROOT, "docs", "event_calendar.csv"), dtype={"event_date": str})
    ev["event_date"] = ev["event_date"].str[:10]
    car = pd.DataFrame(index=ev["event_id"].values, columns=stocks, dtype="float64")
    info = []
    for k, r in ev.iterrows():
        e = r["event_id"]
        # t0 = 第一个 >= 事件日的交易日
        i0 = int(np.searchsorted(dates.values, r["event_date"]))
        if i0 >= len(dates):
            info.append(dict(event_id=e, t0=None)); continue
        est = slice(i0 - 250, i0 - 10)              # [i0-250, i0-11]
        win = slice(i0 - 1, i0 + 11)                # [i0-1, i0+10]
        if i0 - 250 < 0 or i0 + 11 > len(dates):
            info.append(dict(event_id=e, t0=dates[i0], status="out_of_range")); continue
        Ye = Rv[est, :]
        Xe = rmv[est][:, None]
        coef, ok, n = ols_k(Ye, Xe, 120)
        alpha = coef[:, 0][:, None].T
        bet = coef[:, 1][:, None].T
        Yw = Rv[win, :]
        Xw = rmv[win]
        resid = Yw - (alpha + bet * Xw[:, None])    # (12, N)
        nmiss = np.isnan(Yw).sum(0)
        c = np.nansum(resid, 0)
        c[(~ok) | (nmiss > 3)] = np.nan
        car.loc[e, :] = c
        info.append(dict(event_id=e, event_date=r["event_date"], tier=int(r["tier"]), category=r["category"],
                         t0=dates[i0], est_start=dates[i0 - 250], est_end=dates[i0 - 11], win_start=dates[i0 - 1], win_end=dates[i0 + 10],
                         n_car_valid=int(np.isfinite(c).sum()), mean_car=float(np.nanmean(c)) if np.isfinite(c).any() else np.nan))
    inf = pd.DataFrame(info)
    car.to_csv(os.path.join(ROOT, "data", "processed", "skeleton_car_raw.csv"), encoding="utf-8-sig")
    inf.to_csv(os.path.join(ROOT, "output", "p2_skeleton_car_event_stats.csv"), index=False, encoding="utf-8-sig")
    print("\nCAR events computed:", inf["n_car_valid"].notna().sum() if "n_car_valid" in inf else 0, "/", len(inf))
    print(inf[["event_id", "event_date", "t0", "tier", "n_car_valid", "mean_car"]].head(8).to_string())
    print("mean_car across events: mean %.4f median %.4f | 有效 CAR 数中位 %.0f" % (
        inf["mean_car"].mean(), inf["mean_car"].median(), inf["n_car_valid"].median()))

    # ---------- E_CAR（骨架：全命中、窗口已走完 t0+10 < 月末） ----------
    ev["t0"] = inf.set_index("event_id")["t0"].reindex(ev["event_id"]).values
    ev["win_end"] = inf.set_index("event_id")["win_end"].reindex(ev["event_id"]).values
    ev["event_dt"] = pd.to_datetime(ev["event_date"])
    carv = car.values.astype("float64")
    ecar_rows = []
    for m in me.values:
        d0 = pd.Timestamp(m)
        w = ev[(ev["win_end"].notna()) & (ev["win_end"] < m) & (ev["event_dt"] >= d0 - pd.DateOffset(months=12))]
        if len(w) == 0:
            ecar_rows.append(pd.DataFrame({"formation": m, "Stkcd": stocks, "ecar": 0.0, "n_events": 0})); continue
        tier = w["tier"].values.astype(float)
        C = carv[[ev.index[ev["event_id"] == e][0] for e in w["event_id"]], :]
        with np.errstate(invalid="ignore"):
            num = np.nansum(C * tier[:, None], 0)
            den = (np.isfinite(C) * tier[:, None]).sum(0)
        v = np.where(den > 0, num / np.maximum(den, 1e-12), 0.0)
        ecar_rows.append(pd.DataFrame({"formation": m, "Stkcd": stocks, "ecar": v, "n_events": len(w)}))
    ec = pd.concat(ecar_rows, ignore_index=True)
    ec.to_csv(os.path.join(ROOT, "data", "processed", "skeleton_ecar_monthly.csv"), index=False, encoding="utf-8-sig")
    s = ec.groupby("formation").agg(n_events=("n_events", "first"), nonzero=("ecar", lambda x: (x != 0).sum()), mean=("ecar", "mean"), sd=("ecar", "std"))
    print("\nE_CAR by month (head/tail):\n", s.head(3).round(4).to_string(), "\n", s.tail(3).round(4).to_string())


if __name__ == "__main__":
    main()
