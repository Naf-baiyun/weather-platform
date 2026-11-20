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
from matplotlib.colors import Normalize

from core.spec import LayerSpec, StyleVariant, register_layer
from .palettes import (CMA_PRECIP_COLORS, CAPE_COLORS, WIND10_STOPS,
                       WIND_SPEED_STOPS, T2M_TICKS, T2M_VMAX, T2M_VMIN,
                       MOISTURE_STOPS, PRECIP_COLORS, PRECIP_OVER_COLOR,
                       discrete, normalized, temperature_cmap, tendency_cmap)

PL_LEVELS = (925, 850, 700, 500)

# 2 米温度（及所有温度类要素）：-60 … 48°C，每 1°C 一层
T2M_LEVELS = np.arange(T2M_VMIN, T2M_VMAX + 1, 1)

# 中央气象台 24 小时降水业务分级：小雨/中雨/大雨/暴雨/大暴雨/特大暴雨
ACCUM_LEVELS = np.array([0.1, 10, 25, 50, 100, 250], dtype=float)
# 中央气象台短时（3h/6h）降水分级：小雨/中雨/大雨/暴雨/大暴雨/特大暴雨
INTERVAL_LEVELS = np.array([0.1, 2, 4, 8, 15, 30], dtype=float)
CAPE_LEVELS = np.array(
    [0, 50, 100, 200, 400, 700, 1000, 1500, 2000, 3000, 4000, 5000], dtype=float)

# 500 hPa：588 粗红、高于 588 深紫、其余淡灰
LINE_588 = 588.0
GH_LOW = np.arange(480, LINE_588, 4, dtype=float)
GH_HIGH = np.arange(LINE_588 + 4, 620, 4, dtype=float)
GH_LEVELS = np.concatenate((GH_LOW, [LINE_588], GH_HIGH))
GH_COLORS = (["#4a4a4a"] * len(GH_LOW) + ["#d40000"]
             + ["#4a148c"] * len(GH_HIGH))
GH_WIDTHS = ([1.0] * len(GH_LOW) + [2.6] + [1.5] * len(GH_HIGH))

# 500 hPa 以下各层的位势高度线：每 8 dagpm 一条，逐层量程不同
GH_PLANE_LEVELS = {
    925: np.arange(640, 941, 8, dtype=float),
    850: np.arange(1200, 1611, 8, dtype=float),
    700: np.arange(2760, 3281, 8, dtype=float),
}

# 10 米风速填色：0~40 m/s，每 4 m/s 一档
WIND10_LEVELS = np.arange(0, 41, 4, dtype=float)
WIND10_TICKS = np.arange(0, 41, 4, dtype=float)

# 水汽通量模分档（g/(cm·hPa·s)）：1 起画，暴雨输送带典型值 8~20，≥30 已经极强
FLUX_LEVELS = np.array([1, 2, 4, 6, 8, 10, 14, 18, 24, 30], dtype=float)

BARB_INCREMENTS = {"half": 1, "full": 2, "flag": 10}   # m/s，不用 matplotlib 的节语义


def _discrete(name, levels, colors, over=None):
    cmap = discrete(name, colors)
    if cmap.N != len(levels) - 1:
        raise ValueError(f"{name} 颜色数 {cmap.N} 与区间数 {len(levels) - 1} 不一致")
    if over:
        cmap.set_over(over)
    return cmap


