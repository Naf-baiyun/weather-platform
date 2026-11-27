# -*- coding: utf-8 -*-
"""共享色板与色阶工厂：ECMWF / GFS 同类型产品用同一套配色。

这里只放「颜色」和「把锚点变成 Colormap」的通用函数，不放任何图层参数；
量程、levels、等值线、线色由 common_styles.py 的共享图层模板统一定义。
"""
import numpy as np
from matplotlib.colors import LinearSegmentedColormap, ListedColormap


def gradient(name, anchors, vmin, vmax, n=256):
    """anchors: [(数值, 颜色)]，按 [vmin, vmax] 归一化生成连续 Colormap。"""
    span = float(vmax) - float(vmin)
    if span <= 0:
        raise ValueError(f"色阶 {name} 的量程不合法：{vmin} ~ {vmax}")
    stops = [((float(value) - vmin) / span, color) for value, color in anchors]
    if any(not 0.0 <= pos <= 1.0 for pos, _ in stops):
        raise ValueError(f"色阶 {name} 有锚点落在 [{vmin}, {vmax}] 之外")
    return LinearSegmentedColormap.from_list(name, stops, N=n)


def normalized(name, stops, vmin, vmax, n=256):
    """stops: [(0~1 位置, 颜色)]，把同一套配色映射到任意量程。"""
    anchors = [(vmin + pos * (vmax - vmin), color) for pos, color in stops]
    return gradient(name, anchors, vmin, vmax, n)


def discrete(name, colors):
    """非线性 levels 用的离散色表；颜色数应等于 levels 数 - 1。"""
    return ListedColormap(list(colors), name=name)


# ---------------------------------------------------------------- 温度
# 2 米温度连续色标，-60 … 48°C；
# 露点、850 hPa 温度等温度类要素沿用同一色标，保证同色同温、跨产品可读。
# 画法约定（中文气象图惯例，不逐档照抄 Tropical Tidbits）：
#   * 0°C 以下整段蓝色系：0 附近青 → 蓝 → 深蓝 → 紫 → 深紫（冰冻区分段清晰）；
#   * 0°C 青绿硬分界（-0.5 青 / +0.5 绿），冰冻线一眼可辨；
#   * 0°C 以上暖端亮暗交替推进（亮绿→暗绿→亮青柠→暗黄绿→亮黄→暗琥珀→
#     亮橙→暗橙→亮红→暗红→极暗），每 3~4°C 一次明暗反转：色相随温度
#     单调前进的同时，明度锯齿让每个分档边界肉眼可辨（连续渐变，无马赛克）。
T2M_VMIN, T2M_VMAX = -60.0, 48.0
T2M_ANCHORS = [
    (-60, "#2b0745"), (-50, "#3d0b63"), (-41, "#51107d"), (-35, "#631a92"),
    (-30, "#7422a2"), (-25, "#7d2ab0"), (-20, "#6a35ba"), (-15, "#4a4cc4"),
    (-10, "#2f6bcd"), (-5, "#229fd8"), (-0.5, "#33e9ff"),
    (0.5, "#4ad97e"), (3, "#1e9e55"), (6, "#9ade3c"), (10, "#6fa31f"),
    (13, "#ffe94d"), (16, "#d99a26"), (19, "#ffa23a"), (22, "#e06f1f"),
    (25, "#f25c1e"), (28, "#c23a16"), (31, "#e6392a"), (35, "#a81f1e"),
    (40, "#c02730"), (48, "#6b0f14"),
]
T2M_TICKS = np.array(
    [-60, -50, -40, -35, -30, -25, -20, -15, -10, -5,
     0, 5, 10, 15, 20, 25, 30, 35, 40, 48], dtype=float)


def temperature_cmap(n=256):
    return gradient("temperature_t2", T2M_ANCHORS, T2M_VMIN, T2M_VMAX, n)


# 干 → 湿（相对湿度填色）：棕 → 米白 → 浅绿 → 青 → 蓝紫（原始配色）；
# 与已生成的 rh700 旧图保持一致；刻度仍为每 5%，extend="both" 不留白。
MOISTURE_STOPS = (
    (0.00, "#5b3a21"),
    (0.10, "#8c6239"),
    (0.20, "#b9976b"),
    (0.30, "#ded0a8"),
    (0.40, "#f2f2d9"),
    (0.50, "#cfe8a9"),
    (0.62, "#93d06a"),
    (0.72, "#4faf63"),
    (0.82, "#208f8a"),
    (0.90, "#216a9e"),
    (1.00, "#3b3f8f"),
)

# 变温发散色阶：只允许橙（暖）与蓝（冷）两个色系，0 附近自然过渡到近白。
# 降温方向：蓝 → 深紫；升温方向：橙 → 红。dt850 等变温类要素共用。
TENDENCY_ANCHORS = (
    (-12.0, "#5b1f8f"),   # 强降温：深紫
    (-8.0, "#2a5fc4"),    # 降温：蓝
    (-4.0, "#8fc4ee"),    # 弱降温：浅蓝
    (-0.8, "#eef4f8"),    # 0 附近：近白
    (0.8, "#fdeedd"),     # 0 附近：近白偏暖
    (4.0, "#f8b968"),     # 弱升温：浅橙
    (8.0, "#ee7d28"),     # 升温：橙
    (12.0, "#c0232a"),    # 强升温：红
)


