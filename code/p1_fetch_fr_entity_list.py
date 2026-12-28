"""P1 辅助取数：从 Federal Register API 拉取 BIS 涉及 China 的 Entity List 规则，供事件日历核对。
只读公开 API，不涉及任何受限数据。"""
import json, time, requests, pandas as pd

BASE = "https://www.federalregister.gov/api/v1/documents.json"
FIELDS = ["title","publication_date","effective_on","abstract","html_url","document_number","type","citation"]
rows, page = [], 1
while True:
    params = {
        "per_page": 100, "page": page, "order": "oldest",
        "conditions[agencies][]": "industry-and-security-bureau",
        "conditions[term]": '"Entity List" China',
        "conditions[publication_date][gte]": "2017-08-01",
        "conditions[publication_date][lte]": "2026-09-30",
        "fields[]": FIELDS, "format": "json",
    }
    r = requests.get(BASE, params=params, timeout=60)
    r.raise_for_status()
    js = r.json()
    rows += js["results"]
    print("page", page, "got", len(js["results"]), "total", js["count"])
    if not js.get("next_page_url"):
        break
    page += 1
    time.sleep(0.5)

df = pd.DataFrame(rows)
df["n_china"] = df["abstract"].str.extract(r"China, People.s Republic of \(China\) \((\d+)\)")[0].astype("Int64")
df["n_entities"] = df["abstract"].str.extract(r"adding (\d+) entit")[0].astype("Int64")
df["is_addition"] = df["abstract"].str.contains("adding \\d+ entit", case=False, regex=True)
out = "data/public/fr_bis_entity_list_china_2017_2026.csv"
df.to_csv(out, index=False, encoding="utf-8-sig")
print(df["title"].value_counts().head(10))
print("\n=== additions only ===")
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 70); pd.set_option("display.max_rows", 200)
add = df[df["is_addition"]].sort_values("publication_date")
print(add[["publication_date","effective_on","n_entities","n_china","document_number","title"]].to_string(index=False))
