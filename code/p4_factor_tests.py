#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P3 收尾 + P4 四项检验
  A. §5.4 标准化与合成：合格池内、当月 × 申万一级行业内 winsor 1/99 → z-score；
     F_main = z(E_CAR) + z(GPRβ)（等权）；稳健性 F_parent / F_late 同法
  B. §7 价值候选池：六项硬门槛全过 且 加权分 ≥60 且 F_main 当月最低三分位 且 近 12 月无 hit
  C. §6 四项检验（测试池=月度合格池，2018-01~2026-09，下月收益）：
     ① IC（Spearman，月频；均值/ICIR/胜率/NW(3) t）
     ② 分层（5 组等权下月收益；Q5−Q1；单调性；NW(3) t）
     ③ 正交（逐一 + 全部 6 个控制变量横截面回归取残差后重算 IC 与 NW t）
     ④ 时变（4 个子区间 + 剔除 2020Q1）
     F 的两组成分（E_CAR、GPRβ）分跑；rb_parent / rb_late 稳健性并列
输入：p3_pool_monthly.csv, p3_ecar_monthly.csv, p3_gprbeta_monthly.csv
输出：data/processed/p3_factors_monthly.csv, output/p4_*.csv, output/p4_factor_tests.md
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


def winsor(s, lo=0.01, hi=0.99):
    a, b = s.quantile(lo), s.quantile(hi)
    return s.clip(a, b)


def wclip(s):
    """缩尾 1%/99%，但仅在尾部分布非退化时执行（p99 > 中位数才缩上尾；p01 < 中位数才缩下尾）。
    避免稀疏变量（E_CAR 在某行业当月只有 1 只非零）被缩成 0 后 z 爆炸。"""
    s = s.astype(float)
    p01, p50, p99 = s.quantile(0.01), s.quantile(0.5), s.quantile(0.99)
    lo = p01 if p01 < p50 else -np.inf
    hi = p99 if p99 > p50 else np.inf
    return s.clip(lo, hi)


def nw_t(x, lags=3):
    x = np.asarray(pd.Series(x).dropna(), dtype=float)
    T = len(x)
    if T < 6:
        return np.nan
    mu = x.mean()
    e = x - mu
    g0 = (e * e).mean()
    v = g0
    for j in range(1, lags + 1):
        gj = (e[j:] * e[:-j]).mean()
        v += 2 * (1 - j / (lags + 1)) * gj
    return mu / np.sqrt(v / T)


def stdz(df, col, grp=("formation", "sw_l1"), minn=5):
    """当月×行业内 winsor 1/99 → z-score（传入的 df 应已限定在标普对象内）。"""
    out = pd.Series(np.nan, index=df.index)
    for k, g in df.groupby(list(grp)):
        pos = g.index
        s = df.loc[pos, col]
        m = s.notna()
        if m.sum() < minn:
            continue
        w = wclip(s[m])
        mu, sd = w.mean(), w.std(ddof=1)
        if sd and sd > 1e-12:
            out.loc[pos[m]] = (w - mu) / sd
        else:
            out.loc[pos[m]] = 0.0     # 行业内全同值（如 E_CAR 全 0）→ z=0
    return out


