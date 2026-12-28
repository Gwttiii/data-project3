#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P2-1 构建 A 股日行情干净面板（2016-01-04 ~ 2026-09-30，沪深两市，不含北交所）

输入:
  data/raw_csv_p0/日个股回报率文件232339446(仅供vip使用)__TRD_Dalyr*.csv   前置段 2016-01-04~2017-08-17（无 Filling 列）
  data/raw_csv/日个股回报率文件*__TRDNEW_Dalyr*.csv                          主段 2017-08-18~2026-11-10（含 Filling）

规则:
  - Markettype ∈ {1,4,16,32}：1 沪A主板 4 深A(含中小板) 16 创业板 32 科创板；剔除 2/8（B 股）、64（北交所）、90/92 等
  - TRDNEW 只保留 Filling==0（1=非节假日填充, 2=节假日填充 → 均为停牌/休市填充行）
  - Trddt ≤ 2026-09-30
输出:
  data/processed/daily_panel_ashare.csv
  output/p2_daily_panel_stats.csv
"""
import glob
import os
import pandas as pd
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CUTOFF = "2026-09-30"
A_MKT = [1, 4, 16, 32]
COLS = ["Stkcd", "Trddt", "Markettype", "Trdsta", "Dretwd", "Dnshrtrd", "Dnvaltrd",
        "Dsmvosd", "Dsmvtll", "PreClosePrice", "ChangeRatio", "LimitStatus", "Filling"]
NUM = ["Markettype", "Trdsta", "Dretwd", "Dnshrtrd", "Dnvaltrd", "Dsmvosd", "Dsmvtll",
       "PreClosePrice", "ChangeRatio", "LimitStatus", "Filling"]


def read(f, has_filling=True):
    use = COLS if has_filling else [c for c in COLS if c != "Filling"]
    d = pd.read_csv(f, usecols=use, dtype={"Stkcd": str, "Trddt": str}, encoding="utf-8-sig")
    d["Stkcd"] = d["Stkcd"].str.zfill(6)
    d["Trddt"] = d["Trddt"].str[:10]
    for c in use:
        if c in NUM:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    # TRDNEW 的 25 列文件无 Ahshrtrd_D 等 → 不影响
    return d


def main():
    stats = []

    # ---------- 前置段 ----------
    pre_files = sorted(glob.glob(os.path.join(ROOT, "data", "raw_csv_p0", "*__TRD_Dalyr*.csv")))
    pre = pd.concat([read(f, False) for f in pre_files], ignore_index=True)
    n0 = len(pre)
    mkt_all = pre["Markettype"].value_counts().sort_index().to_dict()
    pre = pre[pre["Markettype"].isin(A_MKT) & (pre["Trddt"] <= CUTOFF)].copy()
    pre["Filling"] = 0
    print("pre: raw", n0, "-> A", len(pre), "| mkt_raw", mkt_all)
    stats.append(dict(seg="pre_2016-2017", raw_rows=n0, a_rows=len(pre), stocks=pre.Stkcd.nunique(),
                      dates=pre.Trddt.nunique(), dmin=pre.Trddt.min(), dmax=pre.Trddt.max(),
                      dretwd_na=int(pre.Dretwd.isna().sum()), zero_vol=int((pre.Dnshrtrd == 0).sum())))

    # ---------- 主段 ----------
    main_files = sorted(glob.glob(os.path.join(ROOT, "data", "raw_csv", "*__TRDNEW_Dalyr*.csv")))
    parts = []
    for f in main_files:
        d = read(f, True)
        n0 = len(d)
        fill = d["Filling"].value_counts().sort_index().to_dict()
        d = d[(d["Filling"] == 0) & d["Markettype"].isin(A_MKT) & (d["Trddt"] <= CUTOFF)].copy()
        print(os.path.basename(f), n0, "->", len(d), "| Filling", fill, "| mkt", d.Markettype.value_counts().sort_index().to_dict())
        stats.append(dict(seg="main_" + os.path.basename(f).split("__")[-1].replace(".csv", ""), raw_rows=n0, a_rows=len(d),
                          stocks=d.Stkcd.nunique(), dates=d.Trddt.nunique(), dmin=d.Trddt.min(), dmax=d.Trddt.max(),
                          dretwd_na=int(d.Dretwd.isna().sum()), zero_vol=int((d.Dnshrtrd == 0).sum())))
        parts.append(d)
    main = pd.concat(parts, ignore_index=True)

    panel = pd.concat([pre, main], ignore_index=True)
    panel = panel[["Stkcd", "Trddt", "Markettype", "Trdsta", "Dretwd", "Dnshrtrd", "Dnvaltrd",
                   "Dsmvosd", "Dsmvtll", "PreClosePrice", "ChangeRatio", "LimitStatus"]]
    panel = panel.sort_values(["Stkcd", "Trddt"]).reset_index(drop=True)

    dup = int(panel.duplicated(["Stkcd", "Trddt"]).sum())
    print("\npanel rows", len(panel), "stocks", panel.Stkcd.nunique(), "dates", panel.Trddt.nunique(),
          "range", panel.Trddt.min(), panel.Trddt.max(), "| dup", dup,
          "| Dretwd NaN", int(panel.Dretwd.isna().sum()),
          "| zero-vol", int((panel.Dnshrtrd == 0).sum()))

    # 年度覆盖
    y = panel.assign(year=panel.Trddt.str[:4]).groupby("year").agg(rows=("Dretwd", "size"), stocks=("Stkcd", "nunique"),
                                                                   dates=("Trddt", "nunique"))
    y["rows_per_day"] = (y["rows"] / y["dates"]).round(0)
    print(y.to_string())
    y.reset_index().to_csv(os.path.join(ROOT, "output", "p2_daily_panel_stats.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(stats).to_csv(os.path.join(ROOT, "output", "p2_daily_panel_sources.csv"), index=False, encoding="utf-8-sig")

    out = os.path.join(ROOT, "data", "processed", "daily_panel_ashare.csv")
    panel.to_csv(out, index=False, encoding="utf-8-sig")
    print("saved", out, round(os.path.getsize(out) / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
