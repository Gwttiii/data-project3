# -*- coding: utf-8 -*-
"""
P3 / 步骤 C：hit 映射表（实体清单 + UFLPA）  —— 人工裁定 + 数据核验

规则
----
hit(i,e)=1 当且仅当：
  (a) 上市公司 i 本身出现在该事件实体清单/UFLPA 该批次（finder 名称=公司法定英文名/曾用名/拼音法定名）；或
  (b) 上市公司 i 的"合并报表子公司"出现在该批次（同花顺 F10 参股控股表：是否报表合并=是）。
依据：PROTOCOL §5.1。

本文件每条记录给出：事件、股票、持有层级（parent/sub）、中文名、FR 条目名（子串定位）、证据。
函数 verify() 对每条记录做三项自动核对：
  1) 事件是否存在该 FR/UFLPA 条目（子串定位，定位不到 → FAIL）；
  2) 若 holder_type=sub：同花顺参控股表中该子公司是否存在且 是否报表合并=是（找不到 → ckg_missing，标低置信/人工知识）；
  3) 公司是否在日度收益面板中（in_panel）。

冻结：生成后用 code/p3_freeze_hits.py 存 sha256。
"""
import os
import re
import json
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (event_id, Stkcd, holder_type, holder_cn, fr_substr, note)
E = [
    # ---------------- E06 2018-08-01 ----------------
    ("E06", "600990", "parent", "四创电子", "Anhui Sun-Create Electronics", "公司名在列（Anhui Sun-Create Electronics）"),
    ("E06", "600990", "sub", "安徽博微长安电子有限公司", "Anhui Bowei Chang An", "子公司博微长安在列"),
    ("E06", "688375", "parent", "国博电子", "Nanjing Guobo Electronic", "曾用英文名 南京国博电子有限公司；IPO 前法定主体一致"),
    # ---------------- E13 2019-08-14 ----------------
    ("E13", "003816", "sub", "中广核研究院有限公司", "China Nuclear Power Technology Research Institute", "子公司中广核研究院在列"),
    ("E13", "003816", "sub", "苏州热工研究院有限公司", "Suzhou Nuclear Power Research Institute", "子公司苏州热工研究院在列"),
    # ---------------- E16 2019-10-09 ----------------
    ("E16", "002236", "parent", "大华股份", "Dahua Technology", "公司名在列"),
    ("E16", "002415", "parent", "海康威视", "Hikvision", "公司别名在列（Hikvision）"),
    ("E16", "002230", "parent", "科大讯飞", "IFLYTEK", "公司英文名在列"),
    ("E16", "300188", "parent", "美亚柏科", "Xiamen Meiya Pico Information", "公司名在列（现名国投智能）"),
    # ---------------- E19 2020-06-05 ----------------
    ("E19", "688327", "parent", "云从科技", "CloudWalk Technology", "公司名在列"),
    ("E19", "002042", "sub", "阿克苏华孚色纺有限公司", "Aksu Huafu Textiles", "子公司阿克苏华孚色纺在列"),
    ("E19", "600498", "sub", "南京烽火星空通信发展有限公司", "Nanjing FiberHome Starrysky", "子公司南京烽火星空在列"),
    ("E19", "300367", "parent", "网力退", "NetPosa", "公司别名在列（NetPosa）"),
    # ---------------- E20 2020-07-22 ----------------
    ("E20", "002456", "sub", "南昌欧菲光电技术有限公司", "Nanchang O-Film Tech", "子公司南昌欧菲光电在列"),
    ("E20", "000521", "parent", "长虹美菱", "Hefei Meiling", "公司前身名 合肥美菱/HEFEI MEILING 在列"),
    ("E20", "603680", "parent", "今创集团", "KTK Group", "公司英文名在列（KTK Group）"),
    ("E20", "603133", "parent", "退市碳元", "Tanyuan Technology", "公司英文名在列（Tanyuan Technology）"),
    ("E20", "300676", "sub", "北京六合华大基因科技有限公司", "Beijing Liuhe BGI", "子公司北京六合华大在列"),
    # ---------------- E21 2020-08-27 ----------------
    ("E21", "601800", "sub", "中交疏浚(集团)股份有限公司", "China Communications Construction Company Dredging Group", "子公司中交疏浚在列"),
    ("E21", "601800", "sub", "中交第二航务工程局有限公司", "China Communications Construction Company Second Navigation Engineering Bureau", "子公司中交二航局在列"),
    ("E21", "002465", "parent", "海格通信", "Guangzhou Haige Communication Group", "公司名在列"),
    # ---------------- E23 2020-12-18 ----------------
    ("E23", "688981", "parent", "中芯国际", "Semiconductor Manufacturing International Corporation (SMIC)", "公司名在列"),
    ("E23", "688981", "sub", "中芯国际集成电路制造(北京)有限公司", "Semiconductor Manufacturing International (Beijing) Corporation", "子公司中芯北京在列"),
    ("E23", "688981", "sub", "中芯国际集成电路制造(上海)有限公司", "SMIC Semiconductor Manufacturing (Shanghai)", "子公司中芯上海在列"),
    ("E23", "688981", "sub", "中芯国际集成电路制造(深圳)有限公司", "Semiconductor Manufacturing International (Shenzhen) Corporation", "子公司中芯深圳在列"),
    ("E23", "688981", "sub", "中芯国际集成电路制造(天津)有限公司", "Semiconductor Manufacturing International (Tianjin) Corporation", "子公司中芯天津在列"),
    ("E23", "601800", "parent", "中国交建", "China Communications Construction Company Ltd", "公司名在列"),
    ("E23", "600685", "sub", "中船黄埔文冲船舶有限公司", "CSSC Huangpu Wenchong Shipbuilding", "子公司黄埔文冲在列"),
    ("E23", "688820", "parent", "盛合晶微", "SJ Semiconductor", "公司英文名在列"),
    ("E23", "600100", "sub", "同方威视技术股份有限公司", "Tongfang NucTech Technology", "子公司同方威视在列"),
    # ---------------- E25 2021-07-12 ----------------
    ("E25", "300353", "parent", "东土科技", "Kyland Technology", "公司名在列"),
    ("E25", "300603", "parent", "立昂技术", "Leon Technology", "公司名在列"),
    ("E25", "300747", "parent", "锐科激光", "Wuhan Raycus Fiber Laser Technologies", "公司名在列"),
    ("E25", "603660", "parent", "苏州科达", "Suzhou Keda Technology", "公司名在列"),
    ("E25", "300588", "parent", "熙菱信息", "Xinjiang Sailing Information Technology", "公司名在列"),
    ("E25", "688207", "parent", "格灵深瞳", "Beijing Geling Shentong Information Technology", "公司法定中文名拼音在列"),
    # ---------------- E26 2021-11-26 ----------------
    ("E26", "300672", "parent", "国科微", "Hunan Goke Microelectronics", "公司名在列"),
    ("E26", "688027", "parent", "国盾量子", "QuantumCTek Co., Ltd", "公司名在列"),
    ("E26", "688027", "sub", "上海国盾量子信息技术有限公司", "Shanghai QuantumCTek", "子公司上海国盾在列"),
    ("E26", "000938", "sub", "新华三半导体技术有限公司", "New H3C Semiconductor Technologies", "孙公司新华三半导体在列（合并=是）"),
    # ---------------- E27 2021-12-17 ----------------
    ("E27", "600501", "parent", "航天晨光", "Aerosun Corporation", "公司英文名在列"),
    ("E27", "300474", "parent", "景嘉微", "Changsha Jingjia Microelectronics", "公司名在列"),
    ("E27", "603678", "parent", "火炬电子", "Fujian Torch Electron Technology", "公司名在列"),
    ("E27", "600967", "parent", "内蒙一机", "Inner Mongolia First Machinery Group", "公司名在列"),
    ("E27", "600487", "parent", "亨通光电", "Jiangsu Hengtong Optic-Electric", "公司名在列"),
    ("E27", "600487", "sub", "江苏亨通华海科技股份有限公司", "Jiangsu Hengtong Marine Cable Systems", "子公司亨通华海在列"),
    ("E27", "600522", "sub", "中天科技海缆股份有限公司", "Zhongtian Technology Submarine Cable", "子公司中天海缆在列"),
    ("E27", "002415", "sub", "杭州海康微影传感科技有限公司", "Hangzhou Hikmicro Sensing Technology", "创新业务子公司海康微影在列（同花顺表未列全，知识核实）"),
    # ---------------- E29 2022-06-28 ----------------
    ("E29", "300065", "parent", "海兰信", "Beijing Highlander Digital Technology", "公司名在列"),
    ("E29", "300065", "sub", "三沙海兰信海洋信息科技有限公司", "Sansha Highlander Marine Information", "子公司三沙海兰信在列"),
    # ---------------- E31 2022-12-16 ----------------
    ("E31", "002383", "parent", "合众思壮", "Beijing UniStrong Science", "公司名在列"),
    ("E31", "688256", "parent", "寒武纪", "Cambricon Technologies Corporation", "公司名在列"),
    ("E31", "688631", "parent", "莱斯信息", "Nanjing LES Information Technology", "公司名在列"),
    # ---------------- E33 2023-03-02 ----------------
    ("E33", "688047", "parent", "龙芯中科", "Loongson Technology", "公司英文名在列"),
    ("E33", "688702", "parent", "盛科通信", "Suzhou Centec Communications", "公司名在列"),
    ("E33", "300676", "sub", "BGI Tech Solutions (Hong Kong) Co., Ltd.", "BGI Tech Solutions (Hongkong)", "孙公司 BGI Tech Solutions HK 在列"),
    # ---------------- E39 2023-10-17 ----------------
    ("E39", "688795", "parent", "摩尔线程", "Moore Thread Intelligent Technology (Beijing)", "公司名在列"),
    ("E39", "688795", "sub", "摩尔线程智能科技(成都)有限责任公司", "Moore Thread Intelligent Technology (Chengdu)", "子公司摩尔线程成都在列"),
    # ---------------- E43 2024-05-09 ----------------
    ("E43", "002151", "parent", "北斗星通", "Beijing BDStar Navigation", "公司名在列"),
    ("E43", "002413", "parent", "雷科防务", "Beijing Leike Defense Technology", "公司名在列"),
    ("E43", "688568", "parent", "中科星图", "GEOVIS Technology", "公司英文名在列"),
    ("E43", "688568", "sub", "中科星图空间技术有限公司", "Zhongke Xingtu Space Technology", "子公司中科星图空间技术在列"),
    # ---------------- E45 2024-08-27 ----------------
    ("E45", "002583", "parent", "海能达", "Hytera Communications", "公司名在列"),
    # ---------------- E48 2024-12-02 ----------------
    ("E48", "688082", "parent", "盛美上海", "ACM Research (Shanghai)", "公司名在列"),
    ("E48", "688082", "sub", "盛帷半导体设备(上海)有限公司", "Shengwei Semiconductor Equipment (Shanghai)", "子公司盛帷在列"),
    ("E48", "688082", "sub", "盛美半导体设备无锡有限公司", "Shengmei Semiconductor Equipment Wuxi", "子公司盛美无锡在列"),
    ("E48", "688082", "sub", "盛美半导体设备(北京)有限公司", "Shengmei Semiconductor Equipment (Beijing)", "子公司盛美北京在列"),
    ("E48", "688729", "parent", "屹唐股份", "Beijing E-Town Semiconductor Technology", "公司名在列"),
    ("E48", "301269", "parent", "华大九天", "Beijing Huada Jiutian Technology", "公司名在列"),
    ("E48", "301269", "sub", "成都华大九天科技有限公司", "Chengdu Huada Jiutianke", "孙公司成都华大九天在列"),
    ("E48", "301269", "sub", "上海华大九天信息科技有限公司", "Shanghai Huada Jiutian Information", "子公司上海华大九天在列"),
    ("E48", "301269", "sub", "西安华大九天科技有限公司", "Xi'an Huada Jiutian Technology", "子公司西安华大九天在列"),
    ("E48", "301269", "sub", "南京华大九天科技有限公司", "Nanjing Huada Jiutianke", "孙公司南京华大九天在列"),
    ("E48", "688200", "parent", "华峰测控", "Beijing Huafeng Test & Control Technology", "公司名在列"),
    ("E48", "688200", "sub", "华峰测控技术(天津)有限责任公司", "Huafeng Test & Control Technology (Tianjin)", "子公司华峰测控天津在列"),
    ("E48", "002371", "parent", "北方华创", "Naura Technology Group", "公司名在列"),
    ("E48", "002371", "sub", "北京北方华创微电子装备有限公司", "Beijing Naura Microelectronics Equipment", "子公司北方华创微电子在列"),
    ("E48", "688361", "parent", "中科飞测", "Beijing Skyverse Technology", "公司名在列（Skyverse）"),
    ("E48", "688361", "sub", "上海中科飞测半导体科技有限公司", "Shanghai Skyverse Semiconductor Technology", "子公司上海中科飞测在列"),
    ("E48", "688361", "sub", "北京中科飞测科技有限公司", "Beijing Skyverse Technology", "子公司北京中科飞测在列"),
    ("E48", "688361", "sub", "广州中科飞测科技有限公司", "Guangzhou Skyverse Technology", "子公司广州中科飞测在列"),
    ("E48", "603690", "sub", "至一高纯电子材料(上海)有限公司", "Zhiyi High Purity Electronic Materials", "子公司至一高纯在列"),
    ("E48", "603690", "sub", "至微半导体(上海)有限公司", "Zhiwei Semiconductor (Shanghai)", "子公司至微半导体在列"),
    ("E48", "603690", "sub", "上海至纯系统集成有限公司", "Shanghai Zhichun System Integration", "子公司上海至纯系统集成在列"),
    ("E48", "603690", "sub", "江苏至纯系统集成有限公司", "Jiangsu Zhichun System Integration", "孙公司江苏至纯系统集成在列"),
    ("E48", "603690", "sub", "上海至纯精密制造有限公司", "Shanghai Zhichun Precision Manufacturing", "子公司上海至纯精密制造在列"),
    ("E48", "603690", "sub", "浙江至纯精密制造有限公司", "Zhejiang Zhichun Precision Manufacturing", "孙公司浙江至纯精密制造在列"),
    ("E48", "603690", "sub", "长沙至纯应用科技有限公司", "Changsha Zhichun Application Technology", "子公司长沙至纯应用在列"),
    ("E48", "603690", "sub", "上海至纯精密气体有限公司", "Shanghai Zhichun Precision Gas", "孙公司上海至纯精密气体在列"),
    ("E48", "603690", "sub", "上海至纯半导体设备有限公司", "Shanghai Zhichun Semiconductor Equipment", "孙公司上海至纯半导体设备在列"),
    ("E48", "688120", "parent", "华海清科", "Hwa Tsing Technology", "公司英文名 Hwatsing 在列（FR 拼写 Hwa Tsing）"),
    ("E48", "688120", "sub", "华海清科(北京)科技有限公司", "Hwa Tsing (Beijing) Technology", "子公司华海清科北京在列"),
    ("E48", "688120", "sub", "华海清科(上海)半导体有限公司", "Hwa Tsing (Shanghai) Semiconductor", "子公司华海清科上海在列"),
    ("E48", "688120", "sub", "华海清科(广州)半导体有限公司", "Hwa Tsing (Guangzhou) Semiconductor", "子公司华海清科广州在列"),
    ("E48", "688072", "parent", "拓荆科技", "Piotech", "公司英文名在列（Piotech）"),
    ("E48", "688072", "sub", "拓荆科技(北京)有限公司", "Piotech (Beijing)", "子公司拓荆北京在列"),
    ("E48", "688072", "sub", "拓荆科技(上海)有限公司", "Piotech (Shanghai)", "子公司拓荆上海在列"),
    ("E48", "688072", "sub", "拓荆创益(沈阳)半导体设备有限公司", "Piotech Chuangyi (Shenyang)", "子公司拓荆创益在列"),
    ("E48", "688072", "sub", "拓荆键科(海宁)半导体设备有限公司", "Piotech Jianke (Haining)", "子公司拓荆键科在列"),
    ("E48", "300567", "sub", "上海精测半导体技术有限公司", "Shanghai Jingce Semiconductor Technology", "子公司上海精测半导体在列"),
    ("E48", "600745", "parent", "闻泰科技", "Wingtech Technology", "公司英文名在列"),
    ("E48", "600641", "sub", "上海凯世通半导体股份有限公司", "Shanghai Kaishitong Semiconductor", "子公司凯世通在列"),
    ("E48", "600641", "sub", "上海临港凯世通半导体有限公司", "Shanghai Lingang Kaishitong Semiconductor", "孙公司临港凯世通在列"),
    ("E48", "600641", "sub", "北京凯世通半导体有限公司", "Beijing Kaishitong Semiconductor", "孙公司北京凯世通在列"),
    ("E48", "600641", "sub", "合肥凯世通半导体有限公司", "Hefei Kaishitong Semiconductor", "孙公司合肥凯世通在列"),
    ("E48", "600641", "sub", "无锡凯世通科技有限公司", "Wuxi Kaishitong Technology", "孙公司无锡凯世通在列"),
    ("E48", "688037", "parent", "芯源微", "Shenyang Xinyuan Microelectronic Equipment", "公司法定中文名拼音在列"),
    ("E48", "300346", "parent", "南大光电", "Jiangsu Nata Optoelectronic Material", "公司名在列"),
    ("E48", "300346", "sub", "全椒南大光电材料有限公司", "Quanjiao Nanda Optoelectronic Materials", "子公司全椒南大光电在列"),
    ("E48", "300346", "sub", "宁波南大光电材料有限公司", "Ningbo Nanda Optoelectronic Materials", "子公司宁波南大光电在列"),
    ("E48", "300346", "sub", "南大光电(乌兰察布)有限公司", "Ulanqab Nanda Microelectronics Materials", "子公司乌兰察布南大为在列"),
    ("E48", "300346", "sub", "南大光电半导体材料有限公司", "Nanda Optoelectronic Semiconductor Materials", "子公司南大光电半导体材料在列"),
    ("E48", "300346", "sub", "南大光电(苏州)有限公司", "Suzhou Nanda Optoelectronic Materials", "子公司苏州南大光电在列"),
    ("E48", "688126", "sub", "上海新昇半导体科技有限公司", "Shanghai Xinsheng Semiconductor Technology", "子公司上海新昇在列"),
    ("E48", "688126", "sub", "上海新昇晶投半导体科技有限公司", "Shanghai Xinsheng Jingtou", "孙公司新昇晶投在列"),
    ("E48", "688126", "sub", "上海新昇晶睿半导体科技有限公司", "Shanghai Xinsheng Jingrui", "孙公司新昇晶睿在列"),
    ("E48", "688126", "sub", "上海新昇晶科半导体科技有限公司", "Shanghai Xinsheng Jinko", "孙公司新昇晶科在列"),
    # ---------------- E49 2025-01-06 ----------------
    ("E49", "301050", "parent", "雷电微力", "Chengdu RML Technology", "公司英文名在列"),
    ("E49", "300123", "parent", "亚光科技", "Yaguang Technology Group", "公司名在列"),
    ("E49", "300123", "sub", "成都亚光电子股份有限公司", "Chengdu Yaguang Electronics", "子公司成都亚光在列"),
    # ---------------- E53 2025-03-25 ----------------
    ("E53", "000977", "parent", "浪潮信息", "Inspur Electronic Information Industry", "公司名在列"),
    ("E53", "000977", "sub", "浪潮(北京)电子信息产业有限公司", "Inspur (Beijing) Electronic Information Industry", "子公司浪潮北京在列"),
    ("E53", "600756", "parent", "浪潮软件", "Inspur Software", "公司名在列"),
    ("E53", "600316", "parent", "洪都航空", "Jiangxi Hongdu Aviation Industry Group", "公司名在列"),
    ("E53", "600372", "sub", "苏州长风航空电子有限公司", "Suzhou Changfeng Avionics", "子公司苏州长风在列"),
    ("E53", "600372", "sub", "上海航空电器有限公司", "Shanghai Aviation Electronic", "子公司上海航空电器在列"),
    ("E53", "600118", "sub", "航天恒星科技有限公司", "Space Star Technology", "子公司航天恒星科技在列"),
    ("E53", "600118", "sub", "航天恒星空间技术应用有限公司", "Aerospace Star Technology Application", "子公司航天恒星空间技术在列"),
    ("E53", "600118", "sub", "哈尔滨航天恒星数据系统科技有限公司", "Harbin Aerospace Star Data System Technology", "孙公司哈尔滨航天恒星在列"),
    ("E53", "600118", "sub", "西安航天天绘数据技术有限公司", "Xi'an Aerospace Tianhui Data Technology", "孙公司西安航天天绘在列"),
    ("E53", "600877", "sub", "重庆西南集成电路设计有限责任公司", "Chongqing Southwest Integrated Circuit Design", "子公司重庆西南集成电路在列"),
    # ---------------- E57 2025-09-12 ----------------
    ("E57", "688385", "parent", "复旦微电", "Shanghai Fudan Microelectronics Co., Ltd", "公司名在列"),
    ("E57", "688385", "sub", "上海复旦微电子(香港)有限公司", "Shanghai Fudan Microelectronics (HK)", "子公司复旦微香港在列"),
    ("E57", "688385", "sub", "深圳市复旦微电子有限公司", "Shenzhen Fudan Microelectronics", "子公司深圳复旦微在列"),
    ("E57", "688507", "parent", "索辰科技", "Shanghai Suochen Information Technology", "公司名在列"),
    ("E57", "920139", "parent", "华岭股份", "Sino IC Technology", "公司英文名在列（北交所，日度面板不含）"),
    # ---------------- UFLPA E28 2022-06-21 ----------------
    ("E28", "603260", "parent", "合盛硅业", "Hoshine Silicon Industry", "UFLPA 清单（含子公司）"),
    ("E28", "688303", "parent", "大全能源", "Xinjiang Daqo New Energy", "UFLPA 清单"),
    ("E28", "603680", "parent", "今创集团", "KTK Group", "UFLPA 清单"),
    ("E28", "603133", "parent", "退市碳元", "Tanyuan Technology", "UFLPA 清单"),
    # ---------------- UFLPA E61 2026-07-31（2026-08-03 生效） ----------------
    ("E61", "601212", "parent", "白银有色", "Baiyin Nonferrous Group", "UFLPA 新增批次"),
    ("E61", "601212", "sub", "新疆白银矿业开发有限公司", "Xinjiang Baiyin Mining Development", "子公司新疆白银矿业"),
    ("E61", "002557", "parent", "洽洽食品", "Chacha Food", "UFLPA 新增批次"),
    ("E61", "000972", "parent", "中基健康", "Chalkis Health Industry", "UFLPA 新增批次"),
    ("E61", "002029", "parent", "七匹狼", "Fujian Septwolves Industry", "UFLPA 新增批次"),
    ("E61", "002422", "sub", "广西科伦制药有限公司", "Guangxi Kelun Pharmaceutical", "子公司广西科伦"),
    ("E61", "603989", "parent", "艾华集团", "Hunan Aihua Group", "UFLPA 新增批次"),
    ("E61", "920068", "parent", "天工股份", "Jiangsu Tiangong Technology", "UFLPA 新增批次（北交所，日度面板不含）"),
    ("E61", "600547", "parent", "山东黄金", "Shandong Gold Mining", "UFLPA 新增批次"),
    ("E61", "600547", "sub", "山东黄金冶炼有限公司", "Shandong Gold Smelting", "子公司山东黄金冶炼"),
    ("E61", "002532", "parent", "天山铝业", "Tianshan Aluminum Group", "UFLPA 新增批次"),
    ("E61", "600089", "parent", "特变电工", "TBEA Co., Ltd.", "UFLPA 新增批次（TBEA 为常用简称）"),
    ("E61", "600089", "sub", "新疆天池能源有限责任公司", "Xinjiang Tianchi Energy", "子公司新疆天池能源"),
    ("E61", "002941", "parent", "新疆交建", "Xinjiang Communications Construction Group", "UFLPA 新增批次"),
    ("E61", "301301", "parent", "川宁生物", "Yili Chuanning Biotechnology", "UFLPA 新增批次"),
]


