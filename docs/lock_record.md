# P1 锁定记录（Lock Record）

| 项 | 值 |
|---|---|
| 锁定时刻（本机） | 初版 2026-12-27 20:46；确认修订 2026-12-27 20:48（UTC+8）。均早于任何因子值、收益或回测结果的计算 |
| 锁定提交 | 初版 P1 内容提交 + 本记录的确认修订提交（`git log --oneline -- docs/lock_record.md docs/PROTOCOL.md`） |
| 冻结对象 | PROTOCOL **P1-v1.1**（团队 2026-12-27 20:48 确认 §12 全部 8 项）、参数依据表 61 项、事件日历 N=61、脚本 |
| 是否已查看任何结果 | **否**（P2 数据尚未入库；P3 起才可能有数值结果） |
| 结果驱动修改 | 无。v1.0 → v1.1 仅为团队确认 8 项执行层补足（确认时未见任何结果）；后续结果驱动修改须按 §11 新建版本并注明是否已查看前一版结果 |

## 文件指纹（SHA256）— 现行版 P1-v1.1（2026-12-27 20:48 后）

| 文件 | SHA256 |
|---|---|
| `docs/PROTOCOL.md` | `3c2f88056cb06c81fbb060d655006e8f79b31d5c1a77660ebadf25a98586abe3` |
| `docs/params_basis.md` | `bdafbcf84a5bd35c78bb892baba566b59f22febf43bc9cb3bc5276c6bcc16929` |
| `docs/lock_record.md` | 以本文件提交后的最后一次变更为准（见 git） |

> 其余文件（事件日历、脚本、FR 数据、P1 校验报告）未改，指纹同 P1-v1.0，列于下表。

## P1-v1.0 初版指纹（历史留档，2026-12-27 20:46）

| 文件 | SHA256 |
|---|---|
| `docs/PROTOCOL.md` | `3061aa3f5708d014263ebfd134363e95ba17a33a6d30f4ee53ada3f068cbe281` |
| `docs/params_basis.md` | `acdda73ff487f92b1d6cb7529493df4838107fa87ae758df1cdd98f78b95c883` |
| `docs/event_calendar.csv` | `432e35002073416d173f3e56f29f7b8cf9f51e6f681665e0ecd258406762b3b3` |
| `docs/event_calendar_excluded.csv` | `4453530866931db0598fe0e38150da8ed2cfd983f0f6f11e1ebba391d128a424` |
| `code/p1_build_event_calendar.py` | `265511953bb43b184dccabd502ed8bcecdef37373505deb69f74716ebe4e8caf` |
| `code/p1_fetch_fr_entity_list.py` | `90da0fa7b46496f079844202e7bd56045a5a3fe7c69383bed2fcf3e47ff98cf6` |
| `data/public/fr_bis_entity_list_china_2017_2026.csv` | `38987c2181775e7f37a1a488b096b20722828044a517fd0ed02fefc623c40918` |
| `output/p1_validation_report.md` | `d4e25abb03c0c262dbb6f3aac27588cba2cffee25c39ef7b8252e811436d2e8b` |

## 冻结结果摘要

- 事件日历：`docs/event_calendar.csv`，N = 61（tariff 17、entity_list 40、export_rule 5、uflpa 2），覆盖 2017-08-18 ~ 2026-07-31；同日合并 3 起（2018-08-01、2023-10-17、2024-12-02）。
- 被排除重大动作 23 条留档：`docs/event_calendar_excluded.csv`。
- 校验：9 项全部 PASS（见 `output/p1_validation_report.md`）。

## 团队确认结果（2026-12-27 20:48 UTC+8，书面回复"全部确认"；详见 PROTOCOL §12 确认列）

全部 8 项按原暂定处理生效：

1. 【已确认】"幅度加权"以 tier（1/2/3）度量；
2. 【已确认】Q3 是否补一行"价值池不加暴露筛选"对照（未补前结论限定识别边界）；
3. 【已确认】"剔除最高 30%"与"低三分位"并存时取更严格者（最低三分位）；
4. 【已确认】触发分位 P80（前序 ≥5 起）、建仓 5 批等额、持有期 N=6 月、Buffer 55 分/40% 分位；
5. 【已确认】行业分类用申万一级（缺失以证监会门类补）；
6. 【已确认】市场收益用 CSMAR 综合 A 股日市场回报率（缺失用中证全指 000985）；
7. 【已确认】样本内优化网格：单票 {4%,5%} × 再平衡 {月度,季度}，目标为扣费后 Calmar；
8. 【已确认】佣金双边各 0.025%。

> 确认记录：2026-12-27 20:48（UTC+8）团队回复"全部确认"，PROTOCOL 升版 P1-v1.1（修订记录见 PROTOCOL §13），本表哈希已更新。

## v1.2 修订指纹（2026-12-28 01:25 UTC+8，团队口径澄清 + 两条零成本稳健性）

- 修订性质：**非结果驱动**——修订时点尚未运行任何按 hit 掩码的因子检验/回测；仅 P2 骨架管线验证输出已查看（见 `docs/P1-v1.2.md`）。
- 变更：§5.1 命中规则 = 仅 BIS 实体清单 + UFLPA（名称+合并范围）；E_CAR 定名「实体清单命中 CAR」；17 tariff + 3 纯规则事件贡献 0；月度缺失处理补明；新增稳健性口径 rb_parent / rb_late；§6 并列报告要求；§13 记一行。

| 文件 | SHA256 |
|---|---|
| `docs/PROTOCOL.md` | `437d7898205dbe5e4bbef080bcdfabdadc81d364fc727b7e59e2228b0328f455` |
| `docs/params_basis.md` | `3afbc081cfae5c514df38e44657317dfe93d3f43da22c0d46ca870b3d1cfacbd` |
| `docs/P1-v1.2.md` | `d4f5e01205e1cd1ec9c77c76ca2406c5e553844337f2c1afbaacc8df2b42e9fc` |