def tendency_cmap(vmin=-12.0, vmax=12.0, n=256):
    return gradient("temperature_tendency", TENDENCY_ANCHORS, vmin, vmax, n)


# 海平面气压发散色阶：以 1000 hPa 为分界——左侧蓝、右侧红，中间近白自然过渡。
# 量程覆盖实测 936~1042 hPa；两端适度加深让高/低压有区分度，但不用暗红/暗蓝压过高度线。
MSLP_VMIN, MSLP_VMAX, MSLP_CENTER = 930.0, 1050.0, 1000.0
MSLP_ANCHORS = (
    (930.0, "#225ea8"),   # 极低压：深蓝
    (960.0, "#3b82c4"),   # 低压：中蓝
    (985.0, "#7db8db"),   # 较弱低压：浅蓝
    (995.0, "#c6e0ee"),   # 接近分界：极浅蓝
    (1000.0, "#f7f7f7"),  # 分界线：近白
    (1008.0, "#fbd1c4"),  # 弱高压：极浅红
    (1015.0, "#f4a189"),  # 高压：淡红
    (1030.0, "#e3674e"),  # 1030 为明显红色
    (1040.0, "#c94a3c"),  # 强高压：深红
    (1050.0, "#a92c2c"),  # 极高压：更深红（非暗红）
)


def mslp_cmap(n=256):
    return gradient("mslp_blue_white_red", MSLP_ANCHORS, MSLP_VMIN, MSLP_VMAX, n)


# 水汽通量散度发散色阶：与变温同一形状（负值=辐合蓝紫，正值=辐散橙红），量程 ±10
QDIV_VMIN, QDIV_VMAX = -10.0, 10.0
QDIV_ANCHORS = tuple((v / 12.0 * QDIV_VMAX, c) for v, c in TENDENCY_ANCHORS)


def qdiv_cmap(n=256):
    return gradient("vapour_flux_divergence", QDIV_ANCHORS, QDIV_VMIN, QDIV_VMAX, n)


# 降水相态分类色阶：0 无降水（白）/ 1 雨（亮绿）/ 2 冻雨（粉）/ 3 冰粒（亮蓝）/ 4 雪（灰）
PTYPE_COLORS = ("#ffffff", "#2ecc71", "#f06292", "#29b6f6", "#9e9e9e")
PTYPE_TICKLABELS = ("无", "雨", "冻雨", "冰粒", "雪")


# 风速大值区（>=6 m/s）：浅黄 → 橙 → 红 → 深红。刻意不用紫色，避免与 588 线深紫混淆
WIND_SPEED_STOPS = (
    (0.00, "#fff7bc"),
    (0.18, "#fee08b"),
    (0.38, "#fcb04a"),
    (0.58, "#f47b3c"),
    (0.78, "#d9382f"),
    (1.00, "#8c1d18"),
)

# 200 hPa 高空流场专用浅色风速色阶：同一黄橙红色系但整体提亮降饱和，
# 让深灰高度线与风矢箭头压在填色上时更清楚，也避免大面积深红盖住地图。
WIND_SPEED_LIGHT_STOPS = (
    (0.00, "#fffdf5"),
    (0.18, "#fff3d2"),
    (0.38, "#ffe1b4"),
    (0.58, "#f9c7a8"),
    (0.78, "#efa4a1"),
    (1.00, "#cf7676"),
)

# 10 米风速全量程填色：蓝（微风）→ 青 → 绿 → 黄 → 橙 → 红 → 紫红（大风）
WIND10_STOPS = (
    (0.00, "#8fd0f0"),
    (0.15, "#4fa8e0"),
    (0.30, "#5ec96a"),
    (0.45, "#cfe05a"),
    (0.58, "#f7d03c"),
    (0.70, "#f59b2e"),
    (0.82, "#e45a2d"),
    (0.92, "#c02a35"),
    (1.00, "#7a1c5c"),
)

# CAPE 非线性色阶：0 附近接近白，随不稳定能量增大转黄 / 橙 / 红 / 紫
CAPE_COLORS = (
    "#f7fbff", "#e8f3e3", "#d4ebc0", "#f2df96", "#f6c65b", "#f0993e",
    "#e56b2f", "#d33f2c", "#b3253f", "#8a1f5c", "#5b1660",
)

# 降水量非线性离散色阶：微量浅绿 → 绿 → 蓝 → 黄 → 橙 → 红，超出最高档用深紫。
# 用于时段降水 / 小时雨强等非 24h 业务分级的图层。
PRECIP_COLORS = (
    "#eaf7df", "#c4e9a8", "#8ed37a", "#4fb56d", "#2b9aa5",
    "#3f8fc9", "#f1da5e", "#ef9a3c", "#d94a32",
)
PRECIP_OVER_COLOR = "#7b1a4f"

# 中央气象台 24 小时降水业务色标：小雨 / 中雨 / 大雨 / 暴雨 / 大暴雨 / 特大暴雨。
# 阈值 0.1 / 10 / 25 / 50 / 100 / 250 mm 与《降水量等级》国标一致。
CMA_PRECIP_COLORS = (
    "#a6f28f",   # 小雨 0.1~9.9
    "#3dba3d",   # 中雨 10~24.9
    "#61b8ff",   # 大雨 25~49.9
    "#0000e1",   # 暴雨 50~99.9
    "#fa00fa",   # 大暴雨 100~249.9
    "#800040",   # 特大暴雨 ≥250
)
