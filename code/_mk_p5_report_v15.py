# -*- coding: utf-8 -*-
"""生成 P5 回测报告 v1.5（对照口径确认后重跑）。"""
import pandas as pd

m = pd.read_csv('output/p5_metrics_summary.csv')
ap = pd.read_csv('output/p5_appendix_metrics.csv')
g = pd.read_csv('output/p5_grid_summary.csv')
n = pd.read_csv('output/p5_nav_daily.csv', dtype={'date': str})
v = pd.read_csv('output/p4_value_pool_summary.csv')
h = pd.read_csv('output/p5_main_holdings_daily.csv')
from datetime import datetime
_ts = datetime.now().strftime('%Y-%m-%d %H:%M') + ' UTC+8'

best = str(g.loc[g['in_calmar'].idxmax(), 'name'])
name_map = {best: f'主策略（{best}，样本内选出）', 'A_lowF': '消融 A（F 最低 1/3 全池等权）',
            'B_lowPB': '消融 B（低 PB 30）', 'C_div': '对照 C（高股息 30）', 'D_lowVol': '对照 D（低波 30）',
            'E_highF': '对照 E（高 F 30）', 'BM_000300': '基准 沪深300', 'BM_000905': '基准 中证500',
            'BM_000922': '基准 中证红利', 'BM_000985': '基准 中证全指'}


def fmt_rows(df, run_map):
    rows = []
    for run in run_map:
        for per in ['full', 'in', 'out']:
            r = df[(df.run == run) & (df.period == per)].iloc[0]
            rows.append({
                '策略': run_map[run],
                '区间': {'full': '全期', 'in': '样本内', 'out': '样本外'}[per],
                '年化': '%.2f%%' % (r.ann * 100),
                '最大回撤': '%.2f%%' % (r.mdd * 100),
                '峰日': r.mdd_peak_date, '谷日': r.mdd_trough_date,
                'Calmar': ('—' if pd.isna(r.calmar) else '%.2f' % r.calmar),
                '换手': '%.2f' % r.turnover,
                '费用占期初': '%.2f%%' % r.fees_pct,
                '平均仓位': ('—' if pd.isna(r.avgpos) else '%.1f%%' % (r.avgpos * 100)),
                '平均持仓': ('—' if pd.isna(r.nhold) else '%.1f' % r.nhold),
            })
    return pd.DataFrame(rows)


t = fmt_rows(m, name_map)
full = t[t.区间 == '全期'][['策略', '年化', '最大回撤', '峰日', '谷日', 'Calmar', '换手', '费用占期初', '平均仓位', '平均持仓']]
io = t[t.区间 != '全期']

app_map = {'A_lowF_30': '附录 A1：旧口径（F 最低 30 只、行业≤7、等权 1/30）',
           'A_lowF_q1': '附录 A2：F 最低 20%（§6 分层 Q1 精确边界，全池等权）'}
ta = fmt_rows(ap, app_map)
ta_full = ta[ta.区间 == '全期'][['策略', '年化', '最大回撤', '峰日', '谷日', 'Calmar', '换手', '费用占期初', '平均仓位', '平均持仓']]
ta_io = ta[ta.区间 != '全期']

gg = g[['name', 'cap', 'freq', 'in_ann', 'in_mdd', 'in_calmar', 'full_ann', 'full_mdd', 'full_calmar', 'full_avgpos', 'full_nhold']].copy()
for c in ['in_ann', 'in_mdd', 'full_ann', 'full_mdd']:
    gg[c] = (gg[c] * 100).round(2)
gg['in_calmar'] = gg.in_calmar.round(3)
gg['full_calmar'] = gg.full_calmar.round(3)
gg['full_avgpos'] = (gg.full_avgpos * 100).round(1)
gg['full_nhold'] = gg.full_nhold.round(1)
gg = gg.rename(columns={'name': '组合', 'cap': '单票上限', 'freq': '再平衡', 'in_ann': '样本内年化%', 'in_mdd': '样本内MDD%',
                        'in_calmar': '样本内Calmar', 'full_ann': '全期年化%', 'full_mdd': '全期MDD%', 'full_calmar': '全期Calmar',
                        'full_avgpos': '平均仓位%', 'full_nhold': '平均持仓'})

