#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P5 统计推断（PROTOCOL §9；执行层补足见 docs/P5-execution-spec.md §6 与 docs/params_basis.md #98–#104）

  1. 事件块 Bootstrap（2,000 次，seed 20261227 起递增，台账 output/p5_inf_seed_ledger.csv）
     1a. 命中事件 CAR 均值/中位数：按事件聚类重抽 20 个命中事件（事件 = 含其 [-1,+10] 窗口的块），
         95% 百分位区间（seed 20261227）。
     1b. Q3 配对路径 Bootstrap：把 2,122 个交易日收益切为「事件窗块（事件日 [-1,+10]，重叠合并）+
         间隔块（每段 ≤12 日）」，有放回抽块拼回全期长度；主策略与对照同块配对重算
         年化 / 最大回撤 / Calmar 及其差；95% 百分位区间 + 方向概率（seed 20261228–20261235）。
  2. SPA（White 2000 Reality Check + Hansen 2005 stepM；循环块 Bootstrap，L=12 日，2,000 次）
     对照族 = 7 行主表除主策略外的 6 行（A_lowF、B、C、D、E、基准=中证全指 000985）；
     敏感性家族：9 族（四基准全入）与 5 族（仅 A–E）。方向：forward = 主策略优于族内任一；
     reverse = 族内任一优于主策略（同一组 Bootstrap 均值同时给出两方向，seed 20261236–20261238）。
  3. 三层聚类标准误（事件时间、公司、日历时间；CGM 2005 inclusion–exclusion）
     3a. 事件窗命中 CAR 均值（81 对 / 20 事件 / 76 公司 / 19 个事件月）：naive、各单向、三层。
     3b. 公司-月面板斜率（月内去均值 = 月度固定效应；F_main / z(E_CAR) / z(GPRβ)；
         原值、月内 1/99 缩尾、月内秩 三个规格）。
  4. BH-FDR（q = 0.10）：主家族 18 项 = 正交 6 项（F_main）+ 分阶段 4 项（F_main）+ 对照族收益差 8 项
     （主策略 vs A_lowF、B、C、D、E、中证全指、附录 A_lowF_q1、A_lowF_30）。敏感性 21 / 38 项。
  5. 事前功效 MDE（T = 样本内 60 个月，80% power，α = 5%）：IC 与多空组合（另附策略差月度差）。
  输出：output/p5_inf_*.csv、output/p4_power_mde.csv
