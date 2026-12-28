"""P2 公开宏观数据抓取与标准化（可复算）v2

按《项目三_取数表与时间口径.md》§二 #8/#9 的区间输出：
  宏观日频 2017-05-01 – 2026-09-30；GPR/EPU 日频 2017-05-01 起、月频 2017-01 起；统一截止 2026-09-30。

数据源：
  FRED: DTWEXBGS(广义美元指数), VIXCLS, DCOILWTICO(WTI), DCOILBRENTEU(Brent), DEXCHUS(USDCNY)
  Iacoviello GPR: 日度 GPRD/GPRD_ACT/GPRD_THREAT；月频 GPR/GPRT/GPRA/GPRC_CHN
  policyuncertainty.com: All_Country_Data(GEPU, China EPU)；China_Mainland_Paper_EPU(大陆版 EPU、中国 TPU)；
                         China_Policy_Uncertainty_Data(SCMP 版 EPU，1995-01~2019-04 停更)
  Caldara-Iacoviello TPU: tpu_web_latest.xlsx（月频 TPU、日频 TPUD）

输出（data/public/）：
  macro_fred_daily.csv   date, dtwexbgs, vix, wti, brent, usdcny
  gpr_daily.csv          date, gprd, gprd_act, gprd_threat, n10d
  gpr_monthly.csv        month, gpr, gprt, gpra, gprc_chn, gprhc_chn
  epu_monthly.csv        month, gepu_current, gepu_ppp, epu_china, epu_china_mainland, epu_china_scmp, tpu_china_month
  tpu_daily.csv          date, tpud_index, tpud_ma7, tpud_ma30
  fetch_manifest.csv     指纹/来源/下载时间/行数
原始文件在 data/public/_raw_dl/。
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "public" / "_raw_dl"
PUB = ROOT / "data" / "public"
OUT = ROOT / "output"
START_D = pd.Timestamp("2017-05-01")   # 日频起点（前置输入期 2017-05-01~2017-08-17）
START_M = pd.Timestamp("2017-01-01")   # 月频起点
CUT_END = pd.Timestamp("2026-09-30")

FRED = {
    "DTWEXBGS": ("fred_DTWEXBGS.csv", "dtwexbgs"),
    "VIXCLS": ("fred_VIXCLS.csv", "vix"),
    "DCOILWTICO": ("fred_DCOILWTICO.csv", "wti"),
    "DCOILBRENTEU": ("fred_DCOILBRENTEU.csv", "brent"),
    "DEXCHUS": ("fred_DEXCHUS.csv", "usdcny"),
}
URLS = {
    "DTWEXBGS": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTWEXBGS",
    "VIXCLS": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=VIXCLS",
    "DCOILWTICO": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILWTICO",
    "DCOILBRENTEU": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILBRENTEU",
    "DEXCHUS": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXCHUS",
    "gpr_daily_recent.xls": "https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.xls",
    "gpr_monthly.xls": "https://www.matteoiacoviello.com/gpr_files/data_gpr_export.xls",
    "epu_all_country.xlsx": "https://www.policyuncertainty.com/media/All_Country_Data.xlsx",
    "china_scmp_epu.xlsx": "https://www.policyuncertainty.com/media/China_Policy_Uncertainty_Data.xlsx",
    "china_mainland_epu.xlsx": "https://www.policyuncertainty.com/media/China_Mainland_Paper_EPU.xlsx",
    "tpu_web_latest.xlsx": "https://www.matteoiacoviello.com/tpu_files/tpu_web_latest.xlsx",
}
LICENSE = {
    "fred": "公开数据（Federal Reserve Bank of St. Louis, FRED）；引用并标注来源",
    "gpr": "公开数据（Iacoviello 2022, 'Measuring Geopolitical Risk', AER）；引用原文，允许研究使用",
    "epu": "公开数据（policyuncertainty.com, Baker-Bloom-Davis / Davis-Liu-Sheng 系列）；引用原文",
    "tpu": "公开数据（Caldara, Iacoviello et al., 'The Economic Effects of Trade Policy Uncertainty', JME）；引用原文",
}


def curl(url: str, dest: Path, timeout: int = 420) -> None:
    """系统 curl 下载（本机 requests 访问 FRED 读超时，curl 正常）。"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    subprocess.run(["curl", "-sS", "-L", "-m", str(timeout), "-o", str(tmp), url], check=True)
    tmp.replace(dest)


