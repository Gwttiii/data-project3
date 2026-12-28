#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P3 正式版 E_CAR —— 「实体清单命中 CAR」（PROTOCOL §5.1，v1.2 修订）
  hit(i,e)=1 ⇔ 公司 i 或其合并报表子公司在事件 e 的 BIS 实体清单 / UFLPA 批次内（p3_hit_event_stock.csv，名称映射、已冻结）
  未命中企业 CAR_{i,e} ≡ 0；tariff 事件不进因子（贡献 0）
  W(i,m) = 过去 12 个月内 hit=1 且事件窗口已走完（t0+10 < 月末）的事件
  E_CAR(i,m) = Σ_{e∈W, CAR 有效} tier_e·CAR_{i,e} / Σ_{e∈W, CAR 有效} tier_e；W 或有效 CAR 为空 → 0
  稳健性（v1.2，零成本口径）：
    rb_parent = 仅母公司命中（holder_types 含 parent）的全套重算
    rb_late   = 仅 2020-01-01 及以后事件（剔除 E06/E13/E16）
输入：data/processed/daily_panel_ashare.csv, rm_daily_2016_2026.csv, p3_hit_event_stock.csv, docs/event_calendar.csv
输出：data/processed/p3_car_hit.csv, data/processed/p3_ecar_monthly.csv, output/p3_ecar_formal_report.md
"""
import os
import sys
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
from p2_factor_skeleton import ols_k  # 同一市场模型/OLS 实现，保证与骨架一致

CUT = "2026-09-30"
LATE_FROM = "2020-01-01"


def main():
    panel = pd.read_csv(os.path.join(ROOT, "data", "processed", "daily_panel_ashare.csv"),
                        usecols=["Stkcd", "Trddt", "Dretwd"], dtype={"Stkcd": str, "Trddt": str})
    panel["Dretwd"] = pd.to_numeric(panel["Dretwd"], errors="coerce").astype("float32")
    hs = pd.read_csv(os.path.join(ROOT, "data", "processed", "p3_hit_event_stock.csv"), dtype={"Stkcd": str})
    hit_stocks = sorted(hs.loc[hs["in_panel"].astype(int) == 1, "Stkcd"].unique())
    print("hit stocks in panel:", len(hit_stocks))

    dates = np.sort(panel["Trddt"].unique())
    R = panel.pivot(index="Trddt", columns="Stkcd", values="Dretwd").reindex(index=dates, columns=hit_stocks).astype("float32")
    del panel
    dates = pd.Index(dates)
    Rv = R.values
    Rm = pd.read_csv(os.path.join(ROOT, "data", "processed", "rm_daily_2016_2026.csv"),
                     dtype={"Trddt": str}).set_index("Trddt")["rm"].reindex(dates).astype("float64")
    assert Rm.isna().sum() == 0
    rmv = Rm.values
    col = {s: i for i, s in enumerate(hit_stocks)}

    ev = pd.read_csv(os.path.join(ROOT, "docs", "event_calendar.csv"), dtype={"event_date": str})
    ev["event_date"] = ev["event_date"].str[:10]

    # ---------- CAR：仅对面板内命中股票 × 命中事件（91 对）计算 ----------
    rows = []
    for _, r in ev.iterrows():
        e = r["event_id"]
        pairs = hs[(hs["event_id"] == e) & (hs["in_panel"].astype(int) == 1)]
        if len(pairs) == 0:
            continue
        i0 = int(np.searchsorted(dates.values, r["event_date"]))
        base = dict(event_id=e, event_date=r["event_date"], tier=int(r["tier"]), category=r["category"],
                    t0=None, est_start=None, est_end=None, win_end=None)
        if i0 >= len(dates) or i0 - 250 < 0 or i0 + 11 > len(dates):
            for s in pairs["Stkcd"]:
                rows.append(dict(base, Stkcd=s, car=np.nan, n_est=0, n_miss=np.nan, status="out_of_range"))
            continue
        est, win = slice(i0 - 250, i0 - 10), slice(i0 - 1, i0 + 11)
        Ye, Xe = Rv[est, :], rmv[est][:, None]
        coef, ok, n = ols_k(Ye, Xe, 120)
        Yw, Xw = Rv[win, :], rmv[win]
        resid = Yw - (coef[:, 0][None, :] + coef[:, 1][None, :] * Xw[:, None])
        nmiss = np.isnan(Yw).sum(0)
        c = np.nansum(resid, 0)
        c[(~ok) | (nmiss > 3)] = np.nan
        b2 = dict(base, t0=dates[i0], est_start=dates[i0 - 250], est_end=dates[i0 - 11],
                  win_end=dates[i0 + 10])
        for s in pairs["Stkcd"]:
            j = col.get(s)
            rows.append(dict(b2, Stkcd=s, car=float(c[j]) if j is not None else np.nan,
                             n_est=int(n[j]) if j is not None else 0,
                             n_miss=int(nmiss[j]) if j is not None else np.nan,
                             status="ok" if j is not None and np.isfinite(c[j]) else "car_missing"))
    ch = pd.DataFrame(rows).merge(hs[["event_id", "Stkcd", "Stknme", "n_items", "holder_types"]], on=["event_id", "Stkcd"], how="left")
    ch = ch.sort_values(["event_id", "Stkcd"]).reset_index(drop=True)
    ch.to_csv(os.path.join(ROOT, "data", "processed", "p3_car_hit.csv"), index=False, encoding="utf-8-sig")

    print("\n== CAR hit pairs ==")
    print("pairs %d | car valid %d | missing: %s" % (len(ch), ch["car"].notna().sum(),
          ch.loc[ch["car"].isna(), "status"].value_counts().to_dict()))
    print("valid by event:\n", ch.groupby("event_id")["car"].agg(["count", "size"]).assign(gap=lambda d: d["size"] - d["count"]).query("gap>0").to_string())

    # ---------- W 与 E_CAR ----------
    dt = pd.to_datetime(dates)
    me = pd.Series(dates, index=dt).groupby(dt.to_period("M")).max()
    me = me[(me >= "2017-08-01") & (me <= CUT)]
    months = [pd.Timestamp(x) for x in me.values]
    print("\nmonths", len(months), me.iloc[0], me.iloc[-1])

    ch["win_end_ts"] = pd.to_datetime(ch["win_end"])
    ch["event_dt"] = pd.to_datetime(ch["event_date"])
    variants = {
        "main": ch["status"].eq("ok"),
        "parent": ch["status"].eq("ok") & ch["holder_types"].astype(str).str.contains("parent"),
        "late": ch["status"].eq("ok") & (ch["event_date"] >= LATE_FROM),
    }
    out = pd.DataFrame({"formation": np.repeat(me.values, len(hit_stocks)),
                        "Stkcd": np.tile(hit_stocks, len(months))})
    for vn, msk in variants.items():
        d = ch[msk]
        ecar = np.zeros((len(months), len(hit_stocks)))
        nev = np.zeros((len(months), len(hit_stocks)), dtype=int)
        for _, rr in d.iterrows():
            j = col[rr["Stkcd"]]
            on = np.array([(m > rr["win_end_ts"]) and (m <= rr["event_dt"] + pd.DateOffset(months=12)) for m in months])
            ecar[on, j] += float(rr["tier"]) * float(rr["car"])
            nev[on, j] += 1
        # tier 分母：同一 (stock, month) 的 W 权重和
        wt = np.zeros((len(months), len(hit_stocks)))
        for _, rr in d.iterrows():
            j = col[rr["Stkcd"]]
            on = np.array([(m > rr["win_end_ts"]) and (m <= rr["event_dt"] + pd.DateOffset(months=12)) for m in months])
            wt[on, j] += float(rr["tier"])
        with np.errstate(invalid="ignore", divide="ignore"):
            e2 = np.where(wt > 0, ecar / np.where(wt > 0, wt, 1.0), 0.0)
        out[f"ecar_{vn}"] = e2.ravel()
        out[f"nev_{vn}"] = nev.ravel()
        print(f"[{vn}] pairs={len(d)} nonzero stock-months={int((e2 != 0).sum())} "
              f"stocks ever hit={int((nev > 0).any(0).sum())} min={e2.min():.4f} p1={np.percentile(e2,1):.4f} "
              f"p99={np.percentile(e2,99):.4f} max={e2.max():.4f} mean(all)={e2.mean():.6f}")

    out.to_csv(os.path.join(ROOT, "data", "processed", "p3_ecar_monthly.csv"), index=False, encoding="utf-8-sig")

    # ---------- 汇总：按月 / 一致性 ----------
    summ = out.groupby("formation").agg(
        nz_main=("ecar_main", lambda s: int((s != 0).sum())), mean_main=("ecar_main", "mean"), sd_main=("ecar_main", "std"),
        nz_parent=("ecar_parent", lambda s: int((s != 0).sum())), mean_parent=("ecar_parent", "mean"), sd_parent=("ecar_parent", "std"),
        nz_late=("ecar_late", lambda s: int((s != 0).sum())), mean_late=("ecar_late", "mean"), sd_late=("ecar_late", "std"))
    summ.round(6).to_csv(os.path.join(ROOT, "output", "p3_ecar_monthly_summary.csv"), encoding="utf-8-sig")
    print("\nmonthly summary head/tail:\n", summ.head(3).round(4).to_string(), "\n", summ.tail(3).round(4).to_string())
    both = out[out["ecar_main"] != 0]
    print("\ncross-sectional corr (all stock-months, 含 0):",
          out[["ecar_main", "ecar_parent", "ecar_late"]].corr(method="spearman").round(3).to_dict())
    print("share of main-nonzero stock-months also nonzero in parent: %.1f%%" % (100 * (both["ecar_parent"] != 0).mean()))
    print("share of main-nonzero stock-months also nonzero in late:   %.1f%%" % (100 * (both["ecar_late"] != 0).mean()))
    print("hit stock-months (nev_main>0): %d / %d months-with-any %d" % (
        int((out["nev_main"] > 0).sum()), len(out), int((summ["nz_main"] > 0).sum())))


if __name__ == "__main__":
    main()
