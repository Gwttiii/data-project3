import pandas as pd
import numpy as np

m = pd.read_csv('output/p5_metrics_summary.csv')
g = pd.read_csv('output/p5_grid_summary.csv')
n = pd.read_csv('output/p5_nav_daily.csv', dtype={'date': str})
v = pd.read_csv('output/p4_value_pool_summary.csv')

best = str(g.loc[g['in_calmar'].idxmax(), 'name'])
name_map = {best: f'主策略（{best}，样本内选出）', 'A_lowF': '消融 A（F 最低30）', 'B_lowPB': '消融 B（低 PB 30）',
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

rm = m[(m.run == best)]
r_full = rm[rm.period == 'full'].iloc[0]
r_in = rm[rm.period == 'in'].iloc[0]
r_out = rm[rm.period == 'out'].iloc[0]
h = pd.read_csv('output/p5_main_holdings_daily.csv')
zero_days = (h['nhold'] == 0).mean()

ncand = v[v.formation >= '2018-01-01'].n_cand
ncand_all = v.n_cand
cand_txt = ('月均 %.1f 只（中位 %.0f、最大 %d）；2018 年以来为 0 的月份 %d 个（%s）'
            % (ncand.mean(), ncand.median(), ncand.max(), int((ncand == 0).sum()),
               ', '.join(v.loc[(v.formation >= '2018-01-01') & (v.n_cand == 0), 'formation'].tolist()) or '无'))

txt = f"""# P5 回测试运行报告（PIT 股息率修复后重跑）

> 生成 2026-12-28（v1.4，替换 03:30 的草稿版）；程序 `code/p5_backtest.py`；执行口径 `docs/P5-execution-spec.md`。
> **本轮变化**：股息率改用 CSMAR 分配文件 `TRD_Cptl` 重建的 PIT 滚动 12 月股息率（`code/p3_build_divyield.py` → `data/processed/p3_divyield_monthly.csv`），原前视字段 `STK_MKT_DALYR.Ret` 全面停用；P3 池/打分 → P4 四项检验 → P5 回测已全链重跑。**仍为试运行：对照 A/C 的执行定义待团队确认，推断统计未做，不作研究结论。**

## 1. PIT 股息率修复（详见 `docs/P5-execution-spec.md` §0）

- 停用 `STK_MKT_DALYR.Ret`（调查见 03:30 草稿版 §1：300158 2021-01-04 Ret=51.3% 对应 2022-04 才公告的 10 派 27）。
- 新口径：`DY(t) = Σ_{{CA, Exdistdt∈(t−12 月, t]}} Amount / close(t)`，`TRD_Cptl` 40,416 行（CA 有效 35,679 行，2017-01-03~2026-09-30，5,508 只）；分母用 `p3_controls_monthly.close` 月末收盘。**验证**：300158 在 2022-01-28 `DY=2.23%`（不含 10 派 27），2022-05-31 `DY=42.68%`（含 2.70 元、价 6.56）——除息日 2022-05-09 之后才计入，时点正确。
- 修复后：池内股息率覆盖 **100%**（110/110 月），`gate_div` 通过率 8–24%/年（2026 年 18.6%，修复前 1.9%）；六门槛全过 19–34 只/月；**value_cand 全期月均 {ncand_all.mean():.1f} 只（中位 {ncand_all.median():.0f}），2018 年以来 {cand_txt}**；2026 年候选合计 {int((v[v.formation>='2026-01-01'].n_cand).sum())} 只（修复前 3 只）。
- P4 四项检验不受影响（F 不含股息率）：F_main IC 0.003、t 0.758，结论同前。

## 2. 4 组网格（样本内 2018–2022，目标函数 = 扣费后 Calmar）

{gg.to_markdown(index=False)}

- 样本内 Calmar 最高为 **{best}**（{r_in.calmar:.3f}），四组 {gg['样本内Calmar'].min():.3f}–{gg['样本内Calmar'].max():.3f} 差异仍小；修复前为 c5_Q 0.398，排名翻转说明网格差异在噪声量级。

## 3. 主策略（{best}）试运行指标

- 全期年化 **{r_full.ann*100:.2f}%**、MDD **{r_full.mdd*100:.2f}%**（{r_full.mdd_peak_date}→{r_full.mdd_trough_date}）、Calmar {r_full.calmar:.3f}；样本内年化 {r_in.ann*100:.2f}%（Calmar {r_in.calmar:.3f}）；样本外 {r_out.ann*100:.2f}%（Calmar {r_out.calmar:.3f}）。
- 平均持仓 **{r_full.nhold:.1f} 只**、平均仓位 **{r_full.avgpos*100:.1f}%**、空仓日占 **{zero_days*100:.1f}%**；换手 {r_full.turnover:.2f}/年、费用累计 {r_full.fees_pct:.2f}% 期初。
- 年度净值：{yrtxt}

## 4. 7 行对照（全期 2018-01-02~2026-09-30）

{full.to_markdown(index=False)}

样本内 / 样本外分列：

{io.to_markdown(index=False)}

### 年度收益（%）

{yrd.to_markdown()}

## 5. 修复后的变化与待确认项（不作结论）

1. **对照 C（高股息 30）从 37.36% 掉到 6.20%** → 前视剔除后「高股息」不再有超常收益，原 37% 基本全是 `Ret` 前视造出来的；红利基准 1.52%、C 6.20%/Calmar 0.23 仍高于其他满仓对照，值得在推断阶段看是否显著（风格：红利）。
2. **主策略全期年化从 3.30% 降到 {r_full.ann*100:.2f}%**、MDD 从 7.55% 升到 {r_full.mdd*100:.2f}%：管道中股息门槛变严（通过率 8–24% vs 修复前被前视抬高的 17–24% 且 2026 段近乎 0），候选池更小更集中，样本外（2023–2026）转负；样本内 {r_in.ann*100:.2f}%（原先 2.48%）基本持平。
3. **网格翻转**（c4_Q 取代 c5_Q，Calmar 0.295 vs 0.285）说明 4 组差异在噪声内；「样本内选优」的样本内优势不实质。
4. **待团队确认（两项执行层定义，未锁定前不能跑推断统计）**：
   - 消融 A：现为「池内 F 最低 30 只等权」，年化 {full.loc[0,'年化']} 附近极低且 MDD 巨大（极端尾部）；是否改为「F 最低三分之一（与 §6 分层 Q1 同义）全池等权」？
   - 对照 C：保留「池内 PIT 股息率最高 30 只」，还是直接以中证红利（H00922）全收益作红利基准（`BM_000922` 已在库）？
5. 主策略低收益、低回撤的结构性原因仍是 v1.3 的「候选不足 20 → 唯一个位数持仓 + 单票 5% 上限 → 长期现金 70%+」：必须同时披露平均仓位与现金拖累，否则会被误读为「策略无效」。

## 6. 下一步

1. 团队确认 A / C 定义 → 锁定 → 冻结回测与 `docs/P5-execution-spec.md`。
2. 写 `code/p5_inference.py`：事件块 Bootstrap（2,000，seed 20261227 起）、SPA（White RC + stepM）、三层聚类 SE、BH-FDR、MDE。
3. 回撤专章四问（§8）：事件期归因（行业/个股）、相对 C/D 的风格来源、扣费前后 MDD 差、样本外偏离。
"""
open('output/p5_backtest_report_v1.4.md', 'w', encoding='utf-8').write(txt)
print('written', len(txt), 'best', best)
print(full[['策略', '年化', '最大回撤', 'Calmar']].head(7).to_string())
