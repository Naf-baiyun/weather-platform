# -*- coding: utf-8 -*-
"""同类型产品的**唯一**样式定义：ECMWF 与 GFS 注册同一批图层模板。

两源只有字段名和少数文案不同（`mucape` vs `cape`、`tp` vs `tp24`、
3h 时段量 vs 6h 时段量），配色、色阶、levels、线型、zorder 全部同源，
避免「同一个要素在两家模式里长得不一样」。

注册靠 `core.spec.activate()` 切到当前数据源的表；模块本身不持有注册表，
所以两个源各自拿到独立的 Colormap 实例（set_over 之类不会互相污染）。
"""
from dataclasses import replace

import numpy as np
from matplotlib.colors import BoundaryNorm, Normalize

from core.spec import LayerSpec, register_cmap_rebuilder, register_layer
from .palettes import (CMA_PRECIP_COLORS, CAPE_COLORS, WIND10_STOPS,
                       T2M_TICKS, T2M_VMAX, T2M_VMIN, T2M_VALUES,
                       T2M_ANCHORS, MOISTURE_STOPS, MOISTURE_POSITIONS,
                       WIND10_POSITIONS,
                       PTYPE_COLORS, PTYPE_TICKLABELS, QDIV_VMIN, QDIV_VMAX,
                       QDIV_VALUES, QDIV_ANCHORS,
                       MSLP_VMIN, MSLP_VMAX, MSLP_CENTER, MSLP_VALUES, MSLP_ANCHORS,
                       SNOW_COLD_COLORS, SNOWFALL_COLORS, HZERO_VMIN, HZERO_VMAX,
                       HZERO_VALUES, HZERO_ANCHORS,
                       DBZ_COLORS, OMEGA_VMIN, OMEGA_VMAX,
                       OMEGA_VALUES, OMEGA_ANCHORS,
                       LIFT_VMIN, LIFT_VMAX, LIFT_VALUES, LIFT_ANCHORS,
                       SHEAR_VMIN, SHEAR_VMAX, SHEAR_VALUES, SHEAR_ANCHORS,
                       HLCY_VMIN, HLCY_VMAX, TENDENCY_VALUES, TENDENCY_ANCHORS,
                       discrete, gradient, hlcy_cmap, hzero_cmap, lift_cmap, normalized,
                       mslp_cmap, omega_cmap, qdiv_cmap, shear_cmap,
                       temperature_cmap, tendency_cmap)

PL_LEVELS = (925, 850, 700, 500, 200)     # 200 hPa 供高空急流产品使用

# 2 米温度（及所有温度类要素）：-60 … 48°C，每 1°C 一层
T2M_LEVELS = np.arange(T2M_VMIN, T2M_VMAX + 1, 1)

# 中央气象台 24 小时降水业务分级：小雨/中雨/大雨/暴雨/大暴雨/特大暴雨
ACCUM_LEVELS = np.array([0.1, 10, 25, 50, 100, 250], dtype=float)
# 中央气象台短时（3h/6h）降水分级：小雨/中雨/大雨/暴雨/大暴雨/特大暴雨
INTERVAL_LEVELS = np.array([0.1, 2, 4, 8, 15, 30], dtype=float)
CAPE_LEVELS = np.array(
    [0, 50, 100, 200, 400, 700, 1000, 1500, 2000, 3000, 4000, 5000], dtype=float)

# 500 hPa：588 粗红、高于 588 深紫、其余淡灰；步长 2 dagpm
# 500 hPa：588 粗红、高于 588 深紫、其余深灰；每 4 dagpm 一条（更稀疏），
# 常规线用深灰 #333333（比填色等压线的灰深一档，叠图不糊）
LINE_588 = 588.0
GH_LOW = np.arange(480, LINE_588, 4, dtype=float)
GH_HIGH = np.arange(LINE_588 + 4, 620, 4, dtype=float)
GH_LEVELS = np.concatenate((GH_LOW, [LINE_588], GH_HIGH))
GH_COLORS = (["#333333"] * len(GH_LOW) + ["#d40000"]
             + ["#4a148c"] * len(GH_HIGH))
GH_WIDTHS = ([1.0] * len(GH_LOW) + [2.6] + [1.5] * len(GH_HIGH))

# 各气压层的位势高度线：每 8 dagpm 一条，逐层量程不同。
# 单位必须是 dagpm（字段 to_dagpm 已把 GRIB 位势除以 10），旧值误用了 gpm 量级
# （925/850/700 大了 10 倍），导致等值线区间完全超出数据、图上一条线都没有。
GH_PLANE_LEVELS = {
    925: np.arange(8, 105, 4, dtype=float),      # 实测约 9~96 dagpm
    850: np.arange(72, 177, 4, dtype=float),     # 实测约 77~165 dagpm
    700: np.arange(216, 337, 4, dtype=float),    # 实测约 225~325 dagpm
    200: np.arange(1080, 1261, 8, dtype=float),  # 实测约 1075~1258 dagpm
}

# 200 hPa 南亚高压：业务特征线约 1252 dagpm，高度线每 8 dagpm 一条，
# 取 ≥1256 dagpm（最接近且超过特征线）为红色加粗，其余深灰加粗。
SAH_RED_LINE = 1256.0
GH200_COLORS = tuple(
    "#d40000" if v >= SAH_RED_LINE else "#2a2a2a"
    for v in GH_PLANE_LEVELS[200])
GH200_WIDTHS = tuple(
    2.6 if v >= SAH_RED_LINE else 1.3
    for v in GH_PLANE_LEVELS[200])

# 风速类填色（10米风 / 各气压层风速 / 阵风）统一口径：
# contourf 分档填色，全量程 0~60 m/s（200 hPa 急流核 40~60 m/s 需要区分度，
# ≥60 按最深色溢出），每 2 m/s 一档；同一风速同一颜色，跨层次/产品可横向对比。
# 色标每 5 m/s 标数
WSPD_VMIN, WSPD_VMAX = 0.0, 60.0
WIND10_LEVELS = np.arange(0, 61, 2, dtype=float)
WIND10_TICKS = np.arange(0, 61, 5, dtype=float)

# 整层可降水量（mm）：contourf 每 2 mm 一档（0~70，中国区域典型 5~70），
# ≥70 按最深色溢出；色标每 10 mm 标数
PWAT_LEVELS = np.arange(0, 71, 2, dtype=float)
PWAT_TICKS = np.arange(10, 71, 10, dtype=float)

