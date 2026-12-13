# -*- coding: utf-8 -*-
"""共享色板与色阶工厂：ECMWF / GFS 同类型产品用同一套配色。

这里只放「颜色」和「把锚点变成 Colormap」的通用函数，不放任何图层参数；
量程、levels、等值线、线色由 common_styles.py 的共享图层模板统一定义。
"""
import numpy as np
from matplotlib.colors import LinearSegmentedColormap, ListedColormap

from core import settings


def _palette(name, fallback):
    """从 settings.yaml 取颜色；缺失用代码兜底，数量不一致直接报错。"""
    colors = settings.palette_colors(name)
    if not colors:
        return tuple(fallback)
    if len(colors) != len(fallback):
        raise ValueError(f"色板 {name} 颜色数应为 {len(fallback)}，收到 {len(colors)}")
    return tuple(colors)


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
# 画法约定（参考 Tropical Tidbits 的 GFS 2m 温度色标）：
#   * 色相连续循环，不做明暗反转：冷端紫红 → 蓝 → 青 → 绿 → 黄 → 橙 → 红 → 暖端紫红；
#   * 同一色段内允许明度逐渐加深（如 5°C 绿 → 10°C 黄绿），但不再逐档亮暗交替；
#   * 0°C 附近青绿过渡，冰冻线仍可辨（-0.5 青 / +0.5 青绿）；
#   * 连续渐变，无马赛克；色值来自 settings.yaml，下方仅作缺省兜底。
T2M_VMIN, T2M_VMAX = -60.0, 48.0
T2M_VALUES = (-60, -50, -41, -35, -30, -25, -20, -15, -10, -5, -0.5,
              0.5, 3, 6, 10, 13, 16, 19, 22, 25, 28, 31, 35, 40, 48)
T2M_ANCHORS = list(zip(T2M_VALUES, _palette("temperature", (
    "#ff2870", "#f02890", "#e028a8", "#d028bc", "#b828cc", "#9828d8",
    "#7838e0", "#5848e8", "#3868f0", "#2088f5", "#7ce8f5", "#7aecc8",
    "#38d868", "#68e040", "#a0e828", "#d0e828", "#f8e028", "#ffb028",
    "#ff8018", "#ff5028", "#ff3038", "#f82870", "#e81890", "#d818a8", "#c818b8"))))
T2M_TICKS = np.array(
    [-60, -50, -40, -35, -30, -25, -20, -15, -10, -5,
     0, 5, 10, 15, 20, 25, 30, 35, 40, 48], dtype=float)


def temperature_cmap(n=256):
    return gradient("temperature_t2", T2M_ANCHORS, T2M_VMIN, T2M_VMAX, n)


# 干 → 湿（相对湿度填色）：棕 → 米白 → 浅绿 → 青 → 蓝紫（原始配色）；
# 与已生成的 rh700 旧图保持一致；刻度仍为每 5%，extend="both" 不留白。
MOISTURE_POSITIONS = (0.00, 0.10, 0.20, 0.30, 0.40, 0.50, 0.62, 0.72, 0.82, 0.90, 1.00)
MOISTURE_STOPS = tuple(zip(MOISTURE_POSITIONS, _palette("moisture", (
    "#5b3a21", "#8c6239", "#b9976b", "#ded0a8", "#f2f2d9", "#cfe8a9",
    "#93d06a", "#4faf63", "#208f8a", "#216a9e", "#3b3f8f"))))

# 变温发散色阶：只允许橙（暖）与蓝（冷）两个色系，0 附近自然过渡到近白。
# 降温方向：蓝 → 深紫；升温方向：橙 → 红。dt850 等变温类要素共用。
TENDENCY_VALUES = (-12.0, -8.0, -4.0, -0.8, 0.8, 4.0, 8.0, 12.0)
TENDENCY_ANCHORS = tuple(zip(TENDENCY_VALUES, _palette("tendency", (
    "#5b1f8f", "#2a5fc4", "#8fc4ee", "#eef4f8",
    "#fdeedd", "#f8b968", "#ee7d28", "#c0232a"))))


