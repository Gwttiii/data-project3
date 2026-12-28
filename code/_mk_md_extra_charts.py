# -*- coding: utf-8 -*-
"""详细版 MD 补充图表：全部数据取自冻结输出 p4_*.csv / p5_*.csv，不新算任何统计量。"""
import csv, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']
plt.rcParams['axes.unicode_minus'] = False

OUT = r'D:/2026-12-27-19-50-15/output/p4p5-final/assets'
DATA = r'D:/2026-12-27-19-50-15/output'

TEAL   = '#2E75B6'
TEAL_D = '#1F4E79'
BLUE_M = '#5B9BD5'
BLUE_L = '#8FAADC'
GRAY   = '#7F8C99'
ORANGE = '#C55A11'
RED    = '#C00000'

def rows(name):
    with open(os.path.join(DATA, name), encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

def style(ax):
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    ax.grid(axis='y', ls='--', alpha=0.35)
    ax.set_axisbelow(True)

def save(fig, name):
    fig.savefig(os.path.join(OUT, name), dpi=200, bbox_inches='tight',
                facecolor='white')
    plt.close(fig)
    print('saved', name)

# ---------- 图4-3 四因子五分组月均收益 ----------
fac_q = {}
for r in rows('p4_layer_summary.csv'):
    if r['factor'] in ('F_main', 'GPRβ(z)', 'E_CAR(z)'):
        fac_q.setdefault(r['factor'], [None]*5)
        fac_q[r['factor']][int(r['q'])-1] = float(r['mean'])*100
for r in rows('p4_ge_layer_summary.csv'):
    if r['factor'] == 'GE(z)':
        fac_q[r['factor']] = [float(r['mean'])*100 for _ in range(0)] or \
                             [float(r['mean'])*100]
# GE rows q=1..5
ge = [None]*5
for r in rows('p4_ge_layer_summary.csv'):
    ge[int(r['q'])-1] = float(r['mean'])*100
fac_q['GE(z)'] = ge

order = ['F_main', 'GPRβ(z)', 'E_CAR(z)', 'GE(z)']
colors4 = [TEAL_D, BLUE_M, BLUE_L, GRAY]
x = np.arange(5)
w = 0.19
fig, ax = plt.subplots(figsize=(9.6, 4.2))
for i, f in enumerate(order):
    ax.bar(x + (i-1.5)*w, fac_q[f], w, label=f, color=colors4[i])
ax.set_xticks(x); ax.set_xticklabels([f'Q{i+1}（低）' if i == 0 else
                                      f'Q{i+1}（高）' if i == 4 else f'Q{i+1}'
                                      for i in range(5)])
ax.set_ylabel('月均收益（%）')
ax.set_ylim(0, 1.35)
ax.axhline(0, color='#333', lw=0.8)
style(ax)
ax.legend(frameon=False, ncol=4, fontsize=10)
ax.set_title('四因子五分组月均收益（2018-01 至 2026-09，等权分组）', fontsize=13,
             fontweight='bold', color=TEAL_D)
save(fig, 'fig_md_quintile_all.png')

# ---------- 图4-4 分阶段 IC ----------
subs, means, ts = [], [], []
keep = ['贸易战', '疫情', '俄乌', '出口管制', '全样本']
for r in rows('p4_subperiod_summary.csv'):
    if r['factor'] != 'F_main' or '剔除' in r['period']:
        continue
    p = r['period']
    for k in keep:
        if k in p:
            subs.append(k if k != '全样本' else '全样本')
            means.append(float(r['mean']))
            ts.append(float(r['nw_t']))
fig, ax = plt.subplots(figsize=(9.2, 4.0))
cols = [BLUE_M if s != '全样本' else TEAL_D for s in subs]
bars = ax.bar(range(len(subs)), means, 0.55, color=cols)
for i, (m, t) in enumerate(zip(means, ts)):
    ax.text(i, m + (0.0012 if m >= 0 else -0.0022), f'{m:+.4f}\n(t={t:.2f})',
            ha='center', va='bottom' if m >= 0 else 'top', fontsize=10)
ax.axhline(0, color='#333', lw=0.8)
ax.set_xticks(range(len(subs)))
ax.set_xticklabels(['贸易战\n2018-19', '疫情\n2020-21', '俄乌\n2022',
                    '出口管制\n2023-26', '全样本\n2018-26'], fontsize=10.5)
ax.set_ylabel('月度 Rank IC 均值')
ax.set_ylim(-0.016, 0.016)
style(ax)
ax.set_title('F_main 分阶段月度 Rank IC（括号内为 Newey–West(3) t 值）', fontsize=13,
             fontweight='bold', color=TEAL_D)
save(fig, 'fig_md_subperiod_ic.png')

# ---------- 图4-5 正交检验 |t| ----------
ctrls = ['mv_ln', 'pb', 'vol60', 'mom12_1', 'beta250', 'divyield_pct']
ctrl_lb = ['ln市值', 'PB', '60日波动', '12月动量', '250日β', '股息率']
orth = {}
for fn in ('p4_orth_summary.csv', 'p4_ge_orth_summary.csv'):
    for r in rows(fn):
        orth[(r['factor'], r['control'])] = float(r['nw_t'])
facs = ['F_main', 'E_CAR(z)', 'GPRβ(z)', 'GE(z)']
x = np.arange(len(ctrls)); w = 0.19
fig, ax = plt.subplots(figsize=(10.2, 4.3))
for i, f in enumerate(facs):
    vals = [abs(orth[(f, c)]) for c in ctrls]
    ax.bar(x + (i-1.5)*w, vals, w, label=f, color=colors4[i])
ax.axhline(1.96, color=RED, ls='--', lw=1.2)
ax.text(5.62, 2.02, '|t| = 1.96', color=RED, fontsize=10, ha='right')
ax.set_xticks(x); ax.set_xticklabels(ctrl_lb, fontsize=10.5)
ax.set_ylabel('|NW(3) t 值|')
style(ax)
ax.legend(frameon=False, ncol=4, fontsize=10)
ax.set_title('正交检验：控制单一变量后的 |t| 值（超越红线即显著）', fontsize=13,
             fontweight='bold', color=TEAL_D)
save(fig, 'fig_md_orth_t.png')

# ---------- 图4-7 毛收益 vs 费后年化 ----------
runs, gross, net = [], [], []
lb = {'main_c4_Q': '主策略', 'A_lowF': '消融A', 'B_lowPB': '对照B',
      'C_div': '对照C', 'D_lowVol': '对照D', 'E_highF': '对照E'}
for r in rows('p5_dd_cost.csv'):
    runs.append(lb[r['run']]); gross.append(float(r['ann_gross'])*100)
    net.append(float(r['ann_net'])*100)
x = np.arange(len(runs)); w = 0.34
fig, ax = plt.subplots(figsize=(9.6, 4.2))
ax.bar(x-w/2, gross, w, label='费前年化', color=BLUE_L)
ax.bar(x+w/2, net, w, label='费后年化', color=TEAL_D)
for i in range(len(runs)):
    ax.text(x[i]-w/2, gross[i]+0.12, f'{gross[i]:.2f}', ha='center', fontsize=9)
    ax.text(x[i]+w/2, net[i]+0.12 if net[i] >= 0 else net[i]-0.35,
            f'{net[i]:.2f}', ha='center', fontsize=9)
ax.axhline(0, color='#333', lw=0.8)
ax.set_xticks(x); ax.set_xticklabels(runs, fontsize=10.5)
ax.set_ylabel('年化收益（%）')
style(ax)
ax.legend(frameon=False, fontsize=10)
ax.set_title('六个组合：费前 vs 费后年化收益（全期 2018-01 至 2026-09）', fontsize=13,
             fontweight='bold', color=TEAL_D)
save(fig, 'fig_md_gross_net.png')

# ---------- 图4-8 样本内 / 样本外年化 ----------
runs, ain, aout = [], [], []
for r in rows('p5_dd_oos.csv'):
    runs.append(lb[r['run']])
    ain.append(float(r['ann_in'])*100); aout.append(float(r['ann_out'])*100)
x = np.arange(len(runs)); w = 0.34
fig, ax = plt.subplots(figsize=(9.6, 4.2))
ax.bar(x-w/2, ain, w, label='样本内 2018-2022', color=BLUE_M)
ax.bar(x+w/2, aout, w, label='样本外 2023-2026', color=TEAL_D)
for i in range(len(runs)):
    ax.text(x[i]-w/2, ain[i]+0.12 if ain[i] >= 0 else ain[i]-0.42,
            f'{ain[i]:.2f}', ha='center', fontsize=9)
    ax.text(x[i]+w/2, aout[i]+0.12 if aout[i] >= 0 else aout[i]-0.42,
            f'{aout[i]:.2f}', ha='center', fontsize=9)
ax.axhline(0, color='#333', lw=0.8)
ax.set_xticks(x); ax.set_xticklabels(runs, fontsize=10.5)
ax.set_ylabel('年化收益（%）')
style(ax)
ax.legend(frameon=False, fontsize=10)
ax.set_title('样本内 / 样本外年化收益对比：主策略优势未延续', fontsize=13,
             fontweight='bold', color=TEAL_D)
save(fig, 'fig_md_oos_ann.png')

# ---------- 图4-9 BH-FDR 18 项 ----------
items, ps, qs, grp = [], [], [], []
gname = {'orth6': '正交检验', 'sub4': '分阶段检验', 'diff8': '收益差检验'}
for _k in list(gname):
    pass
def gname_of(g):
    if '正交' in g: return '正交检验'
    if '分阶段' in g: return '分阶段检验'
    return '收益差检验'
gcolor = {'正交检验': BLUE_M, '分阶段检验': BLUE_L, '收益差检验': GRAY}
short = {'F_main ⊥ mv_ln': 'F⊥市值', 'F_main ⊥ pb': 'F⊥PB',
         'F_main ⊥ vol60': 'F⊥波动', 'F_main ⊥ mom12_1': 'F⊥动量',
         'F_main ⊥ beta250': 'F⊥β', 'F_main ⊥ divyield_pct': 'F⊥股息率',
         'F_main IC · 2018-01–2019-12 贸易战': 'IC·贸易战',
         'F_main IC · 2020-01–2021-12 疫情': 'IC·疫情',
         'F_main IC · 2022-01–2022-12 俄乌': 'IC·俄乌',
         'F_main IC · 2023-01–2026-09 出口管制': 'IC·出口管制',
         '主策略 − A_lowF': '主−A', '主策略 − B_lowPB': '主−B',
         '主策略 − C_div': '主−C', '主策略 − D_lowVol': '主−D',
         '主策略 − E_highF': '主−E', '主策略 − BM_000985': '主−中证全指',
         '主策略 − A_lowF_q1': '主−A(Q1)', '主策略 − A_lowF_30': '主−A(30只)'}
for r in rows('p5_inf_bhfdr.csv'):
    items.append(short[r['item']])
    ps.append(float(r['p_two_sided'])); qs.append(float(r['q_bh']))
    grp.append(gname_of(r['group']))
fig, ax = plt.subplots(figsize=(9.8, 6.4))
y = np.arange(len(items))[::-1]
bars = ax.barh(y, ps, 0.6, color=[gcolor[g] for g in grp])
ax.scatter(qs, y, color=TEAL_D, s=34, zorder=3, label='BH 校正后 q 值')
ax.axvline(0.05, color=RED, ls='--', lw=1.2)
ax.text(0.056, len(items)-0.4, 'α = 0.05', color=RED, fontsize=10)
ax.set_yticks(y); ax.set_yticklabels(items, fontsize=10)
ax.set_xlabel('p 值 / q 值')
style(ax); ax.grid(axis='x', ls='--', alpha=0.35); ax.grid(axis='y', alpha=0)
handles = [plt.Rectangle((0, 0), 1, 1, color=gcolor[g]) for g in gcolor]
ax.legend(handles + [plt.Line2D([0], [0], marker='o', color='w',
          markerfacecolor=TEAL_D, markersize=7)],
          list(gcolor) + ['q 值'], frameon=False, fontsize=10, ncol=4,
          loc='lower right')
ax.set_title('BH-FDR 多重检验（18 项）：仅 1 项原始 p < 0.05，校正后 q = 0.585', fontsize=13,
             fontweight='bold', color=TEAL_D)
save(fig, 'fig_md_bhfdr.png')

# ---------- 图4-12 归因瀑布 ----------
steps = ['回撤起点', '个股损益', '交易费用', '净值变动\n（最大回撤）']
vals = [0.0, -12.3344, -0.0917, -12.4261]
fig, ax = plt.subplots(figsize=(8.6, 4.3))
ax.bar(0, 0.001, color='white')
ax.bar(1, vals[1], 0.5, bottom=0, color=BLUE_M)
ax.bar(2, vals[2], 0.5, bottom=vals[1], color=BLUE_L)
ax.bar(3, abs(vals[3]), 0.5, color=TEAL_D)
ax.plot([0.25, 1.25], [0, 0], color=GRAY, lw=0.9, ls=':')
ax.plot([1.75, 2.25], [vals[1], vals[1]], color=GRAY, lw=0.9, ls=':')
ax.plot([2.75, 3.25], [vals[3], vals[3]], color=GRAY, lw=0.9, ls=':')
ax.text(1, vals[1]-0.5, '−12.33pp', ha='center', va='top', fontsize=11)
ax.text(2, vals[2]+vals[1]-0.5, '−0.09pp', ha='center', va='top', fontsize=11)
ax.text(3, vals[3]-0.5, '−12.43pp', ha='center', va='top', fontsize=11)
ax.axhline(0, color='#333', lw=0.8)
ax.set_xticks(range(4)); ax.set_xticklabels(steps, fontsize=10.5)
ax.set_ylabel('对净值的贡献（百分点）')
ax.set_ylim(-14.5, 1.5)
style(ax)
ax.set_title('主策略最大回撤段归因恒等拆解（2026-01-23 → 2026-07-09）', fontsize=13,
             fontweight='bold', color=TEAL_D)
save(fig, 'fig_md_attrib_waterfall.png')

# ---------- 图4-13 个股贡献 Top10 ----------
top = rows('p5_dd_attrib_stock.csv')[:10]
names = [f"{r['name']}（{r['sw_name']}）" for r in top][::-1]
contrib = [float(r['contrib_pp']) for r in top][::-1]
share = [float(r['share_of_decline'])*100 for r in top][::-1]
fig, ax = plt.subplots(figsize=(9.6, 5.0))
bars = ax.barh(range(len(names)), contrib, 0.6, color=BLUE_M)
for i, (c, s) in enumerate(zip(contrib, share)):
    ax.text(c-0.03, i, f'{c:.2f}pp（占 {s:.1f}%）', ha='right', va='center',
            fontsize=9.5)
ax.set_yticks(range(len(names))); ax.set_yticklabels(names, fontsize=10)
ax.set_xlabel('对回撤的贡献（百分点）')
ax.set_xlim(min(contrib)*1.32, 0.1)
style(ax); ax.grid(axis='x', ls='--', alpha=0.35); ax.grid(axis='y', alpha=0)
ax.set_title('回撤段个股贡献 Top 10（合计约占回撤 80%）', fontsize=13,
             fontweight='bold', color=TEAL_D)
save(fig, 'fig_md_stock_top.png')

# ---------- 图3-2 价值候选池月度候选数 ----------
forms, ncand, npool = [], [], []
for r in rows('p4_value_pool_summary.csv'):
    forms.append(r['formation'][:7]); ncand.append(int(r['n_cand']))
    npool.append(int(r['n_pool']))
x = np.arange(len(forms))
fig, ax = plt.subplots(figsize=(11.0, 3.8))
ax.bar(x, ncand, 0.62, color=BLUE_M, label='最终候选数（进入等权持有）')
ax.axhline(np.mean(ncand), color=TEAL_D, ls='--', lw=1.1)
ax.text(len(x)-0.5, np.mean(ncand)+0.6,
        f'全期均值 {np.mean(ncand):.1f} 只', color=TEAL_D, fontsize=10,
        ha='right')
ax2 = ax.twinx()
ax2.plot(x, npool, color=GRAY, lw=1.3, label='全市场股票数（右轴）')
ax2.set_ylabel('全市场股票数', color=GRAY)
ax2.tick_params(axis='y', colors=GRAY)
ax2.spines['top'].set_visible(False)
ax.set_xticks(x[::12]); ax.set_xticklabels(forms[::12], fontsize=9.5)
ax.set_ylabel('候选数（只）')
style(ax)
h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
ax.legend(h1+h2, l1+l2, frameon=False, fontsize=10, loc='upper left')
ax.set_title('价值候选池月度最终候选数（2017-08 至 2026-09，108 个调仓期）',
             fontsize=13, fontweight='bold', color=TEAL_D)
save(fig, 'fig_md_pool_cand.png')

print('ALL DONE')
