#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P4 收尾：GE（§5.3 静态暴露）分跑 —— 按 PROTOCOL §6 同一规则对 GE 单独做四项检验。

- 因子：z_ge（`data/processed/p3_ge_monthly.csv`，已按 当月×申万一级 行业 缩尾 1%/99% 后 z）；
  测试池 = 月度合格池（P.in_pool），收益 = 下月复权收益 mret_next，2018-01 ~ 2026-09；
  与 `p4_factor_tests.py` 完全同规则、同阈值（IC 月样本 ≥50；分层 5 等份；正交控 6 变量；子区间 4 段 + 剔 2020Q1）。
- 输出：
  output/p4_ge_ic_series.csv / p4_ge_ic_summary.csv
  output/p4_ge_layer_summary.csv / p4_ge_layer_ls_summary.csv / p4_ge_layer_monotonic.csv
  output/p4_ge_orth_summary.csv / p4_ge_subperiod_summary.csv
  output/p4_ge_summary.csv（覆盖、与 F/E_CAR/GPRβ 的月内相关）
"""
import os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T0, T1 = "2018-01-01", "2026-09-30"
PERIODS = [("2018-01-01", "2019-12-31", "2018-01–2019-12 贸易战"),
           ("2020-01-01", "2021-12-31", "2020-01–2021-12 疫情"),
           ("2022-01-01", "2022-12-31", "2022-01–2022-12 俄乌"),
           ("2023-01-01", "2026-09-30", "2023-01–2026-09 出口管制")]


def nw_t(x, lags=3):
    x = np.asarray(pd.Series(x).dropna(), dtype=float)
    T = len(x)
    if T < 6:
        return np.nan
    mu = x.mean()
    e = x - mu
    v = (e * e).mean()
    for j in range(1, lags + 1):
        gj = (e[j:] * e[:-j]).mean()
        v += 2 * (1 - j / (lags + 1)) * gj
    return mu / np.sqrt(v / T)


def ic_stat(x):
    x = pd.Series(x).astype(float).dropna()
    return dict(n_months=len(x), mean=x.mean(), std=x.std(ddof=1),
                icir=x.mean() / x.std(ddof=1) * np.sqrt(12), win=(x > 0).mean(), nw_t=nw_t(x, 3))


def main():
    P = pd.read_csv(os.path.join(ROOT, "data", "processed", "p3_pool_monthly.csv"),
                    dtype={"Stkcd": str, "formation": str})
    F = pd.read_csv(os.path.join(ROOT, "data", "processed", "p3_factors_monthly.csv"),
                    dtype={"Stkcd": str, "formation": str},
                    usecols=["formation", "Stkcd", "in_pool", "mret_next", "F_main", "z_ecar_main", "z_gprbeta"])
    G = pd.read_csv(os.path.join(ROOT, "data", "processed", "p3_ge_monthly.csv"),
                    dtype={"Stkcd": str, "formation": str},
                    usecols=["formation", "Stkcd", "z_ge", "ge_raw", "overseas_share", "proxy_level", "w_src"])
    P = P[["formation", "Stkcd", "in_pool", "sw_l1", "mv_ln", "pb", "vol60", "mom12_1", "beta250",
           "divyield_pct"]]
    D = P.merge(F[["formation", "Stkcd", "mret_next", "F_main", "z_ecar_main", "z_gprbeta"]],
                on=["formation", "Stkcd"], how="left")
    D = D.merge(G, on=["formation", "Stkcd"], how="left")

    pool = D[D.in_pool].copy()
    ok = pool["z_ge"].notna() & pool["mret_next"].notna() & (pool["formation"] >= T0) & (pool["formation"] <= T1)
    T = pool[ok].copy()
    T["ym"] = T["formation"].str[:7]
    print("GE test rows", len(T), "| months", T.ym.nunique(), "|", T.formation.min(), "~", T.formation.max())

    # ---------- ① IC ----------
    ic_rows, ls_rows, layer_rows = [], [], []
    for m, s in T.groupby("ym"):
        s = s.dropna(subset=["z_ge", "mret_next"])
        if len(s) < 50:
            continue
        ic = s["z_ge"].corr(s["mret_next"], method="spearman")
        ic_rows.append(dict(factor="GE(z)", ym=m, ic=ic, n=len(s)))
        r = s["z_ge"].rank(method="first")
        g = pd.qcut(r, 5, labels=False) + 1
        gm = s.groupby(g)["mret_next"].mean()
        for q in range(1, 6):
            layer_rows.append(dict(factor="GE(z)", ym=m, q=q, ret=gm.get(q, np.nan), n=int((g == q).sum())))
        ls_rows.append(dict(factor="GE(z)", ym=m, q5=gm.get(5, np.nan), q1=gm.get(1, np.nan),
                            ls=gm.get(5, np.nan) - gm.get(1, np.nan)))
    IC = pd.DataFrame(ic_rows)
    LS = pd.DataFrame(ls_rows)
    LY = pd.DataFrame(layer_rows)
    IC.to_csv(os.path.join(ROOT, "output", "p4_ge_ic_series.csv"), index=False, encoding="utf-8-sig")
    LS.to_csv(os.path.join(ROOT, "output", "p4_ge_layer_ls_series.csv"), index=False, encoding="utf-8-sig")

    ic_sum = pd.DataFrame([ic_stat(IC["ic"])], index=["GE(z)"])
    ic_sum.round(4).to_csv(os.path.join(ROOT, "output", "p4_ge_ic_summary.csv"), encoding="utf-8-sig")
    print("\n== GE IC summary ==\n", ic_sum.round(4).to_string())

    # ---------- ② 分层 ----------
    lay_sum = LY.groupby(["factor", "q"])["ret"].agg(["mean", "std"]).reset_index()
    lay_sum["ann"] = (1 + lay_sum["mean"]) ** 12 - 1
    ls_sum = LS.groupby("factor")["ls"].agg(["mean", "std"]).reset_index()
    ls_sum["ann"] = (1 + ls_sum["mean"]) ** 12 - 1
    ls_sum["nw_t"] = LS.groupby("factor")["ls"].apply(lambda s: nw_t(s, 3)).values
    ls_sum["win"] = LS.groupby("factor")["ls"].apply(lambda s: (s > 0).mean()).values
    avg = LY.groupby("q")["ret"].mean()
    sp = LY.groupby("ym").apply(lambda d: d["q"].corr(d["ret"], method="spearman")).mean()
    mono = pd.DataFrame([dict(factor="GE(z)", sp_mean_monthly=sp,
                              sp_avg=avg.corr(pd.Series(avg.index), method="spearman"),
                              q1=avg.get(1), q2=avg.get(2), q3=avg.get(3), q4=avg.get(4), q5=avg.get(5))]).set_index("factor")
    lay_sum.to_csv(os.path.join(ROOT, "output", "p4_ge_layer_summary.csv"), index=False, encoding="utf-8-sig")
    ls_sum.to_csv(os.path.join(ROOT, "output", "p4_ge_layer_ls_summary.csv"), index=False, encoding="utf-8-sig")
    mono.round(4).to_csv(os.path.join(ROOT, "output", "p4_ge_layer_monotonic.csv"), encoding="utf-8-sig")
    print("\n== GE layers ==\n", mono.round(4).to_string(), "\n", ls_sum.round(4).to_string(index=False))

    # ---------- ③ 正交 ----------
    contr = ["mv_ln", "pb", "vol60", "mom12_1", "beta250", "divyield_pct"]
    or_rows = []
    for cv in contr + ["ALL6"]:
        ics, ns = [], []
        for m, s in T.groupby("ym"):
            cols = contr if cv == "ALL6" else [cv]
            s2 = s.dropna(subset=["z_ge", "mret_next"] + cols)
            if len(s2) < 100:
                ics.append(np.nan); ns.append(len(s2)); continue
            X = np.column_stack([np.ones(len(s2))] + [s2[c].values.astype(float) for c in cols])
            y = s2["z_ge"].values.astype(float)
            b, *_ = np.linalg.lstsq(X, y, rcond=None)
            resid = y - X @ b
            ics.append(pd.Series(resid).corr(s2["mret_next"].reset_index(drop=True), method="spearman"))
            ns.append(len(s2))
        a = pd.Series(ics).dropna()
        or_rows.append(dict(factor="GE(z)", control=cv, n_months=len(a), ic_mean=a.mean(),
                            icir=a.mean() / a.std(ddof=1) * np.sqrt(12), nw_t=nw_t(a, 3), mean_n=int(np.mean(ns))))
    OR = pd.DataFrame(or_rows)
    OR.round(4).to_csv(os.path.join(ROOT, "output", "p4_ge_orth_summary.csv"), index=False, encoding="utf-8-sig")
    print("\n== GE orth ==\n", OR.round(4).to_string(index=False))

    # ---------- ④ 时变 ----------
    sub_rows = []
    for a0, a1, lab in PERIODS:
        x = IC.loc[(IC.ym >= a0[:7]) & (IC.ym <= a1[:7]), "ic"]
        st = ic_stat(x); st.update(factor="GE(z)", period=lab); sub_rows.append(st)
    x = IC.loc[~IC.ym.isin(["2020-01", "2020-02", "2020-03"]), "ic"]
    st = ic_stat(x); st.update(factor="GE(z)", period="全样本剔除 2020Q1"); sub_rows.append(st)
    st = ic_stat(IC["ic"]); st.update(factor="GE(z)", period="全样本 2018-01–2026-09"); sub_rows.append(st)
    SUB = pd.DataFrame(sub_rows)[["factor", "period", "n_months", "mean", "std", "icir", "win", "nw_t"]]
    SUB.round(4).to_csv(os.path.join(ROOT, "output", "p4_ge_subperiod_summary.csv"), index=False, encoding="utf-8-sig")
    print("\n== GE subperiod ==\n", SUB.round(4).to_string(index=False))

    # ---------- 覆盖与相关 ----------
    mm = pool[pool["z_ge"].notna() & pool["mret_next"].notna() & (pool["formation"] >= T0) & (pool["formation"] <= T1)].copy()
    mm["ym"] = mm["formation"].str[:7]
    corr = []
    for m, s in mm.groupby("ym"):
        ss = s.dropna(subset=["F_main", "z_ecar_main", "z_gprbeta", "z_ge"])
        if len(ss) < 50:
            continue
        corr.append(dict(ym=m, n=len(ss), r_f=ss["z_ge"].corr(ss["F_main"], method="spearman"),
                         r_ecar=ss["z_ge"].corr(ss["z_ecar_main"], method="spearman"),
                         r_gpr=ss["z_ge"].corr(ss["z_gprbeta"], method="spearman"),
                         r_os=ss["z_ge"].corr(ss["overseas_share"], method="spearman")))
    CR = pd.DataFrame(corr)
    CR.to_csv(os.path.join(ROOT, "output", "p4_ge_corr_monthly.csv"), index=False, encoding="utf-8-sig")
    srow = dict(
        n_rows=len(mm), months=mm["formation"].nunique(), mean_n_per_month=mm.groupby("formation").size().mean(),
        cov_of_testpool=len(T) / len(pool[(pool["formation"] >= T0) & (pool["formation"] <= T1) & pool["mret_next"].notna()]),
        r_f=CR["r_f"].mean(), r_ecar=CR["r_ecar"].mean(), r_gpr=CR["r_gpr"].mean(), r_os=CR["r_os"].mean(),
        ic_mean=ic_sum.loc["GE(z)", "mean"], ic_t=ic_sum.loc["GE(z)", "nw_t"],
        ls_mean=ls_sum.loc[0, "mean"], ls_t=ls_sum.loc[0, "nw_t"],
    )
    pd.DataFrame([srow]).round(4).to_csv(os.path.join(ROOT, "output", "p4_ge_summary.csv"), index=False, encoding="utf-8-sig")
    print("\n== GE summary ==\n", pd.Series(srow).round(4).to_string())
    print("DONE p4_ge_tests")


if __name__ == "__main__":
    main()
