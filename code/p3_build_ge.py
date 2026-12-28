#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P3 收尾：GE（§5.3 静态暴露）构建 —— 仅用于分组与调节，不进主排序。

GE(i,m) = 海外收入占比(i,m) × Σ_d w_{i,d} · P_d

数据与口径（均写入 docs/params_basis.md #110–#114）：
  1) 海外收入与目的地：
     - 主表：CSMAR「路径二 海外业务收入表」OFDI_OPERATEINCOME（Symbol, EndDate, StateTypeCode,
       Category, Area, VestingPeriod, EarningsProportion），保留 合并报表(1)×本期(1)，优先 营业收入(3)，无则 主营业务收入(1)；
     - 补充：CSMAR FN_Fn048（分地区分部，Fn04801=2）用于 OFDI 无海外披露的 (股票, 报告期)，仅 2017–2021；
     - 报告期只含 12-31 与 06-30；无公告日 → PIT 用法定披露截止日：年报 次年 05-01 可用、中报 当年 09-01 可用；
       月度快照 = 截至月末已可用最新报告，逐月滚动沿用（季度内恒定）。
  2) 目的地分类（classify_area）：境外口径为「境外/国外/海外/外销/出口/国际等」；按地区分部名映射到
     GPR 国别序列 GPRC_XXX（44 国，Iacoviello GPR 原始 xls 中已下载的国别列）；地区/多国名称取列出国家的等权均值；
     映射不到的国家（如新加坡/澳门等无 GPRC 列）与「海外其他/未拆分」部分按全球 GPR（GLOBAL）计并记录。
     不能拆分到具体目的地（仅「境外/国外/海外」合计行）→ proxy_level=2：用同行业(申万一级)内可拆分公司的
     目的地收入权重（按当月已可用报告聚合，至少 3 家；不足则全市场权重；再无则全按 GLOBAL）。
  3) P_d：目的地 d 的年度 GPR 均值；为避免前视，形成年 Y 的月份使用 **Y−1 年** 的年度均值。
  4) 标准化：当月合格池 × 申万一级行业内 winsor 1%/99%（沿用 p4 的 wclip：仅当尾部非退化时缩尾）→ z；行业当月有效 <5 → 缺失。
  5) 缺失：无任何海外披露 → GE 缺失；2017-08~2018-04 因 2017 年报尚未可用，GE 缺失。

