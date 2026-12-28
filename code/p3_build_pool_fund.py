#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P3 / §3 + §7：月度 PIT 可投池 + 价值基本面打分（2017-08 ~ 2026-09）
池规则（PROTOCOL §3，与 P2 审计 p2_pool_preview 一致）：
  ① 剔除证监会 2012 门类 J 金融 / K 房地产；② Trdsta==1（非 ST/*ST/风险警示）；
  ③ 上市满 36 个月（Listdt ≤ 月末−36 月）；④ 月末回溯 20 交易日均成交额 ≥ 2,000 万元；
  ⑤ 月末有交易（有收盘价、非停牌）
基本面（§7 五项 + PE(TTM)>0），全部 PIT：最新一期可用财报（avail ≤ 月末，报告期距月末 ≤ 548 天）
  PE_TTM = 总市值 / 归母净利TTM（仅 >0 通过）
  PB = 总市值 / 归母权益
  ROE_TTM = 归母净利TTM / 归母权益（≥12%）
  经营现金流/净利润 = 近 3 个年报（可用者 ≥2 年）经营现金流净额 ÷ 归母净利 的均值（≥0.8）
  股息率 = STK_MKT_DALYR 月末 Ret（%，≥2）
  资产负债率 = 负债合计 ÷ 资产总计（≤60%）
打分：五项在「当月合格池 × 申万一级行业」内取分位 p(0–100)，加权 0.30/0.25/0.20/0.15/0.10
      综合分 ≥ 60 且五项硬门槛全过 且 PE_TTM>0 且 F 最低三分位 且 近 12 月无 hit 事件 → 价值候选
输入：p3_controls_monthly.csv, pit_availability.csv, STK_FIN_IncomeTTM.dta, STK_INDUSTRYCLASS.txt,
      TRD_Co.csv, STK_MKT_DALYR*.csv（仅取月末 Ret）, p3_ecar_monthly.csv, p3_gprbeta_monthly.csv
输出：data/processed/p3_pool_monthly.csv, output/p3_pool_score_summary.csv
"""
import glob
import os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SW_SWITCH = "2021-07-29"     # #62：此日及以前用申万 2014（P0211），之后用 2021（P0218）
GAP = 548


def to_date(s):
    return pd.to_datetime(s.astype(str).str[:10], errors="coerce")


def main():
    ctl = pd.read_csv(os.path.join(ROOT, "data", "processed", "p3_controls_monthly.csv"),
                      dtype={"Stkcd": str, "formation": str})
    forms = sorted(ctl["formation"].unique())
    print("months", len(forms), forms[0], forms[-1])

    # ---------- 公司文件 / 行业 ----------
    co = pd.read_csv(os.path.join(ROOT, "data", "raw_csv", "公司文件145739893__TRD_Co.csv"),
                     usecols=["Stkcd", "Stknme", "Listdt", "Nnindcd", "Statco"], dtype=str)
    co["Stkcd"] = co["Stkcd"].str.zfill(6)
    co["Listdt"] = to_date(co["Listdt"])
    ind = pd.read_csv(os.path.join(ROOT, "data", "raw_incoming", "other_extracted", "上市公司行业分类表140232931", "STK_INDUSTRYCLASS.txt"),
                      sep="\t", dtype=str, encoding="utf-8")
    ind["Symbol"] = ind["Symbol"].str.zfill(6)
    ind["ImplementDate"] = to_date(ind["ImplementDate"])
    p0207 = ind[ind["IndustryClassificationID"] == "P0207"].sort_values(["Symbol", "ImplementDate"])
    p0211 = ind[ind["IndustryClassificationID"] == "P0211"].sort_values(["Symbol", "ImplementDate"])
    p0218 = ind[ind["IndustryClassificationID"] == "P0218"].sort_values(["Symbol", "ImplementDate"])

    # ---------- 股息率（STK_MKT_DALYR 月末 Ret） ----------
    me_set = set(forms)
    div_rows = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "raw_csv", "*__STK_MKT_DALYR*.csv"))):
        for ch in pd.read_csv(f, usecols=["TradingDate", "Symbol", "Ret", "PB", "PE"], dtype={"Symbol": str},
                              chunksize=1500000):
            ch["TradingDate"] = ch["TradingDate"].str[:10]
            ch = ch[ch["TradingDate"].isin(me_set)]
            if len(ch):
                ch["Symbol"] = ch["Symbol"].str.zfill(6)
                div_rows.append(ch)
    dv = pd.concat(div_rows, ignore_index=True)
    dv = dv.rename(columns={"TradingDate": "formation", "Symbol": "Stkcd", "Ret": "divyield_pct",
                            "PB": "pb_csmar", "PE": "pe_csmar"})
    # 2026 年补导后，同一 (月末, 股票) 会同时出现在旧导出（Ret 大面积缺失）与补导文件里：
    # 先按 Ret 是否非空升序排（非空在后）再 keep="last" → 非空优先；同为非空时取排序靠后的文件。
    dv["_hasret"] = dv["divyield_pct"].notna()
    dv = dv.sort_values(["formation", "Stkcd", "_hasret"], kind="mergesort")
    dv = dv.drop_duplicates(["formation", "Stkcd"], keep="last").drop(columns=["_hasret"])
    print("STK_MKT_DALYR month-end rows", len(dv), dv["formation"].nunique(), "| divyield pct quantiles",
          dv["divyield_pct"].quantile([.25, .5, .75]).round(2).to_dict())

    # ---------- 财报（PIT） ----------
    pa = pd.read_csv(os.path.join(ROOT, "data", "processed", "pit_availability.csv"), dtype={"Stkcd": str})
    pa["Accper"] = pa["Accper"].str[:10]
    for c in ["B002000101", "B001101000", "A003100000", "A001000000", "A002000000", "C001000000"]:
        pa[c] = pd.to_numeric(pa[c], errors="coerce")
    for c in ["avail_ins", "avail_bas", "avail_cfs"]:
        pa[c] = pa[c].str[:10]

    # TTM 归母净利（STK_FIN_IncomeTTM，Typrep=A），可用日取 pit_availability.avail_ins
    tt = pd.read_stata(os.path.join(ROOT, "data", "raw_incoming", "other_extracted", "利润表TTM205541478", "STK_FIN_IncomeTTM.dta"),
                       convert_categoricals=False, columns=["Stkcd", "EndDate", "Typrep", "B002000101"])
    tt["Stkcd"] = tt["Stkcd"].astype(str).str.zfill(6)
    tt = tt[tt["Typrep"] == "A"].copy()
    tt["Accper"] = tt["EndDate"].astype(str).str[:10]
    tt = tt.rename(columns={"B002000101": "np_ttm"})[["Stkcd", "Accper", "np_ttm"]]
    tt = tt.drop_duplicates(["Stkcd", "Accper"], keep="last")
    av = pa[["Stkcd", "Accper", "avail_ins", "avail_bas", "avail_cfs"]].drop_duplicates(["Stkcd", "Accper"], keep="last")
    tt = tt.merge(av, on=["Stkcd", "Accper"], how="left")
    print("TTM rows", len(tt), "with avail_ins", int(tt["avail_ins"].notna().sum()), "| np_ttm nonnull", int(tt["np_ttm"].notna().sum()))
    tt["Accper_dt"] = to_date(tt["Accper"])

    inc = pa[["Stkcd", "Accper", "avail_ins", "B002000101", "B001101000"]].dropna(subset=["avail_ins"]).copy()
    inc["Accper_dt"] = to_date(inc["Accper"])
    bal = pa[["Stkcd", "Accper", "avail_bas", "A003100000", "A001000000", "A002000000"]].dropna(subset=["avail_bas"]).copy()
    bal["Accper_dt"] = to_date(bal["Accper"])
    ann = pa[pa["Accper"].str[5:] == "12-31"].copy()
    ann = ann[ann["avail_ins"].notna() & ann["avail_cfs"].notna()]
    ann["avail"] = np.maximum(ann["avail_ins"].str[:10], ann["avail_cfs"].str[:10])
    ann["ratio"] = np.where(ann["B002000101"].abs() > 0, ann["C001000000"] / ann["B002000101"], np.nan)
    ann = ann.dropna(subset=["ratio"])

    rows = []
    for f in forms:
        d0 = pd.Timestamp(f)
        q = ctl[ctl["formation"] == f].copy()
        if f <= SW_SWITCH:
            sw = p0211[p0211["ImplementDate"] <= f].groupby("Symbol")["IndustryCode"].last()
        else:
            sw = p0218[p0218["ImplementDate"] <= f].groupby("Symbol")["IndustryCode"].last()
            sw = sw.combine_first(p0211[p0211["ImplementDate"] <= f].groupby("Symbol")["IndustryCode"].last())
        c0207 = p0207[p0207["ImplementDate"] <= f].groupby("Symbol")["IndustryCode"].last()
        q["sw_industry"] = q["Stkcd"].map(sw)
        q["c0207"] = q["Stkcd"].map(c0207)
        q["c0207_door"] = q["c0207"].str[:1]
        q["sw_l1"] = q["sw_industry"].str[:4]     # 申万一级 code 前 4 位（如 801010）；缺失以证监会门类补
        q["sw_l1"] = q["sw_l1"].fillna("CSRC_" + q["c0207_door"].fillna("NA"))

        q["Listdt"] = q["Stkcd"].map(co.set_index("Stkcd")["Listdt"])
        lm = (d0.year * 12 + d0.month) - (q["Listdt"].dt.year * 12 + q["Listdt"].dt.month)
        q["listed_months"] = lm
        q["in_list_str"] = q["Stkcd"].isin(co["Stkcd"])

        # 最新可用 TTM 净利（≤ 月末 且 报告期距月末 ≤ 548 天）
        t = tt[(tt["avail_ins"].notna()) & (tt["avail_ins"] <= f) & ((d0 - tt["Accper_dt"]).dt.days <= GAP)]
        t = t.groupby("Stkcd").tail(1).set_index("Stkcd")
        q["np_ttm"] = q["Stkcd"].map(t["np_ttm"])
        q["ttm_accper"] = q["Stkcd"].map(t["Accper"])
        # 最新可用资产负债表
        b = bal[(bal["avail_bas"] <= f) & ((d0 - bal["Accper_dt"]).dt.days <= GAP)].groupby("Stkcd").tail(1).set_index("Stkcd")
        q["equity"] = q["Stkcd"].map(b["A003100000"])
        q["assets"] = q["Stkcd"].map(b["A001000000"])
        q["liab"] = q["Stkcd"].map(b["A002000000"])
        q["bs_accper"] = q["Stkcd"].map(b["Accper"])
        # 近 3 个年报 经营现金流/净利
        a = ann[ann["avail"] <= f].groupby("Stkcd").tail(3).groupby("Stkcd")["ratio"].agg(["mean", "count"])
        q["cfo_ratio_3y"] = q["Stkcd"].map(a["mean"])
        q["cfo_ratio_ny"] = q["Stkcd"].map(a["count"])

        # 估值与质量
        mv = q["mv_circ"] * 0 + np.exp(q["mv_ln"])      # 总市值（元）= exp(mv_ln)
        q["mv"] = mv
        q["pe_ttm"] = np.where(q["np_ttm"] > 0, mv / q["np_ttm"], np.nan)
        q["pb"] = np.where(q["equity"] > 0, mv / q["equity"], np.nan)
        q["roe_ttm"] = np.where(q["equity"] > 0, q["np_ttm"] / q["equity"], np.nan)
        q["lev"] = np.where(q["assets"] > 0, q["liab"] / q["assets"], np.nan)
        rows.append(q)
    P = pd.concat(rows, ignore_index=True)
    P = P.merge(dv[["formation", "Stkcd", "pb_csmar", "pe_csmar"]], on=["formation", "Stkcd"], how="left")
    # v1.4：股息率改用 TRD_Cptl 重建的 PIT 滚动 12 月股息率（原 STK_MKT_DALYR.Ret 含前视，停用）
    dy = pd.read_csv(os.path.join(ROOT, "data", "processed", "p3_divyield_monthly.csv"),
                     usecols=["formation", "Stkcd", "divyield_pit"], dtype={"Stkcd": str})
    dy["Stkcd"] = dy["Stkcd"].str.zfill(6)
    P = P.merge(dy, on=["formation", "Stkcd"], how="left").rename(columns={"divyield_pit": "divyield_pct"})
    print("divyield PIT nonnull in pool:", round(P.loc[P["in_pool"] == True, "divyield_pct"].notna().mean(), 3)
          if "in_pool" in P.columns else "")

    # ---------- 合格池 ----------
    P["ok_ind"] = ~P["c0207_door"].isin(["J", "K"])
    P["ok_list"] = P["listed_months"] >= 36
    P["ok_st"] = P["trdsta"] == 1
    P["ok_amt"] = P["amt20"] >= 2e7
    P["ok_trade"] = P["close"].notna() & (P["close"] > 0)
    P["in_pool"] = P["ok_ind"] & P["ok_list"] & P["ok_st"] & P["ok_amt"] & P["ok_trade"]
    print("pool size by month: min %d median %d max %d" % (
        P.groupby("formation")["in_pool"].sum().min(), int(P.groupby("formation")["in_pool"].sum().median()),
        P.groupby("formation")["in_pool"].sum().max()))

    # ---------- 行业内分位与打分（合格池内、当月 × 申万一级） ----------
    def ind_pct(df, col, key="sw_l1"):
        r = df[col].where(df["in_pool"])
        g = r.groupby([df["formation"], df[key]])
        return g.rank(pct=True, ascending=True) * 100.0

    for col in ["pb", "roe_ttm", "cfo_ratio_3y", "divyield_pct", "lev"]:
        P[f"p_{col}"] = ind_pct(P, col)
    P["gate_pb"] = P["p_pb"] <= 30
    P["gate_roe"] = P["roe_ttm"] >= 0.12
    P["gate_cfo"] = P["cfo_ratio_3y"] >= 0.8
    P["gate_div"] = P["divyield_pct"] >= 2.0
    P["gate_lev"] = P["lev"] <= 0.60
    P["gate_pe"] = P["pe_ttm"] > 0
    P["score"] = (0.30 * (100 - P["p_pb"]) + 0.25 * P["p_roe_ttm"] + 0.20 * P["p_cfo_ratio_3y"]
                  + 0.15 * P["p_divyield_pct"] + 0.10 * (100 - P["p_lev"]))
    P["n_gate"] = P[["gate_pb", "gate_roe", "gate_cfo", "gate_div", "gate_lev", "gate_pe"]].sum(1)

    # 近 12 月命中事件（hit 窗口内 → 不在候选池）
    hs = pd.read_csv(os.path.join(ROOT, "data", "processed", "p3_hit_event_stock.csv"), dtype={"Stkcd": str})
    hs["event_dt"] = pd.to_datetime(hs["event_date"])
    hs["in_panel"] = hs["in_panel"].astype(int)
    hit_map = {}
    for _, r in hs[hs["in_panel"] == 1].iterrows():
        hit_map.setdefault(r["Stkcd"], []).append(r["event_dt"])
    fdt = {f: pd.Timestamp(f) for f in forms}
    P["recent_hit"] = [any((d0 - e).days <= 366 for e in hit_map.get(s, [])) for s, d0 in zip(P["Stkcd"], P["formation"].map(fdt))]

    P.to_csv(os.path.join(ROOT, "data", "processed", "p3_pool_monthly.csv"), index=False, encoding="utf-8-sig")

    # ---------- 汇总 ----------
    s = P[P["in_pool"]].groupby("formation").agg(
        n_pool=("Stkcd", "size"), n_pe_pos=("gate_pe", "sum"), n_all_gate=("n_gate", lambda x: int((x == 6).sum())),
        n_score60=("score", lambda x: int((x >= 60).sum())),
        n_div=("divyield_pct", "count"), n_roe=("roe_ttm", "count"), n_cfo=("cfo_ratio_3y", "count"),
        n_pb=("pb", "count"), n_lev=("lev", "count"))
    s.to_csv(os.path.join(ROOT, "output", "p3_pool_score_summary.csv"), encoding="utf-8-sig")
    print(s.head(6).to_string())
    print(s.tail(3).to_string())
    print("\npool median coverage of fundamentals (share non-null in pool):")
    print((s[["n_div", "n_roe", "n_cfo", "n_pb", "n_lev"]].div(s["n_pool"], axis=0)).mean().round(3).to_string())
    print("pool size:", s.n_pool.min(), int(s.n_pool.median()), s.n_pool.max(), "| score>=60 avg:", s.n_score60.mean().round(1))


if __name__ == "__main__":
    main()
