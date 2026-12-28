# 地缘政治风险暴露与 A 股定价——价值投资策略

> 大数据分析课程项目 · 地缘政治风险暴露、因子检验与价值投资策略

## 项目概览

本项目以 2018-01-02 至 2026-09-30（2,123 个交易日）的 A 股全市场数据为样本，构造两类地缘政治风险暴露——**事件暴露 E_CAR**（个股进入美国实体清单 / UFLPA 等事件窗口的异常收益）与**敏感性暴露 GPRβ**（个股收益对全球地缘政治风险指数月度变动的残差敏感度）——在行业 × 月分组内标准化后等权合成因子 F，检验其横截面定价存在性（Q1）与独立增量（Q2），并将暴露筛选嵌入价值投资框架检验策略可用性（Q3）。

项目全程采用**事前登记规则**（`docs/PROTOCOL.md`，哈希锁定）、样本内 / 样本外划分、多重检验校正（SPA、BH-FDR）与事前功效（MDE）分析，如实呈现全部结果（含负面结论）：**Q1 不支持、Q2 不独立、Q3 不支持**——在可得样本内未能检出地缘政治风险暴露的横截面定价，暴露筛选的低回撤亦不可归因于暴露本身。

## 课程要求

本项目对应课程项目三「地缘政治冲突下的中国上市企业风险暴露因子与交易策略」，课程要求如下：

1. 利用国际地缘政治冲突构建中国上市企业的**风险暴露因子**；
2. 数据起始时间：**2017 年贸易战开始之后**；
3. 提供具体基于**价值投资**的交易策略；
4. 提供**回撤结果**，并与同类策略对比。

同时遵循课程总体要求：报告仿照营销方案 / 项目报告格式（10 页以内）；电子材料（源代码、AI Prompt 记录、Markdown 文档、展示成果）以 GitHub 仓库形式线上提交；AI 使用须留痕并说明范围；合规引用文献，明确数据许可、获取方式与时间范围。

## 分析内容与产出

- **成果展示（WJY-项目三-地缘政治风险暴露与A股定价）**：<https://wjy-project3-georisk.app.workbuddy.host/?sharecode=AZHK5ELU5Z>（交互式网页：研究设计、核心结果、结论与全部交付物导航）
- **report/**：公开版研究报告 PDF（10 页）+ 详细版 Markdown（15 张图 + 20 余张表，含全部冻结数据）+ 全部图表；
- **code/**：数据入库 → 事件日历 → 面板构建 → 暴露构造（E_CAR / GPRβ / GE）→ 因子检验 → 组合回测 → 统计推断 → 回撤归因全流水线代码；
- **results/**：p4 / p5 冻结结果 CSV——报告中每个数字的来源，可逐项复核；
- **data/ 与 docs/**：数据来源、字段口径与合规清单；事前登记规则（PROTOCOL）、产物 SHA256 指纹（lock_record）、种子台账。

研究流程将事前登记、暴露构造、因子检验、费后回测与多重推断置于同一框架，便于比较可解释性与外推风险。全部结论（含负面结论：Q1 不支持、Q2 不独立、Q3 不支持）如实呈现，作为方法论演示理解，不构成投资建议。

## 目录结构

```
├── README.md                 # 本文件
├── AI_Prompt记录.md          # AI 使用与分工记录（按课程要求披露）
├── code/                     # 全部代码（p0–p5 流水线 + 图表脚本）
│   ├── p0_ingest_csmar_xlsx.py      # CSMAR 数据入库与校验
│   ├── p1_build_event_calendar.py   # 事件日历构建（实体清单 / UFLPA）
│   ├── p2_build_daily_panel.py      # 日频面板构建
│   ├── p3_build_ge.py               # 静态暴露 GE 构建
│   ├── p3_gprbeta_resid.py          # GPRβ 残差化
│   ├── p3_ecar_formal.py            # 事件暴露 E_CAR 正式口径
│   ├── p4_factor_tests.py           # 因子检验（IC / 分组 / 正交 / 分阶段）
│   ├── p5_backtest.py               # 组合回测（主策略 + 5 对照 + 4 基准）
│   ├── p5_inference.py              # 统计推断（Bootstrap / SPA / BH-FDR / MDE）
│   ├── p5_drawdown.py               # 回撤归因
│   └── _mk_*.py                     # 报告图表生成脚本
├── data/
│   └── 数据说明.md           # 数据来源、时间范围、字段口径与版权声明
├── docs/                     # 事前登记与可复现性文档
│   ├── PROTOCOL.md           # 事前登记的判定规则（P1-v1.4，全程未改）
│   ├── lock_record.md        # 全部产物 SHA256 指纹
│   ├── params_basis.md       # 参数依据
│   ├── data_intake_spec.md   # 数据接入规范
│   └── data_compliance.csv   # 数据合规清单
├── report/                   # 提交版 PDF + 详细版 Markdown + 全部图
└── results/                  # 冻结结果表（p4_*.csv / p5_*.csv，全部结论的数字来源）
```

## 数据说明

数据来源与时间范围详见 [`data/数据说明.md`](data/数据说明.md)。核心口径：

1. **CSMAR 数据库**：A 股日行情、三大财务报表、分红送配、海外业务收入、申万行业分类、上市退市与事件日历；
2. **公开数据**：Iacoviello 地缘政治风险（GPR）月度指数及 44 国国别分项、FRED 宏观与汇率序列、EPU/TPU 政策不确定性、BIS 实体清单与 UFLPA 涉疆清单。

全部财务指标按**点时可用（PIT）**口径处理；股息率用「已除息」现金红利滚动 12 个月自建重建，不使用任何含前视的字段。**订阅的原始数据受版权与许可限制，不入本公开仓库**，复现需在许可范围内自行取数。

## 复现

```bash
# 1. 数据入库与校验（需先按 data/数据说明.md 的字段口径自行导出 CSMAR 数据）
python code/p0_ingest_csmar_xlsx.py
python code/p0b_ingest_index_quotes.py

# 2. 事件日历与面板构建
python code/p1_build_event_calendar.py
python code/p2_build_daily_panel.py

# 3. 暴露构造（GE / GPRβ / E_CAR）与候选池
python code/p3_gprbeta_resid.py
python code/p3_ecar_formal.py
python code/p3_build_ge.py
python code/p3_build_candidates.py

# 4. 因子检验与回测
python code/p4_factor_tests.py
python code/p5_backtest.py
python code/p5_inference.py
python code/p5_drawdown.py
```

运行前请安装 `pandas`、`numpy`、`matplotlib`、`scipy`、`statsmodels` 等依赖，并按脚本头部注释检查数据路径。判定阈值、对照定义与检验层次以 `docs/PROTOCOL.md` 为准（事前登记，不得修改）；每次运行结果可与 `results/` 中的冻结 CSV 逐项核对（指纹见 `docs/lock_record.md`）。

## AI 使用声明

本项目对 AI 的使用遵循「成员主导、AI 辅助、边界清晰」原则：研究设想由成员自主构建，实施流程图由成员给定，取数由成员自主完成，编程 / 文稿 / 审查由成员给出既定框架后 AI 按框架排版。完整记录见 [`AI_Prompt记录.md`](AI_Prompt记录.md)。

## 数据与学术规范

CSMAR 数据版权与使用条件见订阅许可；请在引用本项目时同时注明原始数据来源与课程项目属性。本项目所有结论为课程研究产出，**不构成投资建议**。
