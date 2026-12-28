#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
P3-1 从 Federal Register 规则全文提取"实体清单新增批次"的涉华实体条目

输入:
  data/public/_fr_tmp/<docnum>.txt   （FR 全文 raw text，44 份，来自 FR API raw_text_url）
  data/public/_fr_tmp/docnums.json   （event_id -> [doc_number...]）
输出:
  data/processed/p3_entity_items.csv  （逐条：event_id, doc_number, dest, seq, kind, raw_text, name, aliases）
  output/p3_entity_extract_report.md / output/p3_entity_extract_checks.csv

说明:
  - 只取每份规则"additions"章节（引导句：adds ... the following ... Entity List），不含 Modifications / Revisions /
    Removals / Corrections / MEU List / Unverified List 章节（这些不是"新增实体清单批次"，不构成 hit 判定依据）。
  - 三种排版：bullet 清单（`<bullet>`）；编号清单 `(1) ... ` 含 `Subordinate Institution` 与 `--` 别名；
    行内分号清单（2023-07840 / 2023-22536）。
  - 目的地只保留 China 系（China / People's Republic of China / China, People's Republic of 等）与 Hong Kong。
"""
import os, re, json, html, glob
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = os.path.join(ROOT, "data", "public", "_fr_tmp")
OUT_CSV = os.path.join(ROOT, "data", "processed", "p3_entity_items.csv")

STOP = re.compile(
    r"^(?:[A-Z]\.\s*)?" 
    r"(Modifications? to (?:the )?Entity List|Modification to (?:the )?Entity List|"
    r"Revisions? (?:to|of) (?:the )?Entity List|Revision to (?:the )?Entity List|"
    r"Removals? (?:From|from|of) (?:the )?Entity List|Removal (?:From|from|of) (?:the )?Entity List|"
    r"Corrections? to (?:the )?Entity List|Amendment|Savings Clause|Effective (?:Date|of)|"
    r"Export(?:s)?\b[^.]{0,40}Entity List|License (?:Requirements?|Review|Exception|Exceptions)|"
    r"Conforming (?:Changes|Removal)|Procedural|Temporary|"
    r"This (?:final )?rule|These (?:changes|revisions)|As (?:described|set forth)|"
    r"The (?:ERC|Department|final rule)|For (?:the )?(?:reasons|purposes)|Pursuant|"
    r"Background\b|DATES|SUMMARY|SUPPLEMENTARY|"
    r"Addition(?:s)? to the (?:MEU|Military End-User)|Unverified List|MEU List|"
    r"[A-F]\.\s+[A-Z])")
HDR = re.compile(r"^[A-Z][A-Za-z'\.\,\- ]{1,50}$")
CHINA_DESTS = {"China", "People's Republic of China", "China, People's Republic of", "China (People's Republic of)",
               "China, People's Republic", "People's Republic of China (China)", "Hong Kong"}


def read_lines(path):
    raw = open(path, "rb").read().decode("utf-8", errors="ignore")
    raw = raw.replace("<bullet>", "\n@@B@@ ")
    t = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    return [re.sub(r"[ \t]+", " ", l).strip() for l in t.split("\n")]


def next_nonempty(lines, i):
    for j in range(i + 1, len(lines)):
        if lines[j]:
            return lines[j]
    return None


def is_header(lines, i):
    l = lines[i]
    if not HDR.match(l) or len(l) > 45 or l.endswith((".", ",", ";", ":")):
        return False
    nxt = next_nonempty(lines, i)
    if nxt is None:
        return False
    return nxt.startswith("@@B@@") or bool(re.match(r"^\(\d+\)\s", nxt)) or nxt.startswith("Subordinate Institution")


def find_phrase(lines):
    """定位 additions 引导句；排除 MEU/Unverified List 的引导句。"""
    cands = [i for i, l in enumerate(lines) if re.search(r"\badd(?:s|ed|ing)?\b.{0,80}\bfollowing\b", l, flags=re.I)]
    good = []
    for i in cands:
        ctx = " ".join([lines[i]] + [x for x in lines[i + 1:i + 4] if x])
        if re.search(r"MEU List|Unverified List|Military End-User", ctx):
            continue
        if "Entity List" not in ctx and "Entity" not in lines[i]:
            continue
        good.append(i)
    return good[-1] if good else None


def clean_name(raw):
    """从条目原文取主名（去别名/地址）。"""
    s = raw.strip().rstrip(".;")
    s = re.split(r",?\s*a\.k\.a\b|,?\s*also known as\b|,?\s*including\b", s, maxsplit=1, flags=re.I)[0]
    # 地址起点切断
    s = re.split(r",\s*(?:Room|Rm\.?|Floor|Fl\.?|Suite|Ste\.?|Unit|Building|Bldg|No\.|P\.?O\.|Street|St\.|Road|Rd\.|"
                 r"Avenue|Ave\.?|District|Tower|Plaza|Block|Blk|Zone|Park|Industrial|Hi-?Tech|New Town|Technology Park|"
                 r"\d+\s|[\dA-Z][\w\-]*\s*(?:Road|Street|District))", s, maxsplit=1)[0]
    # 纯逗号后接"数字/省市"型地址
    parts = [p.strip() for p in s.split(",")]
    out = []
    for p in parts:
        if not p:
            continue
        if re.search(r"\d", p) and len(out) >= 1:
            break
        if re.search(r"\b(China|Province|City|District|County|Road|Street|Floor|Room|Building|Tower|Plaza|Ave|Blvd|Lane|Park)\b", p, flags=re.I) and len(out) >= 1:
            break
        out.append(p)
    s = ", ".join(out) if out else s
    return s.strip().rstrip(",;.").strip()


def parse_inline(lines, pi):
    """行内分号清单：从引导句所在行起拼到句末，按 ';' 切分，处理 'under the destination(s) of X' 分组。"""
    text = " ".join([lines[pi]] + [l for l in lines[pi + 1:pi + 60] if l])
    # 引导句冒号之后
    m = re.search(r"following[^:：]*:|following\b(.*)", text)
    body = text[m.end():] if m else text
    # 截到说明段起点
    body = re.split(r"\.\s+(?:These entities|Specifically|This (?:final )?rule|The (?:ERC|entities)|BIS\b)", body)[0]
    body = body.strip().rstrip(".")
    segs = [s.strip() for s in body.split(";") if s.strip()]
    items, buf = [], []
    for seg in segs:
        mm = re.search(r",?\s*(?:and\s+)?under the destinations? of (.+)$", seg, flags=re.I)
        if mm:
            dests = mm.group(1)
            ent = seg[:mm.start()].strip(" ,;and")
            buf.append(ent)
            for e in buf:
                for d in re.split(r"\s+and\s+|,\s*", dests):
                    d = d.strip(" .;").replace("the United Kingdom", "United Kingdom").replace("the ", "")
                    if d in ("China", "People's Republic of China", "Hong Kong"):
                        if d not in CHINA_DESTS:
                            continue
                # 目的地含 China 即记（同一实体可多目的地）
                if re.search(r"\bChina\b|Hong Kong", dests):
                    dests_clean = re.sub(r"\s+and\s+", "; ", dests.strip(" .;"))
                    items.append({"dest": dests_clean, "kind": "inline", "text": e})
                else:
                    items.append({"dest": "OTHER", "kind": "inline", "text": e})
            buf = []
        else:
            buf.append(seg)
    for e in buf:   # 尾部无目的地子句的滞留条目（保守：归 UNKNOWN）
        items.append({"dest": "UNKNOWN", "kind": "inline", "text": e})
    return items


def parse_doc(path):
    lines = read_lines(path)
    pi = find_phrase(lines)
    if pi is None:
        return None, None, []
    # 判断是否为行内清单：引导句之后前 2 个非空行不是 bullet/(1)/header
    nxt = [x for x in lines[pi + 1:pi + 14] if x]
    idxs = [i for i in range(pi + 1, min(len(lines), pi + 14)) if lines[i]]
    inline = not any(lines[i].startswith("@@B@@") or re.match(r"^\(\d+\)\s", lines[i]) or is_header(lines, i) for i in idxs)
    if inline:
        items = parse_inline(lines, pi)
        return pi, items, lines
    items = []
    dest = None
    cur = None
    pending_sub = False
    for i in range(pi + 1, len(lines)):
        l = lines[i]
        if not l:
            continue
        if is_header(lines, i):
            if cur:
                items.append(cur); cur = None
            dest = l; pending_sub = False
            continue
        if l.startswith("@@B@@"):
            if cur:
                items.append(cur)
            cur = {"dest": dest, "kind": "bullet", "text": l[5:].strip(), "aliases": []}
            pending_sub = False
            continue
        m = re.match(r"^\(\d+\)\s?(.*)", l)
        if m:
            if cur:
                items.append(cur)
            cur = {"dest": dest, "kind": "numbered", "text": m.group(1), "aliases": []}
            pending_sub = False
            continue
        if l.startswith("Subordinate Institution"):
            if cur:
                items.append(cur); cur = None
            pending_sub = True
            continue
        if l.startswith("--"):
            if cur:
                cur["aliases"].append(l.lstrip("- ").strip())
            elif items:
                items[-1]["aliases"].append(l.lstrip("- ").strip())
            continue
        if pending_sub and cur is None:
            cur = {"dest": dest, "kind": "subordinate", "text": l, "aliases": []}
            pending_sub = False
            continue
        if cur is not None:
            if STOP.match(l) and len(l) < 80:
                items.append(cur); cur = None; break
            cur["text"] += " " + l
            continue
        if STOP.match(l) and len(l) < 80:
            break
        # 其余为说明文字，跳过
    if cur:
        items.append(cur)
    return pi, items, lines


def main():
    docs = json.load(open(os.path.join(TMP, "docnums.json"), encoding="utf-8"))
    rows = []
    checks = []
    for ev, nums in docs.items():
        for dn in nums:
            p = os.path.join(TMP, dn + ".txt")
            if not os.path.exists(p):
                checks.append(dict(event_id=ev, doc=dn, status="missing_file"))
                continue
            pi, items, lines = parse_doc(p)
            if items is None:
                checks.append(dict(event_id=ev, doc=dn, status="no_phrase"))
                continue
            kept = 0
            for k, it in enumerate(items):
                dest = (it.get("dest") or "").strip()
                is_cn = bool(re.search(r"China|Hong Kong", dest)) and not dest.startswith("OTHER")
                raw = it["text"].strip()
                name = clean_name(raw)
                als = "; ".join(it.get("aliases", []))
                rows.append(dict(event_id=ev, doc_number=dn, seq=k + 1, kind=it["kind"], dest=dest,
                                 is_china=int(is_cn), name=name, aliases=als, raw_text=raw))
                kept += int(is_cn)
            checks.append(dict(event_id=ev, doc=dn, status="ok", phrase=lines[pi][:100],
                               n_items=len(items), n_china=kept,
                               n_bullet=sum(1 for x in items if x["kind"] == "bullet"),
                               n_numbered=sum(1 for x in items if x["kind"] == "numbered"),
                               n_sub=sum(1 for x in items if x["kind"] == "subordinate"),
                               n_inline=sum(1 for x in items if x["kind"] == "inline")))
            print(f"{ev} {dn} items={len(items):3d} china={kept:3d} "
                  f"kind=b{checks[-1]['n_bullet']}/n{checks[-1]['n_numbered']}/s{checks[-1]['n_sub']}/i{checks[-1]['n_inline']}")
    df = pd.DataFrame(rows)
    df.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    cd = pd.DataFrame(checks)
    cd.to_csv(os.path.join(ROOT, "output", "p3_entity_extract_checks.csv"), index=False, encoding="utf-8-sig")
    print("\nrows", len(df), "china rows", int(df.is_china.sum()) if len(df) else 0,
          "events w/ china rows", df[df.is_china == 1].event_id.nunique() if len(df) else 0)
    print(cd.to_string()[:3000])


if __name__ == "__main__":
    main()
