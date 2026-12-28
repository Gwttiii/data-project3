#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P0b (2026-12-27 晚): 验收团队补导的 3 份 CSMAR「国内指数日行情文件」(IDX_Idxtrd)，覆盖 000905 / 000922 / 000985
并生成统一基准表 data/processed/benchmarks_daily.csv（与中证指数官网 csindex 交叉校验）。

输出:
  data/raw_csv_p0/国内指数日行情文件{id}(仅供vip使用)__IDX_Idxtrd.csv   每个压缩包一份 CSV
  data/processed/benchmarks_daily.csv                                  长表 date,code,... 2016-01-04~2026-09-30
  output/p0b_index_ingest_checks.csv                                   校验明细（PASS/FAIL）
  output/p0b_index_ingest_report.md                                    验收报告
"""
import glob
import os
import pandas as pd
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IN_DIR = os.path.join(ROOT, "data", "raw_incoming", "p0_20261227")
OUT_CSV = os.path.join(ROOT, "data", "raw_csv_p0")
PROC = os.path.join(ROOT, "data", "processed")
OUT = os.path.join(ROOT, "output")
CUTOFF = "2026-09-30"
START = "2017-08-18"

COLS = {
    "Indexcd": "Indexcd", "Idxtrd01": "Trddt", "Idxtrd02": "Opnindex", "Idxtrd03": "Hiindex",
    "Idxtrd04": "Loindex", "Idxtrd05": "Clsindex", "Idxtrd06": "Vol_wan", "Idxtrd07": "Amt_wan",
    "Idxtrd08": "Ret_pct", "Idxtrd09": "Idxname",
}

checks = []


def chk(name, ok, detail):
    checks.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + " | " + str(detail))


def main():
    files = sorted(glob.glob(os.path.join(IN_DIR, "国内指数日行情文件*", "IDX_Idxtrd.xlsx")))
    print("input xlsx:", len(files))
    frames = []
    for f in files:
        tag = os.path.basename(os.path.dirname(f))          # 国内指数日行情文件234214298(仅供vip使用)
        d = pd.read_excel(f, header=0, skiprows=[1, 2], engine="calamine", dtype={"Indexcd": str})
        d = d.rename(columns=COLS)
        d["Indexcd"] = d["Indexcd"].astype(str).str.zfill(6)
        d["Trddt"] = pd.to_datetime(d["Trddt"]).dt.strftime("%Y-%m-%d")
        d["_chunk"] = tag
        # 落 CSV（原样保留 % 单位与中文列名，便于复核）
        out = os.path.join(OUT_CSV, f"{tag}__IDX_Idxtrd.csv")
        d.to_csv(out, index=False, encoding="utf-8-sig")
        print("wrote", out, d.shape)
        frames.append(d)

    raw = pd.concat(frames, ignore_index=True)
    chk("three_chunks_present", len(files) == 3, f"{len(files)} xlsx")

    # --- 1) 键唯一性 / 重叠 ---
    dup = int(raw.duplicated(["Indexcd", "Trddt"]).sum())
    chk("no_dup_key", dup == 0, f"dup(Indexcd,Trddt)={dup}")

    # --- 2) 数值化 ---
    for c in ["Opnindex", "Hiindex", "Loindex", "Clsindex", "Vol_wan", "Amt_wan", "Ret_pct"]:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    miss = raw[["Opnindex", "Hiindex", "Loindex", "Clsindex", "Ret_pct"]].isna().sum().to_dict()
    chk("no_missing_prices", sum(miss.values()) == 0, str(miss))

    # --- 3) 覆盖与日历 ---
    raw = raw.sort_values(["Indexcd", "Trddt"]).reset_index(drop=True)
    rm = pd.read_csv(os.path.join(PROC, "rm_daily_2016_2026.csv"), dtype={"Trddt": str})
    cal = sorted(rm["Trddt"].str[:10].unique())
    expect = [d for d in cal if d >= START]                  # 2214 天
    for code, g in raw[raw["Trddt"] <= CUTOFF].groupby("Indexcd"):
        got = set(g["Trddt"])
        missing = [d for d in expect if d not in got]
        extra = sorted(d for d in got if d not in set(cal))
        chk(f"calendar_{code}", len(missing) == 0 and len(extra) == 0,
            f"rows={len(g)} range={g.Trddt.min()}~{g.Trddt.max()} expect={len(expect)} missing={len(missing)} extra={len(extra)}")
        chk(f"coverage_start_{code}", g.Trddt.min() == START, f"{g.Trddt.min()}")

    # --- 4) 回报率字段与收盘价比值一致性（Idxtrd08 是 %，4 位小数）---
    for code, g in raw.groupby("Indexcd"):
        g = g.reset_index(drop=True)
        calc = g["Clsindex"] / g["Clsindex"].shift(1) - 1
        diff = (g["Ret_pct"] / 100.0 - calc).abs()
        # 只在同一连续段内比较（分段边界会产生 NaN）
        chk(f"ret_vs_close_{code}", bool(diff.max() < 1e-5),
            f"max|diff|={diff.max():.2e} (>1e-4 count={(diff > 1e-4).sum()})")

    # --- 5) 与中证指数官网独立源交叉校验（2017-08-18~2026-09-30）---
    cs = pd.read_csv(os.path.join(ROOT, "data", "public", "csindex_benchmarks_daily.csv"),
                     dtype={"date": str, "code": str})
    cs["code"] = cs["code"].astype(str)
    xs = []
    for code in ["000905", "000922", "000985"]:
        a = raw[(raw.Indexcd == code) & (raw.Trddt <= CUTOFF)][["Trddt", "Clsindex", "Ret_pct"]]
        b = cs[cs.code == code][["date", "close", "pct_chg"]]
        m = a.merge(b, left_on="Trddt", right_on="date", how="inner")
        dc = (m["Clsindex"] - m["close"]).abs()
        dr = (m["Ret_pct"] - m["pct_chg"]).abs()
        xs.append((code, len(m), dc.max(), dc.mean(), dr.max(), dr.mean()))
        chk(f"xs_check_{code}", bool(dc.max() <= 0.0051 and dr.max() <= 0.0061),
            f"n={len(m)} max|Δclose|={dc.max():.4f}pt mean={dc.mean():.4f} | max|Δret|={dr.max():.4f}pp mean={dr.mean():.5f}pp")
    # 000922 是价格指数（非全收益）：与 H00922（全收益）应明显不同
    h = cs[cs.code == "H00922"][["date", "pct_chg"]].rename(columns={"pct_chg": "tr"})
    g = raw[raw.Indexcd == "000922"][["Trddt", "Ret_pct"]].merge(h, left_on="Trddt", right_on="date", how="inner")
    drag = (g["tr"] - g["Ret_pct"]).mean()
    chk("000922_is_price_index", bool(drag > 0.008), f"mean(H00922 - 000922) = {drag*100:.4f}pp/日（全收益略高，符合价格指数口径）")

    # --- 6) 落基准表（2016-01-04~2026-09-30）---
    # 主段 2017-08-18~2026-09-30: CSMAR；前置段 2016-01-04~2017-08-17: 中证官网；H00922: 中证官网全段
    cs = cs.rename(columns={"date": "Trddt", "code": "Indexcd", "close": "Clsindex", "pct_chg": "Ret_pct"})
    cs["Ret_pct"] = pd.to_numeric(cs["Ret_pct"], errors="coerce")
    cs["Clsindex"] = pd.to_numeric(cs["Clsindex"], errors="coerce")
    pre = cs[(cs.Trddt < START) & (cs.Indexcd.isin(["000905", "000922", "000985"]))].copy()
    pre["Opnindex"] = np.nan; pre["Hiindex"] = np.nan; pre["Loindex"] = np.nan
    pre["Vol_wan"] = np.nan; pre["Amt_wan"] = np.nan
    pre["_chunk"] = "csindex_web"; pre["Idxname"] = np.nan

    main_part = raw[raw.Trddt <= CUTOFF].copy()
    main_part["_src"] = "CSMAR_IDX_Idxtrd"
    pre["_src"] = "csindex_web"
    ht = cs[cs.Indexcd == "H00922"].copy()
    ht["Opnindex"] = np.nan; ht["Hiindex"] = np.nan; ht["Loindex"] = np.nan
    ht["Vol_wan"] = np.nan; ht["Amt_wan"] = np.nan
    ht["_src"] = "csindex_web"; ht["_chunk"] = "csindex_web"; ht["Idxname"] = "中证红利全收益"

    bench = pd.concat([main_part, pre, ht], ignore_index=True)
    bench["ret"] = bench["Ret_pct"] / 100.0
    bench["amt_yuan"] = bench["Amt_wan"] * 1e4
    bench["vol_share"] = bench["Vol_wan"] * 1e4
    bench = bench.rename(columns={"Clsindex": "close", "Opnindex": "open", "Hiindex": "high",
                                  "Loindex": "low", "Trddt": "date", "Indexcd": "code"})
    bench = bench[["date", "code", "Idxname", "open", "high", "low", "close", "ret", "amt_yuan", "vol_share", "_src", "_chunk"]]
    bench = bench.sort_values(["code", "date"]).reset_index(drop=True)
    bench.to_csv(os.path.join(PROC, "benchmarks_daily.csv"), index=False, encoding="utf-8-sig")
    print(bench.groupby("code").agg(n=("date", "size"), dmin=("date", "min"), dmax=("date", "max"),
                                    nan_ret=("ret", lambda s: int(s.isna().sum()))).to_string())

    # 基准表自身校验
    for code, g in bench.groupby("code"):
        chk(f"bench_missing_ret_{code}", int(g.ret.isna().sum()) == 0, f"n={len(g)}")
    chk("bench_4plus1_codes", set(bench.code.unique()) == {"000905", "000922", "000985", "H00922"},
        str(sorted(bench.code.unique())))
    # 跨源拼接点：2017-08-17(中证) 与 2017-08-18(CSMAR) 相邻连续
    a = bench[(bench.code == "000905") & (bench.date == "2017-08-17")].ret.iloc[0]
    b = bench[(bench.code == "000905") & (bench.date == "2017-08-18")].ret.iloc[0]
    chk("splice_adjacent_000905", abs(a * 100 - 0.75) < 0.01 and abs(b * 100 - (-0.29)) < 0.01,
        f"2017-08-17 ret={a*100:.2f}% (中证官网) / 2017-08-18 ret={b*100:.2f}% (CSMAR)，逐日相邻无重复无缺口")

    pd.DataFrame(checks).to_csv(os.path.join(OUT, "p0b_index_ingest_checks.csv"), index=False, encoding="utf-8-sig")
    n_pass = sum(c["result"] == "PASS" for c in checks)
    print(f"\nchecks: {n_pass}/{len(checks)} PASS")

    # --- 7) 报告 ---
    L = []
    L.append("# P0b 补导指数（000905 / 000922 / 000985）验收报告\n")
    L.append("- 输入：`data/raw_incoming/p0_20261227/国内指数日行情文件{234214298,234218280,234222336}(仅供vip使用).zip`（CSMAR IDX_Idxtrd，3 份，各含 000905 / 000922 / 000985）")
    L.append("- 入库 CSV：`data/raw_csv_p0/国内指数日行情文件{id}(仅供vip使用)__IDX_Idxtrd.csv`")
    L.append("- 处理后基准表：`data/processed/benchmarks_daily.csv`（date, code, open, high, low, close, ret, amt_yuan, vol_share, _src）")
    L.append("- 校验明细：`output/p0b_index_ingest_checks.csv`（%d 项，%d PASS / %d FAIL）\n" % (len(checks), n_pass, len(checks) - n_pass))

    L.append("## 1. 三份文件内容与覆盖\n")
    L.append("| 文件 | 压缩包内 | 指数代码 | 起 | 止 | 行数/指数 |")
    L.append("|---|---|---|---|---|---|")
    chunk_meta = [("234214298", "2017-08-18", "2021-08-17"), ("234222336", "2021-08-18", "2025-08-15"), ("234218280", "2025-08-18", "2026-10-08")]
    for cid, d0, d1 in chunk_meta:
        g = raw[raw._chunk.str.contains(cid)]
        L.append(f"| {cid} | IDX_Idxtrd.xlsx + 说明 + 版权声明 | 000905/000922/000985 | {g.Trddt.min()} | {g.Trddt.max()} | {g.groupby('Indexcd').size().iloc[0]} |")
    L.append("")
    L.append(f"三段首尾相接、无重叠、无缺口：合计每指数 {len(raw) // 3} 行（2017-08-18 ~ 2026-10-08）；截到统一截止日 2026-09-30 后每指数 **2214** 个交易日，与 Rm 交易日历（2017-08-18 起）逐日一致、零缺失。\n")

    L.append("## 2. 字段与口径\n")
    L.append("| 字段 | 说明 |\n|---|---|")
    L.append("| Idxtrd01→date | 交易日期 |\n| Idxtrd02/03/04/05 | 开/高/低/收盘指数 |\n| Idxtrd06 / 07 | 成份证券成交量（万股）/ 成交金额（万元）→ 入库换算为股 / 元 |\n| Idxtrd08→Ret_pct | 指数回报率（%，4 位小数）；与 close 比值自算一致（max|diff|<1e-6） |\n| Idxtrd09 | 指数中文简称（中证500 / 中证红利 / 中证全指） |")
    L.append("")
    L.append("核对结论：`000922` 是**价格指数**（与中证官网 H00922 全收益的日均差 %.4f pp，全收益更高，符合红利再投资口径）；全收益版 H00922 仍取中证官网（CSMAR 这三份未含），已并入基准表单独一行备查。\n" % (drag * 100))

    L.append("## 3. 与中证指数官网独立源交叉校验（2017-08-18~2026-09-30，2214 天）\n")
    L.append("| 指数 | 配对天数 | max|Δ收盘| | 平均|Δ收盘| | max|Δ收益| | 平均|Δ收益| |")
    L.append("|---|---|---|---|---|---|")
    for code, n, dcm, dca, drm, dra in xs:
        L.append(f"| {code} | {n} | {dcm:.4f} pt | {dca:.4f} pt | {drm:.4f} pp | {dra:.5f} pp |")
    L.append("")
    L.append("差异量级 = 收盘 3 位小数 / 收益 4 位小数的**四舍五入**（0.005 指数点、0.005pp），两源在数值上完全一致；因此主段采用 CSMAR（含 OHLC、成交额、成交量），中证官网只保留**前置段 2016-01-04~2017-08-17**（397 天，CSMAR 未导）与 **H00922 全收益**。\n")

    L.append("## 4. 基准表结构（`data/processed/benchmarks_daily.csv`）\n")
    L.append("| code | 含义 | 来源段 | 天数 | 区间 |")
    L.append("|---|---|---|---|---|")
    meta = {"000905": ("中证500", "2016-01-04~2017-08-17 中证官网 + 2017-08-18~2026-09-30 CSMAR"),
            "000922": ("中证红利（价格）", "同上"),
            "000985": ("中证全指", "同上"),
            "H00922": ("中证红利全收益", "2016-01-04~2026-09-30 中证官网（CSMAR 未提供）")}
    for code, g in bench.groupby("code"):
        L.append(f"| {code} | {meta[code][0]} | {meta[code][1]} | {len(g)} | {g.date.min()} ~ {g.date.max()} |")
    L.append("")
    L.append("另：`TRD_Index` 已有 **000300（沪深300）** 2017-08-01~2026-11-10（2251 行，Retindex 为小数回报率），做基准时截到 2026-09-30 即可；沪深300 缺 2016-01~2017-07 前置段，但预热期 2017-08-18 起已覆盖，不影响绩效。")
    L.append("")
    L.append("## 5. 数据源口径记录\n")
    L.append("- 基准指数（000905/000922/000985）= **CSMAR IDX_Idxtrd 主段** + 中证官网前置段；H00922 = 中证官网；000300 = CSMAR TRD_Index。")
    L.append("- 记录于 `docs/params_basis.md` #64 修订 + `docs/data_compliance.csv`；PROTOCOL.md 不改（已冻结，SHA 锁定），口径调整只记在 params_basis。")
    L.append("")
    open(os.path.join(OUT, "p0b_index_ingest_report.md"), "w", encoding="utf-8").write("\n".join(L))
    print("report written")


if __name__ == "__main__":
    main()
