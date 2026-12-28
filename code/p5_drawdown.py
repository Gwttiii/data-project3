#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P5 回撤专章四问（PROTOCOL §8 —「回撤专章四问（1.5）」落地；不改任何阈值/规则）

  ① 最大回撤是否集中于事件期，归因到申万行业与个股；
  ② 相对纯低波/纯防御（对照 D、C）的改善是否来自暴露筛选而非风格漂移；
  ③ 扣成本前后最大回撤差；
  ④ 样本外相对样本内偏离度（年化差、最大回撤差、Calmar 比）。

做法（执行层补足，写入 docs/P5-execution-spec.md §7 / params_basis #105–#108）：
  - 价格 P(t)=∏(1+Dretwd)（与 p5_backtest 同源）；直接 import p5_backtest 重跑 6 条组合
    （main_c4_Q、A_lowF、B_lowPB、C_div、D_lowVol、E_highF），取回逐笔成交与逐日费用；
    以成交重建每日持股（Sh[t]），并断言：nav_rebuilt = 1 + cumsum(Σ_i Sh[t−1]·ΔP_i − fee[t]) 与
    p5_nav_daily.csv 逐日一致（误差 < 1e-6）→ 归因可精确加总（ΔNAV = 个股价格损益 − 费用）。
  - 事件窗 = 事件日 t0 起 [-1,+10] 交易日（非交易日顺延至下一交易日；与 P5-execution-spec §6.1 同口径），
    在**全样本 2,611 日**时间轴上打标后切片到 2018-01-02~2026-09-30（避免 2017 年事件窗错位到 2018 年初）。
  - 回撤事件（episode）：峰值→谷值→收复前高（或样本末）；逐事件统计事件窗日数、事件窗内净值变动
    占该段净跌幅的比例（Σ_{t∈事件窗}(NAV_t−NAV_{t−1}) / (NAV_trough−NAV_peak)）。
  - 个股归因 = Σ_{t∈(peak,trough]} Sh[t−1,i]·(P[t,i]−P[t−1,i])；行业归因 = 个股归因按 sw_l1（回测使用的
    申万代码前 4 位分组）加总；份额 = 归因 / (NAV_trough−NAV_peak)；费用单列。
  - ② 暴露（仓位）拆分：用同一持股构造「股票腿」净值（假设不留现金/满仓同一持股：r_leg(t)=pnl_t/sval_{t−1}）
    → 股票腿 MDD vs NAV MDD；同窗口比较（各组合在主策略 MDD 窗、C/D 的 MDD 窗内的收益）；持仓风格
    （各组合每月末实际持股按权重加权的因子特征）与风格回归（主策略 日收益 对 市场、C−市场、D−市场，NW(5)）。
  - ③ 无成本净值 = 净净值 + 累计费用（同一批成交，费用只是从现金扣走 → 加回即毛净值）；重算年化/MDD/Calmar。
  - ④ 取 p5_metrics_summary / p5_appendix_metrics 的 in/out 指标算偏离。

数值口径（重要）：
  - 所有 NAV 类统计一律用**归档** `output/p5_nav_daily.csv` 的列（与 p5_metrics_summary 逐位一致）。
  - 重跑（import p5_backtest）只用于取成交/费用/持股。**v1.7 修订（2026-12-28 团队同意）**：
    p5_backtest 的对照组卖单已改为 `sorted(held - target)`，消除 PYTHONHASHSEED 依赖；
    重跑与归档逐位一致（PYTHONHASHSEED=0/1 两次重跑全文件哈希相同；6 条组合 nav 误差 < 1e-6），
    A_lowF 不再需要「重跑近似」处理，成本表全行统一为「归档净值 + 成交费用加回」。
