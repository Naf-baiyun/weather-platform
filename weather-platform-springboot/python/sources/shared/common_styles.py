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

from core.spec import LayerSpec, register_layer
from .palettes import (CMA_PRECIP_COLORS, CAPE_COLORS, WIND10_STOPS,
                       WIND_SPEED_STOPS, WIND_SPEED_LIGHT_STOPS,
                       T2M_TICKS, T2M_VMAX, T2M_VMIN,
                       MOISTURE_STOPS, PRECIP_COLORS, PRECIP_OVER_COLOR,
                       PTYPE_COLORS, PTYPE_TICKLABELS, QDIV_VMIN, QDIV_VMAX,
                       MSLP_VMIN, MSLP_VMAX, MSLP_CENTER,
                       discrete, normalized, mslp_cmap, qdiv_cmap,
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
LINE_588 = 588.0
GH_LOW = np.arange(480, LINE_588, 2, dtype=float)
GH_HIGH = np.arange(LINE_588 + 2, 620, 2, dtype=float)
GH_LEVELS = np.concatenate((GH_LOW, [LINE_588], GH_HIGH))
GH_COLORS = (["#4a4a4a"] * len(GH_LOW) + ["#d40000"]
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

# 10 米风速填色：0~40 m/s，每 2 m/s 一档（与阵风同档距，风场结构显出来）
WIND10_LEVELS = np.arange(0, 41, 2, dtype=float)
WIND10_TICKS = np.arange(0, 41, 2, dtype=float)

# 阵风填色：单独细化到每 2 m/s 一档、色标每 2 m/s 标数
GUST_LEVELS = np.arange(0, 41, 2, dtype=float)
GUST_TICKS = np.arange(0, 41, 2, dtype=float)

# 气压层风速填色：只填 ≥6 m/s 的大值区，弱风区透明（急流/低空急流大值突出）
WSPD_THRESHOLD = 6.0
WSPD_VMAX = 40.0
WSPD_LEVELS = np.arange(WSPD_THRESHOLD, WSPD_VMAX + 2, 2, dtype=float)
WSPD_TICKS = np.arange(WSPD_THRESHOLD, WSPD_VMAX + 1, 4, dtype=float)

# 整层可降水量（mm）：1 mm 一档共 70 档连续渐变，中国区域典型 5~70
PWAT_LEVELS = np.arange(1, 71, 1, dtype=float)
PWAT_TICKS = np.arange(10, 71, 10, dtype=float)

# 水汽通量散度（1e-7 g/(cm²·hPa·s)）：辐合为负，暴雨落区对应辐合大值
QDIV_LEVELS = np.arange(QDIV_VMIN, QDIV_VMAX + 1, 2, dtype=float)

# 降水相态分类（BoundaryNorm 分类填色）：0 无 / 1 雨 / 2 冻雨 / 3 冰粒 / 4 雪。
# 边界必须用半整数：相态码是整数，若 levels 用 0/1/2... 整数边界，BoundaryNorm
# 会把码 4 归到 [3,4) 显示成冰粒蓝，整体错位一格；半整数边界让整数码落在色块中心。
PTYPE_LEVELS = np.array([-0.5, 0.5, 1.5, 2.5, 3.5, 4.5], dtype=float)
PTYPE_TICKS = np.array([0, 1, 2, 3, 4], dtype=float)

# 水汽通量模分档（g/(cm·hPa·s)）：1 g 一档共 30 档连续渐变，1 起画
FLUX_LEVELS = np.arange(1, 31, 1, dtype=float)
FLUX_TICKS = np.arange(5, 31, 5, dtype=float)

BARB_INCREMENTS = {"half": 1, "full": 2, "flag": 10}   # m/s，不用 matplotlib 的节语义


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
            extend="both", zorder=1, colorbar=True,
            colorbar_label="2米温度（°C）", colorbar_ticks=T2M_TICKS,
            label="2米温度填色"),
        "t850_fill": LayerSpec(
            name="t850_fill", field="t850", kind="contourf",
            levels=T2M_LEVELS, cmap=temperature_cmap(), norm=t2m_norm,
            extend="both", zorder=1, colorbar=True,
            colorbar_label="850 hPa 温度（°C）", colorbar_ticks=T2M_TICKS,
            label="850 hPa 温度填色（2米温度色阶）"),
        "cape_fill": LayerSpec(
            name="cape_fill", field="mucape", kind="contourf",
            levels=CAPE_LEVELS,
            cmap=_discrete("cape_levels", CAPE_LEVELS, CAPE_COLORS,
                           over=CAPE_COLORS[-1]),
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
            extend="max", alpha=0.92, zorder=1, colorbar=True,
            colorbar_label="累积降水量（mm）",
            colorbar_ticks=ACCUM_LEVELS, label="累积降水量填色（中央气象台分级）"),
        "tp_interval_fill": LayerSpec(
            name="tp_interval_fill", field="tp_interval", kind="contourf",
            levels=INTERVAL_LEVELS,
            # 中央气象台短时分级：5 个区间用前 5 色，≥30 的特大暴雨色作溢出色
            cmap=_discrete("precip_interval_cma", INTERVAL_LEVELS,
                           CMA_PRECIP_COLORS[:-1], over=CMA_PRECIP_COLORS[-1]),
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
            levels=WIND10_LEVELS, cmap=normalized("wind10", WIND10_STOPS, 0.0, 40.0),
            norm=Normalize(vmin=0.0, vmax=40.0), extend="max", alpha=0.85,
            zorder=1, colorbar=True, colorbar_label="10米风速（m/s）",
            colorbar_ticks=WIND10_TICKS, label="10米风速填色"),
        "uv10_barbs": LayerSpec(
            name="uv10_barbs", fields=("u10", "v10"), kind="barbs",
            colors="#3a3a3a", linewidths=0.6, alpha=0.8, zorder=5,
            barb_length=4.5, barb_density=70, barb_increments=dict(BARB_INCREMENTS),
            # 深灰大旗，单一风格：预置产品与自由叠图观感一致
            label="10米风羽（m/s）"),
        # 10 米阵风：官方直接提供的成品量（EC 10fg / GFS GUST），色阶沿用 10 米风速、刻度细化到 2 m/s
        "gust_fill": LayerSpec(
            name="gust_fill", field="gust", kind="contourf",
            levels=GUST_LEVELS, cmap=normalized("gust", WIND10_STOPS, 0.0, 40.0),
            norm=Normalize(vmin=0.0, vmax=40.0), extend="max", alpha=0.85,
            zorder=1, colorbar=True, colorbar_label="10米阵风（m/s）",
            colorbar_ticks=GUST_TICKS, label="10米阵风填色（每 2 m/s）"),
        # 整层可降水量：暴雨潜势的整柱指标，湿区越深水汽越足
        "pwat_fill": LayerSpec(
            name="pwat_fill", field="pwat", kind="contourf",
            levels=PWAT_LEVELS, cmap="YlGnBu", extend="max", alpha=0.9,
            zorder=1, colorbar=True, colorbar_label="整层可降水量（mm）",
            colorbar_ticks=PWAT_TICKS, label="整层可降水量填色"),
        # 降水相态：分类填色（BoundaryNorm），色标用文字标签代替数字档位
        "ptype_fill": LayerSpec(
            name="ptype_fill", field="ptype", kind="contourf",
            levels=PTYPE_LEVELS, cmap=discrete("ptype", PTYPE_COLORS),
            norm=BoundaryNorm(PTYPE_LEVELS, len(PTYPE_COLORS)),
            extend="neither", alpha=0.85, zorder=1, colorbar=True,
            colorbar_label="降水相态",
            colorbar_ticks=PTYPE_TICKS, colorbar_ticklabels=PTYPE_TICKLABELS,
            label="降水相态填色（雨/冻雨/冰粒/雪）"),
    }

    templates.update(_isotherm_layers("t2m", "t2m", "2米温度"))
    templates.update(_isotherm_layers("t850", "t850", "850 hPa 温度"))

    # 500 hPa 位势高度线（588 粗红 / >588 深紫，天气学经典画法）
    templates["gh500_contour"] = LayerSpec(
        name="gh500_contour", field="gh500", kind="contour",
        levels=GH_LEVELS, colors=GH_COLORS, linewidths=GH_WIDTHS,
        smooth=3, zorder=4, clabel=True, clabel_fmt="%.0f", fontsize=7,
        label="500 hPa 位势高度线（588 粗红 / >588 深紫，dagpm）")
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
        norm=Normalize(vmin=-12.0, vmax=12.0), extend="both", zorder=1,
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
    q_levels = np.arange(2, 22, 2, dtype=float)
    # 200 hPa 高空流场单独用浅色风速色标，其他气压层沿用原色阶
    wspd_light = normalized("wspd200_light", WIND_SPEED_LIGHT_STOPS,
                            WSPD_THRESHOLD, WSPD_VMAX)
    for level in PL_LEVELS:
        # 水汽通量：通量模填色（弱通量区透明）+ 水汽风羽（q·V 分量）
        templates[f"qflux{level}_fill"] = LayerSpec(
            name=f"qflux{level}_fill", field=f"qflux{level}", kind="contourf",
            levels=FLUX_LEVELS, cmap="YlGnBu", extend="max", alpha=0.9,
            zorder=1, colorbar=True,
            colorbar_label=f"{level} hPa 水汽通量（g/(cm·hPa·s)）",
            colorbar_ticks=FLUX_TICKS,
            label=f"{level} hPa 水汽通量模填色")
        templates[f"quv{level}_barbs"] = LayerSpec(
            name=f"quv{level}_barbs", fields=(f"qu{level}", f"qv{level}"),
            kind="barbs", colors="#3a3a3a", linewidths=0.5, alpha=0.8,
            zorder=5, barb_length=4.0, barb_density=70,
            barb_increments=dict(BARB_INCREMENTS),
            label=f"{level} hPa 水汽风羽（q·V/g）")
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
        # 各层风速填色：只填 ≥6 m/s 大值区，弱风区透明（ECMWF 原 wind_speed.py 的画法提升为共享）
        templates[f"wspd{level}_fill"] = LayerSpec(
            name=f"wspd{level}_fill", field=f"wspd{level}", kind="contourf",
            levels=WSPD_LEVELS,
            cmap=(wspd_light if level == 200 else
                  normalized("wspd_above6", WIND_SPEED_STOPS,
                             WSPD_THRESHOLD, WSPD_VMAX)),
            norm=Normalize(vmin=WSPD_THRESHOLD, vmax=WSPD_VMAX),
            extend="max", alpha=(0.7 if level == 200 else 0.82),
            zorder=1, colorbar=True,
            colorbar_label=f"{level} hPa 风速 ≥ {WSPD_THRESHOLD:g} m/s（m/s）",
            colorbar_ticks=WSPD_TICKS,
            label=f"{level} hPa 风速 ≥ {WSPD_THRESHOLD:g} m/s 填色")
        # 水汽通量散度：辐合（负，蓝紫）与辐散（正，橙红）发散填色
        templates[f"qdiv{level}_fill"] = LayerSpec(
            name=f"qdiv{level}_fill", field=f"qdiv{level}", kind="contourf",
            levels=QDIV_LEVELS, cmap=qdiv_cmap(),
            norm=Normalize(vmin=QDIV_VMIN, vmax=QDIV_VMAX),
            extend="both", alpha=0.9, zorder=1, colorbar=True,
            colorbar_label=f"{level} hPa 水汽通量散度（1e-7 g/(cm²·hPa·s)）",
            colorbar_ticks=QDIV_LEVELS[::2],
            label=f"{level} hPa 水汽通量散度填色（蓝=辐合）")
        templates[f"r{level}_fill"] = LayerSpec(
            name=f"r{level}_fill", field=f"r{level}", kind="contourf",
            levels=np.arange(0, 101, 5), cmap=r_cmap, norm=r_norm,
            extend="both", zorder=1, colorbar=True,
            colorbar_label=f"{level} hPa 相对湿度（%）", colorbar_ticks=r_ticks,
            label=f"{level} hPa 相对湿度填色（>100% 填最深蓝紫）")
        templates[f"q{level}_contour"] = LayerSpec(
            name=f"q{level}_contour", field=f"q{level}", kind="contour",
            levels=q_levels, colors="#2f6b8f", linewidths=0.6, alpha=0.85,
            smooth=3, zorder=4, clabel=True, clabel_fmt="%.0f", fontsize=6,
            label=f"{level} hPa 比湿等值线（g/kg，深青蓝）")
    return templates