# 水汽通量散度（1e-7 g/(cm²·hPa·s)）：辐合为负，暴雨落区对应辐合大值
QDIV_LEVELS = np.arange(QDIV_VMIN, QDIV_VMAX + 1, 2, dtype=float)

# 降水相态分类（BoundaryNorm 分类填色）：0 无 / 1 雨 / 2 冻雨 / 3 冰粒 / 4 雪。
# 边界必须用半整数：相态码是整数，若 levels 用 0/1/2... 整数边界，BoundaryNorm
# 会把码 4 归到 [3,4) 显示成冰粒蓝，整体错位一格；半整数边界让整数码落在色块中心。
PTYPE_LEVELS = np.array([-0.5, 0.5, 1.5, 2.5, 3.5, 4.5], dtype=float)
PTYPE_TICKS = np.array([0, 1, 2, 3, 4], dtype=float)

# 水汽通量模（g/(cm·hPa·s)）：contourf 每 1 g 一档（0~30，中国区域低层典型
# 5~30），≥30 按最深色溢出；色标每 5 g 标数
FLUX_LEVELS = np.arange(0, 31, 1, dtype=float)
FLUX_TICKS = np.arange(5, 31, 5, dtype=float)

# 降雪/积雪档位（mm 水当量）：24h 用中央气象台降雪分级并加密（0.5/1 mm 与
# 15/20/30 mm）；3h 与雪深同步加细，特大暴雪/极深积雪为溢出色
SNOW_ACCUM_LEVELS = np.array([0.1, 0.5, 1, 2.5, 5, 10, 15, 20, 30], dtype=float)
SNOW_INTERVAL_LEVELS = np.array([0.1, 0.25, 0.5, 1, 2, 4, 8], dtype=float)
SNOW_DEPTH_LEVELS = np.array([0.2, 0.5, 1, 2, 5, 10, 20, 30, 50], dtype=float)

# 0°C 层高度（冻结高度，m）：0~5000 m 每 250 m 一档，色标每 500 m 标数
HZERO_LEVELS = np.arange(HZERO_VMIN, HZERO_VMAX + 1, 250, dtype=float)
HZERO_TICKS = np.arange(HZERO_VMIN, HZERO_VMAX + 1, 500, dtype=float)

# ---------------------------------------------------------------- 强天气诊断量程
# 组合反射率（dBZ）：雷达业务分档，每 5 dBZ 一档（5~70 共 13 档），>70 溢出深色
DBZ_LEVELS = np.arange(5, 71, 5, dtype=float)
# 对流抑制 CIN（J/kg）：越负抑制越强；-400 以下罕见，超出不填
CIN_LEVELS = np.array([-400, -300, -200, -100, -50, -25, 0], dtype=float)
# 垂直速度（Pa/s）：每 0.25 Pa/s 一档（≈ 2.5 µbar/s 业务口径），±3 覆盖强上升
OMEGA_LEVELS = np.arange(OMEGA_VMIN, OMEGA_VMAX + 0.25, 0.25, dtype=float)
# 最佳抬升指数（K）：每 1 K 一档，负=不稳定
LIFT_LEVELS = np.arange(LIFT_VMIN, LIFT_VMAX + 1, 1, dtype=float)
# 深层风切变（m/s）：每 2.5 m/s 一档（业务 5 kt 口径），0~40
SHEAR_LEVELS = np.arange(SHEAR_VMIN, SHEAR_VMAX + 2.5, 2.5, dtype=float)
# 风暴相对螺旋度（m²/s²）：每 25 m²/s² 一档，0~400
HLCY_LEVELS = np.arange(HLCY_VMIN, HLCY_VMAX + 25, 25, dtype=float)

# 风羽增量（m/s）：中国业务惯例——短杆 2 / 长杆 4 / 大旗 20。
# 旧值（1/2/10）在高空会堆旗：200 hPa 急流 30~60 m/s 画 3~6 面旗，
# matplotlib 容纳不下就把旗杆拉长，于是「越高空风越大、风旗越长」；
# 改用业务增量后 40 m/s 只画 2 面旗，各层风旗长度一致，全杆=4 m/s 读法统一
BARB_INCREMENTS = {"half": 2, "full": 4, "flag": 20}

# 各层比湿填色量程（g/kg）：高层比湿量级远小于低层，统一量程会全图空白
Q_FILL_LEVELS = {
    925: np.arange(0, 22, 1, dtype=float),
    850: np.arange(0, 18, 1, dtype=float),
    700: np.arange(0, 10, 0.5, dtype=float),
    500: np.arange(0, 5, 0.25, dtype=float),
    200: np.arange(0, 1, 0.05, dtype=float),
}

# ---------------------------------------------------------------- 产品级配色（填色层 cmap 重建）
# 重建 = 「代码锚点值/档位 + 新颜色数组」生成同形态色表：连续渐变 / 0~1 位置渐变 /
# 离散分档三种构造各一个 builder 工厂；颜色数必须与注册时的锚点数组等长。
# 未登记重建器的填色层（matplotlib 内置色名，如 pwat/qflux 的 YlGnBu）不支持换色。


def _check_count(layer, colors):
    expected = len(layer.colors) if isinstance(layer.colors, (list, tuple)) else None
    if expected is not None and len(colors) != expected:
        raise ValueError(
            f"图层 {layer.name} 的 colors 需要 {expected} 个（与锚点/档位数一致），"
            f"收到 {len(colors)}")


def _grad_builder(name, values, vmin, vmax):
    """连续渐变重建：values 为数据锚点，与颜色数组一一对应。"""
    def build(layer, colors):
        _check_count(layer, colors)
        return gradient(name, list(zip(values, colors)), vmin, vmax)
    return build


def _norm_builder(name, positions, vmin, vmax):
    """0~1 位置渐变重建：同一套配色映射到任意量程。"""
    def build(layer, colors):
        _check_count(layer, colors)
        return normalized(name, list(zip(positions, colors)), vmin, vmax)
    return build


def _disc_builder(name, levels, over=None):
    """离散分档重建：颜色数 = 档位数（levels 数 - 1），可带溢出色。"""
    def build(layer, colors):
        _check_count(layer, colors)
        cmap = discrete(name, colors)
        if over:
            cmap.set_over(over)
        return cmap
    return build


