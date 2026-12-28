#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P0 第二批 CSMAR 数据验收与 Rm 拼接验证（2026-12-27 修订版）。

A. TRD_Dalyr（2016-01-04~2017-08-17 日个股回报率）：行数/代码/交易日/重复键/Dretwd/Trdsta/Markettype；
   交易日历与 TRD_Cndalym 逐日对齐。
B. Rm：
   B1 先用 TRD_Dalyr（A 股 Markettype∈{1,4,16}）复现 CSMAR TRD_Cndalym Cdretwdos（Markettype=53）；
      有效公司集合 = 当日有记录的全部 A 股（与 Cdnstkcal 逐日相等验证）；
      权重 = 上一交易日流通市值 Dsmvosd；若上一交易日无记录（复牌/新股），用 当日 Dsmvosd/(1+Dretwd) 回推。
   B2 用同一公式从 TRDNEW_Dalyr 自算 2017-08-18~2026-09-30 的 Rm（拼接前置段 2017-08-17 数据）。
C. 三表（FS_Comins / FS_Combas / FS_Comscfd，2014-01-01~2017-06-30）：覆盖/重复键/Typrep/关键字段/年初数行。
D. PIT：IAR_Rept.Annodt 对 2016Q1~2017Q2 的覆盖；未匹配记录归属（新上市前报表）。
E. P0 指数文件与既有 TRD_Index 的重叠比对（确认不含 4 条基准指数）。