def tendency_cmap(vmin=-12.0, vmax=12.0, n=256):
    return gradient("temperature_tendency", TENDENCY_ANCHORS, vmin, vmax, n)


# 海平面气压发散色阶：以 1000 hPa 为分界——左侧蓝、右侧红，中间近白自然过渡。
# 量程覆盖实测 936~1042 hPa；两端适度加深让高/低压有区分度，但不用暗红/暗蓝压过高度线。
MSLP_VMIN, MSLP_VMAX, MSLP_CENTER = 930.0, 1050.0, 1000.0
MSLP_VALUES = (930.0, 960.0, 985.0, 995.0, 1000.0,
               1008.0, 1015.0, 1030.0, 1040.0, 1050.0)
MSLP_ANCHORS = tuple(zip(MSLP_VALUES, _palette("mslp", (
    "#225ea8", "#3b82c4", "#7db8db", "#c6e0ee", "#f7f7f7",
    "#fbd1c4", "#f4a189", "#e3674e", "#c94a3c", "#a92c2c"))))


def mslp_cmap(n=256):
    return gradient("mslp_blue_white_red", MSLP_ANCHORS, MSLP_VMIN, MSLP_VMAX, n)


# 水汽通量散度发散色阶：与变温同一形状（负值=辐合蓝紫，正值=辐散橙红），量程 ±10
QDIV_VMIN, QDIV_VMAX = -10.0, 10.0
QDIV_ANCHORS = tuple((v / 12.0 * QDIV_VMAX, c) for v, c in TENDENCY_ANCHORS)


def qdiv_cmap(n=256):
    return gradient("vapour_flux_divergence", QDIV_ANCHORS, QDIV_VMIN, QDIV_VMAX, n)


# 重建 cmap 用的数据锚点值（与各 ANCHORS 的颜色一一对应；
# 产品级换色时按「锚点值 + 新颜色」重建同形态色表，见 common_styles._grad_builder）
QDIV_VALUES = tuple(v for v, _ in QDIV_ANCHORS)


# 垂直速度（omega，Pa/s）发散色阶：负=上升（蓝紫，对应降水/对流抬升），
# 正=下沉（橙红）；复用 tendency 色系锚点按 ±3 Pa/s 缩放
OMEGA_VMIN, OMEGA_VMAX = -3.0, 3.0
OMEGA_ANCHORS = tuple((v / 12.0 * OMEGA_VMAX, c) for v, c in TENDENCY_ANCHORS)


def omega_cmap(n=256):
    return gradient("omega", OMEGA_ANCHORS, OMEGA_VMIN, OMEGA_VMAX, n)


OMEGA_VALUES = tuple(v for v, _ in OMEGA_ANCHORS)


# 最佳抬升指数（4LFTX，K）：负=不稳定（橙红）正=稳定（蓝紫），tendency 反向取色
LIFT_VMIN, LIFT_VMAX = -12.0, 12.0
LIFT_ANCHORS = tuple((-v, c) for v, c in reversed(TENDENCY_ANCHORS))


def lift_cmap(n=256):
    return gradient("lifted_index", LIFT_ANCHORS, LIFT_VMIN, LIFT_VMAX, n)


LIFT_VALUES = tuple(v for v, _ in LIFT_ANCHORS)


# 深层风切变（m/s）：浅灰白 → 紫（切变越强越紫，对流组织度越高）
SHEAR_VMIN, SHEAR_VMAX = 0.0, 40.0
SHEAR_VALUES = (0.0, 10.0, 20.0, 30.0, 40.0)
SHEAR_ANCHORS = tuple(zip(SHEAR_VALUES, _palette("shear", (
    "#f7f7f7", "#cdc3e6", "#a68fd0", "#7c52b8", "#4a148c"))))


def shear_cmap(n=256):
    return gradient("bulk_shear", SHEAR_ANCHORS, SHEAR_VMIN, SHEAR_VMAX, n)


