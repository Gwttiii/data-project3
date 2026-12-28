import pandas as pd
import numpy as np

m = pd.read_csv('output/p5_metrics_summary.csv')
g = pd.read_csv('output/p5_grid_summary.csv')
n = pd.read_csv('output/p5_nav_daily.csv', dtype={'date': str})

name_map = {'main_c5_Q': '主策略（c5_Q）', 'A_lowF': '消融 A（F 最低30）', 'B_lowPB': '消融 B（低 PB 30）',
            'C_div': '对照 C（高股息 30）', 'D_lowVol': '对照 D（低波 30）', 'E_highF': '对照 E（高 F 30）',
            'BM_000300': '基准 沪深300', 'BM_000905': '基准 中证500', 'BM_000922': '基准 中证红利', 'BM_000985': '基准 中证全指'}
rows = []
for run in name_map:
    for per in ['full', 'in', 'out']:
        r = m[(m.run == run) & (m.period == per)].iloc[0]
        rows.append({
            '策略': name_map[run],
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
t = pd.DataFrame(rows)
full = t[t.区间 == '全期'][['策略', '年化', '最大回撤', '峰日', '谷日', 'Calmar', '换手', '费用占期初', '平均仓位', '平均持仓']]
io = t[t.区间 != '全期']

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

yr_all = {}
for c, lab in [('sel_main', '主策略'), ('A_lowF', 'A'), ('B_lowPB', 'B'), ('C_div', 'C'), ('D_lowVol', 'D'),
               ('E_highF', 'E'), ('BM_000300', '300'), ('BM_000922', '红利')]:
    s = n.set_index('date')[c]
    yy = (s.groupby(s.index.str[:4]).last() / s.groupby(s.index.str[:4]).first() - 1) * 100
    yr_all[lab] = yy.round(1)
yrd = pd.DataFrame(yr_all)
yrtxt = ' | '.join('%s %+.1f%%' % (k, v) for k, v in yr_all['主策略'].items())

txt = f"""# P5 回测试运行报告（草稿 — 待 PIT 修正后重跑，不作研究结论）

> 生成 2026-12-28；程序 `code/p5_backtest.py`；执行口径 `docs/P5-execution-spec.md`。**阻断事项：CSMAR `STK_MKT_DALYR.Ret`（股息率）经核查含前视，value_cand 的股息门槛/打分、对照 C 与正交控制中的股息率均受污染；2026 年该字段覆盖仅 19.8%。须以 CSMAR 分配文件（TRD_Cptl）自建 PIT 滚动 12 月股息率后重建 value_cand 并重跑 P4/P5。以下数字仅供检查引擎是否按规则运转，不得引用。**

## 1. 数据阻断与修正（详见 `docs/P5-execution-spec.md` §0）

- **前视证据**：300158 振东制药 2021-01-04 `Ret=51.3%`（对应 2021 年度「10 派 27 元」，2022-04-22 预案、2022-05-09 除息）；601919 中远海控 2022-01-04 `Ret=17.3%`（对应 2022 年度分红）。该字段的「每股股息」系按最新年度分红回填历史。
- **2026 补数结果**：团队补导 2026-01-05~2026-09-30 `STK_MKT_DALYR`，Ret 仅 1,100/5,614 只有值（19.8%）→ 2026 年 `gate_div` 通过率 1.9%、六门槛全过 3–4 只/月、value_cand 自 2026-03 起为 0（2026 年全年 value_cand 3 只，2025 年 82 只）。
- **修正方案**：CSMAR 单表查询 → 分配文件（分红送配，`TRD_Cptl`）：`Stkcd, Disttyp(CA), Arnodt 公告日, Exdistdt 除权除息日, Paydt, Amount 每股现金红利`，2017-01-01~2026-09-30 全部 A 股 → 按月滚动：`DY(t) = Σ_{{Exdistdt∈(t−12m, t]}} Amount / 月末收盘价`（仅用已除息记录，PIT）。重建后重跑 P3 池/打分 → P4 → P5。

## 2. 4 组网格（样本内 2018–2022，目标函数 = 扣费后 Calmar）

{gg.to_markdown(index=False)}

- 样本内 Calmar 最高为 **c5_Q（单票 5%、季度再平衡，0.398）**，但四组差异很小（0.380–0.398），且样本内年化均仅 2.0–2.7%。

## 3. 主策略（c5_Q）试运行指标

- 平均持仓 **4.5 只**、平均仓位 22.2%（空仓天数占 8.7%）；14 个触发事件中 2 个（E60/E61，2026-07/08）因 2026 年 value_cand=0 **无法建仓**。
- 年度净值：{yrtxt}
- 成交记录：563 笔（build 155、switch 252、rebal 122、exit 34），涉及 114 只股票。

## 4. 7 行对照（全期 2018-01-02~2026-09-30）

{full.to_markdown(index=False)}

样本内 / 样本外分列：

{io.to_markdown(index=False)}

### 年度收益（%）

{yrd.to_markdown()}

## 5. 试运行观察（不作结论）

1. **主策略 2018–2022 样本内 Calmar 0.398、年化 2.5%、MDD 6.2%**，样本外年化 4.2%、Calmar 0.552：组合多数时间仓位很低（个位数持仓 + 现金 70%+），收益/回撤都远小于满仓对照——与 v1.3「接受个位数持仓/留现金」的直接后果一致，P5 报告必须同时报平均仓位与现金拖累。
2. **对照 C（高股息 30）年化 37.4%** 明显异常：极可能主要由 `Ret` 前视（选到未来高分红股票）驱动，PIT 重建后需重新评估。
3. **消融 A（F 最低 30）年化 −8.9%、MDD 67%**：取 F 最低的极端尾部（含 E_CAR 极端负值/低 GPRβ 股），与 §6 分层 Q1 全组含义不同；若团队认为「低暴露池」应定义为「F 最低分位全池等权」而非「最低 30 只」，请在 PIT 修正前确认（属执行层定义）。
4. 上述两项说明：**当前对照定义（尤其 A、C）对结果影响大，需团队确认后锁定**，再跑推断统计。

## 6. 下一步

1. 团队补导 `TRD_Cptl` 分配文件 → 重建 PIT 滚动 12 月股息率 → 重跑 `p3_build_pool_fund.py` / `p4_factor_tests.py` / `p5_backtest.py`（并复核 P4 报告的门槛通过率数字）。
2. 写 `code/p5_inference.py`：事件块 Bootstrap（2,000，seed 20261227 起）、SPA（White RC + stepM）、三层聚类 SE、BH-FDR、MDE。
3. 回撤专章四问（§8）：事件期归因（行业/个股）、相对 C/D 的风格来源、扣费前后 MDD 差、样本外偏离。
"""
open('output/p5_backtest_report_draft.md', 'w', encoding='utf-8').write(txt)
print('written', len(txt))
print(full[['策略', '年化', '最大回撤', 'Calmar']].to_string())
