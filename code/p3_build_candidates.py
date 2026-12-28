# -*- coding: utf-8 -*-
"""
P3 / 步骤 B：候选对生成（entity item / UFLPA 条目  <->  A 股母公司 / 并表子公司）

匹配通道（全部仅用名称，不涉及任何收益数据）：
  A. 母公司英文名：TRD_Co.Conme_en 去法律后缀后的归一化串 vs 条目英文名/别名
       - exact/contain（强）
       - 共享"特异性 token"（tolower 后 len>=4 且 df_A<=5 的 token）
  B. 母公司 / 并表子公司中文名拼音：FR 键（token 或 2-3gram 拼接）为中文核心名全拼的子串
  C. 并表子公司：同花顺参股控股表（是否报表合并=是）中文名拼音同上

输出：output/p3_cand_pairs.csv
  src, event_id, doc_number, seq, ent, key, Stkcd, Stknme, holder, holder_name, rel, pct, rule
"""
import os
import re
import json
import unicodedata
import pandas as pd
from collections import Counter, defaultdict
from pypinyin import lazy_pinyin

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

LEGAL_EN = ["co ltd", "co., ltd.", "co.,ltd.", "co ltd.", "company limited", "limited", "ltd", "inc", "incorporated",
            "corp", "corporation", "company", "co", "plc", "llc", "gmbh", "s.a.", "sa", "ag", "bv", "b.v.",
            "holdings", "holding", "co., ltd", "co.,ltd"]
LEGAL_CN = ["股份有限公司", "有限责任公司", "有限公司", "集团有限公司", "集团公司", "集团", "股份公司",
            "公司", "研究院", "研究所", "研发中心", "技术中心", "厂"]

PROVINCES = ["北京", "上海", "天津", "重庆", "河北", "山西", "辽宁", "吉林", "黑龙江", "江苏", "浙江", "安徽",
             "福建", "江西", "山东", "河南", "湖北", "湖南", "广东", "海南", "四川", "贵州", "云南", "陕西",
             "甘肃", "青海", "台湾", "内蒙古", "广西", "西藏", "宁夏", "新疆", "香港", "澳门"]
CITIES = ["深圳", "广州", "苏州", "无锡", "南京", "杭州", "宁波", "厦门", "青岛", "大连", "沈阳", "成都", "西安",
          "武汉", "长沙", "合肥", "郑州", "济南", "烟台", "潍坊", "东莞", "佛山", "珠海", "中山", "惠州", "温州",
          "嘉兴", "绍兴", "金华", "常州", "南通", "徐州", "扬州", "盐城", "泰州", "镇江", "芜湖", "南昌", "福州",
          "泉州", "贵阳", "昆明", "南宁", "太原", "石家庄", "唐山", "保定", "廊坊", "长春", "哈尔滨", "呼和浩特",
          "兰州", "银川", "西宁", "乌鲁木齐", "拉萨", "海口", "三亚", "汕头", "江门", "湛江", "绵阳", "宜宾",
          "德阳", "株洲", "湘潭", "衡阳", "岳阳", "常德", "襄阳", "宜昌", "荆州", "洛阳", "新乡", "许昌",
          "威海", "淄博", "临沂", "济宁", "泰安", "湖州", "台州", "衢州", "丽水", "舟山", "昆山", "张家港",
          "常熟", "太仓", "吴江", "江阴", "宜兴", "溧阳", "海门", "启东", "如皋", "丹阳", "扬中", "句容",
          "诸暨", "余姚", "慈溪", "奉化", "乐清", "瑞安", "义乌", "东阳", "永康", "临海", "温岭", "玉环",
          "晋江", "石狮", "南安", "龙岩", "三明", "莆田", "宁德", "漳州", "新余", "赣州", "九江", "景德镇"]
CITY_ALL = sorted(PROVINCES + CITIES, key=len, reverse=True)

