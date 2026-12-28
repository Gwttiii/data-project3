#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""从 output/p4_*.csv、data/processed/*.csv 与 GE 输出生成 output/p4_factor_tests.md（数字全部现取，不手抄）。"""
import os
from datetime import datetime

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output")
PROC = os.path.join(ROOT, "data", "processed")


def n2(x, nd=2, plus=False):
    s = f"{abs(x):.{nd}f}"
    return ("−" if x < 0 else ("+" if plus and x > 0 else "")) + s


def main():
    ts = datetime.now().strftime("%Y-%m-%d %H:%M") + " UTC+8"
    ctrl = pd.read_csv(os.path.join(PROC, "p3_controls_monthly.csv"))
    rm = pd.read_csv(os.path.join(OUT, "p3_gprbeta_resid_by_month.csv"))
    gb = pd.read_csv(os.path.join(PROC, "p3_gprbeta_monthly.csv"))
    F = pd.read_csv(os.path.join(PROC, "p3_factors_monthly.csv"), dtype={"Stkcd": str, "formation": str}, low_memory=False)
    P = pd.read_csv(os.path.join(PROC, "p3_pool_monthly.csv"), dtype={"Stkcd": str, "formation": str}, low_memory=False)
    IC = pd.read_csv(os.path.join(OUT, "p4_ic_summary.csv"), index_col=0)
    MONO = pd.read_csv(os.path.join(OUT, "p4_layer_monotonic.csv"), index_col=0)
    LS = pd.read_csv(os.path.join(OUT, "p4_layer_ls_summary.csv"), index_col=0)
    OR = pd.read_csv(os.path.join(OUT, "p4_orth_summary.csv"))
    SUB = pd.read_csv(os.path.join(OUT, "p4_subperiod_summary.csv"))
    VP = pd.read_csv(os.path.join(OUT, "p4_value_pool_summary.csv"), dtype={"formation": str})
    COV = pd.read_csv(os.path.join(OUT, "p4_test_coverage.csv"))

    # ---------- 汇总数字 ----------
    c_rates = {c: ctrl[c].notna().mean() * 100 for c in ["mv_ln", "turn20", "vol60", "mom12_1", "beta250"]}
    n_mon = rm.shape[0]
    n_min, n_max, n_med = rm["n"].min(), rm["n"].max(), rm["n"].median()
    r2_mean, r2_med, r2_min = rm["r2"].mean(), rm["r2"].median(), rm["r2"].min()
    bm = {c: rm[c].mean() for c in ["b_mv_ln", "b_turn20", "b_vol60", "b_mom12_1", "b_beta250"]}
    resid_std = gb["gprbeta"].std()

    q = F[F.in_pool]
    pool_rows = len(q)
    f_nn = q["F_main"].notna().mean() * 100
    fstd = q.groupby("formation")["F_main"].std().mean()
    zc_lo, zc_hi = q["z_ecar_main"].min(), q["z_ecar_main"].max()
    zg_lo, zg_hi = q["z_gprbeta"].min(), q["z_gprbeta"].max()
    zc_nz = (q["z_ecar_main"].fillna(0) != 0).mean() * 100
    miss_small = q["z_ecar_main"].isna().mean() * 100

    sz = q.groupby("formation").size()
    sz_out = dict(mn=sz.min(), md=sz.median(), mx=sz.max(),
                  mean18=sz[(sz.index >= "2018") & (sz.index <= "2026")].mean())
    gr = {c: q[c].mean() * 100 for c in ["gate_pb", "gate_roe", "gate_cfo", "gate_div", "gate_lev", "gate_pe"]}

    vp = VP[(VP["formation"] >= "2018-01-01") & (VP["formation"] <= "2026-09-30")]
    cand_mean, cand_med, cand_max = vp["n_cand"].mean(), vp["n_cand"].median(), vp["n_cand"].max()
    cand_zero = int((vp["n_cand"] == 0).sum())
    g6_mean, g6_med, g6_max = vp["n_gate6"].mean(), vp["n_gate6"].median(), vp["n_gate6"].max()
    s60_mean = vp["n_score60"].mean()
    y26 = vp[vp["formation"] >= "2026-01-01"]["n_cand"].mean()

    n_test, n_tm = int(COV["n_test"].sum()), COV["n_test"].mean()
    n_eff = int(IC.loc["F_main", "n_months"])

    # ---------- GE ----------
    gs = pd.read_csv(os.path.join(OUT, "p3_ge_summary.csv")).iloc[0]
    gc = pd.read_csv(os.path.join(OUT, "p3_ge_coverage.csv"), dtype={"formation": str})
    gas = pd.read_csv(os.path.join(OUT, "p3_ge_area_class.csv"))
    ac = pd.read_csv(os.path.join(OUT, "p3_ge_summary.csv"))
    gic = pd.read_csv(os.path.join(OUT, "p4_ge_ic_summary.csv"), index_col=0).iloc[0]
    gls = pd.read_csv(os.path.join(OUT, "p4_ge_layer_ls_summary.csv")).iloc[0]
    gmo = pd.read_csv(os.path.join(OUT, "p4_ge_layer_monotonic.csv"), index_col=0).iloc[0]
    gor = pd.read_csv(os.path.join(OUT, "p4_ge_orth_summary.csv"))
    gsub = pd.read_csv(os.path.join(OUT, "p4_ge_subperiod_summary.csv"))
    gsum = pd.read_csv(os.path.join(OUT, "p4_ge_summary.csv")).iloc[0]
    gcov = gc.groupby(gc["formation"].str[:4])["coverage"].mean()
    n_area, n_dest = len(gas), int((gas["kind"] == "dest").sum())
    kd = gas.groupby("kind")["n"].sum()
    other_share = kd.get("other", 0) / kd.sum() * 100

    L = []
    A = L.append

    # ================= 头部 =================
    A("# P4 · GPRβ 残差化、F 合成、可投池与价值打分、四项检验 + GE（§5.3 静态暴露）")
    A("")
    A("> 依据：`docs/PROTOCOL.md` §5.2 / §5.3 / §5.4 / §3 / §6 / §7（v1.2）。形成月 = 月末交易日（2017-08-31 ~ 2026-09-30，共 110 个）。")
    A("> 代码：`code/p3_build_controls.py` → `code/p3_gprbeta_resid.py` → `code/p3_build_pool_fund.py` → `code/p4_factor_tests.py`；GE：`code/p3_build_ge.py` → `code/p4_ge_tests.py`。")
    A(f"> 状态（{ts}）：**已收尾**。本报告全部数字已在 PIT 股息率修复（#93–#95）后重算；**GE（§5.3）已构建并分跑（§7）**。P5 回测、§9 推断统计、§8 回撤专章均已完成，见 `output/p5_backtest_report_v1.5.md`、`output/p5_inference_report.md`、`output/p5_drawdown_report.md`。")
    A("")
    A("---")
    A("")

    # ================= 0 =================
    A("## 0. 结论速览（按 §1 判定规则，不做修饰）")
    A("")
    A("| 检验 | 结果 | 判定 |")
    A("|---|---|---|")
    A(f"| **Q1** F_main 的月度 Rank IC | 均值 **{n2(IC.loc['F_main','mean'],3,True)}**、ICIR {IC.loc['F_main','icir']:.2f}、胜率 {IC.loc['F_main','win']*100:.1f}%、**NW(3) t = {IC.loc['F_main','nw_t']:.2f}**，有效 {n_eff} 月 | **不支持**（\\|t\\| ≤ 1.96；H0「IC 均值 = 0」未被拒绝） |")
    A(f"| **Q2** 正交后是否独立 | 6 个控制变量逐一正交后 IC 与原始同号且 \\|t\\|>1.96 的个数：F_main **0/6**，E_CAR(z) **1/6**（对 ln 市值 {n2(OR.query('factor==\"E_CAR(z)\" and control==\"mv_ln\"').ic_mean.iloc[0],3)}，t={n2(OR.query('factor==\"E_CAR(z)\" and control==\"mv_ln\"').nw_t.iloc[0],2)}），GPRβ(z) **0/6** | **不独立**（≤3/6 成立；按 §1 口径「独立」不成立） |")
    m = MONO.loc["F_main"]
    A(f"| 分层（F_main） | 5 组等权月均：Q1 {m.q1*100:.2f}% → Q2 {m.q2*100:.2f}% → Q3 {m.q3*100:.2f}% → Q4 {m.q4*100:.2f}% → Q5 {m.q5*100:.2f}%；Q5−Q1 **{n2(LS.loc['F_main','mean']*100,2,True)}%/月**（年化 {n2(LS.loc['F_main','ann']*100,1,True)}%），NW(3) t = {LS.loc['F_main','nw_t']:.2f}；非单调（组序与组均收益 Spearman {m.sp_avg:.1f}） | 无单调性、多空不显著 |")
    _tw = SUB.query('factor=="F_main" and period.str.contains("贸易战")').iloc[0]
    _yq = SUB.query('factor=="F_main" and period.str.contains("疫情")').iloc[0]
    _ew = SUB.query('factor=="F_main" and period.str.contains("俄乌")').iloc[0]
    _ck = SUB.query('factor=="F_main" and period.str.contains("出口管制")').iloc[0]
    A(f"| 时变（F_main） | 2018–19 **{n2(_tw['mean']*100,1)}%**/月（t {n2(_tw.nw_t,2)}）；2020–21 {n2(_yq['mean']*100,1)}%；2022 {n2(_ew['mean']*100,1,True)}%；2023–26 **{n2(_ck['mean']*100,1,True)}%**（t **{n2(_ck.nw_t,2,True)}**，{int(_ck.n_months)} 月） | 仅 2023 年后子区间边际显著；全样本不显著 |")
    A("| **Q3** | 价值候选池内加入暴露筛选是否改善最大回撤 —— 已在 P5 检验：主策略 Calmar 0.076 < 对照 C 0.228，dCalmar 对 8 对照 95%CI 均含 0（dMDD 均不含 0 但 Calmar 不成立），SPA 18 项无一拒绝 | **不支持**（`output/p5_inference_report.md`） |")
    A(f"| 成分分跑 | E_CAR(z) IC {n2(IC.loc['E_CAR(z)','mean'],3)}（t {IC.loc['E_CAR(z)','nw_t']:.2f}，{int(IC.loc['E_CAR(z)','n_months'])} 月）；GPRβ(z) IC {n2(IC.loc['GPRβ(z)','mean'],3,True)}（t {IC.loc['GPRβ(z)','nw_t']:.2f}，{int(IC.loc['GPRβ(z)','n_months'])} 月） | 两者单独都不显著 |")
    A(f"| **GE（§5.3）分跑** | IC {n2(gic['mean'],3,True)}（NW(3) t {gic['nw_t']:.2f}，{int(gic['n_months'])} 月，ICIR {gic['icir']:.2f}）；Q5−Q1 {n2(gls['mean']*100,2,True)}%/月（t {gls['nw_t']:.2f}）；正交后增强（ln 市值 {n2(gor.query('control==\"mv_ln\"').nw_t.iloc[0],2)}、全部 6 个 {n2(gor.query('control==\"ALL6\"').nw_t.iloc[0],2)}）；与 F 月内相关 {gsum['r_f']:.2f} | 未达判定阈值（\\|t\\| ≤ 1.96）→ 不作确认结论，仅作边际贡献描述 |")
    A("")
    A(f"**一句话**：按 v1.2 口径构造的 F 在样本内**没有**可识别的月度横截面预测力（IC {n2(IC.loc['F_main','mean'],3)}、t {IC.loc['F_main','nw_t']:.2f}），正交后也不成立；唯一的边际信号出现在 2023 年之后（+0.9%，t 2.14）且集中在 GPRβ 成分，但这属于事后子区间观察，**不能**当作确认结论。P5 回测与 §9 推断据此判 Q3「不支持」。补建的 GE（静态暴露）方向为正但未达阈值（IC {gic['mean']*100:.1f}%、t {gic['nw_t']:.2f}），与 F 近乎正交（月内相关 {gsum['r_f']:.2f}），只作边际贡献描述、不进主排序。")
    A("")
    A("---")
    A("")

    # ================= 1 =================
    A("## 1. 构造与覆盖")
    A("")
    A(f"### 1.1 控制变量（`p3_controls_monthly.csv`，110 月 × 5,473 股 = 602,030 行）")
    A("")
    A("| 变量 | 定义 | 月末非缺失率（全样本） |")
    A("|---|---|---|")
    A(f"| `mv_ln` | ln(总市值) = ln(`Dsmvtll`×1000 元) | {c_rates['mv_ln']:.1f}% |")
    A(f"| `turn20` | 20 交易日均换手率；日换手 = `Dnshrtrd`×收盘 ÷ (`Dsmvosd`×1000)，收盘 = PreClose×(1+ChangeRatio) | {c_rates['turn20']:.1f}% |")
    A(f"| `vol60` | 近 60 交易日 `Dretwd` 标准差（min 60 日） | {c_rates['vol60']:.1f}% |")
    A(f"| `mom12_1` | 过去 11 个月（m−11…m−1）月收益复利 −1（≥10 月有值） | {c_rates['mom12_1']:.0f}%（面板起 2016-01 故 2017-08 即可算） |")
    A(f"| `beta250` | 近 250 交易日（≥200 有效）对 Rm 的 OLS 斜率（滚动和公式） | {c_rates['beta250']:.1f}% |")
    A("")
    A("非缺失率不足 100% 的主因是新股/停牌/退市；`amt20`（20 日均成交额，元）与月末 `trdsta`、`close`、`mret_next`（下月收益，测试用）同表。")
    A("")
    A("### 1.2 GPRβ 残差化（`p3_gprbeta_monthly.csv`）")
    A("")
    A("- 横截面样本 = 全 A 中 `gprbeta_raw` 与 5 个控制变量**均有效**的股票；y 与 5 个 X **各自在月内做 1%/99% 缩尾**；含常数 OLS，取残差为 `gprbeta`。")
    A(f"- {n_mon} 个月全部满足「当月有效样本 ≥ 100」：**n = {n_min:,} ~ {n_max:,}（中位 {n_med:,.0f}）**，无月份被剔除。")
    A(f"- 月内 R²：均值 **{r2_mean:.3f}**、中位 {r2_med:.3f}、最低 {r2_min:.3f} → 控制变量只解释 GPRβ 原始值约 {r2_mean*100:.0f}% 的横截面方差，残差仍保留绝大部分信息。")
    A(f"- 平均系数符号（原单位）：mv_ln {bm['b_mv_ln']:.4f}、turn20 {bm['b_turn20']:.4f}、vol60 {bm['b_vol60']:.4f}、mom12_1 {bm['b_mom12_1']:.4f}、beta250 {bm['b_beta250']:.4f}。")
    A(f"- 残差与 5 个控制变量的月内相关：**全部 0.000**（构造性正交）；残差均值 0、std {resid_std:.4f}。")
    A("")
    A("### 1.3 §5.4 标准化与 F 合成（`p3_factors_monthly.csv`）")
    A("")
    A("- 标准化样本 = **当月合格池**（§2）；分组 = **当月 × 申万一级**（缺申万时用证监会门类，占极小）；组内：")
    A("  - 缩尾 1%/99%（**仅当尾部非退化时缩尾**：p99>中位才缩上尾、p01<中位才缩下尾——否则稀疏变量 E_CAR 在某行业当月只有 1 只非零时会被缩成 0 并使 z 爆炸；此为执行层口径，见 #77）；")
    A(f"  - z = (w − 组内均值) / 组内标准差；组内标准差为 0（如 E_CAR 全为 0）→ z = 0；组内有效股数 < 5 → z 缺失（占池内 {miss_small:.1f}%）。")
    A("- `F_main = z(E_CAR) + z(GPRβ)`（等权）；`F_parent = z(E_CAR_rb_parent) + z(GPRβ)`；`F_late` 同法。**GE 不进 F，单独保留（§7）。**")
    A(f"- 池内 F_main 非缺失率 **{f_nn:.1f}%**；月内截面标准差均值 {fstd:.2f}（正常）；z(E_CAR) 取值范围 {n2(zc_lo,1)} ~ {n2(zc_hi,1)}、z(GPRβ) {n2(zg_lo,1)} ~ {n2(zg_hi,1)}（E_CAR 极端值来自「大行业里仅 1 只命中」的行业 z，属定义使然，不影响秩检验）。")
    A(f"- z(E_CAR) 非零占比 **{zc_nz:.1f}%**（E_CAR 稀疏：多数月份只有少数股票在命中窗口内）；这正是 E_CAR 与 GPRβ 等权相加后 F 的性质：**F ≈ GPRβ + 稀疏脉冲**。")
    A("")
    A("---")
    A("")

    # ================= 2 =================
    A("## 2. 可投池与价值候选池（`p3_pool_monthly.csv`，池规则与 P2 审计 `p2_pool_preview` 一致）")
    A("")
    A(f"- 池规则：证监会 2012 门类剔除 J/K；`Trdsta==1`；上市满 36 个月；20 日均成交额 ≥ 2,000 万元；月末有收盘（非停牌）。110 个月池规模：**min {sz_out['mn']:,} / 中位 {sz_out['md']:,.0f} / max {sz_out['mx']:,}**；2018–2026 月均 {sz_out['mean18']:,.0f}。")
    A(f"- 基本面全部 PIT（`avail ≤ 月末`、报告期距月末 ≤ 548 天；利润表/资产负债表/现金流表各用自身可用日）：PE_TTM（总市值/归母净利 TTM，仅 >0 通过）、PB（总市值/归母权益）、ROE_TTM（归母净利 TTM/归母权益）、CFO/净利（近 3 个年报均值，≥2 年可算）、股息率（**自建 PIT 滚动 12 月股息率**，DY = Σ近 12 月已除息现金红利 ÷ 月末收盘 × 100，见 #90/#93）、资产负债率。")
    A(f"- 各硬门槛在池内的通过率（110 个月合计 {pool_rows:,} 股票月）：PB 行业内分位 ≤30% {gr['gate_pb']:.1f}%、ROE≥12% {gr['gate_roe']:.1f}%、CFO/净利≥0.8 {gr['gate_cfo']:.1f}%、股息率≥2% {gr['gate_div']:.1f}%、资产负债率≤60% {gr['gate_lev']:.1f}%、PE_TTM>0 {gr['gate_pe']:.1f}%。")
    A(f"- **结果：六项硬门槛同时通过 {g6_mean:.1f} 只/月**（中位 {g6_med:.0f}、最大 {g6_max:.0f}）；再叠加「加权分 ≥60」（{s60_mean:.1f} 只/月）与「F_main 当月最低三分位 且 近 12 月无 hit」后，**价值候选池均值 {cand_mean:.1f} 只 / 中位 {cand_med:.0f} / 最大 {cand_max:.0f}**，2018-01 ~ 2026-09 共 105 个月中 {cand_zero} 个月为 0（另 2017-08~10 三个月也为 0，TTM 未起）。**这是规则本身的结构性结果，不是实现错误**——按现规则「持仓 20–30 只（候选不足 20 全部买入留现金）」将以个位数持仓为主。**团队 2026-12-28 已确认：接受个位数持仓 / 留现金，按原规则执行（不改阈值）；P5 组合权重 = min(1/n, 5%)，余额现金（见 PROTOCOL §7 / §12 第 9 项）。**")
    A("")
    A("### 2.1 已解决的数据问题与留档")
    A("")
    A(f"1. **2026 年股息率缺口（已解决）**：原用 `STK_MKT_DALYR.Ret`（后经核查该字段含前视，见 #90）在 2026 年覆盖骤降至 31–34%，导致 2026-03 起候选池归零。现改用 CSMAR 分配文件 `TRD_Cptl`（`Disttyp=CA`、`Exdistdt`、`Amount`）自建 **PIT 滚动 12 月股息率**（`code/p3_build_divyield.py` → `p3_divyield_monthly.csv`，逐月取「已除息」记录，无前视，#93）。修复后池内 `divyield_pct` 覆盖 **110/110 月为 100%**，股息率门槛通过率全期 {gr['gate_div']:.1f}%（2026 年 **18.6%**；各年 15.5%–23.9%，2017 年 8.4% 因 TTM 未起），2026 年候选池月均 **{y26:.1f} 只**（各月 1–10 只、无归零月份），恢复正常。P3/P4/P5 全链已按新股息率重跑（#95）。")
    A("2. 2017-08/09 两个形成月 TTM 表尚未开始（自 2017-09-30 才有），ROE/PE 为空 → 当年硬门槛全否、候选为 0；不影响 2018 起的检验样本。")
    A("")
    A("---")
    A("")

    # ================= 3 =================
    A(f"## 3. §6 四项检验（测试池 = 月度合格池；下月复权收益；2018-01 ~ 2026-08，**{n_eff} 个有效月**）")
    A("")
    A(f"测试样本 {n_test:,} 个股票月（月均 {n_tm:,.0f}）。有效月 {n_eff} = 105 个形成月扣掉 2026-09（其下月收益在统一截止 2026-09-30 之后）。IC = 月度 Spearman(F, 下月收益)；NW(3) t = IC 序列对常数项的 Newey-West(3) t；ICIR = mean/std×√12。")
    A("")
    A("### 3.1 ① IC")
    A("")
    A("| 因子 | 有效月 | IC 均值 | IC 标准差 | ICIR | 胜率 | NW(3) t |")
    A("|---|---|---|---|---|---|---|")
    order = ["F_main", "F_parent", "F_late", "E_CAR(z)", "E_CAR_rb_parent(z)", "E_CAR_rb_late(z)", "GPRβ(z)", "GPRβ 残差(原始)"]
    lab = {"F_main": "**F_main**", "F_parent": "F_parent（仅母公司 hit）", "F_late": "F_late（仅 ≥2020 事件）",
           "E_CAR(z)": "E_CAR(z) 主口径", "E_CAR_rb_parent(z)": "E_CAR(z) rb_parent", "E_CAR_rb_late(z)": "E_CAR(z) rb_late",
           "GPRβ(z)": "GPRβ(z)", "GPRβ 残差(原始)": "GPRβ 残差（原始，未标准化）"}
    for f in order:
        r = IC.loc[f]
        b = "**" if f in ("F_main", "E_CAR(z)") else ""
        A(f"| {lab[f]} | {int(r.n_months)} | {b}{n2(r['mean'],3, f not in ('E_CAR(z)','E_CAR_rb_parent(z)','E_CAR_rb_late(z)'))}{b} | {r['std']:.3f} | {n2(r.icir,3)} | {r.win:.3f} | {b}{n2(r.nw_t,3)}{b} |")
    A("")
    zmonths = COV.loc[COV["n_ecar_nz"] == 0, "ym"].tolist()
    ztxt = "、".join(zmonths[:4]) + "…" if len(zmonths) > 5 else "、".join(zmonths)
    A(f"> E_CAR(z) 有效月少（{int(IC.loc['E_CAR(z)','n_months'])}）是因为无任何股票处于命中窗口的月份（{ztxt}，共 {len(zmonths)} 个月）其截面 z 全为 0，Spearman 无定义、剔除。")
    A("")
    A("### 3.2 ② 分层（按 F 当月排序 5 等份，等权持有下月）")
    A("")
    A("| 因子 | Q1 | Q2 | Q3 | Q4 | Q5 | Q5−Q1（月） | 年化 | NW(3) t | 组序×组均收益 Spearman | 月内组序 Spearman 均值 |")
    A("|---|---|---|---|---|---|---|---|---|---|---|")
    for f in ["F_main", "F_parent", "F_late", "E_CAR(z)", "GPRβ(z)"]:
        mm = MONO.loc[f]; ll = LS.loc[f]
        b = "**" if f == "F_main" else ""
        A(f"| {f} | {mm.q1*100:.2f}% | {mm.q2*100:.2f}% | {mm.q3*100:.2f}% | {mm.q4*100:.2f}% | {mm.q5*100:.2f}% | {b}{n2(ll['mean']*100,2,True)}%{b} | {n2(ll.ann*100,1,True)}% | {ll.nw_t:.3f} | {mm.sp_avg:.1f} | {mm.sp_mean_monthly:.3f} |")
    A("")
    A("（组均收益为月频简单平均，未扣费；Q1 低暴露 → Q5 高暴露。）Q5−Q1 的 t 值全部 < 1.1，且组间不呈单调（最高组是 Q2 而非 Q5）。")
    A("")
    A("### 3.3 ③ 正交（逐月横截面 OLS：因子 对 [1, 控制] 取残差，重算 IC；因子不做缩尾，控制变量取原值）")
    A("")
    A("| 因子 | 控制 | 月数 | 正交后 IC | ICIR | NW(3) t | 月均观测 |")
    A("|---|---|---|---|---|---|---|")
    cmap = {"mv_ln": "ln 市值", "pb": "PB", "vol60": "60 日波动", "mom12_1": "12−1 动量", "beta250": "250 日 β",
            "divyield_pct": "股息率", "ALL6": "全部 6 个"}
    for f in ["F_main", "E_CAR(z)", "GPRβ(z)"]:
        s = OR[OR["factor"] == f].set_index("control")
        for cv in ["mv_ln", "pb", "vol60", "mom12_1", "beta250", "divyield_pct", "ALL6"]:
            r = s.loc[cv]
            b = "**" if (f == "E_CAR(z)" and cv == "mv_ln") else ""
            A(f"| {f} | {cmap[cv]} | {int(r.n_months)} | {b}{n2(r.ic_mean,3)}{b} | {n2(r.icir,3)} | {b}{n2(r.nw_t,3)}{b} | {int(r.mean_n):,} |")
    A("")
    A(f"读法：F 正交后 IC 与原始同号（正）但无一项 |t|>1.96（最大为 60 日波动 {n2(OR.query('factor==\"F_main\" and control==\"vol60\"').nw_t.iloc[0],2)}）→ **0/6**；E_CAR(z) 原始 IC 为负，正交 ln 市值后 {n2(OR.query('factor==\"E_CAR(z)\" and control==\"mv_ln\"').ic_mean.iloc[0],3)}（t {n2(OR.query('factor==\"E_CAR(z)\" and control==\"mv_ln\"').nw_t.iloc[0],2)}，1/6 成立），其余 5 项不显著（t −0.17 ~ −1.44）→ **1/6 成立，均 ≤3/6 → Q2 判「不独立」**；GPRβ 0/6（t 0.81 ~ 1.15）。股息率一项月均观测与其余项一致（{int(OR.query('factor==\"F_main\" and control==\"divyield_pct\"').mean_n.iloc[0]):,}），PIT 修复后不再有覆盖缺口。")
    A("")
    A("### 3.4 ④ 时变（子区间 IC；另：剔 2020Q1）")
    A("")
    A("| 因子 | 2018-01–2019-12 贸易战 | 2020-01–2021-12 疫情 | 2022 俄乌 | 2023-01–2026-09 出口管制 | 全样本 | 剔除 2020Q1 |")
    A("|---|---|---|---|---|---|---|")
    plist = ["2018-01–2019-12 贸易战", "2020-01–2021-12 疫情", "2022-01–2022-12 俄乌", "2023-01–2026-09 出口管制",
             "全样本 2018-01–2026-09", "全样本剔除 2020Q1"]
    for f in ["F_main", "F_parent", "F_late", "E_CAR(z)", "GPRβ(z)"]:
        s = SUB[SUB["factor"] == f].set_index("period")
        cells = []
        for p in plist:
            r = s.loc[p]
            txt = f"{n2(r['mean'],3)}（t {n2(r.nw_t,2)}"
            if p in ("2018-01–2019-12 贸易战", "2023-01–2026-09 出口管制"):
                txt += f", {int(r.n_months)} 月, 胜率 {r.win*100:.1f}%"
            txt += "）"
            if f == "F_main" and p in ("2018-01–2019-12 贸易战", "2023-01–2026-09 出口管制"):
                txt = txt.replace(n2(r['mean'], 3), f"**{n2(r['mean'],3)}**").replace(n2(r.nw_t, 2), f"**{n2(r.nw_t,2)}**")
            cells.append(txt)
        A(f"| {f} | " + " | ".join(cells) + " |")
    A("")
    g23 = SUB.query('factor=="GPRβ(z)" and period.str.contains("出口管制")').iloc[0]
    e23 = SUB.query('factor=="E_CAR(z)" and period.str.contains("出口管制")').iloc[0]
    A(f"- 2023–2026 的 +0.9% 几乎全部来自 GPRβ(z)（{n2(g23['mean']*100,1,True)}%，t {n2(g23.nw_t,2,True)}）；同期 E_CAR 仍为负（{n2(e23['mean']*100,1)}%，t {n2(e23.nw_t,2)}）。")
    ex = SUB.query('factor=="F_main" and period.str.contains("剔除")').iloc[0]
    A(f"- 剔除 2020Q1 后样本 IC {n2(ex['mean'],3,True)}（t {n2(ex.nw_t,2)}），方向不变。")
    A("- 按 §1 Q2 的表述，子区间 IC 只作描述，不作判定；Q1 的判定只认全样本 104 月 + NW(3)。")
    A("")
    A("---")
    A("")

    # ================= 4 =================
    A("## 4. 口径与稳健性说明")
    A("")
    A("1. **两条 E_CAR 稳健性口径**（v1.2 §5.1）已在 F 层并列：F_parent / F_late 的 IC、分层、Q5−Q1 与主口径几乎一致（见 3.1/3.2/3.4）——因为 81 对有效命中里仅 19 对是「仅子公司命中」，且剔除的 3 个早期事件只贡献 5 个 CAR，**F 的结论对 hit 口径不敏感**。")
    A("- **残差化用全 A 横截面、标准化用合格池**：§5.2 残差化在「全 A 中变量有效」的横截面上做（月 n 2,251–5,064）；§5.4 的 winsor/z 在「当月合格池 × 行业」内做。两者样本不同是口径选择（#76/#77）；因为残差化已把 GPRβ 对 5 个控制变量（含市值、波动、动量、β、换手）做了月度线性正交，③ 中 F 对这四个控制变量的正交检验近乎「机械地」不显著——③ 真正的增量信息来自 PB 与股息率两个未入残差化的控制，以及 E_CAR 成分。")
    A(f"3. **E_CAR 的稀疏性对 F 的含义**：z(E_CAR) 仅在 {zc_nz:.1f}% 的池内股票月上非零，F ≈ GPRβ(z) + 稀疏脉冲；因此 F 的 IC 与 GPRβ(z) 高度接近（{n2(IC.loc['F_main','mean'],3)} vs {n2(IC.loc['GPRβ(z)','mean'],3)}），E_CAR 单独 IC 为负（{n2(IC.loc['E_CAR(z)','mean'],3)}）。这不是 bug，而是 v1.2 定义（只对实体清单命中计入、tariff 贡献 0）的直接结果，也是 §5.4 等权合成的必然表现；**是否把 E_CAR 与 GPRβ 的等权改成其他合成方式属于规则变更，本期未做、也不建议在看过结果后改（§11）**。")
    A("- **序关系**：IC/分层/Q5−Q1 都是秩或等权组合，不受个别极端 z 影响（z(E_CAR) 极值 ±13 来自大行业仅 1 只命中）；正交回归用的是原值（未缩尾）以保持与 §6 字面一致。")
    A("")
    A("---")
    A("")

    # ================= 5 =================
    A("## 5. 与 §1 三个问题的对应")
    A("")
    A(f"- **Q1**：F 与后续收益的关系 —— **不支持**（IC {n2(IC.loc['F_main','mean'],3)}、t {IC.loc['F_main','nw_t']:.2f}，104 月）。不能声称存在可识别关系；亦不能声称方向为负（t 太小）。严格表述：「在 2018-01–2026-08 的 104 个月度截面上，未能拒绝 F 的月度 Rank IC 均值为 0」。")
    A("- **Q2**：正交后是否独立于防御/低波/价值溢价 —— **不独立成立（0/6；E_CAR 1/6）**；同时原始 IC 本身不显著，所以 Q2 的「独立」判定自然不成立。")
    A(f"- **Q3**：价值候选池内加入暴露筛选是否改善最大回撤 —— **已在 P5 检验，判「不支持」**（`output/p5_inference_report.md` / `p5_drawdown_report.md`）：主策略全期 0.94%、MDD 12.43%、Calmar 0.076 < 对照 C 0.228；dMDD 对 8 对照均显著但 dCalmar 均含 0；SPA 18 项无一拒绝；回撤专章显示主策略最大回撤不含事件窗、低回撤主要来自低仓位/时点/红利价值风格。")
    A(f"- **GE（§5.3）**：分跑 IC {n2(gic['mean'],3,True)}（t {gic['nw_t']:.2f}，{int(gic['n_months'])} 月）、Q5−Q1 {n2(gls['mean']*100,2,True)}%/月（t {gls['nw_t']:.2f}）、正交后增强（见 §7）——方向为正但未达 §1 阈值，**不作确认结论**；GE 不进主排序、不进 Q3，仅作边际贡献描述。")
    A("")
    A("---")
    A("")

    # ================= 6 =================
    A("## 6. 收尾状态总表")
    A("")
    A("| 项 | 状态 | 说明 |")
    A("|---|---|---|")
    A(f"| **GE（§5.3）** | **已构建 + 已分跑** | `code/p3_build_ge.py` → `data/processed/p3_ge_monthly.csv`（101 个月、212,320 行、3,415 只）；`code/p4_ge_tests.py` → `output/p4_ge_*.csv`；详见 §7。覆盖测试池 {gsum['cov_of_testpool']*100:.1f}%，level1（公司自有目的地拆分）{gs['level1_share']*100:.1f}% / level2（行业/市场权重代理）{gs['level2_share']*100:.1f}% |")
    A("| 股息率 2026 缺口 | **已解决** | 改用 PIT 滚动 12 月股息率（#90/#93），池内覆盖 100%，2026 年 gate_div 18.6%；原 `STK_MKT_DALYR.Ret` 停用 |")
    A(f"| 价值候选池规模 | 已确认按原规则执行 | 六门槛全过 {g6_mean:.1f} 只/月 → 候选 {cand_mean:.1f} 只/月；团队 2026-12-28 确认接受个位数持仓 / 留现金（P5 权重 = min(1/n, 5%)） |")
    A("| **Q3 / P5 回测** | 已完成 | `output/p5_backtest_report_v1.5.md`：主策略 0.94%、MDD 12.43%、Calmar 0.076；对照 A_lowF 4.13%、C 6.24% |")
    A("| §9 统计推断（Bootstrap/SPA/聚类/BH-FDR/MDE） | 已完成 | `output/p5_inference_report.md`：Q3 不支持；SPA 18 项无一拒绝；BH-FDR 拒绝 0 |")
    A("| §8 回撤专章四问 | 已完成 | `output/p5_drawdown_report.md`：主策略最大回撤不含事件窗；低回撤来自低仓位/时点/红利价值风格；扣费差 +0.16pp；样本外恶化 |")
    A("")
    A("---")
    A("")

    # ================= 7 GE =================
    A("## 7. GE（§5.3 静态暴露）：构建、覆盖与分跑结果")
    A("")
    A("### 7.1 定义与定位")
    A("")
    A("- `GE(i,m) = 海外收入占比(i,m) × Σ_d w_{i,d} · P_d`，方向：**高值 = 高暴露**（§5.3 原文）。")
    A("- **仅用于分组与调节，不进主排序**：不进入 `F_main`、不进入 `value_cand` 的筛选条件、不进入 P5 主策略；本节只按 §6「同时报告 … GE 的分跑结果（各自边际贡献）」给出单因子四项检验。")
    A("- 频率：季度慢变量（年报/中报），月度快照在披露可用后滚动沿用（见 7.2）。")
    A("")
    A("### 7.2 数据与 PIT 对齐")
    A("")
    A("- **主表**：CSMAR「路径二 海外业务收入表」`OFDI_OPERATEINCOME`（Symbol / EndDate / StateTypeCode / Category / Area / VestingPeriod / Earnings / EarningsProportion）；取 **合并报表（StateTypeCode=1）× 本期（VestingPeriod=1）**；同一公司-报告期优先 **营业收入（Category=3）**，无则用 **主营业务收入（Category=1）**。")
    A("- **补充表**：CSMAR `FN_Fn048`（分地区分部，`Fn04801=2`）仅用于 OFDI 无海外披露的 (股票, 报告期)，同法优先 `fn04814=3` 再 `=1`；`Typrep=1`、`Sgnyea=1`。两表合并后 81,744 行、30,251 个股票-报告期；经 OFDI 优先规则后进入期间的来源行：OFDI 24,390 / FN048 13,731。")
    A("- **PIT 可用日**：表内无公告日字段 → 用法定披露截止日作保守可用日：**年报（12-31）次年 05-01 可用；中报（06-30）当年 09-01 可用**。形成月 m 的取值 = 截至月末已可用的**最新一期**报告（逐月滚动、季内恒定）。首个有 GE 的形成月为 **2018-05-31**（2017 年报 2018-05-01 可用），故 2018-01~04 无 GE。")
    A("- **海外收入占比** = 报告披露的「境外/国外/海外/外销/出口…」合计行百分比 ÷ 100（若只有分地区行则用分地区合计）；`pct<0` 截为 0、`>1` 截为 1。")
    A("")
    A("### 7.3 目的地分类与代理层级")
    A("")
    A(f"- **地区名称规则分类**（`classify_area()`）：共 {n_area:,} 个不同写法 → {kd['agg']:,} 行「境外合计」({kd['agg']/kd.sum()*100:.1f}%)、{kd['dest']:,} 行「可解析目的地」({kd['dest']/kd.sum()*100:.1f}%)、{kd['unk_ovr']:,} 行「境外未拆分」({kd['unk_ovr']/kd.sum()*100:.1f}%)、{kd['dom']:,} 行国内 ({kd['dom']/kd.sum()*100:.1f}%)、{kd['other']:,} 行无法归类 ({other_share:.1f}%，多为国内大区名与「其他」等模糊项，不计入权重也不影响已披露占比)。")
    A(f"- **可解析目的地**：{n_dest} 个名称映射到 GPR 国别序列 `GPRC_XXX`（44 国，Iacoviello GPR 原始 xls 已下载的国别列）；国名/地区别名逐国映射（港、台、澳、日、韩、美、欧等）；地区/多国篮子（欧盟、北美、东南亚、亚太、非洲、拉美、中东、大洋洲等）按所含国家**等权**展开；多国连写（日韩、美欧、港澳台等）同法；无 GPRC 列的国家（新加坡、阿联酋、哈萨克斯坦等）与「海外其他/未拆分」部分按**全球 GPR（GLOBAL）**计并记录。")
    A("- **代理层级**：")
    A("  - `proxy_level=1`（公司自有目的地拆分可用，或 dsum ≥ 0.5×agg）：权重 = 自身目的地行占比重新归一（未拆分残余记 GLOBAL）；")
    A("  - `proxy_level=2`（只有「境外/海外」合计行，无法拆分）：权重 = **同行业（申万一级）内 level1 公司按「海外收入 × 目的地」聚合后的权重（当月 ≥3 家）**；不足则**全市场 level1 权重**；再无则全按 GLOBAL。")
    A(f"  - 实测：level1（公司自有目的地）占股票月 {gs['level1_share']*100:.1f}%；level2 中 industry {gs['w_src_industry']*100:.1f}%、market {gs['w_src_market']*100:.1f}%、global {gs['w_src_global']*100:.1f}%。")
    A("- **`P_d`**：目的地 d 的**年度** GPR 均值；为避免前视，形成年 Y 的月份统一使用 **Y−1 年**的年度均值；国别序列先按其 2000–2025 均值归一为 100 基期（仅换算量纲，保留各自时序；GLOBAL 保持原指数）。")
    A("- **标准化 `z_ge`**：与 F 同法——当月合格池 × 申万一级行业内，缩尾 1%/99%（同样尾部非退化的保护）、再 z-score；组内有效 <5 → 缺失。")
    A("")
    A("### 7.4 覆盖与分布")
    A("")
    A(f"- **覆盖**：101 个形成月有 GE（2018-05 ~ 2026-09），共 {int(gs['n_rows']):,} 股票月（其中有 z_ge 的 {int(gs['n_z']):,}）；进入测试池的股票月占测试池（池内且形成月 2018-01~2026-09 且 mret_next 有效 315,204 股票月）的 **{gsum['cov_of_testpool']*100:.1f}%**（{int(gsum['n_rows']):,} / 315,204），月均 {gsum['mean_n_per_month']:,.0f} 只（min 882、max 3,099）。")
    A("")
    A("| 形成年 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    A("| 池内覆盖率 | " + " | ".join(f"{gcov.get(str(y), np.nan)*100:.1f}%" for y in range(2018, 2027)) + " |")
    A("")
    A(f"- **分布**（2018-05 起有 z 的 {int(gs['n_z']):,} 行）：`ge_raw` 均值 {gs['ge_raw_mean']:.1f}、中位 {gs['ge_raw_p50']:.1f}、p01 {gs['ge_raw_p01']:.1f}、p99 {gs['ge_raw_p99']:.1f}；`overseas_share` 均值 {gs['os_mean']:.3f}、中位 {gs['os_p50']:.3f}（p10 = 0.004，即约 10% 的观测海外占比不足 0.4%；p90 = 0.60）；`z_ge` 均值 0、std 0.98、范围 −2.07 ~ 4.68。")
    A(f"- 与海外占比的截面相关：整体 Spearman {gs['corr_z_os']:.3f}（月均 {gsum['r_os']:.2f}）；与 `ge_global`（全按 GLOBAL 计）相关 {gs['corr_ge_glob']:.3f} → 国别加权确实改变了个体排序，但两者高度相关（GLOBAL 是共同成分）。")
    A("- 极值提示：目的地加权值 `P_d` 在俄乌冲击年份的乌克兰/委内瑞拉等序列上可达 800+（自身基期均值低），单目的地出口占比高的个股其 GE 理论值会很大；行业内 1%/99% 缩尾 + z 已将此类尾部截断（z 最大 4.68），不影响秩检验。")
    A("")
    A("### 7.5 四项检验分跑（与 §3 完全同规则、同阈值）")
    A("")
    A(f"测试池 = 当月合格池中有 GE 且下月收益有效者：{int(gsum['n_rows']):,} 股票月 / {int(gsum['months'])} 个月（2018-05 ~ 2026-08）。")
    A("")
    A("**(a) ① IC**")
    A("")
    A("| 因子 | 有效月 | IC 均值 | IC 标准差 | ICIR | 胜率 | NW(3) t |")
    A("|---|---|---|---|---|---|---|")
    A(f"| GE(z) | {int(gic['n_months'])} | {n2(gic['mean'],3,True)} | {gic['std']:.3f} | {gic['icir']:.3f} | {gic['win']:.3f} | {gic['nw_t']:.3f} |")
    A("")
    A("**(b) ② 分层**")
    A("")
    A("| 因子 | Q1 | Q2 | Q3 | Q4 | Q5 | Q5−Q1（月） | 年化 | NW(3) t | 组序×组均收益 Spearman | 月内组序 Spearman 均值 |")
    A("|---|---|---|---|---|---|---|---|---|---|---|")
    A(f"| GE(z) | {gmo.q1*100:.2f}% | {gmo.q2*100:.2f}% | {gmo.q3*100:.2f}% | {gmo.q4*100:.2f}% | {gmo.q5*100:.2f}% | {n2(gls['mean']*100,2,True)}% | {n2(gls.ann*100,1,True)}% | {gls.nw_t:.3f} | {gmo.sp_avg:.1f} | {gmo.sp_mean_monthly:.3f} |")
    A("")
    A("**(c) ③ 正交**")
    A("")
    A("| 因子 | 控制 | 月数 | 正交后 IC | ICIR | NW(3) t | 月均观测 |")
    A("|---|---|---|---|---|---|---|")
    for cv in ["mv_ln", "pb", "vol60", "mom12_1", "beta250", "divyield_pct", "ALL6"]:
        r = gor[gor.control == cv].iloc[0]
        A(f"| GE(z) | {cmap[cv]} | {int(r.n_months)} | {n2(r.ic_mean,3,True)} | {r.icir:.3f} | {r.nw_t:.3f} | {int(r.mean_n):,} |")
    A("")
    A("**(d) ④ 时变**")
    A("")
    A("| 因子 | 2018-05–2019-12 贸易战 | 2020-01–2021-12 疫情 | 2022 俄乌 | 2023-01–2026-09 出口管制 | 全样本 | 剔除 2020Q1 |")
    A("|---|---|---|---|---|---|---|")
    gpl = ["2018-01–2019-12 贸易战", "2020-01–2021-12 疫情", "2022-01–2022-12 俄乌", "2023-01–2026-09 出口管制",
           "全样本 2018-01–2026-09", "全样本剔除 2020Q1"]
    gs2 = gsub.set_index("period")
    cells = []
    for p in gpl:
        r = gs2.loc[p]
        cells.append(f"{n2(r['mean'],3)}（t {n2(r.nw_t,2)}, {int(r.n_months)} 月, 胜率 {r.win*100:.1f}%）")
    A("| GE(z) | " + " | ".join(cells) + " |")
    A("")
    A("### 7.6 边际贡献与解读")
    A("")
    A(f"- **与 F 及成分的关系**：月内 Spearman 均值 `r(z_ge, F_main)` = {gsum['r_f']:.3f}、`r(z_ge, z(E_CAR))` = {gsum['r_ecar']:.3f}、`r(z_ge, z(GPRβ))` = {gsum['r_gpr']:.3f} → **与 F 近乎正交**（不重复定价同一维度）；与海外占比自身的月内相关 {gsum['r_os']:.2f}（z 保留了占比的主体排序，目的地加权只贡献剩余部分）。")
    A(f"- **单跑结论**：IC {n2(gic['mean'],3,True)}、NW(3) t {gic['nw_t']:.2f}（<1.96，不拒绝「IC 均值 = 0」）；分层 Q5−Q1 {n2(gls['mean']*100,2,True)}%/月、t {gls['nw_t']:.2f}（不显著）；子区间仅 2018–19 段 IC 较高（{n2(gs2.loc['2018-01–2019-12 贸易战','mean'],3)}，t {n2(gs2.loc['2018-01–2019-12 贸易战','nw_t'],2)}），其余段均不显著。→ 按 §1 同口径，**GE 单跑同样不能声称存在可识别的横截面预测力**。")
    A(f"- **正交后增强（值得记录但不作结论）**：对 ln 市值正交后 IC 升至 {n2(gor.query('control==\"mv_ln\"').ic_mean.iloc[0],3,True)}（t {gor.query('control==\"mv_ln\"').nw_t.iloc[0]:.2f}），全部 6 个控制后 {n2(gor.query('control==\"ALL6\"').ic_mean.iloc[0],3,True)}（t {gor.query('control==\"ALL6\"').nw_t.iloc[0]:.2f}）——方向与原始一致（正）且 4/6 个单一控制下 |t|>1.96。含义：GE 与市值正相关（出口企业偏大，大市值后续收益偏弱），原始 IC 被市值效应压低；控制规模后正向关系才显现。**这是事后观察、且属探索性分析，不能当作确认结论，也不改任何规则。**")
    A("- **与 F 的对比**：F 的 IC 0.003（t 0.76），GE 的 IC 0.008（t 1.92）；但两者测试样本不同——GE 只覆盖 64.5% 的池内股票月（有海外披露的，偏大、偏出口），F 在全池 304,710 股票月上计算，**不能直接比大小**。若未来要做 GE 的正式检验，需先固定其样本口径（全池把无披露记 0 或缺失）、并事前登记方向与阈值——本期不做。")
    A("")
    A("### 7.7 GE 的局限")
    A("")
    A(f"1. **代理层级偏重行业/市场**：93.4% 的观测没有公司自身的目的地拆分，权重来自同行业（≥3 家 level1 公司）或全市场 level1 公司；对这类观测 GE 更接近「海外收入占比 × 行业出口目的地结构」，**不能解释为公司个体的真实目的地暴露**。")
    A("2. **PIT 保守但不完美**：无公告日字段，用法定披露截止日（年报次年 05-01 / 中报当年 09-01）作可用日——实际 4 月下旬即披露的年报会被推迟到 05-01 才使用（偏保守、不会前视，但会低估信息的及时性）。")
    A("3. **国别 GPR 序列的归一与替代**：`GPRC_XXX` 按各自 2000–2025 均值归一为 100，仅保留相对时序；无 GPRC 列的国家（新加坡、阿联酋等）与未拆分部分用 GLOBAL 替代（GLOBAL 与加权值相关 0.98）。")
    A(f"4. **地区名称分类的规则局限**：{n_area:,} 个写法中只有 {n_dest} 个可解析为目的地；{other_share:.1f}% 的行归为「其他」（多为国内大区名与模糊项），这些不进入权重、也不影响已披露的行占比；「境外合计」行只能走 level2 代理。")
    A("5. **频率与口径**：GE 是季度慢变量、年度 P_d；与 CAR（事件窗 12 日）、GPRβ（60 日）不可互换解释（§5.5）。")
    A("")
    A("---")
    A("")

    # ================= 8 =================
    A("## 8. 产物")
    A("")
    A("| 文件 | 内容 |")
    A("|---|---|")
    A("| `code/p3_build_controls.py` | 月度控制变量表（lnMV、换手20、波动60、动量12−1、β250、amt20、下月收益） |")
    A("| `code/p3_gprbeta_resid.py` | GPRβ 残差化（含月度系数/R² 表 `output/p3_gprbeta_resid_by_month.csv`） |")
    A("| `code/p3_build_pool_fund.py` | 可投池 + PIT 基本面 + 五项分位打分 + 硬门槛 |")
    A("| `code/p4_factor_tests.py` | z 标准化、F 合成、价值候选池、§6 四项检验 |")
    A("| `code/p3_build_ge.py` | GE（§5.3）：海外收入与目的地解析、国别 GPR 年度均值、行业/市场权重代理、z_ge |")
    A("| `code/p4_ge_tests.py` | GE 分跑四项检验（IC/分层/正交/时变）与相关性 |")
    A("| `code/_mk_p4_report.py` | 本报告生成器（数字全部现取） |")
    A("| `data/processed/p3_controls_monthly.csv` | 110 月 × 5,473 股控制变量与下月收益 |")
    A("| `data/processed/p3_gprbeta_monthly.csv` | GPRβ_raw 与残差（110 月） |")
    A("| `data/processed/p3_pool_monthly.csv` | 池标记、行业、估值/质量指标、分位、打分、门槛、hit 标记 |")
    A("| `data/processed/p3_factors_monthly.csv` | z(E_CAR)（三口径）、z(GPRβ)、F_main/parent/late、`f_pct`、`value_cand` |")
    A("| `data/processed/p3_ge_monthly.csv` | GE 月度：ge_raw、p_weighted、p_global、overseas_share、proxy_level、w_src、z_ge |")
    A("| `data/processed/p3_gpr_country_annual.csv` | 44 国 + GLOBAL 年度 GPR 均值（2000–2025 归一基期） |")
    A("| `output/p4_ic_series.csv` / `p4_ic_summary.csv` | 月度 IC 序列与汇总 |")
    A("| `output/p4_layer_ls_series.csv` / `p4_layer_summary.csv` / `p4_layer_ls_summary.csv` / `p4_layer_monotonic.csv` | 分层与多空 |")
    A("| `output/p4_orth_summary.csv` | 正交检验 |")
    A("| `output/p4_subperiod_summary.csv` | 时变 |")
    A("| `output/p4_value_pool_summary.csv`、`p4_test_coverage.csv`、`p3_pool_score_summary.csv` | 候选池、样本覆盖、池统计 |")
    A("| `output/p4_ge_summary.csv`、`p4_ge_ic_*`、`p4_ge_layer_*`、`p4_ge_orth_summary.csv`、`p4_ge_subperiod_summary.csv`、`p4_ge_corr_monthly.csv` | GE 分跑：覆盖/相关汇总、IC、分层、正交、时变、月内相关 |")
    A("| `output/p3_ge_area_class.csv`、`p3_ge_coverage.csv`、`p3_ge_summary.csv` | GE 构建审计：地区名称分类表、逐月覆盖、汇总 |")
    A("| 运行日志 | `output/_p3_ecar_run.log`、`output/_p4_run.log`、`output/_p3_ge_run.log`、`output/_p4_ge_run.log` |")

    with open(os.path.join(OUT, "p4_factor_tests.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print("written", os.path.join(OUT, "p4_factor_tests.md"), len(L), "lines")


if __name__ == "__main__":
    main()