> 生效以 git 提交为准（`git log --oneline -- docs/lock_record.md docs/PROTOCOL.md docs/P1-v1.2.md`）。

## v1.3 执行口径确认指纹（2026-12-28 01:50 UTC+8，团队确认）

- 修订性质：**非结果驱动**（已查看 §6 四项检验结果，结论不变；本次仅确认既有规则 §7「候选不足 20 全部买入并留现金」的执行口径，不改任何阈值/参数/检验规则）+ 股息率字段补导口径（数据修复）。
- 变更：§7 组合规则补「候选不足 20 的执行口径」（目标权重 = min(1/n, 5%)、余额现金）；§12 新增第 9 项（团队 2026-12-28 确认）；§13 记 P1-v1.3；params_basis #83–#84；data_compliance 追加补导与更正行。

| 文件 | SHA256 |
|---|---|
| `docs/PROTOCOL.md` | `bbadaa9d9bde886c81951f48933aea8020b811f7eb097d5f4ff6eca759c2c483` |
| `docs/params_basis.md` | `608271eda9d9988dae37668e73b5f641f9701eb7f79fe037c619b3e4067fb7d4` |
| `output/p4_factor_tests.md` | `cb9aa8cb33c00d11fde2c6418f1e6f5f82284845540f277f96fed2ff3175743b` |
| `code/p3_build_pool_fund.py` | `3c10a8a24560c113657a60312e8b0e4c1c0a5a9cf3b0115c8d37e0057d560640` |

> 生效以 git 提交为准（`git log --oneline -- docs/lock_record.md docs/PROTOCOL.md`）。

## v1.4 对照口径确认指纹（2026-12-28 02:35 UTC+8，团队确认）

- 修订性质：**已查看 P5 v1.4 结果后**对**对照定义**的事后修正（消融 A 改为 F 最低三分之一全池等权、对齐 §6 分层构造；旧 30 只口径降为附录；对照 C 保留；中证红利仅基准）。主策略规则、阈值、参数与其余对照构造一律未动。
- 变更：`docs/PROTOCOL.md` §8 增执行口径补注、§12 新增第 10 项、§13 记 P1-v1.4、页眉版本/冻结时刻；`docs/P5-execution-spec.md` §3 改写；`docs/params_basis.md` #96–#97；`code/p5_backtest.py` 新增 `run_quantile_control()` 与附录对照；报告 `output/p5_backtest_report_v1.5.md`（v1.4 报告作废）。

| 文件 | SHA256 |
|---|---|
| `docs/PROTOCOL.md` | `4c779d424cfb2f2ca09f96b90e6199be30a01f220db6b0757b58436510f4dacd` |
| `docs/P5-execution-spec.md` | `b667ed6a1852c8ce0bec7e0746340c2a7a7066ba1502a3090ac6790098f751b6` |
| `docs/params_basis.md` | `87efecca0af7e77767c9fac99072dadb40aee35a39fed1fbf8fac182fd764a53` |
| `code/p5_backtest.py` | `e46fa11f276d6e0db4d5d0ea84226c67812586903a4a8dd8456dca64a8d6ad3b` |
| `output/p5_backtest_report_v1.5.md` | `98f429890186cdd61b27585d66515331e9e347533aac37c03b441e842ed1bef3` |
| `output/p5_metrics_summary.csv` | `d639b9c08bd7bdc59091bfa1d46bc3fac44d4721462636348bb3fbe83e6acde0` |
| `output/p5_appendix_metrics.csv` | `33a6e56d5c3ea201d744f791da490a91b8eb8b4dce21a7957d49536081bfca7e` |

> 生效以 git 提交为准（`git log --oneline -- docs/PROTOCOL.md docs/lock_record.md`）。

## v1.5 §9 推断统计冻结指纹（2026-12-28 03:05 UTC+8；**未改任何规则**）

- 修订性质：**非结果驱动规则修订**——本轮**不改** `docs/PROTOCOL.md`（仍为 P1-v1.4，哈希 `4c779d42…` 不变），只把 §9 条文落到可算口径（`docs/P5-execution-spec.md` §6、`docs/params_basis.md` #98–#104），并新增推断程序与输出。推断完成前，v1.5 回测指标（`p5_metrics_summary` / `p5_appendix_metrics` 哈希与 v1.4 相同，未变）已冻结；推断脚本读取的净值 `p5_nav_daily.csv` 亦为同一版。
- 输出：`output/p5_inference_report.md`（9 节，含 Q3 判定）、`p5_inf_*.csv`（12 表 + 2 draws）、`output/p4_power_mde.csv/.md`、`output/p5_inf_seed_ledger.csv`（12 个 seed：20261227–20261238）。
- 对 `output/p5_backtest_report_v1.5.md` 的改动：仅把第 4 行「仍为试运行」状态行更新为「§9 推断已完成、回撤专章四问未做」（数值与正文未改），故其哈希由 `98f42989…` 变为下表新值；v1.4 段所列哈希仍为当时留档。
- 关键结论（详见报告）：Q3 按 §1 判 **不支持**；SPA 18 个检验无一拒绝；事件块 Bootstrap 命中 CAR 均值区间含 0；三层聚类 CAR t −1.19；BH-FDR 主家族 18 项拒绝 0 项；T=60 的 MDE 显示检验功效严重不足。

