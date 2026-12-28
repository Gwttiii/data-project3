"""P2 CSMAR 导出文件结构与 PIT 校验（审计脚本）

扫描 data/raw/（含子目录）下所有数据文件，自动识别类型、探测编码、检查字段、
覆盖区间、重复键，并对财务表做 PIT 三道防线的静态检查，输出：
  output/p2_csmar_audit.md
  output/p2_csmar_audit_summary.csv

用法：python code/p2_audit_csmar.py
文件不存在时不报错，只写出"未发现导出文件"的提示，便于先跑其他步骤。
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "output"

# (类型, 判断关键词(文件名), 必需字段组(每组任一命中即可), 日期列候选, 主键候选)
SPECS = [
    ("daily_price", ["daily", "price", "行情", "日个股", "trd_dalyr"],
     [[r"^stkcd$", r"证券代码"], [r"^trddt$", r"交易日期", r"^dt$"], [r"dretwd", r"日个股回报率"]],
     [r"^trddt$", r"交易日期"], [r"^stkcd$", r"^trddt$"]),
    ("market_return", ["market", "市场回报"],
     [[r"^trddt$", r"交易日期"], [r"^rm$", r"市场回报", r"^rm_"]],
     [r"^trddt$", r"交易日期"], [r"^trddt$"]),
    ("index_daily", ["index", "指数", "idx"],
     [[r"indexcd", r"指数代码"], [r"^trddt$", r"交易日期"], [r"clsidx", r"^close", r"收盘"]],
     [r"^trddt$", r"交易日期"], [r"indexcd", r"指数代码"]),
    ("index_constituents", ["constituent", "成分", "adjust"],
     [[r"indexcd", r"指数代码"], [r"constkcd", r"成分"], [r"effdt", r"纳入", r"生效"]],
     [r"effdt", r"生效日"], [r"indexcd", r"constkcd"]),
    ("valuation", ["valuation", "估值", "value"],
     [[r"^stkcd$", r"证券代码"], [r"^trddt$", r"交易日期"], [r"pettm", r"^pe", r"市盈率"]],
     [r"^trddt$", r"交易日期"], [r"^stkcd$", r"^trddt$"]),
    ("financial", ["financial", "财务", "报表", "income", "balance", "cashflow", "fi_"],
     [[r"^stkcd$", r"证券代码"], [r"accper", r"报告期", r"统计截止"], [r"declaredate", r"annodate", r"公告日", r"^annd"]],
     [r"accper", r"报告期", r"统计截止"], [r"^stkcd$", r"accper", r"报告期"]),
    ("overseas_revenue", ["overseas", "境外", "分地区", "地区", "region"],
     [[r"^stkcd$", r"证券代码"], [r"境外", r"海外", r"国外", r"分地区"]],
     [r"accper", r"报告期"], [r"^stkcd$"]),
    ("industry", ["industry", "行业"],
     [[r"^stkcd$", r"证券代码"], [r"行业代码", r"行业名称", r"indcd", r"industry"]],
     [r"生效", r"统计", r"begindt"], [r"^stkcd$", r"行业"]),
    ("listing_status", ["listing", "st", "上市", "警示", "退市", "listdt"],
     [[r"^stkcd$", r"证券代码"], [r"listdt", r"上市日", r"st", r"警示"]],
     [r"listdt", r"上市日", r"起始"], [r"^stkcd$"]),
]


def read_any(p: Path) -> tuple[pd.DataFrame, str]:
    enc_used = ""
    if p.suffix.lower() == ".csv":
        for enc in ["utf-8-sig", "gb18030", "utf-16"]:
            try:
                df = pd.read_csv(p, encoding=enc, low_memory=False, nrows=0)
                df = pd.read_csv(p, encoding=enc, low_memory=False)
                enc_used = enc
                break
            except Exception:
                continue
        else:
            raise ValueError("无法识别编码")
    elif p.suffix.lower() == ".dta":
        df = pd.read_stata(p, convert_categoricals=False)
    elif p.suffix.lower() in [".xlsx", ".xls"]:
        df = pd.read_excel(p)
        enc_used = "excel"
    else:
        raise ValueError("不支持的格式")
    df.columns = [str(c).strip() for c in df.columns]
    return df, enc_used


def has(cols: list[str], patterns: list[str]) -> list[str]:
    out = []
    for p in patterns:
        rx = re.compile(p, flags=re.I)
        out += [c for c in cols if rx.search(c)]
    return list(dict.fromkeys(out))


def score_type(fname: str, cols: list[str]) -> str:
    low = fname.lower()
    best, best_s = "unknown", 0
    for typ, kws, need, _, _ in SPECS:
        s = 0
        for kw in kws:
            if re.search(re.escape(kw), low, flags=re.I):
                s += 2
        for grp in need:
            if has(cols, grp):
                s += 1
        if s > best_s:
            best, best_s = typ, s
    return best if best_s >= 3 else "unknown"


def audit_one(p: Path) -> dict:
    rec = {"file": str(p.relative_to(ROOT)), "size_mb": round(p.stat().st_size / 1e6, 2)}
    try:
        df, enc = read_any(p)
    except Exception as e:  # noqa: BLE001
        rec.update({"type": "unreadable", "error": f"{type(e).__name__}: {e}"})
        return rec
    cols = list(df.columns)
    typ = score_type(p.name, cols)
    spec = next((s for s in SPECS if s[0] == typ), None)
    rec.update({"type": typ, "encoding": enc, "rows": len(df), "cols": len(cols), "header": " | ".join(cols[:18]) + (" | …" if len(cols) > 18 else "")})
    if spec:
        typ_, _, need, datec, keyc = spec
        miss = []
        for grp in need:
            if not has(cols, grp):
                miss.append("/".join(g.replace("^", "").replace("$", "") for g in grp))
        rec["missing_required_groups"] = "; ".join(miss)
        dc = has(cols, datec)
        if dc:
            s = pd.to_datetime(df[dc[0]], errors="coerce")
            rec["date_col"] = dc[0]
            rec["date_min"] = s.min().strftime("%Y-%m-%d") if s.notna().any() else ""
            rec["date_max"] = s.max().strftime("%Y-%m-%d") if s.notna().any() else ""
            rec["bad_dates"] = int(s.isna().sum())
        kc = has(cols, keyc)
        if kc:
            k = df[kc].astype(str).agg("|".join, axis=1)
            rec["key_cols"] = "+".join(kc)
            rec["dup_keys"] = int(k.duplicated().sum())
        if typ_ == "financial":
            dcol = has(cols, [r"declaredate", r"annodate", r"公告日", r"^annd"])
            acol = has(cols, [r"accper", r"报告期", r"统计截止"])
            if dcol and acol:
                dd = pd.to_datetime(df[dcol[0]], errors="coerce")
                ad = pd.to_datetime(df[acol[0]], errors="coerce")
                rec["declare_missing"] = int(dd.isna().sum())
                rec["declare_before_accper"] = int((dd < ad).sum())
                gap = (dd - ad).dt.days
                rec["declare_gap_over_548d"] = int((gap > 548).sum())
                rec["declare_gap_median_days"] = float(gap.median()) if gap.notna().any() else None
        if typ_ == "daily_price":
            for c in has(cols, [r"trdsta", r"交易状态"]):
                vc = df[c].astype(str).value_counts().head(8).to_dict()
                rec["trdsta_values"] = "; ".join(f"{k}:{v}" for k, v in vc.items())
                break
            for c in has(cols, [r"dretwd"]):
                r = pd.to_numeric(df[c], errors="coerce")
                rec["dretwd_nan_pct"] = round(100 * float(r.isna().mean()), 2)
                rec["dretwd_samples"] = int(r.notna().sum())
                break
    return rec


def main() -> None:
    OUT.mkdir(exist_ok=True)
    files = [p for p in sorted(RAW.rglob("*")) if p.is_file() and p.suffix.lower() in [".csv", ".dta", ".xlsx", ".xls"] and not p.name.startswith("~$") and p.name.lower() not in ["_units.csv"]]
    lines = ["# P2 CSMAR 数据入库审计报告（自动生成）", "", f"- 生成时刻：{datetime.now():%Y-%m-%d %H:%M:%S}（UTC+8）",
             f"- 扫描目录：`data/raw/`，发现 {len(files)} 个数据文件", ""]
    if not files:
        lines += ["## 结果", "", "**未发现任何导出文件**。请按 `docs/data_intake_spec.md` §A/§C 导出并放入 `data/raw/` 后重跑本脚本。", "",
                  "（本报告由 `code/p2_audit_csmar.py` 自动生成；P2 的 PIT 校验须在文件到位后执行。）"]
        (OUT / "p2_csmar_audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("no files in data/raw; audit report written")
        return
    recs = [audit_one(p) for p in files]
    df = pd.DataFrame(recs)
    df.to_csv(OUT / "p2_csmar_audit_summary.csv", index=False, encoding="utf-8-sig")
    key_cols = ["file", "type", "rows", "cols", "encoding", "date_min", "date_max", "missing_required_groups", "dup_keys", "key_cols"]
    cols = [c for c in key_cols if c in df.columns]
    lines += ["## 总览", "", df[cols].fillna("").to_markdown(index=False) if hasattr(df[cols], "to_markdown") else df[cols].to_string(index=False), ""]
    lines += ["## 分文件明细", ""]
    for r in recs:
        lines.append(f"### {r['file']}")
        for k, v in r.items():
            if k in ("file",):
                continue
            lines.append(f"- {k}: {v}")
        lines.append("")
    (OUT / "p2_csmar_audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(df[cols].fillna("").to_string(index=False))


if __name__ == "__main__":
    main()
