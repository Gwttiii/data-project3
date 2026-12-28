#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P0 数据入库（2026-12-27 第二批 CSMAR 导出）：
data/raw_incoming/p0_20261227 下的 6 个压缩包（指数/资产负债表/综合日市场回报率/现金流量表直接法/利润表/日个股回报率）
逐文件解出的 xlsx 转为 CSV -> data/raw_csv_p0/，并生成清单 output/p0_raw_inventory.csv。

CSMAR xlsx 结构固定：第 1 行英文变量名、第 2 行中文名、第 3 行单位、第 4 行起为数据（与 P2 批一致）。
全部按字符串读入；已存在的 CSV 跳过，可重复运行。
"""
from __future__ import annotations

import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "raw_incoming" / "p0_20261227"
OUT = ROOT / "data" / "raw_csv_p0"
MANIFEST = ROOT / "output" / "p0_raw_inventory.csv"

DATE_CANDIDATES = ["Trddt", "Accper"]
CODE_CANDIDATES = ["Stkcd", "Indexcd", "Markettype"]


def find_col(cols, candidates):
    lower = {str(c).strip().lower(): c for c in cols}
    for cand in candidates:
        if cand.lower() in lower:
            return lower[cand.lower()]
    return None


def convert_one(xlsx: Path):
    t0 = time.time()
    out_csv = OUT / (xlsx.parent.name + "__" + xlsx.stem + ".csv")
    df = pd.read_excel(xlsx, sheet_name=0, header=0, dtype=str, engine="calamine")
    df.columns = [str(c).strip() for c in df.columns]
    df = df.iloc[2:].reset_index(drop=True)  # 丢掉中文名行、单位行
    df = df.dropna(axis=1, how="all")
    n_rows = len(df)
    code_col = find_col(df.columns, CODE_CANDIDATES)
    date_col = find_col(df.columns, DATE_CANDIDATES)
    stats = {
        "csv": out_csv.name, "source": xlsx.name, "export_dir": xlsx.parent.name,
        "rows": n_rows, "cols": df.shape[1],
        "code_col": code_col or "", "date_col": date_col or "",
        "n_codes": int(df[code_col].nunique()) if code_col else None,
        "min_date": "", "max_date": "", "seconds": None,
    }
    if date_col:
        s = df[date_col].astype(str).str.strip().str[:10]
        mm = s[s.str.match(r"^\d{4}-\d{2}-\d{2}$")]
        if len(mm):
            stats["min_date"] = mm.min()
            stats["max_date"] = mm.max()
    if not out_csv.exists():
        df.to_csv(out_csv, index=False, encoding="utf-8-sig")
    stats["seconds"] = round(time.time() - t0, 1)
    return stats


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = sorted([f for f in SRC.glob("*/*.xlsx") if not f.name.startswith("~$")])
    print(f"found {len(files)} xlsx files", flush=True)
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
    new = pd.DataFrame(rows)
    old = pd.DataFrame()
    if MANIFEST.exists():
        try:
            old = pd.read_csv(MANIFEST)
        except Exception:  # noqa: BLE001
            old = pd.DataFrame()
    if len(old):
        new = pd.concat([old[~old["csv"].isin(new["csv"])], new], ignore_index=True)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    new.to_csv(MANIFEST, index=False, encoding="utf-8-sig")
    print("manifest ->", MANIFEST, len(new), "rows", flush=True)


if __name__ == "__main__":
    main()
