# -*- coding: utf-8 -*-
"""
P3 / 冻结：对 hit 映射表生成 sha256 清单（须在读取任何收益结果之前执行）
输出：docs/p3_hit_manifest.json
用法：python code/p3_freeze_hits.py
"""
import hashlib
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = [
    ("hit_event_item", "data/processed/p3_hit_entity.csv"),
    ("hit_event_stock", "data/processed/p3_hit_event_stock.csv"),
    ("entity_items", "data/processed/p3_entity_items.csv"),
    ("uflpa_entities", "data/processed/p3_uflpa_entities.csv"),
    ("cand_pairs", "output/p3_cand_pairs.csv"),
]


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def verify():
    """只校验、不改写：比对当前文件与已冻结 manifest 的 sha256。"""
    man = json.load(open(os.path.join(ROOT, "docs", "p3_hit_manifest.json"), encoding="utf-8"))
    ok = True
    for k, v in man["files"].items():
        p = os.path.join(ROOT, v["path"])
        cur = sha256(p) if os.path.exists(p) else None
        same = cur == v.get("sha256")
        ok &= same
        print(f"{'PASS' if same else 'FAIL'}  {k}  {v['path']}  cur={cur}")
    print("ALL PASS" if ok else "HASH MISMATCH")
    return 0 if ok else 1


def main():
    if "--verify" in sys.argv:
        raise SystemExit(verify())
    man = {"frozen_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "note": "P3 hit 映射冻结清单；生成于查看任何收益结果之前", "files": {}}
    for k, rel in FILES:
        p = os.path.join(ROOT, rel)
        if os.path.exists(p):
            man["files"][k] = {"path": rel, "sha256": sha256(p), "bytes": os.path.getsize(p)}
        else:
            man["files"][k] = {"path": rel, "missing": True}
    out = os.path.join(ROOT, "docs", "p3_hit_manifest.json")
    json.dump(man, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(man, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