输出：打印 + data/processed/rm_daily_2016_2026.csv
"""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
P0 = ROOT / "data" / "raw_csv_p0"
P2 = ROOT / "data" / "raw_csv"
PROC = ROOT / "data" / "processed"
T0 = time.time()


def sec(t):
    print(f"\n{'='*18} {t}  [{time.time()-T0:.0f}s] {'='*18}", flush=True)


# ----------------------------------------------------------------------------
sec("A. TRD_Dalyr（前置段日个股回报率 2016-01-04~2017-08-17）")
cols = ["Stkcd", "Trddt", "Dretwd", "Dretnd", "Dsmvosd", "Dsmvtll", "Dnshrtrd", "Dnvaltrd",
        "Markettype", "Trdsta", "Clsprc", "PreClosePrice", "ChangeRatio", "LimitStatus"]
dal = pd.concat([pd.read_csv(f, dtype={"Stkcd": str, "Trddt": str}, usecols=cols)
                 for f in sorted(P0.glob("*TRD_Dalyr*.csv"))], ignore_index=True)
dal["Stkcd"] = dal["Stkcd"].str.zfill(6)
num = ["Dretwd", "Dretnd", "Dsmvosd", "Dsmvtll", "Dnshrtrd", "Dnvaltrd", "Clsprc", "PreClosePrice", "ChangeRatio"]
for c in num + ["Trdsta", "Markettype", "LimitStatus"]:
    dal[c] = pd.to_numeric(dal[c], errors="coerce")
dates = np.sort(dal["Trddt"].dropna().unique())
print("rows", len(dal), "| codes", dal["Stkcd"].nunique(), "| dates", len(dates), dates[0], "~", dates[-1])
print("dup (Stkcd,Trddt):", int(dal.duplicated(["Stkcd", "Trddt"]).sum()),
      "| Dretwd missing:", int(dal["Dretwd"].isna().sum()), "| Dretwd==0:", int((dal["Dretwd"] == 0).sum()),
      "| Dsmvosd missing:", int(dal["Dsmvosd"].isna().sum()))
print("Trdsta:", dal["Trdsta"].value_counts().sort_index().to_dict())
print("Markettype:", dal["Markettype"].value_counts().sort_index().to_dict())
print("rows/day min/max:", dal.groupby("Trddt").size().min(), dal.groupby("Trddt").size().max())

cnd = pd.read_csv(P0 / "综合日市场回报率文件231108448(仅供vip使用)__TRD_Cndalym.csv", dtype={"Trddt": str})
for c in ["Cdretwdeq", "Cdretmdeq", "Cdretwdos", "Cdretmdos", "Cdretwdtl", "Cdretmdtl", "Cdnstkcal"]:
    cnd[c] = pd.to_numeric(cnd[c], errors="coerce")
cnd_dates = np.sort(cnd["Trddt"].unique())
print("TRD_Cndalym: dates", len(cnd_dates), cnd_dates[0], "~", cnd_dates[-1],
      "| calendar==TRD_Dalyr:", set(cnd_dates) == set(dates))
off = cnd[cnd["Markettype"] == 53].set_index("Trddt")[["Cdretwdos", "Cdnstkcal"]]
a_dal = dal[dal["Markettype"].isin([1, 4, 16])].copy()
cnt_a = a_dal.groupby("Trddt").size()
j = off.join(cnt_a.rename("ours_n"), how="inner").dropna()
print("A股当日有记录数 == 官方 Cdnstkcal 的天数:", int((j["ours_n"] == j["Cdnstkcal"]).sum()), "/", len(j),
      "| max abs diff:", float((j["ours_n"] - j["Cdnstkcal"]).abs().max()))
print("官方 mkt21 与 mkt53 恒等:", bool(np.allclose(cnd[cnd.Markettype == 21]["Cdretwdos"].values, off.loc[cnd_dates, "Cdretwdos"].values)))

# ----------------------------------------------------------------------------
sec("B1. 复现官方 Cdretwdos(mkt53)：权重=上一交易日 Dsmvosd，缺则当日/(1+ret)")
a_dal = a_dal.sort_values(["Stkcd", "Trddt"]).reset_index(drop=True)
prevmap = {dates[i]: dates[i - 1] for i in range(1, len(dates))}
a_dal["prevdt"] = a_dal["Trddt"].map(prevmap)
p = a_dal[["Stkcd", "Trddt", "Dsmvosd"]].rename(columns={"Trddt": "prevdt", "Dsmvosd": "w_cal"})
a_dal = a_dal.merge(p, on=["Stkcd", "prevdt"], how="left")
a_dal["w_today_adj"] = a_dal["Dsmvosd"] / (1 + a_dal["Dretwd"])
cands = {
    "V1 前日市值(缺则剔除)": a_dal["w_cal"],
    "V2 前日市值(缺则当日市值)": a_dal["w_cal"].fillna(a_dal["Dsmvosd"]),
    "V3 当日市值": a_dal["Dsmvosd"],
    "V4 前日市值(缺则当日/(1+ret))": a_dal["w_cal"].fillna(a_dal["w_today_adj"]),
}
for name, w in cands.items():
    x = a_dal.assign(w=w).dropna(subset=["w", "Dretwd"])
    x["wr"] = x["w"] * x["Dretwd"]
    g = x.groupby("Trddt").agg(r=("wr", "sum"), wsum=("w", "sum"))
    g["rm"] = g["r"] / g["wsum"]
    jj = g.join(off["Cdretwdos"], how="inner").dropna()
    d = jj["rm"] - jj["Cdretwdos"]
    print(f"  {name}: days={len(jj)} mean|d|={d.abs().mean()*1e4:.4f}bp max|d|={d.abs().max()*1e4:.3f}bp "
          f"corr={np.corrcoef(jj['rm'], jj['Cdretwdos'])[0,1]:.8f} exact<1e-7={100*(d.abs()<1e-7).mean():.2f}%")
w = a_dal["w_cal"].fillna(a_dal["w_today_adj"])
x = a_dal.assign(w=w).dropna(subset=["w", "Dretwd"])
x["wr"] = x["w"] * x["Dretwd"]
g_self = x.groupby("Trddt").agg(r=("wr", "sum"), wsum=("w", "sum"))
g_self["rm"] = g_self["r"] / g_self["wsum"]
jj = g_self.join(off["Cdretwdos"], how="inner").dropna()
jj["diff_bp"] = (jj["rm"] - jj["Cdretwdos"]) * 1e4
print("  V4 残差最大的 5 天:\n", jj.reindex(jj["diff_bp"].abs().sort_values(ascending=False).index)
      .head(5)[["rm", "Cdretwdos", "diff_bp"]].round(6).to_string())

# ----------------------------------------------------------------------------
sec("B2. 同一公式自算后段 Rm（2017-08-18~2026-09-30）")
files = sorted(P2.glob("*140242234__TRDNEW_Dalyr*.csv")) + sorted(P2.glob("*140207568__TRDNEW_Dalyr*.csv"))
rows = []
for f in files:
    d = pd.read_csv(f, dtype={"Stkcd": str, "Trddt": str},
                    usecols=["Stkcd", "Trddt", "Markettype", "Filling", "Dretwd", "Dsmvosd"])
    d = d[(d["Filling"].astype(str).str.strip().isin(["0", "0.0"])) & (d["Trddt"] <= "2026-09-30")]
    d = d[d["Markettype"].astype(str).str.strip().isin(["1", "4", "16", "32", "1.0", "4.0", "16.0", "32.0"])]
    for c in ["Dretwd", "Dsmvosd"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    rows.append(d[["Stkcd", "Trddt", "Dretwd", "Dsmvosd"]])
nw = pd.concat(rows, ignore_index=True)
print("TRDNEW A股 Filling=0 行数(≤2026-09-30):", len(nw), "| dup:", int(nw.duplicated(["Stkcd", "Trddt"]).sum()), flush=True)
# 前置段末日 2017-08-17 的 A 股纳入，供 2017-08-18 计算前日权重
pre_last = a_dal.loc[a_dal["Trddt"] == "2017-08-17", ["Stkcd", "Trddt", "Dretwd", "Dsmvosd"]]
combo = pd.concat([pre_last, nw], ignore_index=True)
dates2 = np.sort(combo["Trddt"].unique())  # 只取 2017-08-18 之后的交易日
dates2 = dates2[dates2 >= "2017-08-18"]
combo = combo[combo["Trddt"].isin(dates2)].sort_values(["Stkcd", "Trddt"]).reset_index(drop=True)
prevmap2 = {dates2[i]: dates2[i - 1] for i in range(1, len(dates2))}
combo["prevdt"] = combo["Trddt"].map(prevmap2)
p2 = combo[["Stkcd", "Trddt", "Dsmvosd"]].rename(columns={"Trddt": "prevdt", "Dsmvosd": "w_cal"})
combo = combo.merge(p2, on=["Stkcd", "prevdt"], how="left")
combo["w"] = combo["w_cal"].fillna(combo["Dsmvosd"] / (1 + combo["Dretwd"]))
combo["wr"] = combo["w"] * combo["Dretwd"]
g2 = combo.groupby("Trddt").agg(r=("wr", "sum"), wsum=("w", "sum"), n=("Stkcd", "size"))
g2["rm"] = g2["r"] / g2["wsum"]
print("后段 Rm days:", len(g2), g2.index.min(), "~", g2.index.max(), "| n mean/min/max:",
      int(g2["n"].mean()), int(g2["n"].min()), int(g2["n"].max()))
print("describe:", g2["rm"].describe().round(6).to_dict())

# 拼接
s1 = off["Cdretwdos"].loc[off.index <= "2017-08-17"].dropna()
s2 = g2["rm"].loc[g2.index >= "2017-08-18"]
rm = pd.concat([s1, s2]).sort_index()
out = pd.DataFrame({"Trddt": rm.index, "rm": rm.values})
out["source"] = np.where(out["Trddt"] <= "2017-08-17", "csmar_TRD_Cndalym_mkt53_Cdretwdos",
                        "selfcalc_TRDNEW_Dalyr_V4")
out = out[(out["Trddt"] >= "2016-01-04") & (out["Trddt"] <= "2026-09-30")]
print("Rm 拼接:", len(out), "missing:", int(out["rm"].isna().sum()),
      "| pre days:", int((out["Trddt"] <= "2017-08-17").sum()), "| post days:", int((out["Trddt"] >= "2017-08-18").sum()))
out["yr"] = out["Trddt"].str[:4]
print(out.groupby("yr")["rm"].agg(["count", "mean", "std"]).round(5).to_string())
PROC.mkdir(parents=True, exist_ok=True)
out[["Trddt", "rm", "source"]].to_csv(PROC / "rm_daily_2016_2026.csv", index=False, encoding="utf-8-sig")
print("saved ->", PROC / "rm_daily_2016_2026.csv")

# ----------------------------------------------------------------------------
sec("C. 三表（2014-01-01~2017-06-30）")
fs_files = {"FS_Comins": next(P0.glob("*FS_Comins.csv")), "FS_Combas": next(P0.glob("*FS_Combas.csv")),
            "FS_Comscfd": next(P0.glob("*FS_Comscfd.csv"))}
key_cols = {"FS_Comins": ["B002000101", "B001101000"], "FS_Combas": ["A003100000", "A001000000", "A002000000"],
            "FS_Comscfd": ["C001000000"]}
fs = {}
for nm, f in fs_files.items():
    d = pd.read_csv(f, dtype={"Stkcd": str, "Accper": str})
    d["Stkcd"] = d["Stkcd"].str.zfill(6)
    fs[nm] = d
    print(f"\n[{nm}] rows={len(d)} cols={d.shape[1]} codes={d['Stkcd'].nunique()} "
          f"Accper {d['Accper'].min()}~{d['Accper'].max()} | dup(Stkcd,Accper,Typrep)={int(d.duplicated(['Stkcd','Accper','Typrep']).sum())}")
    print("  Typrep:", d["Typrep"].value_counts().to_dict(), "| IfCorrect:", d["IfCorrect"].value_counts().to_dict(),
          "| DeclareDate非空:", int(d["DeclareDate"].notna().sum()))
    for c in key_cols[nm]:
        miss = d.groupby(d["Typrep"].str.strip())[c].apply(lambda s: int(s.isna().sum())).to_dict()
        print(f"  {c}: 缺失合计={int(d[c].isna().sum())} 按Typrep={miss}")
    q = sorted(d.loc[d["Accper"].str[5:7].isin(["03", "06", "09", "12"]), "Accper"].unique())
    print("  非年初报告期数:", len(q), q[0], "~", q[-1], "| 年初数行(YYYY-01-01):", int(d["Accper"].str.endswith("01-01").sum()))
print("\n报告期行数(全部 Typrep，FS_Comins):", fs["FS_Comins"]["Accper"].value_counts().sort_index().to_dict())

# ----------------------------------------------------------------------------
sec("D. PIT：IAR_Rept.Annodt 覆盖 2016Q1~2017Q2")
iar = pd.read_csv(ROOT / "data" / "raw_incoming" / "iar_rept" / "IAR_Rept.txt", sep="\t", dtype=str)
iar["Stkcd"] = iar["Stkcd"].str.zfill(6)
co = pd.read_csv(P2 / "公司文件145739893__TRD_Co.csv", dtype=str, usecols=["Stkcd", "Listdt"])
co["Stkcd"] = co["Stkcd"].str.zfill(6)
co["Listdt"] = pd.to_datetime(co["Listdt"], errors="coerce")
a = fs["FS_Comins"][fs["FS_Comins"]["Typrep"].str.strip() == "A"]
sub = a[(a["Accper"].between("2016-03-31", "2017-06-30")) & (~a["Accper"].str.endswith("01-01"))].copy()
mg = sub.merge(iar[["Stkcd", "Accper", "Annodt"]], on=["Stkcd", "Accper"], how="left")
print("A 股合并报表 2016Q1~2017Q2 记录:", len(sub), "| 匹配到 Annodt:", int(mg["Annodt"].notna().sum()),
      f"({100*mg['Annodt'].notna().mean():.2f}%)")
lag = (pd.to_datetime(mg["Annodt"]) - pd.to_datetime(mg["Accper"])).dt.days.dropna()
print("Annodt-Accper 天数: min", int(lag.min()), "median", int(lag.median()), "max", int(lag.max()), "| 负值:", int((lag < 0).sum()))
um = mg[mg["Annodt"].isna()].merge(co, on="Stkcd", how="left")
print("未匹配:", len(um), "| 其中上市日≤2017-06-30:", int((um["Listdt"] <= "2017-06-30").sum()),
      "| 未匹配股票上市年份分布:", um["Listdt"].dt.year.value_counts().sort_index().to_dict())
print("未匹配且已上市明细:", um.loc[um["Listdt"] <= "2017-06-30", ["Stkcd", "Accper", "Listdt"]].to_dict("records"))
print("2014~2015 期记录数:", int((a["Accper"] <= "2015-12-31").sum()),
      "| IAR 覆盖起点 2016-03-31；2014/2015 年报最晚披露 2016-04-30，早于样本起点 2017-08-18")

# ----------------------------------------------------------------------------
sec("E. P0 指数文件 vs 既有 TRD_Index")
idx_p0 = pd.read_csv(P0 / "指数文件231653623(仅供vip使用)__TRD_Index.csv", dtype={"Indexcd": str, "Trddt": str})
idx_p2 = pd.read_csv(P2 / "指数文件145839883__TRD_Index.csv", dtype={"Indexcd": str, "Trddt": str})
print("P0:", idx_p0.shape, idx_p0["Trddt"].min(), "~", idx_p0["Trddt"].max(), "| indices", sorted(idx_p0["Indexcd"].unique()))
print("P2:", idx_p2.shape, idx_p2["Trddt"].min(), "~", idx_p2["Trddt"].max())
print("基准 4 指数是否在 P0 文件:", [c for c in ["000905", "000922", "H00922", "000985"] if c in set(idx_p0["Indexcd"])])
mm = idx_p0.merge(idx_p2, on=["Indexcd", "Trddt"], suffixes=("_p0", "_p2"))
for c in ["Clsindex", "Retindex"]:
    a1 = pd.to_numeric(mm[c + "_p0"], errors="coerce"); b1 = pd.to_numeric(mm[c + "_p2"], errors="coerce")
    print(f"  overlap {c}: n={len(mm)} max|diff|={np.nanmax(np.abs(a1-b1)):.3e} equal={np.allclose(a1, b1, equal_nan=True)}")

print(f"\nDONE in {time.time()-T0:.0f}s")
