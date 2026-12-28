# -*- coding: utf-8 -*-
"""
P1 步骤：生成并冻结「升级型事件日历」。

数据来源
  1) data/public/fr_bis_entity_list_china_2017_2026.csv
     —— 由 code/p1_fetch_fr_entity_list.py 从 Federal Register 公开 API 拉取的
        BIS 涉华实体清单规则（公开政府信息）。
  2) 本文件内手工核对的关税类（A）、出口管制规则类（B）、UFLPA 类（D）事件，
     每条均带来源链接；无法完全确定链接的标注为「待 P2 复核」。

事件集入选规则（P1 锁定，详见 docs/PROTOCOL.md §4）
  A 关税类：USTR/白宫对华关税的首次官宣或最终公告（同一计划内纯程序性步骤不重复计）
  B 规则类：BIS 对华出口管制新规/重大修订（实质扩大管制范围）
  C 清单类：BIS 实体清单新增批次，FR 摘要显示 China 为目的地之一且新增实体总数 ≥ 10
  D UFLPA：法案生效 + DHS 对华实体清单新增批次（≥10 家）
  合并：同一自然日多个动作合并为 1 起独立事件，取最高 tier 为事件幅度等级
  排除：降温类（下调/豁免/延期/暂停/移除）、中方反制、程序性步骤、纯第三国条目

输出
  docs/event_calendar.csv            冻结事件日历
  docs/event_calendar_excluded.csv   被排除的重大动作（留档，保证可审计）
  output/p1_validation_report.md     校验报告
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FR_CSV = ROOT / "data" / "public" / "fr_bis_entity_list_china_2017_2026.csv"
OUT_CAL = ROOT / "docs" / "event_calendar.csv"
OUT_EXC = ROOT / "docs" / "event_calendar_excluded.csv"
OUT_REP = ROOT / "output" / "p1_validation_report.md"

START = date(2017, 8, 18)
CUTOFF = date(2026, 9, 30)

# ---------------------------------------------------------------------------
# A. 关税类事件（手工核对）
# ---------------------------------------------------------------------------
A_EVENTS = [
    dict(event_date="2017-08-18", effective_date="2017-08-18", category="tariff", authority="USTR",
         action="USTR 正式启动对华 301 调查（技术转让、知识产权与创新）",
         scope="全部中国商品为潜在调查范围；程序性启动，无清单税号",
         tier=1, source_url="https://ustr.gov/issue-areas/enforcement/section-301-investigations",
         source_type="USTR 公告（FR 2017-08-24）", notes="时间轴起点；FR 发布于 2017-08-24"),
    dict(event_date="2018-03-22", effective_date="", category="tariff", authority="白宫/USTR",
         action="301 调查报告结论 + 总统备忘录，拟对约 500 亿美元中国商品加征 25% 关税",
         scope="约 500 亿美元中国商品（清单待公布）；无具体 HTS8",
         tier=1, source_url="https://ustr.gov/issue-areas/enforcement/section-301-investigations/tariff-actions",
         source_type="白宫备忘录/USTR 报告", notes=""),
    dict(event_date="2018-04-03", effective_date="", category="tariff", authority="USTR",
         action="USTR 公布拟议清单：1,333 个 HTS8 税号，约 500 亿美元，25%",
         scope="HTS8 1,333 个税号（航空航天、信息通信、机器人、机械等）",
         tier=1, source_url="https://ustr.gov/issue-areas/enforcement/section-301-investigations/tariff-actions",
         source_type="USTR 公告", notes="拟议阶段"),
    dict(event_date="2018-06-15", effective_date="2018-07-06", category="tariff", authority="USTR",
         action="USTR 公布第一批最终清单：818 个 HTS8 税号，约 340 亿美元，25%，2018-07-06 生效；同时拟议第二批 284 项（约 160 亿美元）",
         scope="HTS8 818 个税号（清单1，约 $34B）；拟议 284 项（清单2，约 $16B）",
         tier=2, source_url="https://ustr.gov/issue-areas/enforcement/section-301-investigations/tariff-actions",
         source_type="USTR 公告", notes="清单1"),
    dict(event_date="2018-07-10", effective_date="", category="tariff", authority="USTR",
         action="USTR 拟议第三批清单：6,031 个 HTS8 税号，约 2,000 亿美元，10%",
         scope="HTS8 6,031 个税号（拟议清单3）",
         tier=2, source_url="https://ustr.gov/issue-areas/enforcement/section-301-investigations/tariff-actions",
         source_type="USTR 公告", notes="拟议阶段"),
    dict(event_date="2018-08-01", effective_date="", category="tariff", authority="USTR",
         action="USTR 宣布将拟议清单3税率由 10% 上调至 25%",
         scope="拟议清单3（约 2,000 亿美元）",
         tier=2, source_url="https://ustr.gov/issue-areas/enforcement/section-301-investigations/tariff-actions",
         source_type="USTR 声明", notes="同日 BIS 另有 44 家实体入清单（已合并）"),
    dict(event_date="2018-08-07", effective_date="2018-08-23", category="tariff", authority="USTR",
         action="USTR 公布第二批最终清单：279 个 HTS8 税号，约 160 亿美元，25%，2018-08-23 生效",
         scope="HTS8 279 个税号（清单2，约 $16B）",
         tier=2, source_url="https://ustr.gov/node/9595",
         source_type="USTR 新闻稿", notes="原拟议 284 项，最终保留 279 项"),
    dict(event_date="2018-09-17", effective_date="2018-09-24", category="tariff", authority="USTR",
         action="USTR 公布第三批最终清单：5,745 个 HTS8 税号，约 2,000 亿美元，2018-09-24 起 10%（原定 2019-01-01 升至 25%）",
         scope="HTS8 5,745 个税号（清单3，约 $200B）",
         tier=3, source_url="https://ustr.gov/issue-areas/enforcement/section-301-investigations/tariff-actions",
         source_type="USTR 公告", notes="原拟议 6,031 项，最终删除 297 项后为 5,745 项"),
    dict(event_date="2019-05-10", effective_date="2019-05-10", category="tariff", authority="USTR",
         action="清单3税率由 10% 上调至 25%（约 2,000 亿美元）",
         scope="HTS8 清单3 全部税号",
         tier=3, source_url="https://ustr.gov/issue-areas/enforcement/section-301-investigations/tariff-actions",
         source_type="USTR 公告（FR 2019-05-09）", notes=""),
    dict(event_date="2019-08-23", effective_date="2019-09-01", category="tariff", authority="白宫/USTR",
         action="宣布对约 2,500 亿美元（清单1-3）税率升至 30%（10-01 起）、对约 3,000 亿美元（清单4）加征 15%（09-01 起）；USTR 08-28 落实为清单4A 15%",
         scope="清单1-3（约 $250B）+ 清单4A（约 $300B 中的第一批）",
         tier=3, source_url="https://ustr.gov/issue-areas/enforcement/section-301-investigations/tariff-actions",
         source_type="白宫/USTR 公告", notes="同日中方宣布对美约 750 亿美元商品反制（不计入事件集）"),
    dict(event_date="2024-05-14", effective_date="2024-09-27", category="tariff", authority="USTR",
         action="301 四年期复审最终认定：上调战略品类关税（EV 100%、光伏电池 50%、半导体 50%、钢铝 25%、医用耗材等），分批于 2024-09-27 / 2025-01-01 / 2026-01-01 生效",
         scope="HTS8 战略品类（EV、锂电池、光伏、半导体、钢铝、岸桥、关键矿产等）",
         tier=2, source_url="https://ustr.gov/issue-areas/enforcement/section-301-investigations/tariff-actions",
         source_type="USTR 公告/白宫简报", notes="大部分上调于 2024-09-27 生效；半导体 50% 于 2025-01-01；部分 2026-01-01"),
    dict(event_date="2025-02-01", effective_date="2025-02-04", category="tariff", authority="白宫（IEEPA）",
         action="IEEPA“芬太尼”关税：对中国（含香港）全部商品加征 10%，2025-02-04 生效",
         scope="全部中国商品（HTS 第 01-97 章，除豁免）",
         tier=3, source_url="https://www.whitehouse.gov/presidential-actions/",
         source_type="总统行政令", notes="EO 14195；URL 为总统行动总目录"),
    dict(event_date="2025-03-03", effective_date="2025-03-04", category="tariff", authority="白宫（IEEPA）",
         action="IEEPA“芬太尼”关税再加 10%，累计 20%，2025-03-04 生效",
         scope="全部中国商品（HTS 第 01-97 章，除豁免）",
         tier=3, source_url="https://www.whitehouse.gov/presidential-actions/",
         source_type="总统行政令", notes="修订 EO 14195"),
    dict(event_date="2025-04-02", effective_date="2025-04-09", category="tariff", authority="白宫（IEEPA）",
         action="“对等关税”：全球 10% 基准（04-05 起），中国另加 34%（04-09 起）",
         scope="全部中国商品（HTS 第 01-97 章）",
         tier=3, source_url="https://www.whitehouse.gov/presidential-actions/",
         source_type="总统行政令", notes="EO 14257"),
    dict(event_date="2025-04-09", effective_date="2025-04-10", category="tariff", authority="白宫（IEEPA）",
         action="对等关税连续上调：04-08 升至 84%（04-09 起）、04-09 升至 125%（04-10 起）",
         scope="全部中国商品（HTS 第 01-97 章）",
         tier=3, source_url="https://www.whitehouse.gov/presidential-actions/",
         source_type="总统行政令", notes="EO 14259 / 14266；04-11 美方对电子产品豁免（降温，不计）"),
    dict(event_date="2025-04-17", effective_date="2025-10-14", category="tariff", authority="USTR",
         action="USTR 海事、物流与造船业 301 措施：对中资/中国造船舶收取港口服务费（10-14 起），对岸桥等加征 100% 关税",
         scope="航运服务、船舶、岸桥及集装箱底盘等（HTS 特定税号）",
         tier=2, source_url="https://ustr.gov/issue-areas/enforcement/section-301-investigations",
         source_type="USTR 公告", notes="2025-11-10 起暂停一年（暂停不计入）"),
    dict(event_date="2026-07-23", effective_date="2026-07-24", category="tariff", authority="USTR",
         action="“强迫劳动”301 最终措施：对中国全部商品加征 12.5%（特定豁免除外），2026-07-24 生效",
         scope="全部中国商品（部分豁免，含 232 商品豁免）",
         tier=3, source_url="https://www.govinfo.gov/content/pkg/FR-2026-07-28/pdf/2026-15274.pdf",
         source_type="总统备忘录/USTR 公告（FR 2026-07-28）", notes="IEEPA 关税 2026-02-20 被最高法院裁定违法后的替代路径"),
]

# ---------------------------------------------------------------------------
# B. 出口管制规则类（手工核对）
# ---------------------------------------------------------------------------
B_EVENTS = [
    dict(event_date="2020-05-15", effective_date="2020-05-15", category="export_rule", authority="BIS",
         action="BIS 修订外国直接产品规则（FDPR）并新增实体清单脚注，全球使用美国技术的芯片对华为出口需许可",
         scope="华为及其关联实体（实体清单脚注1）；半导体设计与制造全链条",
         tier=3, source_url="https://www.federalregister.gov/documents/2020/05/19/2020-10856",
         source_type="BIS 临时最终规则", notes="FR 2020-05-19 发布"),
    dict(event_date="2022-10-07", effective_date="2022-10-07", category="export_rule", authority="BIS",
         action="BIS 先进计算与半导体制造出口管制新规：限制先进计算芯片、超算、半导体制造设备对华出口，并设美国人限制",
         scope="先进计算芯片（ECCN 3A090 等）、半导体制造设备、超算；同时 31 家入 UVL",
         tier=3, source_url="https://www.federalregister.gov/documents/2022/10/13/2022-21658",
         source_type="BIS 临时最终规则", notes="FR 2022-10-13 发布，2022-10-07 生效"),
    dict(event_date="2023-10-17", effective_date="2023-11-16", category="export_rule", authority="BIS",
         action="BIS 更新先进计算与半导体制造设备管制（AC/S 与 SME 两项临时最终规则）",
         scope="先进计算芯片、半导体制造设备、超算；21 个 arms-embargo 国家",
         tier=3, source_url="https://www.bis.gov/press-release/commerce-strengthens-restrictions-advanced-computing-semiconductors-semiconductor-manufacturing-equipment",
         source_type="BIS 新闻稿/规则", notes="规则主体 2023-11-16 生效；同日 13 家实体入清单已合并"),
    dict(event_date="2024-12-02", effective_date="2024-12-02", category="export_rule", authority="BIS",
         action="BIS 对华半导体出口管制新规：HBM、24 类半导体制造设备、3 类软件工具受控，并新增 140 家实体清单",
         scope="HBM、半导体制造设备与软件、先进节点 IC；实体清单 140 家（中国 136 家）",
         tier=3, source_url="https://www.federalregister.gov/documents/2024/12/05/2024-28270",
         source_type="BIS 规则", notes="同日实体清单 140 家已合并"),
    dict(event_date="2025-09-29", effective_date="2025-09-30", category="export_rule", authority="BIS",
         action="BIS“50% 关联方规则”（Affiliates Rule）：受清单实体直接或间接合计持股 ≥50% 的境外关联公司自动受同等出口管制",
         scope="实体清单、MEU 清单及特定 SDN 实体的 50% 以上持股关联公司（全球）",
         tier=3, source_url="https://www.federalregister.gov/documents/2025/09/30/2025-19001",
         source_type="BIS 临时最终规则（FR 2025-09-30，2025-19001）", notes="2025-11-10 起暂停一年（暂停本身不计为事件，另表留档）"),
]

# ---------------------------------------------------------------------------
# D. UFLPA 类（手工核对）
# ---------------------------------------------------------------------------
D_EVENTS = [
    dict(event_date="2022-06-21", effective_date="2022-06-21", category="uflpa", authority="CBP/DHS",
         action="《维吾尔强迫劳动预防法》（UFLPA）生效：新疆生产或 UFLPA 清单实体生产的商品实行“可反驳推定”禁止进口",
         scope="全部新疆关联商品及 UFLPA 实体清单企业生产的商品",
         tier=3, source_url="https://www.cbp.gov/trade/forced-labor/UFLPA",
         source_type="法案/CBP 执法公告", notes=""),
    dict(event_date="2026-07-31", effective_date="2026-08-03", category="uflpa", authority="DHS",
         action="DHS 将 43 家中国实体新增入 UFLPA 实体清单（2026-08-03 生效），清单实体增至约 187 家",
         scope="UFLPA 实体清单新增 43 家中国实体",
         tier=2, source_url="https://www.dhs.gov/uflpa-entity-list",
         source_type="DHS 公告", notes="来源为公开报道转述 DHS 公告，P2 复核清单原文"),
]

# ---------------------------------------------------------------------------
# C. BIS 实体清单新增批次（来自 FR 数据；doc_number -> 备注）
#    入选条件：total 新增实体 >= 10 且 China 为目的地之一；同日多份合并。
# ---------------------------------------------------------------------------
C_DOCS = {
    "2018-16474": "44 家（8 家实体 + 36 家下属机构），均列于中国目的地",
    "2018-18766": "15 家 / 17 条目，含中国、香港等",
    "2019-09945": "12 家 / 16 条目，含中国、香港等",
    "2019-10616": "华为及其 68 家非美国关联公司（26 个目的地）",
    "2019-17409": "17 家 / 19 条目",
    "2019-17921": "46 家华为非美国关联公司",
    "2019-22210": "28 家（含海康威视、大华、科大讯飞、旷视、商汤、依图等）",
    "2020-03157": "24 家 / 25 条目",
    "2020-10868": "9 家（与 2020-10869 同日合并计 33 家）",
    "2020-10869": "24 家 / 25 条目",
    "2020-15827": "11 家",
    "2020-18909": "60 家 / 61 条目",
    "2020-18515": "47 家 / 51 条目",
    "2020-28031": "77 家 / 78 条目（含中芯国际等）",
    "2021-04505": "14 家",
    "2021-14656": "34 家 / 43 条目",
    "2021-25808": "27 家",
    "2021-27406": "37 家 / 40 条目",
    "2022-14069": "36 家 / 41 条目",
    "2022-27151": "36 家（含长江存储、寒武纪等）",
    "2023-03929": "10 家 / 13 条目",
    "2023-04558": "37 家 / 38 条目（含 BGI、浪潮等）",
    "2023-06663": "11 家",
    "2023-07840": "28 家 / 32 条目",
    "2023-12726": "43 家 / 50 条目",
    "2023-21080": "28 家",
    "2023-22536": "49 家 / 52 条目",
    "2023-23048": "13 家（含壁仞科技、摩尔线程等）；同日 BIS 先进计算规则更新已合并",
    "2023-26935": "42 家 / 44 条目",
    "2024-03969": "93 家 / 95 条目",
    "2024-07760": "11 条（中国 6、俄罗斯 3、阿联酋 2）",
    "2024-10485": "37 家",
    "2024-19130": "123 家 / 131 条目",
    "2024-24562": "26 条目（中国、埃及、巴基斯坦、阿联酋等）",
    "2024-25411": "40 家 / 42 条目",
    "2024-28267": "140 家（中国 136 家、韩国 2、新加坡 1、日本 1）；同日 BIS 半导体出口管制新规已合并",
    "2024-31468": "13 家",
    "2025-00480": "16 家（中国 14、新加坡 2）；与 2025-00704 同日合并计 27 家",
    "2025-00704": "11 家",
    "2025-05426": "70 家（中国 42、伊朗 2、巴基斯坦 19、南非 3、阿联酋 4）",
    "2025-05427": "12 家（中国 11、台湾地区 1）",
    "2025-17893": "32 家（中国 23、印度 1、伊朗 1、新加坡 1、台湾地区 1、土耳其 3、阿联酋 2）",
    "2025-19508": "29 条目（26 家实体 + 3 个地址；中国 19、土耳其 9、阿联酋 1）",
}

# 被排除的重大动作（留档）
EXCLUDED = [
    ("2018-04-02", "中国对美约30亿美元商品中止关税减让（中方反制）", "中方反制，不计入美方升级型事件"),
    ("2018-09-24", "中国对美约600亿美元商品加征关税（中方反制）", "中方反制"),
    ("2019-06-01", "中国对美约600亿美元商品提高加征税率（中方反制）", "中方反制"),
    ("2019-08-23", "中国对美约750亿美元商品加征10%/5%关税（中方反制，同日）", "中方反制；同日美方动作已计入"),
    ("2019-12-13", "中美宣布第一阶段经贸协议", "降温"),
    ("2020-02-14", "清单4A税率由15%下调至7.5%", "下调（降温）"),
    ("2021-04-08", "BIS 将7家中国超算实体列入实体清单", "新增实体<10家，不满足C类门槛"),
    ("2022-03-23", "USTR 恢复352项中国商品301关税豁免", "豁免（降温）"),
    ("2025-04-11", "美方对消费电子/半导体设备等20类商品豁免对等关税", "豁免（降温）"),
    ("2025-05-12", "中美日内瓦联合声明：互降91%关税、24%对等关税暂停90天", "下调/暂停（降温）"),
    ("2025-07-15", "美方批准 H20 芯片对华销售", "放宽（降温）"),
    ("2025-08-12", "中美斯德哥尔摩声明：24%对等关税再暂停90天", "暂停（降温）"),
    ("2025-10-09", "中国对稀土、锂电池等实施出口管制（中方反制）", "中方反制；2025-11-10起暂停"),
    ("2025-11-10", "吉隆坡安排：芬太尼关税20%→10%、24%对等关税暂停一年、50%规则暂停一年、港口费暂停一年", "下调/暂停（降温）"),
    ("2025-11-26", "USTR 将178项301关税豁免延长至2026-11-10", "豁免延长（降温）"),
    ("2026-01-13", "BIS 将 H200 对华许可审查由“推定拒绝”改为“个案审查”", "放宽（降温）"),
    ("2026-02-20", "美国最高法院裁定 IEEPA 关税违法", "降温（法律裁定）"),
    ("2026-02-24", "美方依据 Section 122 实施全球15%临时关税（替代 IEEPA 关税）", "全球普适、对华净下调，非对华歧视性升级"),
    ("2026-03-11", "USTR 启动“结构性产能过剩”301调查（16个经济体）", "程序性启动；拟议措施 2026-11-25 晚于截止日"),
    ("2026-03-12", "USTR 启动“强迫劳动”301调查（60个经济体）", "程序性启动；最终措施 2026-07-23 已计入"),
    ("2026-06-22", "美国防部更新1260H“中国军事企业”清单；中方同日反制", "投资清单，非关税/BIS清单，不入事件集"),
    ("2026-09-28", "中美第八轮磋商：吉隆坡安排延期至2027-01-10", "程序性延期（降温）"),
    ("2026-11-25", "USTR 公布“产能过剩”301拟议措施（对华最高20%/备选40%）", "晚于回测截止日 2026-09-30"),
]


# 官宣日覆盖：同日公告因生效日不同而拆成两份规则的，统一到官宣日
C_DATE_OVERRIDE = {"2025-05426": "2025-03-25"}


def _d(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def load_fr_events() -> list[dict]:
    df = pd.read_csv(FR_CSV, dtype={"document_number": str})
    df = df.set_index("document_number")
    out = []
    for doc, note in C_DOCS.items():
        r = df.loc[doc]
        pub, eff = _d(r["publication_date"]), _d(str(r["effective_on"]))
        ev_date = _d(C_DATE_OVERRIDE.get(doc, min(pub, eff).isoformat()))  # 官宣日
        total = note.split("家")[0].split(" ")[0]
        action = f"BIS 实体清单新增批次：{r['title']}（{note}）"
        out.append(dict(
            event_date=ev_date.isoformat(), effective_date=eff.isoformat(), category="entity_list",
            authority="美国商务部 BIS", action=action,
            scope=f"实体清单新增条目（China/HK 等目的地，见 FR 原文）；{note}",
            tier=2, source_url=r["html_url"], source_type="Federal Register 最终规则",
            notes=f"FR {doc}；公布 {pub}；生效 {eff}" + (f"；{note}" if note else ""),
        ))
    return out


def event_id(i: int) -> str:
    return f"E{i:02d}"


def main() -> None:
    rows = A_EVENTS + B_EVENTS + D_EVENTS + load_fr_events()
    df = pd.DataFrame(rows)
    df["event_date"] = pd.to_datetime(df["event_date"])
    df["effective_date_parsed"] = pd.to_datetime(df["effective_date"], errors="coerce")
    # effective_date 为空的（拟议类）保持空字符串
    df = df.sort_values(["event_date", "category"]).reset_index(drop=True)

    # 同一日合并为 1 起独立事件
    merged = []
    for d, g in df.groupby("event_date", sort=True):
        g = g.sort_values("category")
        cats = list(dict.fromkeys(g["category"]))
        effs = [x for x in g["effective_date"] if x]
        merged.append(dict(
            event_date=d.date().isoformat(),
            effective_date=min(effs) if effs else "",
            category="+".join(cats),
            authority="；".join(dict.fromkeys(g["authority"])),
            action="；".join(f"[{c}] {a}" if len(g) > 1 else a for c, a in zip(g["category"], g["action"])) if len(g) > 1 else g["action"].iloc[0],
            scope="；".join(dict.fromkeys(g["scope"])),
            tier=int(g["tier"].max()),
            source_url=" ; ".join(dict.fromkeys(g["source_url"])),
            source_type="；".join(dict.fromkeys(g["source_type"])),
            notes="；".join(n for n in g["notes"] if isinstance(n, str) and n),
            n_components=len(g),
            components=", ".join(f"{c}:{i}" for c, i in zip(g["category"], g.index.map(lambda x: event_id(x + 1)))),
        ))
    cal = pd.DataFrame(merged)
    cal.insert(0, "event_id", [event_id(i + 1) for i in range(len(cal))])
    cal = cal.drop(columns=["n_components", "components"])

    # ---------------- 校验 ----------------
    checks = []
    def chk(name, cond, detail=""):
        checks.append((name, bool(cond), detail))

    chk("事件数 N ≥ 15", len(cal) >= 15, f"N = {len(cal)}")
    chk("event_id 唯一", cal["event_id"].is_unique, "")
    chk("event_date 唯一（已按日合并）", cal["event_date"].is_unique, f"unique = {cal['event_date'].nunique()}")
    chk("event_date 均在 [2017-08-18, 2026-09-30]", all(START <= _d(x) <= CUTOFF for x in cal["event_date"]),
        f"{cal['event_date'].min()} ~ {cal['event_date'].max()}")
    bad_eff = [r.event_id for r in cal.itertuples() if r.effective_date and _d(r.effective_date) < _d(r.event_date)]
    chk("effective_date ≥ event_date（若非空）", not bad_eff, f"违规 {bad_eff}")
    chk("tier ∈ {1,2,3}", set(cal["tier"]).issubset({1, 2, 3}), str(sorted(set(cal["tier"]))))
    chk("无空 action/scope/source_url", not cal[["action", "scope", "source_url"]].isna().any().any()
        and (cal[["action", "scope", "source_url"]].apply(lambda s: s.str.strip()) != "").all().all(), "")
    chk("category 取值合法", set(sum([c.split("+") for c in cal["category"]], [])).issubset({"tariff", "export_rule", "entity_list", "uflpa"}), "")

    cat = {}
    for c in cal["category"]:
        for x in c.split("+"):
            cat[x] = cat.get(x, 0) + 1
    chk("四类事件均有覆盖", all(k in cat for k in ["tariff", "export_rule", "entity_list", "uflpa"]), str(cat))

    cal.to_csv(OUT_CAL, index=False, encoding="utf-8-sig")

    exc = pd.DataFrame(EXCLUDED, columns=["date", "action", "exclusion_reason"]).sort_values("date")
    exc.to_csv(OUT_EXC, index=False, encoding="utf-8-sig")

    # ---------------- 报告 ----------------
    sha_cal = hashlib.sha256(OUT_CAL.read_bytes()).hexdigest()
    lines = []
    lines.append("# P1 事件日历校验报告\n")
    lines.append(f"- 生成时间（本机）：{datetime.now().strftime('%Y-%m-%d %H:%M:%S %z')}")
    lines.append(f"- 事件总数 **N = {len(cal)}**（按自然日合并后）")
    lines.append(f"- 时间范围：{cal['event_date'].min()} ~ {cal['event_date'].max()}")
    lines.append(f"- 分类计数（合并后）：" + "，".join(f"{k}={v}" for k, v in sorted(cat.items())))
    lines.append(f"- 说明：同日多类动作已按规则合并（2018-08-01、2023-10-17、2024-12-02、2025-03-25）")
    lines.append(f"- event_calendar.csv SHA256：`{sha_cal}`\n")
    lines.append("## 校验项\n")
    lines.append("| 校验项 | 结果 | 说明 |")
    lines.append("|---|---|---|")
    for n, ok, det in checks:
        lines.append(f"| {n} | {'PASS' if ok else 'FAIL'} | {det} |")
    lines.append("\n## 事件清单（冻结）\n")
    lines.append("| ID | 事件日 | 生效日 | 类别 | tier | 动作（摘） |")
    lines.append("|---|---|---|---|---|---|")
    for r in cal.itertuples():
        act = r.action if len(r.action) <= 90 else r.action[:88] + "…"
        lines.append(f"| {r.event_id} | {r.event_date} | {r.effective_date or '—'} | {r.category} | {r.tier} | {act.replace('|','/')} |")
    OUT_REP.parent.mkdir(parents=True, exist_ok=True)
    OUT_REP.write_text("\n".join(lines), encoding="utf-8")

    print(f"N={len(cal)}  cats={cat}")
    for n, ok, det in checks:
        print(("PASS" if ok else "FAIL"), n, det)
    print("sha256", sha_cal)
    print("all pass:", all(ok for _, ok, _ in checks))


if __name__ == "__main__":
    main()