def _isotherm_layers(prefix, field, label_prefix):
    """温度类要素的三级等值线：次要（4°C 白）/关键（5/10/20/30 淡灰）/0°C 分界。

    2 米温度与 850 hPa 温度共用同一套画法，保证跨产品、跨模式读图一致。
    """
    reserved = {0.0, 5.0, 10.0, 20.0, 30.0}
    minor = np.array(
        [t for t in np.arange(T2M_VMIN, T2M_VMAX + 4, 4) if t not in reserved],
        dtype=float)
    return {
        f"{prefix}_isotherm_minor": LayerSpec(
            name=f"{prefix}_isotherm_minor", field=field, kind="contour",
            levels=minor, colors="white", linewidths=0.3, alpha=0.5, zorder=3,
            label=f"{label_prefix}次要等温线（每 4°C，白色）"),
        f"{prefix}_isotherm_major": LayerSpec(
            name=f"{prefix}_isotherm_major", field=field, kind="contour",
            levels=np.array([5, 10, 20, 30], dtype=float), colors="#8f8f8f",
            linewidths=0.7, smooth=3, zorder=4, clabel=True,
            clabel_fmt="%.0f", fontsize=6,
            label=f"{label_prefix}关键等温线（5/10/20/30°C，淡灰）"),
        f"{prefix}_zero": LayerSpec(
            name=f"{prefix}_zero", field=field, kind="contour",
            levels=np.array([0.0]), colors="#7b2b9e", linewidths=0.9,
            smooth=3, zorder=5, clabel=False,
            label=f"{label_prefix}0°C 等温线（紫色标识，仅此一条线，不标数字）"),
    }