def _register_rebuilders():
    """登记全部支持产品级配色的填色层；图层定义处的 palette/colors 两字段与这里对应。"""
    temperature = _grad_builder("temperature", T2M_VALUES, T2M_VMIN, T2M_VMAX)
    wind10 = _norm_builder("wind10", WIND10_POSITIONS, WSPD_VMIN, WSPD_VMAX)
    moisture = _norm_builder("rh_pl", MOISTURE_POSITIONS, 0.0, 100.0)
    qdiv = _grad_builder("vapour_flux_divergence", QDIV_VALUES, QDIV_VMIN, QDIV_VMAX)
    omega = _grad_builder("omega", OMEGA_VALUES, OMEGA_VMIN, OMEGA_VMAX)
    register_cmap_rebuilder("t2m_fill", temperature)
    register_cmap_rebuilder("t850_fill", temperature)
    register_cmap_rebuilder("dpt_fill", temperature)
    register_cmap_rebuilder("cape_fill", _disc_builder(
        "cape_levels", CAPE_LEVELS, over=CAPE_COLORS[-1]))
    register_cmap_rebuilder("hlcy_fill", _norm_builder(
        "helicity",
        tuple(i / (len(CAPE_COLORS) - 1) for i in range(len(CAPE_COLORS))),
        0.0, 1.0))
    register_cmap_rebuilder("msl_fill", _grad_builder(
        "mslp_blue_white_red", MSLP_VALUES, MSLP_VMIN, MSLP_VMAX))
    register_cmap_rebuilder("tp_fill", _disc_builder(
        "precip_cma", ACCUM_LEVELS, over=CMA_PRECIP_COLORS[-1]))
    register_cmap_rebuilder("tp_interval_fill", _disc_builder(
        "precip_interval_cma", INTERVAL_LEVELS, over=CMA_PRECIP_COLORS[-1]))
    register_cmap_rebuilder("wspd10_fill", wind10)
    register_cmap_rebuilder("gust_fill", wind10)
    register_cmap_rebuilder("ptype_fill", _disc_builder("ptype", PTYPE_LEVELS))
    register_cmap_rebuilder("snow_accum_fill", _disc_builder(
        "snow_accum", SNOW_ACCUM_LEVELS, over=SNOWFALL_COLORS[-1]))
    register_cmap_rebuilder("snow_interval_fill", _disc_builder(
        "snow_interval", SNOW_INTERVAL_LEVELS, over=SNOWFALL_COLORS[-1]))
    register_cmap_rebuilder("snow_depth_fill", _disc_builder(
        "snow_depth", SNOW_DEPTH_LEVELS, over=SNOWFALL_COLORS[-1]))
    register_cmap_rebuilder("cin_fill", _disc_builder("cin", CIN_LEVELS))
    register_cmap_rebuilder("hzero_fill", _grad_builder(
        "hzero_height", HZERO_VALUES, HZERO_VMIN, HZERO_VMAX))
    register_cmap_rebuilder("w500_fill", omega)
    register_cmap_rebuilder("w700_fill", omega)
    register_cmap_rebuilder("shear06_fill", _grad_builder(
        "bulk_shear", SHEAR_VALUES, SHEAR_VMIN, SHEAR_VMAX))
    register_cmap_rebuilder("lftx_fill", _grad_builder(
        "lifted_index", LIFT_VALUES, LIFT_VMIN, LIFT_VMAX))
    register_cmap_rebuilder("refc_fill", _disc_builder(
        "dbz", DBZ_LEVELS, over=DBZ_COLORS[-1]))
    register_cmap_rebuilder("dt850_fill", _grad_builder(
        "temperature_tendency", TENDENCY_VALUES, -12.0, 12.0))
    for level in PL_LEVELS:
        register_cmap_rebuilder(f"wspd{level}_fill", wind10)
        register_cmap_rebuilder(f"r{level}_fill", moisture)
        register_cmap_rebuilder(
            f"q{level}_fill",
            _norm_builder(f"q_moisture_{level}", MOISTURE_POSITIONS,
                          0.0, float(Q_FILL_LEVELS[level][-1])))
        register_cmap_rebuilder(f"qdiv{level}_fill", qdiv)


_register_rebuilders()


def _discrete(name, levels, colors, over=None):
    cmap = discrete(name, colors)
    if cmap.N != len(levels) - 1:
        raise ValueError(f"{name} 颜色数 {cmap.N} 与区间数 {len(levels) - 1} 不一致")
    if over:
        cmap.set_over(over)
    return cmap


def _isotherm_layers(prefix, field, label_prefix):
    """温度类要素的三级等值线：次要（每 2°C 白）/关键（5/10/20/30 淡灰）/0°C 分界。

    2 米温度与 850 hPa 温度共用同一套画法，保证跨产品、跨模式读图一致。
    """
    reserved = {0.0, 5.0, 10.0, 20.0, 30.0}
    minor = np.array(
        [t for t in np.arange(T2M_VMIN, T2M_VMAX + 2, 2) if t not in reserved],
        dtype=float)
    return {
        f"{prefix}_isotherm_minor": LayerSpec(
            name=f"{prefix}_isotherm_minor", field=field, kind="contour",
            levels=minor, colors="white", linewidths=0.3, alpha=0.5, zorder=3,
            label=f"{label_prefix}次要等温线（每 2°C，白色）"),
        f"{prefix}_isotherm_major": LayerSpec(
            name=f"{prefix}_isotherm_major", field=field, kind="contour",
            levels=np.array([5, 10, 20, 30], dtype=float), colors="#8f8f8f",
            linewidths=0.7, smooth=3, zorder=4, clabel=True,
            clabel_fmt="%.0f", fontsize=6,
            label=f"{label_prefix}关键等温线（5/10/20/30°C，淡灰）"),
        f"{prefix}_zero": LayerSpec(
            name=f"{prefix}_zero", field=field, kind="contour",
            levels=np.array([0.0]), colors="#a855f7", linewidths=1.2,
            smooth=3, zorder=5, clabel=False,
            label=f"{label_prefix}0°C 等温线（亮紫标识，仅此一条线，不标数字）"),
    }