GEN_PY = set("""keji jishu dianzi xinxi wangluo tongxin tongxun cailiao nengyuan huanbao shengwu yiyao yiliao zhineng
ruanjian xitong jicheng shuju shuzi guangdian guangxue jiguang jingmi zhizao zhuangbei shebei jixie dianqi zidonghua
kongzhi huagong huaxue gongye shiye touzi konggu jituan fazhan chanye jianshe gongcheng jianzhu maoyi shangmao
jinchukou gongyinglian guanli zixun fuwu wenhua chuanmei shipin nongye fangzhi fushi qiche hangkong hangtian
chuanbo wuliu yunshu dianli weidianzi jichengdianlu xinpian dianlu cunchu anquan jiance yiqi yibiao chuangan
gaochun chaochun weina zhenkong baomo jingti shiying taoci dianchi chuneng guangfu jidian yaoye zhiyao tuliao
suliao xiangjiao boli gangtie lvye tongye kuangye yelian caikuang meiye shiyou shihua tianranqi ranqi shuiwu
redian shuma yingxiang jingmi zhizao zhineng dianzi cailiao ban ti shebei xin cailiao kaifa shengchan xiaoshou
jiagong baozhuang yinshua moju xinpian sheji shebei zhiliang jiagong zhizao ye wangluo anquan xinxi anquan
dianzishangwu dianzi shangwu keji fazhan keji youxian gongsi gufen youxian gongsi youxian zeren gongsi
zhongguo zhonghua guojia guangdong jiangsu zhejiang shandong henan hebei hunan hubei sichuan fujian anhui
liaoning jilin heilongjiang shanxi shaanxi yunnan guizhou gansu qinghai hainan guangxi neimenggu xizang
ningxia xinjiang taiwan xianggang aomen beijing shanghai tianjin chongqing shenzhen guangzhou suzhou
wuxi nanjing hangzhou ningbo xiamen qingdao dalian shenyang chengdu xian wuhan changsha hefei zhengzhou
jinan yantai weifang dongguan foshan zhuhai zhongshan huizhou wenzhou jiaxing shaoxing jinhua changzhou
nantong xuzhou yangzhou yancheng taizhou zhenjiang wuhu nanchang fuzhou quanzhou guiyang kunming nanning
taiyuan shijiazhuang tangshan baoding langfang changchun haerbin huhehaote lanzhou yinchuan xining
wulumuqi lasa haikou sanya shantou jiangmen zhanjiang mianyang yibin deyang zhuzhou xiangtan hengyang
yueyang changde xiangyang yichang jingzhou luoyang xinxiang xuchang weihai zibo linyi jining taian
huzhou taizhou quzhou lishui zhoushan kunshan zhangjiagang changshu taicang wujiang jiangyin yixing
liyang haimen qidong rugao danyang yangzhong jurong zhuji yuyao cixi fenghua leqing ruian yiwu
dongyang yongkang linhai wenling yuhuan jinjiang shishi nanan longyan sanming putian ningde zhangzhou
xinyu ganzhou jiujiang jingdezhen
""".split())