"""
import os
import numpy as np
import pandas as pd
from scipy import stats

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output")
PROC = os.path.join(ROOT, "data", "processed")

B = 2000                 # Bootstrap 次数（§9）
ZW = float(stats.norm.ppf(0.975) + stats.norm.ppf(0.80))   # 2.8016：双侧 5%、80% power
SEED0 = 20261227
L_SPA = 12               # SPA 循环块长度（交易日；= 事件窗 [-1,+10] 长度 ≈ n^(1/3)）
TOL_CHECK = 5e-4

SEED_LEDGER = []


def note_seed(item, seed, draws, note):
    SEED_LEDGER.append(dict(item=item, seed=int(seed), draws=int(draws), note=note))


# =====================================================================
# 通用工具
# =====================================================================
def nw_var(x, lags):
    """Newey-West 长期方差（Bartlett 核，无小样本修正）。"""
    x = np.asarray(x, dtype=float)
    e = x - x.mean()
    v = (e * e).mean()
    for j in range(1, lags + 1):
        v += 2.0 * (1.0 - j / (lags + 1.0)) * (e[j:] * e[:-j]).mean()
    return v


def nw_t(x, lags=3):
    x = np.asarray(pd.Series(x).dropna(), dtype=float)
    T = len(x)
    if T < 6:
        return np.nan
    return x.mean() / np.sqrt(nw_var(x, lags) / T)


def norm_p(t):
    return float(2.0 * (1.0 - stats.norm.cdf(abs(t)))) if np.isfinite(t) else np.nan


def bh_fdr(p, q=0.10):
    """Benjamini-Hochberg (1995)：返回 q 值（BH adjusted p）与 q 水平下的拒绝标记。"""
    p = np.asarray(p, dtype=float)
    m = len(p)
    order = np.argsort(p, kind="mergesort")
    ps = p[order]
    qv = ps * m / np.arange(1, m + 1)
    qv = np.minimum.accumulate(qv[::-1])[::-1]
    qv = np.minimum(qv, 1.0)
    kmax = -1
    for i in range(m):
        if ps[i] <= (i + 1) / m * q:
            kmax = i
    rej = np.zeros(m, dtype=bool)
    if kmax >= 0:
        rej[order[: kmax + 1]] = True
    out = np.empty(m)
    out[order] = qv
    return out, rej


# =====================================================================
# 0. 数据
# =====================================================================
def load_nav():
    nav = pd.read_csv(os.path.join(OUT, "p5_nav_daily.csv"))
    nav["date"] = nav["date"].astype(str)
    return nav


def build_event_blocks(dates):
    """事件窗块 + 间隔块（返回 [0,1,...] 序号的数组列表；序号对应 2,122 个交易日收益，
    即 dates[1:] 的收益 r_t = nav_t/nav_{t-1} − 1）。
    事件窗 = 事件日 t0（非交易日顺延）的前一交易日至 t0+10 个交易日（[-1,+10]）；
    重叠/相邻事件窗合并；剩余交易日按每段 ≤12 日近似等分。"""
    bm = pd.read_csv(os.path.join(PROC, "benchmarks_daily.csv"), usecols=["date"], dtype={"date": str})
    cal = sorted(bm["date"].unique())
    ev = pd.read_csv(os.path.join(ROOT, "docs", "event_calendar.csv"), dtype={"event_id": str})
    pos = {d: i for i, d in enumerate(dates)}
    n = len(dates)
    ints = []
    for r in ev.itertuples():
        d0 = str(r.event_date)[:10]
        k = next((i for i, d in enumerate(cal) if d >= d0), None)
        if k is None:
            continue
        win = cal[max(0, k - 1): k + 11]
        idx = [pos[d] for d in win if d in pos]
        if idx:
            ints.append((min(idx), max(idx)))
    ints.sort()
    merged = []
    for a, b in ints:
        if merged and a <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append([a, b])
    ev_days = set()
    blocks = []
    for a, b in merged:
        rp = np.arange(max(a, 1), b + 1) - 1          # 日期序号 k -> 收益序号 k−1（k≥1）
        if len(rp):
            blocks.append(rp)
            ev_days.update(range(a, b + 1))
    gaps, cur = [], []
    for k in range(1, n):
        if k in ev_days:
            if cur:
                gaps.append(cur)
                cur = []
        else:
            cur.append(k)
    if cur:
        gaps.append(cur)
    for g in gaps:
        mpart = max(1, int(np.ceil(len(g) / 12.0)))
        for s in range(mpart):
            part = np.array(g[s * len(g) // mpart: (s + 1) * len(g) // mpart]) - 1
            if len(part):
                blocks.append(part)
    assert sum(len(b) for b in blocks) == n - 1, "blocks must cover 2,122 returns exactly once"
    return blocks, merged


# --------------------- 1a. 命中事件 CAR 事件块 Bootstrap ---------------------
def bootstrap_car():
    car = pd.read_csv(os.path.join(PROC, "p3_car_hit.csv"), dtype={"Stkcd": str})
    ok = car[car.status == "ok"].copy()
    evs = sorted(ok.event_id.unique())
    groups = [ok.loc[ok.event_id == e, "car"].values.astype(float) for e in evs]
    ev_means = np.array([g.mean() for g in groups])
    rng = np.random.default_rng(SEED0)
    bm, bmed, beq = np.empty(B), np.empty(B), np.empty(B)
    for b in range(B):
        pick = rng.integers(0, len(evs), size=len(evs))
        v = np.concatenate([groups[k] for k in pick])
        bm[b] = v.mean()
        bmed[b] = np.median(v)
        beq[b] = ev_means[pick].mean()
    note_seed("事件块 Bootstrap：命中 CAR 均值/中位数（重抽 20 个命中事件）", SEED0, B,
              "事件=含 [-1,+10] 窗口的块；有放回重抽 20 个事件，按对等权")
    rows = []
    for stat, obs, draw in [("mean_pair（81 对等权）", ok.car.mean(), bm),
                            ("median_pair（81 对）", ok.car.median(), bmed),
                            ("mean_event（20 事件等权）", ev_means.mean(), beq)]:
        lo, med, hi = np.percentile(draw, [2.5, 50, 97.5])
        rows.append(dict(stat=stat, obs=obs, boot_mean=draw.mean(), ci_low=lo, ci_median=med, ci_high=hi,
                         p_gt0=float((draw > 0).mean()) if stat != "median_pair（81 对）" else np.nan,
                         p_le0=float((draw <= 0).mean()),
                         n_events=len(evs), n_pairs=len(ok), draws=B, seed=SEED0))
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "p5_inf_bootstrap_car.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(dict(draw=np.arange(1, B + 1), mean_pair=bm, median_pair=bmed, mean_event=beq)).to_csv(
        os.path.join(OUT, "p5_inf_bootstrap_car_draws.csv"), index=False, encoding="utf-8-sig")
    return pd.DataFrame(rows)


# --------------------- 1b. Q3 配对路径 Bootstrap ---------------------
def nav_metrics(ret_mat):
    """ret_mat: T×S 日收益矩阵（T=2122）。返回 ann(S,), mdd(S,), calmar(S,)。"""
    path = np.cumprod(1.0 + ret_mat, axis=0)
    ndays = ret_mat.shape[0] + 1
    ann = path[-1] ** (252.0 / ndays) - 1.0
    peak = np.maximum.accumulate(path, axis=0)
    mdd = (1.0 - path / peak).max(axis=0)
    calmar = ann / np.where(mdd > 1e-12, mdd, np.nan)
    return ann, mdd, calmar


def bootstrap_q3(nav):
    pairs = [("A_lowF", 20261228), ("A_lowF_q1", 20261229), ("A_lowF_30", 20261230),
             ("B_lowPB", 20261231), ("C_div", 20261232), ("D_lowVol", 20261233),
             ("E_highF", 20261234), ("BM_000985", 20261235)]
    dates = nav["date"].values
    blocks, merged = build_event_blocks(dates)
    lens = np.array([len(b) for b in blocks])
    T = len(dates) - 1
    main = nav["sel_main"].astype(float).values
    ret_main = main[1:] / main[:-1] - 1.0
    # 观测值核对（与 p5_metrics_summary / p5_appendix_metrics）
    ms = pd.read_csv(os.path.join(OUT, "p5_metrics_summary.csv"))
    ap = pd.read_csv(os.path.join(OUT, "p5_appendix_metrics.csv"))
    obs_table = {r["run"]: r for _, r in ms[ms.period == "full"].iterrows()}
    for _, r in ap[ap.period == "full"].iterrows():
        obs_table[r["run"]] = r
    rows, draws_all = [], []
    obs_main = None
    for name, seed in pairs:
        ref = nav[name].astype(float).values
        ret_ref = ref[1:] / ref[:-1] - 1.0
        a0, m0, c0 = nav_metrics(np.column_stack([ret_main, ret_ref]))
        obs_main = (a0[0], m0[0], c0[0])
        chk = obs_table.get(name, None)
        if chk is not None:
            assert abs(a0[1] - chk["ann"]) < TOL_CHECK and abs(m0[1] - chk["mdd"]) < TOL_CHECK, f"obs mismatch ref {name}"
        chkm = obs_table.get("main_c4_Q", None)
        if chkm is not None:
            assert abs(a0[0] - chkm["ann"]) < TOL_CHECK and abs(m0[0] - chkm["mdd"]) < TOL_CHECK, "obs mismatch main"
        rng = np.random.default_rng(seed)
        out = np.empty((B, 9))   # main_ann, main_mdd, main_cal, ref_ann, ref_mdd, ref_cal, d_ann, d_mdd, d_cal
        for b in range(B):
            tot = 0
            parts = []
            while tot < T:
                k = rng.integers(0, len(blocks))
                parts.append(blocks[k])
                tot += lens[k]
            idx = np.concatenate(parts)[:T]
            r = np.column_stack([ret_main[idx], ret_ref[idx]])
            a, m, c = nav_metrics(r)
            out[b, :3] = [a[0], m[0], c[0]]
            out[b, 3:6] = [a[1], m[1], c[1]]
            out[b, 6:] = [a[0] - a[1], m[0] - m[1], c[0] - c[1]]
        note_seed(f"Q3 配对路径 Bootstrap：主策略 vs {name}", seed, B,
                  "事件窗块(38 块/576 日)+间隔块(≤12 日/149 块)有放回重排 2,122 日收益；主策略与对照同块配对")
        pc = lambda x: np.percentile(x, [2.5, 50, 97.5])
        row = dict(pair=name, seed=seed, n_days=len(dates), draws=B, n_blocks=len(blocks),
                   obs_main_ann=a0[0], obs_main_mdd=m0[0], obs_main_calmar=c0[0],
                   obs_ref_ann=a0[1], obs_ref_mdd=m0[1], obs_ref_calmar=c0[1],
                   obs_d_ann=a0[0] - a0[1], obs_d_mdd=m0[0] - m0[1], obs_d_calmar=c0[0] - c0[1])
        for j, key in [(0, "main_ann"), (1, "main_mdd"), (2, "main_calmar"),
                       (3, "ref_ann"), (4, "ref_mdd"), (5, "ref_calmar"),
                       (6, "d_ann"), (7, "d_mdd"), (8, "d_calmar")]:
            lo, med, hi = pc(out[:, j])
            row[f"{key}_lo"], row[f"{key}_med"], row[f"{key}_hi"] = lo, med, hi
        row["p_d_ann_gt0"] = float((out[:, 6] > 0).mean())
        row["p_d_mdd_lt0"] = float((out[:, 7] < 0).mean())
        row["p_d_calmar_gt0"] = float((out[:, 8] > 0).mean())
        rows.append(row)
        dd = pd.DataFrame(out, columns=["main_ann", "main_mdd", "main_calmar", "ref_ann", "ref_mdd",
                                         "ref_calmar", "d_ann", "d_mdd", "d_calmar"])
        dd.insert(0, "draw", np.arange(1, B + 1))
        dd.insert(0, "pair", name)
        draws_all.append(dd)
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "p5_inf_bootstrap_q3.csv"), index=False, encoding="utf-8-sig")
    pd.concat(draws_all, ignore_index=True).to_csv(os.path.join(OUT, "p5_inf_bootstrap_q3_draws.csv"),
                                                   index=False, encoding="utf-8-sig")
    return pd.DataFrame(rows), merged, blocks


# =====================================================================
# 2. SPA：White RC + Hansen stepM
# =====================================================================
SPA_FAMILIES = {
    "main6": ["A_lowF", "B_lowPB", "C_div", "D_lowVol", "E_highF", "BM_000985"],
    "sens9": ["A_lowF", "B_lowPB", "C_div", "D_lowVol", "E_highF",
              "BM_000300", "BM_000905", "BM_000922", "BM_000985"],
    "sens5": ["A_lowF", "B_lowPB", "C_div", "D_lowVol", "E_highF"],
}


def spa_rc_stepm(D, boot_means, nw_sigma, alpha=0.05):
    """D: T×K（行 = 日，列 = 对照）；boot_means: B×K（同列，循环块 Bootstrap 均值）；
    nw_sigma: K（每日收益差的 NW(5) 长期标准差）。
    返回 V (RC 统计量)、p_rc、首步 stepM p、逐列 t、逐列 stepM 调整 p。"""
    T, K = D.shape
    m = D.mean(0)
    V = np.sqrt(T) * m.max()
    Vstar = np.sqrt(T) * (boot_means - m).max(axis=1)
    p_rc = float((Vstar > V).mean())
    tk = np.sqrt(T) * m / nw_sigma
    tks = np.sqrt(T) * (boot_means - m) / nw_sigma
    active = np.ones(K, dtype=bool)
    seq = []
    adj = np.ones(K)   # 未被 stepM 拒绝者记 1
    while active.any():
        cur = np.where(active)[0]
        Mstat = tk[cur].max()
        Mstar = tks[:, cur].max(axis=1)
        p = float((Mstar > Mstat).mean())
        seq.append(p)
        k_elim = cur[int(np.argmax(tk[cur]))]
        if p <= alpha:
            adj[k_elim] = max(seq)
            active[k_elim] = False
        else:
            break
    return dict(V=V, p_rc=p_rc, seq=seq, tk=tk, adj=adj, m=m, n_km1=int((adj < 1.0).sum()))


def run_spa(nav):
    cols = ["sel_main", "A_lowF", "B_lowPB", "C_div", "D_lowVol", "E_highF",
            "BM_000985", "BM_000300", "BM_000905", "BM_000922"]
    dates = nav["date"].values
    R = nav[cols].astype(float).values
    ret = pd.DataFrame(R[1:] / R[:-1] - 1.0, index=dates[1:], columns=cols)
    all_members = cols[1:]
    periods = [("full", "2018-01-03", "2026-09-30", 20261236),
               ("in", "2018-01-03", "2022-12-30", 20261237),
               ("out", "2023-01-03", "2026-09-30", 20261238)]
    rows, mem_rows = [], []
    for per, a, b, seed in periods:
        sub = ret.loc[(ret.index >= a) & (ret.index <= b)]
        T = len(sub)
        # 统一以「对照 − 主策略」的日差矩阵（K=9）；forward（主策略 − 族）为其相反数
        D = sub[all_members].values - sub[["sel_main"]].values
        K = D.shape[1]
        nw_sig = np.array([np.sqrt(nw_var(D[:, k], 5)) for k in range(K)])
        rng = np.random.default_rng(seed)
        nb = int(np.ceil(T / L_SPA))
        boot_means = np.empty((B, K))
        ar = np.arange(L_SPA)
        for bi in range(B):
            st = rng.integers(0, T, size=nb)
            idx = (st[:, None] + ar[None, :]).ravel()[:T] % T
            boot_means[bi] = D[idx].mean(0)
        note_seed(f"SPA 循环块 Bootstrap（L=12 日）{per}", seed, B,
                  "对照−主策略 日差矩阵；同批均值同时用于 White RC / stepM 与 forward/reverse 两方向、三族")
        for fam, members in SPA_FAMILIES.items():
            idxs = [all_members.index(x) for x in members]
            for direction in ("reverse（对照 − 主策略）", "forward（主策略 − 对照）"):
                sgn = 1.0 if direction.startswith("reverse") else -1.0
                res = spa_rc_stepm(sgn * D[:, idxs], sgn * boot_means[:, idxs], nw_sig[idxs])
                kbest = int(np.argmax(res["tk"]))
                t_ann = res["m"] * 252.0 * 100.0
                rows.append(dict(period=per, family=fam, direction=direction, T=T, K=len(idxs), draws=B,
                                 V_rc=res["V"], p_rc=res["p_rc"], p_stepm_max=res["seq"][0],
                                 n_rej_stepm=res["n_km1"], best_member=members[kbest],
                                 best_mean_diff_bp_day=res["m"][kbest] * 1e4,
                                 best_mean_diff_ann_pct=t_ann[kbest], best_t=res["tk"][kbest]))
                if fam == "main6":
                    for j, mem in enumerate(members):
                        mem_rows.append(dict(period=per, family=fam, direction=direction, member=mem,
                                             mean_diff_bp_day=res["m"][j] * 1e4,
                                             mean_diff_ann_pct=res["m"][j] * 252 * 100,
                                             nw_se_bp_day=nw_sig[idxs][j] * 1e4,
                                             t_stat=res["tk"][j], p_norm=norm_p(res["tk"][j]),
                                             stepm_adj_p=res["adj"][j]))
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "p5_inf_spa.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(mem_rows).to_csv(os.path.join(OUT, "p5_inf_spa_members.csv"), index=False, encoding="utf-8-sig")
    return pd.DataFrame(rows), pd.DataFrame(mem_rows)


# =====================================================================
# 3. 三层聚类标准误
# =====================================================================
def cluster_var(scores, ss, groups, n, k=1, small=True):
    """V_g = Σ_g (Σ_{i∈g} s_i)^2 / ss^2 × 小样本修正 (G/(G−1))·((n−1)/(n−k))。返回 (V, G)。"""
    codes, uniq = pd.factorize(pd.Series(np.asarray(groups)).astype(str))
    G = len(uniq)
    S = np.bincount(codes, weights=scores, minlength=G)
    V = float((S ** 2).sum() / ss ** 2)
    if small and G > 1:
        V *= G / (G - 1.0) * (n - 1.0) / (n - k)
    return V, G


def cluster_car():
    car = pd.read_csv(os.path.join(PROC, "p3_car_hit.csv"), dtype={"Stkcd": str})
    ok = car[car.status == "ok"].copy()
    y = ok["car"].values.astype(float)
    n = len(y)
    mu = y.mean()
    u = y - mu
    event = ok["event_id"].values
    firm = ok["Stkcd"].values
    month = ok["event_date"].str[:7].values
    ss = float(n)       # 常数回归：Σx² = n
    out = dict(n=n, n_events=len(set(event)), n_firms=len(set(firm)), n_months=len(set(month)),
               mu=mu * 100.0, naive_se=y.std(ddof=1) / np.sqrt(n) * 100.0)
    out["t_naive"] = mu / (y.std(ddof=1) / np.sqrt(n))
    out["p_naive"] = norm_p(out["t_naive"])
    comp = {}
    for nm, g in [("event", event), ("firm", firm), ("month", month)]:
        v, G = cluster_var(u, ss, g, n, k=1)
        comp[nm] = v
        out[f"G_{nm}"] = G
        out[f"se_{nm}"] = np.sqrt(v) * 100.0
        out[f"t_{nm}"] = mu / np.sqrt(v)
        out[f"p_{nm}"] = norm_p(out[f"t_{nm}"])
    v_ef, _ = cluster_var(u, ss, pd.Series(event).astype(str) + "|" + pd.Series(firm).astype(str), n)
    v_em, _ = cluster_var(u, ss, pd.Series(event).astype(str) + "|" + pd.Series(month).astype(str), n)
    v_fm, _ = cluster_var(u, ss, pd.Series(firm).astype(str) + "|" + pd.Series(month).astype(str), n)
    v_efm, _ = cluster_var(u, ss, pd.Series(event).astype(str) + "|" + pd.Series(firm).astype(str) + "|" + pd.Series(month).astype(str), n)
    v3 = comp["event"] + comp["firm"] + comp["month"] - v_ef - v_em - v_fm + v_efm
    out["se_event_firm"] = np.sqrt(max(comp["event"] + comp["firm"] - v_ef, 0)) * 100
    out["se_3way"] = np.sqrt(v3) * 100.0
    out["t_3way"] = mu / np.sqrt(v3)
    out["p_3way"] = norm_p(out["t_3way"])
    df = pd.DataFrame([out])
    df.to_csv(os.path.join(OUT, "p5_inf_cluster_car.csv"), index=False, encoding="utf-8-sig")
    return df


def load_panel():
    F = pd.read_csv(os.path.join(PROC, "p3_factors_monthly.csv"), dtype={"Stkcd": str, "formation": str},
                    low_memory=False,
                    usecols=["formation", "Stkcd", "in_pool", "F_main", "z_ecar_main", "z_gprbeta", "mret_next"])
    T = F[(F["in_pool"] == True) & F["F_main"].notna() & F["mret_next"].notna()   # noqa: E712
          & (F["formation"] >= "2018-01-01") & (F["formation"] <= "2026-09-30")].copy()
    T["ym"] = T["formation"].str[:7]
    ev = pd.read_csv(os.path.join(ROOT, "docs", "event_calendar.csv"), dtype={"event_id": str})
    rel = ev[ev["category"].str.contains("entity_list|uflpa")].sort_values("event_date")
    rel_dates = [(r.event_id, str(r.event_date)[:10]) for r in rel.itertuples()]
    mend = pd.PeriodIndex(T["ym"] + "-01", freq="M").end_time.strftime("%Y-%m-%d")
    ep = np.empty(len(T), dtype=object)
    for m in T["ym"].unique():
        mm = str(pd.Period(m + "-01", freq="M").end_time.strftime("%Y-%m-%d"))
        lab = "E00"
        for eid, d in rel_dates:
            if d <= mm:
                lab = eid
            else:
                break
        ep[T["ym"].values == m] = lab
    T["event_epoch"] = ep
    return T


def panel_reg(T, x, label, spec):
    y = T["mret_next"].values.astype(float)
    ym = T["ym"].values
    firm = T["Stkcd"].values
    ep = T["event_epoch"].values
    dfx = pd.DataFrame({"ym": ym, "x": x, "y": y})
    g = dfx.groupby("ym")[["x", "y"]].transform("mean")
    xx = dfx["x"].values - g["x"].values
    yy = dfx["y"].values - g["y"].values
    n = len(xx)
    ss = float((xx * xx).sum())
    beta = float((xx * yy).sum() / ss)
    u = yy - beta * xx
    sc = xx * u
    hc0 = np.sqrt((sc ** 2).sum() / ss ** 2)
    hc1 = np.sqrt((sc ** 2).sum() * n / (n - 2) / ss ** 2)
    v_m, Gm = cluster_var(sc, ss, ym, n, k=2)
    v_f, Gf = cluster_var(sc, ss, firm, n, k=2)
    v_e, Ge = cluster_var(sc, ss, ep, n, k=2)
    v_mf, _ = cluster_var(sc, ss, pd.Series(ym).astype(str) + "|" + pd.Series(firm).astype(str), n, k=2)
    v_me, _ = cluster_var(sc, ss, pd.Series(ym).astype(str) + "|" + pd.Series(ep).astype(str), n, k=2)
    v_fe, _ = cluster_var(sc, ss, pd.Series(firm).astype(str) + "|" + pd.Series(ep).astype(str), n, k=2)
    v_mfe, _ = cluster_var(sc, ss, pd.Series(ym).astype(str) + "|" + pd.Series(firm).astype(str) + "|" + pd.Series(ep).astype(str), n, k=2)
    v2 = v_m + v_f - v_mf
    v3 = v_m + v_f + v_e - v_mf - v_me - v_fe + v_mfe
    row = dict(spec=spec, factor=label, n=n, n_months=Gm, n_firms=Gf, n_event_clusters=Ge,
               beta_pct_m=beta * 100.0,
               hc0_se_pct=hc0 * 100.0, t_hc0=beta / hc0,
               se_month_pct=np.sqrt(v_m) * 100.0, t_month=beta / np.sqrt(v_m),
               se_firm_pct=np.sqrt(v_f) * 100.0, t_firm=beta / np.sqrt(v_f),
               se_event_pct=np.sqrt(v_e) * 100.0, t_event=beta / np.sqrt(v_e),
               se_2way_mf_pct=np.sqrt(max(v2, 0)) * 100.0, t_2way_mf=beta / np.sqrt(v2) if v2 > 0 else np.nan,
               se_3way_pct=np.sqrt(max(v3, 1e-18)) * 100.0, t_3way=beta / np.sqrt(max(v3, 1e-18)),
               p_3way=norm_p(beta / np.sqrt(max(v3, 1e-18))))
    return row


def panel_tables(T):
    facs = [("F_main", "F_main"), ("E_CAR(z)", "z_ecar_main"), ("GPRβ(z)", "z_gprbeta")]
    rows = []
    for lab, col in facs:
        rows.append(panel_reg(T, T[col].values.astype(float), lab, "raw（因子原值，月内去均值）"))
    # 稳健性规格：月内 1/99 缩尾、月内秩（pct rank − 0.5）
    for lab, col in facs:
        s = T.groupby("ym")[col]
        w = s.transform(lambda v: v.clip(v.quantile(0.01), v.quantile(0.99)))
        rows.append(panel_reg(T, w.values.astype(float), lab, "win1/99（月内缩尾）"))
        r = s.rank(pct=True) - 0.5
        rows.append(panel_reg(T, r.values.astype(float), lab, "rank（月内秩 pct−0.5）"))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "p5_inf_cluster_panel.csv"), index=False, encoding="utf-8-sig")
    return df


# =====================================================================
# 4. BH-FDR 家族
# =====================================================================
def monthly_returns(nav):
    nav = nav.copy()
    nav["ym"] = nav["date"].str[:7]
    mend = nav.groupby("ym").tail(1).set_index("ym")
    cols = ["sel_main", "A_lowF", "B_lowPB", "C_div", "D_lowVol", "E_highF", "BM_000985",
            "BM_000300", "BM_000905", "BM_000922", "A_lowF_q1", "A_lowF_30"]
    r = mend[cols].astype(float)
    # 首月收益：以 2017-12-29 收盘 = 1.0 为基期（基准 nav[0] 已含 2018-01-02 当日收益；策略 nav[0]=1.0）
    r.loc[r.index[0]] = mend[cols].astype(float).iloc[0].values / 1.0 - 1.0
    r.iloc[1:] = mend[cols].astype(float).iloc[1:].values / mend[cols].astype(float).iloc[:-1].values - 1.0
    return r


def diff_tests(nav):
    r = monthly_returns(nav)
    comps = ["A_lowF", "B_lowPB", "C_div", "D_lowVol", "E_highF", "BM_000985",
             "A_lowF_q1", "A_lowF_30", "BM_000300", "BM_000905", "BM_000922"]
    rows = []
    for k in comps:
        d = (r["sel_main"] - r[k]).dropna()
        t = nw_t(d, 3)
        rows.append(dict(comparator=k, n_months=len(d), mean_diff_pct_m=d.mean() * 100.0,
                         ann_arith_diff_pct=d.mean() * 12 * 100.0, sd_pct_m=d.std(ddof=1) * 100.0,
                         nw_t=t, p_two_sided=norm_p(t)))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "p5_inf_diff_monthly.csv"), index=False, encoding="utf-8-sig")
    return df


def bhfdr_family(nav):
    OR = pd.read_csv(os.path.join(OUT, "p4_orth_summary.csv"))
    SUB = pd.read_csv(os.path.join(OUT, "p4_subperiod_summary.csv"))
    DIFF = diff_tests(nav).set_index("comparator")
    fam = []

    def add(group, item, est, t, p, member=True):
        fam.append(dict(group=group, item=item, estimate=est, t_stat=t, p_two_sided=p,
                        in_main=member))

    for _, r in OR[(OR["factor"] == "F_main") & (OR["control"] != "ALL6")].iterrows():
        add("正交 6 项（F_main）", f"F_main ⊥ {r['control']}", r["ic_mean"], r["nw_t"], norm_p(r["nw_t"]))
    for _, r in SUB[(SUB["factor"] == "F_main") & (SUB["period"].str.startswith(("2018", "2020", "2022", "2023")))].iterrows():
        add("分阶段 4 项（F_main）", f"F_main IC · {r['period']}", r["mean"], r["nw_t"], norm_p(r["nw_t"]))
    main_diffs = ["A_lowF", "B_lowPB", "C_div", "D_lowVol", "E_highF", "BM_000985", "A_lowF_q1", "A_lowF_30"]
    for k in ["A_lowF", "B_lowPB", "C_div", "D_lowVol", "E_highF", "BM_000985", "A_lowF_q1", "A_lowF_30"]:
        r = DIFF.loc[k]
        add("对照族收益差（主策略 − 对照，月度 NW(3)）", f"主策略 − {k}", r["mean_diff_pct_m"], r["nw_t"], r["p_two_sided"])
    df = pd.DataFrame(fam)
    q, rej = bh_fdr(df["p_two_sided"].values, q=0.10)
    df["q_bh"] = q
    df["reject_q10"] = rej
    df["component"] = np.where(df["group"].str.startswith("正交"), "orth6",
                               np.where(df["group"].str.startswith("分阶段"), "sub4", "diff8"))
    df = df[["component", "group", "item", "estimate", "t_stat", "p_two_sided", "q_bh", "reject_q10", "in_main"]]
    df.to_csv(os.path.join(OUT, "p5_inf_bhfdr.csv"), index=False, encoding="utf-8-sig")

    # ---- 敏感性家族 ----
    sens = []

    def sens_run(name, rows, note):
        d = pd.DataFrame(rows)
        qq, rr = bh_fdr(d["p"].values, q=0.10)
        sens.append(dict(family=name, m=len(d), min_p=d["p"].min(), min_q=float(qq.min()),
                         n_reject_q10=int(rr.sum()), min_item=d.loc[d["p"].idxmin(), "item"],
                         min_t=float(d.loc[d["p"].idxmin(), "t"]), note=note))

    # 21 项：主 18 + 其余 3 个基准收益差
    p21 = [dict(p=r["p_two_sided"], item=r["item"], t=r["t_stat"]) for _, r in df.iterrows()]
    for k in ["BM_000300", "BM_000905", "BM_000922"]:
        r = DIFF.loc[k]
        p21.append(dict(p=r["p_two_sided"], item=f"主策略 − {k}", t=r["nw_t"]))
    sens_run("sens21：主 18 + 其余 3 基准收益差", p21, "基准四指数全入多重检验家族")
    # 38 项：三因子 × 正交 6（18）+ 三因子 × 分阶段 4（12）+ 收益差 8
    p38 = []
    for _, r in OR[OR["control"] != "ALL6"].iterrows():
        p38.append(dict(p=norm_p(r["nw_t"]), item=f"{r['factor']} ⊥ {r['control']}", t=r["nw_t"]))
    for _, r in SUB[(SUB["factor"].isin(["F_main", "E_CAR(z)", "GPRβ(z)"])) &
                    (SUB["period"].str.startswith(("2018", "2020", "2022", "2023")))].iterrows():
        p38.append(dict(p=norm_p(r["nw_t"]), item=f"{r['factor']} IC · {r['period']}", t=r["nw_t"]))
    for k in main_diffs:
        r = DIFF.loc[k]
        p38.append(dict(p=r["p_two_sided"], item=f"主策略 − {k}", t=r["nw_t"]))
    sens_run("sens38：三因子正交 18 + 三因子分阶段 12 + 收益差 8", p38, "把成分因子与全部子区间一并纳入")
    sdf = pd.DataFrame(sens)
    sdf.to_csv(os.path.join(OUT, "p5_inf_bhfdr_sens.csv"), index=False, encoding="utf-8-sig")
    return df, sdf


# =====================================================================
# 5. 事前功效 MDE
# =====================================================================
def mde_table(nav):
    ic = pd.read_csv(os.path.join(OUT, "p4_ic_series.csv"), dtype={"ym": str})
    ls = pd.read_csv(os.path.join(OUT, "p4_layer_ls_series.csv"), dtype={"ym": str})
    f_ic = ic[ic.factor == "F_main"].set_index("ym")["ic"]
    f_ic_in = f_ic[(f_ic.index >= "2018-01") & (f_ic.index <= "2022-12")]
    l_ls = ls[ls.factor == "F_main"].set_index("ym")["ls"]
    l_in = l_ls[(l_ls.index >= "2018-01") & (l_ls.index <= "2022-12")]
    r = monthly_returns(nav)
    r_in = r.loc[(r.index >= "2018-01") & (r.index <= "2022-12")]
    rows = []

    def add(item, stat, T, sd, obs, unit, ann=None):
        mde = ZW * sd / np.sqrt(T)
        rows.append(dict(item=item, statistic=stat, T_months=T, sd=sd, z_sum=ZW, mde=mde,
                         mde_annualized=ann(mde) if ann else np.nan,
                         obs_mean=obs, abs_obs_over_mde=abs(obs) / mde if mde > 0 else np.nan, unit=unit))

    add("IC · F_main（样本内 T=60）", "月度 Rank IC", 60, f_ic_in.std(ddof=1), f_ic_in.mean(), "IC",
        ann=lambda m: m)   # IC 不做年化
    add("多空 Q5−Q1 · F_main（样本内 T=60）", "月均多空收益（小数）", 60, l_in.std(ddof=1), l_in.mean(), "月",
        ann=lambda m: (1 + m) ** 12 - 1)
    add("主策略 − 消融 A_lowF 月收益差（样本内 T=60）", "月均收益差（小数）", 60,
        (r_in["sel_main"] - r_in["A_lowF"]).std(ddof=1), (r_in["sel_main"] - r_in["A_lowF"]).mean(), "月",
        ann=lambda m: (1 + m) ** 12 - 1)
    add("主策略 − 对照 C 月收益差（样本内 T=60）", "月均收益差（小数）", 60,
        (r_in["sel_main"] - r_in["C_div"]).std(ddof=1), (r_in["sel_main"] - r_in["C_div"]).mean(), "月",
        ann=lambda m: (1 + m) ** 12 - 1)
    add("IC · F_main（全样本 T=104，参考）", "月度 Rank IC", 104, f_ic.std(ddof=1), f_ic.mean(), "IC",
        ann=lambda m: m)
    add("多空 Q5−Q1 · F_main（全样本 T=104，参考）", "月均多空收益（小数）", 104, l_ls.std(ddof=1), l_ls.mean(), "月",
        ann=lambda m: (1 + m) ** 12 - 1)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "p4_power_mde.csv"), index=False, encoding="utf-8-sig")
    return df


# =====================================================================
def main():
    nav = load_nav()
    print("== 1a. 事件块 Bootstrap：命中 CAR ==")
    car_b = bootstrap_car()
    print(car_b.round(4).to_string(index=False))

    print("\n== 1b. Q3 配对路径 Bootstrap ==")
    q3, merged, blocks = bootstrap_q3(nav)
    print("event-window merged blocks: %d (days %d) | all blocks: %d" % (
        len(merged), sum(b - a + 1 for a, b in merged), len(blocks)))
    cols = ["pair", "obs_d_mdd", "d_mdd_lo", "d_mdd_hi", "p_d_mdd_lt0",
            "obs_d_calmar", "d_calmar_lo", "d_calmar_hi", "p_d_calmar_gt0",
            "obs_d_ann", "d_ann_lo", "d_ann_hi"]
    print(q3[cols].round(4).to_string(index=False))

    print("\n== 2. SPA ==")
    spa, spam = run_spa(nav)
    print(spa[["period", "family", "direction", "p_rc", "p_stepm_max", "best_member", "best_t"]].round(3).to_string(index=False))

    print("\n== 3a. 三层聚类：命中 CAR 均值 ==")
    cc = cluster_car()
    print(cc.round(4).to_string(index=False))

    print("\n== 3b. 三层聚类：公司-月面板斜率 ==")
    T = load_panel()
    print("panel obs %d months %d firms %d event_epochs %d" % (
        len(T), T.ym.nunique(), T.Stkcd.nunique(), T.event_epoch.nunique()))
    cp = panel_tables(T)
    print(cp[["spec", "factor", "beta_pct_m", "t_hc0", "t_month", "t_firm", "t_event", "t_2way_mf", "t_3way"]].round(3).to_string(index=False))

    print("\n== 4. BH-FDR ==")
    bh, bhs = bhfdr_family(nav)
    print(bh.round(4).to_string(index=False))
    print(bhs.round(4).to_string(index=False))

    print("\n== 5. MDE ==")
    mde = mde_table(nav)
    print(mde.round(4).to_string(index=False))

    # 14 个触发事件之外的事件窗块基础统计
    pd.DataFrame(SEED_LEDGER).to_csv(os.path.join(OUT, "p5_inf_seed_ledger.csv"), index=False, encoding="utf-8-sig")
    print("\nseed ledger:\n", pd.DataFrame(SEED_LEDGER).to_string(index=False))
    print("\nDONE")


if __name__ == "__main__":
    main()