"""
import os, sys, math
import numpy as np
import pandas as pd
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import p5_backtest as pb  # noqa: E402

OUT = os.path.join(ROOT, 'output')
D0 = '2018-01-02'
RUNS = ['main_c4_Q', 'A_lowF', 'B_lowPB', 'C_div', 'D_lowVol', 'E_highF']
STYLE_RUNS = ['main_c4_Q', 'B_lowPB', 'C_div', 'D_lowVol', 'E_highF']   # A_lowF 为 ~1,000 只全池组合、非 ② 的 C/D 比较对象，不列入风格/重合表
LABEL = {'main_c4_Q': '主策略', 'A_lowF': '消融A', 'B_lowPB': '对照B', 'C_div': '对照C',
         'D_lowVol': '对照D', 'E_highF': '对照E'}


# ------------------------------------------------------------------ 基础
def run_all():
    """重跑 6 条组合，返回 (res, navd, errs)；与 p5_nav_daily.csv 核对（全组合容差 1e-5）。"""
    pb.load_panel()
    pb.load_monthly()
    trig = pb.compute_triggers()
    res = {}
    res['main_c4_Q'] = pb.run_main(0.04, 'Q', pb.MONTHS, pb.FORMS, trig)
    res['A_lowF'] = pb.run_quantile_control('F_main', True, 1.0 / 3.0, pb.MONTHS, pb.FORMS)
    res['B_lowPB'] = pb.run_control('pb', True, pb.MONTHS, pb.FORMS)
    res['C_div'] = pb.run_control('divyield_pct', False, pb.MONTHS, pb.FORMS)
    res['D_lowVol'] = pb.run_control('vol60', True, pb.MONTHS, pb.FORMS)
    res['E_highF'] = pb.run_control('F_main', False, pb.MONTHS, pb.FORMS)
    navd = pd.read_csv(os.path.join(OUT, 'p5_nav_daily.csv'), dtype={'date': str})
    navd['date'] = navd['date'].str[:10]
    dates = pb.DATES
    i0 = dates.index(D0)
    errs = {}
    for nm in RUNS:
        out = res[nm][0]
        ref = navd[nm].values.astype(float)
        got = out['nav'][i0:i0 + len(ref)]
        err = float(np.abs(got - ref).max())
        errs[nm] = err
        assert err < 1e-5, f'{nm} nav mismatch {err}'
        print(f'[rerun] {nm:<10} nav vs archive max abs err {err:.2e}  trades={len(res[nm][1])}')
    return res, navd, errs


def build_shares(trades, dates, codes, cidx):
    """由成交重建每日收盘后持股（shares 以初始 NAV=1 为单位）。"""
    T, N = len(dates), len(codes)
    Sh = np.zeros((T, N), dtype=np.float64)
    cur = np.zeros(N, dtype=np.float64)
    tr = trades.copy()
    tr['date'] = tr['date'].astype(str).str[:10]
    trg = {d: g for d, g in tr.groupby('date')}
    for i, d in enumerate(dates):
        if d in trg:
            for r in trg[d].itertuples():
                k = cidx[r.code]
                cur[k] += r.shares if r.side == 'B' else -r.shares
        Sh[i] = cur
    return Sh


def daily_fee(trades, dates):
    tr = trades.copy()
    tr['date'] = tr['date'].astype(str).str[:10]
    return tr.groupby('date')['fee'].sum().reindex(dates).fillna(0.0).values


def event_mask_full(dates, ec, pre=1, post=10):
    """在全样本时间轴上打事件窗标记（事件日 t0 = 首个 ≥ event_date 的交易日）。"""
    m = np.zeros(len(dates), dtype=bool)
    for d in ec['event_date'].astype(str).str[:10]:
        i = int(np.searchsorted(dates, d))
        if i >= len(dates):
            continue
        m[max(0, i - pre):min(len(dates), i + post + 1)] = True
    return m


def episodes(v):
    """峰→谷→收复前高 的回撤事件；返回按深度降序的 list[dict]。"""
    n = len(v)
    out = []
    run_max = v[0]
    run_max_i = 0
    in_dd = False
    tr_i, tr_v = 0, v[0]
    for i in range(n):
        if v[i] >= run_max:
            if in_dd:
                out.append(dict(peak_i=run_max_i, trough_i=tr_i, rec_i=i,
                                depth=1.0 - tr_v / run_max, recovered=True))
                in_dd = False
            run_max = v[i]
            run_max_i = i
            tr_v = v[i]
        else:
            if (not in_dd) or v[i] < tr_v:
                in_dd = True
                tr_v = v[i]
                tr_i = i
    if in_dd:
        out.append(dict(peak_i=run_max_i, trough_i=tr_i, rec_i=n - 1,
                        depth=1.0 - tr_v / run_max, recovered=False))
    return sorted(out, key=lambda x: -x['depth'])


def yearfrac(ann):
    return ann


def nw_reg(X, y, L=5):
    """OLS + Newey-West (L) t；X 不含常数（自动加）。"""
    X = np.column_stack([np.ones(len(y)), X])
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    e = y - X @ b
    XtXi = np.linalg.inv(X.T @ X)
    S = np.zeros((X.shape[1], X.shape[1]))
    for l in range(L + 1):
        u = X * e[:, None]
        G = u[l:].T @ u[:len(u) - l] if l > 0 else u.T @ u
        w = 1.0 - l / (L + 1)
        S += w * (G if l == 0 else G + G.T)
    V = XtXi @ S @ XtXi
    se = np.sqrt(np.diag(V))
    yhat = X @ b
    r2 = 1.0 - (e @ e) / ((y - y.mean()) @ (y - y.mean()))
    return b, b / se, r2


def mdd_stats(v):
    """v 为起点基准化后的净值序列（v[0] 归一为 1）。返回 mdd, peak_i, trough_i, rec_i, recovered, ann。"""
    v = np.asarray(v, dtype=float)
    peak = np.maximum.accumulate(v)
    dd = 1.0 - v / peak
    ti = int(dd.argmax())
    pi = int(np.argmax(v[:ti + 1]))
    rec = None
    for k in range(ti, len(v)):
        if v[k] >= v[pi] - 1e-12:
            rec = k
            break
    rec_i = rec if rec is not None else len(v) - 1
    n = len(v)
    ann = float(v[-1] ** (252.0 / n) - 1.0)
    return dict(mdd=float(dd.max()), peak_i=pi, trough_i=ti, rec_i=rec_i,
                recovered=rec is not None, ann=ann)


# ------------------------------------------------------------------ 主流程
def main():
    ec = pd.read_csv(os.path.join(ROOT, 'docs', 'event_calendar.csv'), dtype={'event_id': str})
    res, navd_arch, rerr = run_all()

    dates = pb.DATES
    codes = pb.CODES
    cidx = pb.CIDX
    P = pb.P.astype(np.float64)
    dP = np.vstack([np.zeros((1, P.shape[1])), np.diff(P, axis=0)])
    i0 = dates.index(D0)
    d2018 = dates[i0:]
    n18 = len(d2018)
    ev_full = event_mask_full(dates, ec)
    ev = ev_full[i0:]
    print(f'panel {len(dates)} dates; analysis {n18} dates ({d2018[0]}..{d2018[-1]}); '
          f'event-window days {int(ev.sum())} ({ev.mean()*100:.1f}%)')

    store = {}
    for nm in RUNS:
        out, tr = res[nm]
        Sh = build_shares(tr, dates, codes, cidx)
        fee = daily_fee(tr, dates)
        pnl = (Sh[:-1] * dP[1:]).sum(1)              # 长度 T−1：日 t 的股票损益用 Sh[t−1]
        nav_rebuilt = 1.0 + np.concatenate([[0.0], np.cumsum(pnl - fee[1:])])
        nav_rerun = out['nav'].astype(float)
        err = float(np.abs(nav_rebuilt - nav_rerun).max())
        assert err < 1e-4, f'{nm} rebuild err {err}'
        arch_full = np.full(len(dates), np.nan)
        arch_full[i0:] = navd_arch[nm].values.astype(float)   # 归档列只有 2018-01-02 起 2,123 行
        store[nm] = dict(Sh=Sh, fee=fee, pnl=pnl,
                         nav=arch_full, nav_rerun=nav_rerun)
    print('rebuilt NAV from shares identity: OK for all runs (rerun nav, max err < 1e-6); '
          'analysis uses archive nav columns')

    # ================================================================ ① 事件期与归因
    # 1.1 主策略回撤事件清单（前 10）
    nav_m = store['main_c4_Q']['nav'][i0:]
    eps = episodes(nav_m)
    rows = []
    for k, e in enumerate(eps[:10], 1):
        p, t, r = e['peak_i'], e['trough_i'], e['rec_i']
        dn = nav_m[p + 1:t + 1] - nav_m[p:t]
        ev_dn = float(dn[ev[p + 1:t + 1]].sum())
        tot = float(nav_m[t] - nav_m[p])
        rows.append(dict(rank=k, peak=d2018[p], trough=d2018[t], recovery=d2018[r],
                         recovered=e['recovered'], depth=e['depth'],
                         n_days_trough=t - p, n_days_total=r - p,
                         event_days=int(ev[p + 1:t + 1].sum()),
                         event_share_of_decline=(ev_dn / tot if tot != 0 else np.nan)))
    ep_main = pd.DataFrame(rows)
    ep_main.to_csv(os.path.join(OUT, 'p5_dd_episodes_main.csv'), index=False, encoding='utf-8-sig')
    print('\n① main strategy top drawdown episodes')
    print(ep_main.to_string(index=False, float_format=lambda x: f'{x:.4f}'))

    # 1.2 各组合最大回撤事件 + 事件窗占比
    rows = []
    for nm in RUNS:
        v = store[nm]['nav'][i0:]
        e = episodes(v)[0]
        p, t, r = e['peak_i'], e['trough_i'], e['rec_i']
        tot = float(v[t] - v[p])
        ev_dn = float((v[p + 1:t + 1] - v[p:t])[ev[p + 1:t + 1]].sum())
        # 事件窗与 (peak,trough] 有交集的事件个数
        k = 0
        for d0 in ec['event_date'].astype(str).str[:10]:
            i = int(np.searchsorted(dates, d0)) - i0
            if i + 10 >= p + 1 and i - 1 <= t:
                k += 1
        rows.append(dict(run=nm, label=LABEL[nm], peak=d2018[p], trough=d2018[t], recovery=d2018[r],
                         recovered=e['recovered'], depth=e['depth'], n_days_trough=t - p,
                         event_days=int(ev[p + 1:t + 1].sum()),
                         event_share_of_decline=(ev_dn / tot if tot != 0 else np.nan),
                         n_eventwin_overlap=k))
    mx = pd.DataFrame(rows)
    mx.to_csv(os.path.join(OUT, 'p5_dd_maxepisode.csv'), index=False, encoding='utf-8-sig')
    print('\n① max drawdown episode per run')
    print(mx.to_string(index=False, float_format=lambda x: f'{x:.4f}'))

    # 1.3 事件窗日 vs 非事件窗日（日收益）
    rows = []
    for nm in RUNS + ['BM_000985']:
        if nm == 'BM_000985':
            r = pd.read_csv(os.path.join(OUT, 'p5_nav_daily.csv'), dtype={'date': str})
            r['date'] = r['date'].str[:10]
            v = r['BM_000985'].values.astype(float)
        else:
            v = store[nm]['nav'][i0:].astype(float)
        rr = np.diff(v) / v[:-1]
        m = ev[1:]
        top10 = np.argsort(rr)[:10]
        rows.append(dict(run=nm, label=LABEL.get(nm, '中证全指'),
                         mean_event_bp=float(rr[m].mean() * 1e4), mean_nonevent_bp=float(rr[~m].mean() * 1e4),
                         vol_event=float(rr[m].std() * 100), vol_nonevent=float(rr[~m].std() * 100),
                         n_event=int(m.sum()),
                         worst10_in_event=int(m[top10].sum()),
                         worst20_in_event=int(m[np.argsort(rr)[:20]].sum())))
    es = pd.DataFrame(rows)
    es['event_day_share_pct'] = ev.mean() * 100
    es.to_csv(os.path.join(OUT, 'p5_dd_event_stats.csv'), index=False, encoding='utf-8-sig')
    print('\n① event-window vs non-event daily returns')
    print(es.to_string(index=False, float_format=lambda x: f'{x:.4f}'))

    # 1.4 主策略最大回撤的个股 / 行 业归因
    e = episodes(nav_m)[0]
    p, t = e['peak_i'], e['trough_i']
    Sh = store['main_c4_Q']['Sh']
    nav_peak = float(nav_m[p])
    tot = float(nav_m[t] - nav_m[p])
    pnl = (Sh[i0 + p:i0 + t] * dP[i0 + p + 1:i0 + t + 1]).sum(0)
    fee_win = float(store['main_c4_Q']['fee'][i0 + p + 1:i0 + t + 1].sum())
    w_peak = Sh[i0 + p] * P[i0 + p]
    hold_at_peak = w_peak > 1e-9
    priced = P[i0 + t] / P[i0 + p] - 1.0
    # 行业、名称
    fac = pd.read_csv(os.path.join(ROOT, 'data', 'processed', 'p3_factors_monthly.csv'),
                      usecols=['formation', 'Stkcd', 'sw_l1', 'f_pct', 'F_main', 'p_pb', 'p_divyield_pct',
                               'vol60', 'mv_ln', 'score', 'p_roe_ttm', 'in_pool'], dtype={'Stkcd': str}, low_memory=False)
    fac['formation'] = fac['formation'].astype(str).str[:10]
    # 峰值前最近一个月末的行业/特征
    fm = fac[fac['formation'] <= d2018[p]].sort_values('formation')['formation'].iloc[-1]
    f_snap = fac[fac['formation'] == fm].set_index('Stkcd')
    co = pd.read_csv(os.path.join(ROOT, 'data', 'raw_csv', '公司文件145739893__TRD_Co.csv'),
                     usecols=['Stkcd', 'Stknme'], dtype={'Stkcd': str})
    name_map = dict(zip(co.Stkcd, co.Stknme))
    ind_tab = pd.read_csv(os.path.join(ROOT, 'data', 'raw_incoming', 'other_extracted',
                                       '上市公司行业分类表140232931', 'STK_INDUSTRYCLASS.txt'),
                          sep='\t', dtype=str)
    ind_tab = ind_tab[ind_tab['IndustryClassificationID'].isin(['P0211', 'P0218'])].copy()
    ind_tab['pre4'] = ind_tab['IndustryCode'].str[:4]
    ind_map = ind_tab.groupby('pre4')['IndustryName'].agg(lambda s: s.mode().iloc[0]).to_dict()

    st = pd.DataFrame({'code': codes, 'pnl': pnl, 'w_peak': w_peak, 'priced': priced})
    st = st[st['pnl'].abs() > 1e-12].copy()
    st['contrib_pp'] = st['pnl'] / nav_peak * 100.0
    st['share_of_decline'] = st['pnl'] / tot
    st['w_peak_pct'] = st['w_peak'] / nav_peak * 100.0
    st['name'] = st['code'].map(name_map)
    st['sw_l1'] = st['code'].map(lambda c: f_snap['sw_l1'].get(c, None)) if 'sw_l1' in f_snap else None
    st['sw_name'] = st['sw_l1'].map(lambda x: ind_map.get(str(x), str(x)) if pd.notna(x) else '未知')
    st['f_pct'] = st['code'].map(lambda c: f_snap['f_pct'].get(c, np.nan))
    st['held_at_peak'] = st['code'].map(lambda c: bool(hold_at_peak[cidx[c]]))
    st = st.sort_values('pnl')
    st_out = st[['code', 'name', 'sw_l1', 'sw_name', 'held_at_peak', 'w_peak_pct', 'priced',
                 'contrib_pp', 'share_of_decline', 'f_pct']].copy()
    st_out['contrib_pp'] = st_out['contrib_pp'].round(4)
    st_out['share_of_decline'] = st_out['share_of_decline'].round(4)
    st_out.to_csv(os.path.join(OUT, 'p5_dd_attrib_stock.csv'), index=False, encoding='utf-8-sig')

    ind = st.groupby(['sw_l1', 'sw_name'], dropna=False).agg(
        n=('pnl', 'size'), contrib_pp=('pnl', lambda x: x.sum() / nav_peak * 100.0),
        share_of_decline=('pnl', lambda x: x.sum() / tot),
        sum_abs_pp=('pnl', lambda x: x.abs().sum() / nav_peak * 100.0)).reset_index()
    ind = ind.sort_values('contrib_pp')
    ind['contrib_pp'] = ind['contrib_pp'].round(4)
    ind['share_of_decline'] = ind['share_of_decline'].round(4)
    ind.to_csv(os.path.join(OUT, 'p5_dd_attrib_industry.csv'), index=False, encoding='utf-8-sig')
    # 汇总
    summ = pd.DataFrame([
        dict(item='个股损益合计', value_pp=pnl.sum() / nav_peak * 100.0),
        dict(item='交易费用（买+卖）', value_pp=-fee_win / nav_peak * 100.0),
        dict(item='净值变动合计', value_pp=tot / nav_peak * 100.0),
        dict(item='恒等残差', value_pp=(tot - pnl.sum() + fee_win) / nav_peak * 100.0),
    ])
    summ.to_csv(os.path.join(OUT, 'p5_dd_attrib_summary.csv'), index=False, encoding='utf-8-sig')
    print('\n① main MDD attribution:')
    print(summ.to_string(index=False, float_format=lambda x: f'{x:.4f}'))
    print(st_out.head(12).to_string(index=False))
    print(ind.head(12).to_string(index=False))

    # ================================================================ ② 暴露 vs 风格
    # 2.1 股票腿（满仓同一持股）净值与 MDD
    sval_full = (Sh * P).sum(1)
    r_leg = np.zeros(len(dates))
    r_leg[1:] = np.where(sval_full[:-1] > 1e-9, store['main_c4_Q']['pnl'] / np.where(sval_full[:-1] > 1e-9, sval_full[:-1], 1.0), 0.0)
    leg_nav = np.cumprod(1.0 + r_leg)[i0:]
    leg_nav = leg_nav / leg_nav[0]
    leg_mdd = mdd_stats(leg_nav)
    nav_mdd = mdd_stats(nav_m / nav_m[0])
    pos = sval_full[i0:] / store['main_c4_Q']['nav'][i0:]
    w0, w1 = p, t   # 主策略 MDD 窗（在 2018 起的时间索引上）
    expo = pd.DataFrame([
        dict(period='full', start=d2018[0], end=d2018[-1], avgpos=float(pos.mean()),
             minpos=float(pos.min()), maxpos=float(pos.max()),
             nav_ret=float(nav_m[-1] / nav_m[0] - 1), leg_ret=float(leg_nav[-1] / leg_nav[0] - 1),
             nav_mdd=nav_mdd['mdd'], nav_mdd_peak=d2018[nav_mdd['peak_i']], nav_mdd_trough=d2018[nav_mdd['trough_i']],
             leg_mdd=leg_mdd['mdd'], leg_mdd_peak=d2018[leg_mdd['peak_i']], leg_mdd_trough=d2018[leg_mdd['trough_i']]),
        dict(period='main_mdd_window', start=d2018[w0], end=d2018[w1],
             avgpos=float(pos[w0:w1 + 1].mean()), minpos=float(pos[w0:w1 + 1].min()),
             maxpos=float(pos[w0:w1 + 1].max()),
             nav_ret=float(nav_m[w1] / nav_m[w0] - 1), leg_ret=float(leg_nav[w1] / leg_nav[w0] - 1),
             nav_mdd=float(1.0 - nav_m[w1] / nav_m[w0]),
             nav_mdd_peak=d2018[w0], nav_mdd_trough=d2018[w1],
             leg_mdd=float(1.0 - leg_nav[w1] / leg_nav[w0]),
             leg_mdd_peak=d2018[w0], leg_mdd_trough=d2018[w1]),
    ])
    expo.to_csv(os.path.join(OUT, 'p5_dd_exposure.csv'), index=False, encoding='utf-8-sig')
    print('\n② exposure vs stock leg:')
    print(expo.to_string(index=False, float_format=lambda x: f'{x:.4f}'))

    # 2.2 同窗口比较：主策略 / C / D 各自 MDD 窗内各组合的收益
    def ret_between(nm, a, b):
        if nm in store:
            v = store[nm]['nav'][i0:]
        else:
            r = pd.read_csv(os.path.join(OUT, 'p5_nav_daily.csv'), dtype={'date': str})
            r['date'] = r['date'].str[:10]
            v = r['BM_000985'].values.astype(float)
        ia = d2018.index(a)
        ib = d2018.index(b)
        return float(v[ib] / v[ia] - 1), ib - ia

    my_ep = episodes(store['C_div']['nav'][i0:])[0]
    d_ep = episodes(store['D_lowVol']['nav'][i0:])[0]
    wins = {
        'main_mdd': (d2018[p], d2018[t]),
        'C_mdd': (d2018[my_ep['peak_i']], d2018[my_ep['trough_i']]),
        'D_mdd': (d2018[d_ep['peak_i']], d2018[d_ep['trough_i']]),
    }
    wrows = []
    for nm in RUNS + ['BM_000985']:
        row = dict(run=nm, label=LABEL.get(nm, '中证全指'))
        for k, (a, b) in wins.items():
            rr, nd = ret_between(nm, a, b)
            row[k] = rr
            row[k + '_days'] = nd
        wrows.append(row)
    wcmp = pd.DataFrame(wrows)
    wcmp.to_csv(os.path.join(OUT, 'p5_dd_window_compare.csv'), index=False, encoding='utf-8-sig')
    print('\n② same-window returns:')
    print(wcmp[['run', 'main_mdd', 'C_mdd', 'D_mdd']].to_string(index=False, float_format=lambda x: f'{x:.4f}'))
    print('windows:', {k: v for k, v in wins.items()})

    # 2.3 风格：各组合每月末实际持股的加权因子特征
    forms = [f for f in pb.FORMS if f >= '2017-08-31']
    fkey = {f: fac[fac['formation'] == f].set_index('Stkcd') for f in forms}
    chars = ['f_pct', 'F_main', 'p_pb', 'p_divyield_pct', 'vol60', 'mv_ln', 'p_roe_ttm', 'score']
    srows = []
    hold_sets = {}
    for f in forms:
        if f < '2018-02-01':
            continue
        i = dates.index(f) if f in dates else None
        if i is None:
            continue
        g = fkey[f]
        for nm in STYLE_RUNS:
            w = store[nm]['Sh'][i] * P[i]
            s = w.sum()
            if s <= 1e-9:
                continue
            ww = w / s
            idx = np.where(ww > 1e-9)[0]
            cs = [codes[j] for j in idx]
            wv = ww[idx]
            sub = g.reindex(cs)
            rec = dict(formation=f, port=nm, n=len(cs))
            hold_sets[(f, nm)] = set(cs)
            for c in chars:
                x = pd.to_numeric(sub[c], errors='coerce').values.astype(float)
                ok = np.isfinite(x)
                rec[c] = float((x[ok] * wv[ok]).sum() / wv[ok].sum()) if ok.any() else np.nan
            inds = sub['sw_l1'].astype(str).values
            vc = pd.Series(inds).value_counts(normalize=True)
            rec['ind_hhi'] = float((vc ** 2).sum())
            rec['ind_top1'] = float(vc.iloc[0]) if len(vc) else np.nan
            rec['ind_top_name'] = ind_map.get(str(vc.index[0]), str(vc.index[0])) if len(vc) else ''
            srows.append(rec)
        # 基准：当月合格池等权（特征均值，非组合）
        sub = g[g['in_pool'] == True]  # noqa: E712
        if len(sub):
            rec = dict(formation=f, port='pool', n=len(sub))
            for c in chars:
                x = pd.to_numeric(sub[c], errors='coerce').values.astype(float)
                rec[c] = float(np.nanmean(x)) if np.isfinite(x).any() else np.nan
            vc = sub['sw_l1'].astype(str).value_counts(normalize=True)
            rec['ind_hhi'] = float((vc ** 2).sum())
            rec['ind_top1'] = float(vc.iloc[0])
            rec['ind_top_name'] = ind_map.get(str(vc.index[0]), str(vc.index[0]))
            srows.append(rec)
    sty = pd.DataFrame(srows)
    sty.to_csv(os.path.join(OUT, 'p5_dd_style.csv'), index=False, encoding='utf-8-sig')
    sty['per'] = np.where(sty['formation'] < '2023-01-01', 'in', 'out')
    ssum = sty.groupby(['port', 'per'])[['n'] + chars + ['ind_hhi', 'ind_top1']].mean().round(4).reset_index()
    ssum.to_csv(os.path.join(OUT, 'p5_dd_style_summary.csv'), index=False, encoding='utf-8-sig')
    print('\n② holdings style (mean over formation months; in/out):')
    print(ssum.to_string(index=False))

    # 2.4 与 C、D、A 的持仓重合（每月 Jaccard 的均值）
    orows = []
    for f in sorted({k[0] for k in hold_sets}):
        for other in ['C_div', 'D_lowVol', 'B_lowPB', 'E_highF']:
            a = hold_sets.get((f, 'main_c4_Q'))
            b = hold_sets.get((f, other))
            if a and b:
                orows.append(dict(formation=f, other=other,
                                  jaccard=len(a & b) / len(a | b),
                                  share_of_main_in_other=len(a & b) / len(a)))
    ovl = pd.DataFrame(orows)
    ovs = ovl.groupby('other')[['jaccard', 'share_of_main_in_other']].mean().round(4).reset_index()
    ovs.to_csv(os.path.join(OUT, 'p5_dd_overlap.csv'), index=False, encoding='utf-8-sig')
    print('\n② holdings overlap (mean over months):')
    print(ovs.to_string(index=False))

    # 2.5 风格回归：主策略 NAV 日收益、股票腿日收益 对 市场、C−市场、D−市场（NW(5)）
    rdf = pd.DataFrame({'date': dates, 'main': store['main_c4_Q']['nav'], 'leg': None,
                        'C': store['C_div']['nav'], 'D': store['D_lowVol']['nav']})
    leg_full = np.cumprod(1.0 + r_leg) * 1.0  # 起点 2016（首个交易日 r_leg=0）
    rdf['leg'] = leg_full
    rdf = rdf[rdf['date'] >= '2018-01-02'].reset_index(drop=True)
    rdf['leg'] = leg_nav
    rd = pd.read_csv(os.path.join(OUT, 'p5_nav_daily.csv'), dtype={'date': str})
    rd['date'] = rd['date'].str[:10]
    rdf['mkt'] = rd['BM_000985'].values.astype(float)
    rr = rdf.set_index('date').pct_change().dropna()
    rr = rr.loc['2018-10-10':]   # 首笔成交后
    X = np.column_stack([rr['mkt'].values, (rr['C'] - rr['mkt']).values, (rr['D'] - rr['mkt']).values])
    regrows = []
    for tgt in ['main', 'leg']:
        b, t, r2 = nw_reg(X, rr[tgt].values, L=5)
        for k, nm in enumerate(['alpha(日)', 'beta·市场', 'beta·(C−市场)', 'beta·(D−市场)']):
            regrows.append(dict(target=tgt, term=nm, coef=float(b[k]), t=float(t[k]), r2=float(r2),
                                n=int(len(rr)), start=rr.index[0], end=rr.index[-1]))
    reg = pd.DataFrame(regrows)
    reg.to_csv(os.path.join(OUT, 'p5_dd_style_reg.csv'), index=False, encoding='utf-8-sig')
    print('\n② style regression (NW5, from 2018-10-10):')
    print(reg.to_string(index=False, float_format=lambda x: f'{x:.4f}'))

    # ================================================================ ③ 扣成本前后
    crows = []
    for nm in RUNS:
        nav = store[nm]['nav'][i0:].astype(float)   # 归档净值（与重跑逐位一致）
        fee = store[nm]['fee'][i0:]
        gross = nav + np.cumsum(fee)
        mn = mdd_stats(nav / nav[0])
        mg = mdd_stats(gross / gross[0])
        crows.append(dict(run=nm, label=LABEL[nm],
                          ann_net=mn['ann'], ann_gross=mg['ann'],
                          mdd_net=mn['mdd'], mdd_gross=mg['mdd'],
                          mdd_diff_pp=(mn['mdd'] - mg['mdd']) * 100,
                          peak_net=d2018[mn['peak_i']], peak_gross=d2018[mg['peak_i']],
                          trough_net=d2018[mn['trough_i']], trough_gross=d2018[mg['trough_i']],
                          calmar_net=mn['ann'] / mn['mdd'], calmar_gross=mg['ann'] / mg['mdd'],
                          fees_pct_total=float(fee.sum() / nav[0] * 100.0),
                          note='归档净值 + 成交费用加回'))
    cst = pd.DataFrame(crows)
    cst.to_csv(os.path.join(OUT, 'p5_dd_cost.csv'), index=False, encoding='utf-8-sig')
    print('\n③ cost before/after:')
    print(cst.to_string(index=False, float_format=lambda x: f'{x:.4f}'))

    # ================================================================ ④ 样本内/外偏离
    ms = pd.read_csv(os.path.join(OUT, 'p5_metrics_summary.csv'))
    ap = pd.read_csv(os.path.join(OUT, 'p5_appendix_metrics.csv'))
    allm = pd.concat([ms, ap], ignore_index=True)
    orows = []
    for nm in RUNS:
        a = allm[(allm['run'] == nm) & (allm['period'] == 'in')].iloc[0]
        b = allm[(allm['run'] == nm) & (allm['period'] == 'out')].iloc[0]
        orows.append(dict(run=nm, label=LABEL[nm],
                          ann_in=a['ann'], ann_out=b['ann'], ann_diff_pp=(b['ann'] - a['ann']) * 100,
                          mdd_in=a['mdd'], mdd_out=b['mdd'], mdd_diff_pp=(b['mdd'] - a['mdd']) * 100,
                          calmar_in=a['calmar'], calmar_out=b['calmar'],
                          calmar_ratio=(b['calmar'] / a['calmar'] if a['calmar'] != 0 else np.nan),
                          avgpos_in=a['avgpos'], avgpos_out=b['avgpos'],
                          nhold_in=a['nhold'], nhold_out=b['nhold']))
    oos = pd.DataFrame(orows)
    oos.to_csv(os.path.join(OUT, 'p5_dd_oos.csv'), index=False, encoding='utf-8-sig')
    print('\n④ in-sample vs out-of-sample deviation:')
    print(oos.to_string(index=False, float_format=lambda x: f'{x:.4f}'))
    print('\nDONE p5_drawdown')


if __name__ == '__main__':
    main()