def norm_en(s):
    s = unicodedata.normalize("NFKC", str(s)).lower()
    s = s.replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def strip_legal(s):
    t = " " + s + " "
    for w in sorted(LEGAL_EN, key=len, reverse=True):
        t = re.sub(r"(?<=\s)" + re.escape(w) + r"(?=\s)", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def en_tokens(s):
    return [x for x in strip_legal(norm_en(s)).split(" ") if x]


def cn_core(name):
    n = str(name)
    n = re.sub(r"[（(].*?[)）]", "", n)
    n = re.sub(r"^\*?ST\s*", "", n)
    for w in LEGAL_CN:
        if n.endswith(w) and len(n) > len(w) + 1:
            n = n[: -len(w)]
    n = n.strip(" *")
    for _ in range(2):
        hit = None
        for c in CITY_ALL:
            if n.startswith(c) and len(n) > len(c) + 1:
                hit = c
                break
        if hit:
            n = n[len(hit):]
        else:
            break
    return n


def cn_pinyin_forms(name):
    core = cn_core(name)
    if not core:
        return ""
    full = "".join(lazy_pinyin(core))
    return re.sub(r"[^a-z]", "", full)


class Trie:
    def __init__(self):
        self.root = {}

    def add(self, k):
        nd = self.root
        for ch in k:
            nd = nd.setdefault(ch, {})
        nd["$"] = k

    def find(self, text):
        """返回 text 中出现的所有 key"""
        out = []
        n = len(text)
        root = self.root
        for i in range(n):
            nd = root
            for j in range(i, n):
                ch = text[j]
                if ch not in nd:
                    break
                nd = nd[ch]
                if "$" in nd:
                    out.append(nd["$"])
        return out


def fr_keys(ent_name, aliases):
    texts = [ent_name] + [a for a in str(aliases).split(";") if a.strip()]
    keys = set()
    for t in texts:
        toks = en_tokens(t)
        if not toks:
            continue
        for k in range(0, len(toks)):
            keys.add(toks[k])
            if k + 1 < len(toks):
                keys.add(toks[k] + toks[k + 1])
            if k + 2 < len(toks):
                keys.add(toks[k] + toks[k + 1] + toks[k + 2])
    return {k for k in keys if len(k) >= 4 and k.isalpha()}


def main():
    trd = pd.read_csv(os.path.join(ROOT, "data", "raw_csv", "公司文件145739893__TRD_Co.csv"), dtype=str)
    trd = trd[["Stkcd", "Stknme", "Conme_en"]].drop_duplicates("Stkcd")
    trd = trd[trd.Stkcd.str.fullmatch(r"\d{6}", na=False)].reset_index(drop=True)
    print("A股", len(trd))

    # ---------- 条目表 ----------
    items = []
    fr = pd.read_csv(os.path.join(ROOT, "data", "processed", "p3_entity_items.csv"), dtype=str, keep_default_na=False)
    fr = fr[fr.is_china == "1"].copy()
    for r in fr.itertuples():
        items.append(dict(src="entity_list", event_id=r.event_id, doc_number=r.doc_number, seq=r.seq,
                          kind=r.kind, name=r.name, aliases=r.aliases))
    uf = pd.read_csv(os.path.join(ROOT, "data", "processed", "p3_uflpa_entities.csv"), dtype=str, keep_default_na=False)
    ev_map = {"June 21, 2022": "E28", "August 3, 2026": "E61"}
    uf["event_id"] = uf["effective_date"].map(ev_map)
    uf = uf[uf.event_id.notna()].copy()
    for r in uf.itertuples():
        items.append(dict(src="uflpa", event_id=r.event_id, doc_number="DHS",
                          seq=str(r.table_idx) + "-" + str(r.row_idx), kind="uflpa",
                          name=r.name_main, aliases=r.aliases + " ;; " + r.name_raw))
    it = pd.DataFrame(items).reset_index(drop=True)
    print("条目(事件内)", len(it), "唯一名", it.name.nunique())

    # ---------- 键 -> 条目索引 ----------
    key2items = defaultdict(set)
    item_keys = {}
    for i, r in it.iterrows():
        ks = fr_keys(r["name"], r["aliases"])
        item_keys[i] = ks
        for k in ks:
            key2items[k].add(i)
    allkeys = set(key2items)
    print("键数", len(allkeys))

    # 英文 token 的 A 股 df
    tok_df = Counter()
    for s in trd.Conme_en:
        for t in set(en_tokens(s)):
            tok_df[t] += 1

    outs = []

    def add(i, key, cd, nm, holder, hname, rel, pct, rule):
        r = it.loc[i]
        outs.append(dict(src=r["src"], event_id=r["event_id"], doc_number=r["doc_number"], seq=r["seq"],
                         ent=r["name"], key=key, Stkcd=cd, Stknme=nm, holder=holder,
                         holder_name=hname, rel=rel, pct=pct, rule=rule))

    ckg_pre = json.load(open(os.path.join(ROOT, "data", "public", "_ths", "ckg_full.json"), encoding="utf-8"))

    # ---------- 英文通道（母公司） ----------
    norm_items = [(i, strip_legal(norm_en(it.loc[i, "name"]))) for i in it.index]
    for r in trd.itertuples():
        ne = norm_en(r.Conme_en)
        se = strip_legal(ne)
        toks = set(en_tokens(r.Conme_en))
        for i, sni in norm_items:
            if len(se) >= 8 and sni:
                if se == sni:
                    add(i, se, r.Stkcd, r.Stknme, "parent", r.Stknme, "母公司", "100", "en_exact")
                elif len(sni) >= 8 and (se in sni or sni in se):
                    add(i, sni, r.Stkcd, r.Stknme, "parent", r.Stknme, "母公司", "100", "en_contain")
        # token 共享
        for t in toks:
            if len(t) >= 4 and 1 <= tok_df.get(t, 0) <= 5:
                for i in key2items.get(t, ()):
                    add(i, t, r.Stkcd, r.Stknme, "parent", r.Stknme, "母公司", "100", "en_token")

    # ---------- 拼音通道（品牌前缀匹配：full 的前缀 == 条目键） ----------
    # 计算每个拼音键在 A 股母/子公司名中的命中数（df），过滤通用词
    dfc = Counter()
    for nm0 in list(trd.Stknme) + [r[1] for d in ckg_pre.values() for r in d.get("rows", []) if len(r) >= 8]:
        f0 = cn_pinyin_forms(nm0)
        if len(f0) < 4:
            continue
        for L in range(4, min(len(f0), 28) + 1):
            k0 = f0[:L]
            if k0 in key2items:
                dfc[k0] += 1
    filt_keys = {k for k in allkeys if k.isalpha() and k not in GEN_PY and dfc.get(k, 0) <= 80}
    key2items = {k: key2items[k] for k in filt_keys}
    print("过滤后拼音/英文键", len(key2items), "被滤键", len(allkeys) - len(key2items))

    def prefix_keys(full):
        out = []
        for L in range(4, min(len(full), 28) + 1):
            k = full[:L]
            if k in key2items:
                out.append(k)
        return out

    # 父级
    for r in trd.itertuples():
        full = cn_pinyin_forms(r.Stknme)
        if len(full) < 4:
            continue
        for k in prefix_keys(full):
            for i in key2items[k]:
                add(i, k, r.Stkcd, r.Stknme, "parent", r.Stknme, "母公司", "100", "py")

    # 子级
    ckg = json.load(open(os.path.join(ROOT, "data", "public", "_ths", "ckg_full.json"), encoding="utf-8"))
    nsub = 0
    for cd, d in ckg.items():
        nm = trd.loc[trd.Stkcd == cd, "Stknme"]
        nm = nm.iloc[0] if len(nm) else ""
        for row in d.get("rows", []):
            if len(row) < 8 or row[6] != "是":
                continue
            nsub += 1
            sfull = cn_pinyin_forms(row[1])
            if len(sfull) < 4:
                continue
            for k in prefix_keys(sfull):
                for i in key2items[k]:
                    add(i, k, cd, nm, "sub", row[1], row[2], row[3], "sub_py")
    print("并表子公司行", nsub)

    out = pd.DataFrame(outs).drop_duplicates(subset=["src", "event_id", "seq", "Stkcd", "holder", "holder_name", "rule"])
    out.to_csv(os.path.join(ROOT, "output", "p3_cand_pairs.csv"), index=False, encoding="utf-8-sig")
    print("pairs", len(out))
    print(out.rule.value_counts())
    print(out[out.holder == "sub"].Stkcd.nunique(), "只 via sub;", out.Stkcd.nunique(), "只 总")


if __name__ == "__main__":
    main()