COMMON_LAYER_NAMES = frozenset((
    "t2m_fill", "t2m_isotherm_minor", "t2m_isotherm_major", "t2m_zero",
    "t850_fill", "t850_isotherm_minor", "t850_isotherm_major", "t850_zero",
    "cape_fill", "msl_contour", "msl_fill", "msl_gray_contour", "msl_extrema",
    "gh500_contour", "sp_isobar",
    *(f"gh{level}_contour" for level in GH_PLANE_LEVELS),
    "tp_fill", "tp_contour", "tp_interval_fill", "tp_interval_contour",
    "wspd10_fill", "uv10_barbs",
    "dt850_fill", "dt850_contour",
    *(f"qflux{level}_fill" for level in PL_LEVELS),
    *(f"quv{level}_barbs" for level in PL_LEVELS),
    *(f"uv{level}_barbs" for level in PL_LEVELS),
    "uv200_quiver",
    *(f"r{level}_fill" for level in PL_LEVELS),
    *(f"q{level}_contour" for level in PL_LEVELS)))

# 2 米温度图层组合：填色 + 关键等温线 + 0°C 分界。
# 次要白线（每 2°C）叠在渐变面上产生碎感，参照 TropicalTidbits 纯填色观感
# 移出默认配方；图层仍注册，需要时 --layers t2m_fill,t2m_isotherm_minor 叠回。
T2M_LAYERS = ("t2m_fill", "t2m_isotherm_major", "t2m_zero")

# 同类型产品的图层组合也只定义一次：两源配方引用同一份，不各自抄一遍顺序。
COMMON_PRODUCT_LAYERS = {
    "t2m": T2M_LAYERS,
    "wind10": ("wspd10_fill", "uv10_barbs"),
    "cape": ("cape_fill",),
    "rain_accum": ("tp_fill", "tp_contour"),
    "rain_interval": ("tp_interval_fill", "tp_interval_contour"),
    "dt850": ("dt850_fill", "dt850_contour"),
}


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