| 文件 | SHA256 |
|---|---|
| `docs/PROTOCOL.md`（未改，同 v1.4） | `4c779d424cfb2f2ca09f96b90e6199be30a01f220db6b0757b58436510f4dacd` |
| `docs/P5-execution-spec.md`（增 §6） | `aacc8bb98049a567a7bc96284880f784da8359671d60c27cf42144432b86b6ec` |
| `docs/params_basis.md`（增 #98–#104） | `3754e20caac892a6201babf61c0fc54c379732af00a2f30a3b6684ae993402bd` |
| `code/p5_inference.py` | `374955a6cc8f2996228298b3b2c3d5467dfcc7b5a849837ab488e0f096a9187b` |
| `code/_mk_p5_inference_report.py` | `b7e27833d063efc1c8fa921b8706e6401224972d4987efbaefd008f92b14ea2e` |
| `code/p5_backtest.py`（未改，同 v1.4） | `e46fa11f276d6e0db4d5d0ea84226c67812586903a4a8dd8456dca64a8d6ad3b` |
| `output/p5_metrics_summary.csv`（未改） | `d639b9c08bd7bdc59091bfa1d46bc3fac44d4721462636348bb3fbe83e6acde0` |
| `output/p5_appendix_metrics.csv`（未改） | `33a6e56d5c3ea201d744f791da490a91b8eb8b4dce21a7957d49536081bfca7e` |
| `output/p5_nav_daily.csv` | `70d7ae157139a5e465adddd161564e5826ce5cc3c2fbb3a956970e612f4c7b20` |
| `output/p5_backtest_report_v1.5.md`（第 4 行状态更新） | `f20e9ee435e9da86a2e78c849e13000c1c79d3939aea466d77d78c911981d11d` |
| `output/p5_inference_report.md` | `f895880cc1fb8f3569ca0b736942b6407e556ba0add9267cf082d1f47ac98764` |
| `output/p5_inf_q3_verdict.csv` | `d575c68ef9e9f173f74af9aa699a142161f726b0c40b2ea24110d98840d00c09` |
| `output/p5_inf_bootstrap_car.csv` | `53e1a01f38e1d491b4cb0bbe3b2cf8415718b6b63cdc046b3d3f7c63eaf6e6e2` |
| `output/p5_inf_bootstrap_q3.csv` | `35066caf91a256232f38a8558a9639aed8b56bec430beab023589abb20d1a6d0` |
| `output/p5_inf_spa.csv` | `09aae788fc310aaf88b9bfd3190c3e3f5931b4f5ead19cf00200c01af9c65f65` |
| `output/p5_inf_cluster_car.csv` | `141abe98e0703aa904936b84839638706bf0d9caf9f45ff5ab2ead99f5171b8c` |
| `output/p5_inf_cluster_panel.csv` | `380eb4a3effb865c026e4243a054d087ce692a8c6ae6c52c05ebe58b20c35b37` |
| `output/p5_inf_bhfdr.csv` | `2158da0d1108a5c08c732723da0681064a4253fa6300f18169fe1f44816fb4fc` |
| `output/p5_inf_seed_ledger.csv` | `f9ea02080035d746b04b67d076d62710040f0588392f6ec6ce5c5926d492d443` |
| `output/p4_power_mde.csv` | `931cb2cea500de0fc492cfc93a431623e9f9bcfb86a568ee62821a18910ca3db` |

> 生效以 git 提交为准（`git log --oneline -- docs/lock_record.md`）。

## v1.6 回撤专章冻结指纹（2026-12-28 03:25 UTC+8；**未改任何规则**）

- 修订性质：**非规则修订**——PROTOCOL 未改（仍 P1-v1.4，`4c779d42…`），只把 §8 第 5 条「回撤专章四问（1.5）」落到可算口径（`docs/P5-execution-spec.md` §7、`docs/params_basis.md` #105–#108），新增程序 `code/p5_drawdown.py`、`code/_mk_p5_drawdown_report.py` 与输出 `output/p5_dd_*.csv`、`output/p5_drawdown_report.md`。
- 读法：净值类统计一律用归档 `p5_nav_daily.csv`（哈希同 v1.5 段，未改）；持股/费用由重跑 `p5_backtest` 取得（主策略逐位一致、B–E ≤2.5e-6、A_lowF ≤0.4% 见报告 §6.6）。
- 对 `output/p5_backtest_report_v1.5.md` 的改动：仅更新第 4 行状态行（§9 推断与 §8 回撤专章均已完成，可正式引用，须与两份专项报告并用），数值与正文未改 → 哈希再次更新（下表）。
- 关键结论：① 最大回撤 12.43%（2026-01-23→2026-07-09）**0 个事件窗重叠**（前 5 只个股占 52%、最大行业 14%）；② 相对 C/D 的低回撤主要来自低仓位（均 20.3%，股票腿 MDD 29.80%）+ 2018–2020 空仓时点 + 红利价值风格（C−市场 β=0.50、D−市场 0.13 不显著），**非暴露筛选**（F 分位 0.40、自身 MDD 窗内跌得比 C/D 多）；③ 主策略 MDD 净→毛差 +0.16pp（费用 0.83%）；④ in→out：年化 −2.42pp、MDD +5.96pp、Calmar 比 −0.139；C/D 样本外均改善。