输入：data/raw_csv/*OFDI_OPERATEINCOME.csv、data/raw_csv/海外收入占比__FN_Fn048.csv、
      data/public/_raw_dl/gpr_monthly.xls、data/processed/p3_pool_monthly.csv
输出：data/processed/p3_ge_monthly.csv、data/processed/p3_gpr_country_annual.csv、
      output/p3_ge_area_class.csv、output/p3_ge_coverage.csv、output/p3_ge_summary.csv
"""
import os
import re
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------- 目的地字典 ----------------
# GPR 国别列（GPRC_XXX）
GPRC = ["ARG", "AUS", "BEL", "BRA", "CAN", "CHE", "CHL", "CHN", "COL", "DEU", "DNK", "EGY", "ESP", "FIN",
        "FRA", "GBR", "HKG", "HUN", "IDN", "IND", "ISR", "ITA", "JPN", "KOR", "MEX", "MYS", "NLD", "NOR",
        "PER", "PHL", "POL", "PRT", "RUS", "SAU", "SWE", "THA", "TUN", "TUR", "TWN", "UKR", "USA", "VEN",
        "VNM", "ZAF"]

# 地区篮子（等权；GPRC 集合）
BASKET = {
    "EUR": ["DEU", "FRA", "GBR", "ITA", "ESP", "NLD", "BEL", "CHE", "SWE", "NOR", "DNK", "FIN", "POL", "PRT",
            "RUS", "UKR", "HUN", "TUR"],
    "NA": ["USA", "CAN", "MEX"],
    "SA": ["BRA", "ARG", "CHL", "COL", "PER", "VEN"],
    "ASIA": ["JPN", "KOR", "IND", "IDN", "MYS", "PHL", "THA", "VNM", "ISR", "SAU", "TUR"],
    "SEA": ["IDN", "MYS", "PHL", "THA", "VNM"],
    "EA": ["JPN", "KOR"],
    "MEAST": ["SAU", "TUR", "ISR"],
    "AFR": ["EGY", "ZAF"],
    "OCE": ["AUS"],
    "HMT": ["HKG", "TWN"],
}
# 没有 GPRC 列、以全球 GPR 替代的常见目的地（仍计入 w 与目的地识别）
PSEUDO_GLOBAL = {"MAC", "SGP", "ARE", "NZL", "PAK", "KHM", "MMR", "GHA", "ETH", "LKA", "BGD", "KAZ", "NGA",
                 "KEN", "TZA", "AGO", "MOZ", "ZMB", "ZWE", "MNG", "LAO", "NPL", "QAT", "KWT", "OMN", "BHR",
                 "JOR", "LBN", "IRQ", "IRN", "SYR", "YEM", "CUB", "ECU", "URY", "PRY", "BOL", "CRI", "PAN",
                 "GTM", "DOM", "HND", "SLV", "NIC", "JAM", "TTO", "HRV", "SRB", "SVN", "SVK", "CZE", "ROU",
                 "BGR", "GRC", "LTU", "LVA", "EST", "ISL", "IRL", "LUX", "AUT", "MLT", "CYP", "BLR", "GEO",
                 "ARM", "AZE", "UZB", "KGZ", "TJK", "TKM", "MDV", "BRN", "FJI", "PNG", "ETH", "DJI", "SDN",
                 "TUN2", "MAR", "DZA", "LBY", "SEN", "CIV", "CMR", "UGA", "RWA", "BEN", "TGO", "MLI", "BFA",
                 "NER", "TCD", "COD", "COG", "GAB", "GNQ", "NAM", "BWA", "MWI", "MDG", "MUS", "SYC", "CPV"}

COUNTRY_ALIASES = {
    "中国大陆": None,  # 占位：不作目的地
    "美国": "USA", "加拿大": "CAN", "墨西哥": "MEX", "巴西": "BRA", "阿根廷": "ARG", "智利": "CHL",
    "哥伦比亚": "COL", "秘鲁": "PER", "委内瑞拉": "VEN", "乌拉圭": "URY", "厄瓜多尔": "ECU",
    "英国": "GBR", "德国": "DEU", "法国": "FRA", "意大利": "ITA", "西班牙": "ESP", "葡萄牙": "PRT",
    "荷兰": "NLD", "比利时": "BEL", "瑞士": "CHE", "瑞典": "SWE", "挪威": "NOR", "丹麦": "DNK",
    "芬兰": "FIN", "波兰": "POL", "匈牙利": "HUN", "土耳其": "TUR", "俄罗斯": "RUS", "俄国": "RUS",
    "乌克兰": "UKR", "奥地利": "AUT", "爱尔兰": "IRL", "希腊": "GRC", "捷克": "CZE", "罗马尼亚": "ROU",
    "卢森堡": "LUX", "塞尔维亚": "SRB", "克罗地亚": "HRV", "斯洛伐克": "SVK", "斯洛文尼亚": "SVN",
    "立陶宛": "LTU", "拉脱维亚": "LVA", "爱沙尼亚": "EST", "保加利亚": "BGR", "冰岛": "ISL",
    "白俄罗斯": "BLR", "格鲁吉亚": "GEO", "亚美尼亚": "ARM", "阿塞拜疆": "AZE",
    "日本": "JPN", "韩国": "KOR", "印度": "IND", "印尼": "IDN", "印度尼西亚": "IDN", "马来西亚": "MYS",
    "菲律宾": "PHL", "泰国": "THA", "越南": "VNM", "以色列": "ISR", "沙特": "SAU", "沙特阿拉伯": "SAU",
    "阿联酋": "ARE", "迪拜": "ARE", "卡塔尔": "QAT", "科威特": "KWT", "阿曼": "OMN", "伊拉克": "IRQ",
    "伊朗": "IRN", "约旦": "JOR", "黎巴嫩": "LBN", "巴基斯坦": "PAK", "孟加拉": "BGD", "斯里兰卡": "LKA",
    "尼泊尔": "NPL", "缅甸": "MMR", "柬埔寨": "KHM", "老挝": "LAO", "蒙古": "MNG", "新加坡": "SGP",
    "文莱": "BRN", "马尔代夫": "MDV", "哈萨克斯坦": "KAZ", "乌兹别克斯坦": "UZB", "埃及": "EGY",
    "南非": "ZAF", "尼日利亚": "NGA", "肯尼亚": "KEN", "埃塞俄比亚": "ETH", "加纳": "GHA", "坦桑尼亚": "TZA",
    "摩洛哥": "MAR", "阿尔及利亚": "DZA", "突尼斯": "TUN", "澳大利亚": "AUS", "澳洲": "AUS",
    "新西兰": "NZL", "斐济": "FJI", "巴布亚新几内亚": "PNG",
    "中国香港": "HKG", "香港": "HKG", "香港地区": "HKG", "香港特区": "HKG", "香港特别行政区": "HKG",
    "中国台湾": "TWN", "台湾": "TWN", "台湾地区": "TWN",
    "中国澳门": "MAC", "澳门": "MAC", "澳门地区": "MAC",
}
# 多国/简写组合（在单国之前匹配）
COUNTRY_COMBOS = {
    "日韩": ["JPN", "KOR"], "美加": ["USA", "CAN"], "新马泰": ["SGP", "MYS", "THA"], "美澳": ["USA", "AUS"],
    "美欧": ["USA"] + BASKET["EUR"], "美日欧": ["USA", "JPN"] + BASKET["EUR"],
    "美日": ["USA", "JPN"], "美德": ["USA", "DEU"], "日欧": ["JPN"] + BASKET["EUR"],
    "港台": ["HKG", "TWN"], "台港澳": ["TWN", "HKG", "MAC"], "港澳台": ["HKG", "TWN", "MAC"],
    "港澳": ["HKG", "MAC"], "香港澳门": ["HKG", "MAC"], "香港及澳门": ["HKG", "MAC"],
}
# 地区关键词（长词优先）
REGION_ALIASES = {
    "欧洲、中东及非洲": BASKET["EUR"] + BASKET["MEAST"] + BASKET["AFR"],
    "欧洲、非洲与中东": BASKET["EUR"] + BASKET["AFR"] + BASKET["MEAST"],
    "欧洲、中东、非洲": BASKET["EUR"] + BASKET["MEAST"] + BASKET["AFR"],
    "亚非": BASKET["ASIA"] + BASKET["AFR"], "欧非": BASKET["EUR"] + BASKET["AFR"],
    "欧美": BASKET["EUR"] + BASKET["NA"], "亚太": BASKET["ASIA"] + BASKET["OCE"],
    "欧洲": BASKET["EUR"], "欧盟": BASKET["EUR"], "欧共体": BASKET["EUR"], "欧区": BASKET["EUR"],
    "北美": BASKET["NA"], "南美": BASKET["SA"], "拉美": BASKET["SA"], "拉丁美洲": BASKET["SA"], "美洲": BASKET["NA"] + BASKET["SA"],
    "东南亚": BASKET["SEA"], "东亚": BASKET["EA"], "南亚": ["IND"], "中亚": ["KAZ", "UZB"], "中东": BASKET["MEAST"],
    "非洲": BASKET["AFR"], "大洋洲": BASKET["OCE"], "澳洲": BASKET["OCE"], "亚洲": BASKET["ASIA"], "亚太地区": BASKET["ASIA"] + BASKET["OCE"],
    "远洋": BASKET["ASIA"] + BASKET["EUR"] + BASKET["NA"] + BASKET["OCE"] + BASKET["AFR"] + BASKET["SA"],
}

# 合并为「境外合计」的组合短语（含港澳台/及海外 等，表示境外整体而非仅港澳台）
AGG_COMBO = re.compile(
    r"(境外|国外|海外|外销|出口|国际|外国|大陆以外|中国大陆以外|中国大陆外|中国境外|中国以外|中国内地以外|大陆外)"
    r".{0,8}(港澳台|港澳|香港|澳门|台湾|境外|国外|海外)"
    r"|(港澳台|港澳|香港|澳门|台湾).{0,8}(境外|国外|海外|外销|出口|国际|外国|大陆以外|中国大陆以外|中国境外)")
# 境外合计/出口口径关键词（无具体目的地时）
OVERSEAS_AGG = re.compile(
    r"境外|国外|海外|外销|出口|国际|外贸|外国|中国以外|中国境外|大陆以外|大陆外|中国大陆以外|中国大陆外|中国大陆地区以外|"
    r"中国内地以外|非大中华|大中华以外|远洋运输|转厂|保税区转口|委托出口|自营出口|直接出口|间接出口|进出口|"
    r"对外交易|对外销售|出口加工")
# 国内关键词
DOMESTIC = re.compile(
    r"境内|国内|内销|中国大陆|中国内地|大陆|中国|本地|华东|华南|华北|华中|西南|西北|东北|省|市|自治区|"
    r"粤港澳大湾区|大湾区|北京|上海|天津|重庆|河北|山西|辽宁|吉林|黑龙江|江苏|浙江|安徽|福建|江西|山东|河南|"
    r"湖北|湖南|广东|广西|海南|四川|贵州|云南|陕西|甘肃|青海|宁夏|新疆|西藏|内蒙古|深圳|广州|厦门|宁波|青岛|"
    r"大连|苏州|无锡|佛山|东莞|珠海|中山|惠州|烟台|温州|绍兴|嘉兴|金华|台州|泉州|常州|南通|徐州|潍坊|唐山|"
    r"洛阳|郑州|武汉|长沙|成都|西安|合肥|福州|南昌|济南|沈阳|长春|哈尔滨|昆明|贵阳|南宁|海口|兰州|银川|西宁|"
    r"拉萨|乌鲁木齐|呼和浩特|保税区|综合保税区|自由贸易区|自贸区")
OVERSEAS_UNK = re.compile(r"其他境外|境外其他|境外：其他|境外:其他|国外其他|其他国外|其他海外|海外其他|其他洲|"
                          r"其他国家|其他国家和地区|其他国家或地区|其他国家地区|其他国家及地区|其他国家/地区|"
                          r"其他国家与地区|其他国家和地区|其他国外市场|境外及其他|境外其他地区")


def classify_area(name):
    """返回 (kind, dest_codes)；kind ∈ {'agg','dest','unk_ovr','dom','other','total'}。"""
    if name is None or (isinstance(name, float) and np.isnan(name)):
        return "other", []
    s0 = str(name).strip().replace(" ", "").replace("\u3000", "")
    if s0 in ("", "总计", "合计", "小计", "营业收入", "主营业务收入", "营业收入合计", "主营业务收入合计"):
        return "total", []
    # 冒号后只取明细项（如「境外其中：欧洲」「香港澳门台湾其中：其他」「游戏业务：境外」）
    s = re.split(r"[：:]", s0)[-1].strip() if re.search(r"[：:]", s0) else s0
    if s in ("", "总计", "合计", "小计"):
        return "total", []
    had_ovr_prefix = bool(OVERSEAS_AGG.search(s0)) and bool(re.search(r"[：:]", s0))
    # 1) 境外合计组合（含港澳台 / 及海外 等）
    if AGG_COMBO.search(s):
        return "agg", []
    # 2) 显式目的地（国别 / 地区关键词）
    codes = []
    t = s.replace("内蒙古", "")   # 避免「蒙古」误匹配 内蒙古
    for kw in sorted(COUNTRY_COMBOS, key=len, reverse=True):
        if kw in t:
            codes += COUNTRY_COMBOS[kw]
            t = t.replace(kw, "|")
    for kw in sorted(COUNTRY_ALIASES, key=len, reverse=True):
        code = COUNTRY_ALIASES[kw]
        if code and kw in t:
            codes.append(code)
            t = t.replace(kw, "|")
    for kw in sorted(REGION_ALIASES, key=len, reverse=True):
        if kw in t:
            codes += REGION_ALIASES[kw]
            t = t.replace(kw, "|")
    # 「亚洲（不含中国）」等：地区词已匹配；去掉括号内容后剩余是否仍为纯地区
    if codes:
        # 若含境外合计词且没有其他具体目的地（如「境外北美」同时含 境外+北美 → 取北美 dest 是对的）
        return "dest", sorted(set(codes))
    # 3) 境外合计
    if OVERSEAS_AGG.search(s):
        # 「境外/国外 的 其他」类 → 未拆分境外
        if s in ("其他", "其它") or re.search(r"其他", s):
            return "unk_ovr", []
        return "agg", []
    # 4) 冒号前为境外合计、冒号后为「其他」→ 未拆分境外
    if had_ovr_prefix and s in ("其他", "其它"):
        return "unk_ovr", []
    # 5) 国内
    if DOMESTIC.search(s):
        return "dom", []
    if OVERSEAS_UNK.search(s0):
        return "unk_ovr", []
    if re.search(r"其他", s) and re.search(r"境外|国外|海外|出口|外销|国际|洲", s):
        return "unk_ovr", []
    return "other", []


def wclip(s):
    s = s.astype(float)
    p01, p50, p99 = s.quantile(0.01), s.quantile(0.5), s.quantile(0.99)
    lo = p01 if p01 < p50 else -np.inf
    hi = p99 if p99 > p50 else np.inf
    return s.clip(lo, hi)


def stdz(df, col, grp=("formation", "sw_l1"), minn=5):
    out = pd.Series(np.nan, index=df.index)
    for _, g in df.groupby(list(grp)):
        idx = g.index
        s = df.loc[idx, col]
        m = s.notna()
        if m.sum() < minn:
            continue
        w = wclip(s[m])
        mu, sd = w.mean(), w.std(ddof=1)
        if sd and sd > 1e-12:
            out.loc[idx[m]] = ((w - mu) / sd).values
        else:
            out.loc[idx[m]] = 0.0
    return out


def avail_date(accper):
    """PIT 可用日：年报 次年 05-01，中报 当年 09-01（法定披露截止日）。"""
    d = pd.Timestamp(accper)
    if d.month == 12:
        return pd.Timestamp(year=d.year + 1, month=5, day=1)
    if d.month == 6:
        return pd.Timestamp(year=d.year, month=9, day=1)
    # 其他报告期（若有）：季报按次季首月+1 的保守规则
    if d.month == 3:
        return pd.Timestamp(year=d.year, month=5, day=1)
    if d.month == 9:
        return pd.Timestamp(year=d.year + 1, month=1, day=1)
    return d + pd.DateOffset(months=3)


def build_annual_gpr():
    p = os.path.join(ROOT, "data", "public", "_raw_dl", "gpr_monthly.xls")
    head = pd.read_excel(p, nrows=0)
    cols = [c for c in head.columns if str(c).startswith("GPRC_")]
    x = pd.read_excel(p, usecols=["month", "GPR"] + cols)
    x["month"] = pd.to_datetime(x["month"])
    x["year"] = x["month"].dt.year
    g = x.groupby("year")[["GPR"] + cols].mean()
    g = g.rename(columns={"GPR": "GLOBAL"})
    g = g.dropna(how="all")
    # GPRC 国别列原始量纲不一致（USA ~2.4 vs CHN ~0.4）→ 各国以 2000–2025 月均值归一为 100 基期；
    # 仅换算量纲、不改各国序列的相对时序（见 params_basis #112）
    base = g.loc[(g.index >= 2000) & (g.index <= 2025), cols].mean()
    g[cols] = g[cols].div(base).mul(100.0)
    g.index.name = "year"
    g = g.reset_index()
    g.to_csv(os.path.join(ROOT, "data", "processed", "p3_gpr_country_annual.csv"), index=False, encoding="utf-8-sig")
    return g.set_index("year")


def load_long():
    # ---- OFDI ----
    o = pd.read_csv(os.path.join(ROOT, "data", "raw_csv", "路径二 海外业务收入表203359342__OFDI_OPERATEINCOME.csv"),
                    encoding="utf-8-sig", dtype={"Symbol": str},
                    usecols=["Symbol", "EndDate", "StateTypeCode", "Category", "Area", "VestingPeriod",
                             "Earnings", "EarningsProportion"])
    o = o.rename(columns={"Symbol": "Stkcd", "EndDate": "Accper", "Area": "area", "EarningsProportion": "pct"})
    o = o[(o.StateTypeCode == 1) & (o.VestingPeriod == 1) & o.Category.isin([3, 1])].copy()
    o["cat_pref"] = (o.Category == 3).astype(int)
    # 同一 (Stkcd, Accper) 优先 营业收入(3)；若无则用 主营业务收入(1)
    has3 = set(map(tuple, o.loc[o.Category == 3, ["Stkcd", "Accper"]].drop_duplicates().values))
    keep = o.Category.eq(3) | ~o.set_index(["Stkcd", "Accper"]).index.isin(pd.MultiIndex.from_tuples(list(has3)))
    o = o[keep.values].copy()
    o["src"] = "OFDI"

    # ---- FN_Fn048 补充 ----
    f = pd.read_csv(os.path.join(ROOT, "data", "raw_csv", "海外收入占比__FN_Fn048.csv"), encoding="utf-8-sig",
                    dtype={"Stkcd": str},
                    usecols=["Stkcd", "Accper", "Typrep", "Sgnyea", "fn04814", "Fn04801", "Fn04802", "Fn04805"])
    f = f.rename(columns={"Fn04802": "area", "Fn04805": "pct"})
    f = f[(f.Typrep == 1) & (f.Sgnyea == 1) & (f.Fn04801 == 2) & f.fn04814.isin([3, 1])].copy()
    has3f = set(map(tuple, f.loc[f.fn04814 == 3, ["Stkcd", "Accper"]].drop_duplicates().values))
    keepf = f.fn04814.eq(3) | ~f.set_index(["Stkcd", "Accper"]).index.isin(pd.MultiIndex.from_tuples(list(has3f)))
    f = f[keepf.values].copy()
    f["src"] = "FN048"
    cols = ["Stkcd", "Accper", "area", "pct", "src"]
    L = pd.concat([o[cols], f[cols]], ignore_index=True)
    L["area"] = L["area"].astype(str).str.strip()
    L = L[~L["area"].isin(["总计", "合计", "小计"])]
    L["pct"] = pd.to_numeric(L["pct"], errors="coerce")
    L = L.dropna(subset=["pct"])
    L["pct"] = L["pct"].clip(lower=0.0)          # 极小比例负值（负收入）→ 0
    L["share"] = L["pct"] / 100.0
    return L


def aggregate_periods(L):
    """按 (src, Stkcd, Accper) 分类汇总 → 期间级海外收入占比与目的地权重。"""
    uniq = L["area"].unique()
    cls = {a: classify_area(a) for a in uniq}
    L["kind"] = L["area"].map(lambda a: cls[a][0])
    L["codes"] = L["area"].map(lambda a: cls[a][1])
    print("[classify] unique areas", len(uniq), "| kinds:", pd.Series([cls[a][0] for a in uniq]).value_counts().to_dict())

    rows = []
    for (src, code, acc), g in L.groupby(["src", "Stkcd", "Accper"], sort=False):
        agg = g.loc[g.kind == "agg", "share"].sum()
        unk = g.loc[g.kind == "unk_ovr", "share"].sum()
        d = g[g.kind == "dest"]
        w = {}
        for sh, cs in zip(d["share"].values, d["codes"].values):
            if not cs:
                continue
            each = sh / len(cs)
            for c in cs:
                w[c] = w.get(c, 0.0) + each
        dsum = float(sum(w.values()))
        rows.append(dict(src=src, Stkcd=code, Accper=acc, agg=float(agg), unk=float(unk), dest_sum=dsum, w=w))
    R = pd.DataFrame(rows)
    return R, cls


def finalize_period(R, min_owners=3):
    """期间级决策：own breakdown / proxy(industry) / missing + 海外占比与权重。"""
    out = []
    for _, r in R.iterrows():
        agg, unk, dsum, w = r["agg"], r["unk"], r["dest_sum"], r["w"]
        if dsum > 0 and (agg <= 0 or dsum >= 0.5 * agg):
            # 自有目的地拆分可用
            unknown = max(agg - dsum, unk, 0.0) if agg > 0 else max(unk, 0.0)
            total = dsum + unknown
            if total <= 0:
                continue
            wt = {k: v / total for k, v in w.items()}
            if unknown > 0:
                wt["GLOBAL"] = unknown / total
            overseas = agg if agg > 0 else total
            out.append(dict(src=r["src"], Stkcd=r["Stkcd"], Accper=r["Accper"], overseas_share=min(overseas, 1.0),
                            proxy_level=1, n_dest=len(w), w=wt))
        elif agg > 0 or unk > 0:
            overseas = agg if agg > 0 else unk
            out.append(dict(src=r["src"], Stkcd=r["Stkcd"], Accper=r["Accper"], overseas_share=min(overseas, 1.0),
                            proxy_level=2, n_dest=0, w={}))
    P = pd.DataFrame(out)
    return P


def main():
    ann = build_annual_gpr()
    L = load_long()
    print("[long] rows", len(L), "| stock-periods", L.groupby(["Stkcd", "Accper"]).ngroups)
    R, cls = aggregate_periods(L)

    # 导出分类审计表
    ac = (L.assign(kind=L["area"].map(lambda a: cls[a][0]), codes=L["area"].map(lambda a: "|".join(cls[a][1])))
          .groupby(["area", "kind", "codes"]).size().reset_index(name="n").sort_values("n", ascending=False))
    ac.to_csv(os.path.join(ROOT, "output", "p3_ge_area_class.csv"), index=False, encoding="utf-8-sig")

    # OFDI 优先：同一 (Stkcd, Accper) 若 OFDI 有境外信息（agg/dest/unk 任一 >0）则用 OFDI；否则用 FN048
    R2 = R.copy()
    R2["has_ovr"] = (R2["agg"] > 0) | (R2["dest_sum"] > 0) | (R2["unk"] > 0)
    key = ["Stkcd", "Accper"]
    ofdi_has = R2[R2.src == "OFDI"].groupby(key)["has_ovr"].any().rename("ofdi_has")
    R2 = R2.merge(ofdi_has, on=key, how="left")
    R2["ofdi_has"] = R2["ofdi_has"].fillna(False)
    use = R2[(R2.src == "OFDI") | (~R2["ofdi_has"])]
    print("[src] periods OFDI", int((use.src == "OFDI").sum()), "FN", int((use.src == "FN048").sum()))

    P = finalize_period(use)
    print("[period] with overseas info", len(P), "| level1", int((P.proxy_level == 1).sum()),
          "| level2", int((P.proxy_level == 2).sum()))
    P["avail"] = P["Accper"].map(avail_date)
    P["year"] = pd.to_datetime(P["Accper"]).dt.year
    P["src_use"] = P["src"]

    # ---- 映射到形成月（仅合格池股票） ----
    pool = pd.read_csv(os.path.join(ROOT, "data", "processed", "p3_pool_monthly.csv"),
                       usecols=["formation", "Stkcd", "in_pool", "sw_l1", "c0207"], dtype={"Stkcd": str, "formation": str})
    pool = pool[pool.in_pool].copy()
    forms = sorted(pool["formation"].unique())
    P = P.sort_values(["Stkcd", "avail"])
    by_stk = {k: (g["avail"].values.astype("datetime64[ns]"), g) for k, g in P.groupby("Stkcd", sort=False)}

    out_rows = []
    cov_rows = []
    for f in forms:
        fts = pd.Timestamp(f)
        q = pool[pool.formation == f].copy()
        fy = fts.year
        gy = fy - 1
        if gy not in ann.index:
            gy = ann.index.min()
        p_row = ann.loc[gy]
        recs = []
        for code, sw in zip(q["Stkcd"].values, q["sw_l1"].values):
            rec = by_stk.get(code)
            if rec is None:
                continue
            av, g = rec
            j = np.searchsorted(av, np.datetime64(fts), side="right") - 1
            if j < 0:
                continue
            r = g.iloc[j]
            recs.append((code, sw, r["Accper"], r["avail"], float(r["overseas_share"]), int(r["proxy_level"]),
                         int(r["n_dest"]), r["w"], r["src_use"]))
        if not recs:
            cov_rows.append(dict(formation=f, n_pool=len(q), n_ge=0, n_l1=0, n_l2=0))
            continue
        # 行业目的地权重（当月已可用、proxy_level=1 的公司；按海外收入×目的地权重 聚合）
        ind_w = {}
        mkt_w = {}
        for code, sw, acc, av, sh, lev, nd, w, src in recs:
            if lev != 1 or not w:
                continue
            for k, v in w.items():
                if k == "GLOBAL":
                    continue
                mkt_w[k] = mkt_w.get(k, 0.0) + sh * v
                ind_w.setdefault(sw, {})
                ind_w[sw][k] = ind_w[sw].get(k, 0.0) + sh * v
        ind_n = {}
        for code, sw, acc, av, sh, lev, nd, w, src in recs:
            if lev == 1:
                ind_n[sw] = ind_n.get(sw, 0) + 1

        def normw(dd):
            tot = sum(dd.values())
            return {k: v / tot for k, v in dd.items()} if tot > 0 else {}

        mkt_norm = normw(mkt_w)
        ind_norm = {k: normw(v) for k, v in ind_w.items() if ind_n.get(k, 0) >= 3}
        for code, sw, acc, av, sh, lev, nd, w, src in recs:
            if lev == 1:
                ww = w
                mkt_used = "own"
            else:
                if sw in ind_norm:
                    ww = ind_norm[sw]
                    mkt_used = "industry"
                elif mkt_norm:
                    ww = mkt_norm
                    mkt_used = "market"
                else:
                    ww = {"GLOBAL": 1.0}
                    mkt_used = "global"
            p_w = 0.0
            wsum = 0.0
            for k, v in ww.items():
                if k == "GLOBAL":
                    pv = float(p_row["GLOBAL"])
                elif k in PSEUDO_GLOBAL or ("GPRC_" + k) not in p_row.index:
                    pv = float(p_row["GLOBAL"])
                else:
                    pv = float(p_row["GPRC_" + k]) if pd.notna(p_row["GPRC_" + k]) else float(p_row["GLOBAL"])
                p_w += v * pv
                wsum += v
            if wsum > 0:
                p_w = p_w / wsum
            ge_raw = sh * p_w
            ge_glob = sh * float(p_row["GLOBAL"])
            out_rows.append(dict(formation=f, Stkcd=code, sw_l1=sw, report_accper=acc, report_avail=av,
                                 src=src, overseas_share=sh, proxy_level=lev, n_dest=nd, w_src=mkt_used,
                                 p_weighted=p_w, p_global=float(p_row["GLOBAL"]), ge_raw=ge_raw, ge_global=ge_glob))
        cov_rows.append(dict(formation=f, n_pool=len(q), n_ge=len(recs),
                             n_l1=sum(1 for x in recs if x[5] == 1), n_l2=sum(1 for x in recs if x[5] == 2)))
    G = pd.DataFrame(out_rows)
    G["formation"] = G["formation"].astype(str)
    G["z_ge"] = np.nan
    idx = G.index[G.ge_raw.notna()]
    sub = G.loc[idx].copy()
    sub["z_ge"] = stdz(sub, "ge_raw", grp=("formation", "sw_l1"), minn=5)
    G.loc[sub.index, "z_ge"] = sub["z_ge"].values
    G = G.sort_values(["formation", "Stkcd"])
    G.to_csv(os.path.join(ROOT, "data", "processed", "p3_ge_monthly.csv"), index=False, encoding="utf-8-sig")

    cov = pd.DataFrame(cov_rows)
    cov["coverage"] = cov["n_ge"] / cov["n_pool"]
    cov["formation_year"] = cov["formation"].str[:4]
    cov.to_csv(os.path.join(ROOT, "output", "p3_ge_coverage.csv"), index=False, encoding="utf-8-sig")
    by_y = cov.groupby("formation_year").agg(n_pool=("n_pool", "mean"), n_ge=("n_ge", "mean"), coverage=("coverage", "mean"),
                                              share_l1=("n_l1", lambda x: 0.0)).reset_index()
    print("\n[coverage by formation year]\n", cov.groupby("formation_year")[["n_pool", "n_ge", "coverage"]].mean().round(3).to_string())

    # 汇总（GE 样本内描述）
    v = G[G.ge_raw.notna() & G.z_ge.notna() & (G.formation >= "2018-01-01")]
    summ = pd.DataFrame([dict(
        n_rows=len(G), n_ge=int(G.ge_raw.notna().sum()), n_z=int(G.z_ge.notna().sum()),
        months_ge=int(G.loc[G.ge_raw.notna(), "formation"].nunique()),
        months_z=int(G.loc[G.z_ge.notna(), "formation"].nunique()),
        months_ge_2018=int(v.formation.nunique()),
        level1_share=float((G.proxy_level == 1).mean()), level2_share=float((G.proxy_level == 2).mean()),
        w_src_industry=float((G.w_src == "industry").mean()), w_src_market=float((G.w_src == "market").mean()),
        w_src_global=float((G.w_src == "global").mean()),
        ge_raw_mean=float(v.ge_raw.mean()), ge_raw_p50=float(v.ge_raw.median()),
        ge_raw_p01=float(v.ge_raw.quantile(0.01)), ge_raw_p99=float(v.ge_raw.quantile(0.99)),
        os_mean=float(v.overseas_share.mean()), os_p50=float(v.overseas_share.median()),
        corr_z_os=float(v.z_ge.corr(v.overseas_share)), corr_z_ge=float(v.z_ge.corr(v.ge_raw)),
        corr_ge_glob=float(v.ge_raw.corr(v.ge_global)),
    )])
    summ.round(4).to_csv(os.path.join(ROOT, "output", "p3_ge_summary.csv"), index=False, encoding="utf-8-sig")
    print("\n[summary]\n", summ.round(3).T.to_string())
    print("DONE p3_build_ge")


if __name__ == "__main__":
    main()