def http_get(url: str, dest: Path, timeout: int = 180) -> None:
    import requests

    r = requests.get(url, timeout=timeout, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(r.content)


def ensure_raw(force: bool = False) -> dict[str, str]:
    RAW.mkdir(parents=True, exist_ok=True)
    stamp = {}
    for key, (fn, _col) in FRED.items():
        f = RAW / fn
        if force or not f.exists() or f.stat().st_size < 1000:
            print("download", fn)
            curl(URLS[key], f, timeout=120)
        stamp[fn] = datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
    for fn in ["gpr_daily_recent.xls", "gpr_monthly.xls", "epu_all_country.xlsx", "china_scmp_epu.xlsx", "china_mainland_epu.xlsx", "tpu_web_latest.xlsx"]:
        f = RAW / fn
        if force or not f.exists() or f.stat().st_size < 5000:
            print("download", fn)
            if fn.endswith(".xlsx"):
                http_get(URLS[fn], f, timeout=180)
            else:
                curl(URLS[fn], f, timeout=420)
        stamp[fn] = datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
    return stamp


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_fred(fn: str, col: str) -> pd.DataFrame:
    d = pd.read_csv(RAW / fn)
    d.columns = ["date", col]
    d["date"] = pd.to_datetime(d["date"])
    d[col] = pd.to_numeric(d[col].replace(".", pd.NA), errors="coerce")
    return d.dropna(subset=[col])


def _win(d: pd.DataFrame, dcol: str, start: pd.Timestamp) -> pd.DataFrame:
    return d[(d[dcol] >= start) & (d[dcol] <= CUT_END)].reset_index(drop=True)


def build_macro_fred() -> pd.DataFrame:
    d = None
    for key, (fn, col) in FRED.items():
        x = load_fred(fn, col)[["date", col]]
        d = x if d is None else d.merge(x, on="date", how="outer")
    return _win(d.sort_values("date"), "date", START_D)


def build_gpr_daily() -> pd.DataFrame:
    x = pd.read_excel(RAW / "gpr_daily_recent.xls", engine="xlrd")[["date", "GPRD", "GPRD_ACT", "GPRD_THREAT", "N10D"]].copy()
    x["date"] = pd.to_datetime(x["date"])
    x = x.rename(columns={"GPRD": "gprd", "GPRD_ACT": "gprd_act", "GPRD_THREAT": "gprd_threat", "N10D": "n10d"})
    x = x.dropna(subset=["gprd"]).sort_values("date").drop_duplicates("date", keep="last")
    return _win(x, "date", START_D)


def build_gpr_monthly() -> pd.DataFrame:
    x = pd.read_excel(RAW / "gpr_monthly.xls", engine="xlrd", usecols=["month", "GPR", "GPRT", "GPRA", "GPRC_CHN", "GPRHC_CHN"])
    x["month"] = pd.to_datetime(x["month"])
    x = x.rename(columns={"GPR": "gpr", "GPRT": "gprt", "GPRA": "gpra", "GPRC_CHN": "gprc_chn", "GPRHC_CHN": "gprhc_chn"})
    x = x.dropna(subset=["gpr"]).sort_values("month")
    return _win(x, "month", START_M)


def _ym(df: pd.DataFrame, ycol: str, mcol: str) -> pd.Series:
    y = pd.to_numeric(df[ycol], errors="coerce")
    m = pd.to_numeric(df[mcol], errors="coerce")
    ok = y.notna() & m.notna()
    out = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")
    out.loc[ok] = pd.to_datetime(dict(year=y[ok].astype(int), month=m[ok].astype(int), day=1))
    return out


def build_epu() -> pd.DataFrame:
    # GEPU + 版1 China EPU（All_Country_Data）
    x = pd.read_excel(RAW / "epu_all_country.xlsx", sheet_name="EPU")
    x["month"] = _ym(x, "Year", "Month")
    x = x.dropna(subset=["month"])
    base = x[["month", "GEPU_current", "GEPU_ppp", "China"]].rename(columns={"GEPU_current": "gepu_current", "GEPU_ppp": "gepu_ppp", "China": "epu_china"})
    base = base.dropna(subset=["gepu_current", "epu_china"], how="all")

    # 大陆版 EPU（Davis-Liu-Sheng, 2000 onwards 段）
    m = pd.read_excel(RAW / "china_mainland_epu.xlsx", sheet_name="EPU 2000 onwards")
    m["month"] = _ym(m, "year", "month")
    m = m.dropna(subset=["month"])[["month", "EPU"]].rename(columns={"EPU": "epu_china_mainland"})

    # SCMP 版 EPU（Baker-Bloom-Davis，1995-01 起，文件止于 2019-04）
    s = pd.read_excel(RAW / "china_scmp_epu.xlsx", sheet_name="China EPU Index")
    s["month"] = _ym(s, "year", "month")
    s = s.dropna(subset=["month"])[["month", "China News-Based EPU"]].rename(columns={"China News-Based EPU": "epu_china_scmp"})

    # 中国 TPU（Davis-Liu-Sheng，2000 onwards）
    t = pd.read_excel(RAW / "china_mainland_epu.xlsx", sheet_name="TPU 2000 onwards")
    t["month"] = _ym(t, "year", "month")
    t = t.dropna(subset=["month"])[["month", "TPU"]].rename(columns={"TPU": "tpu_china_month"})

    out = base.merge(m, on="month", how="outer").merge(s, on="month", how="outer").merge(t, on="month", how="outer")
    out = out.sort_values("month")
    return _win(out, "month", START_M)


def build_tpu_daily() -> pd.DataFrame:
    d = pd.read_excel(RAW / "tpu_web_latest.xlsx", sheet_name="TPU_DAILY")
    d["date"] = pd.to_datetime(d["DATE"])
    d = d.rename(columns={"TPUD_index": "tpud_index", "TPUD_index_MA7": "tpud_ma7", "TPUD_index_MA30": "tpud_ma30"})
    d = d[["date", "tpud_index", "tpud_ma7", "tpud_ma30"]].dropna(subset=["tpud_index"]).sort_values("date")
    return _win(d, "date", START_D)


def main() -> None:
    stamp = ensure_raw(force="--force" in sys.argv)
    OUT.mkdir(exist_ok=True)
    tables = {
        "macro_fred_daily.csv": dict(desc="FRED 日度宏观（广义美元指数/VIX/WTI/Brent/USDCNY）", df=build_macro_fred(), dcol="date", lic="fred",
                                     src="FRED (fred.stlouisfed.org): DTWEXBGS, VIXCLS, DCOILWTICO, DCOILBRENTEU, DEXCHUS",
                                     raws=[fn for fn, _ in FRED.values()]),
        "gpr_daily.csv": dict(desc="GPR 日度（总指数/行动/威胁）", df=build_gpr_daily(), dcol="date", lic="gpr",
                              src="Iacoviello GPR (matteoiacoviello.com) data_gpr_daily_recent.xls", raws=["gpr_daily_recent.xls"]),
        "gpr_monthly.csv": dict(desc="GPR 月频（全球 + GPRC_CHN 校验）", df=build_gpr_monthly(), dcol="month", lic="gpr",
                                src="Iacoviello GPR (matteoiacoviello.com) data_gpr_export.xls", raws=["gpr_monthly.xls"]),
        "epu_monthly.csv": dict(desc="EPU/TPU 月频（GEPU、China EPU 三版、中国 TPU）", df=build_epu(), dcol="month", lic="epu",
                                src="policyuncertainty.com: All_Country_Data.xlsx; China_Mainland_Paper_EPU.xlsx; China_Policy_Uncertainty_Data.xlsx",
                                raws=["epu_all_country.xlsx", "china_mainland_epu.xlsx", "china_scmp_epu.xlsx"]),
        "tpu_daily.csv": dict(desc="TPU 日频（Caldara-Iacoviello）", df=build_tpu_daily(), dcol="date", lic="tpu",
                              src="matteoiacoviello.com/tpu_files/tpu_web_latest.xlsx (TPU_DAILY)", raws=["tpu_web_latest.xlsx"]),
    }
    man = []
    for fn, t in tables.items():
        df = t["df"]
        df.to_csv(PUB / fn, index=False, encoding="utf-8-sig")
        t["df"] = df
        man.append({"dataset": fn, "description": t["desc"], "source": t["src"], "license_note": LICENSE[t["lic"]],
                    "download_time": "; ".join(sorted({stamp[r] for r in t["raws"]})), "rows": len(df),
                    "date_min": pd.to_datetime(df[t["dcol"]]).min().strftime("%Y-%m-%d"),
                    "date_max": pd.to_datetime(df[t["dcol"]]).max().strftime("%Y-%m-%d"),
                    "sha256": sha256(PUB / fn), "raw_files": "; ".join(t["raws"])})
    man = pd.DataFrame(man)
    man.to_csv(PUB / "fetch_manifest.csv", index=False, encoding="utf-8-sig")

    # ---- 自动校验 ----
    fd = tables["macro_fred_daily.csv"]["df"].set_index("date")
    gd = tables["gpr_daily.csv"]["df"].set_index("date")
    gm = tables["gpr_monthly.csv"]["df"].set_index("month")
    ep = tables["epu_monthly.csv"]["df"].set_index("month")
    td = tables["tpu_daily.csv"]["df"].set_index("date")
    chk = []
    series = [("DTWEXBGS", fd["dtwexbgs"], "B"), ("VIX", fd["vix"], "B"), ("WTI", fd["wti"], "B"), ("BRENT", fd["brent"], "B"), ("USDCNY", fd["usdcny"], "B"),
              ("GPRD", gd["gprd"], "D"), ("GPRD_ACT", gd["gprd_act"], "D"), ("GPRD_THREAT", gd["gprd_threat"], "D"),
              ("TPUD", td["tpud_index"], "D"),
              ("GPR monthly", gm["gpr"], "MS"), ("GPRC_CHN", gm["gprc_chn"], "MS"),
              ("GEPU_current", ep["gepu_current"], "MS"), ("China EPU (all-country)", ep["epu_china"], "MS"),
              ("China EPU (mainland)", ep["epu_china_mainland"], "MS"), ("China EPU (SCMP)", ep["epu_china_scmp"], "MS"),
              ("China TPU monthly", ep["tpu_china_month"], "MS")]
    for name, s, freq in series:
        s = s.dropna()
        tail = s[s.index >= pd.Timestamp("2026-06-01")]
        chk.append({"series": name, "n": int(len(s)), "first": s.index.min().strftime("%Y-%m-%d"), "last": s.index.max().strftime("%Y-%m-%d"),
                    "missing_in_window_pct": round(100 * (1 - len(s) / len(pd.date_range(s.index.min(), s.index.max(), freq=freq))), 2),
                    "obs_since_2026_06": int(len(tail))})
    chk = pd.DataFrame(chk)
    chk.to_csv(OUT / "p2_public_data_checks.csv", index=False, encoding="utf-8-sig")

    lines = ["# P2 公开数据抓取与校验报告（自动生成）", "",
             f"- 生成时刻：{datetime.now():%Y-%m-%d %H:%M:%S}（UTC+8）",
             f"- 输出窗口：日频 {START_D:%Y-%m-%d} 起、月频 {START_M:%Y-%m-%d} 起，截至 {CUT_END:%Y-%m-%d}（依据《项目三_取数表与时间口径.md》§二 #8/#9 与统一截止日）",
             f"- 下载时刻：{'; '.join(sorted(set(stamp.values())))}", "",
             "## 覆盖与缺失", "", chk.to_markdown(index=False), "",
             "## 输出文件指纹", "", man[["dataset", "rows", "date_min", "date_max", "sha256"]].to_markdown(index=False), "",
             "## 备注",
             "- 缺失率基准：FRED/TPUD 为工作日（含中美假日缺口，属正常）；GPRD 为日历日（含周末）；月度序列为月频。",
             "- China EPU（SCMP 版）原始文件止于 2019-04，2020 年后缺失属源头停更，非抓取失败；中国 EPU 主用大陆版，SCMP 版仅供 1995–2019 稳健性。",
             "- 原始数据含更早历史（GPR 1985 起、EPU 1995 起、TPU 1960 起），按口径文本截取到 2017-05/2017-01 起；原始文件保留在 `data/public/_raw_dl/`，如需扩展窗口可直接改 `START_D`/`START_M` 重跑。",
             "- 本步骤只入库，不做任何变换（残差化、滚动、阈值在 P3 因子口径实现时进行）。"]
    (OUT / "p2_public_data_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(chk.to_string(index=False))
    print("\nmanifest:")
    print(man[["dataset", "rows", "date_min", "date_max", "sha256"]].to_string(index=False))


if __name__ == "__main__":
    main()