| 文件 | SHA256 |
|---|---|
| `docs/PROTOCOL.md`（未改） | `4c779d424cfb2f2ca09f96b90e6199be30a01f220db6b0757b58436510f4dacd` |
| `docs/P5-execution-spec.md`（增 §7） | `7c864c197dd6a16c36519c27d3671c9dcde2587955385b93cc23abe1ecb29afc` |
| `docs/params_basis.md`（增 #105–#108） | `c159127d15e5f88175b43e76c88217a651d17bdec445f438f2fe37acb9300923` |
| `code/p5_drawdown.py` | `4111695b29f0037f57edfca234029f342c15de2492b2de1d4ffdb45d92ac4554` |
| `code/_mk_p5_drawdown_report.py` | `dc16b729b55417f99aea7becd4e7fd636781547038229966fe3018ab4d37d76e` |
| `output/p5_drawdown_report.md` | `2513ceee1dda90f1e26da830f28baeb5414580996cc7f9bca61a0ed77d930a7d` |
| `output/p5_backtest_report_v1.5.md`（状态行更新） | `1d64fe81839e0ec26cd7c20fe50a8acf7bc5e0a330cfa807dc7178b7513d0110` |
| `output/_p5_dd_run.log` | `b204247c217c481e0c0b3eec3efd649a23c96fde759b70d785bb2354397e8baa` |
| `output/p5_dd_episodes_main.csv` | `36918d760cb96220c60c1079445f346bd2e2a1ff0fa64775c5e843186509698f` |
| `output/p5_dd_maxepisode.csv` | `6228480da294b7ad98a71c4fa3567fc49e61233195ffbd7c247166fd0e72c00c` |
| `output/p5_dd_event_stats.csv` | `1d378ef3199a272d2495262bb945bf64a0319fa035dd857dfa34abf2cf29de7b` |
| `output/p5_dd_attrib_summary.csv` | `557809507cf3c1f1a79d43b5f8af77b83711f863b5ed1ce4c463b98bbbf40684` |
| `output/p5_dd_attrib_stock.csv` | `0c150c286a2454b71cc422039285e48344671bfa303920c1a9bba7317d29d009` |
| `output/p5_dd_attrib_industry.csv` | `5e3f4c788f97a578976cbc88fb0942ed4c19e1bf6dedae518a3edebb9dee49df` |
| `output/p5_dd_exposure.csv` | `58033ffbec8f4e00cab092b4a378fe6106904cb46dc4c1d77cf7431e058e85ee` |
| `output/p5_dd_window_compare.csv` | `59f916e401f12f1d0a7fb83543bf487c05d50ee598e494a32c2014c10a6ed064` |
| `output/p5_dd_style.csv` | `b2d15c482a86dcba2748b4ec1cc37df3f2316a64493310c9ed55763298cbd744` |
| `output/p5_dd_style_summary.csv` | `af406aa583753653fc6a940b79636e16d3d629c4ec79b898c2e5cff7cfedb560` |
| `output/p5_dd_overlap.csv` | `d7b657050a6bb1242def1b9a121f66a1dfed6e9178ab35da503fef895a308171` |
| `output/p5_dd_style_reg.csv` | `e76938f391913d4df0845b968efb36b0501e7c883dcc4a756c68920c497dd9ff` |
| `output/p5_dd_cost.csv` | `52cfcb925bfeef8de7486637b122d91cc37056dfe345ac4e4ce91f815561a24d` |
| `output/p5_dd_oos.csv` | `5e6e75a28ba04ead889f0b128f92981a0a24a008eb7a5125e5677da7a5590024` |

> 注：`p5_dd_cost.csv` 的行 A_lowF 为重跑近似，随 PYTHONHASHSEED 的变动 ≤0.03pp（年化）；其余行由归档净值+成交费用确定。生效以 git 提交为准（`git log --oneline -- docs/lock_record.md`）。

## v1.7 确定性修订重跑冻结指纹（2026-12-28 03:45 UTC+8；**未改任何规则**）

- 修订性质：**实现层确定性修复**（团队 2026-12-28 同意，接 v1.6 §6 披露）——`p5_backtest.py` 对照组/分位组合卖单由 `held - target` 集合迭代改为 `sorted(held - target)`，消除 PYTHONHASHSEED 依赖；**`docs/PROTOCOL.md` 未改**（仍 P1-v1.4，哈希 `4c779d42…`）；阈值/参数/对照定义/检验规则均未改。

- 重跑范围：`p5_backtest.py` → `p5_inference.py` → `p5_drawdown.py` → 三份报告生成器；v1.5/v1.6 段所列哈希为当时留档，**现行有效值以本段为准**。

- 确定性证据：`PYTHONHASHSEED=0` 与 `=1` 两次重跑，`p5_metrics_summary.csv`、`p5_nav_daily.csv`、`p5_appendix_metrics.csv`、`p5_trades_main_c4_Q.csv`、`p5_triggers.csv` SHA256 完全一致；`p5_drawdown.py` 重跑 6 条组合 vs 归档 nav 误差 0.00e+00；证据日志 `output/_p5_bt_run_seed0.log`、`output/_p5_bt_run_seed1.log`。

- 结果变化（全部为微小数值，结论不变）：A_lowF 全期年化 4.11%→4.13%、Calmar 0.1066→0.1069、费用 5.97%→5.98% 期初、均持仓 974.39→974.43，MDD 38.60% 与峰谷日 2018-01-08→2018-10-18 不变；E_highF 仅均持仓 30.200→30.209（年化 2.19%、MDD 48.29% 不变）；主策略（0.94%/12.43%/Calmar 0.076）、B/C/D、基准逐位不变；A_lowF_q1 2.17%、A_lowF_30 −8.89% 不变。§9：Q3 仍「不支持」（dMDD −26.18pp 不变，A 对 95% 区间 [−61.01, −15.69]→[−60.94, −15.68]pp，仍不含 0；dCalmar 8 对照区间仍含 0）、SPA 18 项无一拒绝（full main6 reverse p_RC 0.3775→0.3770、p_stepM 0.3035 不变；最小 p_RC 0.169、最小 p_stepM 0.289 不变）、BH-FDR 主家族拒绝 0（最小 p 0.0325 / 最小 q 0.585 不变）；回撤专章：主策略四问结论与数字全部不变，A 事件窗日均 3.36→3.39bp、成本差 0.48pp 不变。

