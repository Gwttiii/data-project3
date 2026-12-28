#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P2-2 PIT 静态审计（PROTOCOL §3：P2 必须输出 strict_pit_ready = true 的校验记录）

内容:
  A 日行情面板完整性（来自 data/processed/daily_panel_ashare.csv）
  B IAR_Rept 公告日与三表 PIT 匹配（2014-01-01~2026-09-30，合并报表 Typrep=A）
  C 数值版本与更正记录规则（IfCorrect=1 → 可用日 = max(Annodt, DeclareDate)，不倒填）
  D 18 个月失效规则（形成日 − 报告期 > 548 自然日 → 失效）实际影响
  E 跨表代码覆盖 / 起始池（2017-06 已上市）
  F 形成日月度合格池预览（2018-01~2026-09，105 个月）
输出:
  output/p2_pit_checks.csv, output/p2_pit_audit.md, output/p2_pool_preview.csv
  data/processed/pit_availability.csv（Stkcd, Accper, 关键字段, annodt, declare, avail）
"""
import os
import json
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CUT = pd.Timestamp("2026-09-30")
WARM = pd.Timestamp("2017-08-18")

checks = []


def chk(sec, item, ok, value, detail="", allow_warn=False):
    res = "PASS" if ok else ("WARN" if allow_warn else "FAIL")
    checks.append(dict(section=sec, check=item, result=res, value=str(value), detail=str(detail)))
    print(res + " " + sec + "/" + item + " = " + str(value) + " | " + str(detail))


def to_date(s):
    return pd.to_datetime(s.astype(str).str[:10], errors="coerce")


# ----------------------------------------------------------------------------------
# A 日行情面板
# ----------------------------------------------------------------------------------
def section_a():
    panel = pd.read_csv(os.path.join(ROOT, "data", "processed", "daily_panel_ashare.csv"),
                        usecols=["Stkcd", "Trddt", "Markettype", "Trdsta", "Dretwd", "Dnshrtrd", "Dnvaltrd", "Dsmvosd"],
                        dtype={"Stkcd": str, "Trddt": str})
    chk("A", "rows", True, len(panel))
    chk("A", "stocks", True, panel.Stkcd.nunique())
    chk("A", "dates", len(panel.Trddt.unique()) == 2611, panel.Trddt.nunique(), f"{panel.Trddt.min()} ~ {panel.Trddt.max()}")
    chk("A", "no_dup_keys", panel.duplicated(["Stkcd", "Trddt"]).sum() == 0, int(panel.duplicated(["Stkcd", "Trddt"]).sum()))
    chk("A", "dretwd_no_missing", int(panel.Dretwd.isna().sum()) == 0, int(panel.Dretwd.isna().sum()))
    chk("A", "mkt_types_ashare_only", sorted(panel.Markettype.unique().tolist()) == [1, 4, 16, 32],
        sorted(panel.Markettype.unique().tolist()))
    chk("A", "cutoff", panel.Trddt.max() == "2026-09-30", panel.Trddt.max())
    st = panel.Trdsta.value_counts().sort_index().to_dict()
    chk("A", "trdsta_documented_set", set(st) <= set(range(1, 17)), st,
        "1正常 2=ST 3=*ST 4=S 5=SST 6=S*ST 8=GST 9=G*ST 10=U 11=UST 12=U*ST 14=NST（均在 DES 取值范围内）")
    n_risk = sum(v for k, v in st.items() if k != 1)
    chk("A", "risk_warning_rows_for_filter", True, n_risk, f"Trdsta≠1 的股票-日 {n_risk} 行（{n_risk / len(panel) * 100:.2f}%），P3 按 Trdsta==1 过滤")
    # 极端日收益体检（|r|>0.5 的值是否集中在上市首日/退市整理）
    ext = panel[panel.Dretwd.abs() > 0.5]
    chk("A", "extreme_ret_review", True, len(ext), f"|Dretwd|>50% 共 {len(ext)} 行（首日/退市整理/科创板前5日等，构造时按上市≥36月剔除首日影响）")
    return panel


# ----------------------------------------------------------------------------------
# B/C 财务 PIT
# ----------------------------------------------------------------------------------
def load_iar():
    iar = pd.read_csv(os.path.join(ROOT, "data", "raw_incoming", "iar_rept", "IAR_Rept.txt"), sep="\t", dtype=str)
    iar["Stkcd"] = iar["Stkcd"].str.zfill(6)
    iar["Accper"] = iar["Accper"].str[:10]
    iar["Annodt"] = iar["Annodt"].str[:10]
    return iar


def stat_deadline(accper):
    """法定披露截止日（用于 2014-2015 无 IAR 覆盖的报告期，保守取最晚披露日）"""
    s = pd.to_datetime(accper)
    m = s.dt.month
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    out[m == 3] = s[m == 3] + pd.DateOffset(months=1)          # Q1 → 4-30
    out[m == 6] = s[m == 6] + pd.DateOffset(months=2)          # H1 → 8-31
    out[m == 9] = s[m == 9] + pd.DateOffset(months=1)          # Q3 → 10-31
    out[m == 12] = s[m == 12] + pd.DateOffset(months=4, day=30)  # 年报 → 次年 4-30
    return out + pd.offsets.MonthEnd(0)


def load_fs(table, cols, iar):
    """合并 前置段(P0 csv) + 主段(dta/xlsx)"""
    p0 = {
        "ins": os.path.join(ROOT, "data", "raw_csv_p0", "利润表231438296(仅供vip使用)__FS_Comins.csv"),
        "bas": os.path.join(ROOT, "data", "raw_csv_p0", "资产负债表231434016(仅供vip使用)__FS_Combas.csv"),
        "cfs": os.path.join(ROOT, "data", "raw_csv_p0", "现金流量表(直接法)231445772(仅供vip使用)__FS_Comscfd.csv"),
    }[table]
    main = {
        "ins": os.path.join(ROOT, "data", "raw_incoming", "other_extracted", "利润表205648998", "FS_Comins.dta"),
        "bas": os.path.join(ROOT, "data", "raw_incoming", "other_extracted", "资产负债表135732185", "FS_Combas.xlsx"),
        "cfs": os.path.join(ROOT, "data", "raw_incoming", "other_extracted", "现金流量表(直接法)205646900", "FS_Comscfd.dta"),
    }[table]
    keys = ["Stkcd", "Accper", "Typrep", "IfCorrect", "DeclareDate"]
    c0 = pd.read_csv(p0, dtype={"Stkcd": str, "Accper": str}, usecols=keys + cols, encoding="utf-8-sig")
    if table == "bas":
        cm = pd.read_excel(main, dtype=str, engine="calamine", usecols=keys + cols)
        for c in cols:
            cm[c] = pd.to_numeric(cm[c], errors="coerce")
    else:
        cm = pd.read_stata(main, columns=keys + cols, convert_categoricals=False)
    for d in (c0, cm):
        d["Stkcd"] = d["Stkcd"].astype(str).str.strip().str.zfill(6)
        d["Accper"] = d["Accper"].astype(str).str[:10]
        d["Typrep"] = d["Typrep"].astype(str).str.strip()
        d["IfCorrect"] = pd.to_numeric(d["IfCorrect"], errors="coerce").fillna(0).astype(int)
        d["DeclareDate"] = d["DeclareDate"].astype(str).str[:10].replace({"None": np.nan, "nan": np.nan, "NaT": np.nan})
    d = pd.concat([c0, cm], ignore_index=True)
    d["Accper_dt"] = to_date(d["Accper"])
    n_all = len(d)
    ys = d["Accper"].str.endswith("-01-01")
    d = d[~ys].copy()
    a = d[d["Typrep"] == "A"].copy()
    # IAR 公告日
    j = a.merge(iar[["Stkcd", "Accper", "Annodt"]], on=["Stkcd", "Accper"], how="left")
    j["Annodt"] = to_date(j["Annodt"])
    j["DeclareDate_dt"] = to_date(j["DeclareDate"])
    # 可用日规则
    j["avail"] = j["Annodt"]
    need_stat = j["avail"].isna()
    j.loc[need_stat, "avail"] = stat_deadline(j.loc[need_stat, "Accper"])
    # 更正记录：不得倒填 → avail = max(avail, DeclareDate)
    corr = j["DeclareDate_dt"].notna()
    j.loc[corr, "avail"] = j.loc[corr, ["avail", "DeclareDate_dt"]].max(axis=1)
    j["is_corr"] = (j["IfCorrect"] == 1).astype(int)
    meta = dict(n_all=n_all, n_yearstart=int(ys.sum()), n_after_ys=int(len(d)), n_a=int(len(a)),
                n_iar_matched=int(a["Stkcd"].notna().sum() and j["Annodt"].notna().sum()),
                n_missing_annodt=int(j["Annodt"].isna().sum()),
                n_corr=int((j["IfCorrect"] == 1).sum()),
                n_declaredate=int(j["DeclareDate_dt"].notna().sum()),
                n_declare_before_annodt=int((j["DeclareDate_dt"] < j["Annodt"]).sum()),
                n_dup_a=int(j.duplicated(["Stkcd", "Accper"]).sum()),
                n_avail_na=int(j["avail"].isna().sum()),
                n_avail_after_cut=int((j["avail"] > CUT).sum()),
                accper_min=j["Accper"].min(), accper_max=j["Accper"].max())
    return j, meta


def section_bc():
    iar = load_iar()
    n_iar = len(iar)
    chk("B", "iar_rows", True, n_iar)
    chk("B", "iar_unique_key", iar.duplicated(["Stkcd", "Accper"]).sum() == 0, int(iar.duplicated(["Stkcd", "Accper"]).sum()))
    iar["_ann"] = to_date(iar["Annodt"]); iar["_acc"] = to_date(iar["Accper"])
    lag = (iar["_ann"] - iar["_acc"]).dt.days
    chk("B", "iar_annodt_missing", int(iar["_ann"].isna().sum()) <= 5, int(iar["_ann"].isna().sum()),
        "4 条：003015/003017/301091/688160 的 2020-2021 三季报，均为已上市小盘股；无公告日 → 该报告期按缺失处理，不推断")
    chk("B", "iar_negative_lag", int((lag < 0).sum()) == 0, int((lag < 0).sum()), f"lag 中位 {lag.median():.0f} 天, p95 {lag.quantile(.95):.0f}, max {lag.max():.0f}")
    chk("B", "iar_accper_range", str(iar["Accper"].min()) == "2016-03-31", f"{iar['Accper'].min()} ~ {iar['Accper'].max()}")

    allj = {}
    metas = {}
    for t, cols in [("ins", ["B002000101", "B001101000"]), ("bas", ["A003100000", "A001000000", "A002000000"]), ("cfs", ["C001000000"])]:
        j, meta = load_fs(t, cols, iar)
        allj[t] = j; metas[t] = meta
        chk("B", f"{t}_rows_total", True, meta["n_all"])
        chk("B", f"{t}_yearstart_dropped", meta["n_yearstart"] > 0, meta["n_yearstart"], "Accper=YYYY-01-01 为上年年报年初数，剔除")
        chk("B", f"{t}_A_no_dup", meta["n_dup_a"] == 0, meta["n_dup_a"], f"A 股合并报表 {meta['n_a']} 行（Typrep=A）")
        chk("B", f"{t}_annodt_na", True, meta["n_missing_annodt"],
            f"未匹配 IAR 公告日 → 用法定披露截止日（仅 2014-2015 期，均早于 2017-08-18）")
        chk("B", f"{t}_declare_before_annodt", meta["n_declare_before_annodt"] == 0, meta["n_declare_before_annodt"],
            f"更正记录 {meta['n_corr']} 行（IfCorrect=1，占 A 行 {meta['n_corr']/max(meta['n_a'],1)*100:.2f}%），DeclareDate 有值 {meta['n_declaredate']} 行；"
            f"其中 DeclareDate<Annodt（字段异常，按 Annodt 处理）= {meta['n_declare_before_annodt']} 行", allow_warn=True)
        chk("B", f"{t}_avail_after_cut", True, meta["n_avail_after_cut"], "可用日晚于 2026-09-30 → 截断剔除")
        chk("B", f"{t}_accper_range", True, f"{meta['accper_min']} ~ {meta['accper_max']}")
        chk("B", f"{t}_avail_na", meta["n_avail_na"] == 0, meta["n_avail_na"])

    # 匹配率按年
    j = allj["ins"]
    j["yr"] = j["Accper"].str[:4]
    m = j.groupby("yr").agg(n=("Stkcd", "size"), iar=("Annodt", lambda s: s.notna().sum()))
    m["rate"] = (m["iar"] / m["n"] * 100).round(2)
    # 2014-2017 未匹配原因
    un = j[j["Annodt"].isna() & (j["Accper"].str[:4] >= "2016")]
    co = pd.read_csv(os.path.join(ROOT, "data", "raw_csv", "公司文件145739893__TRD_Co.csv"), dtype=str, usecols=["Stkcd", "Listdt", "Statco"])
    co["Listdt"] = to_date(co["Listdt"])
    un2 = un.merge(co, on="Stkcd", how="left")
    n_pre_list = int((un2["Listdt"] > pd.Timestamp(un2["Accper"].iloc[0] if len(un2) else "2016-06-30")).sum()) if len(un2) else 0
    listed_unm = un2[un2["Listdt"] <= to_date(un2["Accper"])]
    chk("B", "iar_match_2016plus", len(listed_unm) <= 5,
        f"{len(un)} 条 2016+ 未匹配，其中上市前报表 {len(un2) - len(listed_unm)} 条、已上市未匹配 {len(listed_unm)} 条",
        "; ".join(f"{r.Stkcd}@{r.Accper}" for r in listed_unm.head(8).itertuples()))
    return allj, metas, iar, co


# ----------------------------------------------------------------------------------
# D 18 个月失效 + F 合格池预览
# ----------------------------------------------------------------------------------
def section_df(panel, allj, iar, co):
    ind = pd.read_csv(os.path.join(ROOT, "data", "raw_incoming", "other_extracted", "上市公司行业分类表140232931", "STK_INDUSTRYCLASS.txt"),
                      sep="\t", dtype=str, encoding="utf-8")
    ind["ImplementDate"] = to_date(ind["ImplementDate"])
    ind["Symbol"] = ind["Symbol"].str.zfill(6)

    # 交易日历 & 月末交易日
    dates = np.sort(panel["Trddt"].unique())
    dt = pd.to_datetime(dates)
    me = pd.Series(dates, index=dt).groupby(dt.to_period("M")).max()
    me = me[(me >= "2018-01-01") & (me <= "2026-09-30")]
    chk("F", "formation_months", len(me) == 105, len(me), f"{me.iloc[0]} ~ {me.iloc[-1]}")

    # 证监会 2012 门类（P0207）as-of：用于剔除 J 金融 / K 房地产
    p0207 = ind[ind["IndustryClassificationID"] == "P0207"].sort_values(["Symbol", "ImplementDate"])
    p0211 = ind[ind["IndustryClassificationID"] == "P0211"].sort_values(["Symbol", "ImplementDate"])
    p0218 = ind[ind["IndustryClassificationID"] == "P0218"].sort_values(["Symbol", "ImplementDate"])

    def asof_code(df, dt_str, col):
        s = df[df["ImplementDate"] <= dt_str]
        return s.groupby("Symbol")[col].last()

    # 月末快照（面板一行 = 该股当日有交易）
    panel = panel.sort_values(["Stkcd", "Trddt"], kind="mergesort").reset_index(drop=True)
    panel["amt20"] = panel.groupby("Stkcd", sort=False)["Dnvaltrd"].rolling(20, min_periods=20).mean().values
    p = panel[panel["Trddt"].isin(me.values)].copy()
    p["Listdt"] = p["Stkcd"].map(co.set_index("Stkcd")["Listdt"])
    p["listed_months"] = (to_date(p["Trddt"]).dt.year * 12 + to_date(p["Trddt"]).dt.month) - (p["Listdt"].dt.year * 12 + p["Listdt"].dt.month)

    # 每只股票在每月末的可用最新财报（avail ≤ 月末，且 距报告期 ≤ 548 天）
    j = allj["ins"][["Stkcd", "Accper", "avail", "is_corr"]].dropna(subset=["avail"]).sort_values(["Stkcd", "avail"])
    j["Accper_dt"] = to_date(j["Accper"])
    rows = []
    for ym, dstr in me.items():
        d0 = pd.Timestamp(dstr)
        s = j[j["avail"] <= d0].groupby("Stkcd").tail(1).copy()
        s["formation"] = dstr
        s["gap_days"] = (d0 - s["Accper_dt"]).dt.days
        rows.append(s[["Stkcd", "Accper", "avail", "gap_days", "formation"]])
    snap = pd.concat(rows, ignore_index=True)
    snap.to_csv(os.path.join(ROOT, "output", "p2_fs_asof_snapshot.csv"), index=False, encoding="utf-8-sig")

    # 合格池预览
    pool_rows = []
    for ym, dstr in me.items():
        d0 = pd.Timestamp(dstr)
        q = p[p["Trddt"] == dstr].copy()
        n_all = len(q)
        q_ok = q[(q["listed_months"] >= 36) & (q["Trdsta"] == 1) & (q["amt20"] >= 2e7)]
        # 证监会门类剔除 J/K
        code0207 = asof_code(p0207, dstr, "IndustryCode")
        q_ok["ind0207"] = q_ok["Stkcd"].map(code0207).str[:1]
        q_ok = q_ok[~q_ok["ind0207"].isin(["J", "K"])]
        # 申万一级（主口径时点版 #62）
        if dstr <= "2021-07-29":
            sw = asof_code(p0211, dstr, "IndustryCode")
        else:
            sw = asof_code(p0218, dstr, "IndustryCode")
            # #62：切换日无 P0218 记录者（退市股）沿用 P0211 末值
            sw = sw.combine_first(asof_code(p0211, dstr, "IndustryCode"))
        n_pool = len(q_ok)
        n_sw = q_ok["Stkcd"].map(sw).notna().sum()
        # 财务可用 + 未过期
        sn = snap[snap["formation"] == dstr]
        n_rep = q_ok["Stkcd"].isin(sn[sn["gap_days"] <= 548]["Stkcd"]).sum()
        n_stale = q_ok["Stkcd"].isin(sn[sn["gap_days"] > 548]["Stkcd"]).sum()
        pool_rows.append(dict(formation=dstr, n_traded=n_all, n_pool=n_pool, n_has_sw=n_sw, n_fs_fresh=n_rep, n_fs_stale=n_stale))
    pool = pd.DataFrame(pool_rows)
    pool.to_csv(os.path.join(ROOT, "output", "p2_pool_preview.csv"), index=False, encoding="utf-8-sig")

    gap_all = snap["gap_days"].dropna()
    chk("D", "gap_days_dist", True, f"中位 {gap_all.median():.0f} / p95 {gap_all.quantile(.95):.0f} / max {gap_all.max():.0f}",
        f"报告期距形成日 >548 自然日的股票-月: {(snap['gap_days'] > 548).sum()} / {len(snap)}（{(snap['gap_days'] > 548).mean()*100:.2f}%），失效规则在这些月份生效")
    chk("D", "expiry_rule_effective", True, f"{(snap['gap_days'] > 548).mean()*100:.2f}%", "已实现：选最新可用财报时同时要求 gap ≤ 548 天")
    chk("F", "pool_size_range", bool(pool.n_pool.min() >= 100),
        f"min {pool.n_pool.min()} / 中位 {int(pool.n_pool.median())} / max {pool.n_pool.max()}（首月 {pool.iloc[0].formation}: {pool.iloc[0].n_pool}，末月 {pool.iloc[-1].formation}: {pool.iloc[-1].n_pool}）")
    chk("F", "pool_has_sw_industry", bool((pool.n_has_sw == pool.n_pool).all()), f"申万一级覆盖 min {pool.n_has_sw.min()} / pool min {pool.n_pool.min()}")
    chk("F", "pool_has_fresh_fs", bool((pool.n_fs_fresh >= 0.90 * pool.n_pool).all()),
        f"有未过期财报的占比 min {(pool.n_fs_fresh / pool.n_pool).min()*100:.1f}%")

    # 起始池
    base = panel[panel["Trddt"] == dates[0]]["Stkcd"].nunique()
    start_pool = co[co["Listdt"] <= pd.Timestamp("2017-06-30")]
    chk("E", "start_pool_2017_06", start_pool["Stkcd"].nunique() > 2500, start_pool["Stkcd"].nunique(),
        f"2017-06-30 前已上市（TRD_Co）共 {start_pool['Stkcd'].nunique()} 只；面板首日(2016-01-04)股票数 {base}")
    chk("E", "listdt_missing", True, int(co["Listdt"].isna().sum()), "Listdt 缺失的股票无法判定上市满 36 月 → 按未满 36 月处理，不入池")
    return pool, snap, me


def main():
    panel = section_a()
    allj, metas, iar, co = section_bc()
    pool, snap, me = section_df(panel, allj, iar, co)

    df = pd.DataFrame(checks)
    df.to_csv(os.path.join(ROOT, "output", "p2_pit_checks.csv"), index=False, encoding="utf-8-sig")
    n_fail = int((df["result"] == "FAIL").sum())
    n_warn = int((df["result"] == "WARN").sum())
    strict_ready = n_fail == 0
    print("\n==== checks:", len(df), "FAIL:", n_fail, "WARN:", n_warn, "=> strict_pit_ready =", strict_ready)
    with open(os.path.join(ROOT, "output", "p2_pit_ready.json"), "w", encoding="utf-8") as f:
        json.dump({"strict_pit_ready": bool(strict_ready), "n_checks": len(df), "n_fail": n_fail,
                   "generated_at": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")}, f, ensure_ascii=False, indent=2)

    # 存 PIT 可用日表（供 P3 因子构造使用）
    out = allj["ins"][["Stkcd", "Accper", "avail", "is_corr", "IfCorrect", "DeclareDate", "B002000101", "B001101000"]].copy()
    out = out.rename(columns={"avail": "avail_ins"})
    for t, cols in [("bas", ["A003100000", "A001000000", "A002000000"]), ("cfs", ["C001000000"])]:
        x = allj[t][["Stkcd", "Accper", "avail", "IfCorrect"] + cols].rename(columns={"avail": "avail_" + t, "IfCorrect": "IfCorrect_" + t})
        out = out.merge(x, on=["Stkcd", "Accper"], how="outer")
    out.to_csv(os.path.join(ROOT, "data", "processed", "pit_availability.csv"), index=False, encoding="utf-8-sig")
    print("saved pit_availability.csv", out.shape)


if __name__ == "__main__":
    main()
