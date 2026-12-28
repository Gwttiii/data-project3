# -*- coding: utf-8 -*-
"""
P3 / 步骤 A：抓取同花顺 F10「参股控股公司」表（basic.10jqka.com.cn/<code>/company.html）

用途：为 hit 映射提供「上市公司 -> 并表子公司」的名称底册。
输出：data/public/_ths/ckg_full.json
    { code: {"report_date": "2026-08-25", "n_total": 61, "n_consol": 55,
             "rows": [[序号, 关联公司名称, 参控关系, 参控比例, 投资金额, 净利润, 是否报表合并, 主营业务], ...]}}
已存在的 code 默认跳过（增量）。
"""
import json
import os
import re
import sys
import time
import random
import csv
import html as H
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.request import Request, urlopen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "data", "public", "_ths")
OUT = os.path.join(OUT_DIR, "ckg_full.json")
os.makedirs(OUT_DIR, exist_ok=True)


def cell_text(s):
    s = re.sub(r"<br\s*/?>", " ", s)
    s = re.sub(r"<[^>]+>", "", s)
    return H.unescape(s).replace("\u3000", " ").strip()


def parse(page):
    """解析 ckg_table: caption 日期/家数 + tbody 行"""
    out = {"report_date": "", "n_total": None, "n_consol": None, "rows": []}
    m = re.search(r"最新公告日期：\s*<span[^>]*>\s*([0-9\-]+)", page)
    if m:
        out["report_date"] = m.group(1)
    m = re.search(r"参股或控股公司：<strong>(\d+)</strong>\s*家.*?合并报表的有：<strong>(\d+)</strong>", page, re.S)
    if m:
        out["n_total"] = int(m.group(1))
        out["n_consol"] = int(m.group(2))
    i = page.find('id="ckg_table"')
    if i < 0:
        return out
    j = page.find("</table>", i)
    seg = page[i:j]
    tb = re.search(r"<tbody>(.*)</tbody>", seg, re.S)
    if not tb:
        return out
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb.group(1), re.S):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
        if len(tds) < 8:
            continue
        row = [cell_text(t) for t in tds[:8]]
        out["rows"].append(row)
    return out


def fetch(code, tries=3):
    url = "https://basic.10jqka.com.cn/%s/company.html" % code
    last = None
    for k in range(tries):
        try:
            req = Request(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
                "Accept-Language": "zh-CN,zh;q=0.9",
                "Referer": "https://basic.10jqka.com.cn/",
            })
            with urlopen(req, timeout=20) as r:
                raw = r.read()
            page = raw.decode("gbk", errors="ignore")
            d = parse(page)
            if d["rows"]:
                return code, d
            last = "no rows"
        except Exception as e:  # noqa
            last = repr(e)
        time.sleep(0.8 * (k + 1) + random.random() * 0.5)
    return code, {"error": last}


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    # 代码清单：CSMAR TRD_Co 全部 A 股
    import pandas as pd
    trd = pd.read_csv(os.path.join(ROOT, "data", "raw_csv", "公司文件145739893__TRD_Co.csv"), dtype=str)
    col = "Stkcd" if "Stkcd" in trd.columns else trd.columns[0]
    codes = [c.strip() for c in trd[col].dropna().unique() if re.fullmatch(r"\d{6}", c.strip())]
    codes = sorted(set(codes))
    data = {}
    if os.path.exists(OUT):
        data = json.load(open(OUT, encoding="utf-8"))
    todo = [c for c in codes if c not in data]
    if limit:
        todo = todo[:limit]
    print("codes", len(codes), "done", len(data), "todo", len(todo), flush=True)
    t0 = time.time()
    ok = 0
    fail = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(fetch, c): c for c in todo}
        for n, f in enumerate(as_completed(futs), 1):
            c, d = f.result()
            if d.get("rows"):
                data[c] = d
                ok += 1
            else:
                fail.append((c, d.get("error")))
            if n % 100 == 0:
                json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
                print("progress %d/%d ok=%d fail=%d %.0fs" % (n, len(todo), ok, len(fail), time.time() - t0), flush=True)
    json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    print("done ok=%d fail=%d total=%d %.0fs" % (ok, len(fail), len(data), time.time() - t0), flush=True)
    if fail:
        with open(os.path.join(OUT_DIR, "_fetch_fail.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["code", "error"])
            w.writerows(fail)


if __name__ == "__main__":
    main()