| 文件 | SHA256 |
|---|---|
| `docs/PROTOCOL.md`（未改） | `4c779d424cfb2f2ca09f96b90e6199be30a01f220db6b0757b58436510f4dacd` |
| `docs/P5-execution-spec.md` | `bcb110526dd2c7284bdc2d9fc8c8da160e507ea0607cf48a6b315aab72324659` |
| `docs/params_basis.md` | `44903525d26e06cb42f4e517b4615f1815dcb42a96c212c51b855e478949b0c7` |
| `code/p5_backtest.py` | `18c4eb7d83560c5d1f795a91a9adb02e01133c20a3cd59bdd11fc2a5f92d46ed` |
| `code/p5_inference.py` | `374955a6cc8f2996228298b3b2c3d5467dfcc7b5a849837ab488e0f096a9187b` |
| `code/p5_drawdown.py` | `90451efd202119ed2d0abcb108088d47f49ed34c86b8407e562b9d96de7bdcb4` |
| `code/_mk_p5_report_v15.py` | `45e8ce1b4e4889136fe482fcf6d1de2854366e33b8bb2f0ee0b1e29bc8dba28b` |
| `code/_mk_p5_inference_report.py` | `b7e27833d063efc1c8fa921b8706e6401224972d4987efbaefd008f92b14ea2e` |
| `code/_mk_p5_drawdown_report.py` | `f82dc00a114907eecacfa17327f86b561513c8950d4ce78a04e28f3bd4d1ab3d` |
| `output/p5_grid_summary.csv` | `42b47ed707708e22e093c396bcd6c3111c62ccc20524b85b5062d987decd4e81` |
| `output/p5_metrics_summary.csv` | `9c7ca58fa881fcbd7d95175f71cdb3fff8742962a7bb720f1df47daf05db5f9a` |
| `output/p5_appendix_metrics.csv` | `96cb4659e0b79fbf7d207cd8751ec0ae78a7b67a2445aa531dde8692d0b21417` |
| `output/p5_nav_daily.csv` | `645f4ac655125e43852ca77cd1fd8227b72fd9696e7340812868583e70c38217` |
| `output/p5_main_holdings_daily.csv` | `2d21dff87a32570b3ea32acbbb1914d740986b9cdb219f90a106e54c8d8445c8` |
| `output/p5_trades_main_c4_Q.csv` | `fcef42bd848052f0e0688e707bc9796b0f6c5a0f66d81a9a22fec3372523ca6b` |
| `output/p5_triggers.csv` | `366777898936f2528b70916229d6ae44d41a8ba5c7dc21fd3afe39be02dc1f10` |
| `output/p5_backtest_report_v1.5.md` | `d14586e5032557039296cadf431e41b635939491ee2f1f11bf3296a23288ec6d` |
| `output/p5_inference_report.md` | `576c6559ad75da7a80dd79772e536ee089094c6f99da45a7b1905efad07928a1` |
| `output/p5_drawdown_report.md` | `38cbd0c20a12fde7299753fc47bd19d703361bb5fee4b6c1a2464a3841c53a28` |
| `output/p4_power_mde.csv` | `0402c6ef8db9cfae90388a16e7977b84f02b228e05874c8559b966c128501ccf` |
| `output/p4_power_mde.md` | `94d6ea39c7fed343d1e667aaee4814858c7caa077d422cb50739bd5abb7a3d7b` |
| `output\p5_inf_bhfdr.csv` | `0f3c14f964f607df4ac083ffd36955ea0132cd26b9f6f123f2d2de95cbc400df` |
| `output\p5_inf_bhfdr_sens.csv` | `750669accb0e9cd0e790594ba677d86218675a0041d634b2ee5862c2c5474233` |
| `output\p5_inf_bootstrap_car.csv` | `53e1a01f38e1d491b4cb0bbe3b2cf8415718b6b63cdc046b3d3f7c63eaf6e6e2` |
| `output\p5_inf_bootstrap_car_draws.csv` | `54646422219d2403da794e8c15b4b2fd898546c20093c89222cd4b031ccd7aa8` |
| `output\p5_inf_bootstrap_q3.csv` | `c9668ff4cf49cb0317ccd8df9ddc0f7927cf5016fd05546673b656a1b6975b4f` |
| `output\p5_inf_bootstrap_q3_draws.csv` | `94853d4e763cb57adac9731e7cdb5ce1155ec79c8e966e9d8f530396a46817d9` |
| `output\p5_inf_cluster_car.csv` | `141abe98e0703aa904936b84839638706bf0d9caf9f45ff5ab2ead99f5171b8c` |
| `output\p5_inf_cluster_panel.csv` | `380eb4a3effb865c026e4243a054d087ce692a8c6ae6c52c05ebe58b20c35b37` |
| `output\p5_inf_diff_monthly.csv` | `bed0b363f8d62be77d50fdbb1c2f7d8b3c7dcf0321f0d9248f9bb9ed77c34df5` |
| `output\p5_inf_q3_verdict.csv` | `60a5fa59cda6a34ebfe366f4458d700939863052977987e1d464de110b7e88c4` |
| `output\p5_inf_seed_ledger.csv` | `f9ea02080035d746b04b67d076d62710040f0588392f6ec6ce5c5926d492d443` |
| `output\p5_inf_spa.csv` | `39e178a85dd2aa6b18da34e38b643dbca82101a5d10c54dc0555cd86bdcc24e6` |
| `output\p5_inf_spa_members.csv` | `e65e09f92e287a2043783de50053a6b9cd49d72365bb3b5f698ea5aae29bbe46` |
| `output\p5_dd_attrib_industry.csv` | `5e3f4c788f97a578976cbc88fb0942ed4c19e1bf6dedae518a3edebb9dee49df` |
| `output\p5_dd_attrib_stock.csv` | `0c150c286a2454b71cc422039285e48344671bfa303920c1a9bba7317d29d009` |
| `output\p5_dd_attrib_summary.csv` | `557809507cf3c1f1a79d43b5f8af77b83711f863b5ed1ce4c463b98bbbf40684` |
| `output\p5_dd_cost.csv` | `d3539bd0c212ec51b31a03179012af63140042e4f850ea602e431717cefc36b3` |
| `output\p5_dd_episodes_main.csv` | `36918d760cb96220c60c1079445f346bd2e2a1ff0fa64775c5e843186509698f` |
| `output\p5_dd_event_stats.csv` | `6a285cac0c09b3d4c9771a61c19e9c4a3dd05481e260626644e38efd49ddae8e` |
| `output\p5_dd_exposure.csv` | `58033ffbec8f4e00cab092b4a378fe6106904cb46dc4c1d77cf7431e058e85ee` |
| `output\p5_dd_maxepisode.csv` | `56a46575c0ed7958a5601b0804ae6b4cad4e6361935c49240d4d292efc0e5bf0` |
| `output\p5_dd_oos.csv` | `4691330b7298f213a8e3d2952d32261a02cb10795d5e1a0e901ecf68d3bdc1b0` |
| `output\p5_dd_overlap.csv` | `d7b657050a6bb1242def1b9a121f66a1dfed6e9178ab35da503fef895a308171` |
| `output\p5_dd_style.csv` | `5216740d06f528c74c434e1d80c248cb511ce09531485d8ada61f8b982b69159` |
| `output\p5_dd_style_reg.csv` | `3dab1accbb398b66dbe7997b300e0da2930cdd87b71e9b569cd5fcc72b0738e5` |
| `output\p5_dd_style_summary.csv` | `af406aa583753653fc6a940b79636e16d3d629c4ec79b898c2e5cff7cfedb560` |
| `output\p5_dd_window_compare.csv` | `8be00af6195db32e5e3866cd68210016799b1d65683798b56414cd41cc4893c7` |
| `output/_p5_bt_run_seed0.log` | `2466479bac4d6af06d73ec049955b30443c0b62dafb68aa5bf3c47203ad039c5` |
| `output/_p5_bt_run_seed1.log` | `625afbeca1d9ba2edbb6c21fb6eb6c56cf64e2acca44171e9549e838becbf98c` |
| `output/_p5_inf_run.log` | `bb0ce6615ab6532f6e35ba8203f0c98f740e44c5d392291b51b83702f6f296b6` |
| `output/_p5_dd_run.log` | `93aa4611136476652a8fa1272ba49891b659498e2b41f4d23338620f0ab2175e` |

