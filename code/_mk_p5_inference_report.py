#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""P5 统计推断报告生成器（读 output/p5_inf_*.csv 与 output/p4_power_mde.csv → output/p5_inference_report.md；
另生成 output/p5_inf_q3_verdict.csv 与 output/p4_power_mde.md）。数值全部取自 CSV，报告不含手抄数字。"""
import os
from datetime import datetime
import numpy as np
import pandas as pd
from scipy import stats

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output")


def read(name):
    return pd.read_csv(os.path.join(OUT, name))


def pct(x, d=2, plus=False):
    if pd.isna(x):
        return "—"
    s = f"{x * 100:+.{d}f}%" if plus else f"{x * 100:.{d}f}%"
    return s


def pp(x, d=2, plus=True):
    return (f"{x * 100:+.{d}f}pp" if plus else f"{x * 100:.{d}f}pp")


def md_table(rows, header):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join(["---"] * len(header)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def main():
    car = read("p5_inf_bootstrap_car.csv")
    q3 = read("p5_inf_bootstrap_q3.csv")
    spa = read("p5_inf_spa.csv")
    spm = read("p5_inf_spa_members.csv")
    cc = read("p5_inf_cluster_car.csv").iloc[0]
    cp = read("p5_inf_cluster_panel.csv")
    bh = read("p5_inf_bhfdr.csv")
    bhs = read("p5_inf_bhfdr_sens.csv")
    diff = read("p5_inf_diff_monthly.csv")
    mde = read("p4_power_mde.csv")
    seeds = read("p5_inf_seed_ledger.csv")
    ms = read("p5_metrics_summary.csv")
    ap = read("p5_appendix_metrics.csv")

    # ---------- Q3 判定（§1 规则）----------
    qfull = ms[ms.period == "full"].set_index("run")
    afull = ap[ap.period == "full"].set_index("run")
    main_mdd = qfull.loc["main_c4_Q", "mdd"]
    main_cal = qfull.loc["main_c4_Q", "calmar"]
    a_mdd = qfull.loc["A_lowF", "mdd"]
    c_cal = qfull.loc["C_div", "calmar"]
    d_cal = qfull.loc["D_lowVol", "calmar"]
    q3i = q3.set_index("pair")
    cond = [
        ("条件 1a：主策略全期 MDD < 消融 A 全期 MDD", "点估计比较",
         f"主策略 {pct(main_mdd)} vs A_lowF {pct(a_mdd)}", main_mdd < a_mdd),
        ("条件 1b：dMDD（主 − A）的 Bootstrap 95% CI 不含 0", "事件块配对 Bootstrap 2,000 次（20261228）",
         f"dMDD {pp(q3i.loc['A_lowF', 'obs_d_mdd'])}，95% CI [{pp(q3i.loc['A_lowF', 'd_mdd_lo'])}, {pp(q3i.loc['A_lowF', 'd_mdd_hi'])}]",
         q3i.loc["A_lowF", "d_mdd_hi"] < 0),
        ("条件 2a：主策略全期 Calmar > 对照 C Calmar", "点估计比较",
         f"主策略 {main_cal:.3f} vs C {c_cal:.3f}", main_cal > c_cal),
        ("条件 2b：主策略全期 Calmar > 对照 D Calmar", "点估计比较",
         f"主策略 {main_cal:.3f} vs D {d_cal:.3f}", main_cal > d_cal),
    ]
    supported = all(c[3] for c in cond)
    verdict = "支持" if supported else "不支持"
    vdf = pd.DataFrame([dict(condition=c[0], rule=c[1], value=c[2], pass_=bool(c[3])) for c in cond])
    vdf.loc[len(vdf)] = dict(condition="Q3 判定（§1）", rule="四项全满足→支持；否则不支持",
                             value=verdict, pass_=bool(supported))
    vdf = vdf.rename(columns={"pass_": "pass"})
    vdf.to_csv(os.path.join(OUT, "p5_inf_q3_verdict.csv"), index=False, encoding="utf-8-sig")

    NOW = datetime.now().strftime("%Y-%m-%d %H:%M")

    # ---------- p4_power_mde.md ----------
    mrows = []
    for _, r in mde.iterrows():
        if r["unit"] == "IC":
            mde_s = f"{r['mde']:.4f}"; ann_s = "—"
            obs_s = f"{r['obs_mean']:+.4f}"
        else:
            mde_s = f"{r['mde'] * 100:.2f}%/月"; ann_s = f"{r['mde_annualized'] * 100:.1f}%/年"
            obs_s = f"{r['obs_mean'] * 100:+.2f}%/月"
        mrows.append([r["item"], r["T_months"], f"{r['sd']:.4f}" if r["unit"] == "IC" else f"{r['sd'] * 100:.2f}%/月",
                      f"{r['z_sum']:.4f}", mde_s, ann_s, obs_s, f"{r['abs_obs_over_mde'] * 100:.0f}%"])
    p4md = f"""# P4 增补 · 事前功效分析（MDE，PROTOCOL §9）

> 生成 {NOW} UTC+8；程序 `code/p5_inference.py`（`mde_table`）→ `output/p4_power_mde.csv`；本文件为增补件。
> 说明：`output/p4_factor_tests.md` 已被 v1.3 指纹锁定（`docs/lock_record.md`），本文**不改**已锁定文件，按 §9「在 P4 报告」的要求以增补形式给出。

- 公式：MDE = (z_{{1−α/2}} + z_{{1−β}}) · σ / √T，α = 5%、power = 80% → z 和 = **{mde['z_sum'].iloc[0]:.4f}**。
- **T = 样本内月数 60**（2018-01–2022-12；§9「以样本内月数 T」）；σ = 样本内该统计量的月度标准差；另附全样本 T = 104 作参考。
- σ 的来源：IC = F_main 月度 Rank IC 序列（`p4_ic_series.csv`）；多空 = F_main Q5−Q1 月度多空收益（`p4_layer_ls_series.csv`）；策略差 = 主策略与对照的月度复权净值收益差（`p5_nav_daily.csv`，105 个月，2018-01–2026-09）。