# 风暴相对螺旋度（m²/s²）：复用 CAPE 色系（白→黄→橙→红→紫）按 0~400 归一
HLCY_VMIN, HLCY_VMAX = 0.0, 400.0


def hlcy_cmap(n=256):
    # stops 已是 0~1 位置，按 [0,1] 归一生成色表；数据侧由 Normalize(0, 400) 映射。
    # 不能把 0~1 位置当数据锚点传给 0~400 量程——色表会被压成 [0, 0.0025]
    # 的退化段，matplotlib 惰性初始化到渲染时才抛 "x=0 and end with x=1"
    stops = [(i / (len(CAPE_COLORS) - 1), c) for i, c in enumerate(CAPE_COLORS)]
    return gradient("helicity", stops, 0.0, 1.0, n)


# 组合反射率（dBZ）雷达色阶：绿→黄→橙→红→紫红（NEXRAD 业务惯例）；
# 前 13 色对应 5~70 dBZ 分档，末色固定作溢出色（>70 dBZ）
DBZ_COLORS = _palette("dbz", (
    "#a8f5a0", "#3cb44b", "#0f7730", "#f7f74a", "#e6c229", "#f59b2e",
    "#ef6c2d", "#e0341f", "#b01f24", "#c237b5", "#8a2be2", "#5b2a86",
    "#dfe7f5", "#111111"))


# 降水相态分类色阶：0 无降水（白）/ 1 雨（亮绿）/ 2 冻雨（粉）/ 3 冰粒（亮蓝）/ 4 雪（灰）
PTYPE_COLORS = _palette("ptype", ("#ffffff", "#2ecc71", "#f06292", "#29b6f6", "#9e9e9e"))
PTYPE_TICKLABELS = ("无", "雨", "冻雨", "冰粒", "雪")

# 相态×强度复合色阶（GFS 专用，参考 TT 的 6h 平均雨强图）：
# 4 套色系各 12 档，顺序按复合码 = (相态-1)×12 + 档位 排列：
#   无降水(0) + 雨 1~12(绿) + 冻雨 13~24(橙红) + 冰粒 25~36(紫) + 雪 37~48(蓝)
# 每套从浅到深对应 0.1/0.2/0.5/1/2/3/4/6/8/10/15/24 mm/h，色标直接标数值。
PTYPE_RATE_COLORS = (
    "#ffffff",                                                       # 0 无降水
    "#c8f8c0", "#8ce08c", "#50d050", "#28b828", "#00a000", "#007500",  # 雨 1~6
    "#d7d000", "#e8a800", "#f07c20", "#d94a18", "#b01f24", "#7b1a4f",  # 雨 7~12
    "#ffe0d0", "#ffbb96", "#ff9060", "#f56238", "#dc3a1c", "#bd1c0f",  # 冻雨 1~6
    "#9e1008", "#7a0804", "#5a0402", "#3a0201", "#280100", "#180000",  # 冻雨 7~12
    "#f0d8f8", "#d8a8e8", "#b878d8", "#9848c8", "#7c28b0", "#5c1894",  # 冰粒 1~6
    "#440e78", "#300a58", "#220640", "#16032a", "#0e0218", "#08010e",  # 冰粒 7~12
    "#e0f0fc", "#b8dcf4", "#88c2e8", "#58a4d8", "#3084c4", "#1a66a8",  # 雪 1~6
    "#0f4e88", "#0a3a68", "#062a4c", "#041c34", "#021020", "#010814",  # 雪 7~12
)
# 色标每个相态段标 4 个代表档（档位 3/6/9/12 → 0.5/3/8/24 mm/h），
# 避免 49 个标签挤成一团。tick 位置 = (相态-1)*12 + 档位。
PTYPE_RATE_TICKS = (0, 3, 6, 9, 12, 15, 18, 21, 24, 27, 30, 33, 36, 39, 42, 45, 48)
PTYPE_RATE_TICKLABELS = ("无", "0.5", "3", "8", "24",
                         "0.5", "3", "8", "24",
                         "0.5", "3", "8", "24",
                         "0.5", "3", "8", "24")