> 生效以 git 提交为准（`git log --oneline -- docs/lock_record.md`）。

## v1.8 GE（§5.3）与 P4 报告刷新冻结指纹（2026-12-28 14:15 UTC+8；**未改任何规则**）

- 范围：**GE（§5.3 静态暴露）** 构建 + 分跑四项检验（`p3_build_ge.py` → `p4_ge_tests.py`），并把 `output/p4_factor_tests.md` 刷新为 PIT 股息率修复后（#93–#95）的数字（生成器 `_mk_p4_report.py` 现取全部数字）。

- **`docs/PROTOCOL.md` 未改**（仍 P1-v1.4，哈希 `4c779d42…`）；阈值、参数、对照定义、检验规则均未改；GE 按 §5.3/§6 原文**不进 F、不进候选池、不进 P5 主策略**，仅作单因子分跑与边际贡献描述。

- GE 口径：OFDI 主表 + FN_Fn048 补充、年报次年 05-01 / 中报当年 09-01 保守 PIT、占比截 [0,1]；2,799 个地区写法 → 409 个可解析目的地映射 44 国 `GPRC_XXX`，篮子等权展开、无列与残余记 GLOBAL；`proxy_level` 1=自有拆分 6.6% / 2=行业→全市场代理 93.4%；`P_d` 取形成年 Y 的 **Y−1 年**年度均值、GPRC 按 2000–2025 均值归一为 100 基期（#110–#113）。

- GE 产出与结果：`data/processed/p3_ge_monthly.csv` 101 月 × 212,320 股票月（3,415 只；z 有效 206,277），占测试池 64.5%；IC +0.008（t 1.925，100 月）、Q5−Q1 +0.15%/月（t 1.129）、正交后 ln 市值 +0.011（t 3.199）/全 6 个 +0.011（t 2.873）、时变无一段 \|t\|>1.96、与 F 月内相关 0.011 → **未达 §1 阈值，不作确认结论**。

- P4 主检验（刷新后）：F_main IC +0.003（t 0.758，104 月）、Q5−Q1 +0.10%/月（t 0.867）、正交 0/6（最大 t 1.096）、E_CAR 对 ln 市值 −0.041（t −2.562，1/6）、2023–26 IC +0.009（t +2.14，44 月）→ 按 §1 **Q1 不支持、Q2 不独立**；候选池 6.6 只/月（105 月中 3 个月为 0）。