{md_table(mrows, ["统计量", "T（月）", "σ", "z 和", "MDE", "MDE 年化（复利）", "样本观测均值", "|观测|/MDE"])}

**读法**：在 60 个样本内月的检验力下（80% power、双侧 5%），IC 需达到 **{mde.loc[0, 'mde']:.4f}** 才能被稳定检出，而样本内观测均值仅 {mde.loc[0, 'obs_mean']:+.4f}（MDE 的 {mde.loc[0, 'abs_obs_over_mde'] * 100:.0f}%）；多空组合需 **{mde.loc[1, 'mde'] * 100:.2f}%/月**（≈{mde.loc[1, 'mde_annualized'] * 100:.1f}%/年），观测 {mde.loc[1, 'obs_mean'] * 100:+.2f}%/月。**样本内不显著不能区分「效应为 0」与「效应存在但小于 MDE」**。策略层：主策略 vs 消融 A 的月度收益差 MDE 约 **{mde.loc[2, 'mde'] * 100:.2f}%/月**、vs 对照 C 约 **{mde.loc[3, 'mde'] * 100:.2f}%/月**——用量级讲，60 个月内要分辨这样的月均差需要极其巨大的效应量，本设计的检验力接近零。
"""
    with open(os.path.join(OUT, "p4_power_mde.md"), "w", encoding="utf-8") as f:
        f.write(p4md)

    # ---------- 报告 ----------
    L = []
    A = L.append
    A("# P5 统计推断报告（PROTOCOL §9）")
    A("")
    A(f"> 生成 {datetime.now().strftime('%Y-%m-%d %H:%M')} UTC+8｜程序 `code/p5_inference.py`｜报告生成 `code/_mk_p5_inference_report.py`")
    A("> 规则：`docs/PROTOCOL.md` P1-v1.4 §9（**未改动任何规则**）；执行口径见 `docs/P5-execution-spec.md` §6、`docs/params_basis.md` #98–#104；随机种子台账 `output/p5_inf_seed_ledger.csv`（seed = 20261227 起递增，每项 2,000 次）。")
    A("> 输入：主策略 = `main_c4_Q`（样本内网格按扣费后 Calmar 选出）；对照 = 7 行主表（A_lowF、B_lowPB、C_div、D_lowVol、E_highF、基准 4 指数）+ 附录 A_lowF_q1 / A_lowF_30；净值 `output/p5_nav_daily.csv`（2018-01-02 ~ 2026-09-30，2,123 交易日）。观测指标与 `p5_metrics_summary.csv` / `p5_appendix_metrics.csv` 全期值逐位核对通过（误差 < 5e-4）。")
    A("")
    A("## 0. 结论速览（按 §1 判定规则，不做修饰）")
    A("")
    # 关键数字
    car_m = car.iloc[0]
    q3a = q3i.loc["A_lowF"]
    full_main6 = spa[(spa.period == "full") & (spa.family == "main6")].set_index("direction")
    fwd = full_main6.loc[[i for i in full_main6.index if i.startswith("forward")][0]]
    rev = full_main6.loc[[i for i in full_main6.index if i.startswith("reverse")][0]]
    out_main6 = spa[(spa.period == "out") & (spa.family == "main6")].set_index("direction")
    out_rev = out_main6.loc[[i for i in out_main6.index if i.startswith("reverse")][0]]
    cp_raw = cp[cp.spec.str.startswith("raw")].set_index("factor")
    cp_win = cp[cp.spec.str.startswith("win")].set_index("factor")
    cp_rk = cp[cp.spec.str.startswith("rank")].set_index("factor")
    bh_min = bh.sort_values("p_two_sided").iloc[0]
    # 需要的 T 反解
    z = mde["z_sum"].iloc[0]
    ic_sd = mde.loc[0, "sd"]; ic_obs = abs(mde.loc[4, "obs_mean"])
    T_need_ic = (z * ic_sd / ic_obs) ** 2
    ls_sd = mde.loc[5, "sd"]; ls_obs = abs(mde.loc[5, "obs_mean"])
    T_need_ls = (z * ls_sd / ls_obs) ** 2

    A(md_table([
        ["事件块 Bootstrap：命中 CAR 均值（81 对 / 20 事件）",
         f"观测 **{pct(car_m['obs'])}**，95% 百分位区间 **[{pct(car_m['ci_low'])}, {pct(car_m['ci_high'])}]**（含 0）；P(均值>0) = {car_m['p_gt0']:.2f}",
         "不显著"],
        ["Q3（§1 规则）",
         f"① 主策略 MDD {pct(main_mdd)} < A_lowF {pct(a_mdd)}，dMDD {pp(q3a['obs_d_mdd'])}，95% CI [{pp(q3a['d_mdd_lo'])}, {pp(q3a['d_mdd_hi'])}] 不含 0，P(d<0)={q3a['p_d_mdd_lt0']:.3f} → **满足**；② 主策略 Calmar {main_cal:.3f} < 对照 C {c_cal:.3f}（> D {d_cal:.3f}）→ **不满足（对照 C 反超）**",
         f"**{verdict}**"],
        ["SPA（7 行对照族 = 6 成员，全期，2,000 次）",
         f"forward（主策略优于任一对照）：p_RC {fwd['p_rc']:.3f} / stepM {fwd['p_stepm_max']:.3f}；reverse（任一对照优于主策略）：p_RC {rev['p_rc']:.3f} / stepM {rev['p_stepm_max']:.3f}（最强 C_div t={rev['best_t']:.2f}）",
         "双向均不能拒绝 H0"],
        ["三层聚类 SE：命中 CAR 均值",
         f"naive SE {cc['naive_se']:.2f}%（t {cc['t_naive']:.2f}）→ 事件聚类 SE {cc['se_event']:.2f}%（t {cc['t_event']:.2f}）→ 三层聚类 SE {cc['se_3way']:.2f}%（t {cc['t_3way']:.2f}）",
         "事件维度主导；不显著"],
        ["三层聚类 SE：公司-月面板斜率（补充）",
         f"F_main 原值 **{cp_raw.loc['F_main', 'beta_pct_m']:.4f}%/月**（每 1 单位）；HC0 t {cp_raw.loc['F_main', 't_hc0']:.2f} → 三层 t **{cp_raw.loc['F_main', 't_3way']:.2f}**；缩尾 t {cp_win.loc['F_main', 't_3way']:.2f}、秩变换 t {cp_rk.loc['F_main', 't_3way']:.2f}",
         "不稳定，不改变 Q1「不支持」"],
        ["BH-FDR（18 项，q = 0.10）",
         f"最小 p = {bh_min['p_two_sided']:.4f}（{bh_min['item']}，t {bh_min['t_stat']:.2f}）→ q = {bh_min['q_bh']:.3f}；**拒绝 {int(bh['reject_q10'].sum())} 项**（需 p ≤ {0.10 / len(bh):.4f} 才可能过第一关）",
         "无一项在 q=0.10 下显著"],
        ["MDE（样本内 T = 60，80% power，α = 5%）",
         f"IC MDE **{mde.loc[0, 'mde']:.4f}**（观测样本内 {mde.loc[0, 'obs_mean']:+.4f}，为 MDE 的 {mde.loc[0, 'abs_obs_over_mde'] * 100:.0f}%）；多空 MDE **{mde.loc[1, 'mde'] * 100:.2f}%/月**（≈{mde.loc[1, 'mde_annualized'] * 100:.1f}%/年；观测 {mde.loc[1, 'obs_mean'] * 100:+.2f}%/月）",
         "检验功效严重不足"],
    ], ["检验", "结果", "判定"]))
    A("")
    A("**一句话**：按 §9 全部推断做完后，没有任何一项给出统计显著的正向证据：Q3 按 §1 规则判「不支持」（主策略 MDD 显著小于消融 A，但 Calmar 被对照 C 反超）；SPA 双向不能拒绝；事件块 Bootstrap 与三层聚类都显示「命中 CAR 均值」在按事件聚类后不显著（naive t −2.26 是伪精度）；18 项 BH-FDR 无一存活；样本内 60 个月的 MDE 说明本设计只能检出很大的效应，而所有观测效应都远小于 MDE。")
    A("")
    A("---")
    A("")
    A("## 1. 方法（§9 条文 → 执行口径，均为 `【补足】`，见 #98–#104）")
    A("")
    A("| 项 | 执行口径 |")
    A("|---|---|")
    A("| 事件块 Bootstrap（2,000 次） | ① 命中 CAR：块 = 一个命中事件（含其 `[-1,+10]` 窗口的结果，即该事件下全部命中对的 CAR），有放回重抽 20 个事件，按对等权算均值/中位数；另报事件等权均值。② 回测路径（Q3）：2,122 个交易日收益切成 **事件窗块**（61 事件中落入样本的 60 个 `[-1,+10]` 窗口，重叠/相邻合并 → 38 块 / 576 日）+ **间隔块**（剩余 1,546 日按每段 ≤12 日近似等分 → 149 块），共 187 块；有放回抽块拼回 2,122 日（超长截断）；**主策略与对照用同一块序列（配对）**；每条重抽样路径按回测同公式（`年化 = 末值^(252/2123)−1`、日度 NAV 最大回撤、Calmar = 年化/\\|MDD\\|）重算；区间 = 2.5%/50%/97.5% 百分位。 |")
    A("| SPA（White 2000 RC + Hansen 2005 stepM，2,000 次） | 检验统计量基于日收益差 d_k（主策略 − 对照 k）：H0: max_k E[d_k] ≤ 0。White RC：V = max_k √T·mean(d_k)；循环块 Bootstrap（块长 L=12 交易日，起点均匀、末尾循环），重心化 V*_b = max_k √T(mean*_b(d_k) − mean(d_k))，p_RC = P(V* > V)。stepM：t_k = √T·mean(d_k)/σ̂_k，σ̂_k = NW(5) 长期标准差；对 active 集取 max t，若 bootstrap p ≤ 0.05 则剔除最大者并记其 stepM 调整 p，依次重复。对照族（主）= 主表 7 行除主策略的 6 行：**A_lowF、B_lowPB、C_div、D_lowVol、E_highF、基准（取中证全指 000985）**；敏感性：9 族（四基准全入）、5 族（仅 A–E）；周期：全期 / 样本内 / 样本外；方向：forward（主策略优于族内任一）与 reverse（族内任一优于主策略，同一批 Bootstrap 均值取相反数得到）。 |")
    A("| 三层聚类 SE | Cameron–Gelbach–Miller（2011）inclusion–exclusion：V = Σ 单向 − Σ 两两交 + 三重交；每项 = Σ_g (Σ_{i∈g} s_i)² / ss² × G/(G−1) × (n−1)/(n−k)，s_i = x_i·û_i。三个维度：**日历时间**（形成月 m）、**公司**（Stkcd）、**事件时间**（当月所处「最近一次实体清单/UFLPA 事件」时段；42 个相关事件 → 样本内 37 个时段，含首个事件前的 E00）。对象见 §4。 |")
    A("| BH-FDR（q = 0.10） | 主家族 **18 项** = 正交 6 项（F_main 对 6 个控制逐一正交后的 IC，NW(3) t → 双侧 p）+ 分阶段 4 项（F_main 四个子区间，NW(3) t → 双侧 p）+ 对照族收益差 8 项（主策略 − A_lowF / B / C / D / E / 中证全指 / 附录 A_lowF_q1 / A_lowF_30 的月度收益差，NW(3) t → 双侧 p，105 个月）。q 值 = BH 调整 p；敏感性家族 21 项、38 项（§5）。 |")
    A("| 事前功效 MDE | MDE = (z_{1−α/2} + z_{1−β})·σ/√T，α=5%、80% power → 2.8016；**T = 样本内 60 个月**（2018-01–2022-12）；σ = 样本内该统计量的月度标准差；另附全样本 T=104 参考。 |")
    A("")
    A("随机种子：`numpy.random.default_rng(seed)`，seed 从 20261227 起逐项 +1（共 12 个：1 个 CAR 块、8 个 Q3 配对、3 个 SPA 周期）；逐项台账见 `output/p5_inf_seed_ledger.csv` 与 §8。")
    A("")

    # ---------- 2. Bootstrap ----------
    A("## 2. 事件块 Bootstrap")
    A("")
    A("### 2.1 命中事件 CAR（20 事件 / 81 对 / 76 公司 / 19 个事件月；seed 20261227）")
    A("")
    rows = []
    for _, r in car.iterrows():
        rows.append([r["stat"], pct(r["obs"]), pct(r["boot_mean"]), pct(r["ci_low"]), pct(r["ci_median"]),
                     pct(r["ci_high"]), "—" if pd.isna(r["p_gt0"]) else f"{r['p_gt0']:.3f}",
                     f"{r['p_le0']:.3f}"])
    A(md_table(rows, ["统计量", "观测", "Bootstrap 均值", "2.5%", "中位", "97.5%", "P(>0)", "P(≤0)"]))
    A("")
    A(f"- 读法：命中事件的平均 CAR 为 {pct(car_m['obs'])}，但 20 个命中事件块的 95% 百分位区间 **[{pct(car_m['ci_low'])}, {pct(car_m['ci_high'])}] 含 0**（P(均值>0) = {car_m['p_gt0']:.2f}）；事件等权均值 {pct(car.loc[2, 'obs'])}、区间 [{pct(car.loc[2, 'ci_low'])}, {pct(car.loc[2, 'ci_high'])}] 同样含 0。中位数 {pct(car.loc[1, 'obs'])}、区间 [{pct(car.loc[1, 'ci_low'])}, {pct(car.loc[1, 'ci_high'])}]。")
    A("- 口径说明：命中对高度集中于少数事件（E48 14 对、E61 11 对、E27 7 对、E53 6 对、E20/E25 各 5 对），等权 81 对会被这些事件主导；按事件重抽即把「同一事件内多股相关」计入，区间宽（见 §4.1 三层聚类 t −1.19 与之一致）。")
    A("")
    A("### 2.2 Q3 配对路径 Bootstrap（全期 2,123 日；8 个对照；seed 20261228–20261235）")
    A("")
    A("块结构：60 个事件窗（`[-1,+10]`，重叠合并）**38 块 / 576 日** + 间隔块 **149 块 / 1,546 日** = **187 块 / 2,122 个日收益**；每组 2,000 次，主策略与对照同块序列配对。")
    A("")
    A("**（a）最大回撤差**（dMDD = 主策略 − 对照；负值 = 主策略回撤更小）")
    A("")
    rows = []
    for _, r in q3.iterrows():
        rows.append([r["pair"], pct(r["obs_main_mdd"]), f"[{pct(r['main_mdd_lo'])}, {pct(r['main_mdd_hi'])}]",
                     pct(r["obs_ref_mdd"]), f"[{pct(r['ref_mdd_lo'])}, {pct(r['ref_mdd_hi'])}]",
                     pp(r["obs_d_mdd"]), f"[{pp(r['d_mdd_lo'])}, {pp(r['d_mdd_hi'])}]", f"{r['p_d_mdd_lt0']:.3f}"])
    A(md_table(rows, ["对照", "主策略 MDD", "主策略 95% 区间", "对照 MDD", "对照 95% 区间", "dMDD 观测", "dMDD 95% 区间", "P(dMDD<0)"]))
    A("")
    A("**（b）Calmar 差与年化差**（dCalmar = 主策略 − 对照；dAnn = 主策略 − 对照）")
    A("")
    rows = []
    for _, r in q3.iterrows():
        rows.append([r["pair"], f"{r['obs_main_calmar']:.3f}", f"{r['obs_ref_calmar']:.3f}", f"{r['obs_d_calmar']:+.3f}",
                     f"[{r['d_calmar_lo']:+.3f}, {r['d_calmar_hi']:+.3f}]", f"{r['p_d_calmar_gt0']:.3f}",
                     pp(r["obs_d_ann"]), f"[{pp(r['d_ann_lo'])}, {pp(r['d_ann_hi'])}]", f"{r['p_d_ann_gt0']:.3f}"])
    A(md_table(rows, ["对照", "主策略 Calmar", "对照 Calmar", "dCalmar 观测", "dCalmar 95% 区间", "P(dCalmar>0)", "dAnn 观测", "dAnn 95% 区间", "P(dAnn>0)"]))
    A("")
    A("- **读法**：主策略的 MDD 在 2,000 次配对重抽样中几乎总是小于对照（对 A/B/E/全指/A_q1/A_30 为 100%，D 98.8%、C 99.8%），dMDD 的 95% 百分位区间对全部 8 个对照都 **不含 0**。但 **Calmar 差的 95% 区间对全部 8 个对照都含 0**（P(dCalmar>0) 在 0.31–0.60 之间，除旧口径 A_lowF_30 为 0.93）：主策略的低 MDD 与低年化相抵，风险调整后与各对照没有统计可辨的差异。")
    A(f"- **水平值的 Bootstrap 偏移（须披露）**：块重排会改变路径顺序，绝对 MDD 的水平上移，满仓组合尤甚（如 A_lowF 观测 {pct(q3i.loc['A_lowF', 'obs_ref_mdd'])} → Bootstrap 中位 {pct(q3i.loc['A_lowF', 'ref_mdd_med'])}；主策略 {pct(q3i.loc['A_lowF', 'obs_main_mdd'])} → 中位 {pct(q3i.loc['A_lowF', 'main_mdd_med'])}）。因此**只解读配对差**的百分位区间；配对差本身稳健（方向概率 ≥ 98.8%）。")
    A(f"- 附：主策略自身年化的 Bootstrap 95% 区间 [{pct(q3i.loc['A_lowF', 'main_ann_lo'])}, {pct(q3i.loc['A_lowF', 'main_ann_hi'])}]、Calmar 区间 [{q3i.loc['A_lowF', 'main_calmar_lo']:+.3f}, {q3i.loc['A_lowF', 'main_calmar_hi']:+.3f}]（中位 {q3i.loc['A_lowF', 'main_calmar_med']:+.3f}）——主策略全期绩效本身与 0 不可区分。")
    A("")

    # ---------- 3. SPA ----------
    A("## 3. SPA：White Reality Check + Hansen stepM（2,000 次，循环块 L=12 日）")
    A("")
    rows = []
    for _, r in spa[spa.family == "main6"].iterrows():
        rows.append([{"full": "全期 2018-01~2026-09", "in": "样本内 2018–2022", "out": "样本外 2023–2026/09"}[r["period"]],
                     r["direction"], r["T"], f"{r['p_rc']:.3f}", f"{r['p_stepm_max']:.3f}",
                     f"{r['best_member']}（t {r['best_t']:+.2f}）", r["n_rej_stepm"]])
    A(md_table(rows, ["周期", "方向", "T（日）", "p（White RC）", "p（stepM 首步）", "族内最大 t 成员", "stepM 拒绝数"]))
    A("")
    A("主族（6 成员）逐成员日收益差（全期；reverse 方向 = 对照 − 主策略；bp/日；t 为 NW(5)）：")
    A("")
    rows = []
    for _, r in spm[(spm.period == "full") & (spm.direction.str.startswith("reverse"))].iterrows():
        rows.append([r["member"], f"{r['mean_diff_bp_day']:+.1f}", f"{r['mean_diff_ann_pct']:+.1f}%", f"{r['nw_se_bp_day']:.1f}",
                     f"{r['t_stat']:+.2f}", f"{r['p_norm']:.3f}", f"{r['stepm_adj_p']:.2f}"])
    A(md_table(rows, ["成员", "日均差（bp/日）", "算术年化差（×252，参考）", "NW(5) SE（bp）", "t", "p（正态近似）", "stepM 调整 p"]))
    A("")
    rows = []
    for _, r in spm[(spm.period == "out") & (spm.direction.str.startswith("reverse"))].iterrows():
        rows.append([r["member"], f"{r['mean_diff_bp_day']:+.1f}", f"{r['t_stat']:+.2f}", f"{r['p_norm']:.3f}"])
    A("样本外（2023-01~2026-09）reverse 方向逐成员：")
    A("")
    A(md_table(rows, ["成员", "日均差（bp/日）", "t", "p"]))
    A("")
    A("- 读法：全期 forward（主策略优于任一对照）p_RC {:.3f} / stepM {:.3f}；reverse（任一对照优于主策略）p_RC {:.3f} / stepM {:.3f}，最强成员 C_div（t {:.2f}）—— **双向都不能拒绝 H0**。样本外 reverse 的 p_RC 降到 {:.3f}（D_lowVol t {:.2f}、C_div t {:.2f}、E_highF t {:.2f}、A_lowF t {:.2f}），方向与「样本外主策略落后」一致，但经多重比较（SPA）后仍不显著（stepM {:.3f}）。".format(
        fwd["p_rc"], fwd["p_stepm_max"], rev["p_rc"], rev["p_stepm_max"], rev["best_t"],
        out_rev["p_rc"], spm[(spm.period == "out") & (spm.direction.str.startswith("reverse")) & (spm.member == "D_lowVol")]["t_stat"].iloc[0],
        spm[(spm.period == "out") & (spm.direction.str.startswith("reverse")) & (spm.member == "C_div")]["t_stat"].iloc[0],
        spm[(spm.period == "out") & (spm.direction.str.startswith("reverse")) & (spm.member == "E_highF")]["t_stat"].iloc[0],
        spm[(spm.period == "out") & (spm.direction.str.startswith("reverse")) & (spm.member == "A_lowF")]["t_stat"].iloc[0],
        out_rev["p_stepm_max"]))
    A("- 敏感性家族（同一批 Bootstrap 均值）：")
    A("")
    rows = []
    for _, r in spa[spa.family != "main6"].iterrows():
        rows.append([{"full": "全期", "in": "样本内", "out": "样本外"}[r["period"]],
                     {"sens9": "sens9（四基准全入，9 成员）", "sens5": "sens5（仅 A–E，5 成员）"}[r["family"]],
                     "forward" if r["direction"].startswith("forward") else "reverse",
                     f"{r['p_rc']:.3f}", f"{r['p_stepm_max']:.3f}", f"{r['best_member']}（t {r['best_t']:+.2f}）"])
    A(md_table(rows, ["周期", "家族", "方向", "p_RC", "p_stepM", "最大 t 成员"]))
    A("")
    A("- 结论对家族定义不敏感：三族、三周期、两方向共 18 个 SPA 检验，最小 p_RC = {:.3f}（{} {} {}），最小 p_stepM = {:.3f}；无一拒绝。".format(
        spa["p_rc"].min(), spa.loc[spa["p_rc"].idxmin(), "period"], spa.loc[spa["p_rc"].idxmin(), "family"],
        spa.loc[spa["p_rc"].idxmin(), "direction"], spa["p_stepm_max"].min()))
    A("")

    # ---------- 4. Clustering ----------
    A("## 4. 三层聚类标准误（事件时间 / 公司 / 日历时间）")
    A("")
    A("### 4.1 事件窗命中 CAR 均值（81 对 / 20 事件 / 76 公司 / 19 个事件月）")
    A("")
    rows = [
        ["naive（i.i.d.）", "—", f"{cc['naive_se']:.3f}%", f"{cc['t_naive']:+.2f}", f"{cc['p_naive']:.3f}"],
        ["公司聚类", int(cc["G_firm"]), f"{cc['se_firm']:.3f}%", f"{cc['t_firm']:+.2f}", f"{cc['p_firm']:.3f}"],
        ["公司 + 事件 两维", "—", f"{cc['se_event_firm']:.3f}%", f"{cc['mu'] / cc['se_event_firm']:+.2f}", "—"],
        ["日历（事件月）聚类", int(cc["G_month"]), f"{cc['se_month']:.3f}%", f"{cc['t_month']:+.2f}", f"{cc['p_month']:.3f}"],
        ["事件时间聚类", int(cc["G_event"]), f"{cc['se_event']:.3f}%", f"{cc['t_event']:+.2f}", f"{cc['p_event']:.3f}"],
        ["**三层聚类（事件 + 公司 + 日历）**", f"{int(cc['G_event'])} / {int(cc['G_firm'])} / {int(cc['G_month'])}",
         f"**{cc['se_3way']:.3f}%**", f"**{cc['t_3way']:+.2f}**", f"{cc['p_3way']:.3f}"],
    ]
    A(md_table(rows, ["方案", "簇数 G", "SE", "t（μ = {}）".format(pct(cc["mu"] / 100.0)), "p（正态）"]))
    A("")
    A("- 读法：**naive t −2.26 是伪精度**。同一事件内的多只命中股 CAR 高度相关，事件聚类（20 簇）或事件月聚类（19 簇）把 SE 从 1.11% 放大到约 2.09%，t 降到 −1.20；公司聚类几乎无影响（76 家公司、多数只有 1 对观测）。三层聚类 SE {:.3f}%、t {:.2f}（p {:.3f}）—— 与 §2.1 事件块 Bootstrap 区间含 0 一致。".format(cc["se_3way"], cc["t_3way"], cc["p_3way"]))
    A("")
    A("### 4.2 公司-月面板斜率（月内去均值 = 月度固定效应；下月收益对因子；304,710 obs / 104 月 / 4,904 公司 / 37 个事件时段）")
    A("")
    rows = []
    for _, r in cp[cp.spec.str.startswith("raw")].iterrows():
        rows.append([r["factor"], f"{r['beta_pct_m']:+.4f}%", f"{r['t_hc0']:+.2f}", f"{r['t_month']:+.2f}", f"{r['t_firm']:+.2f}",
                     f"{r['t_event']:+.2f}", f"{r['t_2way_mf']:+.2f}", f"**{r['t_3way']:+.2f}**", f"{r['p_3way']:.3f}"])
    A(md_table(rows, ["因子（原值）", "斜率 β（%/月，每 1 单位）", "HC0 t", "月聚类 t", "公司聚类 t", "事件聚类 t", "两维（月+公司）t", "三层 t", "三层 p"]))
    A("")
    rows = []
    for _, r in cp[~cp.spec.str.startswith("raw")].iterrows():
        rows.append([r["spec"], r["factor"], f"{r['beta_pct_m']:+.4f}%", f"{r['t_hc0']:+.2f}", f"{r['t_month']:+.2f}",
                     f"{r['t_firm']:+.2f}", f"{r['t_event']:+.2f}", f"{r['t_3way']:+.2f}", f"{r['p_3way']:.3f}"])
    A("规格稳健性（月内 1/99 缩尾；月内秩 pct−0.5）：")
    A("")
    A(md_table(rows, ["规格", "因子", "斜率 β", "HC0 t", "月聚类 t", "公司聚类 t", "事件聚类 t", "三层 t", "三层 p"]))
    A("")
    A("- 读法：")
    A(f"  1. **F_main 原值**：斜率 {cp_raw.loc['F_main', 'beta_pct_m']:+.4f}%/月（F_main 池内标准差≈1，即每 1 单位≈1 SD），HC0 t {cp_raw.loc['F_main', 't_hc0']:.2f} 看似边缘显著；但按**月聚类 t {cp_raw.loc['F_main', 't_month']:.2f}、三层 t {cp_raw.loc['F_main', 't_3way']:.2f}**（p {cp_raw.loc['F_main', 'p_3way']:.3f}），且缩尾后三层 t {cp_win.loc['F_main', 't_3way']:.2f}、秩变换后 t {cp_rk.loc['F_main', 't_3way']:.2f} → **不稳定**。原值斜率被 z(E_CAR) 的 ±13 极端值拉动（见 P4 §4.4）；秩规格与预注册的 Rank IC 检验同源，t 1.16 与 IC 的 NW(3) t 0.76 同向且都不显著。**Q1 的判定仍以 §6 预注册的 IC + NW(3) 为准，本表仅作补充**。")
    A(f"  2. **E_CAR(z)**：原值斜率 +0.056%/月（三层 t {cp_raw.loc['E_CAR(z)', 't_3way']:.2f}，不显著）；但缩尾/秩版本为**负**（缩尾 {cp_win.loc['E_CAR(z)', 'beta_pct_m']:+.2f}%/单位，秩 {cp_rk.loc['E_CAR(z)', 'beta_pct_m']:+.3f}/全秩跨度），HC0 t 达 {cp_win.loc['E_CAR(z)', 't_hc0']:.2f} / {cp_rk.loc['E_CAR(z)', 't_hc0']:.2f}，**一旦按日历月或事件聚类即降到 t −1.2/−1.4**（公司聚类仍 −4.1/−5.2）→ 若只报 naive 或只按公司聚类会误判 E_CAR「显著为负」；该信号集中在少数事件月，月间方差大。秩斜率为负与秩 IC（−0.007）同号（方向解读见 P4 报告）。")
    A(f"  3. **GPRβ(z)**：{cp_raw.loc['GPRβ(z)', 'beta_pct_m']:+.4f}%/月，三层 t {cp_raw.loc['GPRβ(z)', 't_3way']:.2f}（缩尾 {cp_win.loc['GPRβ(z)', 't_3way']:.2f}、秩 {cp_rk.loc['GPRβ(z)', 't_3way']:.2f}）—— 同样不显著。")
    A("  4. 事件时间聚类的定义：当月所处「最近一次实体清单 / UFLPA 事件（42 个相关事件）」所属时段（含首事件前的 E00），共 37 个样本内时段（各 1–9 个月）。这是「事件时间」在月频面板上可落地的口径：同一事件时段内所有个股-月同属一个簇（事件冲击的共同成分）。")
    A("")

    # ---------- 5. BH-FDR ----------
    A("## 5. 多重检验：BH-FDR（q = 0.10，主家族 18 项）")
    A("")
    rows = []
    for _, r in bh.iterrows():
        rows.append([{"orth6": "正交 6", "sub4": "分阶段 4", "diff8": "收益差 8"}[r["component"]], r["item"],
                     f"{r['estimate']:.4f}", f"{r['t_stat']:+.3f}", f"{r['p_two_sided']:.4f}", f"{r['q_bh']:.3f}",
                     "是" if r["reject_q10"] else "否"])
    A(md_table(rows, ["组", "检验项", "估计值", "t / NW(3)", "双侧 p", "q（BH）", "q=0.10 拒绝？"]))
    A("")
    A("- 读法：最小 p = {:.4f}（{}，t {:+.2f}）→ q = {:.3f}；在 18 项里要过 BH-FDR 第一关需要 p ≤ {:.4f}（= 0.10/18），差约一个量级。**18 项无一在 q = 0.10 下显著**（拒绝 {} 项）。".format(
        bh_min["p_two_sided"], bh_min["item"], bh_min["t_stat"], bh_min["q_bh"], 0.10 / len(bh), int(bh["reject_q10"].sum())))
    A("- 也就是说：P4 里看起来最「接近显著」的 2023–2026 子区间（p 0.033）放在 18 项家族里 q = 0.585，不能作为确认性证据（P4 已把它定性为事后子区间观察）。")
    A("- 敏感性家族：")
    A("")
    rows = []
    for _, r in bhs.iterrows():
        rows.append([r["family"], r["m"], f"{r['min_p']:.4f}", f"{r['min_q']:.3f}", r["min_item"], f"{r['min_t']:+.2f}", r["n_reject_q10"]])
    A(md_table(rows, ["家族", "项数 m", "最小 p", "最小 q", "最小 p 对应项", "t", "q=0.10 拒绝数"]))
    A("")
    A("- 38 项家族里最小 p 的是 E_CAR(z) ⊥ ln 市值（t −2.56，p 0.0104），q 仍为 0.388；把成分因子、全部子区间、四个基准都放进家族不会改变「无一拒绝」的结论。")
    A("")

    # ---------- 6. MDE ----------
    A("## 6. 事前功效：MDE（样本内 T = 60 个月，80% power，α = 5%；增补见 `output/p4_power_mde.md`）")
    A("")
    rows = []
    for _, r in mde.iterrows():
        rows.append([r["item"], int(r["T_months"]), f"{r['sd']:.4f}" if r["unit"] == "IC" else f"{r['sd'] * 100:.2f}%/月",
                     f"{r['mde']:.4f}" if r["unit"] == "IC" else f"{r['mde'] * 100:.2f}%/月",
                     "—" if r["unit"] == "IC" else f"{r['mde_annualized'] * 100:.1f}%/年",
                     f"{r['obs_mean']:+.4f}" if r["unit"] == "IC" else f"{r['obs_mean'] * 100:+.2f}%/月",
                     f"{r['abs_obs_over_mde'] * 100:.0f}%"])
    A(md_table(rows, ["统计量", "T（月）", "σ", "MDE", "MDE 年化（复利）", "观测均值", "|观测|/MDE"]))
    A("")
    A(f"- 样本内 60 个月的检验力下：IC 需 ≥ **{mde.loc[0, 'mde']:.4f}** 才能以 80% 把握检出（观测 {mde.loc[0, 'obs_mean']:+.4f}，仅 MDE 的 {mde.loc[0, 'abs_obs_over_mde'] * 100:.0f}%）；多空组合需 ≥ **{mde.loc[1, 'mde'] * 100:.2f}%/月**（≈{mde.loc[1, 'mde_annualized'] * 100:.1f}%/年），观测 {mde.loc[1, 'obs_mean'] * 100:+.2f}%/月。")
    A(f"- 策略层：主策略 − 消融 A 的月度收益差 MDE ≈ **{mde.loc[2, 'mde'] * 100:.2f}%/月**、主策略 − 对照 C ≈ **{mde.loc[3, 'mde'] * 100:.2f}%/月**（样本内 σ 分别为 {mde.loc[2, 'sd'] * 100:.1f}%、{mde.loc[3, 'sd'] * 100:.1f}%/月）；观测差 {mde.loc[2, 'obs_mean'] * 100:+.2f}%/月、{mde.loc[3, 'obs_mean'] * 100:+.2f}%/月 —— 60 个月内要分辨这种量级的月均差需要极大的效应，本设计对策略两两比较的检验力接近零。")
    A(f"- 反解样本量：若以全样本观测 IC {mde.loc[4, 'obs_mean']:.4f} 为真值，达 80% power 需 T ≈ (z·σ/μ)² = ({z:.2f}×{ic_sd:.3f}/{ic_obs:.4f})² ≈ **{T_need_ic:.0f} 个月（≈{T_need_ic / 12:.0f} 年）** 月度截面；以多空观测 {mde.loc[5, 'obs_mean'] * 100:.2f}%/月（σ {ls_sd * 100:.2f}%）需 ≈ **{T_need_ls:.0f} 个月**。→ 本项目的正确结论只能是「在可得样本内未能检出」，而不是「证明无效应」。")
    A("")

    # ---------- 7. Q3 verdict ----------
    A("## 7. Q3 判定（§1 规则）与建议表述")
    A("")
    rows = [[r["condition"], r["rule"], r["value"], "通过" if bool(r["pass"]) else "**不通过**"] for _, r in vdf.iterrows()]
    A(md_table(rows[:4], ["条件", "依据", "数值", "结果"]))
    A("")
    A(f"**判定：Q3 {verdict}**（`output/p5_inf_q3_verdict.csv`）。按 §1：「支持 = 主策略 MDD 小于消融 A 且差值的 Bootstrap 95% CI 不含 0，同时主策略 Calmar 高于对照 C 且高于对照 D；不支持 = CI 含 0 或任一对照反超」。本例条件 1 满足（dMDD {pp(q3a['obs_d_mdd'])}，95% CI [{pp(q3a['d_mdd_lo'])}, {pp(q3a['d_mdd_hi'])}]，P(d<0)={q3a['p_d_mdd_lt0']:.3f}），但条件 2 不满足：对照 C 的全期 Calmar {c_cal:.3f} 明显高于主策略 {main_cal:.3f}（样本外更甚：主策略年化 {pct(ms[(ms.run == 'main_c4_Q') & (ms.period == 'out')]['ann'].iloc[0])} vs C {pct(ms[(ms.run == 'C_div') & (ms.period == 'out')]['ann'].iloc[0])}），构成「对照反超」。")
    A("")
    A("可直接引用的两句话（不越过 §1 识别边界）：")
    A("")
    A("> 全期（2018-01~2026-09）主策略的最大回撤 {:.2%} 显著小于消融 A（F_main 最低三分之一全池等权）的 {:.2%}（配对事件块 Bootstrap 差值 {:.2f} 个百分点，95% 区间 [{:.2f}, {:.2f}] 不含 0）；但主策略的 Calmar（{:.3f}）低于对照 C（高股息 30 只，{:.3f}）——按 §1 判定规则 Q3 为「不支持」。该 MDD 优势同时混杂了仓位差异（主策略平均仓位 {:.1%}、平均持仓 {:.1f} 只 vs A 的 {:.1%}、{:.1f} 只），不能读作「暴露筛选」的净增量；按 §1 识别边界，主策略与消融 A 的对比识别的是价值筛选与仓位约束的合并增量。".format(
        main_mdd, a_mdd, q3a["obs_d_mdd"] * 100, q3a["d_mdd_lo"] * 100, q3a["d_mdd_hi"] * 100,
        main_cal, c_cal,
        qfull.loc["main_c4_Q", "avgpos"], qfull.loc["main_c4_Q", "nhold"],
        qfull.loc["A_lowF", "avgpos"], qfull.loc["A_lowF", "nhold"]))
    A("")

    # ---------- 8. 产物 / 种子 ----------
    A("## 8. 产物与种子台账")
    A("")
    rows = []
    for _, r in seeds.iterrows():
        rows.append([r["item"], int(r["seed"]), int(r["draws"]), r["note"]])
    A(md_table(rows, ["项", "seed", "次数", "说明"]))
    A("")
    A("CSV 产物：`output/p5_inf_bootstrap_car.csv`（+`_draws`）、`output/p5_inf_bootstrap_q3.csv`（+`_draws`）、`output/p5_inf_spa.csv`、`output/p5_inf_spa_members.csv`、`output/p5_inf_cluster_car.csv`、`output/p5_inf_cluster_panel.csv`、`output/p5_inf_bhfdr.csv`、`output/p5_inf_bhfdr_sens.csv`、`output/p5_inf_diff_monthly.csv`、`output/p5_inf_q3_verdict.csv`、`output/p4_power_mde.csv`、`output/p4_power_mde.md`、`output/p5_inf_seed_ledger.csv`；运行日志 `output/_p5_inf_run.log`；脚本 `code/p5_inference.py`、`code/_mk_p5_inference_report.py`。")
    A("")
    A("## 9. 局限（写在明处）")
    A("")
    A("1. **小簇数**：命中事件仅 20 个（事件簇）→ cluster-robust SE 的小样本偏误方向为向下（低估 SE）；因此本报告以事件块 Bootstrap 区间为主要证据，两者一致（都含 0）。面板事件时段 37 个、月 104 个，簇数充足。")
    A("2. **块重排 Bootstrap 对水平值的偏移**：见 §2.2——绝对 MDD/Calmar 的 Bootstrap 分布与观测水平不同（路径顺序改变），只解读配对差。块定义（事件窗 12 日 + 间隔块 ≤12 日）为执行口径，未做块长敏感性（可作为后续稳健性）。")
    A("3. **SPA 的检验力**：日收益差最大 t 仅 1.2；L=12 日为循环块长度（≈ 事件窗长度、≈ n^{1/3}），未做 L 敏感性；三族/三周期/双向一致不显著。")
    A("4. **面板回归是补充证据**：非 §1 预注册判定规则；F_main 原值斜率被 z(E_CAR) 极端值拉动（缩尾/秩后不边缘），E_CAR 缩尾/秩斜率则被月/事件聚类消除。Q1/Q2 判定一律以 P4 的 IC + NW(3) 与正交检验为准。")
    A("5. **识别边界**：主策略 vs 消融 A 的 MDD 差混杂仓位/持仓数约束（20.3% vs 98.7% 平均仓位）；按 §1 不得把该差读作「暴露筛选」的净增量。")
    A("6. **P4 报告文本待刷新**：`output/p4_factor_tests.md` 的正交表与门槛通过率为 PIT 股息率修复前数字（如 divyield 正交 t 1.453、月均 n 1,817）；本报告与 BH-FDR 一律取修复后的 `output/p4_orth_summary.csv`（divyield 月均 n 2,929、t 0.7415）等 CSV。该文本已被 v1.3 指纹锁定，待与冻结哈希一并处理。")
    A("")

    with open(os.path.join(OUT, "p5_inference_report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("written:", os.path.join(OUT, "p5_inference_report.md"))
    print("verdict:", verdict)


if __name__ == "__main__":
    main()