def norm(s):
    return re.sub(r"\s+", " ", str(s)).strip().lower()


def main():
    ent = pd.read_csv(os.path.join(ROOT, "data", "processed", "p3_entity_items.csv"), dtype=str, keep_default_na=False)
    ent = ent[ent.is_china == "1"].copy()
    uf = pd.read_csv(os.path.join(ROOT, "data", "processed", "p3_uflpa_entities.csv"), dtype=str, keep_default_na=False)
    uf["event_id"] = uf["effective_date"].map({"June 21, 2022": "E28", "August 3, 2026": "E61"})
    ckg = json.load(open(os.path.join(ROOT, "data", "public", "_ths", "ckg_full.json"), encoding="utf-8"))
    trd = pd.read_csv(os.path.join(ROOT, "data", "raw_csv", "公司文件145739893__TRD_Co.csv"), dtype=str)
    trd = trd[["Stkcd", "Stknme", "Conme_en"]].drop_duplicates("Stkcd").set_index("Stkcd")
    panel = pd.read_csv(os.path.join(ROOT, "data", "processed", "daily_panel_ashare.csv"), usecols=["Stkcd"], dtype=str)
    panel_set = set(panel.Stkcd.unique())

    rows = []
    fail = []
    for ev, cd, ht, hcn, sub, note in E:
        # 1) 找 FR 条目
        if ev in ("E28", "E61"):
            pool = uf[uf.event_id == ev]
            m = pool[pool.name_raw.str.contains(re.escape(sub), case=False, regex=True)]
            if len(m) == 0:
                m = pool[pool.name_main.str.contains(re.escape(sub), case=False, regex=True)]
            src_name = m.iloc[0]["name_main"] if len(m) else ""
            src_raw = m.iloc[0]["name_raw"] if len(m) else ""
            doc = "DHS-UFLPA"
            n_hits = len(m)
        else:
            pool = ent[ent.event_id == ev]
            m = pool[pool.name.str.contains(re.escape(sub), case=False, regex=True, na=False) |
                     pool.aliases.str.contains(re.escape(sub), case=False, regex=True, na=False)]
            src_name = m.iloc[0]["name"] if len(m) else ""
            src_raw = m.iloc[0]["raw_text"] if len(m) else ""
            doc = m.iloc[0]["doc_number"] if len(m) else ""
            n_hits = len(m)
        if n_hits == 0:
            fail.append((ev, cd, ht, sub, "FR_ITEM_NOT_FOUND"))
            continue
        # 2) 子公司 ckg 核对
        ckg_status = ""
        if ht == "sub":
            ok = False
            for row in ckg.get(cd, {}).get("rows", []):
                if len(row) >= 8 and (hcn in row[1] or row[1] in hcn):
                    ckg_status = "%s|%s|%s|合并:%s" % (row[2], row[3], row[1], row[6])
                    if row[6] == "是":
                        ok = True
            if not ckg_status:
                ckg_status = "ckg_missing(同花顺表未列全)"
        rows.append(dict(event_id=ev, Stkcd=cd, Stknme=trd.loc[cd, "Stknme"] if cd in trd.index else "",
                         holder_type=ht, holder_name=hcn, fr_item=src_name, fr_snippet=src_raw[:240],
                         doc_number=doc, ckg_evidence=ckg_status,
                         in_panel=int(cd in panel_set), note=note))

    out = pd.DataFrame(rows)
    if fail:
        print("!! FAIL:")
        for f in fail:
            print("   ", f)
    d1 = os.path.join(ROOT, "data", "processed", "p3_hit_entity.csv")
    out.to_csv(d1, index=False, encoding="utf-8-sig")

    # event × stock 汇总
    g = out.groupby(["event_id", "Stkcd", "Stknme"]).agg(
        n_items=("fr_item", "nunique"),
        holders=("holder_name", lambda x: "; ".join(sorted(set(x)))),
        holder_types=("holder_type", lambda x: "+".join(sorted(set(x)))),
        in_panel=("in_panel", "max"),
        has_ckg=("ckg_evidence", lambda x: int(any(str(v).startswith(("子公司", "孙公司")) and "合并:是" in str(v) for v in x))),
    ).reset_index()
    ev = pd.read_csv(os.path.join(ROOT, "docs", "event_calendar.csv"), dtype=str, keep_default_na=False)
    g = g.merge(ev[["event_id", "event_date", "category", "tier"]], on="event_id", how="left")
    d2 = os.path.join(ROOT, "data", "processed", "p3_hit_event_stock.csv")
    g.to_csv(d2, index=False, encoding="utf-8-sig")

    print("hit entity rows:", len(out), " distinct events:", out.event_id.nunique(), " distinct stocks:", out.Stkcd.nunique())
    print("event×stock:", len(g), " in_panel stocks:", g[g.in_panel == 1].Stkcd.nunique())
    print(g.groupby("event_id").size().to_string())
    print("\nsub 证据缺失(ckg_missing):")
    print(out[out.holder_type == "sub"][out[out.holder_type == "sub"].ckg_evidence.str.startswith("ckg_missing")][["event_id", "Stkcd", "holder_name"]].to_string())


if __name__ == "__main__":
    main()