| 文件 | SHA256 |
|---|---|
| `docs/PROTOCOL.md`（未改） | `4c779d424cfb2f2ca09f96b90e6199be30a01f220db6b0757b58436510f4dacd` |
| `docs/params_basis.md` | `8f752928a0eb5c26f71b799c6bc56d4d78f6d858df28a1c8d2e7ee8619e211ff` |
| `code/p3_build_ge.py` | `10bb7e9a304a57b256047ddf68d5b0cad0cd2cd79447926a4136e34088d16854` |
| `code/p4_ge_tests.py` | `e3c52e4d734edd83c905cccf1503a8bc51c00f0b5f8c279affb5fb4da20b9fa6` |
| `code/_mk_p4_report.py` | `619e68102f6e9adb47afc70f9fee9f76cb7dc53003cc7f47c3aa74b4c6739f98` |
| `data/processed/p3_ge_monthly.csv` | `29735b25c940b0d02955a9965fa072a1bca8f7e331a20d03e82851cd5a9e2b18` |
| `data/processed/p3_gpr_country_annual.csv` | `9dba6f920a0676115fe4bfd08fa65504be6753a1b545abd1a7f0968ed92608e2` |
| `output/p3_ge_area_class.csv` | `670eea0739c4ceca8f13cfaea551b70830e77b02abb86e7452d991a6108591c8` |
| `output/p3_ge_coverage.csv` | `19190dcf8f86f4e4da7744eb6c885d17f9df0da7cb8e6ef7831579c4667a91e8` |
| `output/p3_ge_summary.csv` | `bfa85f09f9b1628489663f52f48594989c09f1864fc7b6913f0eae37842ee233` |
| `output/p4_factor_tests.md` | `9935e6d120e27f0063f4f33ddf30c46251df312a64ceb9f21ba9b546e9ec8395` |
| `output\p4_ge_corr_monthly.csv` | `cb2af9abecbe52752862189441a439ec1e234f2db8315b05c8fc8ab8249447c4` |
| `output\p4_ge_ic_series.csv` | `e3f76bc63aec19ff6860dbe342825c501bbee52030a6bde0d7d76e7fc8ee44a1` |
| `output\p4_ge_ic_summary.csv` | `44c32817641e554fa80eef2c2879ac4d24d67f5e240b6a60c77356d6310ea18c` |
| `output\p4_ge_layer_ls_series.csv` | `e2008d4fcdb6de16f1a36e4a27a727e3a68f9fad36a98e36f3be63ddc1235c03` |
| `output\p4_ge_layer_ls_summary.csv` | `d11960a4e00e1249b78fe509e1a40f78f196535ebcffcc16466c7ac0b6122338` |
| `output\p4_ge_layer_monotonic.csv` | `db92f091fce97c094ef255fd0756a36ea28e9057b25ca5389705590f43356073` |
| `output\p4_ge_layer_summary.csv` | `129a3ab82a8de73dbac6b49b073331b08bc97b86b971a93ec3699fb919c822df` |
| `output\p4_ge_orth_summary.csv` | `9e9e5cf54297a91f341d439cb64871f614728dbe7c3dd9a973da785f2a8c625f` |
| `output\p4_ge_subperiod_summary.csv` | `f7a56556e6ea4b60e8cc5b6fd4af49028c9e1ff4299568c843711384046bad28` |
| `output\p4_ge_summary.csv` | `40695dd9c545011131eb436b63cbba98974049ebb3f53062120f9e1191721067` |
| `output/p4_ic_summary.csv` | `aea9c39b136bc36767a0e94bc5aae4aa7564ba48cdccc85efa15ee7a2fb0820a` |
| `output/p4_ic_series.csv` | `3b45fd10e929a9a5a0a076ff13166257980b1c094c49a5abdc2d3f133153119b` |
| `output/p4_layer_summary.csv` | `7aa75d3f4824cad3ec6062d99c40a42fb431297edec3b83ea7fb30d2188ff7b4` |
| `output/p4_layer_ls_summary.csv` | `dfe458999d147d0892a8b399c4cdc2727ee6dedd0d745a9551513a4210fa993e` |
| `output/p4_layer_ls_series.csv` | `364a6fba24d1d3e62ddcb843f86a31764efcafe522234bd8034bebc8fe562e0b` |
| `output/p4_layer_monotonic.csv` | `d345915cbba9f696111784778fd104e5261be3cdbfc640c95b68a89e6eecffb7` |
| `output/p4_orth_summary.csv` | `05bed4f4daa336fe7f856bc3e5eb3da11d12266201fcbac790e1bc54dd92c368` |
| `output/p4_subperiod_summary.csv` | `467c634ff8ddea34b2b363d15c76c4c629124c61477726fbaff2320996dcdc31` |
| `output/p4_value_pool_summary.csv` | `9a9c8e15a4635eb1153e7bbb210c2ac2fe036765cba046a532923b7e822fb21b` |
| `output/p4_test_coverage.csv` | `413cdd4d665d496e7fb0e8b2e94316622b9d8e7a32716b2b2a5f1f87e8c21be1` |
| `output/p4_power_mde.csv` | `0402c6ef8db9cfae90388a16e7977b84f02b228e05874c8559b966c128501ccf` |
| `output/p4_power_mde.md` | `94d6ea39c7fed343d1e667aaee4814858c7caa077d422cb50739bd5abb7a3d7b` |
| `output/_p3_ge_run.log` | `b56a4ae10bb2f2ee7235f2404df701c8850aaf5309f37c3ce932c45d56d6887d` |
| `output/_p4_ge_run.log` | `b7db22e6bd7906cbedebab59843aa7ce357ce23cade6e579431842dc07cc2585` |

> 生效以 git 提交为准（`git log --oneline -- docs/lock_record.md`）；v1.5–v1.7 段为历史留档，P5 相关现行哈希仍以 v1.7 为准（本次未触 P5 任何文件）。

## v1.9 P4/P5 合并正式提交稿冻结指纹（2026-12-28 14:40 UTC+8；**未改任何规则、未重算任何数字**）

- 范围：把 P4 因子检验、P5 回测 v1.5、§9 统计推断、§8 回撤专章四份报告合并为单一课程项目三正式提交稿（Word），走 workbuddy-docx 三段链路：Stage1 组织稿 → Stage2 单个完整 HTML → Stage3 `convert_doc.py` 转 DOCX。

- **未改任何数据/脚本/规则**：`docs/PROTOCOL.md` 仍 `4c779d42…`；`code/` 全部未动；`data/processed/` 未动；四份阶段报告 md 未动；`docs/params_basis.md` 仅追加 #115（呈报层记录）。

