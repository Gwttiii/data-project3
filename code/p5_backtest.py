#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P5 回测引擎（主策略 + 4 组网格 + 5 个对照/消融 + 4 个基准）。

执行口径（P5 执行层补足，见 docs/P5-execution-spec.md 与 docs/params_basis.md）：
  - 价格：日度复权价指数 P(t)=∏(1+Dretwd)（Dretwd 为考虑现金红利再投资的日回报）；停牌日无行→价格沿用。
  - 成交：信号日收盘后生成订单，次一交易日（及顺延日）收盘价成交；买入 22.5bp、卖出 122.5bp。
  - 可买：当日有行情且非涨停（LimitStatus≠1）；可卖：有行情且非跌停（LimitStatus≠−1）。
  - 主策略：事件触发建仓（S_e ≥ 历史 80% 分位，历史≥5 起才启用；T_e = t0+10 交易日收盘；
    T_e+1..T_e+10 分 5 批等额买入 T_e 前最近月末 value_cand 名单；w=min(1/n,cap)；行业≤25%）。
  - 退出（每月末检查，次日执行）：PB 行业分位≥50 / 持有满 6 个月 / ROE<0 或 CFO/净利<0 或 ST；
  - 调仓日（月度或季度，按 freq）：Buffer 替换（score<55 或 F 分位>40%）+ 等权再平衡（w=min(1/n,cap)）。
  - 对照组（消融 A/B、对照 C/D/E）：消融 A = 当月池内 F 最低三分之一全池等权（满仓、月度调仓、无行业配额，
    与 §6 分层组同构造；团队 2026-12-28 确认）；B/C/D/E = 每月末按指标排序选 30 只（行业≤7 只=23.3%），
    等权 1/30，月度调仓。附录：A_lowF_30（旧口径 F 最低 30 只）、A_lowF_q1（§6 Q1 精确五分位边界）。
  - 基准：沪深300 / 中证500 / 中证红利 / 中证全指，日收益复利。
  - 卖单顺序：对照组/分位组合的卖出清单按股票代码 sorted 升序生成（v1.6 修订，2026-12-28 团队同意），
    消除原先 set 迭代顺序随 PYTHONHASHSEED 变化导致的 A_lowF 净值漂移（≤0.4%）。
