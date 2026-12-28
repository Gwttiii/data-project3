# -*- coding: utf-8 -*-
"""生成正式提交稿 v2.0 的图表（真实数据，模板配色：青绿+橙红）。"""
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager

# 字体
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei']
plt.rcParams['axes.unicode_minus'] = False

# 模板配色（低饱和 青绿 + 橙红 + 灰）
TEAL = '#2E75B6'      # 主蓝
TEAL_D = '#1F4E79'    # 深蓝
ORANGE = '#5B9BD5'    # 中蓝（对比/对照组）
ORANGE_L = '#8FAADC'
NAVY = '#1F3864'      # 深墨绿近深蓝（标题）
GRAY = '#7A7F87'
LIGHT = '#E8EDF5'
GRID = '#E3E7EC'

OUT = 'output/p4p5-final/assets'
import os
os.makedirs(OUT, exist_ok=True)

def style_ax(ax):
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color(GRAY)
    ax.spines['bottom'].set_color(GRAY)
    ax.tick_params(colors='#555')
    ax.grid(axis='y', color=GRID, linewidth=0.7)
    ax.set_axisbelow(True)

# ---------- 图1 净值曲线 ----------
nav = pd.read_csv('output/p5_nav_daily.csv', parse_dates=['date'])
nav = nav.sort_values('date')
x = nav['date']
fig, ax = plt.subplots(figsize=(9.6, 4.4), dpi=150)
style_ax(ax)
ax.plot(x, nav['main_c4_Q'], color=TEAL_D, lw=2.2, label='主策略（低暴露价值）')
ax.plot(x, nav['C_div'], color=ORANGE, lw=1.7, label='对照 C（高股息 30）')
ax.plot(x, nav['D_lowVol'], color=ORANGE_L, lw=1.5, label='对照 D（低波 30）')
ax.plot(x, nav['A_lowF'], color='#8A9BB5', lw=1.4, label='消融 A（F 最低 1/3 全池）')
ax.plot(x, nav['BM_000985'], color='#4A5568', lw=1.4, ls='--', label='中证全指')
ax.set_ylim(0.55, 1.75)
ax.set_ylabel('净值（期初 = 1）', fontsize=10)
ax.legend(loc='upper left', frameon=False, fontsize=9, ncol=1)
ax.set_title('图 1  2018-01-02 至 2026-09-30 费后净值（2,123 个交易日）', fontsize=11, color=NAVY, loc='left', fontweight='bold', pad=10)
fig.tight_layout()
fig.savefig(f'{OUT}/fig1_nav.png', bbox_inches='tight')
plt.close(fig)

# ---------- 图2 累计 IC（F_main 原始 vs 正交后） ----------
ic = pd.read_csv('output/p4_ic_series.csv')
ic['ym'] = pd.to_datetime(ic['ym'].astype(str), format='%Y-%m')
def cum_ic(df):
    df = df.sort_values('ym')
    return df['ic'].cumsum()
fm = ic[ic['factor'] == 'F_main'].sort_values('ym')
# 正交后 IC（用 p4_orth 相关？没有逐月正交序列，此处用 F_main 与 GPRβ(z) 对比说明合成性质）
gpr = ic[ic['factor'] == 'GPRβ(z)'].sort_values('ym')
fig, ax = plt.subplots(figsize=(9.6, 4.2), dpi=150)
style_ax(ax)
ax.plot(fm['ym'], cum_ic(fm), color=ORANGE, lw=2.0, label='F_main 累计 IC')
ax.plot(gpr['ym'], cum_ic(gpr), color=TEAL, lw=2.0, label='GPRβ(z) 累计 IC')
ax.axhline(0, color='#999', lw=0.8)
ax.set_ylabel('累计 IC', fontsize=10)
ax.legend(loc='upper left', frameon=False, fontsize=9)
ax.set_title('图 2  F_main 与 GPRβ(z) 的月度 Rank IC 累计值（104 个有效月）', fontsize=11, color=NAVY, loc='left', fontweight='bold', pad=10)
fig.tight_layout()
fig.savefig(f'{OUT}/fig2_ic.png', bbox_inches='tight')
plt.close(fig)

# ---------- 图3 五分组年化收益（F_main） ----------
ls = pd.read_csv('output/p4_layer_summary.csv')
fm_ls = ls[ls['factor'] == 'F_main'].sort_values('q')
q = fm_ls['q'].astype(int).tolist()
ann = (fm_ls['ann'] * 100).tolist()
fig, ax = plt.subplots(figsize=(9.6, 4.0), dpi=150)
style_ax(ax)
colors = [TEAL_D if i != 0 else ORANGE for i in range(len(ann))]
bars = ax.bar([f'Q{i}' for i in q], ann, color=colors, width=0.6)
for b, v in zip(bars, ann):
    ax.text(b.get_x()+b.get_width()/2, v+0.02, f'{v:.1f}%', ha='center', fontsize=9, color='#333')
ax.set_ylabel('年化收益（%）', fontsize=10)
ax.set_ylim(0, max(ann)*1.25)
ax.set_title('图 3  F_main 五分组（Q1 低暴露 → Q5 高暴露）年化收益', fontsize=11, color=NAVY, loc='left', fontweight='bold', pad=10)
fig.tight_layout()
fig.savefig(f'{OUT}/fig3_quintile.png', bbox_inches='tight')
plt.close(fig)