- 数字一致性：全部取自冻结输出（`p4_*.csv` / `p5_metrics_summary.csv` / `p5_inf_*.csv` / `p5_dd_*.csv` 及四份阶段报告），未重算、未四舍五入修饰；Q1/Q2/Q3 判定与 §8 四问结论与阶段报告逐字一致（Q1 不支持、Q2 不独立、Q3 不支持、回撤非暴露驱动）。

- 负面前置披露：摘要 es-card 四条判定与 1.3 节三项修正（股息率 PIT 重建 v1.2–1.3、消融 A 口径修订 P1-v1.4、v1.7 sorted 修复）置于正文之前并注明未改阈值/规则。

- 门禁：`review_html.py --genre business-report --require-page-furniture` → **passed，score 100**（design_token_compliance / structural_integrity / typographic_quality / genre_fit / decoration_usage / security / native_charts 七维均 100，issues 空）；`convert_doc.py --require-page-furniture` → `success=true`，preflight passed、verify passed（content total 340 / missing 0、toc 44/44 heading_style_bound、cover_toc_sectioned=true、body_start1=true、charts 0），仅 1 条 HTML5 标签容错告警（Gumbo 自动修复 `<section>/<nav>`，无内容丢失）。

| 文件 | SHA256 |
|---|---|
| `output/p4p5-final/sources/materials_digest.md` | `0658d5df76c7247af2dc00a4e24ee5f93dff507ac303afa4d05aea0459adfaae` |
| `output/p4p5-final/stage1/organized_draft.md` | `108220f271f3033a8e3a7ee9bb53cfef12505cbbcaa0b4198611308da2f6c2e8` |
| `output/p4p5-final/stage2/formatted-地缘政治风险暴露与A股定价_正式提交稿.html` | `5bcc375c92fd0aafb92457de167e63c7beac84a278344551476ca70af70637d8` |
| `output/p4p5-final/stage2/review.json` | `f411d754d8838c3e88fcbae56af6c1ef402ad0cf952210f71f3b137c4289b257` |
| `output/p4p5-final/stage3/地缘政治风险暴露与A股定价_正式提交稿.docx` | `c9817b1586a7e8f5fc3981f79c96ad3255df9ca9fd7df00c2381f2922cad4cf6` |

> 生效以 git 提交为准；本次未触 P4/P5 任何数据、脚本、报告或 PROTOCOL，v1.7 / v1.8 段哈希仍为现行。

## v1.10 v2.0 报告重排（五段式 + 模板视觉 + 图文，HTML + PDF）（2026-12-28 15:05 UTC+8；**未改任何数据/规则、未重算任何数字**）

- 范围：应团队要求，将提交稿改为「营销方案/项目报告」五段式结构（背景 / 目标 / 方法 / 结论与建议 / 引用与合规），参照模板《模板示例10页研究稿.pdf》的视觉（青绿+橙红双色调、大数字卡片、图表密集、页眉页脚、图注/表注），新增图片（不再通篇文字），交付 HTML + PDF 两个版本。

- **未改任何数据/脚本/规则**：`docs/PROTOCOL.md` 仍 `4c779d42…`；`code/` 仅新增图表脚本 `_mk_final_report_charts.py`（只读冻结数据画图）；`data/processed/`、四份阶段报告 md 均未动；`docs/params_basis.md` 仅追加 #116。

- 图表（真实数据，红涨绿跌约定）：fig1 净值曲线（p5_nav_daily.csv）、fig2 累计 IC（p4_ic_series.csv）、fig3 五分组年化（p4_layer_summary.csv）、fig4 回撤窗口、fig5 MDE 对比、fig6 样本内外；全部数字取自冻结输出，未重算。

- 引用与合规：数据来源表（CSMAR 各子库 + Iacoviello GPR / FRED / policyuncertainty.com / Federal Register / DHS / 中证指数，各带时间范围）+ 参考资料 7 条 + 合规说明 + 局限披露 + 可复现性 + AI 参与说明。

- 交付：PDF 由 Edge headless `--print-to-pdf` 导出，17 页（封面 + 目录 + 10 章，内容完整无截断）。

| 文件 | SHA256 |
|---|---|
| `output/p4p5-final/report_v2.html` | `9962aec21750cf8ef112570f40cd23ab7a2dee1095d72c93b2d656fd6f3b24ea` |
| `output/p4p5-final/地缘政治风险暴露与A股定价_研究报告.pdf` | `4a22898394bb6bdfba1315989a73aed343b491a26df0c3873574c1cd536e0273` |
| `code/_mk_final_report_charts.py` | `9d24339c3c32d06dc7d892b3b5d60a14a120bdf947ca481f0f492bb00e82acc0` |
| `output/p4p5-final/assets/fig1_nav.png` | `fad8cdebb3b977c6800d77157136323044861270303ac96fb7e5304b8356e9cd` |
| `output/p4p5-final/assets/fig2_ic.png` | `671ce4e862acce9bb5967b0a94848ba63de55f04adccd57a43c0d434b77ab8d0` |
| `output/p4p5-final/assets/fig3_quintile.png` | `7cc5f1d1e2f966539b04c29d5e6be2b31d2b14f9b86188053a9b82eece5b09b6` |
| `output/p4p5-final/assets/fig4_drawdown_window.png` | `9b710a7dc1defe8ae9ad784a86a838f209377170299ab5bbba4777f6214a8616` |
| `output/p4p5-final/assets/fig5_mde.png` | `a472a70d9f58bda86ea29a2a10cf3d0049728817a01956cd957b99986f897dfd` |
| `output/p4p5-final/assets/fig6_oos.png` | `370fe702bff56c662b94e271365e2ce87e3553f21ee7311763a5b676b82da58f` |

> 生效以 git 提交为准；本次未触 P4/P5 任何数据、脚本、报告或 PROTOCOL，v1.7 / v1.8 段哈希仍为现行。
