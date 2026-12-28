#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""读 output/p5_dd_*.csv → 生成 output/p5_drawdown_report.md（回撤专章四问，§8 1.5）。"""
import os
import numpy as np
import pandas as pd
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'output')


def pct(x, d=2):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return '—'
    return f'{x * 100:.{d}f}%'


def pp(x, d=2, sign=False):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return '—'
    return (f'{x:+.{d}f}' if sign else f'{x:.{d}f}')


def md(df, cols, headers, aligns=None):
    out = ['| ' + ' | '.join(headers) + ' |', '|' + '|'.join(['---'] * len(headers)) + '|']
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            cells.append(str(v) if not isinstance(v, (int, np.integer)) else f'{int(v)}')
        out.append('| ' + ' | '.join(cells) + ' |')
    return '\n'.join(out)


def main():
    ep = pd.read_csv(os.path.join(OUT, 'p5_dd_episodes_main.csv'))
    mx = pd.read_csv(os.path.join(OUT, 'p5_dd_maxepisode.csv'))
    es = pd.read_csv(os.path.join(OUT, 'p5_dd_event_stats.csv'))
    at = pd.read_csv(os.path.join(OUT, 'p5_dd_attrib_summary.csv'))
    st = pd.read_csv(os.path.join(OUT, 'p5_dd_attrib_stock.csv'), dtype={'code': str})
    ind = pd.read_csv(os.path.join(OUT, 'p5_dd_attrib_industry.csv'), dtype={'sw_l1': str})
    ex = pd.read_csv(os.path.join(OUT, 'p5_dd_exposure.csv'))
    wc = pd.read_csv(os.path.join(OUT, 'p5_dd_window_compare.csv'))
    sty = pd.read_csv(os.path.join(OUT, 'p5_dd_style_summary.csv'))
    ovl = pd.read_csv(os.path.join(OUT, 'p5_dd_overlap.csv'))
    reg = pd.read_csv(os.path.join(OUT, 'p5_dd_style_reg.csv'))
    cst = pd.read_csv(os.path.join(OUT, 'p5_dd_cost.csv'))
    oos = pd.read_csv(os.path.join(OUT, 'p5_dd_oos.csv'))
    st['code'] = st['code'].str.zfill(6)
    ind['sw_l1'] = ind['sw_l1'].astype(str)

    ts = datetime.now().strftime('%Y-%m-%d %H:%M UTC+8')
    L = []
    A = L.append

    A('# P5 回撤专章报告（PROTOCOL §8「回撤专章四问」）')
    A('')
    A(f'> 生成 {ts}｜程序 `code/p5_drawdown.py`（日志 `output/_p5_dd_run.log`）｜报告生成 `code/_mk_p5_drawdown_report.py`')
    A('> 规则：`docs/PROTOCOL.md` P1-v1.4 §8 第 5 条「回撤专章四问（1.5）」，**未改动任何阈值、参数或规则**；执行口径见 `docs/P5-execution-spec.md` §7、`docs/params_basis.md` #105–#108。')
    A('> 输入：主策略 `main_c4_Q`；对照 A_lowF / B_lowPB / C_div / D_lowVol / E_highF；基准中证全指；净值 `output/p5_nav_daily.csv`（2018-01-02~2026-09-30，2,123 交易日）；成交重建持股（由 `p5_backtest` 重跑取回 6 条组合的逐笔成交，与归档净值逐日核对：6 条组合逐位一致，最大绝对误差 0.00e+00）。')
    A('> 事件窗：与 §6.1 同口径——事件日 t0 起 `[-1,+10]` 交易日（非交易日顺延），61 个事件在 2,611 日全时间轴上打标后切片，2018-01-02 起 2,123 日中覆盖 576 日（27.1%；E01 2017-08-18 的窗全在 2018 前，不计入）。')
    A('')

    # ---------------- 0 速览
    m0 = mx[mx['run'] == 'main_c4_Q'].iloc[0]
    exf = ex[ex['period'] == 'full'].iloc[0]
    exw = ex[ex['period'] == 'main_mdd_window'].iloc[0]
    c0 = cst[cst['run'] == 'main_c4_Q'].iloc[0]
    o0 = oos[oos['run'] == 'main_c4_Q'].iloc[0]
    top1 = st.head(1).iloc[0]
    top5 = st.head(5)
    top10 = st.head(10)
    tot = at.loc[at['item'] == '净值变动合计', 'value_pp'].iloc[0]
    A('## 0. 四问速览（直接回答，不做修饰）')
    A('')
    A('| 问题 | 回答 | 关键数字 |')
    A('|---|---|---|')
    A(f'| ① 最大回撤是否集中于事件期、归因到行业/个股 | **否**：最大回撤全程 **0 个事件窗**、0 天在事件窗内；但历史第 2 大回撤（8.68%）事件窗日贡献 103%，需并列披露 | 峰 {m0["peak"]} → 谷 {m0["trough"]}，{pct(m0["depth"])}，{int(m0["n_days_trough"])} 个交易日；事件日 {int(m0["event_days"])} 天、事件窗日贡献 0%；归因：个股 {at.iloc[0,1]:.2f}pp + 费用 {at.iloc[1,1]:.2f}pp；前 5 只个股占跌幅 {top5["share_of_decline"].sum()*100:.0f}%、前 10 只 {top10["share_of_decline"].sum()*100:.0f}%；最大行业只占 {ind["share_of_decline"].max()*100:.1f}% |')
    A(f'| ② 相对 C / D 的改善来自暴露筛选还是风格漂移 | **不是来自暴露筛选**：低仓位/现金 + 2018–2020 空仓时点 + 红利价值风格（红利 beta 0.50，低波 beta 0.13 不显著）；主策略自己的 MDD 窗内跌幅（−12.43%）大于 C（−10.60%）与 D（−9.94%） | 平均仓位 {pct(exf["avgpos"],1)}；股票腿 MDD {pct(exf["leg_mdd"])} vs NAV MDD {pct(exf["nav_mdd"])}；回撤窗平均仓位 {pct(exw["avgpos"],1)}（股票腿 {pct(-exw["leg_ret"])} vs NAV {pct(-exw["nav_ret"])}）；持仓股息分位 91 / PB 分位 21 / F 分位 0.40 |')
    A(f'| ③ 扣成本前后最大回撤差 | 主策略 **+{c0["mdd_diff_pp"]:.2f}pp**（净 {pct(c0["mdd_net"])} vs 毛 {pct(c0["mdd_gross"])}），费用总额 {c0["fees_pct_total"]:.2f}% 期初；系统性地看成本对 MDD 的影响在对照组更大（E +5.77pp、D +1.12pp、A +0.48pp、C +0.41pp、B +0.34pp） | 年化 净 {pct(c0["ann_net"])} → 毛 {pct(c0["ann_gross"])}；Calmar {c0["calmar_net"]:.3f} → {c0["calmar_gross"]:.3f}；峰值/谷值日期不变（2026-01-23 / 2026-07-09） |')
    A(f'| ④ 样本外相对样本内偏离度 | 年化 **{o0["ann_diff_pp"]:+.2f}pp**（{pct(o0["ann_in"])} → {pct(o0["ann_out"])}）；最大回撤 **{o0["mdd_diff_pp"]:+.2f}pp**（{pct(o0["mdd_in"])} → {pct(o0["mdd_out"])}）；Calmar 比 **{o0["calmar_ratio"]:.3f}**（{o0["calmar_in"]:.3f} → {o0["calmar_out"]:.3f}，转负）；同期 C/D 均「样本外好于样本内」，主策略与 B 是唯一恶化的两条 | 仓位 in {pct(o0["avgpos_in"],1)} → out {pct(o0["avgpos_out"],1)}；持仓 in {o0["nhold_in"]:.1f} → out {o0["nhold_out"]:.1f} |')
    A('')
    A(f'**一句话**：主策略的「低回撤」是一份**现金仓位 + 时点 + 红利价值风格**的产物，而不是「地缘低暴露筛选」在事件期避开了损失——因为它最大的回撤发生在**没有任何事件窗的 2026 年上半年**，且同窗内 C、D、A 以及低暴露池跌得比它还多（市场只跌 0.8%）。')
    A('')

    # ---------------- 1 Q1
    A('## 1. 问题① 最大回撤是否集中于事件期；归因到行业与个股')
    A('')
    A('### 1.1 主策略的回撤事件（按深度降序前 10；峰→谷→收复前高）')
    A('')
    t = ep.copy()
    t['depth_s'] = t['depth'].map(lambda x: pct(x))
    t['share_s'] = t['event_share_of_decline'].map(lambda x: '—' if not np.isfinite(x) else ('0.0%' if abs(x) < 5e-4 else f'{x*100:.1f}%'))
    t['rec_s'] = np.where(t['recovered'], t['recovery'], t['recovery'] + '（未收复，至样本末）')
    A(md(t, ['rank', 'peak', 'trough', 'rec_s', 'depth_s', 'n_days_trough', 'n_days_total', 'event_days', 'share_s'],
         ['#', '峰日', '谷日', '收复日', '深度', '峰谷(交易日)', '整段(交易日)', '段内事件窗日数', '事件窗日占净跌幅']))
    A('')
    A('- 最大回撤 **2026-01-23 → 2026-07-09，12.43%**，峰谷 108 个交易日（自峰日至样本末 166 交易日仍未收复前高）；**段内 0 天属于事件窗、0 个事件窗与段重叠**（最近事件 E57 的窗口止于 2025-09-26；下一事件 E60 在 2026-07-23，已在谷日之后）→ **最大回撤完全不集中于事件期**。')
    A('- 第 2 大回撤 2022-11-30 → 2024-02-05（8.68%）的段内 94 天属事件窗、事件窗日贡献了 **103.5%** 的净跌幅（非事件窗日合计 +3.5%）——这是「事件窗确实可能贡献回撤」的唯一一条大回撤；但它距最大回撤还差 3.75pp，且该段横跨 2023–2024 年市场下行（中证全指自 2021-12 峰值到 2024-02 谷底 −39.3%），**时间归属不等于因果**（§6 已列）。')
    A('- 第 3–6 大回撤（4.59%、4.31%、3.09%、2.65%）的事件窗日占比分别为 −5.3%、0%、−2.3%、0% —— 均为事件窗外。')
    A('')
    A('### 1.2 各组合全期最大回撤与事件窗重叠')
    A('')
    t = mx.copy()
    t['depth_s'] = t['depth'].map(lambda x: pct(x))
    t['share_s'] = t['event_share_of_decline'].map(lambda x: '—' if not np.isfinite(x) else ('0.0%' if abs(x) < 5e-4 else f'{x*100:.1f}%'))
    t['rec_s'] = np.where(t['recovered'], t['recovery'], t['recovery'] + '（未收复）')
    A(md(t, ['label', 'peak', 'trough', 'rec_s', 'depth_s', 'n_days_trough', 'event_days', 'share_s', 'n_eventwin_overlap'],
         ['组合', '峰日', '谷日', '收复日', '最大回撤', '峰谷(交易日)', '段内事件窗日数', '事件窗日占净跌幅', '重叠事件窗数']))
    A('')
    A('- 只有主策略的最大回撤**完全落在事件窗外**；对照组（A/B/C/D/E）的最大回撤均在 2018–2024 年，段内 8–44 个事件窗、事件窗日贡献 12%–69%。这一差异主要来自时间：主策略直到 2018-10 才首次建仓，避开了 2018 年（C/D 的最大回撤窗 2018-01-26 起）与 2020 年 3 月（D 的谷日）。')
    A('')
    A('### 1.3 事件窗日 vs 非事件窗日的日收益')
    A('')
    t = es.copy()
    t['mean_event_bp'] = t['mean_event_bp'].map(lambda x: f'{x:+.2f}')
    t['mean_nonevent_bp'] = t['mean_nonevent_bp'].map(lambda x: f'{x:+.2f}')
    t['vol_event'] = t['vol_event'].map(lambda x: f'{x:.2f}%')
    t['vol_nonevent'] = t['vol_nonevent'].map(lambda x: f'{x:.2f}%')
    t['share_days'] = t['event_day_share_pct'].map(lambda x: f'{x:.1f}%')
    A(md(t, ['label', 'mean_event_bp', 'mean_nonevent_bp', 'vol_event', 'vol_nonevent', 'n_event', 'worst10_in_event', 'worst20_in_event', 'share_days'],
         ['组合', '事件窗日均(bp)', '非事件窗日均(bp)', '事件窗日波动', '非事件窗日波动', '事件窗日数', '最差 10 日中在事件窗', '最差 20 日中在事件窗', '事件窗日占比']))
    A('')
    A('- 主策略事件窗日均 **−0.67bp**、非事件窗 **+0.84bp**（事件窗确实是负向偏移，但数值很小）；事件窗日波动 **更低**（0.31% vs 0.36%）；最差 10 日中有 **3 日**在事件窗（若随机，期望 2.7 日）—— **无集中迹象**。')
    A('- 作为对照：中证全指事件窗日均 −2.28bp（vs 非事件 +2.85bp），E_highF +2.04bp、低暴露 A_lowF +3.39bp：事件窗对市场是负向、对低暴露池反而是正向（2018–2026 的总体形态，非单事件因果）。')
    A('')
    A('### 1.4 主策略最大回撤的归因（2026-01-23 → 2026-07-09）')
    A('')
    A('**总量分解**（精确恒等：ΔNAV = Σ 个股价格损益 − 费用；以峰日 NAV 为分母）：')
    A('')
    t = at.copy()
    t['value_s'] = t['value_pp'].map(lambda x: f'{x:.4f}')
    A(md(t, ['item', 'value_s'], ['项目', '占峰日 NAV（pp）']))
    A('')
    A('**前 12 大个股贡献**（负值=拖累；"峰日持仓"表示峰日是否已持有；Price 列 = 个股区间价格涨跌，只作参照，不含仓位）：')
    A('')
    t = st.head(12).copy()
    t['w_pct'] = t['w_peak_pct'].map(lambda x: f'{x:.2f}%')
    t['held'] = np.where(t['held_at_peak'], '是', '否')
    t['price_s'] = t['priced'].map(lambda x: pct(x, 1))
    t['contrib_s'] = t['contrib_pp'].map(lambda x: f'{x:+.2f}')
    t['share_s'] = t['share_of_decline'].map(lambda x: f'{x*100:.1f}%')
    t['f_s'] = t['f_pct'].map(lambda x: '—' if not np.isfinite(x) else f'{x:.2f}')
    A(md(t, ['code', 'name', 'sw_name', 'held', 'w_pct', 'price_s', 'contrib_s', 'share_s', 'f_s'],
         ['代码', '简称', '行业(sw_l1 组)', '峰日持仓', '峰日权重', '区间涨跌', '贡献(pp)', '占跌幅', 'F 分位(2026-01)']))
    A('')
    A('**行业归因**（sw_l1 分组；全部 16 组中贡献为负的）：')
    A('')
    t = ind[ind['contrib_pp'] < 0].copy()
    t['contrib_s'] = t['contrib_pp'].map(lambda x: f'{x:+.2f}')
    t['share_s'] = t['share_of_decline'].map(lambda x: f'{x*100:.1f}%')
    t['sum_abs_pp'] = t['sum_abs_pp'].map(lambda x: f'{x:.2f}')
    A(md(t, ['sw_name', 'n', 'contrib_s', 'share_s', 'sum_abs_pp'], ['行业(sw_l1 组)', '只数', '贡献(pp)', '占跌幅', '绝对贡献(pp)']))
    A('')
    A('- **个股高度集中、行业高度分散**：前 5 只个股（姚记科技 −1.67pp、炬华科技 −1.56pp、紫江企业 −1.18pp、同为股份 −1.08pp、常润股份 −0.97pp）合计 −6.47pp、占跌幅 52%；前 10 只 −10.58pp、占 85%。最大行业（线缆部件及其他，2 只）只占 14.0%，16 个行业全部为负但无一超过 15%。')
    A('- 这与「宏观事件冲击某行业」的模式不同：跌幅由 10 余只中小盘价值股的**个股下跌**叠加，行业分布不集中（游戏、电力设备、包装、计算机设备、汽车零部件、轻工、交运设备、珠宝、农产品加工、酒类、彩电…）。')
    A('- 回撤段内组合仍在交易：2026-02 与 2026-04 两次退出（002884/300441 退、600866 退）、2026-04-01 一次季度 Buffer 替换 5 只（002605/002833/603279/600210/600060 → 300360/002835/600612/603201/603408）、2026-05 一次退出（002852）、2026-07-01 替换 5 只。**回撤在 6 月底前已基本形成，而 7 月 1 日的换仓恰在谷前**。')
    A('')

    # ---------------- 2 Q2
    A('## 2. 问题② 相对纯低波/纯防御（对照 D、C）的改善：暴露筛选还是风格漂移')
    A('')
    A('问题：主策略全期 MDD 12.43% 明显小于 C（27.42%）、D（35.56%）。这个「改善」是来自**地理暴露筛选**（低 E_CAR / 低 GPRβ，即 F）的防御性，还是来自**别的因素**（低仓位、时点、风格漂移）？下面三层证据依次检验。')
    A('')
    A('### 2.1 暴露（仓位）拆分：满仓同一持仓的「股票腿」')
    A('')
    A('股票腿（leg）：把主策略每天的实际持股按**满仓**（不留现金）重算的净值；r_leg(t) = 当日个股价格损益 ÷ 前日股票市值。')
    A('')
    t = ex.copy()
    t['avgpos_s'] = t['avgpos'].map(lambda x: pct(x, 1))
    t['minpos_s'] = t['minpos'].map(lambda x: pct(x, 1))
    t['maxpos_s'] = t['maxpos'].map(lambda x: pct(x, 1))
    t['nav_ret_s'] = t['nav_ret'].map(lambda x: pct(x, 1))
    t['leg_ret_s'] = t['leg_ret'].map(lambda x: pct(x, 1))
    t['nav_mdd_s'] = t['nav_mdd'].map(lambda x: pct(x, 2))
    t['leg_mdd_s'] = t['leg_mdd'].map(lambda x: pct(x, 2))
    t['period_s'] = np.where(t['period'] == 'full', '全期 2018-01-02~2026-09-30', '主策略 MDD 窗 2026-01-23~2026-07-09')
    A(md(t, ['period_s', 'avgpos_s', 'minpos_s', 'maxpos_s', 'nav_ret_s', 'leg_ret_s', 'nav_mdd_s', 'leg_mdd_s'],
         ['区间', '平均仓位', '最低', '最高', 'NAV 收益', '股票腿收益', 'NAV MDD', '股票腿 MDD']))
    A('')
    A(f'- 全期：平均仓位仅 **{pct(exf["avgpos"],1)}**（最低 0、最高 {pct(exf["maxpos"],1)}，持仓平均 5.1 只、单票 ≤4%（cap=4%））；主策略 NAV 全期 MDD {pct(exf["nav_mdd"])}，而**同一批持股满仓的股票腿 MDD 高达 {pct(exf["leg_mdd"])}**（2022-11-30→2024-02-05）。低仓位把回撤压掉了一半以上；股票腿 MDD（29.8%）与 C（27.4%）接近、低于 D（35.6%），即「净资产 MDD 只有 C 的一半」几乎全部来自现金。')
    A(f'- 在主策略自己的 MDD 窗内：平均仓位 {pct(exw["avgpos"],1)}，股票腿 **{pct(exw["leg_ret"],1)}**，NAV {pct(exw["nav_ret"],1)}——**约 0.46 倍**，与平均仓位一致。')
    A('')
    A('### 2.2 同窗口比较：三个「最大回撤窗口」内各组合的收益')
    A('')
    A('- 窗口列：「主策略 MDD 窗」= 2026-01-23→2026-07-09（108 交易日）；「C 的 MDD 窗」= 2018-01-26→2018-10-18（173 日）；「D 的 MDD 窗」= 2018-01-26→2020-03-23（520 日）。')
    A('')
    t = wc.copy()
    t['m'] = t['main_mdd'].map(lambda x: pct(x, 1))
    t['c'] = t['C_mdd'].map(lambda x: pct(x, 1))
    t['d'] = t['D_mdd'].map(lambda x: pct(x, 1))
    A(md(t, ['label', 'm', 'c', 'd'], ['组合', '主策略 MDD 窗内收益', 'C 的 MDD 窗内收益', 'D 的 MDD 窗内收益']))
    A('')
    A('- **主策略避开了 C、D 的回撤**：C 的 MDD 窗（2018-01-26→2018-10-18）主策略 −0.44%（2018-10-10 才首次成交，窗均仓位 0.3%）、D 的 MDD 窗（2018-01-26→2020-03-23）主策略 +0.94%（窗均仓位 9.0%、最高 19.1%）— 这是「时点/空仓」，不是持仓的防御性。')
    A('- **在主策略自己的 MDD 窗内，C 与 D 都比它抗跌**：主策略 −12.43%，C −10.60%、D −9.94%、A −10.74%，而中证全指只 −0.82%。→ 「暴露筛选」没有在主策略最困难的时刻提供保护。')
    A('')
    A('### 2.3 持仓风格：每月末实际持股的加权因子特征（in / out 均值）')
    A('')
    t = sty.copy()
    t['per_s'] = np.where(t['per'] == 'in', '样本内', '样本外')
    for c in ['f_pct', 'F_main', 'p_pb', 'p_divyield_pct', 'vol60', 'mv_ln', 'p_roe_ttm', 'score', 'ind_hhi', 'ind_top1']:
        t[c] = t[c].map(lambda x: f'{x:.3f}' if c in ('f_pct', 'F_main', 'vol60', 'mv_ln', 'ind_hhi', 'ind_top1') else f'{x:.1f}')
    t['n'] = t['n'].map(lambda x: f'{x:.1f}')
    lab = {'main_c4_Q': '主策略', 'C_div': '对照C(红利)', 'D_lowVol': '对照D(低波)', 'B_lowPB': '对照B(低PB)',
           'E_highF': '对照E(高暴露)', 'pool': '合格池等权（基准）'}
    t['port_s'] = t['port'].map(lab)
    t['_o'] = t['port'].map({'main_c4_Q': 0, 'C_div': 1, 'D_lowVol': 2, 'B_lowPB': 3, 'E_highF': 4, 'pool': 5})
    t = t.sort_values(['_o', 'per'])
    A(md(t, ['port_s', 'per_s', 'n', 'f_pct', 'F_main', 'p_pb', 'p_divyield_pct', 'vol60', 'mv_ln', 'p_roe_ttm', 'score'],
         ['组合', '期', '持仓数', 'F 分位', 'F_main', 'PB 分位', '股息分位', 'vol60', 'ln 市值', 'ROE 分位', 'score']))
    A('')
    A('- 主策略持仓（加权）平均：**F 分位仅 0.40**（合格池基准 0.50；进入 value_cand 时门槛为 ≤0.333，随后漂移）——「低地缘暴露」的筛选在持仓上只体现为**比池中位略低一点**，远不如它在准入规则里看起来那样强；')
    A('- 而它的价值/红利特征极强：**股息分位 91.2**（池基准 52.3）、**PB 分位 20.8**（池 52.3）、ROE 分位 82.2（池 52.3）——比 C（股息分位 95.5）稍弱、明显高于 D（股息分位 72.5）与 B（股息分位 62.1）；vol60 2.1% 高于 D（1.17%），说明主策略**不是**低波组合。')
    A('- 时变性：样本内 vs 样本外，主策略 f_pct 0.397→0.424、股息分位 92.4→89.9、PB 分位 21.7→20.0、持仓数 3.4→8.5 —— **没有单向的时间漂移**；它一开始就（并始终）是一只红利价值组合。')
    A('')
    A('### 2.4 与 C / D / B / E 的持仓重合（每月 Jaccard 均值）')
    A('')
    t = ovl.copy()
    t['other_s'] = t['other'].map({'C_div': '对照C', 'D_lowVol': '对照D', 'B_lowPB': '对照B', 'E_highF': '对照E'})
    t['j'] = t['jaccard'].map(lambda x: f'{x:.4f}')
    t['s'] = t['share_of_main_in_other'].map(lambda x: f'{x*100:.1f}%')
    A(md(t, ['other_s', 'j', 's'], ['对照', 'Jaccard', '主策略持仓中被该对照持有的比例']))
    A('')
    A('- 持仓**不重合**（与 C 的 Jaccard 仅 0.018、主策略持仓中仅 11.4% 也在 C 的组合里），但风格高度相关 → 说明它不是照抄 C 的名单，而是**用价值筛选选出了一批与红利风格同涨同跌的股票**。')
    A('')
    A('### 2.5 风格回归（2018-10-10 起，NW(5)）')
    A('')
    A('主策略 NAV 日收益 / 股票腿日收益 对 [市场(中证全指)、C−市场、D−市场] 的 OLS：')
    A('')
    t = reg.copy()
    t['target_s'] = t['target'].map({'main': '主策略 NAV', 'leg': '主策略 股票腿(满仓)'})
    t['coef_s'] = t['coef'].map(lambda x: f'{x:.4f}' if abs(x) < 1 else f'{x:.3f}')
    t['t_s'] = t['t'].map(lambda x: f'{x:.2f}')
    t['r2_s'] = t['r2'].map(lambda x: f'{x:.3f}')
    # 每个 target 只显示一次 r2/n
    t['r2_show'] = ''
    for tg in t['target_s'].unique():
        idx = t.index[t['target_s'] == tg][0]
        t.loc[idx, 'r2_show'] = t.loc[idx, 'r2_s']
    A(md(t, ['target_s', 'term', 'coef_s', 't_s', 'r2_show'], ['被解释', '解释项', '系数', 'NW(5) t', 'R²']))
    A('')
    A('- **NAV**：alpha ≈ 0（t −0.43），市场 beta 0.20（t 11.7），**C−市场 0.11（t 8.0）**，D−市场 0.01（t 0.44）。→ 组合的净资产收益 ≈ 20% 市场 + 11% 红利风格；**低波风格载荷为零**。')
    A('- **股票腿（满仓同一持股）**：alpha 0.019%/日（t 0.72，年化约 4.7% 但不显著），市场 beta 1.09（t 25.2），**C−市场 0.50（t 9.1）**，D−市场 0.13（t 1.75，不显著）。→ 满仓时它是一个 beta≈1.09、较高红利载荷的股票组合，**风险收益结构更接近「红利价值 + beta」而不是「低波防御」**。')
    A('')
    A('### 2.6 问题② 小结')
    A('')
    A('1. **不是暴露筛选**：若暴露筛选（低 E_CAR / 低 GPRβ）是回撤改善的原因，应当看到 (i) 持仓的 F 分位明显低于池中位——实际仅 0.40；(ii) 主策略自己的回撤窗内比 C/D 跌得少——实际比 C/D 多跌 1.8–2.5pp；(iii) 回撤由事件冲击推动——实际 0 个事件窗重叠。三条全部不成立。')
    A('2. **主因是低仓位（现金）+ 时点**：平均仓位 20.3%（回撤窗 43.0%）、2018-10-10 前完全空仓（C 的回撤窗内窗均仓位 0.3%）；D 的回撤窗（2018-01→2020-03）内窗均仓位 9.0%、最高 19.1%，使 C/D 的 MDD 窗口它几乎未参与；同一持仓满仓的股票腿 MDD 29.8%，是 NAV MDD 12.4% 的 2.4 倍。')
    A('3. **其次是风格**：持仓与股票腿的收益结构由**红利价值 beta（C−市场 0.50）**主导，低波载荷不显著（D−市场 0.13，t 1.75）；且该风格在样本内外没有漂移（in/out 特征接近）→ 更准确的说法是「**从一开始就有的、结构性的红利价值风格暴露**」而不是「时变漂移」；但若以策略的名义目标（地缘低暴露）衡量，它确实是一种**风格偏离**。')
    A('')

    # ---------------- 3 Q3
    A('## 3. 问题③ 扣成本前后的最大回撤差')
    A('')
    A('无成本净值 = 归档净净值 + 累计费用（同一批成交与价格，费用只是从现金里扣走；因此毛净值与净净值**共享同一持股路径与峰谷日期**）。')
    A('')
    t = cst.copy()
    t['ann_net_s'] = t['ann_net'].map(lambda x: pct(x))
    t['ann_gross_s'] = t['ann_gross'].map(lambda x: pct(x))
    t['mdd_net_s'] = t['mdd_net'].map(lambda x: pct(x, 2))
    t['mdd_gross_s'] = t['mdd_gross'].map(lambda x: pct(x, 2))
    t['diff_s'] = t['mdd_diff_pp'].map(lambda x: f'{x:.2f}pp')
    t['cal_net_s'] = t['calmar_net'].map(lambda x: f'{x:.3f}')
    t['cal_gross_s'] = t['calmar_gross'].map(lambda x: f'{x:.3f}')
    t['fee_s'] = t['fees_pct_total'].map(lambda x: f'{x:.2f}%')
    t['peak_s'] = np.where(t['peak_net'] == t['peak_gross'], t['peak_net'], t['peak_net'] + ' → ' + t['peak_gross'])
    t['trough_s'] = np.where(t['trough_net'] == t['trough_gross'], t['trough_net'], t['trough_net'] + ' → ' + t['trough_gross'])
    t['note_short'] = '归档净值 + 成交费用加回'
    A(md(t, ['label', 'ann_net_s', 'ann_gross_s', 'mdd_net_s', 'mdd_gross_s', 'diff_s', 'cal_net_s', 'cal_gross_s', 'fee_s', 'peak_s', 'trough_s', 'note_short'],
         ['组合', '年化(净)', '年化(毛)', 'MDD(净)', 'MDD(毛)', 'MDD 差', 'Calmar(净)', 'Calmar(毛)', '费用/期初', '峰日(净→毛)', '谷日(净→毛)', '口径']))
    A('')
    A(f'- **主策略**：净 MDD {pct(c0["mdd_net"])} vs 毛 MDD {pct(c0["mdd_gross"])} → 费用使 MDD 加深 **{c0["mdd_diff_pp"]:.2f}pp**（相对 1.3%），峰谷日期不变；年化 {pct(c0["ann_net"])} → {pct(c0["ann_gross"])}（{c0["ann_gross"]-c0["ann_net"]:+.2%} 于年化），Calmar {c0["calmar_net"]:.3f} → {c0["calmar_gross"]:.3f}。费用总额 {c0["fees_pct_total"]:.2f}% 期初（换手 0.64/年，低换手）。')
    A('- **对照组**：成本对 MDD 的抬升普遍大于主策略——E +5.77pp（换手 8.47、费用 8.67%）、D +1.12pp（且无成本时谷日提前到 2018-12-25）、A +0.48pp、C +0.41pp、B +0.34pp。→ 「成本前 vs 成本后」不会改变主策略与对照组之间 MDD 排序或结论；反而说明主策略的低换手使它的回撤对成本几乎不敏感。')
    A('')

    # ---------------- 4 Q4
    A('## 4. 问题④ 样本外相对样本内偏离度')
    A('')
    A('样本内 = 2018-01-02~2022-12-30（1,215 交易日），样本外 = 2023-01-03~2026-09-30（908 交易日）；直接取 `p5_metrics_summary.csv` 的 in/out 指标。')
    A('')
    t = oos.copy()
    for c, f in [('ann_in', 'pct'), ('ann_out', 'pct'), ('mdd_in', 'pct'), ('mdd_out', 'pct')]:
        t[c] = t[c].map(lambda x, f=f: pct(x))
    t['ann_diff_s'] = t['ann_diff_pp'].map(lambda x: f'{x:+.2f}pp')
    t['mdd_diff_s'] = t['mdd_diff_pp'].map(lambda x: f'{x:+.2f}pp')
    t['cal_in_s'] = t['calmar_in'].map(lambda x: f'{x:.3f}')
    t['cal_out_s'] = t['calmar_out'].map(lambda x: f'{x:.3f}')
    t['cal_r_s'] = t['calmar_ratio'].map(lambda x: f'{x:.3f}' if abs(x) < 100 else ('—' if not np.isfinite(x) else f'{x:.1f}'))
    A(md(t, ['label', 'ann_in', 'ann_out', 'ann_diff_s', 'mdd_in', 'mdd_out', 'mdd_diff_s', 'cal_in_s', 'cal_out_s', 'cal_r_s'],
         ['组合', '年化(样本内)', '年化(样本外)', '年化差', 'MDD(内)', 'MDD(外)', 'MDD 差', 'Calmar(内)', 'Calmar(外)', 'Calmar 比(外/内)']))
    A('')
    A(f'- **主策略**：年化 {pct(o0["ann_in"])} → {pct(o0["ann_out"])}（**{o0["ann_diff_pp"]:+.2f}pp**）；MDD {pct(o0["mdd_in"])} → {pct(o0["mdd_out"])}（**{o0["mdd_diff_pp"]:+.2f}pp**）；Calmar {o0["calmar_in"]:.3f} → {o0["calmar_out"]:.3f}（**比 {o0["calmar_ratio"]:.3f}**，转负）。全期最大回撤即样本外回撤（2026-01-23→2026-07-09），样本内最大回撤（2022-11-30→2022-12-30，6.46%）不到样本外的一半。')
    A('- **并非全市场现象**：样本外年化差 C +1.87pp、D +6.47pp、A +8.17pp、E +19.66pp，只有主策略（−2.42pp）与 B（−1.90pp）在样本外恶化；C/D 的 MDD 在样本外均下降（−3.02pp / −18.09pp），主策略上升 5.96pp、且样本外谷日（2026-07-09）出现在样本外中段。')
    A(f'- **仓位/持仓变化**：平均仓位 {pct(o0["avgpos_in"],1)} → {pct(o0["avgpos_out"],1)}，平均持仓 {o0["nhold_in"]:.1f} → {o0["nhold_out"]:.1f} 只；样本外更「满仓、更分散」，却回撤更大——与 §2 的「低仓位是主因」一致：当它在样本外真正上了仓位，回撤就出现了。')
    A('')

    # ---------------- 5 结论与表述
    A('## 5. 可用于正文的表述（建议）')
    A('')
    A('> 回撤专章显示，样本期最大回撤（12.43%，2026-01-23 至 2026-07-09）完全落在事件窗之外：区间内无任一事件窗重叠，事件窗日贡献 0%，归因上由十余只中小盘价值个股的个股下跌叠加（前 5 只占跌幅 52%，行业最大占比 14%），而非某行业的系统性冲击；历史第二大回撤（8.68%，2022-11 至 2024-02）位于事件窗重叠期（事件窗日贡献 103%），但该区间同时是全市场下行期，不能作因果解读。相对纯低波（D）与红利（C）对照的回撤优势，主要来自低仓位（平均 20.3%）与 2018–2020 年几乎空仓的时点效应（满仓同一持股的股票腿 MDD 29.8%、与 C 相当），以及持仓对红利价值风格的高载荷（C−市场 β=0.50），而非地缘低暴露筛选（持仓 F 分位仅 0.40，且在其自身回撤窗内跌幅大于 C、D）。成本对主策略 MDD 的影响仅 +0.16pp；样本外年化 −0.51%、MDD 12.43%、Calmar 转负，与样本内（1.91%、6.46%、0.295）相比显著恶化，而 C、D 在样本外均改善。')
    A('')

    # ---------------- 6 局限与披露
    A('## 6. 局限与披露')
    A('')
    A('1. **事件窗归属 ≠ 因果**：事件窗日贡献按日历归属计算，未剔除同期市场、行业、宏观、流动性冲击；第 2 大回撤（2022-11→2024-02）横跨全市场下行期，事件窗占比高不能解释为事件所致。反过来，事件窗外的回撤也可能受事件信息传导（预期、缓慢发酵）影响，本表只做时间归属、不作因果识别。')
    A('2. **行业口径**：归因按回测/因子构造使用的 `sw_l1`（申万行业代码前 4 位，167 组，粒度介于申万一级与二级之间；行业名取该组内众数）而非严格 31 个申万一级行业；若按申万一级加总，行业集中度会略高，但不改变「无单一行业主导」的结论（最大组 14%）。')
    A('3. **个股归因以峰日为持仓起点、含段内交易**：Σ 贡献 = 各日（前日收盘持股 × 当日价格变动），精确恒等于「净值变动 − 费用」；但「区间涨跌」列只是价格参照（非持仓收益），峰日未持仓（峰日后买入）的个股权重列为 0 并用「峰日持仓=否」标注。')
    A('4. **股票腿**是「同一批持股、假设不留现金」的**事后**合成序列（r_leg = 股票损益/前日股票市值），用于拆分仓位与选股的贡献；它不是可交易组合（满仓 1000 只、无成本、不调权重）。低仓位是**策略的固有设计**（触发建仓 + 单票 5% 上限 + 候选不足留现金），不是需要「剥离」的噪声；本条只是回答「改善来自哪里」。')
    A('5. **风格特征为月末实际持股加权平均**（持仓数少时均值受单只影响大；主策略样本内平均 3.4 只/月）；「合格池等权」为池内个股简单平均而非组合收益，仅作基准。')
    A('6. **实现缺陷（已修复并重跑）**：v1.6 发现 `p5_backtest.py` 的 `run_quantile_control` / `run_control` 用字符串集合 `held - target` 迭代生成卖单，顺序随 PYTHONHASHSEED 变化；逐笔现金约束下浮点累加顺序使 A_lowF（约 1,000 只满仓、现金≈0）净值出现 ≤0.4% 的种子间差异（全期年化 4.11%–4.14%、成交笔数 13.3–13.5 万笔 ±1%、MDD 38.60% 与峰谷日不变）。**v1.7（2026-12-28，团队同意）已将两处改为 `sorted(held - target)` 并重跑 P5 全链路（回测→§9 推断→回撤专章）**：PYTHONHASHSEED=0/1 两次重跑全部输出文件 SHA256 完全一致；重跑与归档逐位一致（最大误差 0.00e+00）。重跑后 A_lowF 数值微调：全期年化 4.11%→4.13%、Calmar 0.1066→0.1069、费用 5.97%→5.98% 期初、均持仓 974.39→974.43，MDD 38.60% 与峰谷日不变；E_highF 仅均持仓数 30.200→30.209（年化/MDD 逐位不变）；主策略、B/C/D、基准逐位不变。本报告所有数字均来自该次确定性重跑后的归档文件，不再有「重跑近似」行。')
    A('7. **修复不影响任何已报告的定性结论**：A_lowF 年化 +0.01pp、Calmar +0.0003、MDD 与峰谷日逐位不变（38.60%，2018-01-08→2018-10-18）；§9 中 A 对 dMDD 区间 [−61.01, −15.69]→[−60.94, −15.68]pp（端点移 0.07pp，仍不含 0）、dCalmar 区间端点移 ≤0.0004（仍含 0）、SPA 全期 reverse p_RC 0.3775→0.3770（p_stepM 0.3035 不变）、BH-FDR 最小 p 0.0325 / 最小 q 0.585 不变（Q3 仍判「不支持」、SPA 18 项无一拒绝、BH-FDR 拒绝 0）；本回撤专章中 A 的事件窗日均 3.36→3.39bp、成本差 0.48pp、其余结论与数字不变。')
    A('')
    A('## 7. 产物清单')
    A('')
    A('| 文件 | 内容 |')
    A('|---|---|')
    A('| `p5_dd_episodes_main.csv` | 主策略前 10 大回撤事件（峰/谷/收复/深度/事件窗日/事件窗日占净跌幅） |')
    A('| `p5_dd_maxepisode.csv` | 6 条组合的最大回撤与事件窗重叠 |')
    A('| `p5_dd_event_stats.csv` | 事件窗日 vs 非事件窗日：均值/波动/最差 10 日分布 |')
    A('| `p5_dd_attrib_summary.csv` | 主策略最大回撤的总量恒等式（个股+费用=净值变动） |')
    A('| `p5_dd_attrib_stock.csv` | 个股归因（32 只：代码/简称/行业/峰日权重/区间涨跌/贡献 pp/占跌幅/F 分位） |')
    A('| `p5_dd_attrib_industry.csv` | 行业归因（sw_l1 全部 16 组） |')
    A('| `p5_dd_exposure.csv` | 仓位拆分：全期 vs MDD 窗的仓位、NAV 与股票腿 MDD |')
    A('| `p5_dd_window_compare.csv` | 三个 MDD 窗内 7 条组合的收益（对比时点效应） |')
    A('| `p5_dd_style.csv` / `p5_dd_style_summary.csv` | 每月末实际持股的加权因子特征（逐月 / 组合×期均值） |')
    A('| `p5_dd_overlap.csv` | 主策略与各对照的持仓重合（Jaccard / 被覆盖比例） |')
    A('| `p5_dd_style_reg.csv` | 风格回归（NW(5)：NAV / 股票腿 对 市场、C−市场、D−市场） |')
    A('| `p5_dd_cost.csv` | 扣成本前后：年化/MDD/Calmar/峰谷日/费用 |')
    A('| `p5_dd_oos.csv` | 样本内 vs 样本外偏离度（含仓位、持仓数） |')
    A('| `_p5_dd_run.log` | 运行日志（含所有核验断言输出） |')
    A('')
    A('---')
    A('*本报告为执行层按 §8 条文生成；所有阈值、参数、检验规则未改（PROTOCOL P1-v1.4）。*')

    out = os.path.join(OUT, 'p5_drawdown_report.md')
    with open(out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(L) + '\n')
    print('written', out, len(L), 'lines')


if __name__ == '__main__':
    main()