# ---------- 图4 回撤窗口对比（主策略/C/D 三窗口） ----------
# 表 4-14 数据：主策略MDD窗 / C窗 / D窗
strategies = ['主策略', '消融 A', '对照 B', '对照 C', '对照 D', '对照 E', '中证全指']
w1 = [-12.4, -10.7, -22.2, -10.6, -9.9, 6.6, -0.8]   # 主策略 MDD 窗
w2 = [-0.4, -37.8, -33.3, -27.4, -34.4, -33.8, -34.4]  # C 窗
w3 = [0.9, -20.6, -31.6, -15.5, -35.6, -26.2, -20.1]   # D 窗
xpos = np.arange(len(strategies))
w = 0.26
fig, ax = plt.subplots(figsize=(9.6, 4.4), dpi=150)
style_ax(ax)
ax.bar(xpos-w, w1, w, color=TEAL_D, label='主策略 MDD 窗（2026-01→07）')
ax.bar(xpos, w2, w, color=ORANGE, label='对照 C 窗（2018-01→10）')
ax.bar(xpos+w, w3, w, color=ORANGE_L, label='对照 D 窗（2018-01→2020-03）')
ax.axhline(0, color='#999', lw=0.8)
ax.set_xticks(xpos)
ax.set_xticklabels(strategies, fontsize=9)
ax.set_ylabel('窗口收益（%）', fontsize=10)
ax.legend(frameon=False, fontsize=8.5, loc='lower left')
ax.set_title('图 4  三个「最大回撤窗口」内各组合的收益', fontsize=11, color=NAVY, loc='left', fontweight='bold', pad=10)
fig.tight_layout()
fig.savefig(f'{OUT}/fig4_drawdown_window.png', bbox_inches='tight')
plt.close(fig)

# ---------- 图5 MDE 与观测值对比 ----------
labels = ['IC（样本内）', '多空 Q5−Q1\n（样本内）', '主策略−A 月差\n（样本内）', '主策略−C 月差\n（样本内）']
mde = [0.0131, 0.42, 2.20, 1.81]
obs = [0.0020, 0.06, 0.07, 0.38]
xpos = np.arange(len(labels))
fig, ax = plt.subplots(figsize=(9.6, 4.2), dpi=150)
style_ax(ax)
ax.bar(xpos-0.18, mde, 0.36, color=TEAL_D, label='MDE（80% 功效可检出下限）')
ax.bar(xpos+0.18, obs, 0.36, color=ORANGE, label='观测均值（绝对值）')
for i,(m,o) in enumerate(zip(mde,obs)):
    ax.text(i-0.18, m+0.03, f'{m:.3g}', ha='center', fontsize=8.5, color='#333')
    ax.text(i+0.18, o+0.03, f'{o:.3g}', ha='center', fontsize=8.5, color='#333')
ax.set_xticks(xpos)
ax.set_xticklabels(labels, fontsize=8.5)
ax.set_ylabel('数值', fontsize=10)
ax.legend(frameon=False, fontsize=9)
ax.set_title('图 5  事前最小可检出效应（MDE）与观测值：检验力不足', fontsize=11, color=NAVY, loc='left', fontweight='bold', pad=10)
fig.tight_layout()
fig.savefig(f'{OUT}/fig5_mde.png', bbox_inches='tight')
plt.close(fig)

# ---------- 图6 样本内外年化收益对比（主策略 vs 对照） ----------
strategies6 = ['主策略', '消融 A', '对照 B', '对照 C', '对照 D', '对照 E']
ann_in = [1.91, 0.42, 1.15, 5.39, -0.41, -5.99]
ann_out = [-0.51, 8.62, -0.75, 7.26, 6.05, 13.67]
xpos = np.arange(len(strategies6))
fig, ax = plt.subplots(figsize=(9.6, 4.2), dpi=150)
style_ax(ax)
ax.bar(xpos-0.18, ann_in, 0.36, color=TEAL_D, label='样本内（2018–2022）')
ax.bar(xpos+0.18, ann_out, 0.36, color=ORANGE, label='样本外（2023–2026）')
ax.axhline(0, color='#999', lw=0.8)
for i,(a,b) in enumerate(zip(ann_in,ann_out)):
    ax.text(i-0.18, a + (0.35 if a>=0 else -1.0), f'{a:.1f}', ha='center', fontsize=8.5, color='#333')
    ax.text(i+0.18, b + (0.35 if b>=0 else -1.0), f'{b:.1f}', ha='center', fontsize=8.5, color='#333')
ax.set_xticks(xpos)
ax.set_xticklabels(strategies6, fontsize=9)
ax.set_ylabel('年化收益（%）', fontsize=10)
ax.legend(frameon=False, fontsize=9, loc='upper left')
ax.set_title('图 6  样本内 / 样本外年化收益：主策略样本外恶化，对照普遍改善', fontsize=11, color=NAVY, loc='left', fontweight='bold', pad=10)
fig.tight_layout()
fig.savefig(f'{OUT}/fig6_oos.png', bbox_inches='tight')
plt.close(fig)

print("charts done:", os.listdir(OUT))