def main():
    P = pd.read_csv(os.path.join(ROOT, "data", "processed", "p3_pool_monthly.csv"),
                    dtype={"Stkcd": str, "formation": str})
    ec = pd.read_csv(os.path.join(ROOT, "data", "processed", "p3_ecar_monthly.csv"), dtype={"Stkcd": str, "formation": str})
    gb = pd.read_csv(os.path.join(ROOT, "data", "processed", "p3_gprbeta_monthly.csv"), dtype={"Stkcd": str, "formation": str})
    P = P.merge(ec[["formation", "Stkcd", "ecar_main", "ecar_parent", "ecar_late", "nev_main"]], on=["formation", "Stkcd"], how="left")
    P = P.merge(gb[["formation", "Stkcd", "gprbeta", "gprbeta_raw"]], on=["formation", "Stkcd"], how="left")
    P["ecar_main"] = P["ecar_main"].fillna(0.0)
    P["ecar_parent"] = P["ecar_parent"].fillna(0.0)
    P["ecar_late"] = P["ecar_late"].fillna(0.0)
    P["gprbeta"] = P["gprbeta"].where(P["in_pool"])
    print("pool rows", int(P.in_pool.sum()), "| gprbeta non-null in pool", int((P["in_pool"] & P["gprbeta"].notna()).sum()))

    # ---------- A. 标准化与 F ----------
    pool = P["in_pool"]
    for v in ["ecar_main", "ecar_parent", "ecar_late", "gprbeta"]:
        P.loc[~pool, v] = np.nan
        P[f"z_{v}"] = np.nan
        P.loc[pool, f"z_{v}"] = stdz(P.loc[pool], v).values
    P["F_main"] = P["z_ecar_main"] + P["z_gprbeta"]
    P["F_parent"] = P["z_ecar_parent"] + P["z_gprbeta"]
    P["F_late"] = P["z_ecar_late"] + P["z_gprbeta"]

    P.to_csv(os.path.join(ROOT, "data", "processed", "p3_factors_monthly.csv"), index=False, encoding="utf-8-sig")
    ok = pool & P["F_main"].notna() & P["mret_next"].notna() & (P["formation"] >= T0) & (P["formation"] <= T1)
    print("test rows", int(ok.sum()), "| months", P.loc[ok, "formation"].nunique())

    # ---------- B. 价值候选池 ----------
    P["f_pct"] = np.nan
    P.loc[pool, "f_pct"] = P.loc[pool].groupby("formation")["F_main"].rank(pct=True, ascending=True)
    P["value_cand"] = (pool & (P["n_gate"] == 6) & (P["score"] >= 60) & (P["f_pct"] <= 1 / 3) & (~P["recent_hit"]))
    P["value_gate_score"] = pool & (P["n_gate"] == 6) & (P["score"] >= 60)
    P.to_csv(os.path.join(ROOT, "data", "processed", "p3_factors_monthly.csv"), index=False, encoding="utf-8-sig")

    vs = P[pool].groupby("formation").agg(n_pool=("Stkcd", "size"), n_gate6=("n_gate", lambda x: int((x == 6).sum())),
                                          n_score60=("value_gate_score", "sum"), n_cand=("value_cand", "sum"),
                                          f_std=("F_main", "std"))
    vs.to_csv(os.path.join(ROOT, "output", "p4_value_pool_summary.csv"), encoding="utf-8-sig")
    v = vs.loc[(vs.index >= "2018-01-01") & (vs.index <= T1)]
    print("\n[value pool] 2018-01~2026-09: n_cand mean %.1f median %.0f min %d max %d | months with 0: %d / %d" % (
        v.n_cand.mean(), v.n_cand.median(), v.n_cand.min(), v.n_cand.max(), int((v.n_cand == 0).sum()), len(v)))
    print("n_gate6 mean %.1f | n_score60 mean %.1f | f_std mean %.3f" % (v.n_gate6.mean(), v.n_score60.mean(), v.f_std.mean()))

    # ---------- C. 四项检验 ----------
    T = P[ok].copy()
    T["ym"] = T["formation"].str[:7]
    facs = {"F_main": "F_main", "F_parent": "F_parent", "F_late": "F_late",
            "E_CAR(z)": "z_ecar_main", "E_CAR_rb_parent(z)": "z_ecar_parent", "E_CAR_rb_late(z)": "z_ecar_late",
            "GPRβ(z)": "z_gprbeta", "GPRβ 残差(原始)": "gprbeta"}
    ic_rows, ls_rows, layer_rows = [], [], []
    for name, col in facs.items():
        for m, s in T.groupby("ym"):
            s = s.dropna(subset=[col, "mret_next"])
            if len(s) < 50:
                continue
            ic = s[col].corr(s["mret_next"], method="spearman")
            ic_rows.append(dict(factor=name, ym=m, ic=ic, n=len(s)))
            # 分层：按 F 排名切 5 等份
            if name.startswith("F_") or name.startswith("E_CAR") or name.startswith("GPR"):
                r = s[col].rank(method="first")
                g = pd.qcut(r, 5, labels=False) + 1
                gm = s.groupby(g)["mret_next"].mean()
                for q in range(1, 6):
                    layer_rows.append(dict(factor=name, ym=m, q=q, ret=gm.get(q, np.nan), n=int((g == q).sum())))
                ls_rows.append(dict(factor=name, ym=m, q5=gm.get(5, np.nan), q1=gm.get(1, np.nan),
                                    ls=gm.get(5, np.nan) - gm.get(1, np.nan)))
    IC = pd.DataFrame(ic_rows)
    IC.to_csv(os.path.join(ROOT, "output", "p4_ic_series.csv"), index=False, encoding="utf-8-sig")
    LS = pd.DataFrame(ls_rows)
    LS.to_csv(os.path.join(ROOT, "output", "p4_layer_ls_series.csv"), index=False, encoding="utf-8-sig")
    LY = pd.DataFrame(layer_rows)

    def ic_stat(x):
        x = pd.Series(x).astype(float).dropna()
        return dict(n_months=len(x), mean=x.mean(), std=x.std(ddof=1), icir=x.mean() / x.std(ddof=1) * np.sqrt(12),
                    win=(x > 0).mean(), nw_t=nw_t(x, 3))

    ic_sum = IC.groupby("factor")["ic"].apply(lambda s: pd.Series(ic_stat(s))).unstack()
    ic_sum.round(4).to_csv(os.path.join(ROOT, "output", "p4_ic_summary.csv"), encoding="utf-8-sig")
    print("\n== IC summary (2018-01~2026-09) ==\n", ic_sum.round(3).to_string())

    # 分层汇总
    lay_sum = LY.groupby(["factor", "q"])["ret"].agg(["mean", "std"]).reset_index()
    lay_sum["ann"] = (1 + lay_sum["mean"]) ** 12 - 1
    ls_sum = LS.groupby("factor")["ls"].agg(["mean", "std"]).reset_index()
    ls_sum["ann"] = (1 + ls_sum["mean"]) ** 12 - 1
    ls_sum["nw_t"] = LS.groupby("factor")["ls"].apply(lambda s: nw_t(s, 3)).values
    ls_sum["win"] = LS.groupby("factor")["ls"].apply(lambda s: (s > 0).mean()).values
    # 单调性：每月组序 vs 组均收益的 Spearman 的均值；以及总平均组收益的 Spearman
    mono = []
    for f, s in LY.groupby("factor"):
        sp = s.groupby("ym").apply(lambda d: d["q"].corr(d["ret"], method="spearman")).mean()
        avg = s.groupby("q")["ret"].mean()
        mono.append(dict(factor=f, sp_mean_monthly=sp, sp_avg=avg.corr(pd.Series(avg.index), method="spearman"),
                         q1=avg.get(1, np.nan), q2=avg.get(2, np.nan), q3=avg.get(3, np.nan), q4=avg.get(4, np.nan),
                         q5=avg.get(5, np.nan)))
    MONO = pd.DataFrame(mono).set_index("factor")
    lay_sum.to_csv(os.path.join(ROOT, "output", "p4_layer_summary.csv"), index=False, encoding="utf-8-sig")
    ls_sum.to_csv(os.path.join(ROOT, "output", "p4_layer_ls_summary.csv"), index=False, encoding="utf-8-sig")
    MONO.round(4).to_csv(os.path.join(ROOT, "output", "p4_layer_monotonic.csv"), encoding="utf-8-sig")
    print("\n== Layer means (F_main) ==\n", MONO.loc[["F_main"], ["q1", "q2", "q3", "q4", "q5", "sp_mean_monthly", "sp_avg"]].round(4).to_string())
    print("\n== LS summary ==\n", ls_sum.round(4).to_string())

    # ---------- ③ 正交 ----------
    contr = ["mv_ln", "pb", "vol60", "mom12_1", "beta250", "divyield_pct"]
    or_rows = []
    for fname in ["F_main", "E_CAR(z)", "GPRβ(z)"]:
        fcol = {"F_main": "F_main", "E_CAR(z)": "z_ecar_main", "GPRβ(z)": "z_gprbeta"}[fname]
        for cv in contr + ["ALL6"]:
            ics, ns = [], []
            for m, s in T.groupby("ym"):
                cols = contr if cv == "ALL6" else [cv]
                if "divyield_pct" in cols:
                    s2 = s.dropna(subset=[fcol, "mret_next"] + cols)
                else:
                    s2 = s.dropna(subset=[fcol, "mret_next"] + cols)
                if len(s2) < 100:
                    ics.append(np.nan); ns.append(len(s2)); continue
                X = np.column_stack([np.ones(len(s2))] + [s2[c].values.astype(float) for c in cols])
                y = s2[fcol].values.astype(float)
                b, *_ = np.linalg.lstsq(X, y, rcond=None)
                resid = y - X @ b
                ics.append(pd.Series(resid).corr(s2["mret_next"].reset_index(drop=True), method="spearman"))
                ns.append(len(s2))
            a = pd.Series(ics).dropna()
            or_rows.append(dict(factor=fname, control=cv, n_months=len(a), ic_mean=a.mean(),
                                icir=a.mean() / a.std(ddof=1) * np.sqrt(12), nw_t=nw_t(a, 3), mean_n=int(np.mean(ns))))
    OR = pd.DataFrame(or_rows)
    OR.round(4).to_csv(os.path.join(ROOT, "output", "p4_orth_summary.csv"), index=False, encoding="utf-8-sig")
    print("\n== Orthogonality (IC after removing control) ==\n", OR.round(3).to_string(index=False))

    # ---------- ④ 时变 ----------
    sub_rows = []
    for fname in ["F_main", "F_parent", "F_late", "E_CAR(z)", "GPRβ(z)"]:
        s = IC[IC["factor"] == fname]
        for a0, a1, lab in PERIODS:
            x = s.loc[(s["ym"] >= a0[:7]) & (s["ym"] <= a1[:7]), "ic"]
            st = ic_stat(x); st.update(factor=fname, period=lab)
            sub_rows.append(st)
        x = s.loc[~s["ym"].isin(["2020-01", "2020-02", "2020-03"]), "ic"]
        st = ic_stat(x); st.update(factor=fname, period="全样本剔除 2020Q1")
        sub_rows.append(st)
        x = s["ic"]; st = ic_stat(x); st.update(factor=fname, period="全样本 2018-01–2026-09")
        sub_rows.append(st)
    SUB = pd.DataFrame(sub_rows)[["factor", "period", "n_months", "mean", "std", "icir", "win", "nw_t"]]
    SUB.round(4).to_csv(os.path.join(ROOT, "output", "p4_subperiod_summary.csv"), index=False, encoding="utf-8-sig")
    print("\n== Subperiod IC ==\n", SUB.round(3).to_string(index=False))

    # 额外：测试池逐月样本量
    cov = T.groupby("ym").agg(n_test=("Stkcd", "size"), n_hit=("nev_main", lambda x: int((x > 0).sum())),
                              n_gpr=("z_gprbeta", "count"), n_ecar_nz=("z_ecar_main", lambda x: int((x != 0).sum())))
    cov.to_csv(os.path.join(ROOT, "output", "p4_test_coverage.csv"), encoding="utf-8-sig")
    print("\ncoverage head/tail:\n", cov.head(3).to_string(), "\n", cov.tail(3).to_string())


if __name__ == "__main__":
    main()