# 风速大值区浅黄→红色板（wind_speed / wind_speed_light）已随「≥6 m/s 阈值填色」
# 与 jet200 产品下线删除：气压层风速填色统一改用 wind10 全量程色阶。

# 雪冷色板（CIN 抑制色阶专用）：近白浅蓝 → 深蓝，冷色语义 = 冰雪；
# 反向取色作 CIN 填色，不再用于降雪产品（降雪已改用下方 snowfall 粉色板）。
SNOW_COLD_COLORS = _palette("snow", (
    "#f7fbff", "#d3e7f7", "#a9cfea", "#7db2da", "#4d8ec4", "#205a94"))

# 雪粉暖色板（降雪量/积雪深度离散填色）：灰 → 白 → 粉，低值灰、
# 中段近白、大值粉色加深，最后深玫瑰粉作溢出色（超出最高档：特大暴雪/极深积雪），
# 各图层按档数取前 N 色（见 common_styles 的 SNOW_*_LEVELS）。
SNOWFALL_COLORS = _palette("snowfall", (
    "#8a8f94", "#b8bcc2", "#dde0e4", "#ffffff", "#fce3ee",
    "#f9c2d8", "#f385b2", "#e0478e", "#b31e63"))

# 0°C 层高度（冻结高度）发散色阶：低=冷空气（冻结层贴地，深蓝）→
# 高=暖空气（冻结层抬到 5 km，深红），与温度读图习惯一致。
HZERO_VMIN, HZERO_VMAX = 0.0, 5000.0
HZERO_VALUES = (0.0, 1000.0, 2000.0, 3000.0, 4000.0, 5000.0)
HZERO_ANCHORS = tuple(zip(HZERO_VALUES, _palette("hzero", (
    "#2166ac", "#67a9cf", "#d6e6f2", "#fddbc7", "#ef8a62", "#b2182b"))))


def hzero_cmap(n=256):
    return gradient("hzero_height", HZERO_ANCHORS, HZERO_VMIN, HZERO_VMAX, n)

# 10 米风速全量程填色：蓝（微风）→ 青 → 绿 → 黄 → 橙 → 红 → 紫红（大风）
WIND10_POSITIONS = (0.00, 0.15, 0.30, 0.45, 0.58, 0.70, 0.82, 0.92, 1.00)
WIND10_STOPS = tuple(zip(WIND10_POSITIONS, _palette("wind10", (
    "#8fd0f0", "#4fa8e0", "#5ec96a", "#cfe05a", "#f7d03c",
    "#f59b2e", "#e45a2d", "#c02a35", "#7a1c5c"))))

# CAPE 非线性色阶：0 附近接近白，随不稳定能量增大转黄 / 橙 / 红 / 紫
CAPE_COLORS = _palette("cape", (
    "#f7fbff", "#e8f3e3", "#d4ebc0", "#f2df96", "#f6c65b", "#f0993e",
    "#e56b2f", "#d33f2c", "#b3253f", "#8a1f5c", "#5b1660"))

# 降水量非线性离散色阶：微量浅绿 → 绿 → 蓝 → 黄 → 橙 → 红，超出最高档用深紫。
# 用于时段降水 / 小时雨强等非 24h 业务分级的图层。
PRECIP_COLORS = _palette("precip", (
    "#eaf7df", "#c4e9a8", "#8ed37a", "#4fb56d", "#2b9aa5",
    "#3f8fc9", "#f1da5e", "#ef9a3c", "#d94a32"))
PRECIP_OVER_COLOR = _palette("precip_over", ("#7b1a4f",))[0]

# 中央气象台 24 小时降水业务色标：小雨 / 中雨 / 大雨 / 暴雨 / 大暴雨 / 特大暴雨。
# 阈值 0.1 / 10 / 25 / 50 / 100 / 250 mm 与《降水量等级》国标一致。
CMA_PRECIP_COLORS = _palette("cma_precip", (
    "#a6f28f", "#3dba3d", "#61b8ff", "#0000e1", "#fa00fa", "#800040"))