def _build_templates():
    """每次调用都新建 Colormap，两个源的注册表互不共享可变对象。"""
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
        # 10 米风速填色 + 风羽：颜色即风速，读图不再依赖数旗子
        "wspd10_fill": LayerSpec(
            name="wspd10_fill", field="wspd10", kind="contourf",
            levels=WIND10_LEVELS, cmap=normalized("wind10", WIND10_STOPS, 0.0, 40.0),
            norm=Normalize(vmin=0.0, vmax=40.0), extend="max", alpha=0.85,
            zorder=1, colorbar=True, colorbar_label="10米风速（m/s）",
            colorbar_ticks=WIND10_TICKS, label="10米风速填色"),
        "uv10_barbs": LayerSpec(
            name="uv10_barbs", fields=("u10", "v10"), kind="barbs",
            colors="#1a1a1a", linewidths=0.6, alpha=0.8, zorder=5,
            barb_length=5.5, barb_density=60, barb_increments=dict(BARB_INCREMENTS),
            # 主风格深灰大旗（压等压线等线类底图够清晰）；叠在填色上换淡灰小旗
            stack_style=StyleVariant(colors="#9e9e9e", alpha=0.55, barb_length=4.6),
            label="10米风羽（m/s）"),
    }

    templates.update(_isotherm_layers("t2m", "t2m", "2米温度"))
    templates.update(_isotherm_layers("t850", "t850", "850 hPa 温度"))

    # 500 hPa 位势高度线（588 粗红 / >588 深紫，天气学经典画法）
    templates["gh500_contour"] = LayerSpec(
        name="gh500_contour", field="gh500", kind="contour",
        levels=GH_LEVELS, colors=GH_COLORS, linewidths=GH_WIDTHS,
        smooth=3, zorder=4, clabel=True, clabel_fmt="%.0f", fontsize=7,
        label="500 hPa 位势高度线（588 粗红 / >588 深紫，dagpm）")
    # 其余层次统一深灰等高线，每 8 dagpm 一条；填色叠加时保证清晰可读
    for level, levels in GH_PLANE_LEVELS.items():
        templates[f"gh{level}_contour"] = LayerSpec(
            name=f"gh{level}_contour", field=f"gh{level}", kind="contour",
            levels=levels, colors="#3a3a3a", linewidths=1.0, alpha=1.0,
            smooth=3, zorder=4, clabel=True, clabel_fmt="%.0f", fontsize=6.5,
            label=f"{level} hPa 位势高度线（每 8 dagpm，深灰）")

    # 850 hPa 24 小时变温：橙（升温→红）/ 蓝（降温→紫）发散色阶，0 附近近白
    templates["dt850_fill"] = LayerSpec(
        name="dt850_fill", field="dt850", kind="contourf",
        levels=np.arange(-12, 13, 1), cmap=tendency_cmap(),
        norm=Normalize(vmin=-12.0, vmax=12.0), extend="both", zorder=1,
        colorbar=True, colorbar_label="850 hPa 24h 变温（°C）",
        colorbar_ticks=np.arange(-12, 13, 2, dtype=float),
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
    r_ticks = np.arange(0, 101, 10, dtype=float)
    q_levels = np.arange(2, 22, 2, dtype=float)
    for level in PL_LEVELS:
        # 水汽通量：通量模填色（弱通量区透明）+ 水汽风羽（q·V 分量）
        templates[f"qflux{level}_fill"] = LayerSpec(
            name=f"qflux{level}_fill", field=f"qflux{level}", kind="contourf",
            levels=FLUX_LEVELS, cmap="YlGnBu", extend="max", alpha=0.9,
            zorder=1, colorbar=True,
            colorbar_label=f"{level} hPa 水汽通量（g/(cm·hPa·s)）",
            colorbar_ticks=FLUX_LEVELS,
            label=f"{level} hPa 水汽通量模填色")
        templates[f"quv{level}_barbs"] = LayerSpec(
            name=f"quv{level}_barbs", fields=(f"qu{level}", f"qv{level}"),
            kind="barbs", colors="#1a1a1a", linewidths=0.5, alpha=0.8,
            zorder=5, barb_length=4.8, barb_density=60,
            barb_increments=dict(BARB_INCREMENTS),
            stack_style=StyleVariant(colors="#9e9e9e", alpha=0.55, barb_length=4.2),
            label=f"{level} hPa 水汽风羽（q·V/g）")
        templates[f"uv{level}_barbs"] = LayerSpec(
            name=f"uv{level}_barbs", fields=(f"u{level}", f"v{level}"),
            kind="barbs", colors="#1a1a1a", linewidths=0.6, alpha=0.8,
            zorder=5, barb_length=5.5, barb_density=60,
            barb_increments=dict(BARB_INCREMENTS),
            stack_style=StyleVariant(colors="#9e9e9e", alpha=0.55, barb_length=4.6),
            label=f"{level} hPa 风羽（m/s）")
        templates[f"r{level}_fill"] = LayerSpec(
            name=f"r{level}_fill", field=f"r{level}", kind="contourf",
            levels=np.arange(0, 101, 5), cmap=r_cmap, norm=r_norm,
            extend="neither", zorder=1, colorbar=True,
            colorbar_label=f"{level} hPa 相对湿度（%）", colorbar_ticks=r_ticks,
            label=f"{level} hPa 相对湿度填色")
        templates[f"q{level}_contour"] = LayerSpec(
            name=f"q{level}_contour", field=f"q{level}", kind="contour",
            levels=q_levels, colors="#2f6b8f", linewidths=0.6, alpha=0.85,
            smooth=3, zorder=4, clabel=True, clabel_fmt="%.0f", fontsize=6,
            label=f"{level} hPa 比湿等值线（g/kg，深青蓝）")
    return templates


COMMON_LAYER_NAMES = frozenset((
    "t2m_fill", "t2m_isotherm_minor", "t2m_isotherm_major", "t2m_zero",
    "t850_fill", "t850_isotherm_minor", "t850_isotherm_major", "t850_zero",
    "cape_fill", "msl_contour", "gh500_contour", "sp_isobar",
    *(f"gh{level}_contour" for level in GH_PLANE_LEVELS),
    "tp_fill", "tp_interval_fill", "wspd10_fill", "uv10_barbs",
    "dt850_fill", "dt850_contour",
    *(f"qflux{level}_fill" for level in PL_LEVELS),
    *(f"quv{level}_barbs" for level in PL_LEVELS),
    *(f"uv{level}_barbs" for level in PL_LEVELS),
    *(f"r{level}_fill" for level in PL_LEVELS),
    *(f"q{level}_contour" for level in PL_LEVELS)))

# 2 米温度四级图层组合：填色 + 三级等温线，多个产品引用
T2M_LAYERS = ("t2m_fill", "t2m_isotherm_minor",
              "t2m_isotherm_major", "t2m_zero")

# 同类型产品的图层组合也只定义一次：两源配方引用同一份，不各自抄一遍顺序。
COMMON_PRODUCT_LAYERS = {
    "t2m": T2M_LAYERS,
    "wind10": ("wspd10_fill", "uv10_barbs"),
    "cape": ("cape_fill",),
    "rain_accum": ("tp_fill",),
    "rain_interval": ("tp_interval_fill",),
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