def _build_templates():
    """每次调用都新建 Colormap，两个源的注册表互不共享可变对象。"""
    # 温度填色：连续渐变色标（0.25° 格点上条带式离散色板会产生马赛克噪声，
    # 已验证否决——1°C 分界在平缓区绕格点摆动，交替明暗叠加成棋盘格）
    t2m_cmap = temperature_cmap()
    t2m_norm = Normalize(vmin=T2M_VMIN, vmax=T2M_VMAX)
    templates = {
        # 温度类填色：t2m / t850 同一色标（见 palettes.temperature_cmap）
        "t2m_fill": LayerSpec(
            name="t2m_fill", field="t2m", kind="contourf",
            levels=T2M_LEVELS, cmap=t2m_cmap, norm=t2m_norm,
            palette="temperature", colors=[c for _, c in T2M_ANCHORS],
            extend="both", zorder=1, colorbar=True,
            colorbar_label="2米温度（°C）", colorbar_ticks=T2M_TICKS,
            label="2米温度填色"),
        "t850_fill": LayerSpec(
            name="t850_fill", field="t850", kind="contourf",
            levels=T2M_LEVELS, cmap=temperature_cmap(), norm=t2m_norm,
            palette="temperature", colors=[c for _, c in T2M_ANCHORS],
            extend="both", zorder=1, colorbar=True,
            colorbar_label="850 hPa 温度（°C）", colorbar_ticks=T2M_TICKS,
            label="850 hPa 温度填色（2米温度色阶）"),
        # 网格数值标注（kind="values"，TT 格点图画法）：与对应填色层叠用，
        # 填色面上按格点逐行铺数值；value_stride=0 自动抽稀，颜色走 colors
        "t2m_values": LayerSpec(
            name="t2m_values", field="t2m", kind="values",
            value_stride=0, value_fmt="%.0f", colors="#666666",
            fontsize=5.5, zorder=10,
            label="2米温度格点数值（逐行标注，与温度填色叠用）"),
        "t850_values": LayerSpec(
            name="t850_values", field="t850", kind="values",
            value_stride=0, value_fmt="%.0f", colors="#666666",
            fontsize=5.5, zorder=10,
            label="850 hPa 温度格点数值（逐行标注，与温度填色叠用）"),
        "msl_values": LayerSpec(
            name="msl_values", field="msl", kind="values",
            value_stride=0, value_fmt="%.0f", colors="#666666",
            fontsize=5.5, zorder=10,
            label="海平面气压格点数值（逐行标注，与气压填色叠用）"),
        "cape_fill": LayerSpec(
            name="cape_fill", field="mucape", kind="contourf",
            levels=CAPE_LEVELS,
            cmap=_discrete("cape_levels", CAPE_LEVELS, CAPE_COLORS,
                           over=CAPE_COLORS[-1]),
            palette="cape", colors=list(CAPE_COLORS),
            extend="max", zorder=1, colorbar=True,
            colorbar_label="MUCAPE（J/kg）", colorbar_ticks=CAPE_LEVELS,
            label="最不稳定对流有效位能填色"),
        "msl_contour": LayerSpec(
            name="msl_contour", field="msl", kind="contour",
            levels=np.arange(900, 1061, 5), colors="black", linewidths=1.2,
            alpha=0.85, smooth=3, zorder=4, clabel=True, clabel_fmt="%.0f",
            fontsize=7, label="海平面气压等值线（hPa）"),
        # 海平面气压填色：低压蓝 → 近白 → 高压红，与 500 hPa 高度线叠加使用
        "msl_fill": LayerSpec(
            name="msl_fill", field="msl", kind="contourf",
            levels=np.arange(MSLP_VMIN, MSLP_VMAX + 1, 5),
            cmap=mslp_cmap(), norm=Normalize(vmin=MSLP_VMIN, vmax=MSLP_VMAX),
            palette="mslp", colors=[c for _, c in MSLP_ANCHORS],
            extend="both", alpha=0.85, zorder=1, colorbar=True,
            colorbar_label="海平面气压（hPa）",
            colorbar_ticks=np.arange(940, 1051, 10, dtype=float),
            label=f"海平面气压填色（低压蓝 / {MSLP_CENTER:g} hPa 近白 / 高压红）"),
        # 填色的灰色分界线：与填色同 levels，细线 + 数字，勾勒气压梯度边界并标气压值
        "msl_gray_contour": LayerSpec(
            name="msl_gray_contour", field="msl", kind="contour",
            levels=np.arange(MSLP_VMIN, MSLP_VMAX + 1, 5),
            colors="#666666", linewidths=0.7, alpha=0.85, smooth=0,
            zorder=4, clabel=True, clabel_fmt="%.0f", fontsize=7,
            label="海平面气压灰色分界线（每 4 hPa，标气压值）"),
        # 全图最高/最低气压：H/L 在上、数值在下
        "msl_extrema": LayerSpec(
            name="msl_extrema", field="msl", kind="extrema",
            extrema_radius=8, extrema_min=998.0, extrema_max=1030.0,
            extrema_min_sep=24, extrema_fontsize=11, zorder=6,
            label="显著高/低压中心（H≥1030 红 / L≤998 蓝，标中心值）"),
        # 累积降水等值线：与相态填色叠加，标雨量数值（产品 rain_phase 用）
        "tp_contour": LayerSpec(
            name="tp_contour", field="tp", kind="contour",
            levels=np.array([0.1, 1, 5, 10, 25, 50, 100, 250], dtype=float),
            colors="#3a3a3a", linewidths=0.7, alpha=0.9, smooth=0,
            zorder=3, clabel=True, clabel_fmt="%g", fontsize=6,
            label="累积降水量等值线（mm，标数值）"),
        "tp_fill": LayerSpec(
            name="tp_fill", field="tp", kind="contourf",
            levels=ACCUM_LEVELS,
            # 5 个区间用前 5 色，≥250 的特大暴雨色作为溢出色（extend="max"）
            cmap=_discrete("precip_cma", ACCUM_LEVELS, CMA_PRECIP_COLORS[:-1],
                           over=CMA_PRECIP_COLORS[-1]),
            palette="cma_precip", colors=list(CMA_PRECIP_COLORS[:-1]),
            extend="max", alpha=0.92, zorder=1, colorbar=True,
            colorbar_label="累积降水量（mm）",
            colorbar_ticks=ACCUM_LEVELS, label="累积降水量填色（中央气象台分级）"),
        "tp_interval_fill": LayerSpec(
            name="tp_interval_fill", field="tp_interval", kind="contourf",
            levels=INTERVAL_LEVELS,
            # 中央气象台短时分级：5 个区间用前 5 色，≥30 的特大暴雨色作溢出色
            cmap=_discrete("precip_interval_cma", INTERVAL_LEVELS,
                           CMA_PRECIP_COLORS[:-1], over=CMA_PRECIP_COLORS[-1]),
            palette="cma_precip", colors=list(CMA_PRECIP_COLORS[:-1]),
            extend="max", alpha=0.92, zorder=1, colorbar=True,
            colorbar_label="时段降水量（mm）",
            colorbar_ticks=INTERVAL_LEVELS,
            label="时段降水量填色（中央气象台短时分级）"),
        # 时段降水等值线：与时段填色叠加，档位用短时分级值（中央气象台分级）
        "tp_interval_contour": LayerSpec(
            name="tp_interval_contour", field="tp_interval", kind="contour",
            levels=np.array([0.1, 2, 4, 8, 15, 30], dtype=float),
            colors="#3a3a3a", linewidths=0.7, alpha=0.9, smooth=0,
            zorder=3, clabel=True, clabel_fmt="%g", fontsize=6,
            label="时段降水量等值线（mm，标数值）"),
        # 10 米风速填色 + 风羽：颜色即风速，读图不再依赖数旗子
        "wspd10_fill": LayerSpec(
            name="wspd10_fill", field="wspd10", kind="contourf",
            levels=WIND10_LEVELS,
            cmap=normalized("wind10", WIND10_STOPS, WSPD_VMIN, WSPD_VMAX),
            norm=Normalize(vmin=WSPD_VMIN, vmax=WSPD_VMAX),
            palette="wind10", colors=[c for _, c in WIND10_STOPS],
            extend="max", alpha=0.85, zorder=1, colorbar=True,
            colorbar_label="10米风速（m/s）", colorbar_ticks=WIND10_TICKS,
            label="10米风速填色（0~60 m/s，每 2 m/s 一档）"),
        "uv10_barbs": LayerSpec(
            name="uv10_barbs", fields=("u10", "v10"), kind="barbs",
            colors="#3a3a3a", linewidths=0.6, alpha=0.8, zorder=5,
            barb_length=4.5, barb_density=70, barb_increments=dict(BARB_INCREMENTS),
            # 深灰大旗，单一风格：预置产品与自由叠图观感一致
            label="10米风羽（m/s）"),
        # 10 米阵风：官方直接提供的成品量（EC 10fg / GFS GUST），与风速同一色阶口径
        "gust_fill": LayerSpec(
            name="gust_fill", field="gust", kind="contourf",
            levels=WIND10_LEVELS,
            cmap=normalized("gust", WIND10_STOPS, WSPD_VMIN, WSPD_VMAX),
            norm=Normalize(vmin=WSPD_VMIN, vmax=WSPD_VMAX),
            palette="wind10", colors=[c for _, c in WIND10_STOPS],
            extend="max", alpha=0.85, zorder=1, colorbar=True,
            colorbar_label="10米阵风（m/s）", colorbar_ticks=WIND10_TICKS,
            label="10米阵风填色（0~60 m/s，每 2 m/s 一档）"),
        # 整层可降水量：contourf 每 2 mm 一档（湿区越深水汽越足）
        "pwat_fill": LayerSpec(
            name="pwat_fill", field="pwat", kind="contourf",
            levels=PWAT_LEVELS, cmap="YlGnBu",
            norm=Normalize(vmin=PWAT_LEVELS[0], vmax=PWAT_LEVELS[-1]),
            extend="max", alpha=0.9, zorder=1, colorbar=True,
            colorbar_label="整层可降水量（mm）",
            colorbar_ticks=PWAT_TICKS,
            label="整层可降水量填色（每 2 mm 一档）"),
        # 降水相态：分类填色（BoundaryNorm），色标用文字标签代替数字档位
        "ptype_fill": LayerSpec(
            name="ptype_fill", field="ptype", kind="contourf",
            levels=PTYPE_LEVELS, cmap=discrete("ptype", PTYPE_COLORS),
            norm=BoundaryNorm(PTYPE_LEVELS, len(PTYPE_COLORS)),
            palette="ptype", colors=list(PTYPE_COLORS),
            extend="neither", alpha=0.85, zorder=1, colorbar=True,
            colorbar_label="降水相态",
            colorbar_ticks=PTYPE_TICKS, colorbar_ticklabels=PTYPE_TICKLABELS,
            label="降水相态填色（雨/冻雨/冰粒/雪）"),
        # ---------------------------------------------------------------- 雪：粉暖离散填色（灰 → 白 → 粉，末色作溢出）
        "snow_accum_fill": LayerSpec(
            name="snow_accum_fill", field="sf", kind="contourf",
            levels=SNOW_ACCUM_LEVELS,
            cmap=_discrete("snow_accum", SNOW_ACCUM_LEVELS,
                           SNOWFALL_COLORS[:len(SNOW_ACCUM_LEVELS) - 1],
                           over=SNOWFALL_COLORS[-1]),
            palette="snowfall",
            colors=list(SNOWFALL_COLORS[:len(SNOW_ACCUM_LEVELS) - 1]),
            extend="max", alpha=0.92, zorder=1, colorbar=True,
            colorbar_label="降雪量（mm 水当量）",
            colorbar_ticks=SNOW_ACCUM_LEVELS,
            label="降雪量填色（中央气象台降雪分级）"),
        "snow_interval_fill": LayerSpec(
            name="snow_interval_fill", field="sf_interval", kind="contourf",
            levels=SNOW_INTERVAL_LEVELS,
            cmap=_discrete("snow_interval", SNOW_INTERVAL_LEVELS,
                           SNOWFALL_COLORS[:len(SNOW_INTERVAL_LEVELS) - 1],
                           over=SNOWFALL_COLORS[-1]),
            palette="snowfall",
            colors=list(SNOWFALL_COLORS[:len(SNOW_INTERVAL_LEVELS) - 1]),
            extend="max", alpha=0.92, zorder=1, colorbar=True,
            colorbar_label="时段降雪量（mm 水当量）",
            colorbar_ticks=SNOW_INTERVAL_LEVELS,
            label="时段降雪量填色（粉暖色阶）"),
        "snow_depth_fill": LayerSpec(
            name="snow_depth_fill", field="sd", kind="contourf",
            levels=SNOW_DEPTH_LEVELS,
            cmap=_discrete("snow_depth", SNOW_DEPTH_LEVELS,
                           SNOWFALL_COLORS[:len(SNOW_DEPTH_LEVELS) - 1],
                           over=SNOWFALL_COLORS[-1]),
            palette="snowfall",
            colors=list(SNOWFALL_COLORS[:len(SNOW_DEPTH_LEVELS) - 1]),
            extend="max", alpha=0.92, zorder=1, colorbar=True,
            colorbar_label="积雪深度（mm）",
            colorbar_ticks=SNOW_DEPTH_LEVELS,
            label="积雪深度填色（粉暖色阶）"),
        # 0°C 层高度（冻结高度）：由气压层温度/高度插值派生（shared.derive）
        "hzero_fill": LayerSpec(
            name="hzero_fill", field="hzero", kind="contourf",
            levels=HZERO_LEVELS, cmap=hzero_cmap(),
            norm=Normalize(vmin=HZERO_VMIN, vmax=HZERO_VMAX),
            palette="hzero", colors=[c for _, c in HZERO_ANCHORS],
            extend="max", alpha=0.92, zorder=1, colorbar=True,
            colorbar_label="0°C 层高度（m）", colorbar_ticks=HZERO_TICKS,
            label="0°C 层高度（冻结高度）填色（低=冷蓝 / 高=暖红）"),
        # ---------------------------------------------------------------- 强天气与对流诊断
        # 2 米露点：温度同款连续色阶（露点即湿度温度口径，同色同温跨产品可对照）
        "dpt_fill": LayerSpec(
            name="dpt_fill", field="dpt", kind="contourf",
            levels=T2M_LEVELS, cmap=temperature_cmap(),
            norm=Normalize(vmin=T2M_VMIN, vmax=T2M_VMAX),
            palette="temperature", colors=[c for _, c in T2M_ANCHORS],
            extend="both", zorder=1, colorbar=True,
            colorbar_label="2米露点（°C）", colorbar_ticks=T2M_TICKS,
            label="2米露点填色（温度色阶）"),
        # 垂直速度（omega，Pa/s）：负=上升（蓝紫，对应降水/对流抬升）正=下沉（橙红）
        "w500_fill": LayerSpec(
            name="w500_fill", field="w500", kind="contourf",
            levels=OMEGA_LEVELS, cmap=omega_cmap(),
            norm=Normalize(vmin=OMEGA_VMIN, vmax=OMEGA_VMAX),
            palette="tendency", colors=[c for _, c in OMEGA_ANCHORS],
            extend="both", alpha=0.9, zorder=1, colorbar=True,
            colorbar_label="500 hPa 垂直速度（Pa/s，负=上升）",
            colorbar_ticks=np.arange(-3, 3.01, 0.5),
            label="500 hPa 垂直速度填色（每 0.25 Pa/s 一档，负=上升）"),
        "w700_fill": LayerSpec(
            name="w700_fill", field="w700", kind="contourf",
            levels=OMEGA_LEVELS, cmap=omega_cmap(),
            norm=Normalize(vmin=OMEGA_VMIN, vmax=OMEGA_VMAX),
            palette="tendency", colors=[c for _, c in OMEGA_ANCHORS],
            extend="both", alpha=0.9, zorder=1, colorbar=True,
            colorbar_label="700 hPa 垂直速度（Pa/s，负=上升）",
            colorbar_ticks=np.arange(-3, 3.01, 0.5),
            label="700 hPa 垂直速度填色（每 0.25 Pa/s 一档，负=上升）"),
        # 深层风切变（0-6 km，V500−V10m）：深对流组织度关键参数
        "shear06_fill": LayerSpec(
            name="shear06_fill", field="shear06", kind="contourf",
            levels=SHEAR_LEVELS, cmap=shear_cmap(),
            norm=Normalize(vmin=SHEAR_VMIN, vmax=SHEAR_VMAX),
            palette="shear", colors=[c for _, c in SHEAR_ANCHORS],
            extend="max", alpha=0.9, zorder=1, colorbar=True,
            colorbar_label="0-6 km 风切变（m/s）",
            colorbar_ticks=np.arange(0, 41, 5),
            label="深层风切变填色（每 2.5 m/s 一档，V500−V10m）"),
        # 对流抑制 CIN（GFS）：负值越负抑制越强；雪色板反向（深蓝=强抑制）
        "cin_fill": LayerSpec(
            name="cin_fill", field="cin", kind="contourf",
            levels=CIN_LEVELS,
            cmap=_discrete("cin", CIN_LEVELS, SNOW_COLD_COLORS[::-1]),
            palette="snow", colors=list(SNOW_COLD_COLORS[::-1]),
            extend="neither", alpha=0.92, zorder=1, colorbar=True,
            colorbar_label="对流抑制 CIN（J/kg，越负抑制越强）",
            colorbar_ticks=CIN_LEVELS,
            label="对流抑制 CIN 填色（冷色阶反向）"),
        # 最佳抬升指数（GFS 4LFTX，K）：负=不稳定（橙红）正=稳定（蓝紫）
        "lftx_fill": LayerSpec(
            name="lftx_fill", field="lftx", kind="contourf",
            levels=LIFT_LEVELS, cmap=lift_cmap(),
            norm=Normalize(vmin=LIFT_VMIN, vmax=LIFT_VMAX),
            palette="tendency", colors=[c for _, c in LIFT_ANCHORS],
            extend="both", alpha=0.9, zorder=1, colorbar=True,
            colorbar_label="最佳抬升指数（K，负=不稳定）",
            colorbar_ticks=np.arange(-12, 12.01, 2),
            label="最佳抬升指数填色（每 1 K 一档，负=不稳定）"),
        # 风暴相对螺旋度（GFS HLCY，m²/s²）：CAPE 色系分档
        "hlcy_fill": LayerSpec(
            name="hlcy_fill", field="hlcy", kind="contourf",
            levels=HLCY_LEVELS, cmap=hlcy_cmap(),
            norm=Normalize(vmin=HLCY_VMIN, vmax=HLCY_VMAX),
            palette="cape", colors=list(CAPE_COLORS),
            extend="max", alpha=0.9, zorder=1, colorbar=True,
            colorbar_label="0-3 km 风暴相对螺旋度（m²/s²）",
            colorbar_ticks=np.arange(0, 401, 50),
            label="风暴相对螺旋度填色（每 25 m²/s² 一档，CAPE 色系）"),
        # 组合反射率（GFS REFC，dBZ）：雷达业务分档（每 5 dBZ），>70 用色板末色溢出
        "refc_fill": LayerSpec(
            name="refc_fill", field="refc", kind="contourf",
            levels=DBZ_LEVELS, cmap=_discrete("dbz", DBZ_LEVELS, DBZ_COLORS[:-1],
                                              over=DBZ_COLORS[-1]),
            palette="dbz", colors=list(DBZ_COLORS[:-1]),
            extend="max", alpha=0.92, zorder=1, colorbar=True,
            colorbar_label="组合反射率（dBZ）",
            colorbar_ticks=DBZ_LEVELS,
            label="组合反射率填色（雷达色阶）"),
    }

    templates.update(_isotherm_layers("t2m", "t2m", "2米温度"))
    templates.update(_isotherm_layers("t850", "t850", "850 hPa 温度"))

    # 500 hPa 位势高度线（每 4 dagpm 深灰，588 粗红 / >588 深紫，天气学经典画法）
    templates["gh500_contour"] = LayerSpec(
        name="gh500_contour", field="gh500", kind="contour",
        levels=GH_LEVELS, colors=GH_COLORS, linewidths=GH_WIDTHS,
        smooth=3, zorder=4, clabel=True, clabel_fmt="%.0f", fontsize=7,
        label="500 hPa 位势高度线（每 4 dagpm 深灰；588 粗红 / >588 深紫）")
    # 200 hPa：普通高度线黑色加粗，≥1256 dagpm（南亚高压强度）红色加粗；
    # 其余层次仍是深灰等高线，每 8 dagpm 一条。
    for level, levels in GH_PLANE_LEVELS.items():
        if level == 200:
            colors, widths = GH200_COLORS, GH200_WIDTHS
            label = "200 hPa 位势高度线（每 8 dagpm，深灰；≥1256 dagpm 南亚高压红色加粗）"
        else:
            colors, widths = "#5a5a5a", 1.0
            step = int(levels[1] - levels[0])
            label = f"{level} hPa 位势高度线（每 {step} dagpm，深灰）"
        templates[f"gh{level}_contour"] = LayerSpec(
            name=f"gh{level}_contour", field=f"gh{level}", kind="contour",
            levels=levels, colors=colors, linewidths=widths, alpha=1.0,
            smooth=3, zorder=4, clabel=True, clabel_fmt="%.0f", fontsize=6.5,
            label=label)

    # 850 hPa 24 小时变温：橙（升温→红）/ 蓝（降温→紫）发散色阶，0 附近近白
    templates["dt850_fill"] = LayerSpec(
        name="dt850_fill", field="dt850", kind="contourf",
        levels=np.arange(-12, 12.01, 0.5), cmap=tendency_cmap(),
        norm=Normalize(vmin=-12.0, vmax=12.0),
        palette="tendency", colors=[c for _, c in TENDENCY_ANCHORS],
        extend="both", zorder=1,
        colorbar=True, colorbar_label="850 hPa 24h 变温（°C）",
        colorbar_ticks=np.arange(-12, 12.01, 1, dtype=float),
        label="850 hPa 变温填色（橙暖 / 蓝冷）")
    templates["dt850_contour"] = LayerSpec(
        name="dt850_contour", field="dt850", kind="contour",
        levels=np.array([v for v in range(-12, 13, 3) if v != 0], dtype=float),
        colors="#8f8f8f", linewidths=0.45, alpha=0.75, smooth=3, zorder=4,
        clabel=True, clabel_fmt="%.0f", fontsize=6,
        label="变温等值线（每 3°C，淡灰细线）")

    # 地面气压等压线：黑色实线（与 500 hPa 高度线靠粗细/数值标注区分）
    templates["sp_isobar"] = LayerSpec(
        name="sp_isobar", field="sp", kind="contour",
        levels=np.arange(560, 1041, 20, dtype=float), colors="black",
        linewidths=1.0, alpha=0.85, smooth=3, zorder=3, clabel=False,
        label="地面等压线（每 20 hPa，黑色）")

    r_cmap = normalized("rh_pl", MOISTURE_STOPS, 0.0, 100.0)
    r_norm = Normalize(vmin=0.0, vmax=100.0)
    r_ticks = np.arange(0, 101, 5, dtype=float)
    r_colors = [c for _, c in MOISTURE_STOPS]
    q_levels = np.arange(2, 22, 2, dtype=float)
    # 比湿填色按层次给量程：高层比湿量级远小于低层，统一 2~20 g/kg 会全图空白。
    # 量程表在模块级 Q_FILL_LEVELS（重建器也用它），这里只引用。
    for level in PL_LEVELS:
        # 水汽通量：通量模填色（弱通量区透明）+ 水汽风羽（q·V 分量）
        templates[f"qflux{level}_fill"] = LayerSpec(
            name=f"qflux{level}_fill", field=f"qflux{level}", kind="contourf",
            levels=FLUX_LEVELS, cmap="YlGnBu",
            norm=Normalize(vmin=FLUX_LEVELS[0], vmax=FLUX_LEVELS[-1]),
            extend="max", alpha=0.9, zorder=1, colorbar=True,
            colorbar_label=f"{level} hPa 水汽通量（g/(cm·hPa·s)）",
            colorbar_ticks=FLUX_TICKS,
            label=f"{level} hPa 水汽通量模填色（每 1 g 一档）")
        templates[f"quv{level}_barbs"] = LayerSpec(
            name=f"quv{level}_barbs", fields=(f"qu{level}", f"qv{level}"),
            kind="barbs", colors="#3a3a3a", linewidths=0.5, alpha=0.8,
            zorder=5, barb_length=4.0, barb_density=70,
            barb_increments=dict(BARB_INCREMENTS),
            label=f"{level} hPa 水汽风羽（q·V/g）")
        # 水汽通量产品（925/850/700）的风矢箭头：配方用箭头不用风旗；
        # quiver_unit 方向模式：矢量归一化、箭头等长（约 0.16 英寸）只表输送方向，
        # 近黑高对比压在填色上；抽稀目标 60（屏距下限兜底防压盖）；
        # 强度看填色色标；风旗图层仍注册，可 --layers quv{层}_barbs 自由叠回
        if level in (925, 850, 700):
            templates[f"quv{level}_quiver"] = LayerSpec(
                name=f"quv{level}_quiver", fields=(f"qu{level}", f"qv{level}"),
                kind="quiver", colors="#1a1a1a", linewidths=0.6, alpha=0.9,
                zorder=5, barb_density=60, quiver_width=0.0016,
                quiver_unit=True, quiver_scale=55.0,
                label=f"{level} hPa 水汽风矢箭头（等长只表方向，近黑）")
        # 200 hPa 急流风速大、风羽天然密集：抽稀目标减半、旗长略缩，避免压叠
        barb_density, barb_length = ((45, 4.2) if level == 200 else (70, 4.5))
        templates[f"uv{level}_barbs"] = LayerSpec(
            name=f"uv{level}_barbs", fields=(f"u{level}", f"v{level}"),
            kind="barbs", colors="#3a3a3a", linewidths=0.6, alpha=0.8,
            zorder=5, barb_length=barb_length, barb_density=barb_density,
            barb_increments=dict(BARB_INCREMENTS),
            label=f"{level} hPa 风羽（m/s）")
        if level == 200:
            # 高空流场不用风旗（风羽），改用深灰风矢箭头；抽稀密度与 200 hPa 风羽一致
            templates["uv200_quiver"] = LayerSpec(
                name="uv200_quiver", fields=("u200", "v200"), kind="quiver",
                colors="#4a4a4a", linewidths=0.6, alpha=0.9, zorder=5,
                barb_density=30, quiver_width=0.0016,
                label="200 hPa 风矢箭头（深灰，m/s）")
        # 各层风速填色（含 200 hPa）：与 10 米风同款分档口径，全量程 0~60 m/s
        templates[f"wspd{level}_fill"] = LayerSpec(
            name=f"wspd{level}_fill", field=f"wspd{level}", kind="contourf",
            levels=WIND10_LEVELS,
            cmap=normalized("wind10", WIND10_STOPS, WSPD_VMIN, WSPD_VMAX),
            norm=Normalize(vmin=WSPD_VMIN, vmax=WSPD_VMAX),
            palette="wind10", colors=[c for _, c in WIND10_STOPS],
            extend="max", alpha=0.85, zorder=1, colorbar=True,
            colorbar_label=f"{level} hPa 风速（m/s）",
            colorbar_ticks=WIND10_TICKS,
            label=f"{level} hPa 风速填色（0~60 m/s，每 2 m/s 一档）")
        # 水汽通量散度：辐合（负，蓝紫）与辐散（正，橙红）发散填色
        templates[f"qdiv{level}_fill"] = LayerSpec(
            name=f"qdiv{level}_fill", field=f"qdiv{level}", kind="contourf",
            levels=QDIV_LEVELS, cmap=qdiv_cmap(),
            norm=Normalize(vmin=QDIV_VMIN, vmax=QDIV_VMAX),
            palette="tendency", colors=[c for _, c in QDIV_ANCHORS],
            extend="both", alpha=0.9, zorder=1, colorbar=True,
            colorbar_label=f"{level} hPa 水汽通量散度（1e-7 g/(cm²·hPa·s)）",
            colorbar_ticks=QDIV_LEVELS[::2],
            label=f"{level} hPa 水汽通量散度填色（蓝=辐合）")
        templates[f"r{level}_fill"] = LayerSpec(
            name=f"r{level}_fill", field=f"r{level}", kind="contourf",
            levels=np.arange(0, 101, 5), cmap=r_cmap, norm=r_norm,
            palette="moisture", colors=r_colors,
            extend="both", zorder=1, colorbar=True,
            colorbar_label=f"{level} hPa 相对湿度（%）", colorbar_ticks=r_ticks,
            label=f"{level} hPa 相对湿度填色（>100% 填最深蓝紫）")
        q_fill = Q_FILL_LEVELS[level]
        # 比湿填色改用相对湿度同款 MOISTURE_STOPS 冷色渐变（干棕→湿蓝紫），
        # 与 RH 读图语义对齐；量程仍按各层 g/kg 单独映射
        q_cmap = normalized(f"q_moisture_{level}", MOISTURE_STOPS,
                            0.0, float(q_fill[-1]))
        q_norm = Normalize(vmin=0.0, vmax=float(q_fill[-1]))
        templates[f"q{level}_fill"] = LayerSpec(
            name=f"q{level}_fill", field=f"q{level}", kind="contourf",
            levels=q_fill, cmap=q_cmap, norm=q_norm,
            palette="moisture", colors=r_colors,
            extend="max", alpha=0.9, zorder=1, colorbar=True,
            colorbar_label=f"{level} hPa 比湿（g/kg）",
            colorbar_ticks=q_fill[::max(1, len(q_fill) // 6)],
            label=f"{level} hPa 比湿填色（相对湿度色阶，g/kg）")
        templates[f"q{level}_contour"] = LayerSpec(
            name=f"q{level}_contour", field=f"q{level}", kind="contour",
            levels=q_levels, colors="#2f6b8f", linewidths=0.6, alpha=0.85,
            smooth=3, zorder=4, clabel=True, clabel_fmt="%.0f", fontsize=6,
            label=f"{level} hPa 比湿等值线（g/kg，深青蓝）")
    return templates


COMMON_LAYER_NAMES = frozenset((
    "t2m_fill", "t2m_isotherm_minor", "t2m_isotherm_major", "t2m_zero",
    "t2m_values", "t850_values", "msl_values",
    "t850_fill", "t850_isotherm_minor", "t850_isotherm_major", "t850_zero",
    "cape_fill", "msl_contour", "msl_fill", "msl_gray_contour", "msl_extrema",
    "gh500_contour", "sp_isobar",
    *(f"gh{level}_contour" for level in GH_PLANE_LEVELS),
    "tp_fill", "tp_contour", "tp_interval_fill", "tp_interval_contour",
    "wspd10_fill", "uv10_barbs",
    "dt850_fill", "dt850_contour",
    *(f"qflux{level}_fill" for level in PL_LEVELS),
    *(f"quv{level}_barbs" for level in PL_LEVELS),
    *(f"quv{level}_quiver" for level in (925, 850, 700)),
    *(f"uv{level}_barbs" for level in PL_LEVELS),
    "uv200_quiver",
    *(f"r{level}_fill" for level in PL_LEVELS),
    *(f"q{level}_fill" for level in PL_LEVELS),
    *(f"q{level}_contour" for level in PL_LEVELS),
    "snow_accum_fill", "snow_interval_fill", "snow_depth_fill",
    "hzero_fill",
    "dpt_fill", "w500_fill", "w700_fill", "shear06_fill",
    "cin_fill", "lftx_fill", "hlcy_fill", "refc_fill"))

# 2 米温度图层组合（t2m 产品配方）已随产品定义迁入 config/color.json / product.json 的
# products 段；图层仍在此注册，配方与产品级配色一律在 JSON 里维护。


def register_common_layers(field_map=None, text_map=None):
    """把共享图层注册进**当前激活**的数据源表。

    field_map: {图层名: 字段名 或 (u字段, v字段)}，只覆盖字段名，不改画法。
    text_map : {图层名: {label/colorbar_label: ...}}，只覆盖文案。
    """
    field_map, text_map = dict(field_map or {}), dict(text_map or {})
    unknown = (set(field_map) | set(text_map)) - COMMON_LAYER_NAMES
    if unknown:
        raise ValueError(f"未知共享图层 {sorted(unknown)}，可用：{sorted(COMMON_LAYER_NAMES)}")
    for name, template in _build_templates().items():
        patch = {}
        if name in field_map:
            value = field_map[name]
            if isinstance(value, (list, tuple)):
                patch.update(field=None, fields=tuple(value))
            else:
                patch["field"] = value
        patch.update(text_map.get(name, {}))
        register_layer(replace(template, **patch) if patch else template)
    return sorted(COMMON_LAYER_NAMES)