# 年度收益（主表）
yr_all = {}
for c, lab in [('sel_main', '主策略'), ('A_lowF', 'A(新)'), ('B_lowPB', 'B'), ('C_div', 'C'), ('D_lowVol', 'D'),
               ('E_highF', 'E'), ('BM_000300', '300'), ('BM_000922', '红利')]:
    s = n.set_index('date')[c]
    yy = (s.groupby(s.index.str[:4]).last() / s.groupby(s.index.str[:4]).first() - 1) * 100
    yr_all[lab] = yy.round(1)
yrd = pd.DataFrame(yr_all)
yrtxt = ' | '.join('%s %+.1f%%' % (k, v_) for k, v_ in yr_all['主策略'].items())

# 年度收益（附录）
yr_app = {}
for c, lab in [('A_lowF', 'A 新(F 最低 1/3)'), ('A_lowF_q1', 'A2(F 最低 20%)'), ('A_lowF_30', 'A1(旧 F 最低 30)')]:
    s = n.set_index('date')[c]
    yy = (s.groupby(s.index.str[:4]).last() / s.groupby(s.index.str[:4]).first() - 1) * 100
    yr_app[lab] = yy.round(1)
yrd_app = pd.DataFrame(yr_app)

# 取主策略与 A 的行
def row(df, run, per):
    return df[(df.run == run) & (df.period == per)].iloc[0]

r_main = row(m, best, 'full'); r_main_in = row(m, best, 'in'); r_main_out = row(m, best, 'out')
r_a = row(m, 'A_lowF', 'full'); r_a_in = row(m, 'A_lowF', 'in'); r_a_out = row(m, 'A_lowF', 'out')
r_a30 = row(ap, 'A_lowF_30', 'full'); r_q1 = row(ap, 'A_lowF_q1', 'full')
r_b = row(m, 'B_lowPB', 'full'); r_c = row(m, 'C_div', 'full'); r_d = row(m, 'D_lowVol', 'full'); r_e = row(m, 'E_highF', 'full')

zero_days = (h['nhold'] == 0).mean()
ncand = v[v.formation >= '2018-01-01'].n_cand
ncand_all = v.n_cand
cand_zero = v.loc[(v.formation >= '2018-01-01') & (v.n_cand == 0), 'formation'].tolist()

