# -*- coding: utf-8 -*-
"""
P3 / UFLPA 实体清单解析：DHS 公开页 https://www.dhs.gov/uflpa-entity-list
输入：data/public/_fr_tmp/uflpa_dhs.html（已下载）
输出：data/processed/p3_uflpa_entities.csv
    section, table_idx, row_idx, name_raw, name_main, aliases, scope_note, effective_date

说明：
- 页面按 UFLPA §2(d)(2)(B) 分节：table0=(i) 新疆政府/兵团相关；table1=(ii) 与新疆政府合作招募/运送强迫劳动；table2=(v) 从新疆采购原料的设施/实体。
- "effective_date" 为 DHS 公告的新增生效日；同一实体可能在不同节或不同日期重复出现。
- name_main 去掉 "(also known as ...)"/"(including ... aliases ...)" 等括号说明；scope_note 记录 "and subsidiaries"/"and its subordinate and affiliated entities" 等范围语。
"""
import re
import os
import html as H
import csv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "public", "_fr_tmp", "uflpa_dhs.html")
OUT = os.path.join(ROOT, "data", "processed", "p3_uflpa_entities.csv")


def cell(td):
    t = re.sub(r"<br\s*/?>", " ", td)
    t = re.sub(r"<[^>]+>", " ", t)
    t = H.unescape(t).replace("\u00a0", " ")
    return re.sub(r"\s+", " ", t).strip()


def split_name(raw):
    """拆出主名、别名（括号内）、范围语（括号外尾部）"""
    aliases = []
    # 括号内说明（可多个）
    for m in re.finditer(r"\(([^()]*(?:\([^()]*\)[^()]*)*)\)", raw):
        inner = m.group(1).strip()
        if re.search(r"also known as|including|formerly known as|alias", inner, re.I):
            aliases.append(inner)
    main = re.sub(r"\([^()]*(?:\([^()]*\)[^()]*)*\)", " ", raw)
    main = re.sub(r"\s+", " ", main).strip(" ,;")
    scope = ""
    m = re.search(r"\b(and (?:its )?subordinate[s]? and affiliated entities|and subsidiaries|and its subsidiaries|and subsidiary entities)\s*$", main, re.I)
    if m:
        scope = m.group(1)
        main = main[: m.start()].strip(" ,;")
    return main, " | ".join(aliases), scope


def main():
    s = open(SRC, encoding="utf-8", errors="ignore").read()
    tabs = re.findall(r"<table.*?</table>", s, re.S)
    secs = [("2(d)(2)(B)(i)", 0), ("2(d)(2)(B)(ii)", 1), ("2(d)(2)(B)(v)", 2)]
    rows_out = []
    for sec, ti in secs:
        if ti >= len(tabs):
            continue
        trs = re.findall(r"<tr[^>]*>(.*?)</tr>", tabs[ti], re.S)
        for ri, tr in enumerate(trs):
            tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            if len(tds) < 2:
                continue
            raw = cell(tds[0])
            dt = cell(tds[1])
            if not raw:
                continue
            nm, al, sc = split_name(raw)
            rows_out.append({
                "section": sec, "table_idx": ti, "row_idx": ri,
                "name_raw": raw, "name_main": nm, "aliases": al, "scope_note": sc,
                "effective_date": dt,
            })
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows_out[0].keys()))
        w.writeheader()
        w.writerows(rows_out)
    print("rows", len(rows_out))
    # 日期分布
    from collections import Counter
    c = Counter(r["effective_date"] for r in rows_out)
    for k, v in sorted(c.items(), key=lambda x: -x[1]):
        print(k, v)
    # 去重实体名（主名）
    uniq = {}
    for r in rows_out:
        uniq.setdefault(r["name_main"], set()).add(r["effective_date"])
    print("unique main names", len(uniq))
    print("chk 2026-08-03 unique:", len({r['name_main'] for r in rows_out if r['effective_date'] == 'August 3, 2026'}))


if __name__ == "__main__":
    main()
