# -*- coding: utf-8 -*-
"""生成研究方法技术路线图（fig0_pipeline.png），供正式提交稿 Word 版使用。
只画流程示意，不含任何数据数字。配色与报告一致：青绿 #1E7F7F + 橙红 #D9691B + 深墨绿 #1F3864。
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

TEAL = "#2E75B6"
TEAL_D = "#1F4E79"
NAVY = "#1F3864"
ORANGE = "#5B9BD5"
LIGHT = "#E8EDF5"

fig, ax = plt.subplots(figsize=(12.6, 4.85), dpi=200)
ax.set_xlim(0, 110)
ax.set_ylim(-1.2, 37)
ax.axis("off")

def box(x, y, w, h, title, lines, fc, tc="white", tfs=13.5, lfs=10.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                 boxstyle="round,pad=0.4,rounding_size=0.8",
                 linewidth=0, facecolor=fc))
    ax.text(x + w / 2, y + h - 2.8, title, ha="center", va="top",
            fontsize=tfs, fontweight="bold", color=tc)
    for i, ln in enumerate(lines):
        ax.text(x + w / 2, y + h - 5.5 - i * 2.7, ln, ha="center", va="top",
                fontsize=lfs, color=tc, alpha=0.92)

def arrow(x1, y1, x2, y2, color=NAVY):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2),
                 arrowstyle="-|>", mutation_scale=13,
                 linewidth=1.4, color=color))

# 上排：数据 -> 暴露构造 -> 因子合成
box(1, 19, 22, 16, "① 数据层",
    ["CSMAR：行情·财报·分红", "海外收入·行业·事件",
     "公开：GPR·FRED·EPU", "BIS/UFLPA 清单"],
    NAVY)
box(26, 19, 24, 16, "② 暴露构造",
    ["E_CAR：事件冲击(稀疏)", "GPRβ：对全球GPR的", "月度残差敏感性", "GE：海外收入×目的地GPR"],
    TEAL)
box(53, 19, 22, 16, "③ 因子合成",
    ["行业×月分组缩尾z", "F = z(E_CAR)+z(GPRβ)", "F_parent / F_late", "价值候选池：6重门槛"],
    TEAL_D)
box(78, 19, 31, 16, "④ 四项检验（P4）",
    ["Rank IC（NW(3) t）", "五分组单调性", "控制变量正交（6项）", "分阶段 / 时变稳健性"],
    ORANGE)

# 下排：回测 -> 推断 -> 结论
box(14, 1, 28, 16, "⑤ 组合回测（P5）",
    ["主策略：候选池等权", "单票4%·季度调仓", "对照 A–E + 4 基准", "费后 NAV / MDD / Calmar"],
    TEAL)
box(45, 1, 30, 16, "⑥ 统计推断（§9）",
    ["事件块 + 配对路径 Bootstrap", "SPA(White/Hansen)·块长12", "三层聚类 SE（CGM 2011）", "BH-FDR + 事前 MDE"],
    ORANGE)
box(78, 1, 31, 16, "⑦ 回撤归因与判定（§8）",
    ["仓位拆分 / 风格回归", "回撤窗口对照", "按事前规则判 Q1/Q2/Q3", "如实披露全部负面结果"],
    NAVY)

arrow(23.4, 27, 25.6, 27)
arrow(50.4, 27, 52.6, 27)
arrow(75.4, 27, 77.6, 27)
arrow(93, 18.6, 28, 17.5, color=ORANGE)   # 检验 -> 回测
arrow(42.4, 9, 44.6, 9, color=ORANGE)
arrow(75.4, 9, 77.6, 9, color=ORANGE)

fig.tight_layout(pad=0.3)
fig.savefig("output/p4p5-final/assets/fig0_pipeline.png", bbox_inches="tight",
            facecolor="white")
print("saved fig0_pipeline.png")