txt = f"""# P5 回测报告（v1.5：对照口径确认后重跑）

> 生成 {_ts}；程序 `code/p5_backtest.py`（v1.6 sorted 卖单修订）；执行口径 `docs/P5-execution-spec.md`；对照口径修订见 `docs/PROTOCOL.md` §8 与 §13 P1-v1.4。
> **状态（{_ts}）：§9 推断统计（`p5_inference.py`）与 §8 回撤专章四问（`p5_drawdown.py`）均已完成 → 本报告数值可正式引用**（须与 `output/p5_inference_report.md`、`output/p5_drawdown_report.md` 并用；回撤专章显示主策略最大回撤 12.43% 不在事件窗、低回撤主要来自低仓位与红利价值风格）。
> **v1.6 修订（2026-12-28，团队同意）**：对照组/分位组合卖单生成由 `held - target` 集合迭代改为 `sorted(held - target)`，消除 PYTHONHASHSEED 依赖（PYTHONHASHSEED=0/1 两次重跑输出文件 SHA256 完全一致）。重跑后 **A_lowF 数值微调**：全期年化 4.11%→4.13%、Calmar 0.1066→0.1069、MDD 38.60% 与峰谷日 2018-01-08→2018-10-18 不变；E_highF 仅均持仓数 30.200→30.209、费用 8.6671%→8.6671%（差 1e-5），年化与 MDD 逐位不变；主策略、B/C/D、基准逐位不变；附录 A1/A2 年化/MDD 不变（均持仓数微调：A2 583.70→583.73、A1 30.12→30.11）。

## 1. 本轮变化（对照口径确认，团队 2026-12-28 02:35）

- **消融 A 改口径**：由「池内 F 最低 30 只、行业≤7、等权 1/30」（旧口径，全期为极端尾部）改为「**池内 F_main 最低三分之一（分位 ≤1/3）全部股票、全池等权、满仓、月度调仓、无行业配额**」，与 §6 分层组同一构造，即"低暴露池不筛价值"的等权组合。旧口径降为**附录 A1（`A_lowF_30`）**；另加**附录 A2（`A_lowF_q1` = F 最低 20%，§6 分层 Q1 的精确五分位边界）**，用于确认 A 的结论对分位边界不敏感。
- **对照 C 保留**：池内 PIT 滚动 12 月股息率（`TRD_Cptl` 重建）最高 30 只，构造不变。**中证红利（000922）仅作基准、不替代对照 C**。
- **B/D/E、主策略、网格、基准均未改动**；重跑后主策略与 B–E、基准的全部指标与 v1.4 逐位相同（引擎抽样校验通过），只有 A 列发生变化。
- **性质披露**：A 的改口径是团队在查看 P5 v1.4 结果后作出的**对照定义事后修正**（旧 A 年化 −8.9%、MDD 67.2%，明显是极端尾部而非"低暴露池"）；主策略的任何规则、阈值、参数均未改动。这一时点与理由已在 `docs/PROTOCOL.md` §13 P1-v1.4 留痕，最终报告必须如实披露。

## 2. 4 组网格（样本内 2018–2022，目标函数 = 扣费后 Calmar）

{gg.to_markdown(index=False)}

- 样本内 Calmar 最高 **{best}**（{r_main_in.calmar:.3f}）；四组 {gg['样本内Calmar'].min():.3f}–{gg['样本内Calmar'].max():.3f} 差异在噪声量级，样本内选优不构成实质优势。

## 3. 主策略（{best}）

- 全期年化 **{r_main.ann*100:.2f}%**、MDD **{r_main.mdd*100:.2f}%**（{r_main.mdd_peak_date}→{r_main.mdd_trough_date}，持续 {int(r_main.suffer)} 交易日、修复 {int(r_main.repair)} 日）、Calmar {r_main.calmar:.3f}；样本内 {r_main_in.ann*100:.2f}%（Calmar {r_main_in.calmar:.3f}）、样本外 {r_main_out.ann*100:.2f}%（Calmar {r_main_out.calmar:.3f}）。
- 平均持仓 **{r_main.nhold:.1f} 只**、平均仓位 **{r_main.avgpos*100:.1f}%**、空仓日占 **{zero_days*100:.1f}%**；换手 {r_main.turnover:.2f}/年、费用累计 {r_main.fees_pct:.2f}% 期初。
- 年度净值：{yrtxt}

## 4. 7 行对照（全期 2018-01-02~2026-09-30；A = 新口径）

{full.to_markdown(index=False)}

样本内 / 样本外分列：

{io.to_markdown(index=False)}

### 年度收益（%）

{yrd.to_markdown()}

## 5. 消融 A 的三种口径（附录）

附录表保存在 `output/p5_appendix_metrics.csv`，净值列在 `output/p5_nav_daily.csv`（`A_lowF_q1`、`A_lowF_30`）。

{ta_full.to_markdown(index=False)}

样本内 / 样本外：

{ta_io.to_markdown(index=False)}

年度收益（%）：

{yrd_app.to_markdown()}

- **A 三口径的关系**：1/3 全池（4.1%/Calmar 0.107）> 1/5 全池（2.2%/Calmar 0.053）>> 旧 30 只（−8.9%/Calmar −0.132），三者均为满仓、月度调仓。分位边界加严（1/3→1/5）收益减半 → 正收益集中在"轻度低暴露"区间；旧 30 只在行业配额下集中于少数高波动股（2018 年 −44%、2026 年 −21.9%）→ 与 §6 分层 Q1 语义不符，故降为附录。**结论：以全池分位组合（A_lowF）作为消融 A 的主口径是合理且稳健的读法，但 A 的收益水平本身对分位边界敏感这一事实须写进局限。**

## 6. 解读要点

1. **主策略相对消融 A（关键）**：全期年化 {r_main.ann*100:.2f}% vs {r_a.ann*100:.2f}%、Calmar {r_main.calmar:.3f} vs {r_a.calmar:.3f}（**A 全期风险调整后优于主策略**）；但两者仓位 {r_main.avgpos*100:.1f}% vs {r_a.avgpos*100:.1f}%，绝对收益不可直接比。分区间：样本内主策略 {r_main_in.ann*100:.2f}%（Calmar {r_main_in.calmar:.3f}）优于 A {r_a_in.ann*100:.2f}%（Calmar {r_a_in.calmar:.3f}）；样本外主策略 {r_main_out.ann*100:.2f}%（{r_main_out.calmar:.3f}）远差于 A {r_a_out.ann*100:.2f}%（{r_a_out.calmar:.3f}）。即**主策略相对"低暴露全池等权"只在样本内占优、样本外明显落后**，且其低收益主要来自 v1.3 的个位数持仓 + 5% 单票上限造成的长期现金拖累（平均仓位 {r_main.avgpos*100:.1f}%、空仓日 {zero_days*100:.1f}%）；**读 P5 时必须同时报平均仓位与现金拖累**。
2. **对照 C（高股息 30，PIT 修正）**：年化 {r_c.ann*100:.2f}%、Calmar {r_c.calmar:.3f}，仍高于其他满仓对照与全部基准（300 {row(m,'BM_000300','full').ann*100:.2f}%、500 {row(m,'BM_000905','full').ann*100:.2f}%、红利 {row(m,'BM_000922','full').ann*100:.2f}%、全指 {row(m,'BM_000985','full').ann*100:.2f}%）→ 红利风格在 2018–2026 占优，需在推断阶段检验其对主策略的"风格来源"贡献（§8 回撤专章四问②）。
3. **对照 E（高暴露 30）**：年化 {r_e.ann*100:.2f}%、Calmar {r_e.calmar:.3f}；A（低暴露全池）{r_a.ann*100:.2f}% 高于 E 约 {abs(r_a.ann-r_e.ann)*100:.1f}pp/年，方向与"低暴露占优"一致（但 A 是 ~974 只等权组合、E 是 30 只，两者构造不同，仅作方向参考）。
4. **样本外偏离**：主策略样本内 {r_main_in.ann*100:.2f}% → 样本外 {r_main_out.ann*100:.2f}%（{r_main_out.ann*100-r_main_in.ann*100:+.1f}pp），样本外 MDD 反而更大（{r_main_out.mdd*100:.1f}%）；A 样本外 {r_a_out.ann*100:.2f}% 明显好于样本内 {r_a_in.ann*100:.2f}%（{r_a_out.ann*100-r_a_in.ann*100:+.1f}pp）——**低暴露风格在 2023–2026 表现更好，但主策略样本外年化为负**，值得在推断与回撤专章追问。
5. **候选池**：全期月均 {ncand_all.mean():.1f} 只（中位 {ncand_all.median():.0f}），2018 年以来 {ncand.mean():.1f} 只、为 0 的月份 {len(cand_zero)} 个（{', '.join(cand_zero) or '无'}）。

## 7. P5 余下工作（均已完成，2026-12-28 03:35 UTC+8 收口）

1. `code/p5_inference.py`（已完成）：事件块 Bootstrap（2,000 次，seed 20261227 起）、SPA（White RC + stepM）、三层聚类 SE、BH-FDR、MDE —— 见 `output/p5_inference_report.md`；Q3 按 §1 判「不支持」（dMDD 对 8 对照 95%CI 均不含 0，但 dCalmar 均含 0；主策略 Calmar 0.076 < C 0.228），SPA 18 检验无一拒绝，BH-FDR 主家族 18 项拒绝 0。
2. 回撤专章四问（已完成，`code/p5_drawdown.py`）：① 最大回撤 12.43%（2026-01-23→2026-07-09）0 个事件窗、前 5 只个股占 52%；② 低回撤主要来自低仓位（均 20.3%，股票腿 MDD 29.80%）+ 空仓时点 + 红利价值风格，非暴露筛选；③ 净→毛 MDD 差 +0.16pp；④ 样本外年化 −2.42pp、MDD +5.96pp、Calmar 比 −0.139。见 `output/p5_drawdown_report.md`。
3. 冻结：`p5_backtest.py`、`p5_metrics_summary.csv`、`p5_appendix_metrics.csv` 及上述两份专项报告与全部 `p5_dd_*`/`p5_inf_*` 的 SHA256 已入 `docs/lock_record.md`（v1.6 回撤专章；v1.7 sorted 修订重跑），之后不再改回测规则。
"""
open('output/p5_backtest_report_v1.5.md', 'w', encoding='utf-8').write(txt)
print('written', len(txt), 'best', best)
print(full[['策略', '年化', '最大回撤', 'Calmar', '平均仓位']].to_string(index=False))
