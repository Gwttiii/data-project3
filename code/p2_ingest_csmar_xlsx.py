#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P2 数据入库（第一步）：把 data/raw_incoming/other_extracted 下的 CSMAR xlsx 导出
逐文件转为 CSV（便于后续读取），同时生成清单 manifest：行数、日期列区间、代码数。

CSMAR xlsx 导出结构固定：第 1 行英文变量名、第 2 行中文名、第 3 行单位、第 4 行起为数据。
用 python-calamine 读 xlsx（比 openpyxl 快数倍），全部按字符串读入，清洗留给后续脚本。
已存在的 CSV 会跳过，可重复运行。
"""
from __future__ import annotations

import csv
import os
import re
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "raw_incoming" / "other_extracted"
OUT = ROOT / "data" / "raw_csv"
MANIFEST = ROOT / "output" / "p2_raw_inventory.csv"

DATE_CANDIDATES = ["Trddt", "TradingDate", "Accper", "EndDate", "Enddt", "Trdmnt"]
CODE_CANDIDATES = ["Stkcd", "Symbol", "Indexcd"]


def find_col(cols, candidates):
    lower = {str(c).strip().lower(): c for c in cols}
    for cand in candidates:
        if cand.lower() in lower:
            return lower[cand.lower()]
    return None


def convert_one(xlsx: Path):
    """读取一个 xlsx（跳过 2 行中文表头），写出同名 CSV，返回统计 dict。"""
    t0 = time.time()
    out_csv = OUT / (xlsx.parent.name + "__" + xlsx.stem + ".csv")
    df = pd.read_excel(xlsx, sheet_name=0, header=0, dtype=str, engine="calamine")
    cols = [str(c).strip() for c in df.columns]
    df.columns = cols
    # 去掉中文名行、单位行
    df = df.iloc[2:].reset_index(drop=True)
    # 丢掉全空列
    df = df.dropna(axis=1, how="all")

    n_rows = len(df)
    code_col = find_col(df.columns, CODE_CANDIDATES)
    date_col = find_col(df.columns, DATE_CANDIDATES)
    stats = {
        "csv": out_csv.name, "source": xlsx.name, "export_dir": xlsx.parent.name,
        "rows": n_rows, "cols": df.shape[1],
        "code_col": code_col or "", "date_col": date_col or "",
        "n_codes": int(df[code_col].nunique()) if code_col else None,
        "min_date": "", "max_date": "",
        "seconds": None,
    }
    if date_col:
        s = df[date_col].astype(str).str.strip()
        # 处理 YYYYMM / YYYY-MM 两种月频写法
        s2 = s.str.replace(r"^(\d{4})(\d{2})$", r"\1-\2", regex=True)
        mm = s2[s2.str.match(r"^\d{4}-\d{2}(-\d{2})?$")]
        if len(mm):
            stats["min_date"] = mm.min()[:10]
            stats["max_date"] = mm.max()[:10]
    if not out_csv.exists():
        df.to_csv(out_csv, index=False, encoding="utf-8-sig")
    stats["seconds"] = round(time.time() - t0, 1)
    return stats


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = sorted(SRC.glob("*/*.xlsx"))
    # 排除版权声明等
    files = [f for f in files if not f.name.startswith("~$")]
    print(f"found {len(files)} xlsx files")
    rows = []
    for i, f in enumerate(files, 1):
        try:
            st = convert_one(f)
            rows.append(st)
            print(f"[{i}/{len(files)}] {st['export_dir']}/{st['source']} rows={st['rows']:,} "
                  f"cols={st['cols']} date={st['min_date']}~{st['max_date']} codes={st['n_codes']} "
                  f"({st['seconds']}s)", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[{i}/{len(files)}] FAIL {f}: {type(e).__name__}: {e}", flush=True)
    # 写清单
    old = pd.DataFrame()
    if MANIFEST.exists():
        try:
            old = pd.read_csv(MANIFEST)
        except Exception:  # noqa: BLE001
            old = pd.DataFrame()
    new = pd.DataFrame(rows)
    if len(old):
        new = pd.concat([old[~old["csv"].isin(new["csv"])], new], ignore_index=True)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    new.to_csv(MANIFEST, index=False, encoding="utf-8-sig")
    print("manifest ->", MANIFEST, len(new), "rows")


if __name__ == "__main__":
    main()