"""
import os, math, json
import numpy as np
import pandas as pd
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BC, SC = 0.000225, 0.001225
TOL = 0.005          # 再平衡最小差额（占 NAV）
MAX_HOLD = 30
D0 = '2018-01-02'    # 绩效起点（首个交易日）
D_SPLIT = '2023-01-02'  # 样本外起点

# ---------------- 全局数据 ----------------
DATES, CODES, P, OK, LIM = None, None, None, None, None
CIDX, DIDX = {}, {}
MONTHS = {}      # formation date -> DataFrame(index=Stkcd)
FORMS = []       # 升序 formation 日期


def load_panel():
    global DATES, CODES, P, OK, LIM, CIDX, DIDX
    df = pd.read_csv(os.path.join(ROOT, 'data', 'processed', 'daily_panel_ashare.csv'),
                     usecols=['Stkcd', 'Trddt', 'Dretwd', 'Dnvaltrd', 'LimitStatus'],
                     dtype={'Stkcd': str, 'Trddt': str})
    assert not df.duplicated(['Trddt', 'Stkcd']).any(), 'duplicate (Trddt, Stkcd)'
    ret = df.pivot(index='Trddt', columns='Stkcd', values='Dretwd')
    lim = df.pivot(index='Trddt', columns='Stkcd', values='LimitStatus')
    DATES = list(ret.index)
    CODES = list(ret.columns)
    DIDX = {d: i for i, d in enumerate(DATES)}
    CIDX = {c: i for i, c in enumerate(CODES)}
    P = (1.0 + ret.fillna(0.0)).cumprod().values.astype(np.float32)
    OK = ret.notna().values
    LIM = lim.fillna(0.0).values.astype(np.int8)
    print(f'panel loaded: {len(DATES)} dates x {len(CODES)} stocks, P {P.shape}')


def load_monthly():
    cols = ['formation', 'Stkcd', 'in_pool', 'score', 'F_main', 'f_pct', 'value_cand', 'p_pb',
            'roe_ttm', 'cfo_ratio_ny', 'ok_st', 'pb', 'divyield_pct', 'vol60', 'sw_l1']
    F = pd.read_csv(os.path.join(ROOT, 'data', 'processed', 'p3_factors_monthly.csv'),
                    usecols=cols, dtype={'Stkcd': str, 'formation': str}, low_memory=False)
    F['formation'] = F['formation'].str[:10]
    F['sw_l1'] = F['sw_l1'].astype(str)
    global MONTHS, FORMS
    FORMS = sorted(F['formation'].unique())
    for f, g in F.groupby('formation', sort=True):
        MONTHS[f] = g.set_index('Stkcd').sort_index()
    print('monthly tables:', len(FORMS), FORMS[0], '->', FORMS[-1])


def compute_triggers():
    ec = pd.read_csv(os.path.join(ROOT, 'docs', 'event_calendar.csv'), dtype={'event_id': str})
    car = pd.read_csv(os.path.join(ROOT, 'data', 'processed', 'skeleton_car_raw.csv'), index_col=0)
    S = car.mean(axis=1).abs()
    hist = []
    out = []
    for ev in ec['event_id']:
        if len(hist) >= 5:
            thr = float(np.quantile(hist, 0.8))
            if S[ev] >= thr:
                d0 = ec.loc[ec.event_id == ev, 'event_date'].iloc[0]
                # 事件日（非交易日顺延至下一交易日）
                t0 = next(i for i, d in enumerate(DATES) if d >= d0)
                out.append(dict(event_id=ev, event_date=d0, t0_date=DATES[t0], t0_idx=t0,
                                T_idx=t0 + 10, T_date=DATES[min(t0 + 10, len(DATES) - 1)],
                                S=float(S[ev]), thr=thr,
                                category=ec.loc[ec.event_id == ev, 'category'].iloc[0]))
        hist.append(float(S[ev]))
    trig = pd.DataFrame(out)
    return trig


# ---------------- 订单执行 ----------------
def exec_day(cash, shares, orders, t, trades, day):
    """执行 t 日到期/挂单的订单（先卖后买；买盘现金不足按比例缩）。返回 cash, orders。"""
    day_t = DATES[t]
    day_fee = 0.0
    day_tamt = 0.0
    # ---- 卖 ----
    for o in orders:
        if o['done'] or o['side'] != 'S' or o['due'] > t or o['exp'] < t:
            continue
        i = o['i']
        if not OK[t, i] or LIM[t, i] == -1:
            continue
        sh = min(o['sh'], shares[i])
        if sh <= 1e-9:
            o['done'] = True
            continue
        amt = sh * P[t, i]
        fee = amt * SC
        cash += amt - fee
        shares[i] -= sh
        day_fee += fee
        day_tamt += amt
        trades.append((day_t, CODES[i], 'S', amt, sh, float(P[t, i]), fee, o['tag']))
        o['sh'] -= sh
        if o['sh'] <= 1e-9:
            o['done'] = True
    # ---- 买 ----
    todo = []
    req = 0.0
    for o in orders:
        if o['done'] or o['side'] != 'B' or o['due'] > t or o['exp'] < t or o['amt'] <= 1e-9:
            continue
        i = o['i']
        if not OK[t, i] or LIM[t, i] == 1:
            continue
        todo.append(o)
        req += o['amt']
    if req > 0 and cash > 1e-12:
        scale = min(1.0, cash / (req * (1.0 + BC)))
        for o in todo:
            i = o['i']
            amt = o['amt'] * scale
            if amt < 1e-9:
                continue
            if amt * (1.0 + BC) > cash:
                amt = cash / (1.0 + BC)
            sh = amt / P[t, i]
            fee = amt * BC
            cash -= amt + fee
            shares[i] += sh
            day_fee += fee
            day_tamt += amt
            trades.append((day_t, CODES[i], 'B', amt, sh, float(P[t, i]), fee, o['tag']))
            o['amt'] -= amt
            if o['amt'] <= 1e-6:
                o['done'] = True
    orders = [o for o in orders if (not o['done']) and t <= o['exp']]
    return cash, shares, orders, day_fee, day_tamt


def _fmt(x, d=6):
    return None if (x is None or (isinstance(x, float) and not np.isfinite(x))) else round(float(x), d)


# ---------------- 主策略 ----------------
def run_main(cap, freq, M, forms, trig, start_idx=None, collect_trades=True):
    T = len(DATES)
    N = len(CODES)
    cash = 1.0
    shares = np.zeros(N)
    first_buy = {}
    exiting = set()
    orders = []
    trades = []
    nav = np.zeros(T)
    sval = np.zeros(T)
    fees = np.zeros(T)
    tamt = np.zeros(T)
    nhold = np.zeros(T, dtype=np.int32)
    trig_at = defaultdict(list)
    for r in trig.itertuples():
        if r.T_idx < T:
            trig_at[r.T_idx].append(r)
    form_set = set(forms)
    form_idx = {d: i for i, d in enumerate(forms)}  # 未直接用
    start = 0 if start_idx is None else start_idx

    for t in range(T):
        cash, shares, orders, dfee, dtamt = exec_day(cash, shares, orders, t, trades, DATES[t])
        fees[t] = dfee
        tamt[t] = dtamt
        # 首次买入登记
        for i in np.where(shares > 0)[0]:
            if i not in first_buy:
                first_buy[i] = DATES[t]
        for i in [k for k in first_buy if shares[k] <= 1e-12]:
            del first_buy[i]
        exiting = {i for i in exiting if shares[i] > 0}
        sv = float((shares * P[t]).sum())
        nav_t = cash + sv
        sval[t] = sv
        nav[t] = nav_t
        nhold[t] = int((shares > 0).sum())

        d = DATES[t]
        if d in form_set:
            m = MONTHS[d]
            midx = set(m.index)
            # ---------- (1) 退出检查（每月） ----------
            for i in np.where(shares > 0)[0]:
                if i in exiting:
                    continue
                code = CODES[i]
                if code not in midx:
                    continue
                row = m.loc[code]
                c1 = pd.notna(row['p_pb']) and float(row['p_pb']) >= 50.0
                fb = first_buy.get(i, d)
                c2 = (int(d[:4]) * 12 + int(d[5:7])) - (int(fb[:4]) * 12 + int(fb[5:7])) >= 6
                c3 = ((pd.notna(row['roe_ttm']) and float(row['roe_ttm']) < 0)
                      or (pd.notna(row['cfo_ratio_ny']) and float(row['cfo_ratio_ny']) < 0)
                      or (row['ok_st'] is False) or (row['ok_st'] == False))  # noqa: E712
                if c1 or c2 or c3:
                    orders.append(dict(due=t + 1, exp=10 ** 9, i=i, side='S', sh=float(shares[i]),
                                       tag='exit', done=False))
                    exiting.add(i)

            is_rebal = (freq == 'M') or (int(d[5:7]) in (3, 6, 9, 12))
            if is_rebal:
                # 清掉未成交的旧 rebal/switch 单
                orders = [o for o in orders if o['tag'] not in ('rebal', 'switch')]
                # ---------- (2) Buffer 替换 ----------
                held = [i for i in np.where(shares > 0)[0] if i not in exiting]
                repl = []
                for i in held:
                    code = CODES[i]
                    if code not in midx:
                        continue
                    row = m.loc[code]
                    s = row['score']
                    fp = row['f_pct']
                    ok_s = pd.notna(s) and float(s) < 55.0
                    ok_f = pd.notna(fp) and float(fp) > 0.40
                    if ok_s or ok_f:
                        # 最差优先：score 升序（NaN 置后），F 分位降序
                        repl.append((i, float(s) if pd.notna(s) else 1e9,
                                     -(float(fp) if pd.notna(fp) else 0.0)))
                repl.sort(key=lambda x: (x[1], x[2]))
                pending_build = {o['i'] for o in orders if o['side'] == 'B' and o['tag'] == 'build' and not o['done']}
                held_all = {i for i in np.where(shares > 0)[0]}
                if len(repl) > 0 and 'value_cand' in m.columns:
                    cand = m[(m['value_cand'] == True) & (~m.index.isin([CODES[i] for i in held_all | pending_build]))]  # noqa: E712
                    cand = cand.assign(_s=-cand['score'].fillna(-1), _f=cand['F_main'].fillna(1e9)).sort_values(['_s', '_f'])
                    # 行业当前市值（不含将被替换的）
                    repl_ids = {x[0] for x in repl}
                    ind_val = {}
                    for i in held:
                        if i in repl_ids:
                            continue
                        code = CODES[i]
                        ind = m.loc[code, 'sw_l1'] if code in midx else code
                        ind_val[ind] = ind_val.get(ind, 0.0) + shares[i] * P[t, i]
                    k = 0
                    for code, row_new in cand.iterrows():
                        if k >= len(repl):
                            break
                        old_i = repl[k][0]
                        trade_val = float(shares[old_i] * P[t, old_i])
                        ind_new = row_new['sw_l1']
                        if (ind_val.get(ind_new, 0.0) + trade_val) > 0.25 * nav_t + 1e-6:
                            continue  # 新建仓将破行业上限 → 换下一个候选（k 不增）
                        new_i = CIDX[code]
                        orders.append(dict(due=t + 1, exp=t + 20, i=old_i, side='S', sh=float(shares[old_i]),
                                           tag='switch', done=False))
                        orders.append(dict(due=t + 1, exp=t + 20, i=new_i, side='B', amt=trade_val,
                                           tag='switch', done=False))
                        exiting.add(old_i)
                        ind_val[ind_new] = ind_val.get(ind_new, 0.0) + trade_val
                        k += 1
                # ---------- (3) 等权再平衡 ----------
                held2 = [i for i in np.where(shares > 0)[0] if i not in exiting]
                n = len(held2)
                if n > 0:
                    w = min(1.0 / n, cap)
                    tgt = {i: w * nav_t for i in held2}
                    # 行业 25% 上限（超限按比例缩减）
                    ind_map = {}
                    for i in held2:
                        code = CODES[i]
                        ind = m.loc[code, 'sw_l1'] if code in midx else code
                        ind_map.setdefault(ind, []).append(i)
                    for ind, ids in ind_map.items():
                        s_ = sum(tgt[i] for i in ids)
                        if s_ > 0.25 * nav_t + 1e-9:
                            sc = 0.25 * nav_t / s_
                            for i in ids:
                                tgt[i] *= sc
                    for i in held2:
                        diff = tgt[i] - shares[i] * P[t, i]
                        if diff > TOL * nav_t:
                            orders.append(dict(due=t + 1, exp=t + 20, i=i, side='B', amt=float(diff),
                                               tag='rebal', done=False))
                        elif diff < -TOL * nav_t:
                            sh = min(shares[i], (-diff) / P[t, i])
                            orders.append(dict(due=t + 1, exp=t + 20, i=i, side='S', sh=float(sh),
                                               tag='rebal', done=False))

        # ---------- (4) 事件触发建仓（T_e 日收盘） ----------
        if t in trig_at:
            for tr in trig_at[t]:
                # T_e 前（含当日）最近一个已形成月末
                fi = -1
                for k, f in enumerate(forms):
                    if f <= d:
                        fi = k
                    else:
                        break
                if fi < 0:
                    continue
                m = MONTHS[forms[fi]]
                cand = m[m['value_cand'] == True]  # noqa: E712
                n0 = len(cand)
                if n0 == 0:
                    continue
                w = min(1.0 / n0, cap)
                quota = max(1, int(math.floor(0.25 / w + 1e-9))) if w > 0 else 0
                cand = cand.assign(_s=-cand['score'].fillna(-1), _f=cand['F_main'].fillna(1e9)).sort_values(['_s', '_f'])
                held_now = {int(i) for i in np.where(shares > 0)[0]}
                pend_build = {o['i'] for o in orders if o['side'] == 'B' and o['tag'] == 'build' and not o['done']}
                ind_cnt = {}
                chosen = []
                for code, row in cand.iterrows():
                    if len(held_now | pend_build | set(chosen)) >= MAX_HOLD:
                        break
                    i = CIDX[code]
                    if i in held_now or i in pend_build:
                        continue
                    ind = row['sw_l1']
                    if ind_cnt.get(ind, 0) >= quota:
                        continue
                    ind_cnt[ind] = ind_cnt.get(ind, 0) + 1
                    chosen.append(i)
                for i in chosen:
                    tgt_amt = w * nav_t
                    for k in range(1, 6):
                        orders.append(dict(due=t + 2 * k - 1, exp=t + 10, i=i, side='B', amt=tgt_amt / 5.0,
                                           tag='build', sig=tr.event_id, done=False))

    out = dict(nav=nav, sval=sval, fees=fees, tamt=tamt, nhold=nhold)
    tr_df = pd.DataFrame(trades, columns=['date', 'code', 'side', 'amount', 'shares', 'px', 'fee', 'tag']) if collect_trades else None
    return out, tr_df


# ---------------- 对照组（月度调仓等权 30 只） ----------------
def run_control(col, asc, M, forms, start_idx=None):
    T = len(DATES)
    N = len(CODES)
    cash = 1.0
    shares = np.zeros(N)
    orders = []
    trades = []
    nav = np.zeros(T)
    sval = np.zeros(T)
    fees = np.zeros(T)
    tamt = np.zeros(T)
    nhold = np.zeros(T, dtype=np.int32)
    form_set = set(forms)
    start = 0 if start_idx is None else start_idx
    w = 1.0 / 30.0

    for t in range(T):
        cash, shares, orders, dfee, dtamt = exec_day(cash, shares, orders, t, trades, DATES[t])
        fees[t] = dfee
        tamt[t] = dtamt
        sv = float((shares * P[t]).sum())
        nav_t = cash + sv
        sval[t] = sv
        nav[t] = nav_t
        nhold[t] = int((shares > 0).sum())

        d = DATES[t]
        if d in form_set and t >= start:
            m = MONTHS[d]
            pool = m[m['in_pool'] == True].copy()  # noqa: E712
            pool = pool[pool[col].notna()]
            if col == 'F_main':
                pass
            pool = pool.sort_values(col, ascending=asc, kind='mergesort')
            # 行业配额 7 只（7×3.33%=23.3% ≤25%）
            chosen = []
            ic = {}
            for code, row in pool.iterrows():
                ind = row['sw_l1']
                if ic.get(ind, 0) >= 7:
                    continue
                ic[ind] = ic.get(ind, 0) + 1
                chosen.append(code)
                if len(chosen) >= 30:
                    break
            target = set(chosen)
            orders = [o for o in orders if o['tag'] != 'rebal']
            held = set(CODES[i] for i in np.where(shares > 0)[0])
            # 卖出不在目标的（sorted：消除 PYTHONHASHSEED 依赖，2026-12-28 团队确认）
            for code in sorted(held - target):
                i = CIDX[code]
                orders.append(dict(due=t + 1, exp=10 ** 9, i=i, side='S', sh=float(shares[i]),
                                   tag='rebal', done=False))
            # 目标内：调到 1/30 NAV
            for code in chosen:
                i = CIDX[code]
                cur = shares[i] * P[t, i] if shares[i] > 0 else 0.0
                diff = w * nav_t - cur
                if diff > TOL * nav_t:
                    orders.append(dict(due=t + 1, exp=10 ** 9, i=i, side='B', amt=float(diff),
                                       tag='rebal', done=False))
                elif diff < -TOL * nav_t:
                    sh = min(shares[i], (-diff) / P[t, i])
                    orders.append(dict(due=t + 1, exp=10 ** 9, i=i, side='S', sh=float(sh),
                                       tag='rebal', done=False))
    out = dict(nav=nav, sval=sval, fees=fees, tamt=tamt, nhold=nhold)
    tr_df = pd.DataFrame(trades, columns=['date', 'code', 'side', 'amount', 'shares', 'px', 'fee', 'tag'])
    return out, tr_df


# ---------------- 分位组合对照（对齐 §6 分层：全池等权、满仓、月度调仓） ----------------
def run_quantile_control(col, asc, frac, M, forms, start_idx=None):
    """每月末在当月 in_pool 内取 col 排序最低（asc=True）或最高（asc=False）的 frac 比例股票，
    等权 w=1/n、满仓、月度调仓；**无行业配额**（与 §6 分层组同一构造：组内等权）。
    消融 A 主口径：col='F_main', asc=True, frac=1/3（F 最低三分之一，与 value_cand 的低暴露阈值一致）；
    附录口径：frac=0.20（§6 分层 Q1 的精确五分位边界）。"""
    T = len(DATES)
    N = len(CODES)
    cash = 1.0
    shares = np.zeros(N)
    orders = []
    trades = []
    nav = np.zeros(T)
    sval = np.zeros(T)
    fees = np.zeros(T)
    tamt = np.zeros(T)
    nhold = np.zeros(T, dtype=np.int32)
    form_set = set(forms)
    start = 0 if start_idx is None else start_idx

    for t in range(T):
        cash, shares, orders, dfee, dtamt = exec_day(cash, shares, orders, t, trades, DATES[t])
        fees[t] = dfee
        tamt[t] = dtamt
        sv = float((shares * P[t]).sum())
        nav_t = cash + sv
        sval[t] = sv
        nav[t] = nav_t
        nhold[t] = int((shares > 0).sum())

        d = DATES[t]
        if d in form_set and t >= start:
            m = MONTHS[d]
            pool = m[m['in_pool'] == True].copy()  # noqa: E712
            pool = pool[pool[col].notna()]
            rk = pool[col].rank(pct=True, ascending=asc)
            chosen = list(pool.index[rk <= frac])
            n = len(chosen)
            if n == 0:
                continue
            w = 1.0 / n
            target = set(chosen)
            orders = [o for o in orders if o['tag'] != 'rebal']
            held = set(CODES[i] for i in np.where(shares > 0)[0])
            for code in sorted(held - target):
                i = CIDX[code]
                orders.append(dict(due=t + 1, exp=10 ** 9, i=i, side='S', sh=float(shares[i]),
                                   tag='rebal', done=False))
            for code in chosen:
                i = CIDX[code]
                cur = shares[i] * P[t, i] if shares[i] > 0 else 0.0
                tgt = w * nav_t
                if cur <= 1e-12:
                    # 新建仓：全额下单（不受 0.5% NAV 再平衡阈值约束）
                    orders.append(dict(due=t + 1, exp=10 ** 9, i=i, side='B', amt=float(tgt),
                                       tag='rebal', done=False))
                else:
                    diff = tgt - cur
                    if diff > TOL * nav_t:
                        orders.append(dict(due=t + 1, exp=10 ** 9, i=i, side='B', amt=float(diff),
                                           tag='rebal', done=False))
                    elif diff < -TOL * nav_t:
                        sh = min(shares[i], (-diff) / P[t, i])
                        orders.append(dict(due=t + 1, exp=10 ** 9, i=i, side='S', sh=float(sh),
                                           tag='rebal', done=False))
    out = dict(nav=nav, sval=sval, fees=fees, tamt=tamt, nhold=nhold)
    tr_df = pd.DataFrame(trades, columns=['date', 'code', 'side', 'amount', 'shares', 'px', 'fee', 'tag'])
    return out, tr_df


# ---------------- 基准 ----------------
def load_benchmarks():
    b = pd.read_csv(os.path.join(ROOT, 'data', 'processed', 'benchmarks_daily.csv'),
                    usecols=['date', 'code', 'ret'], dtype={'date': str, 'code': str})
    b = b.drop_duplicates(['date', 'code'])
    out = {}
    for code in ['000905', '000922', '000985']:
        s = b[b.code == code].set_index('date')['ret'].astype(float)
        out[code] = s
    # 沪深300 来自 TRD_Index（Retindex）
    ti = pd.read_csv(os.path.join(ROOT, 'data', 'raw_csv', '指数文件145839883__TRD_Index.csv'),
                     usecols=['Indexcd', 'Trddt', 'Retindex'], dtype={'Indexcd': str, 'Trddt': str})
    s3 = ti[ti.Indexcd == '000300'].set_index('Trddt')['Retindex'].astype(float)
    s3 = s3[~s3.index.duplicated()]
    out['000300'] = s3
    return out


def bench_nav(ret_series, idx_range):
    """按 DATES 对齐的指数净值（1 起）。ret_series 是 date->ret。"""
    r = ret_series.reindex(DATES).fillna(0.0).values
    nav = np.cumprod(1.0 + r)
    return nav / nav[idx_range[0]] if idx_range[0] > 0 else nav


# ---------------- 指标 ----------------
def perf_metrics(nav, sval, fees, tamt, nhold, i0, i1):
    nav = nav[i0:i1]; sv = sval[i0:i1]; fee = fees[i0:i1]; ta = tamt[i0:i1]; nh = nhold[i0:i1]
    n = len(nav)
    base = nav[0]
    nm = nav / base
    yrs = n / 252.0
    ann = float(nm[-1] ** (1.0 / yrs) - 1.0) if nm[-1] > 0 else np.nan
    peak = np.maximum.accumulate(nm)
    dd = 1.0 - nm / peak
    mdd = float(dd.max())
    trough = int(dd.argmax())
    pidx = int(np.argmax(nm[:trough + 1]))
    rec = None
    for k in range(trough, n):
        if nm[k] >= nm[pidx] - 1e-12:
            rec = k
            break
    if rec is None:
        rec = n - 1
    suffer = rec - pidx
    repair = rec - trough
    calmar = ann / mdd if mdd > 1e-12 else np.nan
    turn = float(ta.sum() / 2.0 / nav.mean() / yrs) if yrs > 0 else np.nan
    fee_tot = float(fee.sum() / base)
    avgpos = float((sv / nav).mean())
    avg_nh = float(nh.mean())
    return dict(n_days=n, ann=ann, mdd=mdd, mdd_peak=DATES[i0 + pidx], mdd_trough=DATES[i0 + trough],
                mdd_peak_date=DATES[i0 + pidx], mdd_trough_date=DATES[i0 + trough],
                suffer=suffer, repair=repair, calmar=calmar, turnover=turn,
                fees_pct=fee_tot * 100.0, avgpos=avgpos, nhold=avg_nh)


def main():
    load_panel()
    load_monthly()
    trig = compute_triggers()
    trig.to_csv(os.path.join(ROOT, 'output', 'p5_triggers.csv'), index=False, encoding='utf-8-sig')
    print('triggers:', len(trig))
    print(trig[['event_id', 'event_date', 'T_date', 'S', 'thr']].round(4).to_string())

    i0 = next(i for i, d in enumerate(DATES) if d >= D0)
    i_split = next(i for i, d in enumerate(DATES) if d >= D_SPLIT)
    i_end = len(DATES)

    runs = {}
    # -------- 4 组网格 --------
    grid = []
    for cap in (0.04, 0.05):
        for freq in ('M', 'Q'):
            name = f'main_c{int(cap*100)}_{freq}'
            out, tr_df = run_main(cap, freq, MONTHS, FORMS, trig)
            runs[name] = out
            pm_in = perf_metrics(out['nav'], out['sval'], out['fees'], out['tamt'], out['nhold'], i0, i_split)
            pm_full = perf_metrics(out['nav'], out['sval'], out['fees'], out['tamt'], out['nhold'], i0, i_end)
            grid.append(dict(name=name, cap=cap, freq=freq, **{f'in_{k}': v for k, v in pm_in.items()},
                             **{f'full_{k}': v for k, v in pm_full.items()}))
            print(name, 'in-sample ann %.3f mdd %.3f calmar %.3f | trades %d' % (
                pm_in['ann'], pm_in['mdd'], pm_in['calmar'], len(tr_df)))
            if name == 'main_c4_Q':
                tr_df.to_csv(os.path.join(ROOT, 'output', 'p5_trades_main_c4_Q.csv'), index=False, encoding='utf-8-sig')
    gdf = pd.DataFrame(grid)
    gdf.to_csv(os.path.join(ROOT, 'output', 'p5_grid_summary.csv'), index=False, encoding='utf-8-sig')
    # 选 Calmar 最大（样本内）
    best = gdf.sort_values('in_calmar', ascending=False).iloc[0]
    best_name = best['name']
    print('BEST', best_name, best['in_calmar'])

    # -------- 对照组 --------
    # 消融 A（v1.5，团队 2026-12-28 确认）：对齐 §6 分层 Q1 的构造 —— F 最低三分之一、全池等权、满仓、月度调仓、无行业配额
    controls = [('A_lowF', 'F_main', True), ('B_lowPB', 'pb', True), ('C_div', 'divyield_pct', False),
                ('D_lowVol', 'vol60', True), ('E_highF', 'F_main', False)]
    for nm, col, asc in controls:
        if nm == 'A_lowF':
            out, tr_df = run_quantile_control(col, asc, 1.0 / 3.0, MONTHS, FORMS)
        else:
            out, tr_df = run_control(col, asc, MONTHS, FORMS)
        runs[nm] = out
        print('control', nm, 'avg nhold %.1f' % out['nhold'][i0:].mean())

    # -------- 附录对照（不列入 7 行主表）--------
    # A_lowF_30：旧口径（F 最低 30 只、行业≤7 只、等权 1/30）；A_lowF_q1：§6 分层 Q1 精确五分位边界（F 最低 20%、全池等权）
    appendix = {}
    appendix['A_lowF_30'], _ = run_control('F_main', True, MONTHS, FORMS)
    appendix['A_lowF_q1'], _ = run_quantile_control('F_main', True, 0.20, MONTHS, FORMS)
    for nm, o in appendix.items():
        print('appendix', nm, 'avg nhold %.1f' % o['nhold'][i0:].mean())

    # -------- 基准 --------
    bm = load_benchmarks()
    bn = {}
    for code, s in bm.items():
        navb = np.cumprod(1.0 + s.reindex(DATES).fillna(0.0).values)
        navb = navb / navb[i0 - 1] if i0 > 0 else navb
        bn[code] = navb
    z = np.zeros(len(DATES))
    b_runs = {c: dict(nav=bn[c], sval=np.full(len(DATES), np.nan), fees=z, tamt=z, nhold=z) for c in bn}

    # -------- 汇总指标表 --------
    rows = []
    allruns = {best_name: runs[best_name]}
    for nm, col, asc in controls:
        allruns[nm] = runs[nm]
    for nm, o in allruns.items():
        for per, a, b in [('full', i0, i_end), ('in', i0, i_split), ('out', i_split, i_end)]:
            pm = perf_metrics(o['nav'], o['sval'], o['fees'], o['tamt'], o['nhold'], a, b)
            rows.append(dict(run=nm, period=per, **pm))
    for code, o in b_runs.items():
        for per, a, b in [('full', i0, i_end), ('in', i0, i_split), ('out', i_split, i_end)]:
            pm = perf_metrics(o['nav'], np.full(len(DATES), np.nan), o['fees'], o['tamt'],
                              np.full(len(DATES), np.nan), a, b)
            rows.append(dict(run='BM_' + code, period=per, **pm))
    mdf = pd.DataFrame(rows)
    mdf.to_csv(os.path.join(ROOT, 'output', 'p5_metrics_summary.csv'), index=False, encoding='utf-8-sig')

    # -------- 附录对照指标表（旧 A_30 与 Q1 五分位）--------
    app_rows = []
    for nm, o in appendix.items():
        for per, a, b in [('full', i0, i_end), ('in', i0, i_split), ('out', i_split, i_end)]:
            pm = perf_metrics(o['nav'], o['sval'], o['fees'], o['tamt'], o['nhold'], a, b)
            app_rows.append(dict(run=nm, period=per, **pm))
    pd.DataFrame(app_rows).to_csv(os.path.join(ROOT, 'output', 'p5_appendix_metrics.csv'),
                                  index=False, encoding='utf-8-sig')

    # -------- NAV 日度宽表 --------
    navd = pd.DataFrame({'date': DATES})
    for nm in ['main_c4_M', 'main_c5_M', 'main_c4_Q', 'main_c5_Q']:
        navd[nm] = runs[nm]['nav']
    navd['sel_main'] = runs[best_name]['nav']
    for nm, col, asc in controls:
        navd[nm] = runs[nm]['nav']
    for nm, o in appendix.items():
        navd[nm] = o['nav']
    for code in bn:
        navd['BM_' + code] = b_runs[code]['nav']
    navd = navd.iloc[i0:].reset_index(drop=True)
    navd.to_csv(os.path.join(ROOT, 'output', 'p5_nav_daily.csv'), index=False, encoding='utf-8-sig')

    # 主策略选定后的持仓数/仓位序列
    hold = pd.DataFrame({'date': DATES, 'nhold': runs[best_name]['nhold'],
                         'pos': runs[best_name]['sval'] / np.where(runs[best_name]['nav'] > 0, runs[best_name]['nav'], np.nan)})
    hold.iloc[i0:].to_csv(os.path.join(ROOT, 'output', 'p5_main_holdings_daily.csv'), index=False, encoding='utf-8-sig')
    print('saved outputs; best =', best_name)


if __name__ == '__main__':
    main()
